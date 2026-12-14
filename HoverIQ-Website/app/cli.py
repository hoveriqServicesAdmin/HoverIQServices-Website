"""Command-line tasks: ``flask --app wsgi <command>``."""
from __future__ import annotations

from datetime import timedelta

import click
from flask import Flask
from werkzeug.security import generate_password_hash

from .db import create_all, db, utcnow


def register_cli(app: Flask) -> None:
    @app.cli.command("init-db")
    def init_db():
        """Create all tables (safe to run repeatedly)."""
        create_all()
        click.echo("Tables are in place.")

    @app.cli.command("seed")
    @click.option("--force", is_flag=True, help="Seed even if content already exists.")
    def seed(force):
        """Load the initial HoverIQ content (products, services, people, FAQs, rate card...)."""
        from seeds.seed_data import seed_all, seed_if_empty
        seed_all() if force else seed_if_empty()
        click.echo("Seed complete.")

    @app.cli.command("create-admin")
    @click.option("--email", prompt=True)
    @click.option("--name", prompt=True)
    @click.option("--role", default="super_admin", show_default=True)
    @click.password_option()
    def create_admin(email, name, role, password):
        """Create or reset an admin user."""
        from .models import AdminUser
        u = db.query(AdminUser).filter_by(email=email.lower()).first() or AdminUser(email=email.lower(), name=name)
        u.name, u.role, u.password_hash = name, role, generate_password_hash(password)
        db.add(u)
        db.commit()
        click.echo(f"Admin {email} ({role}) ready.")

    @app.cli.command("worker")
    @click.option("--poll", default=1.0, show_default=True)
    def worker(poll):
        """Run the background worker (emails, resume parsing, scoring, estimates)."""
        from .services.jobs import worker_loop
        worker_loop(app, poll)

    @app.cli.command("rescore")
    def rescore():
        """Recalculate all candidate match scores (nightly CronJob)."""
        from .services.matching import recompute_all
        click.echo(f"Scored {recompute_all()} job/candidate pairs.")

    @app.cli.command("retention")
    def retention():
        """Delete CVs of guest applications older than the retention period (DPDP Act housekeeping)."""
        from .models import Application
        from .utils import private_file, setting_float
        months = setting_float("careers.cv_retention_months", 12)
        cutoff = utcnow() - timedelta(days=int(months * 30))
        n = 0
        for a in db.query(Application).filter(Application.created_at < cutoff, Application.cv_path != ""):
            try:
                p = private_file(a.cv_path)
                if p.exists():
                    p.unlink()
            except ValueError:
                pass
            a.cv_path = ""
            n += 1
        db.commit()
        click.echo(f"Removed {n} expired CVs.")

    @app.cli.command("close-expired-jobs")
    def close_expired():
        """Close jobs whose closing date has passed."""
        from datetime import date

        from .models import JobOpening
        n = 0
        for j in db.query(JobOpening).filter(JobOpening.status == "open", JobOpening.closes_on < date.today()):
            j.status = "closed"
            n += 1
        db.commit()
        click.echo(f"Closed {n} jobs.")
