"""Initial content for HoverIQ. Everything here is editable later in the admin panel.

Copy marked "draft" was written from the project brief and must be reviewed by HoverIQ before launch.
Images are hot-linked HD photos from Unsplash (free to use under the Unsplash licence); replace them with
your own photography via Admin > Media library when available.
"""
from __future__ import annotations

import logging
import os
import secrets
from datetime import date, timedelta

from werkzeug.security import generate_password_hash

from app.db import db
from app.models import (AdminUser, ContentBlock, CurrencyRate, EstimationRule, Faq, HeroSlide, Industry, JobOpening,
                        JobQuestion, JobSkill, MatchWeight, Office, Page, Person, Product, ProductFeature,
                        PromptTemplate, RateCard, SalaryBand, Service, ServiceCapability, SiteSetting, Skill,
                        StandardEpic, Stat, TaxRule, TeamTemplate)

log = logging.getLogger("hoveriq.seed")


def img(photo_id: str, w: int = 2400) -> str:
    return f"https://images.unsplash.com/photo-{photo_id}?auto=format&fit=crop&w={w}&q=80"


IMG = {
    "hero_office": img("1497366216548-37526070297c"),
    "hero_team": img("1522071820081-009f0129c71c"),
    "hero_tech": img("1550751827-4bd374c3f58b"),
    "about": img("1486406146926-c627a92ad1ab"),
    "vision": img("1451187580459-43490279c0fa"),
    "workspace": img("1504384308090-c894fdcc538d"),
    "meeting": img("1600880292203-757bb62b4baf"),
    "careers": img("1521737604893-d14cc237f11d"),
    "culture": img("1517245386807-bb43f82c33c4"),
    "office": img("1497215728101-856f4ea42174"),
    "analytics": img("1460925895917-afdab827c52f"),
    "data": img("1551288049-bebda4e38f71"),
    "graph": img("1451187580459-43490279c0fa"),
    "devops": img("1558494949-ef010cbdcc31"),
    "ai": img("1677442136019-21780ecad995"),
    "web": img("1555066931-4365d14bab8c"),
    "mobile": img("1512941937669-90a1b58e7e9c"),
    "ecom": img("1607082348824-0a96f2a4b9da"),
    "retail": img("1556742049-0cfed4f6a45d"),
    "lab": img("1579154204601-01588f351e67"),
    "stars": img("1419242902214-272b3f66ee7a"),
}


def _admin():
    if db.query(AdminUser).count():
        return
    email = os.getenv("ADMIN_EMAIL", "admin@hoveriq.co.in").lower()
    pwd = os.getenv("ADMIN_PASSWORD") or secrets.token_urlsafe(12)
    db.add(AdminUser(email=email, name="HoverIQ Administrator", role="super_admin",
                     password_hash=generate_password_hash(pwd)))
    db.commit()
    if not os.getenv("ADMIN_PASSWORD"):
        log.warning("Created admin %s with a generated password: %s  (change it after first login)", email, pwd)
        try:
            from flask import current_app
            path = os.path.join(current_app.config["PRIVATE_ROOT"], "..", "initial-admin.txt")
            with open(path, "w") as fh:
                fh.write(f"email: {email}\npassword: {pwd}\n")
        except Exception:  # noqa: BLE001
            pass


def _settings():
    from app.utils import _DEFAULTS
    descriptions = {
        "mail.businessops": "Where every enquiry, chat lead, demo request, application and estimate is emailed",
        "est.max_stories_per_sprint": "Maximum user stories delivered in one 2-week sprint",
        "est.maintenance_pct": "Annual maintenance as % of development cost",
        "est.contingency_pct": "Contingency % for Claude-assisted estimates",
        "est.contingency_rules_pct": "Contingency % for rule-based (fallback) estimates",
        "est.lut_for_exports": "true = overseas clients are zero-rated (Letter of Undertaking held)",
        "est.show_instantly": "false = rule-based estimates wait for analyst approval before the client sees them",
        "chat.threshold": "0 to 1: minimum FAQ match confidence before handing over to a human",
        "company.state": "HoverIQ's GST registration state (decides CGST+SGST vs IGST)",
        "match.must_have_min_ratio": "Share of must-have skills a candidate needs to be recommended (0 to 1)",
    }
    for k, v in {**_DEFAULTS, "match.must_have_min_ratio": "0.5"}.items():
        if not db.query(SiteSetting).filter_by(key=k).first():
            t = "bool" if v in {"true", "false"} else ("json" if v.startswith("[") else "text")
            db.add(SiteSetting(key=k, value=v, type=t, description=descriptions.get(k, "")))


def _content():
    db.add_all([
        HeroSlide(overline="Software products and engineering services",
                  headline="Engineering intelligent software for what's next",
                  subline="HoverIQ builds mature products for commerce, healthcare and wellness, and delivers data, graph, "
                          "AI and cloud engineering for ambitious teams.",
                  image_url=IMG["hero_office"], cta_label="Explore our products", cta_url="/products",
                  cta2_label="Talk to us", cta2_url="/contact", display_order=1),
        HeroSlide(overline="Estimate studio", headline="From idea to sprint plan in minutes",
                  subline="Describe your product and watch it become epics, stories, a sprint plan and a transparent "
                          "cost estimate, live.",
                  image_url=IMG["analytics"], cta_label="Get an instant estimate", cta_url="/clients/estimate",
                  cta2_label="See our services", cta2_url="/services", display_order=2),
        HeroSlide(overline="Careers", headline="Build what's next with us",
                  subline="Join engineers who care about craft: data platforms, graph databases, agentic AI and "
                          "beautiful products.",
                  image_url=IMG["hero_team"], cta_label="View open roles", cta_url="/careers",
                  cta2_label="Create your profile", cta2_url="/careers/me/join", display_order=3),
    ])
    db.add_all([
        Stat(label="Mature software products", value=4, display_order=1),
        Stat(label="Engineering service practices", value=6, display_order=2),
        Stat(label="Weeks per delivery sprint", value=2, display_order=3),
        Stat(label="Hours to respond to every enquiry", value=24, display_order=4),
    ])
    B = ContentBlock
    db.add_all([
        B(page="home", key="intro", overline="Who we are", heading="A product company that also builds yours",
          body_html="<p>HoverIQ designs, builds and runs software. Our own products power online stores, diagnostic labs "
                    "and wellness brands, and the same engineering teams deliver data, graph, AI, cloud, web and mobile "
                    "projects for clients.</p><p>We work in transparent two-week sprints, so you always know what is "
                    "being built, what it costs and when it ships.</p>",
          image_url=IMG["workspace"], cta_label="About HoverIQ", cta_url="/about"),
        B(page="home", key="why", heading="Product thinking", icon="sparkles", display_order=1,
          body_html="<p>We build like product owners: measurable outcomes, not just delivered tickets.</p>"),
        B(page="home", key="why", heading="Transparent delivery", icon="calendar", display_order=2,
          body_html="<p>Two-week sprints, a visible backlog and an estimate you can inspect line by line.</p>"),
        B(page="home", key="why", heading="Secure by default", icon="shield", display_order=3,
          body_html="<p>Role-based access, encrypted transport, audit trails and data-protection-aware design.</p>"),
        B(page="home", key="why", heading="Long-term support", icon="lifebuoy", display_order=4,
          body_html="<p>Maintenance plans and SLAs keep your software healthy long after go-live.</p>"),
        B(page="home", key="why_intro", overline="Why HoverIQ", heading="Built to be trusted with what matters",
          body_html="<p>Enterprise discipline with the speed of a product team.</p>", image_url=IMG["meeting"]),
        B(page="home", key="estimate_cta", overline="New: Estimate studio",
          heading="Describe your product. Get a sprint plan and cost estimate, live.",
          body_html="<p>Our AI-assisted studio breaks your requirement into epics and stories, plans two-week sprints and "
                    "prices them from our published rate card. Download it as a PDF.</p>",
          image_url=IMG["analytics"], cta_label="Try the estimate studio", cta_url="/clients/estimate"),
        B(page="about", key="hero", heading="About HoverIQ",
          body_html="<p>We build software products and engineer solutions that help businesses grow.</p>",
          image_url=IMG["about"]),
        B(page="about", key="vision", overline="Our vision", heading="Vision", icon="eye", display_order=1,
          body_html="<p>To be the most trusted partner for intelligent, data-driven software in India and beyond.</p>"),
        B(page="about", key="vision", overline="Our mission", heading="Mission", icon="target", display_order=2,
          body_html="<p>To turn complex business problems into simple, reliable products, delivered transparently and "
                    "supported for the long term.</p>"),
        B(page="about", key="vision", overline="Our promise", heading="Promise", icon="handshake", display_order=3,
          body_html="<p>Clear scope, honest estimates and engineering we are proud to put our name on.</p>"),
        B(page="about", key="values", heading="Integrity", icon="shield", display_order=1,
          body_html="<p>We say what we will do, and do what we say.</p>"),
        B(page="about", key="values", heading="Craftsmanship", icon="sparkles", display_order=2,
          body_html="<p>Clean code, thoughtful design and tested releases.</p>"),
        B(page="about", key="values", heading="Customer obsession", icon="heart", display_order=3,
          body_html="<p>Your outcomes are our scorecard.</p>"),
        B(page="about", key="values", heading="Continuous learning", icon="book", display_order=4,
          body_html="<p>We invest in new skills, from graph data science to agentic AI.</p>"),
        B(page="about", key="story", overline="Our story", heading="Products first, services from experience",
          body_html="<p>HoverIQ began by building its own software products. Shipping and running them taught us what "
                    "it takes to deliver reliable software at scale, and that experience now powers our engineering "
                    "services for clients.</p>", image_url=IMG["vision"]),
        B(page="leadership", key="intro", heading="Leadership",
          body_html="<p>The people who set HoverIQ's direction and stand behind every product we ship.</p>",
          image_url=IMG["meeting"]),
        B(page="presence", key="intro", heading="Our presence",
          body_html="<p>Visit us, or reach the team nearest to you.</p>", image_url=IMG["office"]),
        B(page="careers", key="hero", heading="Build what's next with us",
          body_html="<p>Work on real products and serious engineering problems with people who care about craft.</p>",
          image_url=IMG["careers"]),
        B(page="careers", key="benefit", heading="Learning budget", icon="book", display_order=1,
          body_html="<p>Certifications and conference time every year.</p>"),
        B(page="careers", key="benefit", heading="Hybrid work", icon="home", display_order=2,
          body_html="<p>Flexible hybrid working for most roles.</p>"),
        B(page="careers", key="benefit", heading="Health cover", icon="heart", display_order=3,
          body_html="<p>Medical insurance for you and your family.</p>"),
        B(page="careers", key="benefit", heading="Product ownership", icon="sparkles", display_order=4,
          body_html="<p>Own features end to end, from idea to production.</p>"),
        B(page="careers", key="benefit", heading="Modern stack", icon="layers", display_order=5,
          body_html="<p>Databricks, Neo4j, TigerGraph, Kubernetes, LLMs and more.</p>"),
        B(page="careers", key="benefit", heading="Mentorship", icon="users", display_order=6,
          body_html="<p>Senior engineers who invest in your growth.</p>"),
        B(page="careers", key="culture_image", heading="Life at HoverIQ", image_url=IMG["culture"],
          body_html="<p>Small teams, real ownership and a calm, focused way of working.</p>"),
    ])
    db.add_all([
        Page(slug="privacy", title="Privacy notice", subtitle="How HoverIQ handles personal data",
             body_html=_PRIVACY, seo_description="HoverIQ privacy notice"),
        Page(slug="terms", title="Terms of use", subtitle="Using the HoverIQ website and portals", body_html=_TERMS),
        Page(slug="cookies", title="Cookie policy", subtitle="Cookies we use and why", body_html=_COOKIES),
    ])


def _products():
    inds = {s: Industry(name=n, slug=s, icon=i) for s, n, i in [
        ("ecommerce", "eCommerce", "cart"), ("pharmacy", "Pharmacy and diagnostics", "flask"),
        ("astrology", "Astrology and wellness", "star")]}
    db.add_all(inds.values())
    db.flush()
    P = Product
    items = [
        (P(name="Marlin Fish", slug="marlin-fish", industry_id=inds["ecommerce"].id,
           tagline="A complete commerce platform for ambitious online brands",
           summary="Launch and scale an online store with storefront, catalogue, orders, payments, promotions and "
                   "analytics in one platform.",
           description_html="<p>Marlin Fish brings everything an online brand needs into a single, fast platform. "
                            "Merchandisers manage catalogue and pricing, operations teams track orders and fulfilment, "
                            "and leadership sees sales performance in real time.</p>",
           hero_image=IMG["ecom"], card_image=img("1607082348824-0a96f2a4b9da", 1400), accent="#2F6BFF",
           platforms="Web, Android, iOS", audience="D2C brands, retailers, distributors",
           integrations="Payment gateways (UPI, cards, wallets), shipping partners, GST invoicing, analytics, WhatsApp",
           display_order=1),
         [("Storefront builder", "Responsive storefront with themes, landing pages and SEO controls.", "layout", True),
          ("Catalogue and inventory", "Variants, bundles, multi-warehouse stock and bulk import.", "box", True),
          ("Orders and fulfilment", "Order workflow, returns, shipping labels and tracking updates.", "truck", True),
          ("Payments", "UPI, cards and wallets through leading Indian payment gateways.", "credit-card", False),
          ("Promotions and loyalty", "Coupons, offers, cart rules and loyalty points.", "gift", False),
          ("Sales analytics", "Dashboards for revenue, conversion, cohorts and best sellers.", "chart", False)]),
        (P(name="OTTF", slug="ottf", industry_id=inds["ecommerce"].id,
           tagline="Commerce operations suite for growing retailers",
           summary="Run multi-store retail operations from one place: inventory, purchasing, billing and customer "
                   "engagement across channels.",
           description_html="<p>OTTF connects stores, warehouses and online channels so retailers see one version of "
                            "stock, sales and customers, and can act on it quickly.</p>",
           hero_image=IMG["retail"], card_image=img("1556742049-0cfed4f6a45d", 1400), accent="#0EA5A4",
           platforms="Web, Android", audience="Retail chains, franchise networks",
           integrations="POS devices, accounting software, payment gateways, marketplaces", display_order=2),
         [("Unified inventory", "Real-time stock across stores, warehouses and online channels.", "box", True),
          ("Purchasing and suppliers", "Purchase orders, supplier catalogues and goods receipt.", "clipboard", True),
          ("Billing and GST", "Fast billing with GST-compliant invoices and returns.", "receipt", True),
          ("Customer engagement", "Customer profiles, campaigns and loyalty across channels.", "users", False),
          ("Store performance", "Compare stores, categories and staff with live dashboards.", "chart", False)]),
        (P(name="Patholab", slug="patholab", industry_id=inds["pharmacy"].id,
           tagline="Pathology lab and pharmacy management, end to end",
           summary="From patient registration and sample tracking to verified reports, billing and pharmacy stock, "
                   "Patholab runs the daily work of labs and pharmacies.",
           description_html="<p>Patholab digitises the full diagnostic journey. Front desks register patients in "
                            "seconds, technicians track every sample, pathologists approve reports digitally and "
                            "patients receive them securely online.</p>",
           hero_image=IMG["lab"], card_image=img("1579154204601-01588f351e67", 1400), accent="#7C3AED",
           platforms="Web, Android", audience="Pathology labs, diagnostic centres, pharmacies, clinics",
           integrations="Lab analysers, SMS and WhatsApp, payment gateways, accounting software", display_order=3),
         [("Patient registration", "Quick registration, test packages and referral doctor tracking.", "user-plus", True),
          ("Sample tracking", "Barcode-based sample collection and processing status.", "barcode", True),
          ("Digital reports", "Pathologist approval and secure online report delivery.", "file-check", True),
          ("Billing and insurance", "Billing, discounts, dues and insurance claims.", "receipt", False),
          ("Pharmacy inventory", "Batch and expiry tracking with reorder alerts.", "pill", False),
          ("Doctor portal", "Referring doctors see their patients' reports online.", "stethoscope", False)]),
        (P(name="Numbersnme", slug="numbersnme", industry_id=inds["astrology"].id,
           tagline="Numerology and astrology insights, beautifully personal",
           summary="Personalised numerology reports, horoscopes, compatibility and consultations for consumers and "
                   "practitioners.",
           description_html="<p>Numbersnme turns birth details into rich, readable insights and gives practitioners "
                            "the tools to run consultations and grow their practice online.</p>",
           hero_image=IMG["stars"], card_image=img("1419242902214-272b3f66ee7a", 1400), accent="#F2A93B",
           platforms="Web, Android, iOS", audience="Consumers, astrologers, numerologists, wellness brands",
           integrations="Payment gateways, video consultation, email and WhatsApp", display_order=4),
         [("Personal reports", "Numerology and astrology reports generated in seconds.", "sparkles", True),
          ("Compatibility", "Name and date compatibility for relationships and business.", "heart", True),
          ("Consultations", "Booking, payments and video sessions with practitioners.", "calendar", True),
          ("Practitioner tools", "Client records, templates and earnings for practitioners.", "briefcase", False),
          ("Daily insights", "Personalised daily and monthly forecasts with notifications.", "bell", False)]),
    ]
    for p, feats in items:
        db.add(p)
        db.flush()
        for i, (t, b, icon, hl) in enumerate(feats):
            db.add(ProductFeature(product_id=p.id, title=t, body=b, icon=icon, is_highlight=hl, display_order=i))


def _services():
    rows = [
        ("Data engineering", "data-engineering", "database", IMG["data"],
         "Modern lakehouse platforms and reliable pipelines on Azure Databricks, PySpark and cloud data lakes.",
         "Data is scattered, slow to arrive and hard to trust, so decisions wait.",
         "Azure Databricks, PySpark, Delta Lake, Azure Data Lake, Azure Data Factory, SQL Server, Oracle",
         [("Lakehouse architecture", "Medallion designs on Delta Lake with governance built in."),
          ("Pipelines and orchestration", "Batch and streaming pipelines with monitoring and alerts."),
          ("Migration", "Move from legacy databases and warehouses with zero data loss."),
          ("Data quality", "Validation rules, reconciliation and lineage you can audit.")]),
        ("Graph database solutions", "graph-database", "share", IMG["graph"],
         "Connected-data solutions on Neo4j and TigerGraph, from modelling to graph data science.",
         "Relationships hide in tables, so fraud, supply-chain risk and recommendations are hard to see.",
         "Neo4j, TigerGraph, Cypher, GSQL, Graph Data Science, Python, Kafka",
         [("Graph modelling", "Property-graph models designed around your questions."),
          ("Graph data science", "Centrality, community detection, similarity and link prediction."),
          ("Fraud and risk", "Detect rings and unusual paths in real time."),
          ("Supply-chain visibility", "Trace suppliers, parts and routes end to end.")]),
        ("DevOps and cloud", "devops", "cloud", IMG["devops"],
         "CI/CD, infrastructure as code and Kubernetes platforms that make releases routine.",
         "Releases are manual and risky, and cloud bills keep growing.",
         "GitHub Actions, Azure DevOps, Docker, Kubernetes, Helm, Terraform, Azure, AWS",
         [("CI/CD pipelines", "Build, test, scan and deploy on every change."),
          ("Infrastructure as code", "Repeatable environments with Terraform and Helm."),
          ("Kubernetes platforms", "Secure, autoscaling clusters with observability."),
          ("Cost and reliability", "Right-sizing, SLOs and incident readiness.")]),
        ("Agentic AI", "agentic-ai", "cpu", IMG["ai"],
         "LLM agents, retrieval-augmented generation and workflow automation with guardrails.",
         "Teams spend hours on repetitive knowledge work that AI could assist safely.",
         "Claude, LLM APIs, RAG, vector search, Python, LangGraph, evaluation tooling",
         [("AI assistants", "Grounded assistants over your documents and data."),
          ("Agentic workflows", "Agents that plan, call tools and hand off to people."),
          ("Evaluation and guardrails", "Test suites, red-teaming and safe fallbacks."),
          ("AI in your products", "Add estimation, search and summarisation features.")]),
        ("Web development", "web-development", "globe", IMG["web"],
         "Fast, accessible websites, portals and SaaS products with Python and modern front ends.",
         "Your web presence is slow, hard to update or doesn't convert.",
         "Python, Flask, Django, FastAPI, React, Next.js, PostgreSQL",
         [("Corporate sites and portals", "Content-managed sites that your team can update."),
          ("SaaS products", "Multi-tenant products with billing and analytics."),
          ("APIs and integrations", "Secure, documented APIs for partners and apps."),
          ("Performance and accessibility", "Core Web Vitals and WCAG 2.2 AA.")]),
        ("Mobile app development", "mobile-apps", "smartphone", IMG["mobile"],
         "Android, iOS and cross-platform apps that customers love to use.",
         "Customers expect a polished app, and building two native apps is expensive.",
         "Kotlin, Swift, Flutter, React Native, Firebase",
         [("Cross-platform apps", "One codebase for Android and iOS with native feel."),
          ("Native apps", "Kotlin and Swift where performance matters most."),
          ("App backends", "APIs, notifications and analytics."),
          ("Store launch", "Release management for Play Store and App Store.")]),
    ]
    for i, (name, slug, icon, image, summary, problem, tech, caps) in enumerate(rows):
        s = Service(name=name, slug=slug, icon=icon, summary=summary, problem=problem, hero_image=image,
                    card_image=image.replace("w=2400", "w=1400"), tech_stack=tech, display_order=i,
                    description_html=f"<p>{summary}</p>")
        db.add(s)
        db.flush()
        for j, (t, b) in enumerate(caps):
            db.add(ServiceCapability(service_id=s.id, title=t, body=b, display_order=j))


def _people_offices():
    db.add_all([
        Person(full_name="Neha Manjare", title="Chief Executive Officer", group="leadership", display_order=1,
               is_featured=True, short_bio="Leads HoverIQ's strategy, client partnerships and growth.",
               full_bio="<p>Neha co-leads HoverIQ, setting company strategy and building long-term partnerships with "
                        "clients across industries.</p>", focus_areas="Strategy, client partnerships, growth"),
        Person(full_name="Pramodini Parab", title="Chief Executive Officer", group="leadership", display_order=2,
               is_featured=True, short_bio="Leads HoverIQ's products, operations and people.",
               full_bio="<p>Pramodini co-leads HoverIQ, guiding the product portfolio, delivery operations and the "
                        "growth of the team.</p>", focus_areas="Products, operations, people"),
        Person(full_name="To be announced", title="Chief Technology Officer", group="leadership", display_order=3,
               short_bio="Owns HoverIQ's technology vision, architecture and engineering excellence."),
        Person(full_name="To be announced", title="Chief Financial Officer", group="leadership", display_order=4,
               short_bio="Owns HoverIQ's finance, commercial governance and compliance."),
    ])
    db.add(Office(name="HoverIQ Headquarters", city="Pune", state="Maharashtra", country="India",
                  address="Pune, Maharashtra, India", email="businessops@hoveriq.co.in", latitude=18.5204,
                  longitude=73.8567, is_headquarters=True, photo_url=IMG["office"].replace("w=2400", "w=1200")))


def _faqs():
    F = [
        ("What products does HoverIQ offer?", "<p>We have four mature products: <strong>Marlin Fish</strong> and <strong>OTTF</strong> for commerce, <strong>Patholab</strong> for pathology labs and pharmacies, and <strong>Numbersnme</strong> for numerology and astrology.</p>", "products, product, offer, software, portfolio", "Products", "/products", "See all products"),
        ("What services do you provide?", "<p>Data engineering, graph database solutions, DevOps and cloud, agentic AI, web development and mobile app development.</p>", "services, service, consulting, development, engineering", "Services", "/services", "Explore services"),
        ("How can I get a demo or pricing?", "<p>Create a free client account and use <strong>Request a demo</strong>, or try the <strong>Estimate studio</strong> for an instant cost estimate for custom work.</p>", "demo, pricing, price, cost, quote, trial", "Sales", "/clients/join", "Create a client account"),
        ("How does the estimate studio work?", "<p>You describe your product; Claude (or our rule-based engine) breaks it into epics and user stories, we plan two-week sprints of at most six stories and price them from our rate card, including maintenance and GST. You can download the result as a PDF.</p>", "estimate, estimation, calculator, cost, budget, sprint", "Sales", "/clients/estimate", "Open the estimate studio"),
        ("Is infrastructure included in the estimate?", "<p>No. Cloud hosting, environments, domains and third-party subscriptions are provided and paid for by the client. The estimate lists what you will need.</p>", "infrastructure, hosting, cloud, server, aws, azure", "Sales", "", ""),
        ("Which taxes are included in estimates?", "<p>Estimates include GST: CGST and SGST for clients in our state, IGST for other Indian states. Exports of services may be zero-rated. Final tax treatment is confirmed in the formal proposal.</p>", "gst, tax, taxes, igst, cgst", "Sales", "", ""),
        ("How do I apply for a job?", "<p>Browse <strong>Careers</strong>, open a role and click <strong>Apply now</strong>. You can apply as a guest or create a profile to apply with one click and get matched to future roles.</p>", "job, jobs, apply, career, careers, opening, vacancy, hiring", "Careers", "/careers", "View open roles"),
        ("Who can see my candidate profile?", "<p>Only HoverIQ admins and hiring managers. Your profile, resume and salary expectations are never public, and you can download or delete your data at any time.</p>", "profile, privacy, resume, cv, visible, candidate", "Careers", "/legal/privacy", "Privacy notice"),
        ("How long does hiring take?", "<p>Most processes take two to four weeks: screening, one or two technical conversations and a final discussion.</p>", "hiring process, interview, how long, timeline", "Careers", "", ""),
        ("Where is HoverIQ located?", "<p>Our headquarters is in Pune, Maharashtra, India. See <strong>Our presence</strong> for addresses and maps.</p>", "location, address, office, where, pune, located", "Company", "/about/presence", "Our presence"),
        ("How can I contact HoverIQ?", "<p>Email <strong>businessops@hoveriq.co.in</strong>, use the contact form, or leave your details here and our team will reply within one business day.</p>", "contact, email, phone, reach, call", "Company", "/contact", "Contact us"),
        ("Who leads HoverIQ?", "<p>HoverIQ is led by its Chief Executive Officers, Neha Manjare and Pramodini Parab, with the leadership team.</p>", "ceo, leadership, founder, management, leaders", "Company", "/about/leadership", "Meet our leadership"),
        ("Do you work with clients outside India?", "<p>Yes. We work with clients in India and internationally, with overlap hours for Gulf, European and US time zones.</p>", "international, outside india, overseas, global, dubai, usa, uk", "Company", "", ""),
        ("What is Marlin Fish?", "<p>Marlin Fish is our complete commerce platform: storefront, catalogue, orders, payments, promotions and analytics.</p>", "marlin, marlin fish, ecommerce, online store", "Products", "/products/marlin-fish", "Explore Marlin Fish"),
        ("What is Patholab?", "<p>Patholab manages pathology labs and pharmacies: registration, sample tracking, digital reports, billing and pharmacy stock.</p>", "patholab, lab, pathology, pharmacy, diagnostic", "Products", "/products/patholab", "Explore Patholab"),
        ("What is Numbersnme?", "<p>Numbersnme delivers personalised numerology and astrology reports, compatibility and consultations.</p>", "numbersnme, numerology, astrology, horoscope", "Products", "/products/numbersnme", "Explore Numbersnme"),
        ("What is OTTF?", "<p>OTTF is our commerce operations suite for growing retailers: unified inventory, purchasing, billing and customer engagement.</p>", "ottf, retail, inventory, pos", "Products", "/products/ottf", "Explore OTTF"),
        ("Do you offer maintenance and support?", "<p>Yes. Maintenance is offered as an annual plan (a percentage of development cost) or as an SLA-based support retainer.</p>", "maintenance, support, sla, after go-live", "Services", "", ""),
        ("How do you deliver projects?", "<p>Agile, in two-week sprints. Each sprint delivers up to six user stories, with a demo and a visible backlog.</p>", "agile, sprint, process, methodology, scrum, delivery", "Services", "", ""),
        ("Can you work with Neo4j or TigerGraph?", "<p>Yes, graph databases are a core practice: modelling, Cypher and GSQL development, graph data science and production operations.</p>", "neo4j, tigergraph, graph, cypher, gsql", "Services", "/services/graph-database", "Graph database solutions"),
        ("Do you build on Azure Databricks?", "<p>Yes. We design lakehouse platforms and PySpark pipelines on Azure Databricks and Azure Data Lake.</p>", "databricks, azure, pyspark, spark, data lake, lakehouse", "Services", "/services/data-engineering", "Data engineering"),
    ]
    for i, (q, a, kw, cat, url, label) in enumerate(F):
        db.add(Faq(question=q, answer_html=a, keywords=kw, category=cat, related_url=url, related_label=label,
                   display_order=i))


def _careers():
    names = [
        ("Python", "Programming", "py, python3"), ("PySpark", "Data", "spark, py spark, apache spark"),
        ("Azure Databricks", "Data", "databricks"), ("Delta Lake", "Data", "delta"),
        ("Azure Data Factory", "Data", "adf, data factory"), ("Azure Data Lake", "Data", "adls, data lake"),
        ("SQL", "Data", "t-sql, tsql, plsql, pl/sql"), ("Oracle", "Data", "oracle db, oracle pl/sql"),
        ("PostgreSQL", "Data", "postgres"), ("Neo4j", "Graph", "cypher"), ("TigerGraph", "Graph", "gsql"),
        ("Graph Data Science", "Graph", "gds, graph algorithms"), ("Kafka", "Data", "apache kafka"),
        ("Airflow", "Data", "apache airflow"), ("Power BI", "Analytics", "powerbi"),
        ("Docker", "DevOps", "containers"), ("Kubernetes", "DevOps", "k8s, aks, eks"), ("Helm", "DevOps", ""),
        ("Terraform", "DevOps", "iac"), ("GitHub Actions", "DevOps", "github workflows"),
        ("Azure DevOps", "DevOps", "azure pipelines"), ("Azure", "Cloud", "microsoft azure"),
        ("AWS", "Cloud", "amazon web services"), ("Linux", "DevOps", ""), ("Flask", "Web", ""),
        ("Django", "Web", ""), ("FastAPI", "Web", ""), ("JavaScript", "Web", "js, es6"),
        ("TypeScript", "Web", "ts"), ("React", "Web", "reactjs, react.js"), ("HTML/CSS", "Web", "html, css, html5"),
        ("REST APIs", "Web", "rest, restful"), ("Flutter", "Mobile", "dart"), ("Kotlin", "Mobile", "android"),
        ("Swift", "Mobile", "ios"), ("React Native", "Mobile", ""), ("LLMs", "AI", "large language models, gpt, claude"),
        ("RAG", "AI", "retrieval augmented generation"), ("LangChain", "AI", "langgraph"),
        ("Machine Learning", "AI", "ml, scikit-learn"), ("Git", "Tools", "github, gitlab"),
        ("Agile", "Process", "scrum"), ("Testing", "Quality", "pytest, unit testing, automation testing"),
    ]
    skills = {}
    for n, c, a in names:
        s = Skill(name=n, category=c, aliases=a)
        db.add(s)
        skills[n] = s
    db.flush()
    jobs = [
        dict(title="Senior Data Engineer (Azure Databricks)", slug="senior-data-engineer-databricks", department="Data Engineering",
             location="Pune", work_mode="hybrid", experience_min=5, experience_max=10, budget_ctc_min=20, budget_ctc_max=32,
             summary="Design and build lakehouse platforms and PySpark pipelines for enterprise clients.",
             responsibilities_html="<ul><li>Design medallion lakehouse architectures on Azure Databricks</li><li>Build batch and streaming pipelines in PySpark</li><li>Own data quality, monitoring and cost optimisation</li><li>Mentor engineers and review code</li></ul>",
             requirements_html="<ul><li>5+ years in data engineering</li><li>Strong PySpark and SQL</li><li>Hands-on Azure Databricks and Data Lake</li></ul>",
             nice_to_have_html="<ul><li>Delta Live Tables, Unity Catalog</li><li>Power BI</li></ul>",
             must=[("PySpark", 3), ("Azure Databricks", 2), ("SQL", 3), ("Python", 3)], nice=[("Delta Lake", 1), ("Azure Data Factory", 1), ("Power BI", 0)]),
        dict(title="Graph Database Developer (Neo4j / TigerGraph)", slug="graph-database-developer", department="Graph Solutions",
             location="Pune", work_mode="hybrid", experience_min=3, experience_max=8, budget_ctc_min=14, budget_ctc_max=24,
             summary="Model connected data and build graph solutions for fraud, supply chain and recommendations.",
             responsibilities_html="<ul><li>Design property-graph models</li><li>Write Cypher and GSQL queries and procedures</li><li>Apply graph data science algorithms</li></ul>",
             requirements_html="<ul><li>3+ years with Neo4j or TigerGraph</li><li>Strong Python</li></ul>",
             must=[("Neo4j", 2), ("Python", 2)], nice=[("TigerGraph", 1), ("Graph Data Science", 1), ("Kafka", 0)]),
        dict(title="Full Stack Python Developer", slug="full-stack-python-developer", department="Product Engineering",
             location="Pune", work_mode="onsite", experience_min=2, experience_max=6, budget_ctc_min=8, budget_ctc_max=16,
             summary="Build features across our products and client portals with Flask, PostgreSQL and modern JavaScript.",
             responsibilities_html="<ul><li>Build Flask services and REST APIs</li><li>Create accessible, responsive UIs</li><li>Write automated tests</li></ul>",
             requirements_html="<ul><li>2+ years with Python web frameworks</li><li>JavaScript, HTML and CSS</li><li>PostgreSQL</li></ul>",
             must=[("Python", 2), ("Flask", 1), ("JavaScript", 1)], nice=[("React", 0), ("PostgreSQL", 1), ("Docker", 0)]),
        dict(title="DevOps Engineer (Kubernetes)", slug="devops-engineer-kubernetes", department="Platform",
             location="Pune", work_mode="remote", experience_min=3, experience_max=7, budget_ctc_min=12, budget_ctc_max=22,
             summary="Run CI/CD and Kubernetes platforms for our products and clients.",
             responsibilities_html="<ul><li>Build CI/CD pipelines</li><li>Operate Kubernetes clusters with Helm</li><li>Automate infrastructure with Terraform</li></ul>",
             requirements_html="<ul><li>3+ years DevOps</li><li>Docker and Kubernetes in production</li></ul>",
             must=[("Kubernetes", 2), ("Docker", 2)], nice=[("Helm", 1), ("Terraform", 1), ("GitHub Actions", 0), ("Azure", 0)]),
    ]
    for d in jobs:
        must, nice = d.pop("must"), d.pop("nice", [])
        j = JobOpening(**d, benefits_html="<ul><li>Health insurance</li><li>Learning budget</li><li>Hybrid working</li></ul>",
                       opens_on=date.today(), closes_on=date.today() + timedelta(days=90), status="open")
        db.add(j)
        db.flush()
        for n, y in must:
            db.add(JobSkill(job_id=j.id, skill_id=skills[n].id, importance="must", min_years=y))
        for n, y in nice:
            db.add(JobSkill(job_id=j.id, skill_id=skills[n].id, importance="nice", min_years=y))
        db.add(JobQuestion(job_id=j.id, question="Why are you interested in this role?", field_type="textarea",
                           is_required=False))
    db.add(MatchWeight(job_id=None))
    db.add_all([
        SalaryBand(role_family="Data Engineer", level="L2", ctc_min=10, ctc_max=18),
        SalaryBand(role_family="Data Engineer", level="L3", ctc_min=18, ctc_max=28),
        SalaryBand(role_family="Software Engineer", level="L2", ctc_min=8, ctc_max=15),
        SalaryBand(role_family="DevOps Engineer", level="L2", ctc_min=10, ctc_max=20),
    ])


def _estimation():
    db.add_all([RateCard(role=r, day_rate=v) for r, v in [
        ("Project manager", 12000), ("Business analyst", 9000), ("Tech lead", 14000), ("Developer", 10000),
        ("Mobile developer", 10500), ("Data engineer", 11000), ("ML engineer", 13000), ("DevOps engineer", 11000),
        ("QA engineer", 7000), ("UI/UX designer", 9000)]])
    base = {"Project manager": 0.5, "Business analyst": 0.5, "Tech lead": 1, "QA engineer": 1}
    db.add_all([
        TeamTemplate(key="web", name="Web application team", roles=base | {"Developer": 2, "UI/UX designer": 0.5}),
        TeamTemplate(key="mobile", name="Mobile app team", roles=base | {"Mobile developer": 2, "Developer": 1, "UI/UX designer": 0.5}),
        TeamTemplate(key="data", name="Data platform team", roles=base | {"Data engineer": 2, "DevOps engineer": 0.5}),
        TeamTemplate(key="ai", name="AI product team", roles=base | {"ML engineer": 1, "Developer": 1.5, "UI/UX designer": 0.5}),
    ])
    db.add_all([
        TaxRule(scope="intra_state", tax_name="CGST 9% + SGST 9%", rate_pct=18,
                note="Client in the same state as HoverIQ's GST registration."),
        TaxRule(scope="inter_state", tax_name="IGST 18%", rate_pct=18, note="Client in another Indian state."),
        TaxRule(scope="export", tax_name="Export of services (zero-rated under LUT)", rate_pct=0,
                note="Overseas client; valid only while HoverIQ holds a Letter of Undertaking. Confirm with your CA."),
    ])
    db.add_all([CurrencyRate(currency="USD", rate_to_inr=84.0, symbol="$"),
                CurrencyRate(currency="AED", rate_to_inr=22.9, symbol="AED "),
                CurrencyRate(currency="EUR", rate_to_inr=91.0, symbol="€"),
                CurrencyRate(currency="GBP", rate_to_inr=108.0, symbol="£")])
    from app.services.estimator.rules import DEFAULT_COMPLEXITY, DEFAULT_EPIC_RULES, DEFAULT_SIMPLE
    db.add_all([EstimationRule(kind="epic", label=a, pattern=b) for a, b in DEFAULT_EPIC_RULES])
    db.add_all([EstimationRule(kind="complexity", label=a, pattern=b, points_delta=d) for a, b, d in DEFAULT_COMPLEXITY])
    db.add_all([EstimationRule(kind="simple", label=a, pattern=b, points_delta=d) for a, b, d in DEFAULT_SIMPLE])
    db.add_all([
        StandardEpic(title="Project set-up and CI/CD", goal="A production-ready foundation from day one", stories=[
            {"title": "Set up repositories, environments and CI/CD pipeline", "points": 5, "phase": "sprint0", "discipline": "devops"},
            {"title": "Define architecture and coding standards", "points": 3, "phase": "sprint0", "discipline": "backend"},
            {"title": "Create design system and UI kit", "points": 5, "phase": "sprint0", "discipline": "ux"}]),
        StandardEpic(title="UAT and go-live support", goal="A safe, well-supported launch", stories=[
            {"title": "Support user acceptance testing and fix defects", "points": 5, "phase": "hardening", "discipline": "qa"},
            {"title": "Performance and security testing", "points": 3, "phase": "hardening", "discipline": "qa"},
            {"title": "Production deployment and hypercare", "points": 3, "phase": "hardening", "discipline": "devops"}]),
    ])
    from app.services.estimator.llm import DEFAULT_PROMPT
    db.add(PromptTemplate(key="estimate_backlog", version=1, text=DEFAULT_PROMPT))


def seed_all():
    _settings()
    _content()
    _products()
    _services()
    _people_offices()
    _faqs()
    _careers()
    _estimation()
    db.commit()
    _admin()


def seed_if_empty():
    try:
        if db.query(Product).count() == 0:
            log.info("Empty database: loading initial HoverIQ content")
            seed_all()
        else:
            _settings()
            db.commit()
            _admin()
    except Exception:  # noqa: BLE001
        db.rollback()
        raise


_PRIVACY = """<p><em>Draft for legal review.</em> HoverIQ ("we") respects your privacy. This notice explains what we collect through
this website and our client and candidate portals, and how we use it, in line with India's Digital Personal Data Protection
Act, 2023.</p>
<h3>What we collect</h3><ul><li>Contact details you give us in forms, chat and portals.</li><li>Candidate profiles, resumes,
work history and salary expectations.</li><li>Client requirements and the estimates we generate for you.</li><li>Basic
usage data (with your consent for analytics cookies).</li></ul>
<h3>How we use it</h3><ul><li>To answer enquiries and provide demos and estimates.</li><li>To assess job applications.
Automated scoring assists, but never replaces, human review.</li><li>To improve our services.</li></ul>
<h3>AI processing</h3><p>Requirements submitted to the estimate studio may be processed by an AI service (Anthropic's Claude)
to break them into user stories. Prices are always calculated by HoverIQ's own rules.</p>
<h3>Who can see it</h3><p>Only authorised HoverIQ staff. Candidate profiles are visible only to admins and hiring managers.</p>
<h3>Retention</h3><p>Guest application CVs are kept for 12 months; profiles until you delete them.</p>
<h3>Your rights</h3><p>You can access, correct, download or delete your data from your portal, or email
businessops@hoveriq.co.in.</p>"""
_TERMS = """<p><em>Draft for legal review.</em> By using this website you agree to these terms. Content is provided for
information. Estimates generated in the estimate studio are indicative, valid for 30 days and subject to a discovery
workshop and a signed proposal. Infrastructure is provided and paid for by the client. Do not upload content you are not
authorised to share.</p>"""
_COOKIES = """<p><em>Draft for legal review.</em> We use essential cookies to keep you signed in and protect forms. With
your consent we use analytics cookies to understand how the site is used. You can change your choice at any time from the
cookie banner.</p>"""
