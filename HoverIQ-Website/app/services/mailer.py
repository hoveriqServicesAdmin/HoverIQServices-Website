"""Email: templated messages sent through SMTP by a background task.

If ``SMTP_HOST`` is empty (local development) the message is written to
``instance/outbox/*.eml`` and recorded in ``email_log`` with status ``outbox``.
"""
from __future__ import annotations

import mimetypes
import smtplib
import ssl
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path

from flask import current_app, render_template

from ..db import db
from ..models import EmailLog, EmailTemplate
from ..utils import businessops_email, private_file, setting
from .jobs import enqueue, task


def render_named(key: str, context: dict, fallback_subject: str, fallback_body: str) -> tuple[str, str]:
    """Render subject/body from the email_templates table (editable in admin)."""
    tpl = db.query(EmailTemplate).filter_by(key=key).first()
    env = current_app.jinja_env
    subject_src = tpl.subject if tpl else fallback_subject
    body_src = tpl.body_html if tpl else fallback_body
    subject = env.from_string(subject_src).render(**context)
    body = env.from_string(body_src).render(**context)
    html = render_template("emails/layout.html", body=body, subject=subject,
                           company=setting("company.name"), site_url=current_app.config["SITE_URL"])
    return subject, html


def send_email(to: list[str] | str, subject: str, html: str, attachments: list[str] | None = None,
               reply_to: str = "", meta: dict | None = None) -> int:
    """Queue an email. ``attachments`` are paths relative to PRIVATE_ROOT."""
    recipients = [to] if isinstance(to, str) else list(to)
    log = EmailLog(to=", ".join(recipients), subject=subject[:300], status="queued", meta=meta or {})
    db.add(log)
    db.commit()
    enqueue("send_email", {"log_id": log.id, "to": recipients, "subject": subject, "html": html,
                           "attachments": attachments or [], "reply_to": reply_to})
    return log.id


def notify_businessops(subject: str, html: str, attachments: list[str] | None = None, reply_to: str = "",
                       meta: dict | None = None) -> int:
    return send_email(businessops_email(), subject, html, attachments, reply_to, meta)


def _build_message(payload: dict) -> EmailMessage:
    cfg = current_app.config
    msg = EmailMessage()
    msg["Subject"] = payload["subject"]
    msg["From"] = cfg["MAIL_FROM"]
    msg["To"] = ", ".join(payload["to"])
    if payload.get("reply_to"):
        msg["Reply-To"] = payload["reply_to"]
    msg["Date"] = datetime.now().strftime("%a, %d %b %Y %H:%M:%S +0530")
    plain = "This message is best viewed in an HTML-capable email client."
    msg.set_content(plain)
    msg.add_alternative(payload["html"], subtype="html")
    for rel in payload.get("attachments", []):
        try:
            p = private_file(rel)
        except ValueError:
            continue
        if not p.exists():
            continue
        ctype, _ = mimetypes.guess_type(p.name)
        maintype, subtype = (ctype or "application/octet-stream").split("/", 1)
        msg.add_attachment(p.read_bytes(), maintype=maintype, subtype=subtype, filename=p.name)
    return msg


@task("send_email")
def _send_email_task(payload: dict) -> None:
    cfg = current_app.config
    log = db.get(EmailLog, payload.get("log_id")) if payload.get("log_id") else None
    msg = _build_message(payload)
    if log:
        log.attempts += 1
    try:
        if not cfg["SMTP_HOST"]:
            outbox = Path(cfg["PRIVATE_ROOT"]).parent / "outbox"
            outbox.mkdir(parents=True, exist_ok=True)
            fname = outbox / f"{datetime.now():%Y%m%d-%H%M%S}-{payload.get('log_id', 0)}.eml"
            fname.write_bytes(bytes(msg))
            status = "outbox"
        else:
            if cfg["SMTP_USE_SSL"]:
                server = smtplib.SMTP_SSL(cfg["SMTP_HOST"], cfg["SMTP_PORT"], timeout=30,
                                          context=ssl.create_default_context())
            else:
                server = smtplib.SMTP(cfg["SMTP_HOST"], cfg["SMTP_PORT"], timeout=30)
                if cfg["SMTP_USE_TLS"]:
                    server.starttls(context=ssl.create_default_context())
            with server:
                if cfg["SMTP_USER"]:
                    server.login(cfg["SMTP_USER"], cfg["SMTP_PASSWORD"])
                server.send_message(msg)
            status = "sent"
        if log:
            log.status, log.error = status, ""
            db.commit()
    except Exception as exc:
        if log:
            log.status, log.error = "failed", str(exc)[:1000]
            db.commit()
        raise
