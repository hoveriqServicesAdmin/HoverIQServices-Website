"""Small helpers: settings access, slugs, reference numbers, money formatting, file handling."""
from __future__ import annotations

import json
import re
import secrets
import uuid
from datetime import datetime
from pathlib import Path

from flask import current_app
from markupsafe import Markup
from werkzeug.utils import secure_filename

from .db import db

# ------------------------------------------------------------------ settings
_DEFAULTS = {
    "company.name": "HoverIQ",
    "company.legal_name": "HoverIQ Software",
    "company.tagline": "Engineering intelligent software for what's next",
    "company.email": "businessops@hoveriq.co.in",
    "company.phone": "",
    "company.state": "Maharashtra",
    "company.linkedin": "",
    "company.x": "",
    "company.youtube": "",
    "company.instagram": "",
    "mail.businessops": "businessops@hoveriq.co.in",
    "chat.greeting": "Hi, I'm the HoverIQ assistant. How can I help you today?",
    "chat.quick_replies": '["Products", "Services", "Careers", "Pricing & demo", "Contact"]',
    "chat.threshold": "0.42",
    "chat.business_hours": "Mon to Fri, 9:30 to 18:30 IST",
    "chat.handoff": "I'll get our team to reply personally. May I have a few details?",
    "est.sprint_days": "10",
    "est.max_stories_per_sprint": "6",
    "est.max_story_points": "8",
    "est.sprint0": "true",
    "est.hardening": "true",
    "est.contingency_pct": "10",
    "est.contingency_rules_pct": "20",
    "est.maintenance_pct": "18",
    "est.validity_days": "30",
    "est.lut_for_exports": "true",
    "est.show_instantly": "true",
    "est.alert_value_inr": "2500000",
    "careers.cv_retention_months": "12",
    "careers.hike_flag_pct": "40",
    "leads.sla_hours": "24",
}


def setting(key: str, default: str | None = None) -> str:
    from .models import SiteSetting
    row = db.query(SiteSetting).filter_by(key=key).first()
    if row is not None:
        return row.value
    return _DEFAULTS.get(key, default if default is not None else "")


def setting_float(key: str, default: float = 0.0) -> float:
    try:
        return float(setting(key, str(default)))
    except ValueError:
        return default


def setting_bool(key: str, default: bool = False) -> bool:
    return setting(key, "true" if default else "false").strip().lower() in {"1", "true", "yes", "on"}


def setting_json(key: str, default=None):
    try:
        return json.loads(setting(key, json.dumps(default)))
    except (ValueError, TypeError):
        return default


def businessops_email() -> str:
    return setting("mail.businessops") or current_app.config["MAIL_TO_BUSINESSOPS"]


# ------------------------------------------------------------------ text
def slugify(text: str) -> str:
    text = re.sub(r"[^\w\s-]", "", text.lower()).strip()
    return re.sub(r"[\s_-]+", "-", text)[:120] or uuid.uuid4().hex[:8]


def ref_no(prefix: str) -> str:
    return f"{prefix}-{datetime.now().year}-{secrets.randbelow(900000) + 100000}"


def strip_tags(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or "")).strip()


_ALLOWED_TAGS = {"p", "br", "strong", "b", "em", "i", "ul", "ol", "li", "a", "h3", "h4", "blockquote", "span"}


def safe_html(html: str) -> Markup:
    """Very small allow-list sanitiser for admin-entered rich text."""
    html = html or ""
    html = re.sub(r"(?is)<(script|style|iframe|object|embed)[^>]*>.*?</\1>", "", html)

    def repl(m):
        closing, tag, attrs = m.group(1), m.group(2).lower(), m.group(3) or ""
        if tag not in _ALLOWED_TAGS:
            return ""
        if tag == "a" and not closing:
            href = re.search(r'href\s*=\s*"([^"]*)"', attrs)
            url = href.group(1) if href else "#"
            if url.lower().startswith(("javascript:", "data:")):
                url = "#"
            return f'<a href="{url}" rel="noopener">'
        return f"<{'/' if closing else ''}{tag}>"

    html = re.sub(r"<(/?)([a-zA-Z0-9]+)([^>]*)>", repl, html)
    html = re.sub(r"\son\w+\s*=", " data-x=", html)
    return Markup(html)


# ------------------------------------------------------------------ money
def inr(amount: float, decimals: int = 0) -> str:
    """Format a number with Indian digit grouping: 6004029 -> 60,04,029."""
    neg = amount < 0
    amount = abs(round(amount, decimals))
    whole, _, frac = f"{amount:.{decimals}f}".partition(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        head = re.sub(r"(\d)(?=(\d{2})+$)", r"\1,", head)
        whole = f"{head},{tail}"
    out = whole + (f".{frac}" if decimals else "")
    return ("-" if neg else "") + out


def lakh(amount: float) -> str:
    if amount >= 1_00_00_000:
        return f"{amount / 1_00_00_000:.2f} crore"
    return f"{amount / 1_00_000:.1f} lakh"


def money(amount_inr: float, currency: str = "INR", rate: float = 1.0, symbol: str = "₹") -> str:
    if currency == "INR":
        return f"₹{inr(amount_inr)}"
    val = amount_inr / rate if rate else amount_inr
    return f"{symbol}{val:,.0f}"


# ------------------------------------------------------------------ files
ALLOWED_CV = {".pdf", ".doc", ".docx"}
ALLOWED_REQ = {".pdf", ".docx", ".txt", ".md"}
ALLOWED_IMG = {".jpg", ".jpeg", ".png", ".webp", ".svg"}

_MAGIC = {
    ".pdf": [b"%PDF"],
    ".docx": [b"PK\x03\x04"],
    ".doc": [b"\xd0\xcf\x11\xe0"],
    ".png": [b"\x89PNG"],
    ".jpg": [b"\xff\xd8\xff"],
    ".jpeg": [b"\xff\xd8\xff"],
    ".webp": [b"RIFF"],
}


def save_upload(file_storage, folder: str, allowed: set[str], private: bool = True) -> tuple[str, str]:
    """Validate type by extension AND content signature, store under a random name.

    Returns (relative_path, original_name). Raises ValueError with a user-friendly message.
    """
    if not file_storage or not file_storage.filename:
        raise ValueError("Please choose a file.")
    original = secure_filename(file_storage.filename) or "file"
    ext = Path(original).suffix.lower()
    if ext not in allowed:
        raise ValueError(f"File type not allowed. Use: {', '.join(sorted(allowed))}")
    data = file_storage.read()
    max_bytes = current_app.config["MAX_UPLOAD_MB"] * 1024 * 1024
    if len(data) > max_bytes:
        raise ValueError(f"File is larger than {current_app.config['MAX_UPLOAD_MB']} MB.")
    if not data:
        raise ValueError("The file is empty.")
    sigs = _MAGIC.get(ext)
    if sigs and not any(data.startswith(s) for s in sigs):
        raise ValueError("The file content does not match its type.")
    root = current_app.config["PRIVATE_ROOT"] if private else current_app.config["MEDIA_ROOT"]
    target_dir = Path(root) / folder
    target_dir.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex}{ext}"
    (target_dir / name).write_bytes(data)
    return f"{folder}/{name}", original


def private_file(rel_path: str) -> Path:
    root = Path(current_app.config["PRIVATE_ROOT"]).resolve()
    p = (root / rel_path).resolve()
    if root not in p.parents:
        raise ValueError("Invalid path")
    return p
