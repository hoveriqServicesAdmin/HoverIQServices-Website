"""Clients, enquiries, demo requests, estimates, leads, admin users and audit."""
from __future__ import annotations

from datetime import date, datetime

from flask_login import UserMixin
from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..db import Base

SALES_ROLES = ["super_admin", "sales", "key_people"]
EST_ROLES = ["super_admin", "delivery_analyst", "key_people"]


# ---------------------------------------------------------------- admin users
class AdminUser(UserMixin, Base):
    __tablename__ = "admin_users"
    __admin__ = {"label": "Admin users", "group": "Settings", "list": ["name", "email", "role", "department", "is_active"],
                 "search": ["name", "email"], "roles": ["super_admin"], "hide": ["password_hash"]}
    email: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(160))
    password_hash: Mapped[str] = mapped_column(String(300), default="")
    # super_admin | content_editor | hr | hiring_manager | sales | key_people | delivery_analyst
    role: Mapped[str] = mapped_column(String(30), default="content_editor")
    department: Mapped[str] = mapped_column(String(120), default="")
    is_active_user: Mapped[bool] = mapped_column("is_active", Boolean, default=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    ROLES = {
        "super_admin": "Super admin",
        "content_editor": "Content editor",
        "hr": "HR",
        "hiring_manager": "Hiring manager",
        "sales": "Sales / Business ops",
        "key_people": "Key people (CEO, CTO, CFO)",
        "delivery_analyst": "Delivery analyst",
    }

    def get_id(self) -> str:
        return f"a:{self.id}"

    @property
    def is_active(self) -> bool:  # Flask-Login
        return bool(self.is_active_user)

    @property
    def kind(self) -> str:
        return "admin"

    def has_role(self, *roles: str) -> bool:
        return self.role == "super_admin" or self.role in roles


class AuditLog(Base):
    __tablename__ = "audit_log"
    __admin__ = {"label": "Audit log", "group": "Settings", "list": ["actor", "action", "entity", "entity_id", "created_at"],
                 "search": ["actor", "action", "entity"], "roles": ["super_admin", "key_people"], "readonly": True}
    actor: Mapped[str] = mapped_column(String(200))
    action: Mapped[str] = mapped_column(String(80))
    entity: Mapped[str] = mapped_column(String(80), default="")
    entity_id: Mapped[str] = mapped_column(String(40), default="")
    detail: Mapped[str] = mapped_column(Text, default="")
    ip: Mapped[str] = mapped_column(String(60), default="")


# ---------------------------------------------------------------- clients
class ClientCompany(Base):
    __tablename__ = "client_companies"
    __admin__ = {"label": "Client companies", "group": "Business desk", "list": ["name", "industry", "country", "state", "status"],
                 "search": ["name", "gstin", "website"], "roles": SALES_ROLES}
    name: Mapped[str] = mapped_column(String(200))
    industry: Mapped[str] = mapped_column(String(120), default="")
    country: Mapped[str] = mapped_column(String(80), default="India")
    state: Mapped[str] = mapped_column(String(80), default="")
    gstin: Mapped[str] = mapped_column(String(20), default="")
    website: Mapped[str] = mapped_column(String(200), default="")
    status: Mapped[str] = mapped_column(String(20), default="approved")  # pending | approved | blocked
    ai_allowed: Mapped[bool] = mapped_column(Boolean, default=True)
    users = relationship("ClientUser", back_populates="company")


class ClientUser(UserMixin, Base):
    __tablename__ = "client_users"
    __admin__ = {"label": "Client users", "group": "Business desk", "list": ["name", "email", "company", "role"],
                 "search": ["name", "email"], "roles": SALES_ROLES, "hide": ["password_hash"]}
    company_id: Mapped[int] = mapped_column(ForeignKey("client_companies.id"))
    email: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(300), default="")
    name: Mapped[str] = mapped_column(String(160))
    designation: Mapped[str] = mapped_column(String(120), default="")
    phone: Mapped[str] = mapped_column(String(40), default="")
    role: Mapped[str] = mapped_column(String(20), default="admin")  # admin | member
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    company = relationship("ClientCompany", back_populates="users", lazy="joined")

    def get_id(self) -> str:
        return f"u:{self.id}"

    @property
    def kind(self) -> str:
        return "client"


class Enquiry(Base):
    __tablename__ = "enquiries"
    __admin__ = {"label": "Enquiries", "group": "Business desk", "list": ["ref_no", "source", "name", "company", "interest", "status"],
                 "search": ["name", "email", "company", "message"], "roles": SALES_ROLES}
    ref_no: Mapped[str] = mapped_column(String(30), unique=True, index=True)
    source: Mapped[str] = mapped_column(String(40), default="contact")  # contact | chat | product | service | portal
    name: Mapped[str] = mapped_column(String(160))
    email: Mapped[str] = mapped_column(String(200))
    phone: Mapped[str] = mapped_column(String(40), default="")
    company: Mapped[str] = mapped_column(String(200), default="")
    interest: Mapped[str] = mapped_column(String(200), default="")
    message: Mapped[str] = mapped_column(Text, default="")
    page_url: Mapped[str] = mapped_column(String(400), default="")
    client_company_id: Mapped[int | None] = mapped_column(ForeignKey("client_companies.id"), nullable=True)
    client_user_id: Mapped[int | None] = mapped_column(ForeignKey("client_users.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="New")
    email_status: Mapped[str] = mapped_column(String(20), default="queued")


class DemoRequest(Base):
    __tablename__ = "demo_requests"
    __admin__ = {"label": "Demo requests", "group": "Business desk", "list": ["ref_no", "company", "products", "status", "scheduled_at"],
                 "search": ["ref_no", "focus"], "roles": SALES_ROLES}
    ref_no: Mapped[str] = mapped_column(String(30), unique=True, index=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("client_companies.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("client_users.id"))
    products: Mapped[str] = mapped_column(String(300), default="")
    preferred_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    preferred_slot: Mapped[str] = mapped_column(String(60), default="")
    timezone: Mapped[str] = mapped_column(String(60), default="Asia/Kolkata")
    attendees: Mapped[int] = mapped_column(Integer, default=1)
    focus: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(30), default="Received")  # Received | Scheduled | Completed | Cancelled
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    company = relationship("ClientCompany")
    user = relationship("ClientUser")


# ---------------------------------------------------------------- estimation
class Requirement(Base):
    __tablename__ = "requirements"
    __admin__ = {"label": "Requirements", "group": "Estimation", "list": ["title", "company_id", "created_at"],
                 "search": ["title", "text"], "roles": EST_ROLES + ["sales"], "readonly": True}
    company_id: Mapped[int | None] = mapped_column(ForeignKey("client_companies.id"), nullable=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("client_users.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(200), default="New product")
    text: Mapped[str] = mapped_column(Text, default="")
    file_path: Mapped[str] = mapped_column(String(400), default="")
    file_name: Mapped[str] = mapped_column(String(255), default="")
    guided: Mapped[dict] = mapped_column(JSON, default=dict)


class Estimate(Base):
    __tablename__ = "estimates"
    __admin__ = {"label": "Estimates", "group": "Estimation",
                 "list": ["ref_no", "version", "engine", "status", "sprints", "total_inr", "created_at"],
                 "search": ["ref_no"], "roles": EST_ROLES + ["sales"], "readonly": True,
                 "hide": ["backlog", "plan", "totals", "events"]}
    ref_no: Mapped[str] = mapped_column(String(30), index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    requirement_id: Mapped[int] = mapped_column(ForeignKey("requirements.id"))
    company_id: Mapped[int | None] = mapped_column(ForeignKey("client_companies.id"), nullable=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("client_users.id"), nullable=True)
    engine: Mapped[str] = mapped_column(String(20), default="rules")  # claude | rules
    model: Mapped[str] = mapped_column(String(80), default="")
    status: Mapped[str] = mapped_column(String(20), default="queued")  # queued | running | ready | review | sent | failed
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False)
    progress: Mapped[int] = mapped_column(Integer, default=0)
    sprints: Mapped[int] = mapped_column(Integer, default=0)
    weeks: Mapped[int] = mapped_column(Integer, default=0)
    total_inr: Mapped[float] = mapped_column(Float, default=0)
    currency: Mapped[str] = mapped_column(String(5), default="INR")
    options: Mapped[dict] = mapped_column(JSON, default=dict)
    backlog: Mapped[dict] = mapped_column(JSON, default=dict)   # {"epics": [...], "risks": [...], "questions": [...]}
    plan: Mapped[dict] = mapped_column(JSON, default=dict)      # {"sprints": [...]}
    totals: Mapped[dict] = mapped_column(JSON, default=dict)    # full cost breakdown
    valid_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    pdf_path: Mapped[str] = mapped_column(String(400), default="")
    error: Mapped[str] = mapped_column(Text, default="")
    requirement = relationship("Requirement")
    company = relationship("ClientCompany")
    user = relationship("ClientUser")

    @property
    def label(self) -> str:
        return f"{self.ref_no} v{self.version}"


class EstimateEvent(Base):
    __tablename__ = "estimate_events"
    estimate_id: Mapped[int] = mapped_column(ForeignKey("estimates.id", ondelete="CASCADE"), index=True)
    seq: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(30))   # step | epic | story | sprint | cost | done | error | info
    step: Mapped[str] = mapped_column(String(30), default="")
    percent: Mapped[int] = mapped_column(Integer, default=0)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)


class RateCard(Base):
    __tablename__ = "rate_card"
    __admin__ = {"label": "Rate card", "group": "Estimation", "list": ["role", "day_rate", "currency", "is_active"],
                 "roles": ["super_admin", "key_people", "delivery_analyst"]}
    role: Mapped[str] = mapped_column(String(80), unique=True)
    day_rate: Mapped[float] = mapped_column(Float)
    currency: Mapped[str] = mapped_column(String(5), default="INR")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class TeamTemplate(Base):
    __tablename__ = "team_templates"
    __admin__ = {"label": "Team templates", "group": "Estimation", "list": ["key", "name"],
                 "roles": ["super_admin", "delivery_analyst", "key_people"]}
    key: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    roles: Mapped[dict] = mapped_column(JSON, default=dict)  # {"Tech lead": 1, "Developer": 2, ...}


class EstimationRule(Base):
    __tablename__ = "estimation_rules"
    __admin__ = {"label": "Estimation rules (fallback)", "group": "Estimation",
                 "list": ["kind", "label", "pattern", "points_delta", "is_active"],
                 "search": ["label", "pattern"], "roles": ["super_admin", "delivery_analyst"]}
    kind: Mapped[str] = mapped_column(String(20))   # epic | complexity | simple
    label: Mapped[str] = mapped_column(String(120))  # epic name or rule name
    pattern: Mapped[str] = mapped_column(String(500))  # regular expression (case-insensitive)
    points_delta: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class StandardEpic(Base):
    __tablename__ = "standard_epics"
    __admin__ = {"label": "Standard epics", "group": "Estimation", "list": ["title", "is_active"],
                 "roles": ["super_admin", "delivery_analyst"]}
    title: Mapped[str] = mapped_column(String(160))
    goal: Mapped[str] = mapped_column(String(300), default="")
    stories: Mapped[list] = mapped_column(JSON, default=list)  # [{"title":..., "points":3, "type":"non-functional"}]
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class PromptTemplate(Base):
    __tablename__ = "prompt_templates"
    __admin__ = {"label": "Claude prompts", "group": "Estimation", "list": ["key", "version", "is_active"],
                 "roles": ["super_admin", "delivery_analyst"]}
    key: Mapped[str] = mapped_column(String(60))
    version: Mapped[int] = mapped_column(Integer, default=1)
    text: Mapped[str] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class TaxRule(Base):
    __tablename__ = "tax_rules"
    __admin__ = {"label": "Tax rules", "group": "Estimation", "list": ["scope", "tax_name", "rate_pct", "note"],
                 "roles": ["super_admin", "key_people"]}
    scope: Mapped[str] = mapped_column(String(20))  # intra_state | inter_state | export
    tax_name: Mapped[str] = mapped_column(String(80))
    rate_pct: Mapped[float] = mapped_column(Float)
    note: Mapped[str] = mapped_column(String(300), default="")


class CurrencyRate(Base):
    __tablename__ = "currency_rates"
    __admin__ = {"label": "Currency rates", "group": "Estimation", "list": ["currency", "rate_to_inr", "symbol"],
                 "roles": ["super_admin", "key_people"]}
    currency: Mapped[str] = mapped_column(String(5), unique=True)
    rate_to_inr: Mapped[float] = mapped_column(Float)  # 1 unit of currency = X INR
    symbol: Mapped[str] = mapped_column(String(5), default="")


# ---------------------------------------------------------------- leads
class Lead(Base):
    __tablename__ = "leads"
    __admin__ = {"label": "Leads", "group": "Business desk",
                 "list": ["ref_no", "type", "company_name", "contact_name", "status", "value_inr", "created_at"],
                 "search": ["ref_no", "company_name", "contact_name", "email"], "roles": SALES_ROLES}
    ref_no: Mapped[str] = mapped_column(String(30), index=True)
    type: Mapped[str] = mapped_column(String(30))  # Enquiry | Chat | Demo | Estimate | Application
    title: Mapped[str] = mapped_column(String(250), default="")
    company_name: Mapped[str] = mapped_column(String(200), default="")
    contact_name: Mapped[str] = mapped_column(String(160), default="")
    email: Mapped[str] = mapped_column(String(200), default="")
    phone: Mapped[str] = mapped_column(String(40), default="")
    product: Mapped[str] = mapped_column(String(160), default="")
    source: Mapped[str] = mapped_column(String(60), default="")
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("admin_users.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="New")
    value_inr: Mapped[float] = mapped_column(Float, default=0)
    sla_due_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    related_type: Mapped[str] = mapped_column(String(30), default="")
    related_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    client_company_id: Mapped[int | None] = mapped_column(ForeignKey("client_companies.id"), nullable=True)
    owner = relationship("AdminUser")
    notes = relationship("LeadNote", order_by="LeadNote.id.desc()", cascade="all, delete-orphan")

    STATUSES = ["New", "Contacted", "Demo / Discovery", "Proposal sent", "Won", "Lost"]


class LeadNote(Base):
    __tablename__ = "lead_notes"
    lead_id: Mapped[int] = mapped_column(ForeignKey("leads.id", ondelete="CASCADE"), index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("admin_users.id"))
    text: Mapped[str] = mapped_column(Text)
    author = relationship("AdminUser")
