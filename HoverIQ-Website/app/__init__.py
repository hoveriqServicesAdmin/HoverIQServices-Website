"""HoverIQ website - Flask application factory."""
from __future__ import annotations

import logging
import os
import sys

from flask import Flask, g, jsonify, render_template, request
from flask_login import LoginManager, current_user

from .config import Config
from .db import SessionLocal, create_all, db, init_engine

login_manager = LoginManager()
login_manager.login_view = "public.home"

__version__ = os.getenv("APP_VERSION", "1.0.0")


def create_app(config_object: type[Config] | None = None) -> Flask:
    config_object = config_object or Config
    problems = config_object.validate()
    if problems:
        for p in problems:
            print(f"[config] {p}", file=sys.stderr)
        raise SystemExit("Refusing to start: fix the configuration problems above.")

    app = Flask(__name__, instance_relative_config=False)
    app.config.from_object(config_object)
    hops = int(os.getenv("TRUST_PROXY_HOPS", "1") or 0)
    if hops > 0:
        # Behind nginx / Cloudflare Tunnel: honour X-Forwarded-Proto/Host so URLs and redirects use https.
        from werkzeug.middleware.proxy_fix import ProxyFix
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=hops, x_proto=hops, x_host=hops)
    app.config["MAX_CONTENT_LENGTH"] = (config_object.MAX_UPLOAD_MB + 1) * 1024 * 1024
    for d in (config_object.MEDIA_ROOT, config_object.PRIVATE_ROOT):
        os.makedirs(d, exist_ok=True)
    os.makedirs(os.path.join(os.path.dirname(__file__), "..", "instance"), exist_ok=True)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    init_engine(app.config["DATABASE_URL"], app.config["SQL_ECHO"])
    if app.config["AUTO_CREATE_TABLES"]:
        create_all()

    login_manager.init_app(app)
    _register_blueprints(app)
    _register_template_helpers(app)
    _register_hooks(app)

    from .cli import register_cli
    register_cli(app)

    if app.config["AUTO_SEED"]:
        with app.app_context():
            from seeds.seed_data import seed_if_empty
            seed_if_empty()

    if app.config["JOB_MODE"] == "thread" and not app.config["TESTING"]:
        from .services.jobs import start_thread_worker
        start_thread_worker(app)

    return app


@login_manager.user_loader
def load_user(user_id: str):
    from .models import AdminUser, Candidate, ClientUser
    kind, _, raw = user_id.partition(":")
    model = {"a": AdminUser, "c": Candidate, "u": ClientUser}.get(kind)
    if not model or not raw.isdigit():
        return None
    return db.get(model, int(raw))


def _register_blueprints(app: Flask) -> None:
    from .blueprints.admin import bp as admin_bp
    from .blueprints.api import bp as api_bp
    from .blueprints.candidate import bp as candidate_bp
    from .blueprints.careers import bp as careers_bp
    from .blueprints.client import bp as client_bp
    from .blueprints.public import bp as public_bp

    app.register_blueprint(public_bp)
    app.register_blueprint(careers_bp, url_prefix="/careers")
    app.register_blueprint(candidate_bp, url_prefix="/careers/me")
    app.register_blueprint(client_bp, url_prefix="/clients")
    app.register_blueprint(api_bp, url_prefix="/api")
    app.register_blueprint(admin_bp, url_prefix="/admin")


def _register_template_helpers(app: Flask) -> None:
    from . import utils
    from .security import csrf_token

    app.jinja_env.filters["inr"] = utils.inr
    app.jinja_env.filters["lakh"] = utils.lakh
    app.jinja_env.filters["safe_html"] = utils.safe_html
    app.jinja_env.filters["strip_tags"] = utils.strip_tags
    app.jinja_env.globals["csrf_token"] = csrf_token
    app.jinja_env.globals["setting"] = utils.setting
    app.jinja_env.add_extension("jinja2.ext.do")

    @app.template_filter("dt")
    def _dt(value, fmt="%d %b %Y"):
        return value.strftime(fmt) if value else ""

    @app.template_filter("ago")
    def _ago(value):
        from .db import utcnow
        if not value:
            return ""
        secs = (utcnow() - value).total_seconds()
        for unit, size in (("d", 86400), ("h", 3600), ("m", 60)):
            if secs >= size:
                return f"{int(secs // size)}{unit} ago"
        return "just now"

    @app.context_processor
    def inject_globals():
        from .models import Product, Service
        try:
            nav_products = db.query(Product).filter_by(is_active=True).order_by(Product.display_order).all()
            nav_services = db.query(Service).filter_by(is_active=True).order_by(Service.display_order).all()
        except Exception:  # pragma: no cover - db not ready
            nav_products, nav_services = [], []
        return {
            "nav_products": nav_products,
            "nav_services": nav_services,
            "config": app.config,
            "app_version": __version__,
            "now_year": __import__("datetime").date.today().year,
            "current_user": current_user,
            "user_kind": getattr(current_user, "kind", None) if getattr(current_user, "is_authenticated", False) else None,
        }


def _register_hooks(app: Flask) -> None:
    from .security import csrf_protect, security_headers

    app.before_request(csrf_protect)
    app.after_request(security_headers)

    @app.teardown_appcontext
    def remove_session(exc=None):
        SessionLocal.remove()

    @app.get("/healthz")
    def healthz():
        return jsonify(status="ok", version=__version__)

    @app.get("/readyz")
    def readyz():
        from sqlalchemy import text
        try:
            db.execute(text("SELECT 1"))
            return jsonify(status="ready")
        except Exception as exc:  # pragma: no cover
            return jsonify(status="db-unavailable", error=str(exc)), 503

    @app.errorhandler(404)
    def not_found(e):
        if request.path.startswith("/api/"):
            return jsonify(error="Not found"), 404
        return render_template("pages/error.html", code=404, title="Page not found",
                               message="The page you were looking for has moved or no longer exists."), 404

    @app.errorhandler(403)
    def forbidden(e):
        return render_template("pages/error.html", code=403, title="Access restricted",
                               message="You don't have permission to view this page."), 403

    @app.errorhandler(413)
    def too_large(e):
        return render_template("pages/error.html", code=413, title="File too large",
                               message=f"Uploads are limited to {app.config['MAX_UPLOAD_MB']} MB."), 413

    @app.errorhandler(500)
    def server_error(e):  # pragma: no cover
        db.rollback()
        return render_template("pages/error.html", code=500, title="Something went wrong",
                               message="We've been notified. Please try again in a moment."), 500

    @app.before_request
    def _store_start():
        g.page_url = request.url
