"""Candidate portal: sign up / in, 5-step profile wizard, dashboard, applications, privacy controls."""
from __future__ import annotations

import json
from datetime import date

from flask import Blueprint, Response, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_user, logout_user
from werkzeug.security import check_password_hash, generate_password_hash

from ..db import db, utcnow
from ..forms import FormErrors, check_email, check_password, clean, require, to_float, to_int
from ..models import (Application, Candidate, CandidateResume, CandidateSkill, Certification, Education,
                      JobOpening, MatchScore, Skill, WorkHistory)
from ..security import audit, candidate_required, rate_limited
from ..services.jobs import enqueue
from ..services.resume import compute_completeness
from ..utils import ALLOWED_CV, save_upload

bp = Blueprint("candidate", __name__)

STEPS = [("resume", "Resume"), ("basics", "Basics"), ("skills", "Skills"), ("experience", "Experience"),
         ("preferences", "Preferences")]


@bp.route("/join", methods=["GET", "POST"])
def join():
    errors, form = FormErrors(), request.form
    if request.method == "POST":
        if rate_limited("cand-join", 5):
            errors.add("form", "Too many attempts. Please wait a minute.")
        require(form, errors, "full_name", "email", "password")
        email = clean(form, "email", 200).lower()
        check_email(email, errors)
        check_password(form.get("password", ""), errors)
        if not form.get("consent"):
            errors.add("consent", "Please accept the privacy notice.")
        if not errors and db.query(Candidate).filter_by(email=email).first():
            errors.add("email", "An account with this email already exists. Please sign in.")
        if not errors:
            c = Candidate(email=email, full_name=clean(form, "full_name", 160),
                          password_hash=generate_password_hash(form["password"]), consent_at=utcnow())
            db.add(c)
            db.commit()
            login_user(c)
            flash("Welcome! Start by uploading your resume. We'll pre-fill the rest.", "success")
            return redirect(url_for("candidate.wizard", step="resume"))
    return render_template("candidate/join.html", errors=errors, form=form)


@bp.route("/login", methods=["GET", "POST"])
def login():
    error = ""
    if request.method == "POST":
        if rate_limited("cand-login", 10):
            error = "Too many attempts. Please wait a minute."
        else:
            c = db.query(Candidate).filter_by(email=clean(request.form, "email").lower()).first()
            if c and c.password_hash and check_password_hash(c.password_hash, request.form.get("password", "")):
                login_user(c, remember=bool(request.form.get("remember")))
                c.last_active_at = utcnow()
                db.commit()
                nxt = request.args.get("next", "")
                return redirect(nxt if nxt.startswith("/") else url_for("candidate.dashboard"))
            error = "Email or password is incorrect."
    return render_template("candidate/login.html", error=error)


@bp.get("/logout")
def logout():
    logout_user()
    return redirect(url_for("careers.index"))


@bp.get("/")
@candidate_required
def dashboard():
    c: Candidate = current_user
    apps = db.query(Application).filter_by(candidate_id=c.id).order_by(Application.created_at.desc()).all()
    applied_ids = {a.job_id for a in apps}
    recs = (db.query(MatchScore).join(JobOpening).filter(MatchScore.candidate_id == c.id, JobOpening.status == "open",
                                                         MatchScore.excluded_reason == "")
            .order_by(MatchScore.total.desc()).limit(6).all())
    recs = [r for r in recs if r.job_id not in applied_ids][:4]
    return render_template("candidate/dashboard.html", c=c, apps=apps, recs=recs, steps=STEPS)


@bp.route("/profile/<step>", methods=["GET", "POST"])
@candidate_required
def wizard(step):
    c: Candidate = current_user
    keys = [s[0] for s in STEPS]
    if step not in keys:
        return redirect(url_for("candidate.wizard", step="resume"))
    errors, form = FormErrors(), request.form
    if request.method == "POST":
        handler = globals()[f"_save_{step}"]
        handler(c, form, errors)
        if not errors:
            c.profile_completeness = compute_completeness(c)
            c.last_active_at = utcnow()
            db.commit()
            enqueue("score_candidate", {"candidate_id": c.id})
            idx = keys.index(step)
            if request.form.get("_stay"):
                return redirect(url_for("candidate.wizard", step=step))
            if idx + 1 < len(keys):
                return redirect(url_for("candidate.wizard", step=keys[idx + 1]))
            flash("Your profile is saved. We'll match you to suitable openings.", "success")
            return redirect(url_for("candidate.dashboard"))
    skills = db.query(Skill).order_by(Skill.name).all()
    return render_template("candidate/wizard.html", c=c, step=step, steps=STEPS, errors=errors, form=form,
                           skills=skills, idx=keys.index(step))


def _save_resume(c: Candidate, form, errors: FormErrors) -> None:
    f = request.files.get("cv")
    if form.get("_skip"):
        return
    if not f or not f.filename:
        if not c.resumes:
            errors.add("cv", "Please upload your resume, or choose 'Skip for now'.")
        return
    try:
        path, name = save_upload(f, "cvs", ALLOWED_CV)
    except ValueError as exc:
        errors.add("cv", str(exc))
        return
    for r in c.resumes:
        r.is_primary = False
    res = CandidateResume(candidate_id=c.id, file_path=path, original_name=name, is_primary=True)
    db.add(res)
    db.commit()
    enqueue("parse_resume", {"resume_id": res.id})
    flash("Resume uploaded. We're reading it and pre-filling your profile.", "success")


def _save_basics(c: Candidate, form, errors: FormErrors) -> None:
    require(form, errors, "full_name", "phone", "location")
    if errors:
        return
    for f, n in (("full_name", 160), ("headline", 200), ("phone", 40), ("location", 160), ("linkedin_url", 300),
                 ("github_url", 300), ("portfolio_url", 300), ("summary", 3000)):
        setattr(c, f, clean(form, f, n))


def _save_skills(c: Candidate, form, errors: FormErrors) -> None:
    try:
        rows = json.loads(form.get("skills_json") or "[]")
    except ValueError:
        errors.add("skills", "Could not read the skills list.")
        return
    keep = {}
    for r in rows:
        name = str(r.get("name", "")).strip()[:80]
        if not name:
            continue
        skill = db.query(Skill).filter(Skill.name.ilike(name)).first()
        if not skill:
            skill = Skill(name=name, category="Candidate-added")
            db.add(skill)
            db.flush()
        keep[skill.id] = (max(1, min(4, to_int(r.get("proficiency"), 2))), max(0.0, min(40.0, to_float(r.get("years"), 1))))
    for cs in list(c.skills):
        if cs.skill_id not in keep:
            c.skills.remove(cs)
    have = {cs.skill_id: cs for cs in c.skills}
    for sid, (prof, yrs) in keep.items():
        cs = have.get(sid) or CandidateSkill(skill_id=sid, last_used_year=date.today().year)
        cs.proficiency, cs.years = prof, yrs
        if sid not in have:
            c.skills.append(cs)
    if len(keep) < 3:
        flash("Tip: add at least 3 skills for better job matches.", "info")


def _parse_month(value: str):
    try:
        return date.fromisoformat(value + "-01") if len(value) == 7 else date.fromisoformat(value)
    except ValueError:
        return None


def _save_experience(c: Candidate, form, errors: FormErrors) -> None:
    try:
        jobs = json.loads(form.get("work_json") or "[]")
        edu = json.loads(form.get("edu_json") or "[]")
        certs = json.loads(form.get("cert_json") or "[]")
    except ValueError:
        errors.add("form", "Could not read the form.")
        return
    c.work_history.clear()
    c.education.clear()
    c.certifications.clear()
    months = 0
    for w in jobs:
        if not (w.get("company") or w.get("title")):
            continue
        s, e = _parse_month(w.get("start", "")), _parse_month(w.get("end", "")) if w.get("end") else None
        c.work_history.append(WorkHistory(company=str(w.get("company", ""))[:160], title=str(w.get("title", ""))[:160],
                                          start_date=s, end_date=e, location=str(w.get("location", ""))[:160],
                                          description=str(w.get("description", ""))[:4000],
                                          skills_used=str(w.get("skills_used", ""))[:400]))
        if s:
            end = e or date.today()
            months += max(0, (end.year - s.year) * 12 + end.month - s.month + 1)
    for ed in edu:
        if ed.get("institution"):
            c.education.append(Education(institution=str(ed["institution"])[:200],
                                         qualification=str(ed.get("qualification", ""))[:200], year=str(ed.get("year", ""))[:10]))
    for ce in certs:
        if ce.get("name"):
            c.certifications.append(Certification(name=str(ce["name"])[:200], issuer=str(ce.get("issuer", ""))[:160],
                                                  year=str(ce.get("year", ""))[:10]))
    if months:
        c.total_experience_months = months   # computed from dates, never typed


def _save_preferences(c: Candidate, form, errors: FormErrors) -> None:
    c.current_ctc = to_float(form.get("current_ctc"))
    c.expected_ctc_min = to_float(form.get("expected_ctc_min"))
    c.expected_ctc_target = to_float(form.get("expected_ctc_target"))
    if c.expected_ctc_min and c.expected_ctc_target and c.expected_ctc_min > c.expected_ctc_target:
        errors.add("expected_ctc_min", "Minimum cannot be higher than your target.")
    c.ctc_currency = clean(form, "ctc_currency", 5) or "INR"
    c.salary_negotiable = form.get("salary_negotiable") == "1"
    c.notice_days = to_int(form.get("notice_days"), 30)
    c.preferred_locations = clean(form, "preferred_locations", 300)
    c.work_mode_pref = clean(form, "work_mode_pref", 20) or "any"
    c.open_to_relocate = form.get("open_to_relocate") == "1"
    c.in_talent_pool = form.get("in_talent_pool") == "1"
    if not c.total_experience_months and form.get("total_years"):
        c.total_experience_months = int(to_float(form.get("total_years")) * 12)


@bp.post("/applications/<int:app_id>/withdraw")
@candidate_required
def withdraw(app_id):
    a = db.get(Application, app_id)
    if a and a.candidate_id == current_user.id and a.status not in {"Hired", "Withdrawn"}:
        a.status = "Withdrawn"
        a.status_history = (a.status_history or []) + [{"status": "Withdrawn", "at": utcnow().isoformat()}]
        db.commit()
        flash("Application withdrawn.", "info")
    return redirect(url_for("candidate.dashboard"))


@bp.get("/privacy/export")
@candidate_required
def export_data():
    c: Candidate = current_user
    data = {
        "profile": {k: getattr(c, k) for k in ("email", "full_name", "headline", "phone", "location", "linkedin_url",
                                               "summary", "total_experience_months", "current_ctc", "expected_ctc_min",
                                               "expected_ctc_target", "notice_days", "preferred_locations")},
        "skills": [{"name": s.skill.name, "proficiency": s.proficiency, "years": s.years} for s in c.skills],
        "work_history": [{"company": w.company, "title": w.title, "start": str(w.start_date), "end": str(w.end_date)}
                         for w in c.work_history],
        "applications": [{"ref": a.reference_no, "job": a.job.title if a.job else "General", "status": a.status}
                         for a in db.query(Application).filter_by(candidate_id=c.id)],
    }
    audit("candidate_export", "candidate", c.id)
    return Response(json.dumps(data, indent=2, default=str), mimetype="application/json",
                    headers={"Content-Disposition": "attachment; filename=my-hoveriq-data.json"})


@bp.post("/privacy/delete")
@candidate_required
def delete_account():
    c: Candidate = current_user
    if request.form.get("confirm") != "DELETE":
        flash("Type DELETE to confirm.", "error")
        return redirect(url_for("candidate.dashboard"))
    cid = c.id
    for a in db.query(Application).filter_by(candidate_id=cid):
        a.candidate_id = None
    db.query(MatchScore).filter_by(candidate_id=cid).delete()
    logout_user()
    db.delete(db.get(Candidate, cid))
    db.commit()
    audit("candidate_deleted", "candidate", cid)
    flash("Your profile has been deleted.", "info")
    return redirect(url_for("careers.index"))
