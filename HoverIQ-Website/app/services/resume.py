"""Resume parsing: extract text from PDF/DOCX and pull out contact details, skills and work history.

Only pre-fills the profile wizard; the candidate always reviews and confirms the result.
"""
from __future__ import annotations

import logging
import re
from datetime import date

from ..db import db
from ..models import Candidate, CandidateResume, CandidateSkill, Skill, WorkHistory
from ..utils import private_file
from .jobs import enqueue, task

log = logging.getLogger("hoveriq.resume")

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}
_MON = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
DATE_RANGE = re.compile(
    rf"(?:(?P<m1>{_MON})\s*[-/ ]?\s*)?(?P<y1>(?:19|20)\d{{2}})\s*(?:-|–|—|to|till)\s*"
    rf"(?:(?:(?P<m2>{_MON})\s*[-/ ]?\s*)?(?P<y2>(?:19|20)\d{{2}})|(?P<now>present|current|now|date|till date))",
    re.I)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(?:\+?\d{1,3}[\s-]?)?(?:\d[\s-]?){10}")
LINKEDIN = re.compile(r"(?:https?://)?(?:www\.)?linkedin\.com/in/[\w-]+/?", re.I)
EXPERIENCE_YEARS = re.compile(r"(\d{1,2}(?:\.\d)?)\+?\s*(?:years|yrs)", re.I)


def extract_text(path) -> str:
    suffix = str(path).lower()
    try:
        if suffix.endswith(".pdf"):
            from pdfminer.high_level import extract_text as pdf_text
            return pdf_text(str(path)) or ""
        if suffix.endswith(".docx"):
            import docx  # python-docx
            d = docx.Document(str(path))
            parts = [p.text for p in d.paragraphs]
            for table in d.tables:
                for row in table.rows:
                    parts.append(" | ".join(c.text for c in row.cells))
            return "\n".join(parts)
        if suffix.endswith((".txt", ".md")):
            return open(path, encoding="utf-8", errors="ignore").read()
    except Exception:  # noqa: BLE001
        log.warning("Could not extract text from %s", path, exc_info=True)
    return ""


def _month(m: str | None, default: int) -> int:
    if not m:
        return default
    return MONTHS.get(m[:3].lower(), default)


def parse_text(text: str, skills: list[Skill]) -> dict:
    lower = text.lower()
    out: dict = {"email": "", "phone": "", "linkedin": "", "skills": [], "roles": [], "total_months": 0}
    if m := EMAIL.search(text):
        out["email"] = m.group(0)
    if m := PHONE.search(text):
        out["phone"] = re.sub(r"\s+", " ", m.group(0)).strip()
    if m := LINKEDIN.search(text):
        out["linkedin"] = m.group(0) if m.group(0).startswith("http") else "https://" + m.group(0)

    for s in skills:
        for name in s.all_names():
            if re.search(rf"(?<![\w+#]){re.escape(name)}(?![\w+#])", lower):
                out["skills"].append(s.name)
                break

    lines = [ln.strip() for ln in text.splitlines()]
    today = date.today()
    spans = []
    for i, ln in enumerate(lines):
        m = DATE_RANGE.search(ln)
        if not m:
            continue
        y1 = int(m.group("y1"))
        start = date(y1, _month(m.group("m1"), 1), 1)
        if m.group("now"):
            end = None
        else:
            y2 = int(m.group("y2"))
            end = date(y2, _month(m.group("m2"), 12), 1)
        if start > today or (end and end < start):
            continue
        context = [ln[: m.start()].strip(" |,-–")] + [x for x in lines[max(0, i - 2):i] if x]
        context = [c for c in context if c and not DATE_RANGE.search(c)]
        title, company = "", ""
        if context:
            head = context[0]
            if " at " in head.lower():
                title, company = re.split(r"\s+at\s+", head, maxsplit=1, flags=re.I)
            elif "," in head:
                title, company = [x.strip() for x in head.split(",", 1)]
            elif len(context) > 1:
                title, company = context[-1], head
            else:
                title = head
        spans.append((start, end))
        out["roles"].append({"title": title[:150], "company": company[:150],
                             "start": start.isoformat(), "end": end.isoformat() if end else None})

    # Total experience: merge overlapping spans.
    merged = []
    for s, e in sorted(spans, key=lambda x: x[0]):
        e = e or today
        if merged and s <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    months = sum((e.year - s.year) * 12 + e.month - s.month + 1 for s, e in merged)
    if not months and (m := EXPERIENCE_YEARS.search(text)):
        months = int(float(m.group(1)) * 12)
    out["total_months"] = months
    return out


@task("parse_resume")
def parse_resume_task(payload: dict) -> None:
    res = db.get(CandidateResume, payload["resume_id"])
    if not res:
        return
    text = extract_text(private_file(res.file_path))
    skills = db.query(Skill).all()
    parsed = parse_text(text, skills)
    res.parsed_text = text[:200000]
    res.parsed_json = parsed
    res.parse_status = "done" if text else "failed"
    cand = db.get(Candidate, res.candidate_id)
    if cand and payload.get("prefill", True):
        apply_parsed(cand, parsed, skills)
    db.commit()
    enqueue("score_candidate", {"candidate_id": res.candidate_id})


def apply_parsed(cand: Candidate, parsed: dict, skills: list[Skill]) -> None:
    """Fill only empty fields; never overwrite what the candidate typed."""
    if not cand.phone and parsed.get("phone"):
        cand.phone = parsed["phone"]
    if not cand.linkedin_url and parsed.get("linkedin"):
        cand.linkedin_url = parsed["linkedin"]
    if not cand.total_experience_months and parsed.get("total_months"):
        cand.total_experience_months = parsed["total_months"]
    have = {cs.skill_id for cs in cand.skills}
    by_name = {s.name: s for s in skills}
    yrs = max(1.0, round(parsed.get("total_months", 12) / 12 / 2, 1))
    for name in parsed.get("skills", []):
        s = by_name.get(name)
        if s and s.id not in have:
            cand.skills.append(CandidateSkill(skill_id=s.id, proficiency=2, years=yrs, last_used_year=date.today().year))
            have.add(s.id)
    if not cand.work_history:
        for r in parsed.get("roles", [])[:8]:
            if not (r.get("title") or r.get("company")):
                continue
            cand.work_history.append(WorkHistory(
                company=r.get("company") or "Company", title=r.get("title") or "Role",
                start_date=date.fromisoformat(r["start"]) if r.get("start") else None,
                end_date=date.fromisoformat(r["end"]) if r.get("end") else None))


def compute_completeness(c: Candidate) -> int:
    checks = [bool(c.full_name), bool(c.headline), bool(c.phone), bool(c.location), bool(c.resumes),
              len(c.skills) >= 3, bool(c.work_history), bool(c.education), c.expected_ctc_target > 0,
              bool(c.summary), bool(c.linkedin_url or c.github_url or c.portfolio_url), bool(c.certifications)]
    return int(round(100 * sum(checks) / len(checks)))
