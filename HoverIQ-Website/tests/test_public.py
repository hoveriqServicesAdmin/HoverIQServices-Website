"""Public website, enquiry email trigger and chat assistant."""
import pytest

from app.models import EmailLog, Enquiry, Lead


@pytest.mark.parametrize("url", ["/", "/about", "/about/leadership", "/about/presence", "/products",
                                 "/products/marlin-fish", "/products/ottf", "/products/patholab",
                                 "/products/numbersnme", "/services", "/services/data-engineering",
                                 "/services/agentic-ai", "/contact", "/legal/privacy", "/careers/",
                                 "/sitemap.xml", "/robots.txt", "/healthz", "/readyz"])
def test_pages_render(client, url):
    r = client.get(url)
    assert r.status_code == 200, url


def test_home_has_leaders_and_products(client):
    html = client.get("/").get_data(as_text=True)
    for word in ("Neha Manjare", "Pramodini Parab", "Marlin Fish", "Patholab", "Numbersnme", "OTTF",
                 "Data engineering", "Graph database solutions", "Agentic AI"):
        assert word in html


def test_404(client):
    assert client.get("/does-not-exist").status_code == 404


def test_contact_form_creates_enquiry_lead_and_emails_businessops(client, db):
    r = client.post("/contact", data={"name": "Asha Rao", "email": "asha@example.com", "message": "Need a Neo4j POC",
                                      "interest": "Service: Graph database solutions", "consent": "on"})
    assert r.status_code == 302
    e = db.query(Enquiry).one()
    assert e.ref_no.startswith("ENQ-")
    assert db.query(Lead).filter_by(related_type="enquiry", related_id=e.id).count() == 1
    to = [m.to for m in db.query(EmailLog).all()]
    assert "businessops@hoveriq.co.in" in to
    assert "asha@example.com" in to


def test_contact_validation(client, db):
    r = client.post("/contact", data={"name": "", "email": "bad", "message": ""})
    assert r.status_code == 200
    assert b"valid email" in r.data
    assert db.query(Enquiry).count() == 0


def test_honeypot_blocks_bots(client, db):
    client.post("/contact", data={"name": "Bot", "email": "b@b.com", "message": "x", "consent": "on", "website_url": "spam"})
    assert db.query(Enquiry).count() == 0


def test_chat_answers_faq_and_hands_off(client, db):
    tok = client.post("/api/chat/start", json={"page_url": "/"}).get_json()["token"]
    r = client.post("/api/chat/message", json={"token": tok, "text": "What products do you offer?"}).get_json()
    assert r["handoff"] is False and "Marlin Fish" in r["html"]
    r = client.post("/api/chat/message", json={"token": tok, "text": "I want to talk to a human"}).get_json()
    assert r["handoff"] is True
    r = client.post("/api/chat/handoff", json={"token": tok, "name": "Vik", "email": "vik@corp.com",
                                               "message": "Call me about pricing"})
    assert r.status_code == 200
    e = db.query(Enquiry).filter_by(source="chat").one()
    assert "Chat transcript" in e.message
    assert db.query(EmailLog).filter(EmailLog.to == "businessops@hoveriq.co.in").count() >= 1


def test_chat_handoff_validation(client):
    tok = client.post("/api/chat/start", json={}).get_json()["token"]
    r = client.post("/api/chat/handoff", json={"token": tok, "name": "", "email": "nope"})
    assert r.status_code == 400


def test_csrf_enforced_when_enabled(app):
    app.config["TESTING_SKIP_CSRF"] = False
    c = app.test_client()
    r = c.post("/api/chat/start", json={})
    assert r.status_code == 400
