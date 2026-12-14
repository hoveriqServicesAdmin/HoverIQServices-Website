"""Client portal: company accounts, gated product content, demo booking, enquiries, estimate studio."""
from __future__ import annotations

import json
import time
from datetime import date

from flask import (Blueprint, Response, abort, current_app, flash, jsonify, redirect, render_template, request,
                   send_file, stream_with_context, url_for)
from flask_login import current_user, login_user, logout_user
from werkzeug.security import check_password_hash, generate_password_hash

from ..db import db
from ..forms import FormErrors, check_email, check_password, check_phone, clean, is_free_mail, require, to_int
from ..models import (ClientCompany, ClientUser, CurrencyRate, DemoRequest, Enquiry, Estimate, EstimateEvent, Lead,
                      Product, Requirement)
from ..security import audit, client_required, rate_limited
from ..services.estimator import runner
from ..services.jobs import enqueue
from ..services.leads import create_lead
from ..services.mailer import notify_businessops, render_named, send_email
from ..utils import ALLOWED_REQ, lakh, private_file, ref_no, save_upload
from .public import submit_enquiry

bp = Blueprint("client", __name__)

INDUSTRIES = ["Retail and eCommerce", "Pharmacy and healthcare", "Diagnostics", "Aviation", "Supply chain and logistics",
              "Banking and finance", "Education", "Media and entertainment", "Astrology and wellness", "Manufacturing",
              "Government", "Other"]
STATES = ["Andhra Pradesh", "Assam", "Bihar", "Chhattisgarh", "Delhi", "Goa", "Gujarat", "Haryana", "Himachal Pradesh",
          "Jharkhand", "Karnataka", "Kerala", "Madhya Pradesh", "Maharashtra", "Odisha", "Punjab", "Rajasthan",
          "Tamil Nadu", "Telangana", "Uttar Pradesh", "Uttarakhand", "West Bengal", "Other"]
PRODUCT_TYPES = ["Web application", "Mobile app", "eCommerce platform", "Healthcare app", "Data platform",
                 "AI / agentic", "Enterprise portal", "Other"]
SLOTS = ["10:00 to 11:00 IST", "11:30 to 12:30 IST", "14:00 to 15:00 IST", "16:00 to 17:00 IST", "18:00 to 19:00 IST"]


# ------------------------------------------------------------------ accounts
@bp.route("/join", methods=["GET", "POST"])
def join():
    if not current_app.config["FEATURE_CLIENT_PORTAL"]:
        abort(404)
    errors, form = FormErrors(), request.form
    if request.method == "POST":
        if rate_limited("client-join", 5):
            errors.add("form", "Too many attempts. Please wait a minute.")
        require(form, errors, "company", "name", "email", "password", "country")
        email = clean(form, "email", 200).lower()
        check_email(email, errors)
        check_phone(clean(form, "phone"), errors)
        check_password(form.get("password", ""), errors)
        if current_app.config["BLOCK_FREE_EMAIL_FOR_CLIENTS"] and is_free_mail(email):
            errors.add("email", "Please use your work email address.")
        if not form.get("consent"):
            errors.add("consent", "Please accept the terms and privacy notice.")
        if not errors and db.query(ClientUser).filter_by(email=email).first():
            errors.add("email", "This email is already registered. Please sign in.")
        if not errors:
            status = "pending" if current_app.config["CLIENT_APPROVAL_REQUIRED"] else "approved"
            co = ClientCompany(name=clean(form, "company", 200), industry=clean(form, "industry", 120),
                               country=clean(form, "country", 80), state=clean(form, "state", 80),
                               gstin=clean(form, "gstin", 20).upper(), website=clean(form, "website", 200), status=status)
            db.add(co)
            db.flush()
            u = ClientUser(company_id=co.id, email=email, name=clean(form, "name", 160),
                           designation=clean(form, "designation", 120), phone=clean(form, "phone", 40),
                           password_hash=generate_password_hash(form["password"]), role="admin")
            db.add(u)
            db.commit()
            notify_businessops(f"[New client] {co.name} registered ({u.name}, {u.email})",
                               render_template("emails/new_client.html", co=co, u=u), reply_to=u.email)
            login_user(u)
            flash(f"Welcome to HoverIQ, {u.name.split()[0]}.", "success")
            return redirect(url_for("client.dashboard"))
    return render_template("client/join.html", errors=errors, form=form, industries=INDUSTRIES, states=STATES)


@bp.route("/login", methods=["GET", "POST"])
def login():
    error = ""
    if request.method == "POST":
        if rate_limited("client-login", 10):
            error = "Too many attempts. Please wait a minute."
        else:
            u = db.query(ClientUser).filter_by(email=clean(request.form, "email").lower()).first()
            if u and check_password_hash(u.password_hash, request.form.get("password", "")):
                if u.company.status == "blocked":
                    error = "This account is disabled. Please contact HoverIQ."
                else:
                    login_user(u, remember=bool(request.form.get("remember")))
                    nxt = request.args.get("next", "")
                    return redirect(nxt if nxt.startswith("/") else url_for("client.dashboard"))
            else:
                error = "Email or password is incorrect."
    return render_template("client/login.html", error=error)


@bp.get("/logout")
def logout():
    logout_user()
    return redirect(url_for("public.home"))


# ------------------------------------------------------------------ dashboard
@bp.get("/")
@client_required
def dashboard():
    u: ClientUser = current_user
    cid = u.company_id
    estimates = (db.query(Estimate).filter_by(company_id=cid).order_by(Estimate.created_at.desc()).all())
    demos = db.query(DemoRequest).filter_by(company_id=cid).order_by(DemoRequest.created_at.desc()).all()
    enquiries = db.query(Enquiry).filter_by(client_company_id=cid).order_by(Enquiry.created_at.desc()).all()
    leads = {(l.related_type, l.related_id): l for l in db.query(Lead).filter_by(client_company_id=cid)}
    products = db.query(Product).filter_by(is_active=True).order_by(Product.display_order).all()
    return render_template("client/dashboard.html", u=u, estimates=estimates, demos=demos, enquiries=enquiries,
                           leads=leads, products=products)


@bp.get("/products/<slug>")
@client_required
def product(slug):
    p = db.query(Product).filter_by(slug=slug, is_active=True).first() or abort(404)
    return render_template("client/product.html", p=p)


@bp.route("/demo", methods=["GET", "POST"])
@client_required
def demo():
    u: ClientUser = current_user
    products = db.query(Product).filter_by(is_active=True).order_by(Product.display_order).all()
    errors, form = FormErrors(), request.form
    if request.method == "POST":
        chosen = request.form.getlist("products")
        if not chosen:
            errors.add("products", "Choose at least one product.")
        require(form, errors, "preferred_date", "preferred_slot")
        try:
            pdate = date.fromisoformat(form.get("preferred_date", ""))
            if pdate < date.today():
                errors.add("preferred_date", "Choose a future date.")
        except ValueError:
            pdate = None
            errors.add("preferred_date", "Choose a date.")
        if not errors:
            d = DemoRequest(ref_no=ref_no("DEMO"), company_id=u.company_id, user_id=u.id, products=", ".join(chosen),
                            preferred_date=pdate, preferred_slot=clean(form, "preferred_slot", 60),
                            attendees=max(1, to_int(form.get("attendees"), 1)), focus=clean(form, "focus", 3000))
            db.add(d)
            db.commit()
            create_lead(ref_no=d.ref_no, type="Demo", title=f"Demo: {d.products}", company_name=u.company.name,
                        contact_name=u.name, email=u.email, phone=u.phone, product=d.products, source="Client portal",
                        related_type="demo", related_id=d.id, client_company_id=u.company_id)
            ctx = {"d": d, "u": u, "site_url": current_app.config["SITE_URL"]}
            subj, html = render_named("new_demo", ctx, "[Demo] {{ d.products }} – {{ u.company.name }} – {{ u.name }}",
                                      render_template("emails/new_demo.html", **ctx))
            notify_businessops(subj, html, reply_to=u.email, meta={"demo": d.id})
            subj, html = render_named("demo_ack", ctx, "Your HoverIQ demo request {{ d.ref_no }}",
                                      render_template("emails/demo_ack.html", **ctx))
            send_email(u.email, subj, html, meta={"demo": d.id})
            flash(f"Demo requested ({d.ref_no}). Download the calendar hold below; we'll confirm the exact time.", "success")
            return redirect(url_for("client.dashboard", _anchor="demos"))
    return render_template("client/demo.html", products=products, errors=errors, form=form, slots=SLOTS,
                           preselect=request.args.get("product", ""), today=date.today().isoformat())


@bp.get("/demo/<int:demo_id>.ics")
@client_required
def demo_ics(demo_id):
    d = db.get(DemoRequest, demo_id)
    if not d or d.company_id != current_user.company_id:
        abort(404)
    hour = int(d.preferred_slot[:2]) if d.preferred_slot[:2].isdigit() else 11
    minute = int(d.preferred_slot[3:5]) if d.preferred_slot[3:5].isdigit() else 0
    start = f"{d.preferred_date:%Y%m%d}T{hour:02d}{minute:02d}00"
    end = f"{d.preferred_date:%Y%m%d}T{hour + 1:02d}{minute:02d}00"
    ics = "\r\n".join([
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//HoverIQ//Demo//EN", "BEGIN:VEVENT",
        f"UID:{d.ref_no}@hoveriq.co.in", f"DTSTART;TZID=Asia/Kolkata:{start}", f"DTEND;TZID=Asia/Kolkata:{end}",
        f"SUMMARY:HoverIQ demo: {d.products} (to be confirmed)",
        f"DESCRIPTION:Reference {d.ref_no}. HoverIQ will confirm the time and send the meeting link.",
        "END:VEVENT", "END:VCALENDAR", ""])
    return Response(ics, mimetype="text/calendar", headers={"Content-Disposition": f"attachment; filename={d.ref_no}.ics"})


@bp.route("/ask", methods=["POST"])
@client_required
def ask():
    u: ClientUser = current_user
    msg = clean(request.form, "message", 5000)
    if not msg:
        flash("Please type your question.", "error")
        return redirect(url_for("client.dashboard"))
    e = submit_enquiry(source="portal", name=u.name, email=u.email, phone=u.phone, company=u.company.name,
                       interest=clean(request.form, "interest", 200) or "Client question", message=msg,
                       page_url=request.referrer or "", client_company_id=u.company_id, client_user_id=u.id)
    flash(f"Question sent ({e.ref_no}). Our team will reply by email.", "success")
    return redirect(url_for("client.dashboard", _anchor="requests"))


# ------------------------------------------------------------------ estimate studio
@bp.get("/estimate")
@client_required
def studio():
    return render_template("client/studio.html", product_types=PRODUCT_TYPES, est=None,
                           currencies=db.query(CurrencyRate).all())


@bp.post("/estimate")
@client_required
def start_estimate():
    u: ClientUser = current_user
    if u.company.status == "pending":
        return jsonify(error="Your company account is awaiting approval by HoverIQ."), 403
    if rate_limited("estimate", 6):
        return jsonify(error="Please wait a minute before starting another estimate."), 429
    text = clean(request.form, "text", current_app.config["LLM_MAX_INPUT_CHARS"])
    fpath, fname = "", ""
    if request.files.get("document") and request.files["document"].filename:
        try:
            fpath, fname = save_upload(request.files["document"], "requirements", ALLOWED_REQ)
        except ValueError as exc:
            return jsonify(error=str(exc)), 400
    if len(text.split()) < 8 and not fpath:
        return jsonify(error="Please describe your product in a few sentences (or upload a document)."), 400
    guided = {"product_type": clean(request.form, "product_type", 60),
              "platforms": request.form.getlist("platforms"),
              "expected_users": clean(request.form, "expected_users", 60),
              "integrations": clean(request.form, "integrations", 300),
              "target_launch": clean(request.form, "target_launch", 30),
              "budget_range": clean(request.form, "budget_range", 60)}
    req = Requirement(company_id=u.company_id, user_id=u.id, title=clean(request.form, "title", 200) or "New product",
                      text=text, file_path=fpath, file_name=fname, guided=guided)
    db.add(req)
    db.flush()
    est = Estimate(ref_no=ref_no("EST"), version=1, requirement_id=req.id, company_id=u.company_id, user_id=u.id,
                   status="queued", options={"maintenance_years": 1, "squads": 1,
                                             "currency": clean(request.form, "currency", 5) or "INR"})
    db.add(est)
    db.commit()
    audit("estimate_started", "estimate", est.id, est.ref_no)
    enqueue("run_estimate", {"estimate_id": est.id}, max_attempts=1)
    return jsonify(id=est.id, ref=est.ref_no, stream=url_for("client.stream", est_id=est.id),
                   view=url_for("client.estimate", est_id=est.id))


def _own_estimate(est_id: int) -> Estimate:
    est = db.get(Estimate, est_id)
    if not est or est.company_id != current_user.company_id:
        abort(404)
    return est


@bp.get("/estimate/<int:est_id>")
@client_required
def estimate(est_id):
    est = _own_estimate(est_id)
    versions = db.query(Estimate).filter_by(ref_no=est.ref_no).order_by(Estimate.version).all()
    return render_template("client/studio.html", product_types=PRODUCT_TYPES, est=est, versions=versions,
                           currencies=db.query(CurrencyRate).all())


@bp.get("/estimate/<int:est_id>/stream")
@client_required
def stream(est_id):
    """Server-Sent Events: replays from Last-Event-ID so a refresh never loses progress."""
    _own_estimate(est_id)
    last = to_int(request.headers.get("Last-Event-ID") or request.args.get("after"), 0)

    @stream_with_context
    def gen():
        nonlocal last
        started = time.time()
        yield "retry: 2000\n\n"
        while time.time() - started < 600:
            db.rollback()  # end the read transaction so new rows become visible
            rows = (db.query(EstimateEvent).filter(EstimateEvent.estimate_id == est_id, EstimateEvent.seq > last)
                    .order_by(EstimateEvent.seq).limit(200).all())
            for ev in rows:
                last = ev.seq
                data = json.dumps({"seq": ev.seq, "kind": ev.kind, "step": ev.step, "percent": ev.percent,
                                   **(ev.payload or {})}, default=str)
                yield f"id: {ev.seq}\nevent: progress\ndata: {data}\n\n"
                if ev.kind in {"done", "error"}:
                    return
            if not rows:
                yield ": keep-alive\n\n"
            time.sleep(0.35)

    return Response(gen(), mimetype="text/event-stream",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@bp.get("/estimate/<int:est_id>/data")
@client_required
def estimate_data(est_id):
    est = _own_estimate(est_id)
    return jsonify(status=est.status, engine=est.engine, backlog=est.backlog, plan=est.plan, totals=est.totals,
                   options=est.options, ref=est.ref_no, version=est.version,
                   valid_until=est.valid_until.isoformat() if est.valid_until else None,
                   pdf=url_for("client.pdf", est_id=est.id) if est.pdf_path else None)


@bp.post("/estimate/<int:est_id>/recalc")
@client_required
def recalc(est_id):
    est = _own_estimate(est_id)
    opts = request.get_json(silent=True) or {}
    clean_opts = {"excluded": [str(x) for x in opts.get("excluded", [])][:500],
                  "maintenance_years": max(0, min(3, to_int(opts.get("maintenance_years"), 1))),
                  "squads": max(1, min(3, to_int(opts.get("squads"), 1))),
                  "currency": str(opts.get("currency", "INR"))[:5]}
    res = runner.recalc(est, clean_opts)
    return jsonify(plan=res["plan"], totals=res["totals"], options=clean_opts)


@bp.post("/estimate/<int:est_id>/version")
@client_required
def save_version(est_id):
    est = _own_estimate(est_id)
    opts = request.get_json(silent=True) or {}
    new = runner.save_version(est, {"excluded": opts.get("excluded", []),
                                    "maintenance_years": to_int(opts.get("maintenance_years"), 1),
                                    "squads": to_int(opts.get("squads"), 1), "currency": opts.get("currency", "INR")})
    notify_businessops(f"[Estimate] {new.ref_no} v{new.version} updated by {current_user.company.name}",
                       render_template("emails/new_estimate.html", est=new, lakh=lakh,
                                       site_url=current_app.config["SITE_URL"]), attachments=[new.pdf_path])
    return jsonify(url=url_for("client.estimate", est_id=new.id), version=new.version)


@bp.get("/estimate/<int:est_id>/pdf")
@client_required
def pdf(est_id):
    est = _own_estimate(est_id)
    if not est.pdf_path:
        abort(404)
    audit("estimate_pdf_download", "estimate", est.id, est.ref_no)
    return send_file(private_file(est.pdf_path), mimetype="application/pdf", as_attachment=True,
                     download_name=f"HoverIQ-{est.ref_no}-v{est.version}.pdf")


@bp.post("/estimate/<int:est_id>/email")
@client_required
def email_me(est_id):
    est = _own_estimate(est_id)
    ctx = {"est": est, "lakh": lakh, "site_url": current_app.config["SITE_URL"]}
    subj, html = render_named("estimate_ack", ctx, "Your HoverIQ estimate {{ est.ref_no }}",
                              render_template("emails/estimate_ack.html", **ctx))
    send_email(current_user.email, subj, html, attachments=[est.pdf_path] if est.pdf_path else [])
    return jsonify(ok=True, message=f"Sent to {current_user.email}")


@bp.post("/estimate/<int:est_id>/proposal")
@client_required
def request_proposal(est_id):
    est = _own_estimate(est_id)
    u = current_user
    note = clean(request.form if request.form else (request.get_json(silent=True) or {}), "note", 3000)
    lead = db.query(Lead).filter_by(related_type="estimate_req", related_id=est.requirement_id).first()
    if lead and lead.status == "New":
        lead.status = "Contacted"
        db.commit()
    notify_businessops(f"[Proposal request] {est.ref_no} v{est.version} – {u.company.name}",
                       f"<p><b>{u.name}</b> ({u.email}, {u.phone}) asked for a formal proposal for estimate "
                       f"<b>{est.ref_no} v{est.version}</b>.</p><p>{note}</p>",
                       attachments=[est.pdf_path] if est.pdf_path else [], reply_to=u.email)
    return jsonify(ok=True, message="Thanks! Our team will prepare a formal proposal and contact you.")
