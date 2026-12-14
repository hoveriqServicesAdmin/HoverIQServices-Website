"""Admin: dashboard, business desk (leads + estimate PDFs), recruitment (matching), estimates, generic CRUD."""
from __future__ import annotations

import csv
import io
import json
from collections import Counter
from datetime import date, datetime, timedelta

from flask import (Blueprint, Response, abort, current_app, flash, jsonify, redirect, render_template, request,
                   send_file, url_for)
from flask_login import current_user, login_user, logout_user
from sqlalchemy import Boolean, Date, DateTime, Float, Integer, String, Text, func, or_
from sqlalchemy.types import JSON
from werkzeug.security import check_password_hash, generate_password_hash

from ..db import db, utcnow
from ..forms import clean, to_float, to_int
from ..models import (ADMIN_MODELS, AdminUser, Application, Candidate, CandidateNote, DemoRequest, Enquiry, Estimate,
                      JobOpening, Lead, LeadNote, MatchScore, Media, Requirement)
from ..security import admin_required, audit, rate_limited, sign_path, unsign_path
from ..services import matching
from ..services.estimator import runner
from ..services.jobs import enqueue
from ..services.mailer import render_named, send_email
from ..utils import ALLOWED_IMG, lakh, private_file, save_upload, setting_float

bp = Blueprint("admin", __name__, template_folder="../templates")

DESK_ROLES = ("sales", "key_people", "delivery_analyst")
REC_ROLES = ("hr", "hiring_manager")
MODELS = {m.__tablename__: m for m in ADMIN_MODELS}


# ------------------------------------------------------------------ auth
@bp.route("/login", methods=["GET", "POST"])
def login():
    error = ""
    if request.method == "POST":
        if rate_limited("admin-login", 8):
            error = "Too many attempts. Please wait a minute."
        else:
            u = db.query(AdminUser).filter_by(email=clean(request.form, "email").lower()).first()
            if u and u.is_active and check_password_hash(u.password_hash, request.form.get("password", "")):
                login_user(u)
                u.last_login_at = utcnow()
                db.commit()
                audit("admin_login", "admin_user", u.id)
                nxt = request.args.get("next", "")
                return redirect(nxt if nxt.startswith("/admin") else url_for("admin.dashboard"))
            error = "Email or password is incorrect."
    return render_template("admin/login.html", error=error)


@bp.get("/logout")
def logout():
    logout_user()
    return redirect(url_for("admin.login"))


@bp.app_context_processor
def admin_nav():
    if not (getattr(current_user, "is_authenticated", False) and getattr(current_user, "kind", "") == "admin"):
        return {}
    groups: dict[str, list] = {}
    for m in ADMIN_MODELS:
        meta = m.__admin__
        if current_user.has_role(*meta.get("roles", ["super_admin"])):
            groups.setdefault(meta.get("group", "Other"), []).append((m.__tablename__, meta.get("label", m.__name__)))
    return {"admin_groups": groups, "can_desk": current_user.has_role(*DESK_ROLES),
            "can_rec": current_user.has_role(*REC_ROLES), "role_label": AdminUser.ROLES.get(current_user.role, current_user.role)}


# ------------------------------------------------------------------ dashboard
@bp.get("/")
@admin_required()
def dashboard():
    week = utcnow() - timedelta(days=7)
    leads = db.query(Lead).all()
    new_week = [l for l in leads if l.created_at >= week]
    by_type = Counter(l.type for l in new_week)
    pipeline = Counter()
    for l in leads:
        if l.value_inr:
            pipeline[l.status] += l.value_inr
    est_leads = [l for l in leads if l.type == "Estimate"]
    won = sum(1 for l in est_leads if l.status == "Won")
    proposals = sum(1 for l in est_leads if l.status in {"Proposal sent", "Won", "Lost"})
    ests = db.query(Estimate).all()
    engines = Counter(e.engine for e in ests if e.status in {"ready", "review", "sent"})
    products = Counter(l.product for l in leads if l.product and l.type in {"Demo", "Enquiry"})
    overdue = [l for l in leads if l.status == "New" and l.sla_due_at and l.sla_due_at < utcnow()]
    recent = sorted(leads, key=lambda l: l.created_at, reverse=True)[:8]
    open_jobs = db.query(JobOpening).filter_by(status="open").count()
    new_apps = db.query(Application).filter(Application.created_at >= week).count()
    return render_template("admin/dashboard.html", by_type=by_type, pipeline=pipeline, n_new=len(new_week),
                           est_count=len(est_leads), won=won, proposals=proposals, engines=engines,
                           products=products.most_common(5), overdue=overdue, recent=recent, open_jobs=open_jobs,
                           new_apps=new_apps, statuses=Lead.STATUSES,
                           pipeline_total=sum(pipeline[s] for s in Lead.STATUSES if s not in {"Won", "Lost"}))


# ------------------------------------------------------------------ business desk
@bp.get("/desk")
@admin_required(*DESK_ROLES)
def desk():
    q = db.query(Lead)
    f = {k: request.args.get(k, "") for k in ("type", "status", "owner", "q", "min_value", "view")}
    if f["view"] == "mine":
        q = q.filter(Lead.owner_id == current_user.id, Lead.status.notin_(["Won", "Lost"]))
    elif f["view"] == "big":
        q = q.filter(Lead.value_inr >= 2500000)
    elif f["view"] == "overdue":
        q = q.filter(Lead.status == "New", Lead.sla_due_at < utcnow())
    if f["type"]:
        q = q.filter(Lead.type == f["type"])
    if f["status"]:
        q = q.filter(Lead.status == f["status"])
    if f["owner"]:
        q = q.filter(Lead.owner_id == to_int(f["owner"]))
    if f["min_value"]:
        q = q.filter(Lead.value_inr >= to_float(f["min_value"]) * 100000)
    if f["q"]:
        like = f"%{f['q']}%"
        q = q.filter(or_(Lead.ref_no.ilike(like), Lead.company_name.ilike(like), Lead.contact_name.ilike(like),
                         Lead.email.ilike(like), Lead.title.ilike(like)))
    leads = q.order_by(Lead.created_at.desc()).limit(500).all()
    if request.args.get("export") == "csv":
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["Reference", "Type", "Title", "Company", "Contact", "Email", "Phone", "Product", "Source", "Status",
                    "Value INR", "Owner", "Created"])
        for l in leads:
            w.writerow([l.ref_no, l.type, l.title, l.company_name, l.contact_name, l.email, l.phone, l.product, l.source,
                        l.status, round(l.value_inr), l.owner.name if l.owner else "",
                        l.created_at.strftime("%Y-%m-%d %H:%M")])
        audit("leads_export", "lead", "", f"{len(leads)} rows")
        return Response(buf.getvalue(), mimetype="text/csv",
                        headers={"Content-Disposition": "attachment; filename=hoveriq-leads.csv"})
    owners = db.query(AdminUser).filter(AdminUser.role.in_(["sales", "super_admin", "key_people"])).all()
    return render_template("admin/desk.html", leads=leads, f=f, statuses=Lead.STATUSES, owners=owners,
                           types=["Enquiry", "Chat", "Demo", "Estimate", "Application"], now=utcnow())


@bp.route("/desk/<int:lead_id>", methods=["GET", "POST"])
@admin_required(*DESK_ROLES)
def lead(lead_id):
    l = db.get(Lead, lead_id) or abort(404)
    if request.method == "POST":
        if current_user.role == "key_people" and request.form.get("action") != "note":
            abort(403)  # key people can read and comment
        action = request.form.get("action")
        if action == "note" and clean(request.form, "text"):
            db.add(LeadNote(lead_id=l.id, author_id=current_user.id, text=clean(request.form, "text", 4000)))
        elif action == "update":
            l.status = request.form.get("status", l.status)
            l.owner_id = to_int(request.form.get("owner_id")) or None
        elif action == "reply":
            subj, body = clean(request.form, "subject", 250), request.form.get("body", "")
            if l.email and subj:
                html = render_template("emails/layout.html", body=body.replace("\n", "<br>"), subject=subj,
                                       company="HoverIQ", site_url=current_app.config["SITE_URL"])
                send_email(l.email, subj, html, reply_to=current_user.email)
                db.add(LeadNote(lead_id=l.id, author_id=current_user.id, text=f"Emailed: {subj}"))
                if l.status == "New":
                    l.status = "Contacted"
        db.commit()
        audit(f"lead_{action}", "lead", l.id)
        return redirect(url_for("admin.lead", lead_id=l.id))
    related = _related(l)
    estimates = []
    if l.related_type == "estimate_req":
        estimates = db.query(Estimate).filter_by(requirement_id=l.related_id).order_by(Estimate.version.desc()).all()
    timeline = []
    if l.client_company_id:
        for o in db.query(Lead).filter_by(client_company_id=l.client_company_id).order_by(Lead.created_at.desc()):
            timeline.append(o)
    owners = db.query(AdminUser).filter(AdminUser.role.in_(["sales", "super_admin", "key_people"])).all()
    audit("lead_view", "lead", l.id)
    return render_template("admin/lead.html", l=l, related=related, estimates=estimates, timeline=timeline,
                           owners=owners, statuses=Lead.STATUSES, sign=sign_path)


def _related(l: Lead):
    model = {"enquiry": Enquiry, "demo": DemoRequest, "application": Application, "estimate_req": Requirement}.get(l.related_type)
    return db.get(model, l.related_id) if model and l.related_id else None


@bp.get("/file/<token>")
@admin_required()
def file(token):
    path = unsign_path(token)
    if not path:
        abort(403)
    try:
        p = private_file(path)
    except ValueError:
        abort(404)
    if not p.exists():
        abort(404)
    audit("file_view", "file", "", path)
    inline = request.args.get("inline") == "1" and p.suffix == ".pdf"
    return send_file(p, as_attachment=not inline, download_name=p.name)


# ------------------------------------------------------------------ estimates
@bp.route("/estimates/<int:est_id>", methods=["GET", "POST"])
@admin_required("sales", "key_people", "delivery_analyst")
def estimate(est_id):
    est = db.get(Estimate, est_id) or abort(404)
    if request.method == "POST":
        action = request.form.get("action")
        if action == "approve":
            est.status, est.needs_review = "ready", False
            db.commit()
            if est.user:
                ctx = {"est": est, "lakh": lakh, "site_url": current_app.config["SITE_URL"]}
                subj, html = render_named("estimate_ack", ctx, "Your HoverIQ estimate {{ est.ref_no }}",
                                          render_template("emails/estimate_ack.html", **ctx))
                send_email(est.user.email, subj, html, attachments=[est.pdf_path] if est.pdf_path else [])
            flash("Estimate approved and sent to the client.", "success")
        elif action == "reissue":
            opts = dict(est.options or {})
            opts["maintenance_years"] = to_int(request.form.get("maintenance_years"), opts.get("maintenance_years", 1))
            opts["squads"] = to_int(request.form.get("squads"), opts.get("squads", 1))
            new = runner.save_version(est, opts)
            new.needs_review = False
            db.commit()
            flash(f"Re-issued as version {new.version}.", "success")
            return redirect(url_for("admin.estimate", est_id=new.id))
        audit(f"estimate_{action}", "estimate", est.id)
        return redirect(url_for("admin.estimate", est_id=est.id))
    versions = db.query(Estimate).filter_by(ref_no=est.ref_no).order_by(Estimate.version.desc()).all()
    audit("estimate_view", "estimate", est.id)
    return render_template("admin/estimate.html", est=est, versions=versions, sign=sign_path)


# ------------------------------------------------------------------ recruitment
def _jobs_for_user():
    q = db.query(JobOpening)
    if current_user.role == "hiring_manager":
        q = q.filter(or_(JobOpening.hiring_manager_id == current_user.id,
                         JobOpening.department == current_user.department))
    return q


@bp.get("/recruitment")
@admin_required(*REC_ROLES)
def recruitment():
    jobs = _jobs_for_user().order_by(JobOpening.status.desc(), JobOpening.created_at.desc()).all()
    stats = {}
    for j in jobs:
        apps = db.query(Application).filter_by(job_id=j.id).count()
        top = (db.query(MatchScore).filter_by(job_id=j.id, excluded_reason="")
               .order_by(MatchScore.total.desc()).first())
        recs = db.query(MatchScore).filter(MatchScore.job_id == j.id, MatchScore.excluded_reason == "",
                                           MatchScore.total >= 60).count()
        stats[j.id] = {"apps": apps, "top": top, "recs": recs}
    pool = db.query(Candidate).filter_by(in_talent_pool=True).count()
    return render_template("admin/recruitment.html", jobs=jobs, stats=stats, pool=pool)


@bp.route("/recruitment/job/<int:job_id>", methods=["GET", "POST"])
@admin_required(*REC_ROLES)
def job_matches(job_id):
    j = _jobs_for_user().filter(JobOpening.id == job_id).first() or abort(404)
    if request.method == "POST":
        n = matching.recompute_job(j.id)
        flash(f"Scores recalculated for {n} candidates.", "success")
        return redirect(url_for("admin.job_matches", job_id=j.id, **request.args))
    if not db.query(MatchScore).filter_by(job_id=j.id).count():
        matching.recompute_job(j.id)
    tab = request.args.get("tab", "recommended")
    min_score = to_float(request.args.get("min"), 0)
    in_budget = request.args.get("budget") == "1"
    max_notice = to_int(request.args.get("notice"), 0)
    rows = db.query(MatchScore).filter_by(job_id=j.id).order_by(MatchScore.total.desc()).all()
    applicants = {a.candidate_id: a for a in db.query(Application).filter_by(job_id=j.id) if a.candidate_id}
    if tab == "excluded":
        rows = [r for r in rows if r.excluded_reason]
    elif tab == "applicants":
        rows = [r for r in rows if r.candidate_id in applicants]
    else:
        rows = [r for r in rows if not r.excluded_reason]
    if min_score:
        rows = [r for r in rows if r.total >= min_score]
    if in_budget:
        rows = [r for r in rows if r.salary_label in {"Within budget", "Below band: check level fit", "Negotiable"}]
    if max_notice:
        rows = [r for r in rows if r.candidate.notice_days <= max_notice]
    guest_apps = db.query(Application).filter_by(job_id=j.id, candidate_id=None).all()
    return render_template("admin/job_matches.html", j=j, rows=rows, tab=tab, applicants=applicants,
                           guest_apps=guest_apps, weights=matching.weights_for(j), args=request.args, sign=sign_path)


@bp.route("/recruitment/candidate/<int:cand_id>", methods=["GET", "POST"])
@admin_required(*REC_ROLES)
def candidate(cand_id):
    c = db.get(Candidate, cand_id) or abort(404)
    job = db.get(JobOpening, to_int(request.args.get("job"))) if request.args.get("job") else None
    if request.method == "POST":
        db.add(CandidateNote(candidate_id=c.id, job_id=job.id if job else None, author_id=current_user.id,
                             text=clean(request.form, "text", 4000), rating=to_int(request.form.get("rating")),
                             decision=clean(request.form, "decision", 20)))
        if job and request.form.get("decision") in {"shortlist", "reject"}:
            app_ = db.query(Application).filter_by(job_id=job.id, candidate_id=c.id).first()
            if app_:
                app_.status = "Shortlisted" if request.form["decision"] == "shortlist" else "Rejected"
                app_.status_history = (app_.status_history or []) + [{"status": app_.status, "at": utcnow().isoformat(),
                                                                      "by": current_user.email}]
        if request.form.get("decision") == "invite" and job:
            ctx = {"c": c, "j": job, "site_url": current_app.config["SITE_URL"]}
            subj, html = render_named("invite_to_apply", ctx, "An opportunity at HoverIQ: {{ j.title }}",
                                      render_template("emails/invite.html", **ctx))
            send_email(c.email, subj, html, reply_to=current_user.email)
            flash(f"Invitation sent to {c.full_name}.", "success")
        db.commit()
        audit("candidate_note", "candidate", c.id)
        return redirect(url_for("admin.candidate", cand_id=c.id, job=job.id if job else None))
    score = db.query(MatchScore).filter_by(job_id=job.id, candidate_id=c.id).first() if job else None
    if job and not score:
        score = matching.save_score(job, c, matching.score(job, c))
        db.commit()
    notes = db.query(CandidateNote).filter_by(candidate_id=c.id).order_by(CandidateNote.id.desc()).all()
    apps = db.query(Application).filter_by(candidate_id=c.id).all()
    audit("candidate_view", "candidate", c.id)
    return render_template("admin/candidate.html", c=c, job=job, score=score, notes=notes, apps=apps, sign=sign_path,
                           hike_flag=setting_float("careers.hike_flag_pct", 40))


@bp.get("/recruitment/compare")
@admin_required(*REC_ROLES)
def compare():
    job = db.get(JobOpening, to_int(request.args.get("job"))) or abort(404)
    ids = [to_int(x) for x in request.args.get("ids", "").split(",") if x][:3]
    rows = [db.query(MatchScore).filter_by(job_id=job.id, candidate_id=i).first() for i in ids]
    rows = [r for r in rows if r]
    return render_template("admin/compare.html", j=job, rows=rows)


@bp.route("/applications", methods=["GET", "POST"])
@admin_required(*REC_ROLES)
def applications():
    if request.method == "POST":
        a = db.get(Application, to_int(request.form.get("id"))) or abort(404)
        new = request.form.get("status")
        if new in Application.STATUSES:
            a.status = new
            a.status_history = (a.status_history or []) + [{"status": new, "at": utcnow().isoformat(), "by": current_user.email}]
            db.commit()
        return redirect(request.referrer or url_for("admin.applications"))
    q = db.query(Application)
    job_ids = [j.id for j in _jobs_for_user()]
    if current_user.role == "hiring_manager":
        q = q.filter(Application.job_id.in_(job_ids))
    if request.args.get("job"):
        q = q.filter_by(job_id=to_int(request.args["job"]))
    if request.args.get("status"):
        q = q.filter_by(status=request.args["status"])
    apps = q.order_by(Application.created_at.desc()).limit(500).all()
    if request.args.get("export") == "csv":
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["Reference", "Name", "Email", "Phone", "Job", "Experience", "Notice", "Current CTC", "Expected CTC",
                    "Status", "Applied"])
        for a in apps:
            w.writerow([a.reference_no, a.full_name, a.email, a.phone, a.job.title if a.job else "General",
                        a.experience_years, a.notice_days, a.current_ctc, a.expected_ctc, a.status,
                        a.created_at.strftime("%Y-%m-%d")])
        return Response(buf.getvalue(), mimetype="text/csv",
                        headers={"Content-Disposition": "attachment; filename=applications.csv"})
    return render_template("admin/applications.html", apps=apps, statuses=Application.STATUSES,
                           jobs=_jobs_for_user().all(), sign=sign_path, args=request.args)


# ------------------------------------------------------------------ generic CRUD
def _model_or_404(name: str):
    m = MODELS.get(name) or abort(404)
    if not current_user.has_role(*m.__admin__.get("roles", ["super_admin"])):
        abort(403)
    return m


def _fields(model):
    hide = set(model.__admin__.get("hide", [])) | {"id", "created_at", "updated_at"}
    out = []
    for col in model.__table__.columns:
        key = col.key
        attr_name = next((a for a, c in model.__mapper__.columns.items() if c is col), key)
        if attr_name in hide or key in hide:
            continue
        t = col.type
        kind = "text"
        if col.foreign_keys:
            kind = "fk"
        elif isinstance(t, Boolean):
            kind = "bool"
        elif isinstance(t, (Integer, Float)):
            kind = "number"
        elif isinstance(t, DateTime):
            kind = "datetime"
        elif isinstance(t, Date):
            kind = "date"
        elif isinstance(t, JSON):
            kind = "json"
        elif isinstance(t, Text) or (isinstance(t, String) and (t.length or 0) > 300) or attr_name.endswith("_html"):
            kind = "textarea"
        if kind == "text" and (attr_name.endswith(("image", "image_url", "photo_url")) or attr_name == "url"):
            kind = "image"
        out.append({"name": attr_name, "kind": kind, "label": attr_name.replace("_", " ").capitalize(),
                    "fk": next(iter(col.foreign_keys)).column.table.name if col.foreign_keys else None,
                    "html": attr_name.endswith("_html")})
    return out


def _label(obj) -> str:
    for a in ("name", "title", "full_name", "headline", "question", "key", "role", "ref_no", "email"):
        v = getattr(obj, a, None)
        if v:
            return str(v)
    return f"#{obj.id}"


@bp.get("/data/<name>")
@admin_required()
def crud_list(name):
    m = _model_or_404(name)
    meta = m.__admin__
    q = db.query(m)
    term = request.args.get("q", "").strip()
    if term and meta.get("search"):
        q = q.filter(or_(*[getattr(m, c).ilike(f"%{term}%") for c in meta["search"]]))
    page = max(1, to_int(request.args.get("page"), 1))
    total = q.count()
    order = getattr(m, "display_order", None)
    q = q.order_by(order, m.id) if order is not None else q.order_by(m.id.desc())
    rows = q.offset((page - 1) * 50).limit(50).all()
    cols = meta.get("list") or [f["name"] for f in _fields(m)][:5]
    return render_template("admin/crud_list.html", m=m, name=name, meta=meta, rows=rows, cols=cols, total=total,
                           page=page, pages=(total + 49) // 50, term=term, label=_label)


@bp.route("/data/<name>/new", methods=["GET", "POST"])
@bp.route("/data/<name>/<int:obj_id>", methods=["GET", "POST"])
@admin_required()
def crud_edit(name, obj_id=None):
    m = _model_or_404(name)
    meta = m.__admin__
    obj = db.get(m, obj_id) if obj_id else m()
    if obj_id and obj is None:
        abort(404)
    fields = _fields(m)
    readonly = meta.get("readonly", False)
    errors = {}
    if request.method == "POST":
        if readonly:
            abort(403)
        if request.form.get("_delete"):
            if m is Candidate:
                for a in db.query(Application).filter_by(candidate_id=obj.id):
                    a.candidate_id = None
                db.query(MatchScore).filter_by(candidate_id=obj.id).delete()
                db.query(CandidateNote).filter_by(candidate_id=obj.id).delete()
            try:
                db.delete(obj)
                db.commit()
            except Exception as exc:  # noqa: BLE001 - referenced by other records
                db.rollback()
                flash(f"Cannot delete: other records still use it ({str(exc).splitlines()[0][:120]}). Deactivate it instead.", "error")
                return redirect(url_for("admin.crud_edit", name=name, obj_id=obj_id))
            audit("delete", name, obj_id)
            flash("Deleted.", "success")
            return redirect(url_for("admin.crud_list", name=name))
        for f in fields:
            raw = request.form.get(f["name"])
            try:
                if f["kind"] == "bool":
                    val = raw == "on"
                elif f["kind"] == "number":
                    if raw in (None, ""):
                        continue
                    col_type = m.__mapper__.columns[f["name"]].type
                    val = int(float(raw)) if isinstance(col_type, Integer) else float(raw)
                elif f["kind"] == "fk":
                    val = to_int(raw) or None
                elif f["kind"] == "date":
                    val = date.fromisoformat(raw) if raw else None
                elif f["kind"] == "datetime":
                    val = datetime.fromisoformat(raw) if raw else None
                elif f["kind"] == "json":
                    val = json.loads(raw) if raw else {}
                else:
                    if raw is None:
                        continue
                    val = raw
                setattr(obj, f["name"], val)
            except (ValueError, TypeError) as exc:
                errors[f["name"]] = f"Invalid value: {exc}"
        if m is AdminUser and request.form.get("new_password"):
            if len(request.form["new_password"]) < 10:
                errors["new_password"] = "At least 10 characters."
            else:
                obj.password_hash = generate_password_hash(request.form["new_password"])
        if not errors:
            if not obj_id:
                db.add(obj)
            try:
                db.commit()
            except Exception as exc:  # noqa: BLE001 - unique constraint etc.
                db.rollback()
                errors["_form"] = f"Could not save: {str(exc).splitlines()[0][:200]}"
            else:
                audit("update" if obj_id else "create", name, obj.id)
                if m is JobOpening:
                    enqueue("score_job", {"job_id": obj.id})
                flash("Saved.", "success")
                return redirect(url_for("admin.crud_edit", name=name, obj_id=obj.id))
    options = {}
    for f in fields:
        if f["kind"] == "fk":
            target = next((mm for mm in MODELS.values() if mm.__tablename__ == f["fk"]), None)
            if target is None:
                from ..db import Base
                target = next((mp.class_ for mp in Base.registry.mappers if mp.class_.__tablename__ == f["fk"]), None)
            options[f["name"]] = [(o.id, _label(o)) for o in db.query(target).limit(500)] if target else []
    return render_template("admin/crud_edit.html", m=m, name=name, meta=meta, obj=obj, fields=fields, options=options,
                           errors=errors, readonly=readonly, is_new=not obj_id, json=json)


@bp.post("/upload")
@admin_required("content_editor")
def upload():
    try:
        path, original = save_upload(request.files.get("file"), "uploads", ALLOWED_IMG, private=False)
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    url = url_for("public.media", filename=path)
    db.add(Media(url=url, alt_text=clean(request.form, "alt", 300) or original, licence="Own / uploaded"))
    db.commit()
    return jsonify(url=url)


@bp.post("/rescore")
@admin_required("hr")
def rescore():
    enqueue("score_all", {})
    flash("Recalculating all candidate scores in the background.", "success")
    return redirect(url_for("admin.recruitment"))


@bp.get("/search")
@admin_required()
def search():
    term = request.args.get("q", "").strip()
    results = []
    if term and current_user.has_role(*DESK_ROLES):
        like = f"%{term}%"
        for l in db.query(Lead).filter(or_(Lead.ref_no.ilike(like), Lead.company_name.ilike(like),
                                           Lead.contact_name.ilike(like), Lead.email.ilike(like))).limit(20):
            results.append(("Lead", f"{l.ref_no} · {l.company_name or l.contact_name}", url_for("admin.lead", lead_id=l.id)))
    if term and current_user.has_role(*REC_ROLES):
        like = f"%{term}%"
        for c in db.query(Candidate).filter(or_(Candidate.full_name.ilike(like), Candidate.email.ilike(like),
                                                Candidate.headline.ilike(like))).limit(20):
            results.append(("Candidate", f"{c.full_name} · {c.headline}", url_for("admin.candidate", cand_id=c.id)))
    return render_template("admin/search.html", term=term, results=results)


@bp.app_template_global()
def admin_count(model_name: str) -> int:
    m = MODELS.get(model_name)
    return db.query(func.count(m.id)).scalar() if m else 0
