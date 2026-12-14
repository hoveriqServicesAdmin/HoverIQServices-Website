"""Client portal, demo requests, estimator (rule-based fallback), costing, PDF and business desk."""

from app.models import DemoRequest, EmailLog, Estimate, EstimateEvent, Lead
from app.services.estimator import planner, rules

from .conftest import join_client, login_admin

REQ = """Patient app
- Patients can register and log in with OTP
- Patients can search doctors and book appointment slots
- Patients pay online using UPI
- Patients receive SMS reminders
- Patients can view lab reports
Admin portal
- Admin can manage doctors
- Admin can view daily bookings dashboard and export reports
- Integrate with our lab system via API
- Nice to have: video consultation in phase 2"""


def test_client_join_and_dashboard(client, db):
    r = join_client(client)
    assert r.status_code == 302
    assert client.get("/clients/").status_code == 200
    assert db.query(EmailLog).filter(EmailLog.subject.like("[New client]%")).count() == 1


def test_client_pages_require_login(client):
    r = client.get("/clients/estimate")
    assert r.status_code == 302 and "/clients/login" in r.headers["Location"]


def test_demo_request_emails_businessops(client, db):
    join_client(client)
    r = client.post("/clients/demo", data={"products": ["Patholab"], "preferred_date": "2099-01-15",
                                           "preferred_slot": "11:30 to 12:30 IST", "attendees": "3"})
    assert r.status_code == 302
    d = db.query(DemoRequest).one()
    assert db.query(Lead).filter_by(type="Demo").count() == 1
    assert any("[Demo] Patholab" in m.subject for m in db.query(EmailLog).all())
    assert client.get(f"/clients/demo/{d.id}.ics").data.startswith(b"BEGIN:VCALENDAR")


def test_rules_breakdown_finds_epics_and_stories(db):
    items = list(rules.breakdown(REQ, {"platforms": ["web", "android"]}))
    epics = [i for i in items if i["type"] == "epic"]
    stories = [i for i in items if i["type"] == "story"]
    assert len(epics) >= 3
    assert len(stories) >= 10
    titles = " ".join(s["title"].lower() for s in stories)
    assert "book appointment" in titles and "manage" not in titles or "create doctors" in titles
    assert any(s["priority"] == "Could" for s in stories)            # "nice to have"
    assert any(s["points"] >= 5 for s in stories if "upi" in s["title"].lower())  # payments are complex
    assert all(s["points"] in rules.FIB for s in stories)


def test_planner_caps_six_stories_per_sprint(db):
    backlog = {"epics": [{"id": "E1", "title": "Big", "priority": "Must",
                          "stories": [{"id": f"S{i}", "title": f"Story {i}", "points": 3, "priority": "Must"} for i in range(14)]
                          + [{"id": "S99", "title": "Huge", "points": 13, "priority": "Must"}]}]}
    backlog, notes = planner.validate(backlog)
    assert any("Split" in n for n in notes)
    assert all(s["points"] <= 8 for s in backlog["epics"][0]["stories"])
    plan = planner.plan(backlog)
    builds = [s for s in plan["sprints"] if s["kind"] == "build"]
    assert all(len(s["stories"]) <= 6 for s in builds)
    assert len(builds) == 3                     # 16 stories / 6
    assert plan["total_sprints"] == 5           # + sprint 0 + hardening
    assert plan["weeks"] == 10


def test_full_estimate_run_costing_pdf_and_emails(client, db):
    join_client(client, state="Maharashtra")    # same state as HoverIQ -> CGST + SGST
    r = client.post("/clients/estimate", data={"title": "Clinic app", "text": REQ, "product_type": "Healthcare app",
                                               "platforms": ["web", "android"]})
    assert r.status_code == 200, r.data
    est_id = r.get_json()["id"]
    est = db.get(Estimate, est_id)
    db.refresh(est)
    assert est.status == "ready", est.error
    assert est.engine == "rules" and est.needs_review
    t = est.totals
    assert t["tax"]["scope"] == "intra_state" and t["tax"]["rate_pct"] == 18
    assert t["contingency_pct"] == 20           # rule-based contingency
    # arithmetic is consistent
    assert abs(t["resourcing"] - t["per_sprint"] * t["sprints"]) < 1
    assert abs(t["development"] - (t["resourcing"] + t["contingency"])) < 1
    assert abs(t["maintenance"] - t["development"] * 0.18) < 1
    assert abs(t["total"] - (t["subtotal"] * 1.18)) < 1
    assert t["infrastructure"].startswith("Provided and paid by the client")
    # events were streamed in order
    kinds = [e.kind for e in db.query(EstimateEvent).filter_by(estimate_id=est_id).order_by(EstimateEvent.seq)]
    assert kinds[0] == "step" and "story" in kinds and "sprint" in kinds and kinds[-1] == "done"
    # SSE replay works
    sse = client.get(f"/clients/estimate/{est_id}/stream").get_data(as_text=True)
    assert "event: progress" in sse and '"kind": "done"' in sse
    # PDF
    pdf = client.get(f"/clients/estimate/{est_id}/pdf")
    assert pdf.status_code == 200 and pdf.data.startswith(b"%PDF")
    # emails to businessops (with PDF) and the client
    mails = db.query(EmailLog).all()
    assert any(m.to == "businessops@hoveriq.co.in" and m.subject.startswith("[Estimate]") for m in mails)
    assert any(m.to == "cto@acme.com" for m in mails)
    # lead tracked for key people
    lead = db.query(Lead).filter_by(type="Estimate").one()
    assert lead.value_inr == est.total_inr


def test_what_if_and_new_version(client, db):
    join_client(client, country="United Arab Emirates", state="")
    est_id = client.post("/clients/estimate", data={"title": "App", "text": REQ, "product_type": "Mobile app"}).get_json()["id"]
    base = db.get(Estimate, est_id)
    db.refresh(base)
    assert base.totals["tax"]["scope"] == "export" and base.totals["tax_amount"] == 0
    r = client.post(f"/clients/estimate/{est_id}/recalc", json={"maintenance_years": 2, "squads": 2, "currency": "USD"}).get_json()
    assert r["totals"]["maintenance_years"] == 2 and r["totals"]["squads"] == 2 and r["totals"]["currency"]["code"] == "USD"
    sid = base.backlog["epics"][0]["stories"][0]["id"]
    r2 = client.post(f"/clients/estimate/{est_id}/recalc", json={"excluded": [sid]}).get_json()
    assert r2["totals"]["development"] <= base.totals["development"]
    v = client.post(f"/clients/estimate/{est_id}/version", json={"maintenance_years": 0}).get_json()
    assert v["version"] == 2


def test_other_company_cannot_see_estimate(client, db, app):
    join_client(client)
    est_id = client.post("/clients/estimate", data={"title": "App", "text": REQ}).get_json()["id"]
    other = app.test_client()
    join_client(other, email="ceo@other.com")
    assert other.get(f"/clients/estimate/{est_id}").status_code == 404
    assert other.get(f"/clients/estimate/{est_id}/pdf").status_code == 404


def test_business_desk_and_admin_screens(client, db, app):
    join_client(client)
    est_id = client.post("/clients/estimate", data={"title": "App", "text": REQ}).get_json()["id"]
    admin = app.test_client()
    assert login_admin(admin).status_code == 302
    for url in ["/admin/", "/admin/desk", "/admin/desk?export=csv", f"/admin/estimates/{est_id}", "/admin/search?q=Acme"]:
        assert admin.get(url).status_code == 200, url
    lead = db.query(Lead).filter_by(type="Estimate").one()
    assert admin.get(f"/admin/desk/{lead.id}").status_code == 200
    r = admin.post(f"/admin/desk/{lead.id}", data={"action": "update", "status": "Proposal sent", "owner_id": ""})
    assert r.status_code == 302
    assert db.query(Lead).filter_by(type="Estimate").one().status == "Proposal sent"
    r = admin.post(f"/admin/estimates/{est_id}", data={"action": "approve"})
    assert r.status_code == 302


def test_every_admin_table_lists_and_edits(client, db):
    from app.models import ADMIN_MODELS
    login_admin(client)
    for m in ADMIN_MODELS:
        name = m.__tablename__
        assert client.get(f"/admin/data/{name}").status_code == 200, name
        row = db.query(m).first()
        if row:
            assert client.get(f"/admin/data/{name}/{row.id}").status_code == 200, name
        assert client.get(f"/admin/data/{name}/new").status_code == 200, name


def test_admin_crud_updates_site_content(client, db):
    from app.models import Product
    login_admin(client)
    p = db.query(Product).filter_by(slug="patholab").one()
    form = {"name": "Patholab", "slug": "patholab", "tagline": "Updated tagline from admin", "is_active": "on",
            "is_featured": "on", "accent": "#7C3AED"}
    r = client.post(f"/admin/data/products/{p.id}", data=form)
    assert r.status_code == 302
    assert b"Updated tagline from admin" in client.get("/products/patholab").data


def test_role_restrictions(client, db):
    from werkzeug.security import generate_password_hash

    from app.models import AdminUser
    db.add(AdminUser(email="hr@hoveriq.co.in", name="HR", role="hr", password_hash=generate_password_hash("HrPassword123")))
    db.commit()
    login_admin(client, "hr@hoveriq.co.in", "HrPassword123")
    assert client.get("/admin/recruitment").status_code == 200
    assert client.get("/admin/desk").status_code == 403
    assert client.get("/admin/data/rate_card").status_code == 403
