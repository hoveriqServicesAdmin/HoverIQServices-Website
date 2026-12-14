"""Careers: openings, job detail, apply (guest or signed-in candidate)."""
from __future__ import annotations

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user

from ..db import db, utcnow
from ..forms import FormErrors, check_email, check_phone, clean, require, to_float, to_int
from ..models import Application, Candidate, ContentBlock, JobOpening
from ..security import honeypot_tripped, rate_limited
from ..services.jobs import enqueue
from ..services.leads import create_lead
from ..services.mailer import notify_businessops, render_named, send_email
from ..utils import ALLOWED_CV, ref_no, save_upload

bp = Blueprint("careers", __name__)


@bp.get("/")
def index():
    q = db.query(JobOpening).filter_by(status="open")
    f = {k: request.args.get(k, "") for k in ("q", "department", "location", "work_mode", "exp")}
    jobs = [j for j in q.order_by(JobOpening.created_at.desc()).all() if j.is_open]
    if f["q"]:
        needle = f["q"].lower()
        jobs = [j for j in jobs if needle in (j.title + " " + j.summary + " " + j.department).lower()]
    for key in ("department", "location", "work_mode"):
        if f[key]:
            jobs = [j for j in jobs if getattr(j, key) == f[key]]
    if f["exp"]:
        y = to_int(f["exp"])
        jobs = [j for j in jobs if j.experience_min <= y <= j.experience_max]
    all_open = db.query(JobOpening).filter_by(status="open").all()
    culture = (db.query(ContentBlock).filter_by(page="careers", is_active=True)
               .order_by(ContentBlock.display_order).all())
    return render_template("careers/index.html", jobs=jobs, f=f, culture=culture,
                           departments=sorted({j.department for j in all_open}),
                           locations=sorted({j.location for j in all_open}), total_open=len(all_open))


@bp.route("/<slug>", methods=["GET", "POST"])
def job(slug):
    j = db.query(JobOpening).filter_by(slug=slug).first() or abort(404)
    if not j.is_open and request.method == "GET":
        flash("This position is no longer open. Have a look at our other openings.", "info")
    errors, form = FormErrors(), request.form
    cand = current_user if (current_user.is_authenticated and getattr(current_user, "kind", "") == "candidate") else None
    already = None
    if cand:
        already = db.query(Application).filter_by(job_id=j.id, candidate_id=cand.id).first()
    if request.method == "POST":
        if not j.is_open:
            abort(410)
        app_ = handle_apply(j, form, errors, cand)
        if app_:
            return redirect(url_for("careers.applied", ref=app_.reference_no))
    return render_template("careers/job.html", j=j, errors=errors, form=form, cand=cand, already=already,
                           open_drawer=bool(errors))


@bp.route("/apply", methods=["GET", "POST"])
def general_apply():
    """General application when no suitable opening exists."""
    errors, form = FormErrors(), request.form
    cand = current_user if (current_user.is_authenticated and getattr(current_user, "kind", "") == "candidate") else None
    if request.method == "POST":
        app_ = handle_apply(None, form, errors, cand)
        if app_:
            return redirect(url_for("careers.applied", ref=app_.reference_no))
    return render_template("careers/general_apply.html", errors=errors, form=form, cand=cand)


@bp.get("/applied/<ref>")
def applied(ref):
    a = db.query(Application).filter_by(reference_no=ref).first() or abort(404)
    others = db.query(JobOpening).filter(JobOpening.status == "open", JobOpening.id != (a.job_id or 0)).limit(3).all()
    return render_template("careers/applied.html", a=a, others=others)


def handle_apply(job: JobOpening | None, form, errors: FormErrors, cand: Candidate | None) -> Application | None:
    if honeypot_tripped():
        errors.add("form", "Submission blocked.")
        return None
    if rate_limited("apply", 6):
        errors.add("form", "Too many submissions. Please wait a minute.")
        return None
    use_profile = cand is not None and form.get("use_profile") == "1"
    if use_profile:
        name, email, phone = cand.full_name, cand.email, cand.phone
        location, exp = cand.location, cand.experience_years
        notice, cur_ctc, exp_ctc = cand.notice_days, cand.current_ctc, cand.expected_ctc_target
        linkedin = cand.linkedin_url
        if not (name and phone and cand.resumes):
            errors.add("form", "Please complete your profile (name, phone and CV) before one-click apply.")
            return None
    else:
        require(form, errors, "full_name", "email", "phone", "location", "experience_years", "notice_days")
        name, email, phone = clean(form, "full_name", 160), clean(form, "email", 200), clean(form, "phone", 40)
        location, exp = clean(form, "location", 160), to_float(form.get("experience_years"))
        notice, cur_ctc, exp_ctc = to_int(form.get("notice_days")), to_float(form.get("current_ctc")), to_float(form.get("expected_ctc"))
        linkedin = clean(form, "linkedin_url", 300)
        check_email(email, errors)
        check_phone(phone, errors)
    if not form.get("consent"):
        errors.add("consent", "Please accept the privacy notice.")
    answers = {}
    if job:
        for q in job.questions:
            val = clean(form, f"q_{q.id}", 2000)
            if q.is_required and not val:
                errors.add(f"q_{q.id}", "This question is required.")
            answers[q.question] = val
    cv_path, cv_name = "", ""
    if use_profile and cand.primary_resume:
        cv_path, cv_name = cand.primary_resume.file_path, cand.primary_resume.original_name
    elif not errors:
        from flask import request as rq
        try:
            cv_path, cv_name = save_upload(rq.files.get("cv"), "cvs", ALLOWED_CV)
        except ValueError as exc:
            errors.add("cv", str(exc))
    if errors:
        return None

    a = Application(reference_no=ref_no("APP"), job_id=job.id if job else None, candidate_id=cand.id if cand else None,
                    full_name=name, email=email, phone=phone, location=location, experience_years=exp,
                    notice_days=notice, current_ctc=cur_ctc, expected_ctc=exp_ctc, linkedin_url=linkedin,
                    cv_path=cv_path, cv_name=cv_name, cover_note=clean(form, "cover_note", 1000), answers=answers,
                    consent_at=utcnow(), status="New", status_history=[{"status": "New", "at": utcnow().isoformat()}])
    db.add(a)
    db.commit()
    title = job.title if job else "General application"
    create_lead(ref_no=a.reference_no, type="Application", title=f"{title} - {name}", contact_name=name, email=email,
                phone=phone, source="Careers", related_type="application", related_id=a.id)
    ctx = {"a": a, "job_title": title, "site_url": current_app.config["SITE_URL"]}
    subj, html = render_named("new_application", ctx, "New application: {{ job_title }} – {{ a.full_name }}",
                              render_template("emails/new_application.html", **ctx))
    notify_businessops(subj, html, attachments=[cv_path] if cv_path else [], reply_to=email, meta={"application": a.id})
    subj, html = render_named("application_ack", ctx, "We've received your application ({{ a.reference_no }})",
                              render_template("emails/application_ack.html", **ctx))
    send_email(email, subj, html, meta={"application": a.id})
    if cand:
        enqueue("score_candidate", {"candidate_id": cand.id})
    return a
