"""All database models. Import from here: ``from app.models import Product``."""
from .business import (  # noqa: F401
    AdminUser, AuditLog, ClientCompany, ClientUser, CurrencyRate, DemoRequest, Enquiry, Estimate,
    EstimateEvent, EstimationRule, Lead, LeadNote, PromptTemplate, RateCard, Requirement, StandardEpic,
    TaxRule, TeamTemplate,
)
from .careers import (  # noqa: F401
    Application, Candidate, CandidateNote, CandidateResume, CandidateSkill, Certification, Education,
    JobOpening, JobQuestion, JobSkill, MatchScore, MatchWeight, SalaryBand, Skill, WorkHistory,
)
from .content import (  # noqa: F401
    BackgroundTask, CaseStudy, ChatMessage, ChatSession, ContentBlock, EmailLog, EmailTemplate, Faq,
    HeroSlide, Industry, Media, Milestone, Office, Page, Person, Product, ProductFeature, Service,
    ServiceCapability, SiteSetting, Stat,
)

# Models shown in the generic admin, in menu order.
ADMIN_MODELS = [
    HeroSlide, ContentBlock, Stat, Milestone, Page, CaseStudy, Media,
    Product, ProductFeature, Industry, Service, ServiceCapability,
    Person, Office,
    Faq, ChatSession, ChatMessage,
    JobOpening, JobSkill, JobQuestion, Application, Candidate, CandidateResume, Skill, MatchWeight, SalaryBand,
    Lead, Enquiry, DemoRequest, ClientCompany, ClientUser,
    Estimate, Requirement, RateCard, TeamTemplate, EstimationRule, StandardEpic, PromptTemplate, TaxRule, CurrencyRate,
    SiteSetting, EmailTemplate, EmailLog, AdminUser, AuditLog, BackgroundTask,
]
