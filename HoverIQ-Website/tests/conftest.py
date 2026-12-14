import io
import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app  # noqa: E402
from app.config import TestConfig  # noqa: E402


@pytest.fixture()
def app():
    tmp = tempfile.mkdtemp(prefix="hq-test-")

    class Cfg(TestConfig):
        TESTING_SKIP_CSRF = True
        MEDIA_ROOT = Path(tmp) / "media"
        PRIVATE_ROOT = Path(tmp) / "private"

    os.environ["ADMIN_PASSWORD"] = "AdminPass12345"
    application = create_app(Cfg)
    yield application
    from app.db import SessionLocal
    SessionLocal.remove()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def db(app):
    from app.db import db as session
    return session


def login_admin(client, email="admin@hoveriq.co.in", password="AdminPass12345"):
    return client.post("/admin/login", data={"email": email, "password": password}, follow_redirects=False)


def make_pdf_bytes(text="Python PySpark Azure Databricks SQL 2018 - Present Senior Data Engineer at Acme"):
    """A tiny but valid PDF containing the given text (built with reportlab)."""
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    y = 800
    for line in text.split("\n"):
        c.drawString(40, y, line)
        y -= 16
    c.save()
    return buf.getvalue()


def join_client(client, email="cto@acme.com", state="Karnataka", country="India"):
    return client.post("/clients/join", data={
        "company": "Acme Pharma", "industry": "Pharmacy and healthcare", "country": country, "state": state,
        "name": "Riya Shah", "designation": "CTO", "email": email, "phone": "+91 9876543210",
        "password": "VerySecret123", "consent": "on"})
