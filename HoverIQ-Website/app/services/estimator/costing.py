"""Deterministic cost engine (design doc 7E). No AI is involved in any amount."""
from __future__ import annotations

from ...db import db
from ...models import ClientCompany, CurrencyRate, RateCard, TaxRule, TeamTemplate
from ...utils import setting, setting_bool, setting_float

TEAM_FOR_PRODUCT_TYPE = {
    "mobile app": "mobile", "mobile": "mobile",
    "data platform": "data", "data": "data", "analytics": "data",
    "ai / agentic": "ai", "ai": "ai",
}
DEFAULT_TEAM = {"Project manager": 0.5, "Business analyst": 0.5, "Tech lead": 1, "Developer": 2,
                "QA engineer": 1, "UI/UX designer": 0.5}


def team_for(product_type: str | None) -> tuple[str, dict]:
    key = TEAM_FOR_PRODUCT_TYPE.get((product_type or "").lower(), "web")
    tpl = db.query(TeamTemplate).filter_by(key=key).first() or db.query(TeamTemplate).filter_by(key="web").first()
    if tpl:
        return tpl.name, dict(tpl.roles)
    return "Web application team", dict(DEFAULT_TEAM)


def rates() -> dict:
    return {r.role: r.day_rate for r in db.query(RateCard).filter_by(is_active=True).all()}


def tax_for(company: ClientCompany | None) -> dict:
    """Pick the tax rule from client location. Rules are data: confirm with your chartered accountant."""
    home_state = setting("company.state", "Maharashtra").strip().lower()
    if company is None or (company.country or "India").strip().lower() == "india":
        same = company is not None and (company.state or "").strip().lower() == home_state
        scope = "intra_state" if same or company is None else "inter_state"
    else:
        scope = "export"
    rule = db.query(TaxRule).filter_by(scope=scope).first()
    if rule:
        return {"scope": scope, "name": rule.tax_name, "rate_pct": rule.rate_pct, "note": rule.note}
    defaults = {"intra_state": ("CGST 9% + SGST 9%", 18.0), "inter_state": ("IGST 18%", 18.0),
                "export": ("Export of services (zero-rated under LUT)", 0.0 if setting_bool("est.lut_for_exports", True) else 18.0)}
    name, pct = defaults[scope]
    return {"scope": scope, "name": name, "rate_pct": pct, "note": ""}


def currency_info(code: str) -> dict:
    if code == "INR":
        return {"code": "INR", "rate": 1.0, "symbol": "₹"}
    row = db.query(CurrencyRate).filter_by(currency=code).first()
    if not row:
        return {"code": "INR", "rate": 1.0, "symbol": "₹"}
    return {"code": row.currency, "rate": row.rate_to_inr, "symbol": row.symbol or row.currency + " "}


def compute(backlog: dict, plan: dict, *, engine: str, product_type: str | None, company: ClientCompany | None,
            maintenance_years: int = 1, licences_inr: float = 0, currency: str = "INR") -> dict:
    sprint_days = setting_float("est.sprint_days", 10)
    squads = plan.get("squads", 1)
    team_name, team = team_for(product_type)
    rc = rates()
    missing = [r for r in team if r not in rc]
    roles = []
    per_sprint = 0.0
    for role, fte in team.items():
        rate = rc.get(role, 0.0)
        cost = fte * rate * sprint_days * squads
        per_sprint += cost
        roles.append({"role": role, "fte": fte * squads, "day_rate": rate, "per_sprint": round(cost, 2)})

    n = plan["total_sprints"]
    resourcing = per_sprint * n
    cont_pct = setting_float("est.contingency_rules_pct" if engine == "rules" else "est.contingency_pct",
                             20 if engine == "rules" else 10)
    contingency = resourcing * cont_pct / 100
    development = resourcing + licences_inr + contingency
    maint_pct = setting_float("est.maintenance_pct", 18)
    maintenance_years = max(0, min(3, int(maintenance_years)))
    maintenance = development * maint_pct / 100 * maintenance_years
    subtotal = development + maintenance
    tax = tax_for(company)
    tax_amount = subtotal * tax["rate_pct"] / 100
    total = subtotal + tax_amount

    # Cost by epic, shared by story points (build work only).
    pts_by_epic: dict[str, int] = {}
    for s in plan["sprints"]:
        for st in s["stories"]:
            pts_by_epic[st["epic"]] = pts_by_epic.get(st["epic"], 0) + st["points"]
    total_pts = sum(pts_by_epic.values()) or 1
    by_epic = [{"epic": e, "points": p, "cost": round(development * p / total_pts, 2)}
               for e, p in sorted(pts_by_epic.items(), key=lambda x: -x[1])]

    optional_cost = plan.get("optional_sprints", 0) * per_sprint * (1 + cont_pct / 100)
    per_sprint_rows = [{"name": s["name"], "stories": len(s["stories"]), "points": s["points"],
                        "cost": round(per_sprint, 2)} for s in plan["sprints"]]

    milestones = []
    if n:
        kickoff = development * 0.20
        milestones.append({"label": "Kick-off (20%)", "amount": round(kickoff, 2)})
        rest = (development - kickoff) / n
        for s in plan["sprints"]:
            milestones.append({"label": f"End of {s['name'].split(':')[0]}", "amount": round(rest, 2)})
        if maintenance:
            for y in range(1, maintenance_years + 1):
                milestones.append({"label": f"Maintenance year {y}", "amount": round(maintenance / maintenance_years, 2)})

    cur = currency_info(currency)
    return {
        "team_name": team_name, "roles": roles, "per_sprint": round(per_sprint, 2), "sprints": n,
        "weeks": plan["weeks"], "squads": squads, "sprint_days": sprint_days,
        "resourcing": round(resourcing, 2), "licences": round(licences_inr, 2),
        "contingency_pct": cont_pct, "contingency": round(contingency, 2), "development": round(development, 2),
        "maintenance_pct": maint_pct, "maintenance_years": maintenance_years, "maintenance": round(maintenance, 2),
        "subtotal": round(subtotal, 2), "tax": tax, "tax_amount": round(tax_amount, 2), "total": round(total, 2),
        "by_epic": by_epic, "per_sprint_rows": per_sprint_rows, "optional_cost": round(optional_cost, 2),
        "optional_count": len(plan.get("optional", [])), "milestones": milestones,
        "currency": cur, "missing_rates": missing,
        "infrastructure": "Provided and paid by the client (not included)",
    }
