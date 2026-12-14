"""Careers: guest application email trigger, candidate profiles, resume parsing and matching with salary fit."""
import io
import json

from app.models import Application, Candidate, EmailLog, JobOpening, MatchScore
from app.services import matching
from app.services.resume import parse_text

from .conftest import login_admin, make_pdf_bytes


def apply(client, slug, **over):
    data = {"full_name": "Kiran Patil", "email": "kiran@example.com", "phone": "+91 9876543210", "location": "Pune",
            "experience_years": "7", "notice_days": "30", "current_ctc": "20", "expected_ctc": "26", "consent": "on",
            "cv": (io.BytesIO(make_pdf_bytes()), "kiran.pdf")}
    data.update(over)
    return client.post(f"/careers/{slug}", data=data, content_type="multipart/form-data")


def test_guest_application_emails_businessops_with_cv(client, db):
    r = apply(client, "senior-data-engineer-databricks")
    assert r.status_code == 302 and "/careers/applied/" in r.headers["Location"]
    a = db.query(Application).one()
    assert a.reference_no.startswith("APP-") and a.cv_path
    mails = db.query(EmailLog).all()
    assert any(m.to == "businessops@hoveriq.co.in" and "New application" in m.subject for m in mails)
    assert any(m.to == "kiran@example.com" for m in mails)


def test_application_rejects_fake_pdf(client, db):
    r = apply(client, "senior-data-engineer-databricks", cv=(io.BytesIO(b"not a pdf"), "cv.pdf"))
    assert r.status_code == 200 and b"does not match" in r.data
    assert db.query(Application).count() == 0


def test_resume_parser_extracts_skills_and_experience(db):
    from app.models import Skill
    text = ("Kiran Patil\nkiran@example.com | +91 98765 43210 | linkedin.com/in/kiranp\n"
            "Senior Data Engineer, Acme Corp\nJan 2019 - Present\nBuilt PySpark pipelines on Azure Databricks.\n"
            "Data Engineer at Beta Ltd\nJun 2015 - Dec 2018\nSQL, Python, Kafka")
    out = parse_text(text, db.query(Skill).all())
    assert out["email"] == "kiran@example.com"
    assert {"PySpark", "Azure Databricks", "SQL", "Python", "Kafka"} <= set(out["skills"])
    assert out["total_months"] >= 12 * 9
    assert out["roles"][0]["company"]


def _candidate(client, db, target=26.0, minimum=24.0, notice=30, skills=("PySpark", "Azure Databricks", "SQL", "Python")):
    client.post("/careers/me/join", data={"full_name": "Meera Joshi", "email": f"meera{target}@x.com",
                                          "password": "Password1234", "consent": "on"})
    client.post("/careers/me/profile/basics", data={"full_name": "Meera Joshi", "phone": "+91 9000000000",
                                                    "location": "Pune", "headline": "Data Engineer"})
    client.post("/careers/me/profile/skills", data={"skills_json": json.dumps([{"name": s, "proficiency": 3, "years": 5} for s in skills])})
    client.post("/careers/me/profile/experience", data={"work_json": json.dumps([{"company": "Acme", "title": "Data Engineer",
                                                                                   "start": "2017-01", "end": ""}]),
                                                        "edu_json": "[]", "cert_json": "[]"})
    client.post("/careers/me/profile/preferences", data={"expected_ctc_min": str(minimum), "expected_ctc_target": str(target),
                                                         "current_ctc": "20", "notice_days": str(notice),
                                                         "in_talent_pool": "1", "preferred_locations": "Pune"})
    return db.query(Candidate).filter_by(email=f"meera{target}@x.com").one()


def test_candidate_profile_wizard_and_dashboard(client, db):
    c = _candidate(client, db)
    assert len(c.skills) == 4 and c.total_experience_months > 12 * 5
    assert c.profile_completeness > 40
    r = client.get("/careers/me/")
    assert r.status_code == 200 and b"Recommended for you" in r.data


def test_salary_fit_rules(db):
    job = db.query(JobOpening).filter_by(slug="senior-data-engineer-databricks").one()  # budget 20-32, stretch 10%
    c = Candidate(email="t@t.com", expected_ctc_target=28, expected_ctc_min=26)
    assert matching.salary_fit(job, c)[1] == "Within budget"
    c.expected_ctc_target, c.expected_ctc_min = 36, 30
    s, label, out = matching.salary_fit(job, c)
    assert label == "Negotiable" and 70 <= s <= 99
    c.expected_ctc_target, c.expected_ctc_min = 36, 34
    s, label, out = matching.salary_fit(job, c)
    assert label == "Above budget, within stretch" and 40 <= s <= 69
    c.expected_ctc_target, c.expected_ctc_min = 45, 40
    assert matching.salary_fit(job, c) == (0, "Out of budget", True)


def test_matching_ranks_and_excludes_out_of_budget(client, db):
    good = _candidate(client, db, target=26, minimum=24)
    client.get("/careers/me/logout")
    pricey = _candidate(client, db, target=60, minimum=55)
    job = db.query(JobOpening).filter_by(slug="senior-data-engineer-databricks").one()
    matching.recompute_job(job.id)
    g = db.query(MatchScore).filter_by(job_id=job.id, candidate_id=good.id).one()
    p = db.query(MatchScore).filter_by(job_id=job.id, candidate_id=pricey.id).one()
    assert g.excluded_reason == "" and g.total > 60 and g.salary_label == "Within budget"
    assert "above budget" in p.excluded_reason


def test_hiring_manager_sees_recommendations(client, db):
    _candidate(client, db)
    client.get("/careers/me/logout")
    assert login_admin(client).status_code == 302
    job = db.query(JobOpening).filter_by(slug="senior-data-engineer-databricks").one()
    r = client.get(f"/admin/recruitment/job/{job.id}")
    assert r.status_code == 200 and b"Meera Joshi" in r.data and b"Within budget" in r.data
    c = db.query(Candidate).first()
    assert client.get(f"/admin/recruitment/candidate/{c.id}?job={job.id}").status_code == 200
    assert client.get("/admin/recruitment").status_code == 200
    assert client.get("/admin/applications").status_code == 200


def test_candidate_profile_private(client, db):
    c = _candidate(client, db)
    client.get("/careers/me/logout")
    r = client.get(f"/admin/recruitment/candidate/{c.id}")
    assert r.status_code == 302 and "/admin/login" in r.headers["Location"]


def test_one_click_apply_with_profile(client, db):
    _candidate(client, db)
    client.post("/careers/me/profile/resume", data={"cv": (io.BytesIO(make_pdf_bytes()), "me.pdf")},
                content_type="multipart/form-data")
    r = client.post("/careers/graph-database-developer", data={"use_profile": "1", "consent": "on"})
    assert r.status_code == 302
    assert db.query(Application).filter_by(job_id=db.query(JobOpening).filter_by(slug="graph-database-developer").one().id).count() == 1
