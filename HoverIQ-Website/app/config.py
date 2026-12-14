"""Application settings.

Configuration follows four layers (highest wins):
1. Code defaults in this file.
2. Environment variables (from .env.<env> for Compose, values-<env>.yaml for Helm).
3. Secrets (injected as environment variables from Kubernetes Secrets / CI secret store).
4. Business settings stored in the database (``site_settings`` table), editable in the admin.
"""
from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _bool(name: str, default: bool = False) -> bool:
    val = os.getenv(name)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


def _database_url() -> str:
    url = os.getenv("DATABASE_URL")
    if url:
        # SQLAlchemy needs the psycopg driver name for PostgreSQL.
        if url.startswith("postgres://"):
            url = "postgresql+psycopg://" + url[len("postgres://"):]
        elif url.startswith("postgresql://"):
            url = "postgresql+psycopg://" + url[len("postgresql://"):]
        return url
    host = os.getenv("POSTGRES_HOST")
    if host:
        user = os.getenv("POSTGRES_USER", "hoveriq")
        pwd = os.getenv("POSTGRES_PASSWORD", "")
        port = os.getenv("POSTGRES_PORT", "5432")
        name = os.getenv("POSTGRES_DB", "hoveriq")
        return f"postgresql+psycopg://{user}:{pwd}@{host}:{port}/{name}"
    # Local fallback: SQLite file, handy for a quick start without Docker.
    return f"sqlite:///{BASE_DIR / 'instance' / 'hoveriq.db'}"


class Config:
    APP_ENV = os.getenv("APP_ENV", "local")
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-me")
    DATABASE_URL = _database_url()
    SQL_ECHO = _bool("SQL_ECHO")

    # Site
    SITE_URL = os.getenv("SITE_URL", "http://localhost:8000")
    SITE_NAME = os.getenv("SITE_NAME", "HoverIQ")
    MAIL_TO_BUSINESSOPS = os.getenv("MAIL_TO_BUSINESSOPS", "businessops@hoveriq.co.in")

    # Email (SMTP). If SMTP_HOST is empty, emails are written to the outbox folder and email_log table.
    SMTP_HOST = os.getenv("SMTP_HOST", "")
    SMTP_PORT = _int("SMTP_PORT", 587)
    SMTP_USER = os.getenv("SMTP_USER", "")
    SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
    SMTP_USE_TLS = _bool("SMTP_USE_TLS", True)
    SMTP_USE_SSL = _bool("SMTP_USE_SSL", False)
    MAIL_FROM = os.getenv("MAIL_FROM", "HoverIQ <no-reply@hoveriq.co.in>")

    # Storage
    MEDIA_ROOT = Path(os.getenv("MEDIA_ROOT", BASE_DIR / "instance" / "media"))
    PRIVATE_ROOT = Path(os.getenv("PRIVATE_ROOT", BASE_DIR / "instance" / "private"))
    MAX_UPLOAD_MB = _int("MAX_UPLOAD_MB", 5)

    # Background jobs: "thread" runs jobs inside the web process (local dev),
    # "worker" queues them in the database for the separate worker container.
    JOB_MODE = os.getenv("JOB_MODE", "thread")

    # Maps and anti-spam
    GOOGLE_MAPS_API_KEY = os.getenv("GOOGLE_MAPS_API_KEY", "")
    RECAPTCHA_SITE_KEY = os.getenv("RECAPTCHA_SITE_KEY", "")
    RECAPTCHA_SECRET = os.getenv("RECAPTCHA_SECRET", "")
    GA_MEASUREMENT_ID = os.getenv("GA_MEASUREMENT_ID", "")

    # Claude (Anthropic API). Needs an API key from the Claude Console.
    ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
    LLM_MODEL = os.getenv("LLM_MODEL", "claude-sonnet-5-5")
    LLM_TIMEOUT_S = _int("LLM_TIMEOUT_S", 90)
    LLM_MAX_INPUT_CHARS = _int("LLM_MAX_INPUT_CHARS", 30000)

    # Feature flags
    FEATURE_CANDIDATE_PORTAL = _bool("FEATURE_CANDIDATE_PORTAL", True)
    FEATURE_CLIENT_PORTAL = _bool("FEATURE_CLIENT_PORTAL", True)
    FEATURE_AI_ESTIMATE = _bool("FEATURE_AI_ESTIMATE", True)
    FEATURE_AI_CHAT = _bool("FEATURE_AI_CHAT", False)
    CLIENT_APPROVAL_REQUIRED = _bool("CLIENT_APPROVAL_REQUIRED", False)
    ESTIMATE_ANIMATION_DELAY_MS = _int("ESTIMATE_ANIMATION_DELAY_MS", 120)

    # Security
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _bool("SESSION_COOKIE_SECURE", False)
    RATE_LIMIT_PER_MIN = _int("RATE_LIMIT_PER_MIN", 30)
    BLOCK_FREE_EMAIL_FOR_CLIENTS = _bool("BLOCK_FREE_EMAIL_FOR_CLIENTS", False)

    # Seeding / bootstrap
    AUTO_SEED = _bool("AUTO_SEED", True)
    # In containers the one-off "migrate" job creates tables and seeds; web/worker set both to false.
    AUTO_CREATE_TABLES = _bool("AUTO_CREATE_TABLES", True)
    ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@hoveriq.co.in")
    ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")

    TESTING = False

    @classmethod
    def validate(cls) -> list[str]:
        """Return a list of configuration problems that must stop start-up."""
        problems = []
        if cls.APP_ENV in {"staging", "prod"}:
            if cls.SECRET_KEY in {"", "dev-only-change-me"}:
                problems.append("SECRET_KEY must be set to a long random value")
            if cls.DATABASE_URL.startswith("sqlite"):
                problems.append("DATABASE_URL / POSTGRES_HOST must point at PostgreSQL")
            if not cls.SMTP_HOST:
                problems.append("SMTP_HOST must be set so enquiries reach businessops")
        return problems


class TestConfig(Config):
    TESTING = True
    DATABASE_URL = "sqlite:///:memory:"
    SECRET_KEY = "test"
    JOB_MODE = "inline"
    ANTHROPIC_API_KEY = ""
    ESTIMATE_ANIMATION_DELAY_MS = 0
    AUTO_SEED = True
    RATE_LIMIT_PER_MIN = 10000
