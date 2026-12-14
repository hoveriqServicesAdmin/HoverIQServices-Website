"""Site content: settings, pages, blocks, products, services, people, offices, FAQs."""
from __future__ import annotations

from sqlalchemy import JSON, Boolean, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..db import Base

CONTENT_ROLES = ["super_admin", "content_editor"]


class SiteSetting(Base):
    __tablename__ = "site_settings"
    __admin__ = {"label": "Site settings", "group": "Settings", "list": ["key", "value", "type"],
                 "search": ["key", "value"], "roles": ["super_admin"]}
    key: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    value: Mapped[str] = mapped_column(Text, default="")
    type: Mapped[str] = mapped_column(String(20), default="text")  # text | email | number | json | colour | bool
    description: Mapped[str] = mapped_column(String(255), default="")


class Page(Base):
    __tablename__ = "pages"
    __admin__ = {"label": "Pages", "group": "Content", "list": ["slug", "title", "is_active"],
                 "search": ["title", "slug"], "roles": CONTENT_ROLES}
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(200))
    subtitle: Mapped[str] = mapped_column(String(300), default="")
    hero_image: Mapped[str] = mapped_column(String(500), default="")
    body_html: Mapped[str] = mapped_column(Text, default="")
    seo_title: Mapped[str] = mapped_column(String(200), default="")
    seo_description: Mapped[str] = mapped_column(String(300), default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class ContentBlock(Base):
    """Any editable section on any page, addressed by page + key."""
    __tablename__ = "content_blocks"
    __admin__ = {"label": "Content blocks", "group": "Content",
                 "list": ["page", "key", "heading", "display_order", "is_active"],
                 "search": ["page", "key", "heading"], "roles": CONTENT_ROLES}
    page: Mapped[str] = mapped_column(String(60), index=True)
    key: Mapped[str] = mapped_column(String(80), index=True)
    block_type: Mapped[str] = mapped_column(String(30), default="text")  # text | image-text | card | value | cta
    overline: Mapped[str] = mapped_column(String(120), default="")
    heading: Mapped[str] = mapped_column(String(250), default="")
    body_html: Mapped[str] = mapped_column(Text, default="")
    image_url: Mapped[str] = mapped_column(String(500), default="")
    icon: Mapped[str] = mapped_column(String(60), default="")
    cta_label: Mapped[str] = mapped_column(String(80), default="")
    cta_url: Mapped[str] = mapped_column(String(300), default="")
    display_order: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class HeroSlide(Base):
    __tablename__ = "hero_slides"
    __admin__ = {"label": "Hero slides", "group": "Content", "list": ["headline", "display_order", "is_active"],
                 "search": ["headline"], "roles": CONTENT_ROLES}
    overline: Mapped[str] = mapped_column(String(120), default="")
    headline: Mapped[str] = mapped_column(String(200))
    subline: Mapped[str] = mapped_column(String(400), default="")
    image_url: Mapped[str] = mapped_column(String(500), default="")
    cta_label: Mapped[str] = mapped_column(String(80), default="")
    cta_url: Mapped[str] = mapped_column(String(300), default="")
    cta2_label: Mapped[str] = mapped_column(String(80), default="")
    cta2_url: Mapped[str] = mapped_column(String(300), default="")
    display_order: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Stat(Base):
    __tablename__ = "stats"
    __admin__ = {"label": "Home counters", "group": "Content", "list": ["label", "value", "suffix", "display_order"],
                 "roles": CONTENT_ROLES}
    label: Mapped[str] = mapped_column(String(120))
    value: Mapped[int] = mapped_column(Integer, default=0)
    suffix: Mapped[str] = mapped_column(String(10), default="")
    display_order: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Milestone(Base):
    __tablename__ = "milestones"
    __admin__ = {"label": "Story milestones", "group": "Content", "list": ["year", "title", "is_active"],
                 "roles": CONTENT_ROLES}
    year: Mapped[str] = mapped_column(String(10))
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    display_order: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Media(Base):
    __tablename__ = "media"
    __admin__ = {"label": "Media library", "group": "Content", "list": ["url", "alt_text", "licence"],
                 "search": ["url", "alt_text", "credit"], "roles": CONTENT_ROLES}
    url: Mapped[str] = mapped_column(String(500))
    alt_text: Mapped[str] = mapped_column(String(300), default="")
    width: Mapped[int] = mapped_column(Integer, default=0)
    height: Mapped[int] = mapped_column(Integer, default=0)
    credit: Mapped[str] = mapped_column(String(200), default="")
    licence: Mapped[str] = mapped_column(String(120), default="")
    source_url: Mapped[str] = mapped_column(String(500), default="")


class Industry(Base):
    __tablename__ = "industries"
    __admin__ = {"label": "Industries", "group": "Products", "list": ["name", "slug"], "roles": CONTENT_ROLES}
    name: Mapped[str] = mapped_column(String(80))
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    icon: Mapped[str] = mapped_column(String(60), default="")


class Product(Base):
    __tablename__ = "products"
    __admin__ = {"label": "Products", "group": "Products",
                 "list": ["name", "industry", "is_featured", "display_order", "is_active"],
                 "search": ["name", "tagline"], "roles": CONTENT_ROLES}
    name: Mapped[str] = mapped_column(String(120))
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    industry_id: Mapped[int | None] = mapped_column(ForeignKey("industries.id"), nullable=True)
    tagline: Mapped[str] = mapped_column(String(250), default="")
    summary: Mapped[str] = mapped_column(Text, default="")
    description_html: Mapped[str] = mapped_column(Text, default="")
    hero_image: Mapped[str] = mapped_column(String(500), default="")
    card_image: Mapped[str] = mapped_column(String(500), default="")
    accent: Mapped[str] = mapped_column(String(20), default="#2F6BFF")
    platforms: Mapped[str] = mapped_column(String(200), default="")
    audience: Mapped[str] = mapped_column(String(300), default="")
    integrations: Mapped[str] = mapped_column(String(400), default="")
    demo_url: Mapped[str] = mapped_column(String(300), default="")
    brochure_url: Mapped[str] = mapped_column(String(300), default="")
    gated_video_url: Mapped[str] = mapped_column(String(300), default="")
    is_featured: Mapped[bool] = mapped_column(Boolean, default=True)
    display_order: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    seo_title: Mapped[str] = mapped_column(String(200), default="")
    seo_description: Mapped[str] = mapped_column(String(300), default="")

    industry = relationship("Industry", lazy="joined")
    features = relationship("ProductFeature", order_by="ProductFeature.display_order",
                            cascade="all, delete-orphan", back_populates="product")


class ProductFeature(Base):
    __tablename__ = "product_features"
    __admin__ = {"label": "Product features", "group": "Products", "list": ["product", "title", "display_order"],
                 "search": ["title"], "roles": CONTENT_ROLES}
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(160))
    body: Mapped[str] = mapped_column(Text, default="")
    icon: Mapped[str] = mapped_column(String(60), default="check")
    image_url: Mapped[str] = mapped_column(String(500), default="")
    is_highlight: Mapped[bool] = mapped_column(Boolean, default=False)
    display_order: Mapped[int] = mapped_column(Integer, default=0)
    product = relationship("Product", back_populates="features")


class Service(Base):
    __tablename__ = "services"
    __admin__ = {"label": "Services", "group": "Services", "list": ["name", "is_featured", "display_order", "is_active"],
                 "search": ["name", "summary"], "roles": CONTENT_ROLES}
    name: Mapped[str] = mapped_column(String(120))
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    icon: Mapped[str] = mapped_column(String(60), default="layers")
    summary: Mapped[str] = mapped_column(Text, default="")
    problem: Mapped[str] = mapped_column(Text, default="")
    description_html: Mapped[str] = mapped_column(Text, default="")
    hero_image: Mapped[str] = mapped_column(String(500), default="")
    card_image: Mapped[str] = mapped_column(String(500), default="")
    tech_stack: Mapped[str] = mapped_column(String(500), default="")
    is_featured: Mapped[bool] = mapped_column(Boolean, default=True)
    display_order: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    seo_title: Mapped[str] = mapped_column(String(200), default="")
    seo_description: Mapped[str] = mapped_column(String(300), default="")
    capabilities = relationship("ServiceCapability", order_by="ServiceCapability.display_order",
                                cascade="all, delete-orphan", back_populates="service")


class ServiceCapability(Base):
    __tablename__ = "service_capabilities"
    __admin__ = {"label": "Service capabilities", "group": "Services", "list": ["service", "title", "display_order"],
                 "roles": CONTENT_ROLES}
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(160))
    body: Mapped[str] = mapped_column(Text, default="")
    icon: Mapped[str] = mapped_column(String(60), default="check")
    display_order: Mapped[int] = mapped_column(Integer, default=0)
    service = relationship("Service", back_populates="capabilities")


class CaseStudy(Base):
    __tablename__ = "case_studies"
    __admin__ = {"label": "Case studies", "group": "Content", "list": ["title", "industry", "is_active"],
                 "search": ["title", "client_name"], "roles": CONTENT_ROLES}
    title: Mapped[str] = mapped_column(String(200))
    client_name: Mapped[str] = mapped_column(String(160), default="")
    industry: Mapped[str] = mapped_column(String(120), default="")
    challenge: Mapped[str] = mapped_column(Text, default="")
    solution: Mapped[str] = mapped_column(Text, default="")
    outcome_metric: Mapped[str] = mapped_column(String(200), default="")
    quote: Mapped[str] = mapped_column(Text, default="")
    image_url: Mapped[str] = mapped_column(String(500), default="")
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id"), nullable=True)
    service_id: Mapped[int | None] = mapped_column(ForeignKey("services.id"), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)


class Person(Base):
    __tablename__ = "people"
    __admin__ = {"label": "People (leadership)", "group": "Company",
                 "list": ["full_name", "title", "group", "display_order", "is_active"],
                 "search": ["full_name", "title", "department"], "roles": CONTENT_ROLES}
    full_name: Mapped[str] = mapped_column(String(160))
    title: Mapped[str] = mapped_column(String(160))
    department: Mapped[str] = mapped_column(String(120), default="")
    group: Mapped[str] = mapped_column(String(30), default="leadership")  # leadership | key
    short_bio: Mapped[str] = mapped_column(Text, default="")
    full_bio: Mapped[str] = mapped_column(Text, default="")
    focus_areas: Mapped[str] = mapped_column(String(400), default="")
    quote: Mapped[str] = mapped_column(Text, default="")
    photo_url: Mapped[str] = mapped_column(String(500), default="")
    linkedin_url: Mapped[str] = mapped_column(String(300), default="")
    is_featured: Mapped[bool] = mapped_column(Boolean, default=False)
    display_order: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    @property
    def initials(self) -> str:
        parts = [p for p in self.full_name.replace(".", " ").split() if p[:1].isalpha()]
        return "".join(p[0] for p in parts[:2]).upper() or "HQ"


class Office(Base):
    __tablename__ = "offices"
    __admin__ = {"label": "Offices", "group": "Company", "list": ["name", "city", "is_headquarters", "is_active"],
                 "search": ["name", "city", "address"], "roles": CONTENT_ROLES}
    name: Mapped[str] = mapped_column(String(160))
    city: Mapped[str] = mapped_column(String(120))
    state: Mapped[str] = mapped_column(String(120), default="")
    country: Mapped[str] = mapped_column(String(120), default="India")
    address: Mapped[str] = mapped_column(Text, default="")
    phone: Mapped[str] = mapped_column(String(60), default="")
    email: Mapped[str] = mapped_column(String(160), default="")
    latitude: Mapped[float] = mapped_column(Float, default=0.0)
    longitude: Mapped[float] = mapped_column(Float, default=0.0)
    hours: Mapped[str] = mapped_column(String(160), default="Mon to Fri, 9:30 to 18:30 IST")
    is_headquarters: Mapped[bool] = mapped_column(Boolean, default=False)
    photo_url: Mapped[str] = mapped_column(String(500), default="")
    display_order: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Faq(Base):
    __tablename__ = "faqs"
    __admin__ = {"label": "FAQs (chat)", "group": "Chat", "list": ["question", "category", "scope", "helpful_count", "is_active"],
                 "search": ["question", "keywords", "answer_html"], "roles": CONTENT_ROLES + ["sales"]}
    question: Mapped[str] = mapped_column(String(300))
    answer_html: Mapped[str] = mapped_column(Text)
    keywords: Mapped[str] = mapped_column(String(400), default="")
    category: Mapped[str] = mapped_column(String(60), default="General")
    scope: Mapped[str] = mapped_column(String(60), default="global")  # global | product:<slug> | service:<slug> | careers
    related_url: Mapped[str] = mapped_column(String(300), default="")
    related_label: Mapped[str] = mapped_column(String(120), default="")
    helpful_count: Mapped[int] = mapped_column(Integer, default=0)
    unhelpful_count: Mapped[int] = mapped_column(Integer, default=0)
    display_order: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class ChatSession(Base):
    __tablename__ = "chat_sessions"
    __admin__ = {"label": "Chat sessions", "group": "Chat", "list": ["token", "page_url", "visitor_label", "created_at"],
                 "search": ["visitor_label", "page_url"], "roles": ["super_admin", "sales", "key_people"], "readonly": True}
    token: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    page_url: Mapped[str] = mapped_column(String(400), default="")
    visitor_label: Mapped[str] = mapped_column(String(200), default="Guest")
    client_company_id: Mapped[int | None] = mapped_column(ForeignKey("client_companies.id"), nullable=True)
    messages = relationship("ChatMessage", order_by="ChatMessage.id", cascade="all, delete-orphan")


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    __admin__ = {"label": "Chat messages", "group": "Chat", "list": ["session_id", "sender", "text", "score", "matched_faq_id"],
                 "search": ["text"], "roles": ["super_admin", "sales", "key_people"], "readonly": True}
    session_id: Mapped[int] = mapped_column(ForeignKey("chat_sessions.id", ondelete="CASCADE"), index=True)
    sender: Mapped[str] = mapped_column(String(10))  # visitor | bot
    text: Mapped[str] = mapped_column(Text)
    matched_faq_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    score: Mapped[float] = mapped_column(Float, default=0.0)
    unanswered: Mapped[bool] = mapped_column(Boolean, default=False)


class EmailTemplate(Base):
    __tablename__ = "email_templates"
    __admin__ = {"label": "Email templates", "group": "Settings", "list": ["key", "subject"],
                 "search": ["key", "subject"], "roles": ["super_admin", "content_editor"]}
    key: Mapped[str] = mapped_column(String(80), unique=True)
    subject: Mapped[str] = mapped_column(String(250))
    body_html: Mapped[str] = mapped_column(Text)


class EmailLog(Base):
    __tablename__ = "email_log"
    __admin__ = {"label": "Email log", "group": "Settings", "list": ["to", "subject", "status", "attempts", "created_at"],
                 "search": ["to", "subject"], "roles": ["super_admin"], "readonly": True}
    to: Mapped[str] = mapped_column(String(400))
    subject: Mapped[str] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(String(20), default="queued")  # queued | sent | outbox | failed
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str] = mapped_column(Text, default="")
    meta: Mapped[dict] = mapped_column(JSON, default=dict)


class BackgroundTask(Base):
    """Database-backed job queue (no extra broker needed)."""
    __tablename__ = "background_tasks"
    __admin__ = {"label": "Background tasks", "group": "Settings", "list": ["name", "status", "attempts", "created_at"],
                 "roles": ["super_admin"], "readonly": True}
    name: Mapped[str] = mapped_column(String(80), index=True)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(20), default="queued", index=True)  # queued | running | done | failed
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3)
    error: Mapped[str] = mapped_column(Text, default="")
