"""Every enquiry, chat handoff, demo, estimate and application becomes a lead in the business desk."""
from __future__ import annotations

from datetime import timedelta

from ..db import db, utcnow
from ..models import Lead
from ..utils import setting_float


def create_lead(*, ref_no: str, type: str, title: str, company_name: str = "", contact_name: str = "",
                email: str = "", phone: str = "", product: str = "", source: str = "", value_inr: float = 0,
                related_type: str = "", related_id: int | None = None, client_company_id: int | None = None) -> Lead:
    sla_hours = setting_float("leads.sla_hours", 24)
    lead = Lead(ref_no=ref_no, type=type, title=title[:250], company_name=company_name, contact_name=contact_name,
                email=email, phone=phone, product=product, source=source, value_inr=value_inr,
                related_type=related_type, related_id=related_id, client_company_id=client_company_id,
                sla_due_at=utcnow() + timedelta(hours=sla_hours))
    db.add(lead)
    db.commit()
    return lead


def update_lead_value(related_type: str, related_id: int, value_inr: float, ref_no: str | None = None) -> None:
    lead = db.query(Lead).filter_by(related_type=related_type, related_id=related_id).first()
    if lead:
        lead.value_inr = value_inr
        if ref_no:
            lead.ref_no = ref_no
        db.commit()
