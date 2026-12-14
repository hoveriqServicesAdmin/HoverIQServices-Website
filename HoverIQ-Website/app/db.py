"""Database engine and session handling (SQLAlchemy 2.0 style)."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, Integer, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, scoped_session, sessionmaker
from sqlalchemy.pool import StaticPool


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    """Base class: every table gets an integer id and audit timestamps."""

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    # Admin metadata (used by the generic CRUD screens)
    __admin__: dict = {}

    def __repr__(self) -> str:  # pragma: no cover
        label = getattr(self, "name", None) or getattr(self, "title", None) or getattr(self, "email", None)
        return f"<{self.__class__.__name__} {self.id} {label or ''}>"


engine = None
SessionLocal = scoped_session(sessionmaker(expire_on_commit=False))


def init_engine(url: str, echo: bool = False):
    global engine
    kwargs: dict = {"echo": echo, "future": True}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
        if ":memory:" in url:
            kwargs["poolclass"] = StaticPool
    else:
        kwargs.update(pool_pre_ping=True, pool_size=10, max_overflow=10)
    engine = create_engine(url, **kwargs)
    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _fk_on(dbapi_conn, _):  # pragma: no cover - sqlite only
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute("PRAGMA journal_mode=WAL")
            cur.close()
    SessionLocal.configure(bind=engine)
    return engine


def create_all():
    from . import models  # noqa: F401  (register models)
    Base.metadata.create_all(engine)


db = SessionLocal  # short alias used across the code base
