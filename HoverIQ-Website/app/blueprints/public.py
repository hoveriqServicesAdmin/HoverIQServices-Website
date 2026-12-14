"""Public website: home, about, leadership, presence, products, services, contact, legal, SEO files."""
from __future__ import annotations

from flask import (Blueprint, Response, abort, current_app, flash, redirect, render_template, request,
                   send_from_directory, url_for)

from ..db import db
from ..forms import FormErrors, check_email, check_phone, clean, require
from ..models import (CaseStudy, ContentBlock, Enquiry, Faq, HeroSlide, Industry, JobOpening, Milestone, Office,
                      Page, Person, Product, Service, Stat)
from ..security import honeypot_tripped, rate_limited
from ..services.leads import create_lead
from ..services.mailer import notify_businessops, render_named, send_email
from ..utils import ref_no, setting

bp = Blueprint("public", __name__)


def blocks(page: str) -> dict[str, list[ContentBlock]]:
    rows = (db.query(ContentBlock).filter_by(page=page, is_active=True)
            .order_by(ContentBlock.display_order).all())
    out: dict[str, list[ContentBlock]] = {}
    for b in rows:
        out.setdefault(b.key, []).append(b)
    return out


def block(page: str, key: str) -> ContentBlock | None:
    return db.query(ContentBlock).filter_by(page=page, key=key, is_active=True).first()


@bp.get("/")
def home():
    open_jobs = db.query(JobOpening).filter_by(status="open").count()
    return render_template(
        "pages/home.html",
        slides=db.query(HeroSlide).filter_by(is_active=True).order_by(HeroSlide.display_order).all(),
        stats=db.query(Stat).filter_by(is_active=True).order_by(Stat.display_order).all(),
        products=db.query(Product).filter_by(is_active=True, is_featured=True).order_by(Product.display_order).all(),
        services=db.query(Service).filter_by(is_active=True).order_by(Service.display_order).all(),
        leaders=db.query(Person).filter_by(is_active=True, is_featured=True).order_by(Person.display_order).all(),
        cases=db.query(CaseStudy).filter_by(is_active=True).all(),
        industries=db.query(Industry).all(),
        b=blocks("home"), open_jobs=open_jobs,
    )


@bp.get("/about")
def about():
    return render_template("pages/about.html", b=blocks("about"),
                           milestones=db.query(Milestone).filter_by(is_active=True).order_by(Milestone.display_order).all(),
                           leaders=db.query(Person).filter_by(is_active=True, group="leadership").order_by(Person.display_order).all(),
                           offices=db.query(Office).filter_by(is_active=True).order_by(Office.display_order).all())


@bp.get("/about/leadership")
def leadership():
    people = db.query(Person).filter_by(is_active=True).order_by(Person.display_order).all()
    leaders = [p for p in people if p.group == "leadership"]
    key = [p for p in people if p.group != "leadership"]
    depts: dict[str, list[Person]] = {}
    for p in key:
        depts.setdefault(p.department or "Team", []).append(p)
    return render_template("pages/leadership.html", leaders=leaders, depts=depts, b=blocks("leadership"))


@bp.get("/about/presence")
def presence():
    offices = db.query(Office).filter_by(is_active=True).order_by(Office.is_headquarters.desc(), Office.display_order).all()
    return render_template("pages/presence.html", offices=offices, b=blocks("presence"))


@bp.get("/products")
def products():
    industry = request.args.get("industry", "")
    q = db.query(Product).filter_by(is_active=True)
    inds = db.query(Industry).all()
    if industry:
        ind = next((i for i in inds if i.slug == industry), None)
        if ind:
            q = q.filter_by(industry_id=ind.id)
    return render_template("pages/products.html", products=q.order_by(Product.display_order).all(),
                           industries=inds, active=industry, b=blocks("products"))


@bp.get("/products/<slug>")
def product_detail(slug):
    p = db.query(Product).filter_by(slug=slug, is_active=True).first() or abort(404)
    faqs = db.query(Faq).filter_by(scope=f"product:{slug}", is_active=True).order_by(Faq.display_order).all()
    others = db.query(Product).filter(Product.id != p.id, Product.is_active.is_(True)).order_by(Product.display_order).all()
    return render_template("pages/product_detail.html", p=p, faqs=faqs, others=others)


@bp.get("/services")
def services():
    return render_template("pages/services.html",
                           services=db.query(Service).filter_by(is_active=True).order_by(Service.display_order).all(),
                           b=blocks("services"))


@bp.get("/services/<slug>")
def service_detail(slug):
    s = db.query(Service).filter_by(slug=slug, is_active=True).first() or abort(404)
    case = db.query(CaseStudy).filter_by(service_id=s.id, is_active=True).first()
    faqs = db.query(Faq).filter_by(scope=f"service:{slug}", is_active=True).all()
    others = db.query(Service).filter(Service.id != s.id, Service.is_active.is_(True)).order_by(Service.display_order).all()
    return render_template("pages/service_detail.html", s=s, case=case, faqs=faqs, others=others)


@bp.route("/contact", methods=["GET", "POST"])
def contact():
    offices = db.query(Office).filter_by(is_active=True).order_by(Office.is_headquarters.desc()).all()
    interests = ([f"Product: {p.name}" for p in db.query(Product).filter_by(is_active=True).order_by(Product.display_order)]
                 + [f"Service: {s.name}" for s in db.query(Service).filter_by(is_active=True).order_by(Service.display_order)]
                 + ["Custom product development", "Partnership", "Other"])
    errors, form = FormErrors(), request.form
    if request.method == "POST":
        if honeypot_tripped():
            return redirect(url_for("public.contact", sent=1))
        if rate_limited("contact", 5):
            flash("Too many submissions. Please try again in a minute.", "error")
            return redirect(url_for("public.contact"))
        require(form, errors, "name", "email", "message")
        check_email(clean(form, "email"), errors)
        check_phone(clean(form, "phone"), errors)
        if not form.get("consent"):
            errors.add("consent", "Please accept the privacy notice.")
        if not errors:
            enquiry = submit_enquiry(source=clean(form, "source", 40) or "contact", name=clean(form, "name", 160),
                                     email=clean(form, "email", 200), phone=clean(form, "phone", 40),
                                     company=clean(form, "company", 200), interest=clean(form, "interest", 200),
                                     message=clean(form, "message", 5000), page_url=request.referrer or request.url)
            if request.form.get("_inline"):
                flash(f"Thanks, we've received your message ({enquiry.ref_no}). We'll reply within one business day.", "success")
                return redirect((request.referrer or url_for("public.home")) + "#enquiry")
            return redirect(url_for("public.contact", sent=enquiry.ref_no))
    return render_template("pages/contact.html", offices=offices, interests=interests, errors=errors, form=form,
                           sent=request.args.get("sent"), preselect=request.args.get("interest", ""))


def submit_enquiry(*, source, name, email, phone="", company="", interest="", message="", page_url="",
                   client_company_id=None, client_user_id=None) -> Enquiry:
    e = Enquiry(ref_no=ref_no("ENQ"), source=source, name=name, email=email, phone=phone, company=company,
                interest=interest, message=message, page_url=page_url[:400], client_company_id=client_company_id,
                client_user_id=client_user_id)
    db.add(e)
    db.commit()
    create_lead(ref_no=e.ref_no, type="Chat" if source == "chat" else "Enquiry", title=interest or message[:80],
                company_name=company, contact_name=name, email=email, phone=phone, product=interest,
                source=source.title(), related_type="enquiry", related_id=e.id, client_company_id=client_company_id)
    ctx = {"e": e, "site_url": current_app.config["SITE_URL"]}
    tag = "Chat" if source == "chat" else "Enquiry"
    subj, html = render_named("new_enquiry", ctx | {"tag": tag},
                              "[{{ tag }}] {{ e.interest or 'General' }} - {{ e.company or e.name }} - {{ e.ref_no }}",
                              render_template("emails/new_enquiry.html", **ctx, tag=tag))
    notify_businessops(subj, html, reply_to=email, meta={"enquiry": e.id})
    subj, html = render_named("enquiry_ack", ctx, "We've received your message ({{ e.ref_no }})",
                              render_template("emails/enquiry_ack.html", **ctx))
    send_email(email, subj, html, meta={"enquiry": e.id})
    return e


@bp.get("/legal/<slug>")
def page(slug):
    p = db.query(Page).filter_by(slug=slug, is_active=True).first() or abort(404)
    return render_template("pages/page.html", p=p)


@bp.get("/media/<path:filename>")
def media(filename):
    return send_from_directory(current_app.config["MEDIA_ROOT"], filename, max_age=86400 * 30)


@bp.get("/robots.txt")
def robots():
    body = f"User-agent: *\nDisallow: /admin\nDisallow: /clients\nDisallow: /careers/me\nDisallow: /api\n" \
           f"Sitemap: {current_app.config['SITE_URL']}/sitemap.xml\n"
    return Response(body, mimetype="text/plain")


@bp.get("/sitemap.xml")
def sitemap():
    base = current_app.config["SITE_URL"].rstrip("/")
    urls = ["/", "/about", "/about/leadership", "/about/presence", "/products", "/services", "/careers", "/contact"]
    urls += [f"/products/{p.slug}" for p in db.query(Product).filter_by(is_active=True)]
    urls += [f"/services/{s.slug}" for s in db.query(Service).filter_by(is_active=True)]
    urls += [f"/careers/{j.slug}" for j in db.query(JobOpening).filter_by(status="open")]
    urls += [f"/legal/{p.slug}" for p in db.query(Page).filter_by(is_active=True)]
    xml = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    xml += [f"<url><loc>{base}{u}</loc></url>" for u in urls]
    xml.append("</urlset>")
    return Response("\n".join(xml), mimetype="application/xml")


@bp.app_context_processor
def footer_ctx():
    return {"footer_offices": db.query(Office).filter_by(is_active=True, is_headquarters=True).all(),
            "company_name": setting("company.name", "HoverIQ")}
