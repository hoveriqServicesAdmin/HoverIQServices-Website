"""JSON API for the chat assistant."""
from __future__ import annotations

import json
import secrets

from flask import Blueprint, jsonify, request
from flask_login import current_user

from ..db import db
from ..forms import FormErrors, check_email, check_phone
from ..models import ChatMessage, ChatSession, Faq
from ..security import rate_limited
from ..services import chat as chat_service
from ..utils import setting, setting_json
from .public import submit_enquiry

bp = Blueprint("api", __name__)


def _session(token: str) -> ChatSession | None:
    return db.query(ChatSession).filter_by(token=token).first() if token else None


@bp.post("/chat/start")
def chat_start():
    data = request.get_json(silent=True) or {}
    s = _session(data.get("token", ""))
    if not s:
        label = "Guest"
        company_id = None
        if current_user.is_authenticated and getattr(current_user, "kind", "") == "client":
            label, company_id = f"{current_user.name} ({current_user.company.name})", current_user.company_id
        s = ChatSession(token=secrets.token_urlsafe(24), page_url=str(data.get("page_url", ""))[:400],
                        visitor_label=label, client_company_id=company_id)
        db.add(s)
        db.commit()
    prefill = {}
    if current_user.is_authenticated and getattr(current_user, "kind", "") in {"client", "candidate"}:
        prefill = {"name": getattr(current_user, "name", None) or getattr(current_user, "full_name", ""),
                   "email": current_user.email, "phone": current_user.phone or "",
                   "company": current_user.company.name if getattr(current_user, "kind", "") == "client" else ""}
    return jsonify(token=s.token, greeting=setting("chat.greeting"),
                   quick_replies=setting_json("chat.quick_replies", []), hours=setting("chat.business_hours"),
                   handoff=setting("chat.handoff"), prefill=prefill,
                   history=[{"sender": m.sender, "text": m.text} for m in s.messages[-30:]])


QUICK_MAP = {"products": "What products does HoverIQ offer?", "services": "What services do you provide?",
             "careers": "How do I apply for a job?", "pricing & demo": "How can I get a demo or pricing?",
             "contact": "How can I contact HoverIQ?"}


@bp.post("/chat/message")
def chat_message():
    if rate_limited("chat", 30):
        return jsonify(error="You're sending messages too quickly. Please wait a moment."), 429
    data = request.get_json(silent=True) or {}
    s = _session(data.get("token", ""))
    if not s:
        return jsonify(error="Chat session expired. Please refresh."), 400
    text = str(data.get("text", "")).strip()[:1000]
    if not text:
        return jsonify(error="Empty message"), 400
    question = QUICK_MAP.get(text.lower(), text)
    db.add(ChatMessage(session_id=s.id, sender="visitor", text=text))
    res = chat_service.answer(question, scope=str(data.get("scope", ""))[:80])
    if res.get("handoff"):
        reply = setting("chat.handoff")
        db.add(ChatMessage(session_id=s.id, sender="bot", text=reply, score=res.get("score", 0),
                           unanswered=bool(res.get("unanswered"))))
        db.commit()
        return jsonify(handoff=True, html=f"<p>{reply}</p>", question=text)
    db.add(ChatMessage(session_id=s.id, sender="bot", text=res["answer_html"], matched_faq_id=res.get("faq_id"),
                       score=res.get("score", 0)))
    db.commit()
    return jsonify(handoff=False, html=res["answer_html"], faq_id=res.get("faq_id"),
                   related_url=res.get("related_url"), related_label=res.get("related_label"))


@bp.post("/chat/feedback")
def chat_feedback():
    data = request.get_json(silent=True) or {}
    faq = db.get(Faq, int(data.get("faq_id") or 0))
    if faq:
        if data.get("helpful"):
            faq.helpful_count += 1
        else:
            faq.unhelpful_count += 1
        db.commit()
    return jsonify(ok=True)


@bp.post("/chat/handoff")
def chat_handoff():
    if rate_limited("chat-handoff", 5):
        return jsonify(error="Too many requests. Please wait a minute."), 429
    data = request.get_json(silent=True) or {}
    s = _session(data.get("token", ""))
    errors = FormErrors()
    name = str(data.get("name", "")).strip()[:160]
    email = str(data.get("email", "")).strip()[:200]
    phone = str(data.get("phone", "")).strip()[:40]
    if not name:
        errors.add("name", "Please tell us your name.")
    if not email:
        errors.add("email", "Please give an email address.")
    check_email(email, errors)
    check_phone(phone, errors)
    if errors:
        return jsonify(errors=errors), 400
    transcript = ""
    if s:
        transcript = "\n".join(f"{m.sender}: {m.text}" for m in s.messages[-12:])
    company_id = current_user.company_id if (current_user.is_authenticated and getattr(current_user, "kind", "") == "client") else None
    e = submit_enquiry(source="chat", name=name, email=email, phone=phone, company=str(data.get("company", ""))[:200],
                       interest="Chat enquiry", message=f"{str(data.get('message', ''))[:3000]}\n\n--- Chat transcript ---\n{transcript}",
                       page_url=s.page_url if s else "", client_company_id=company_id)
    if s:
        s.visitor_label = f"{name} <{email}>"
        db.add(ChatMessage(session_id=s.id, sender="bot", text=f"Enquiry {e.ref_no} sent to our team."))
        db.commit()
    return jsonify(ok=True, ref=e.ref_no,
                   html=f"<p>Thanks, {name.split()[0]}! Your enquiry <strong>{e.ref_no}</strong> is with our team. "
                        f"We'll reply to {email} within one business day.</p>")


@bp.get("/chat/faqs")
def chat_faqs():
    rows = db.query(Faq).filter_by(is_active=True).order_by(Faq.display_order).limit(50).all()
    return jsonify([{"q": f.question, "category": f.category} for f in rows])


@bp.app_template_filter("tojson_safe")
def tojson_safe(v):
    return json.dumps(v).replace("</", "<\\/")
