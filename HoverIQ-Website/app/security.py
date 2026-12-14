"""CSRF protection, role checks, rate limiting, signed links and audit logging."""
from __future__ import annotations

import hmac
import secrets
import threading
import time
from collections import defaultdict, deque
from functools import wraps

from flask import abort, current_app, flash, g, jsonify, redirect, request, session, url_for
from flask_login import current_user
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from .db import db

# ------------------------------------------------------------------ CSRF
CSRF_FIELD = "csrf_token"


def csrf_token() -> str:
    tok = session.get("_csrf")
    if not tok:
        tok = secrets.token_urlsafe(32)
        session["_csrf"] = tok
    return tok


def csrf_protect():
    """before_request hook: every state-changing request needs a valid token."""
    if request.method in {"GET", "HEAD", "OPTIONS"} or current_app.config.get("TESTING_SKIP_CSRF"):
        return None
    sent = request.form.get(CSRF_FIELD) or request.headers.get("X-CSRF-Token", "")
    if not sent or not hmac.compare_digest(sent, session.get("_csrf", "")):
        if request.is_json or request.path.startswith("/api/"):
            return jsonify(error="Your session expired. Please refresh the page."), 400
        flash("Your session expired. Please try again.", "error")
        return redirect(request.referrer or url_for("public.home"))
    return None


# ------------------------------------------------------------------ rate limiting
_hits: dict[str, deque] = defaultdict(deque)
_lock = threading.Lock()


def rate_limited(bucket: str, per_minute: int | None = None) -> bool:
    """Simple sliding-window limiter per client IP (per process)."""
    if current_app.config.get("TESTING") and not current_app.config.get("TEST_RATE_LIMITS"):
        return False
    limit = per_minute or current_app.config["RATE_LIMIT_PER_MIN"]
    key = f"{bucket}:{client_ip()}"
    now = time.time()
    with _lock:
        q = _hits[key]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= limit:
            return True
        q.append(now)
    return False


def client_ip() -> str:
    fwd = request.headers.get("X-Forwarded-For", "")
    return (fwd.split(",")[0].strip() if fwd else request.remote_addr) or "unknown"


def honeypot_tripped() -> bool:
    """Bots fill hidden fields; humans don't."""
    return bool(request.form.get("website_url"))


# ------------------------------------------------------------------ roles
def admin_required(*roles: str):
    """Allow signed-in admin users; optionally restrict to roles (super_admin always passes)."""
    def deco(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not current_user.is_authenticated or getattr(current_user, "kind", "") != "admin":
                return redirect(url_for("admin.login", next=request.path))
            if roles and not current_user.has_role(*roles):
                abort(403)
            return fn(*args, **kwargs)
        return wrapper
    return deco


def candidate_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated or getattr(current_user, "kind", "") != "candidate":
            return redirect(url_for("candidate.login", next=request.path))
        return fn(*args, **kwargs)
    return wrapper


def client_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated or getattr(current_user, "kind", "") != "client":
            return redirect(url_for("client.login", next=request.path))
        if current_user.company.status == "blocked":
            abort(403)
        return fn(*args, **kwargs)
    return wrapper


# ------------------------------------------------------------------ signed links for private files
def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="private-file")


def sign_path(path: str) -> str:
    return _serializer().dumps(path)


def unsign_path(token: str, max_age: int = 600) -> str | None:
    try:
        return _serializer().loads(token, max_age=max_age)
    except (BadSignature, SignatureExpired):
        return None


# ------------------------------------------------------------------ audit
def audit(action: str, entity: str = "", entity_id="", detail: str = "") -> None:
    from .models import AuditLog
    actor = "anonymous"
    if getattr(current_user, "is_authenticated", False):
        actor = f"{current_user.kind}:{getattr(current_user, 'email', '')}"
    try:
        ip = client_ip()
    except RuntimeError:
        ip = ""
    db.add(AuditLog(actor=actor, action=action, entity=entity, entity_id=str(entity_id or ""), detail=detail[:2000], ip=ip))
    db.commit()


def security_headers(resp):
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    resp.headers.setdefault("Permissions-Policy", "geolocation=(), camera=(), microphone=()")
    if current_app.config.get("SESSION_COOKIE_SECURE"):
        resp.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return resp


__all__ = ["csrf_token", "csrf_protect", "rate_limited", "admin_required", "candidate_required",
           "client_required", "sign_path", "unsign_path", "audit", "g"]
