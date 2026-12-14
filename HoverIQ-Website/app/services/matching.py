"""Candidate recommendation: hard filters + weighted 0-100 score with salary fit (design doc 7B).

Name, photo, gender, age and college are never used as inputs.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..db import db, utcnow
from ..models import Candidate, JobOpening, MatchScore, MatchWeight
from ..utils import setting_float, strip_tags
from .jobs import task
from .text import similarity

DEFAULT_WEIGHTS = {"skills": 35, "experience": 20, "salary": 20, "similarity": 15, "location_notice": 10}


@dataclass
class Result:
    total: float = 0
    sub: dict = field(default_factory=dict)
    reasons: list = field(default_factory=list)
    salary_label: str = ""
    excluded: str = ""
    weights: dict = field(default_factory=dict)


def weights_for(job: JobOpening) -> dict:
    row = db.query(MatchWeight).filter_by(job_id=job.id).first() or db.query(MatchWeight).filter_by(job_id=None).first()
    if not row:
        return dict(DEFAULT_WEIGHTS)
    w = {"skills": row.skills, "experience": row.experience, "salary": row.salary,
         "similarity": row.similarity, "location_notice": row.location_notice}
    total = sum(w.values()) or 1
    return {k: v * 100 / total for k, v in w.items()}


def salary_fit(job: JobOpening, cand: Candidate) -> tuple[float, str, bool]:
    """Return (score 0-100, label, out_of_budget)."""
    bmin, bmax, s = job.budget_ctc_min or 0, job.budget_ctc_max or 0, (job.stretch_pct or 0) / 100
    t = cand.expected_ctc_target or 0
    m = cand.expected_ctc_min or t
    if bmax <= 0:
        return 80, "No budget set", False
    if t <= 0:
        return 60, "Expectation not stated", False
    m = min(m, t)
    if bmin <= t <= bmax:
        return 100, "Within budget", False
    if t < bmin:
        return 100, "Below band: check level fit", False
    if m <= bmax < t:
        span = bmax * max(s, 0.1)
        return round(99 - 29 * min(1.0, (t - bmax) / span), 1), "Negotiable", False
    if bmax < m <= bmax * (1 + s):
        return round(69 - 29 * ((m - bmax) / (bmax * s if s else 1)), 1), "Above budget, within stretch", False
    return 0, "Out of budget", True


def score(job: JobOpening, cand: Candidate, corpus: list[str] | None = None) -> Result:
    r = Result(weights=weights_for(job))
    cand_skills = {cs.skill_id: cs for cs in cand.skills}
    must = [js for js in job.skills if js.importance == "must"]
    nice = [js for js in job.skills if js.importance != "must"]

    # --- skills
    def ratio(items):
        if not items:
            return None, []
        got, missing = 0.0, []
        for js in items:
            cs = cand_skills.get(js.skill_id)
            if not cs:
                missing.append(js.skill.name)
            elif cs.years >= (js.min_years or 0):
                got += 1
            else:
                got += 0.5
        return got / len(items), missing

    must_ratio, must_missing = ratio(must)
    nice_ratio, _ = ratio(nice)
    if must_ratio is None and nice_ratio is None:
        skills_score = 50.0
    elif must_ratio is None:
        skills_score = 100 * nice_ratio
    else:
        skills_score = 100 * (0.8 * must_ratio + 0.2 * (nice_ratio if nice_ratio is not None else must_ratio))
    matched = [cand_skills[js.skill_id] for js in job.skills if js.skill_id in cand_skills]
    if matched and sum(c.proficiency for c in matched) / len(matched) >= 3:
        skills_score = min(100, skills_score + 5)
    if must:
        have = len(must) - len(must_missing)
        msg = f"{have} of {len(must)} must-have skills"
        if must_missing:
            msg += f" (missing {', '.join(must_missing[:3])})"
        r.reasons.append(msg)

    # --- experience
    y = cand.experience_years
    emin, emax = job.experience_min or 0, job.experience_max or 99
    if emin <= y <= emax:
        exp_score = 100.0
    elif y < emin:
        exp_score = max(0.0, 100 - 15 * (emin - y))
    else:
        exp_score = max(60.0, 100 - 5 * (y - emax))
        r.reasons.append("Possibly over-qualified")
    r.reasons.append(f"{y:g} years vs {emin}-{emax} required")

    # --- salary
    sal_score, sal_label, out_of_budget = salary_fit(job, cand)
    r.salary_label = sal_label
    if cand.expected_ctc_target:
        r.reasons.append(f"Expects {cand.expected_ctc_target:g} LPA, budget {job.budget_ctc_min:g}-{job.budget_ctc_max:g} LPA")
        if cand.current_ctc:
            hike = (cand.expected_ctc_target - cand.current_ctc) / cand.current_ctc * 100
            if hike > setting_float("careers.hike_flag_pct", 40):
                r.reasons.append(f"Asks for a {hike:.0f}% hike over current CTC")

    # --- resume similarity
    cand_text = " ".join([cand.headline, cand.summary] + [f"{w.title} {w.description} {w.skills_used}" for w in cand.work_history]
                         + [cs.skill.name for cs in cand.skills])
    if cand.primary_resume and cand.primary_resume.parsed_text:
        cand_text += " " + cand.primary_resume.parsed_text[:20000]
    sim = similarity(job.description_text, cand_text, corpus)
    sim_score = min(100.0, sim * 180)

    # --- location and notice
    ln = 50.0 if cand.notice_days <= job.max_notice_days else max(0.0, 50 - (cand.notice_days - job.max_notice_days) / 3)
    job_city = (job.location or "").lower().split(",")[0].strip()
    places = f"{cand.location} {cand.preferred_locations}".lower()
    if job.work_mode == "remote" or (job_city and job_city in places):
        ln += 50
        loc_ok = True
    elif cand.open_to_relocate and job.relocation_ok:
        ln += 40
        loc_ok = True
        r.reasons.append("Willing to relocate")
    else:
        ln += 15
        loc_ok = job.work_mode != "onsite"
    if cand.notice_days > job.max_notice_days:
        r.reasons.append(f"Notice {cand.notice_days} days (max {job.max_notice_days})")

    r.sub = {"skills": round(skills_score, 1), "experience": round(exp_score, 1), "salary": round(sal_score, 1),
             "similarity": round(sim_score, 1), "location_notice": round(ln, 1)}
    w = r.weights
    r.total = round(sum(r.sub[k] * w[k] / 100 for k in w), 1)

    # --- hard filters
    min_ratio = setting_float("match.must_have_min_ratio", 0.5)
    if out_of_budget and job.salary_is_hard_filter:
        r.excluded = f"Minimum expectation {cand.expected_ctc_min or cand.expected_ctc_target:g} LPA is above budget plus {job.stretch_pct:g}% stretch"
    elif must_ratio is not None and must_ratio < min_ratio:
        r.excluded = "Missing must-have skills: " + ", ".join(must_missing[:4])
    elif cand.notice_days > job.max_notice_days + 30:
        r.excluded = f"Notice period {cand.notice_days} days exceeds the maximum {job.max_notice_days}"
    elif not loc_ok:
        r.excluded = "Location clash for an on-site role and not open to relocation"
    return r


def save_score(job: JobOpening, cand: Candidate, res: Result) -> MatchScore:
    row = db.query(MatchScore).filter_by(job_id=job.id, candidate_id=cand.id).first()
    if not row:
        row = MatchScore(job_id=job.id, candidate_id=cand.id)
        db.add(row)
    row.total, row.sub_scores, row.reasons = res.total, res.sub, res.reasons
    row.salary_label, row.excluded_reason, row.weights_snapshot = res.salary_label, res.excluded, res.weights
    row.updated_at = utcnow()
    return row


def _corpus() -> list[str]:
    return [strip_tags(j.description_text) for j in db.query(JobOpening).all()]


def recompute_job(job_id: int) -> int:
    job = db.get(JobOpening, job_id)
    if not job:
        return 0
    corpus = _corpus()
    cands = db.query(Candidate).filter_by(in_talent_pool=True).all()
    for c in cands:
        save_score(job, c, score(job, c, corpus))
    db.commit()
    return len(cands)


def recompute_candidate(candidate_id: int) -> int:
    cand = db.get(Candidate, candidate_id)
    if not cand:
        return 0
    corpus = _corpus()
    jobs = db.query(JobOpening).filter_by(status="open").all()
    for j in jobs:
        save_score(j, cand, score(j, cand, corpus))
    db.commit()
    return len(jobs)


def recompute_all() -> int:
    n = 0
    for j in db.query(JobOpening).filter_by(status="open").all():
        n += recompute_job(j.id)
    return n


@task("score_candidate")
def _score_candidate(payload: dict) -> None:
    recompute_candidate(payload["candidate_id"])


@task("score_job")
def _score_job(payload: dict) -> None:
    recompute_job(payload["job_id"])


@task("score_all")
def _score_all(payload: dict) -> None:
    recompute_all()
