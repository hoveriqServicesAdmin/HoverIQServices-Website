"""Careers, candidate profiles and matching."""
from __future__ import annotations

from datetime import date, datetime

from flask_login import UserMixin
from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..db import Base

HR_ROLES = ["super_admin", "hr"]


class Skill(Base):
    __tablename__ = "skills"
    __admin__ = {"label": "Skills taxonomy", "group": "Recruitment", "list": ["name", "category", "aliases"],
                 "search": ["name", "aliases"], "roles": HR_ROLES + ["hiring_manager"]}
    name: Mapped[str] = mapped_column(String(80), unique=True)
    category: Mapped[str] = mapped_column(String(60), default="General")
    aliases: Mapped[str] = mapped_column(String(300), default="")  # comma separated

    def all_names(self) -> list[str]:
        return [self.name.lower()] + [a.strip().lower() for a in self.aliases.split(",") if a.strip()]


class JobOpening(Base):
    __tablename__ = "jobs"
    __admin__ = {"label": "Job openings", "group": "Recruitment",
                 "list": ["title", "department", "location", "status", "budget_ctc_min", "budget_ctc_max"],
                 "search": ["title", "department", "location"], "roles": HR_ROLES}
    title: Mapped[str] = mapped_column(String(160))
    slug: Mapped[str] = mapped_column(String(160), unique=True, index=True)
    department: Mapped[str] = mapped_column(String(120), default="Engineering")
    location: Mapped[str] = mapped_column(String(160), default="Pune")
    work_mode: Mapped[str] = mapped_column(String(20), default="hybrid")  # onsite | hybrid | remote
    employment_type: Mapped[str] = mapped_column(String(30), default="Full-time")
    experience_min: Mapped[int] = mapped_column(Integer, default=0)
    experience_max: Mapped[int] = mapped_column(Integer, default=5)
    summary: Mapped[str] = mapped_column(Text, default="")
    responsibilities_html: Mapped[str] = mapped_column(Text, default="")
    requirements_html: Mapped[str] = mapped_column(Text, default="")
    nice_to_have_html: Mapped[str] = mapped_column(Text, default="")
    benefits_html: Mapped[str] = mapped_column(Text, default="")
    budget_ctc_min: Mapped[float] = mapped_column(Float, default=0)   # lakh per annum
    budget_ctc_max: Mapped[float] = mapped_column(Float, default=0)
    budget_currency: Mapped[str] = mapped_column(String(5), default="INR")
    stretch_pct: Mapped[float] = mapped_column(Float, default=10)
    max_notice_days: Mapped[int] = mapped_column(Integer, default=90)
    relocation_ok: Mapped[bool] = mapped_column(Boolean, default=True)
    salary_is_hard_filter: Mapped[bool] = mapped_column(Boolean, default=True)
    hiring_manager_id: Mapped[int | None] = mapped_column(ForeignKey("admin_users.id"), nullable=True)
    opens_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    closes_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="open")  # draft | open | closed

    skills = relationship("JobSkill", cascade="all, delete-orphan", back_populates="job")
    questions = relationship("JobQuestion", cascade="all, delete-orphan", order_by="JobQuestion.display_order")
    hiring_manager = relationship("AdminUser")

    @property
    def is_open(self) -> bool:
        if self.status != "open":
            return False
        return not (self.closes_on and self.closes_on < date.today())

    @property
    def description_text(self) -> str:
        import re
        raw = " ".join([self.title, self.summary, self.responsibilities_html, self.requirements_html,
                        self.nice_to_have_html])
        return re.sub(r"<[^>]+>", " ", raw)


class JobSkill(Base):
    __tablename__ = "job_skills"
    __admin__ = {"label": "Job skills", "group": "Recruitment", "list": ["job", "skill", "importance", "min_years"],
                 "roles": HR_ROLES + ["hiring_manager"]}
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"))
    skill_id: Mapped[int] = mapped_column(ForeignKey("skills.id"))
    importance: Mapped[str] = mapped_column(String(10), default="must")  # must | nice
    min_years: Mapped[float] = mapped_column(Float, default=0)
    job = relationship("JobOpening", back_populates="skills")
    skill = relationship("Skill", lazy="joined")


class JobQuestion(Base):
    __tablename__ = "job_questions"
    __admin__ = {"label": "Job questions", "group": "Recruitment", "list": ["job_id", "question", "field_type", "is_required"],
                 "roles": HR_ROLES}
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"))
    question: Mapped[str] = mapped_column(String(300))
    field_type: Mapped[str] = mapped_column(String(20), default="text")  # text | textarea | select | yesno
    options: Mapped[str] = mapped_column(String(400), default="")  # comma separated for select
    is_required: Mapped[bool] = mapped_column(Boolean, default=False)
    display_order: Mapped[int] = mapped_column(Integer, default=0)


class Candidate(UserMixin, Base):
    __tablename__ = "candidates"
    __admin__ = {"label": "Candidates", "group": "Recruitment",
                 "list": ["full_name", "email", "headline", "location", "expected_ctc_target", "profile_completeness"],
                 "search": ["full_name", "email", "headline", "location"],
                 "roles": HR_ROLES + ["hiring_manager"], "hide": ["password_hash"]}
    email: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(300), default="")
    full_name: Mapped[str] = mapped_column(String(160), default="")
    headline: Mapped[str] = mapped_column(String(200), default="")
    phone: Mapped[str] = mapped_column(String(40), default="")
    location: Mapped[str] = mapped_column(String(160), default="")
    linkedin_url: Mapped[str] = mapped_column(String(300), default="")
    github_url: Mapped[str] = mapped_column(String(300), default="")
    portfolio_url: Mapped[str] = mapped_column(String(300), default="")
    summary: Mapped[str] = mapped_column(Text, default="")
    total_experience_months: Mapped[int] = mapped_column(Integer, default=0)
    current_ctc: Mapped[float] = mapped_column(Float, default=0)          # lakh per annum
    expected_ctc_min: Mapped[float] = mapped_column(Float, default=0)
    expected_ctc_target: Mapped[float] = mapped_column(Float, default=0)
    ctc_currency: Mapped[str] = mapped_column(String(5), default="INR")
    salary_negotiable: Mapped[bool] = mapped_column(Boolean, default=True)
    notice_days: Mapped[int] = mapped_column(Integer, default=30)
    preferred_locations: Mapped[str] = mapped_column(String(300), default="")
    work_mode_pref: Mapped[str] = mapped_column(String(20), default="any")
    open_to_relocate: Mapped[bool] = mapped_column(Boolean, default=False)
    in_talent_pool: Mapped[bool] = mapped_column(Boolean, default=True)
    profile_completeness: Mapped[int] = mapped_column(Integer, default=0)
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    consent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_active_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    skills = relationship("CandidateSkill", cascade="all, delete-orphan", back_populates="candidate")
    work_history = relationship("WorkHistory", cascade="all, delete-orphan", order_by="WorkHistory.start_date.desc()")
    education = relationship("Education", cascade="all, delete-orphan")
    certifications = relationship("Certification", cascade="all, delete-orphan")
    resumes = relationship("CandidateResume", cascade="all, delete-orphan", order_by="CandidateResume.id.desc()")

    def get_id(self) -> str:
        return f"c:{self.id}"

    @property
    def kind(self) -> str:
        return "candidate"

    @property
    def experience_years(self) -> float:
        return round(self.total_experience_months / 12, 1)

    @property
    def primary_resume(self):
        for r in self.resumes:
            if r.is_primary:
                return r
        return self.resumes[0] if self.resumes else None


class CandidateResume(Base):
    __tablename__ = "candidate_resumes"
    __admin__ = {"label": "Resumes", "group": "Recruitment", "list": ["candidate_id", "original_name", "parse_status"],
                 "roles": HR_ROLES, "readonly": True, "hide": ["parsed_text"]}
    candidate_id: Mapped[int] = mapped_column(ForeignKey("candidates.id", ondelete="CASCADE"), index=True)
    file_path: Mapped[str] = mapped_column(String(400))
    original_name: Mapped[str] = mapped_column(String(255), default="")
    parsed_text: Mapped[str] = mapped_column(Text, default="")
    parsed_json: Mapped[dict] = mapped_column(JSON, default=dict)
    parse_status: Mapped[str] = mapped_column(String(20), default="pending")  # pending | done | failed
    is_primary: Mapped[bool] = mapped_column(Boolean, default=True)


class CandidateSkill(Base):
    __tablename__ = "candidate_skills"
    __table_args__ = (UniqueConstraint("candidate_id", "skill_id"),)
    candidate_id: Mapped[int] = mapped_column(ForeignKey("candidates.id", ondelete="CASCADE"), index=True)
    skill_id: Mapped[int] = mapped_column(ForeignKey("skills.id"))
    proficiency: Mapped[int] = mapped_column(Integer, default=2)  # 1 beginner .. 4 expert
    years: Mapped[float] = mapped_column(Float, default=1)
    last_used_year: Mapped[int] = mapped_column(Integer, default=0)
    candidate = relationship("Candidate", back_populates="skills")
    skill = relationship("Skill", lazy="joined")

    PROFICIENCY = {1: "Beginner", 2: "Intermediate", 3: "Advanced", 4: "Expert"}


class WorkHistory(Base):
    __tablename__ = "work_history"
    candidate_id: Mapped[int] = mapped_column(ForeignKey("candidates.id", ondelete="CASCADE"), index=True)
    company: Mapped[str] = mapped_column(String(160))
    title: Mapped[str] = mapped_column(String(160))
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)  # null = current
    location: Mapped[str] = mapped_column(String(160), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    skills_used: Mapped[str] = mapped_column(String(400), default="")


class Education(Base):
    __tablename__ = "education"
    candidate_id: Mapped[int] = mapped_column(ForeignKey("candidates.id", ondelete="CASCADE"), index=True)
    institution: Mapped[str] = mapped_column(String(200))
    qualification: Mapped[str] = mapped_column(String(200), default="")
    year: Mapped[str] = mapped_column(String(10), default="")


class Certification(Base):
    __tablename__ = "certifications"
    candidate_id: Mapped[int] = mapped_column(ForeignKey("candidates.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    issuer: Mapped[str] = mapped_column(String(160), default="")
    year: Mapped[str] = mapped_column(String(10), default="")


class Application(Base):
    __tablename__ = "applications"
    __admin__ = {"label": "Applications", "group": "Recruitment",
                 "list": ["reference_no", "full_name", "job", "status", "expected_ctc", "created_at"],
                 "search": ["full_name", "email", "reference_no"], "roles": HR_ROLES + ["hiring_manager"]}
    reference_no: Mapped[str] = mapped_column(String(30), unique=True, index=True)
    job_id: Mapped[int | None] = mapped_column(ForeignKey("jobs.id"), nullable=True)
    candidate_id: Mapped[int | None] = mapped_column(ForeignKey("candidates.id"), nullable=True)
    full_name: Mapped[str] = mapped_column(String(160))
    email: Mapped[str] = mapped_column(String(200))
    phone: Mapped[str] = mapped_column(String(40))
    location: Mapped[str] = mapped_column(String(160), default="")
    experience_years: Mapped[float] = mapped_column(Float, default=0)
    notice_days: Mapped[int] = mapped_column(Integer, default=30)
    current_ctc: Mapped[float] = mapped_column(Float, default=0)
    expected_ctc: Mapped[float] = mapped_column(Float, default=0)
    linkedin_url: Mapped[str] = mapped_column(String(300), default="")
    cv_path: Mapped[str] = mapped_column(String(400), default="")
    cv_name: Mapped[str] = mapped_column(String(255), default="")
    cover_note: Mapped[str] = mapped_column(Text, default="")
    answers: Mapped[dict] = mapped_column(JSON, default=dict)
    consent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="New")  # New | Shortlisted | Interview | Offer | Rejected | Hired | Withdrawn
    status_history: Mapped[list] = mapped_column(JSON, default=list)
    notes: Mapped[str] = mapped_column(Text, default="")
    email_status: Mapped[str] = mapped_column(String(20), default="queued")
    job = relationship("JobOpening")
    candidate = relationship("Candidate")

    STATUSES = ["New", "Shortlisted", "Interview", "Offer", "Hired", "Rejected", "Withdrawn"]


class MatchWeight(Base):
    __tablename__ = "match_weights"
    __admin__ = {"label": "Match weights", "group": "Recruitment",
                 "list": ["job_id", "skills", "experience", "salary", "similarity", "location_notice"],
                 "roles": HR_ROLES}
    job_id: Mapped[int | None] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), nullable=True, unique=True)
    skills: Mapped[float] = mapped_column(Float, default=35)
    experience: Mapped[float] = mapped_column(Float, default=20)
    salary: Mapped[float] = mapped_column(Float, default=20)
    similarity: Mapped[float] = mapped_column(Float, default=15)
    location_notice: Mapped[float] = mapped_column(Float, default=10)


class SalaryBand(Base):
    __tablename__ = "salary_bands"
    __admin__ = {"label": "Salary bands", "group": "Recruitment", "list": ["role_family", "level", "ctc_min", "ctc_max"],
                 "roles": HR_ROLES}
    role_family: Mapped[str] = mapped_column(String(120))
    level: Mapped[str] = mapped_column(String(40))
    ctc_min: Mapped[float] = mapped_column(Float)
    ctc_max: Mapped[float] = mapped_column(Float)
    currency: Mapped[str] = mapped_column(String(5), default="INR")


class MatchScore(Base):
    __tablename__ = "match_scores"
    __table_args__ = (UniqueConstraint("job_id", "candidate_id"),)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    candidate_id: Mapped[int] = mapped_column(ForeignKey("candidates.id", ondelete="CASCADE"), index=True)
    total: Mapped[float] = mapped_column(Float, default=0)
    sub_scores: Mapped[dict] = mapped_column(JSON, default=dict)
    reasons: Mapped[list] = mapped_column(JSON, default=list)
    salary_label: Mapped[str] = mapped_column(String(60), default="")
    excluded_reason: Mapped[str] = mapped_column(String(300), default="")
    weights_snapshot: Mapped[dict] = mapped_column(JSON, default=dict)
    candidate = relationship("Candidate")
    job = relationship("JobOpening")


class CandidateNote(Base):
    __tablename__ = "candidate_notes"
    candidate_id: Mapped[int] = mapped_column(ForeignKey("candidates.id", ondelete="CASCADE"), index=True)
    job_id: Mapped[int | None] = mapped_column(ForeignKey("jobs.id"), nullable=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("admin_users.id"))
    text: Mapped[str] = mapped_column(Text, default="")
    rating: Mapped[int] = mapped_column(Integer, default=0)
    decision: Mapped[str] = mapped_column(String(20), default="")  # shortlist | reject | ""
    author = relationship("AdminUser")
