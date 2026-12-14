"""Chat assistant: FAQ matching (default) with optional Claude answers grounded in FAQs."""
from __future__ import annotations

import difflib
import logging

from flask import current_app

from ..db import db
from ..models import Faq
from ..utils import setting_float, strip_tags
from .text import cosine, tfidf_vectors, tokens

log = logging.getLogger("hoveriq.chat")

HUMAN_PHRASES = ("talk to a human", "human", "agent", "call me", "contact me", "speak to", "representative",
                 "sales team", "talk to someone")


def wants_human(text: str) -> bool:
    t = text.lower()
    return any(p in t for p in HUMAN_PHRASES)


def best_faq(question: str, scope: str = "") -> tuple[Faq | None, float]:
    faqs = db.query(Faq).filter_by(is_active=True).all()
    if not faqs or not question.strip():
        return None, 0.0
    docs = [f"{f.question} {f.keywords} {f.keywords}" for f in faqs]
    vecs = tfidf_vectors([question] + docs)
    q = vecs[0]
    q_tokens = set(tokens(question))
    best, best_score = None, 0.0
    for f, v in zip(faqs, vecs[1:]):
        score = cosine(q, v)
        kw = {k.strip().lower() for k in f.keywords.split(",") if k.strip()}
        if kw and q_tokens & {t for k in kw for t in tokens(k)}:
            score += 0.15
        score += 0.25 * difflib.SequenceMatcher(None, question.lower(), f.question.lower()).ratio()
        if scope and f.scope == scope:
            score += 0.05
        if score > best_score:
            best, best_score = f, score
    return best, min(best_score, 1.0)


def answer(question: str, scope: str = "") -> dict:
    """Return {answer_html, faq_id, score, related_url, related_label, handoff}."""
    if wants_human(question):
        return {"handoff": True, "score": 1.0}
    threshold = setting_float("chat.threshold", 0.42)
    faq, score = best_faq(question, scope)
    if current_app.config.get("FEATURE_AI_CHAT") and current_app.config.get("ANTHROPIC_API_KEY"):
        ai = _claude_answer(question)
        if ai:
            return {"answer_html": ai, "faq_id": faq.id if faq else None, "score": max(score, threshold),
                    "related_url": faq.related_url if faq else "", "related_label": faq.related_label if faq else "",
                    "handoff": False, "engine": "claude"}
    if faq and score >= threshold:
        return {"answer_html": faq.answer_html, "faq_id": faq.id, "score": round(score, 3),
                "related_url": faq.related_url, "related_label": faq.related_label, "handoff": False}
    return {"handoff": True, "score": round(score, 3), "unanswered": True}


def _claude_answer(question: str) -> str | None:
    """Optional: answer only from FAQ text. Returns None when unsure or unavailable."""
    try:
        import anthropic  # type: ignore
    except ImportError:
        return None
    faqs = db.query(Faq).filter_by(is_active=True).all()
    context = "\n".join(f"Q: {f.question}\nA: {strip_tags(f.answer_html)}" for f in faqs)
    try:
        client = anthropic.Anthropic(api_key=current_app.config["ANTHROPIC_API_KEY"], timeout=20)
        msg = client.messages.create(
            model=current_app.config["LLM_MODEL"], max_tokens=400, temperature=0,
            system=("You are HoverIQ's website assistant. Answer ONLY from the FAQ text provided. "
                    "If the answer is not in the FAQs, reply exactly: UNSURE. Keep answers under 80 words."),
            messages=[{"role": "user", "content": f"FAQs:\n{context}\n\nVisitor question: {question}"}],
        )
        text = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text").strip()
        if not text or "UNSURE" in text:
            return None
        return "<p>" + text.replace("\n\n", "</p><p>") + "</p>"
    except Exception:  # noqa: BLE001
        log.warning("Claude chat unavailable; using FAQ matcher", exc_info=True)
        return None
