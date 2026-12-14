"""Tiny form-validation helpers (server-side validation for every form)."""
from __future__ import annotations

import re

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
PHONE_RE = re.compile(r"^[+\d][\d\s()-]{6,20}$")
FREE_MAIL = {"gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "live.com", "rediffmail.com", "icloud.com",
             "aol.com", "proton.me", "protonmail.com", "yahoo.co.in", "ymail.com"}


class FormErrors(dict):
    def add(self, field: str, msg: str) -> None:
        self.setdefault(field, msg)


def clean(form, name: str, max_len: int = 500) -> str:
    return (form.get(name) or "").strip()[:max_len]


def require(form, errors: FormErrors, *names: str) -> None:
    for n in names:
        if not clean(form, n):
            errors.add(n, "This field is required.")


def check_email(value: str, errors: FormErrors, field: str = "email") -> None:
    if value and not EMAIL_RE.match(value):
        errors.add(field, "Please enter a valid email address.")


def check_phone(value: str, errors: FormErrors, field: str = "phone") -> None:
    if value and not PHONE_RE.match(value):
        errors.add(field, "Please enter a valid phone number.")


def check_password(value: str, errors: FormErrors, field: str = "password") -> None:
    if len(value) < 10 or not re.search(r"[A-Za-z]", value) or not re.search(r"\d", value):
        errors.add(field, "Use at least 10 characters with letters and numbers.")


def to_float(value, default: float = 0.0) -> float:
    try:
        return float(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return default


def to_int(value, default: int = 0) -> int:
    try:
        return int(float(str(value).strip()))
    except (TypeError, ValueError):
        return default


def is_free_mail(email: str) -> bool:
    return email.split("@")[-1].lower() in FREE_MAIL
