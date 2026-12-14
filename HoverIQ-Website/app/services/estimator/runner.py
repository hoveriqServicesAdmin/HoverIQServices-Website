"""Orchestrates an estimate run and publishes live progress events.

Steps: read -> breakdown (Claude or rules) -> validate -> plan -> cost -> summary (PDF + emails).
Each step writes ``estimate_events`` rows that the browser receives through Server-Sent Events.
"""
from __future__ import annotations

import logging
from datetime import date, timedelta
from pathlib import Path

from flask import current_app, render_template

from ...db import db, utcnow
from ...models import Estimate, EstimateEvent
from ...utils import lakh, private_file, setting, setting_bool, setting_float
from ..jobs import sleep_ms, task
from . import costing, llm, planner, rules
from .pdf import build_pdf

log = logging.getLogger("hoveriq.estimator")


class Emitter:
    def __init__(self, est: Estimate):
        self.est = est
        last = (db.query(EstimateEvent.seq).filter_by(estimate_id=est.id)
                .order_by(EstimateEvent.seq.desc()).first())
        self.seq = last[0] if last else 0

    def __call__(self, kind: str, step: str = "", percent: int | None = None, **payload) -> None:
        self.seq += 1
        if percent is not None:
            self.est.progress = percent
        db.add(EstimateEvent(estimate_id=self.est.id, seq=self.seq, kind=kind, step=step,
                             percent=self.est.progress, payload=payload))
        db.commit()


def _delay():
    sleep_ms(current_app.config.get("ESTIMATE_ANIMATION_DELAY_MS", 0))


def _collect(items, emit: Emitter, engine: str) -> dict:
    """Consume backlog items (from Claude or rules), emitting live events."""
    backlog = {"epics": [], "risks": [], "questions": [], "infrastructure": []}
    by_id: dict[str, dict] = {}
    stories = 0
    for item in items:
        t = item.get("type")
        if t == "epic":
            epic = {"id": item["id"], "title": item["title"], "goal": item.get("goal", ""),
                    "priority": item.get("priority", "Must"), "standard": item.get("standard", False), "stories": []}
            by_id[epic["id"]] = epic
            backlog["epics"].append(epic)
            emit("epic", "breakdown", min(50, 12 + len(backlog["epics"]) * 2), epic={k: v for k, v in epic.items() if k != "stories"})
        elif t == "story":
            epic = by_id.get(item["epic"])
            if epic is None:
                epic = {"id": item["epic"], "title": "Other features", "goal": "", "priority": "Must", "stories": []}
                by_id[epic["id"]] = epic
                backlog["epics"].append(epic)
                emit("epic", "breakdown", None, epic={k: v for k, v in epic.items() if k != "stories"})
            story = {k: item.get(k) for k in ("id", "title", "story", "acceptance", "points", "priority", "tasks", "phase")}
            story["type"] = item.get("story_type", "feature")
            story["id"] = story["id"] or f"S{stories + 1}"
            epic["stories"].append(story)
            stories += 1
            emit("story", "breakdown", min(55, 14 + stories), story=story, epic_id=epic["id"],
                 count={"epics": len(backlog["epics"]), "stories": stories})
            if engine == "rules":
                _delay()
        elif t == "risk":
            backlog["risks"].append(item["text"])
        elif t == "question":
            backlog["questions"].append(item["text"])
        elif t == "infra":
            backlog["infrastructure"].append(item["text"])
    backlog["epics"] = [e for e in backlog["epics"] if e["stories"]]
    return backlog


def run(estimate_id: int) -> None:
    est = db.get(Estimate, estimate_id)
    if est is None:
        return
    emit = Emitter(est)
    est.status = "running"
    db.commit()
    req = est.requirement
    guided = dict(req.guided or {})
    try:
        # 1. Read
        emit("step", "read", 3, label="Reading your requirement", state="running")
        text = req.text or ""
        if req.file_path:
            from ..resume import extract_text
            doc_text = extract_text(private_file(req.file_path))
            if doc_text:
                text = (text + "\n\n" + doc_text).strip()
        words = len(text.split())
        _delay()
        emit("step", "read", 8, label=f"Read your requirement ({words:,} words)", state="done")

        # 2. Breakdown
        backlog = None
        if llm.available() and (est.company is None or est.company.ai_allowed):
            emit("step", "breakdown", 10, label="Claude is breaking the requirement into epics and stories", state="running",
                 engine="claude")
            try:
                backlog = _collect(llm.stream_backlog(text, guided), emit, "claude")
                if not backlog["epics"]:
                    raise llm.ClaudeUnavailable("empty backlog")
                n_e = len(backlog["epics"])
                n_s = sum(len(e["stories"]) for e in backlog["epics"])
                std = _collect(rules.standard_items(n_e, n_s), emit, "rules")
                backlog["epics"] += std["epics"]
                est.engine, est.model = "claude", current_app.config["LLM_MODEL"]
            except llm.ClaudeUnavailable as exc:
                log.warning("Falling back to rules for %s: %s", est.ref_no, exc)
                emit("info", "breakdown", 10, label="Using HoverIQ's rule-based estimator", reason="Claude unavailable")
                # Clear partial Claude output from the screen.
                emit("reset", "breakdown", 10)
                backlog = None
        if backlog is None:
            emit("step", "breakdown", 10, label="Breaking the requirement into epics and stories", state="running",
                 engine="rules")
            backlog = _collect(rules.breakdown(text, guided), emit, "rules")
            est.engine, est.model = "rules", ""
            est.needs_review = True
        n_e = len(backlog["epics"])
        n_s = sum(len(e["stories"]) for e in backlog["epics"])
        n_t = sum(len(s.get("tasks") or []) for e in backlog["epics"] for s in e["stories"])
        emit("step", "breakdown", 56, label=f"Found {n_e} epics, {n_s} stories and {n_t} tasks", state="done",
             count={"epics": n_e, "stories": n_s, "tasks": n_t})

        # 3. Validate
        backlog, notes = planner.validate(backlog)
        for note in notes:
            emit("info", "validate", None, label=note)
        est.backlog = backlog

        # 4. Plan
        opts = est.options or {}
        squads = int(opts.get("squads", 1))
        emit("step", "plan", 60, label="Planning two-week sprints", state="running")
        pl = planner.plan(backlog, squads=squads, excluded=set(opts.get("excluded", [])))
        team_name, _ = costing.team_for(guided.get("product_type"))
        prelim = costing.compute(backlog, pl, engine=est.engine, product_type=guided.get("product_type"),
                                 company=est.company, maintenance_years=int(opts.get("maintenance_years", 1)),
                                 currency=opts.get("currency", "INR"))
        running = 0.0
        for i, s in enumerate(pl["sprints"]):
            running += prelim["per_sprint"]
            pct = 60 + int(20 * (i + 1) / max(1, len(pl["sprints"])))
            emit("sprint", "plan", pct, sprint={"name": s["name"], "kind": s["kind"], "stories": len(s["stories"]),
                                                "points": s["points"], "titles": [x["title"] for x in s["stories"]]},
                 placed=i + 1, total=len(pl["sprints"]), running_cost=round(running * (1 + prelim["contingency_pct"] / 100), 2))
            _delay()
            _delay()
        emit("step", "plan", 80, label=f"Planned {pl['total_sprints']} sprints ({pl['weeks']} weeks)", state="done")
        est.plan = pl

        # 5. Cost
        emit("step", "cost", 84, label="Calculating cost from HoverIQ's rate card", state="running")
        totals = prelim
        est.totals, est.sprints, est.weeks, est.total_inr = totals, totals["sprints"], totals["weeks"], totals["total"]
        est.currency = totals["currency"]["code"]
        emit("cost", "cost", 90, totals=_public_totals(totals))
        emit("step", "cost", 90, label=f"Total estimate {lakh(totals['total'])} rupees including tax", state="done")

        # 6. Summary + PDF + emails
        emit("step", "summary", 92, label="Preparing your summary and PDF", state="running")
        est.valid_until = date.today() + timedelta(days=int(setting_float("est.validity_days", 30)))
        db.commit()
        rel = f"estimates/{est.ref_no}-v{est.version}.pdf"
        build_pdf(est, Path(current_app.config["PRIVATE_ROOT"]) / rel)
        est.pdf_path = rel
        est.status = "review" if (est.needs_review and not setting_bool("est.show_instantly", True)) else "ready"
        db.commit()
        _after_ready(est)
        emit("step", "summary", 100, label="Your estimate is ready", state="done")
        emit("done", "summary", 100, status=est.status, url=f"/clients/estimate/{est.id}")
    except Exception as exc:  # noqa: BLE001
        log.exception("Estimate %s failed", est.ref_no)
        db.rollback()
        est = db.get(Estimate, estimate_id)
        est.status, est.error = "failed", str(exc)[:2000]
        db.commit()
        Emitter(est)("error", "", None, label="Something went wrong. Our team has been notified.")


def _public_totals(t: dict) -> dict:
    keys = ("per_sprint", "sprints", "weeks", "resourcing", "contingency", "contingency_pct", "development",
            "maintenance", "maintenance_years", "subtotal", "tax", "tax_amount", "total", "optional_cost",
            "optional_count", "team_name", "currency")
    return {k: t.get(k) for k in keys}


def _after_ready(est: Estimate) -> None:
    from ..leads import create_lead, update_lead_value
    from ..mailer import notify_businessops, render_named, send_email

    from ...models import Lead
    existing = db.query(Lead).filter_by(related_type="estimate_req", related_id=est.requirement_id).first()
    if existing:
        update_lead_value("estimate_req", est.requirement_id, est.total_inr, f"{est.ref_no}")
    else:
        create_lead(ref_no=est.ref_no, type="Estimate", title=est.requirement.title,
                    company_name=est.company.name if est.company else "",
                    contact_name=est.user.name if est.user else "", email=est.user.email if est.user else "",
                    phone=est.user.phone if est.user else "", product="Custom development", source="Estimate studio",
                    value_inr=est.total_inr, related_type="estimate_req", related_id=est.requirement_id,
                    client_company_id=est.company_id)
    ctx = {"est": est, "lakh": lakh, "site_url": current_app.config["SITE_URL"]}
    subj, html = render_named("new_estimate", ctx,
                              "[Estimate] {{ est.ref_no }} v{{ est.version }} - {{ est.company.name if est.company else '' }} - ₹{{ lakh(est.total_inr) }}",
                              render_template("emails/new_estimate.html", **ctx))
    notify_businessops(subj, html, attachments=[est.pdf_path], reply_to=est.user.email if est.user else "",
                       meta={"estimate": est.id})
    if est.user and est.status == "ready":
        subj, html = render_named("estimate_ack", ctx, "Your HoverIQ estimate {{ est.ref_no }}",
                                  render_template("emails/estimate_ack.html", **ctx))
        send_email(est.user.email, subj, html, attachments=[est.pdf_path], meta={"estimate": est.id})
    alert = setting_float("est.alert_value_inr", 2500000)
    if est.total_inr >= alert:
        notify_businessops(f"[High value] Estimate {est.ref_no} at ₹{lakh(est.total_inr)}",
                           f"<p>A high-value estimate was generated for {est.company.name if est.company else 'a client'}.</p>")


def recalc(est: Estimate, options: dict) -> dict:
    """What-if recalculation: no AI call, instant."""
    pl = planner.plan(est.backlog, squads=int(options.get("squads", 1)), excluded=set(options.get("excluded", [])))
    guided = est.requirement.guided or {}
    t = costing.compute(est.backlog, pl, engine=est.engine, product_type=guided.get("product_type"), company=est.company,
                        maintenance_years=int(options.get("maintenance_years", 1)),
                        currency=options.get("currency", "INR"))
    return {"plan": pl, "totals": t}


def save_version(est: Estimate, options: dict) -> Estimate:
    res = recalc(est, options)
    latest = (db.query(Estimate).filter_by(ref_no=est.ref_no).order_by(Estimate.version.desc()).first())
    new = Estimate(ref_no=est.ref_no, version=latest.version + 1, requirement_id=est.requirement_id,
                   company_id=est.company_id, user_id=est.user_id, engine=est.engine, model=est.model,
                   status="ready", needs_review=est.needs_review, progress=100, backlog=est.backlog,
                   plan=res["plan"], totals=res["totals"], options=options, sprints=res["totals"]["sprints"],
                   weeks=res["totals"]["weeks"], total_inr=res["totals"]["total"],
                   currency=res["totals"]["currency"]["code"],
                   valid_until=date.today() + timedelta(days=int(setting_float("est.validity_days", 30))))
    db.add(new)
    db.commit()
    rel = f"estimates/{new.ref_no}-v{new.version}.pdf"
    build_pdf(new, Path(current_app.config["PRIVATE_ROOT"]) / rel)
    new.pdf_path = rel
    new.updated_at = utcnow()
    db.commit()
    from ..leads import update_lead_value
    update_lead_value("estimate_req", new.requirement_id, new.total_inr)
    return new


@task("run_estimate")
def _run_estimate_task(payload: dict) -> None:
    run(payload["estimate_id"])


def company_name() -> str:
    return setting("company.name", "HoverIQ")
