"""Background jobs backed by the database (no separate broker).

Modes (``JOB_MODE``):
* ``inline``  - run immediately in the request (tests).
* ``thread``  - queue in DB and run in a daemon thread inside the web process (local dev).
* ``worker``  - queue in DB; the ``flask worker`` process (its own container) runs them.
"""
from __future__ import annotations

import logging
import threading
import time
import traceback
from typing import Callable

from flask import Flask, current_app
from sqlalchemy import select

from ..db import SessionLocal, db, utcnow
from ..models import BackgroundTask

log = logging.getLogger("hoveriq.jobs")
HANDLERS: dict[str, Callable[[dict], None]] = {}
_wake = threading.Event()


def task(name: str):
    def deco(fn):
        HANDLERS[name] = fn
        return fn
    return deco


def enqueue(name: str, payload: dict | None = None, max_attempts: int = 3) -> None:
    payload = payload or {}
    mode = current_app.config["JOB_MODE"]
    if mode == "inline":
        _load_handlers()
        HANDLERS[name](payload)
        return
    db.add(BackgroundTask(name=name, payload=payload, max_attempts=max_attempts))
    db.commit()
    _wake.set()


def _load_handlers():
    # Importing the modules registers their @task handlers.
    from . import mailer, matching, resume  # noqa: F401
    from .estimator import runner  # noqa: F401


def _claim_one() -> BackgroundTask | None:
    stmt = select(BackgroundTask).where(BackgroundTask.status == "queued").order_by(BackgroundTask.id).limit(1)
    if db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update(skip_locked=True)
    t = db.execute(stmt).scalar_one_or_none()
    if t is None:
        db.rollback()
        return None
    t.status = "running"
    t.attempts += 1
    db.commit()
    return t


def run_pending(limit: int = 50) -> int:
    _load_handlers()
    done = 0
    for _ in range(limit):
        t = _claim_one()
        if t is None:
            break
        handler = HANDLERS.get(t.name)
        try:
            if handler is None:
                raise RuntimeError(f"No handler for task {t.name}")
            handler(dict(t.payload or {}))
            t = db.get(BackgroundTask, t.id)
            t.status = "done"
            t.error = ""
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            t = db.get(BackgroundTask, t.id)
            t.error = f"{exc}\n{traceback.format_exc()[-1500:]}"
            t.status = "queued" if t.attempts < t.max_attempts else "failed"
            log.exception("Task %s failed (attempt %s)", t.name, t.attempts)
        t.updated_at = utcnow()
        db.commit()
        done += 1
    return done


def worker_loop(app: Flask, poll_seconds: float = 1.0, stop: threading.Event | None = None) -> None:
    log.info("Background worker started (mode=%s)", app.config["JOB_MODE"])
    while not (stop and stop.is_set()):
        with app.app_context():
            try:
                n = run_pending()
            except Exception:  # noqa: BLE001
                log.exception("Worker loop error")
                n = 0
            finally:
                SessionLocal.remove()
        if n == 0:
            _wake.wait(poll_seconds)
            _wake.clear()


def start_thread_worker(app: Flask) -> None:
    th = threading.Thread(target=worker_loop, args=(app, 1.0), daemon=True, name="hoveriq-jobs")
    th.start()


def sleep_ms(ms: int) -> None:
    if ms > 0:
        time.sleep(ms / 1000)
