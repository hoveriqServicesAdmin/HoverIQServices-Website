"""Rule-based requirement breakdown (fallback when Claude is unavailable).

Uses regular expressions and keyword dictionaries stored in ``estimation_rules`` so the
delivery team can tune it from the admin without a deploy. Produces the same JSON shape as
the Claude path::

    {"epics": [{"id", "title", "goal", "priority", "stories": [
        {"id", "title", "story", "acceptance": [..], "points", "priority", "type", "tasks": [..]}]}],
     "risks": [...], "questions": [...], "infrastructure": [...]}
"""
from __future__ import annotations

import re
from typing import Iterator

from ...db import db
from ...models import EstimationRule, StandardEpic

FIB = [1, 2, 3, 5, 8, 13, 21]

ROLE_WORDS = (r"users?|admins?|administrators?|customers?|patients?|doctors?|sellers?|buyers?|vendors?|managers?|"
              r"staff|employees?|students?|teachers?|visitors?|members?|clients?|agents?|drivers?|owners?|"
              r"pharmacists?|technicians?|operators?|guests?|subscribers?|the system|system|app|application|platform")
RE_USER_STORY = re.compile(
    r"as an?\s+(?P<role>[^,]+?),?\s+i\s+(?:want|need|would like|wish)\s+(?:to\s+)?(?P<goal>.+?)"
    r"(?:,?\s+so\s+that\s+(?P<benefit>.+))?$", re.I)
RE_ACTOR = re.compile(
    rf"\b(?P<role>{ROLE_WORDS})\b\s+(?:can|should|must|will|shall|needs? to|has to|have to)\s+"
    r"(?:also\s+)?(?:be\s+able\s+to\s+)?(?P<goal>.+)", re.I)
VERBS = (r"create|add|view|see|edit|update|delete|remove|upload|download|search|filter|sort|approve|reject|export|"
         r"import|book|schedule|cancel|pay|track|send|receive|notify|log ?in|sign ?up|register|reset|manage|generate|"
         r"share|invite|configure|integrate|sync|display|show|list|compare|rate|review|chat|assign|monitor|"
         r"calculate|print|scan|verify|authenticate|subscribe|checkout|browse|order|refund|publish|"
         r"provide|support|allow|enable|build|develop|implement")
RE_ACTOR_SIMPLE = re.compile(rf"^(?P<role>{ROLE_WORDS})\s+(?!is\b|are\b|was\b|were\b|and\b|or\b|of\b)(?P<goal>[a-z]+\b.+)", re.I)
RE_VERB_START = re.compile(rf"^(?P<verb>{VERBS})\b(?P<rest>.*)", re.I)
RE_MANAGE = re.compile(r"^manage\s+(?P<obj>.+)", re.I)
RE_HEADING = re.compile(r"^(#{1,6}\s+.+|[A-Z][A-Z0-9 &/,-]{2,60}|.{2,60}:)$")
RE_BULLET = re.compile(r"^\s*(?:[-*•▪◦]|\d+[.)]|[a-z][.)])\s+")
RE_COULD = re.compile(r"\b(nice to have|optional|future|phase 2|phase two|later stage|if time permits|good to have)\b", re.I)
RE_SHOULD = re.compile(r"\b(if possible|preferably|ideally)\b", re.I)
RE_VAGUE = re.compile(r"\b(etc\.?|and so on|tbd|to be decided|similar to|like amazon|like uber)\b", re.I)

INFRA_HINTS = [
    (r"\b(aws|azure|gcp|cloud|hosting|server)\b", "Cloud hosting account and environments (dev, staging, production)"),
    (r"\b(sms|otp)\b", "SMS gateway subscription for OTP and alerts"),
    (r"\b(whatsapp)\b", "WhatsApp Business API account"),
    (r"\b(payment|razorpay|stripe|paytm|upi|checkout)\b", "Payment gateway merchant account and fees"),
    (r"\b(android|ios|mobile app|play store|app store)\b", "Google Play and Apple developer accounts"),
    (r"\b(email|newsletter|notification)\b", "Transactional email service (for example SES or SendGrid)"),
    (r"\b(map|location|gps)\b", "Maps / location API key and billing"),
    (r"\b(domain|website|web app|portal)\b", "Domain name and SSL certificate"),
]

DEFAULT_EPIC_RULES = [
    ("Authentication and accounts", r"login|log in|sign ?up|register|password|otp|sso|2fa|profile|account"),
    ("Payments and billing", r"payment|checkout|invoice|refund|razorpay|stripe|upi|billing|subscription|wallet"),
    ("Catalogue and search", r"catalog|catalogue|product|inventory|search|filter|listing|category"),
    ("Orders and bookings", r"order|cart|booking|book|appointment|slot|schedule|reservation"),
    ("Reporting and analytics", r"report|dashboard|analytics|chart|export|kpi|insight"),
    ("Notifications", r"email|sms|whatsapp|push|notif|remind|alert"),
    ("Integrations", r"\bapi\b|integrat|sync|erp|crm|webhook|third.party"),
    ("Administration", r"admin|role|permission|settings|configure|master data|user management"),
    ("Content and media", r"upload|document|image|video|content|cms|blog"),
    ("Communication", r"chat|message|comment|feedback|review|rating|support ticket"),
]
DEFAULT_COMPLEXITY = [
    ("Third-party integration", r"\bapi\b|integrat|sync|erp|crm|webhook|gateway|third.party", 2),
    ("Real-time / AI / payments / security / migration",
     r"real.?time|\blive\b|\bai\b|machine learning|\bml\b|recommend|payment|\bpay\b|\bupi\b|checkout|encrypt|security|migrat|offline|video", 3),
]
DEFAULT_SIMPLE = [("Simple view or list", r"^(view|see|list|show|display|browse)\b", -1)]


def _rules(kind: str):
    rows = db.query(EstimationRule).filter_by(kind=kind, is_active=True).all()
    if rows:
        return [(r.label, r.pattern, r.points_delta) for r in rows]
    if kind == "epic":
        return [(a, b, 0) for a, b in DEFAULT_EPIC_RULES]
    if kind == "complexity":
        return DEFAULT_COMPLEXITY
    return DEFAULT_SIMPLE


def snap(points: float) -> int:
    for f in FIB:
        if points <= f:
            return f
    return FIB[-1]


def _clean(line: str) -> str:
    line = RE_BULLET.sub("", line).strip()
    line = re.sub(r"^#{1,6}\s*", "", line)
    return line.strip(" .;:-–")


def split_lines(text: str) -> list[tuple[str, bool]]:
    """Return (line, is_bullet) pairs; long paragraphs are split into sentences."""
    out = []
    for raw in text.replace("\r", "").split("\n"):
        if not raw.strip():
            continue
        is_bullet = bool(RE_BULLET.match(raw))
        if len(raw) > 160 and not is_bullet:
            for sent in re.split(r"(?<=[.!?])\s+", raw.strip()):
                if sent.strip():
                    out.append((sent.strip(), False))
        else:
            out.append((raw.rstrip(), is_bullet))
    return out


def _article(word: str) -> str:
    w = word.lower()
    if w.startswith(("user", "uni", "eu", "one", "use")):
        return "a"
    return "an" if w[:1] in "aeiou" else "a"


def _sentence_case(s: str) -> str:
    s = s.strip()
    return s[:1].upper() + s[1:] if s else s


def _title_from(goal: str) -> str:
    goal = re.sub(r"\s+", " ", goal).strip(" .")
    goal = re.split(r",?\s+so\s+that\s+", goal, flags=re.I)[0]
    return _sentence_case(goal[:90])


def _role_name(role: str) -> str:
    role = role.strip().lower()
    role = re.sub(r"^(the|a|an)\s+", "", role)
    if role in {"system", "the system", "app", "application", "platform"}:
        return "user"
    return role[:-1] if role.endswith("s") and not role.endswith("ss") else role


def detect_story(line: str) -> list[dict]:
    """Return 0..n story stubs {role, goal, benefit} detected in a line."""
    text = _clean(line)
    text = re.sub(r"^(nice to have|good to have|optional|future|later|phase 2)\s*[:\-–]\s*", "", text, flags=re.I)
    if len(text.split()) < 2:
        return []
    if m := RE_USER_STORY.search(text):
        return [{"role": _role_name(m.group("role")), "goal": m.group("goal"), "benefit": m.group("benefit") or ""}]
    if m := RE_ACTOR.search(text):
        role, goal = _role_name(m.group("role")), m.group("goal")
        if mm := RE_MANAGE.match(goal):
            return _crud(role, mm.group("obj"))
        return [{"role": role, "goal": goal, "benefit": ""}]
    if m := RE_ACTOR_SIMPLE.match(text):
        role, goal = _role_name(m.group("role")), m.group("goal")
        if mm := RE_MANAGE.match(goal):
            return _crud(role, mm.group("obj"))
        return [{"role": role, "goal": goal, "benefit": ""}]
    if m := RE_MANAGE.match(text):
        return _crud("admin", m.group("obj"))
    if RE_VERB_START.match(text):
        return [{"role": "user", "goal": text, "benefit": ""}]
    return []


def _crud(role: str, obj: str) -> list[dict]:
    obj = obj.strip(" .")
    return [{"role": role, "goal": f"{verb} {obj}", "benefit": ""} for verb in ("create", "view", "edit", "delete")]


def size(goal: str, platforms: int) -> tuple[int, str, list[str]]:
    pts, why, stype = 3, [], "feature"
    for label, pat, delta in _rules("complexity"):
        if re.search(pat, goal, re.I):
            pts += delta
            why.append(label)
            if "integration" in label.lower():
                stype = "integration"
    for label, pat, delta in _rules("simple"):
        if re.search(pat, goal.strip(), re.I):
            pts += delta
            why.append(label)
    if re.search(r"report|dashboard|analytics|export|migrat", goal, re.I):
        stype = "data" if stype == "feature" else stype
    if platforms > 1 and stype == "feature":
        pts += platforms - 1
    return snap(max(1, pts)), stype, why


def tasks_for(points: int, stype: str, ui: bool = True) -> list[dict]:
    if stype == "integration":
        return [{"title": "Integration design and API contract", "discipline": "backend", "hours": 2 + points},
                {"title": "Build integration and error handling", "discipline": "backend", "hours": points * 3},
                {"title": "Integration tests with sandbox", "discipline": "qa", "hours": max(2, points * 1.5)}]
    out = []
    if ui:
        out.append({"title": "UX design", "discipline": "ux", "hours": max(2, points)})
    out += [{"title": "API and business logic", "discipline": "backend", "hours": points * 3},
            {"title": "User interface", "discipline": "frontend", "hours": points * 2.5},
            {"title": "Automated tests", "discipline": "qa", "hours": max(2, points * 1.5)}]
    return out


def acceptance_for(role: str, goal: str) -> list[str]:
    g = goal.rstrip(".")
    return [f"{_article(role).capitalize()} {role} can {g[:1].lower() + g[1:]} successfully",
            "Invalid input shows a clear message and nothing is saved",
            "Works on the supported browsers and screen sizes"]


def epic_for(text: str) -> str:
    for label, pat, _ in _rules("epic"):
        if re.search(pat, text, re.I):
            return label
    return "Core features"


def standard_items(start_e: int, start_s: int) -> Iterator[dict]:
    """Standard epics (set-up, UAT and go-live...) maintained in the admin; added to every estimate."""
    e, s = start_e, start_s
    for se in db.query(StandardEpic).filter_by(is_active=True).all():
        e += 1
        eid = f"E{e}"
        yield {"type": "epic", "id": eid, "title": se.title, "goal": se.goal, "priority": "Must", "standard": True}
        for st in se.stories or []:
            s += 1
            pts = int(st.get("points", 3))
            yield {"type": "story", "epic": eid, "id": f"S{s}", "title": st["title"],
                   "story": st.get("story") or f"Delivery team task: {st['title'][:1].lower() + st['title'][1:]}.",
                   "acceptance": st.get("acceptance", []), "points": pts, "priority": "Must",
                   "story_type": "non-functional", "phase": st.get("phase", ""),
                   "tasks": [{"title": st["title"], "discipline": st.get("discipline", "devops"), "hours": pts * 4}]}


def breakdown(text: str, guided: dict | None = None) -> Iterator[dict]:
    """Yield {"type": "epic"|"story"|"risk"|"question"|"infra", ...} items in reading order."""
    guided = guided or {}
    platforms = max(1, len(guided.get("platforms") or ["web"]))
    epics: dict[str, dict] = {}
    current_heading: str | None = None
    seen_titles: set[str] = set()
    counter = {"e": 0, "s": 0}

    def ensure_epic(title: str) -> dict:
        if title not in epics:
            counter["e"] += 1
            epics[title] = {"type": "epic", "id": f"E{counter['e']}", "title": title,
                            "goal": f"Deliver {title.lower()} capabilities", "priority": "Must"}
            return epics[title] | {"_new": True}
        return epics[title]

    for line, is_bullet in split_lines(text):
        cleaned = _clean(line)
        if RE_HEADING.match(line.strip()) and not detect_story(line) and len(cleaned.split()) <= 8:
            current_heading = _sentence_case(cleaned)
            continue
        stubs = detect_story(line)
        if not stubs and is_bullet and len(cleaned.split()) >= 3:
            core = re.sub(r"^(nice to have|good to have|optional|future|later|phase 2)\s*[:\-–]\s*", "", cleaned, flags=re.I)
            stubs = [{"role": "user", "goal": "have " + core[:1].lower() + core[1:], "benefit": ""}]
        for stub in stubs:
            title = _title_from(stub["goal"])
            key = re.sub(r"\W+", "", title.lower())
            if not title or key in seen_titles:
                continue
            seen_titles.add(key)
            epic_title = current_heading or epic_for(line)
            ep = ensure_epic(epic_title)
            if ep.pop("_new", False):
                yield {k: v for k, v in ep.items()}
            pts, stype, why = size(stub["goal"], platforms)
            priority = "Could" if RE_COULD.search(line) else ("Should" if RE_SHOULD.search(line) else "Must")
            counter["s"] += 1
            benefit = stub["benefit"]
            goal_txt = stub['goal'][:1].lower() + stub['goal'][1:].rstrip('.')
            yield {"type": "story", "epic": ep["id"], "id": f"S{counter['s']}", "title": title,
                   "story": f"As {_article(stub['role'])} {stub['role']}, I want to {goal_txt}" + (f" so that {benefit.rstrip('.')}" if benefit else "."),
                   "acceptance": acceptance_for(stub["role"], title), "points": pts, "priority": priority,
                   "story_type": stype, "tasks": tasks_for(pts, stype), "sizing_notes": why}

    if not epics:
        # Nothing recognisable: create one discovery story so the client still gets a starting point.
        ep = ensure_epic("Discovery and core features")
        ep.pop("_new", None)
        yield dict(ep)
        counter["s"] += 1
        yield {"type": "story", "epic": ep["id"], "id": f"S{counter['s']}", "title": "Discovery workshop and scope definition",
               "story": "As a client, I want a discovery workshop so that the scope is clear before build",
               "acceptance": ["Signed-off scope document", "Prioritised backlog"], "points": 5, "priority": "Must",
               "story_type": "non-functional", "tasks": tasks_for(5, "feature", ui=False)}

    yield from standard_items(counter["e"], counter["s"])

    lower = text.lower()
    for pat, item in INFRA_HINTS:
        if re.search(pat, lower):
            yield {"type": "infra", "text": item}
    if not guided.get("platforms"):
        yield {"type": "question", "text": "Which platforms are needed: web, Android, iOS?"}
    if RE_VAGUE.search(text):
        yield {"type": "question", "text": "Some items are open-ended (for example 'etc.'); please list them explicitly."}
    if len(text.split()) < 60:
        yield {"type": "risk", "text": "The requirement is short; scope may grow after the discovery workshop."}
    yield {"type": "risk", "text": "Rule-based estimate: a HoverIQ analyst will review and confirm it."}
