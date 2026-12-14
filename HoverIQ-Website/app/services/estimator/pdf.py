"""Branded A4 estimate PDF built with ReportLab (pure Python, no system libraries)."""
from __future__ import annotations

from datetime import date
from pathlib import Path

from flask import current_app
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

from ...utils import inr, setting

NAVY = colors.HexColor("#0B1F3A")
ACCENT = colors.HexColor("#2F6BFF")
INK = colors.HexColor("#0E1726")
MUTED = colors.HexColor("#5A6474")
LINE = colors.HexColor("#E3E7ED")
TINT = colors.HexColor("#F3F5F8")

_FONTS_READY = False


def _fonts() -> tuple[str, str]:
    global _FONTS_READY
    if not _FONTS_READY:
        fdir = Path(current_app.root_path) / "static" / "fonts"
        try:
            pdfmetrics.registerFont(TTFont("HQ", str(fdir / "DejaVuSans.ttf")))
            pdfmetrics.registerFont(TTFont("HQ-Bold", str(fdir / "DejaVuSans-Bold.ttf")))
            _FONTS_READY = True
        except Exception:  # pragma: no cover - fonts missing
            return "Helvetica", "Helvetica-Bold"
    return "HQ", "HQ-Bold"


def _money(amount: float, cur: dict) -> str:
    if cur.get("code", "INR") == "INR":
        return "₹" + inr(amount)
    return f"{cur.get('symbol', '')}{amount / (cur.get('rate') or 1):,.0f}"


def build_pdf(est, out_path: Path) -> Path:
    regular, bold = _fonts()
    styles = {
        "h1": ParagraphStyle("h1", fontName=bold, fontSize=22, leading=28, textColor=INK, spaceAfter=6),
        "h2": ParagraphStyle("h2", fontName=bold, fontSize=14, leading=19, textColor=NAVY, spaceBefore=12, spaceAfter=6),
        "h3": ParagraphStyle("h3", fontName=bold, fontSize=11, leading=15, textColor=INK, spaceBefore=6, spaceAfter=3),
        "body": ParagraphStyle("body", fontName=regular, fontSize=9.5, leading=14, textColor=INK),
        "muted": ParagraphStyle("muted", fontName=regular, fontSize=8.5, leading=12, textColor=MUTED),
        "cell": ParagraphStyle("cell", fontName=regular, fontSize=8.5, leading=11.5, textColor=INK),
        "cellb": ParagraphStyle("cellb", fontName=bold, fontSize=8.5, leading=11.5, textColor=INK),
        "num": ParagraphStyle("num", fontName=regular, fontSize=8.5, leading=11.5, textColor=INK, alignment=TA_RIGHT),
        "numb": ParagraphStyle("numb", fontName=bold, fontSize=9, leading=12, textColor=INK, alignment=TA_RIGHT),
    }
    t = est.totals or {}
    cur = t.get("currency", {"code": "INR"})
    company = setting("company.name", "HoverIQ")
    client = est.company.name if est.company else "Prospective client"
    title = est.requirement.title if est.requirement else "Software product"

    def page_decor(canvas, doc):
        canvas.saveState()
        w, h = A4
        if doc.page == 1:
            canvas.setFillColor(NAVY)
            canvas.rect(0, h - 95 * mm, w, 95 * mm, fill=1, stroke=0)
            canvas.setFillColor(ACCENT)
            canvas.rect(0, h - 97 * mm, w, 2 * mm, fill=1, stroke=0)
            canvas.setFillColor(colors.white)
            canvas.setFont(bold, 20)
            canvas.drawString(18 * mm, h - 22 * mm, company)
            canvas.setFont(regular, 9)
            canvas.drawString(18 * mm, h - 28 * mm, "Software products and engineering services")
            canvas.setFont(regular, 10)
            canvas.drawString(18 * mm, h - 50 * mm, "INDICATIVE PROJECT ESTIMATE")
            canvas.setFont(bold, 24)
            canvas.drawString(18 * mm, h - 62 * mm, title[:48])
            canvas.setFont(regular, 11)
            canvas.drawString(18 * mm, h - 72 * mm, f"Prepared for {client}")
            canvas.setFont(regular, 9)
            canvas.drawString(18 * mm, h - 84 * mm,
                              f"{est.ref_no} v{est.version}   |   {date.today():%d %b %Y}   |   "
                              f"Valid until {est.valid_until:%d %b %Y}" if est.valid_until else est.ref_no)
        canvas.setStrokeColor(LINE)
        canvas.line(18 * mm, 15 * mm, w - 18 * mm, 15 * mm)
        canvas.setFillColor(MUTED)
        canvas.setFont(regular, 7.5)
        canvas.drawString(18 * mm, 10 * mm, "Indicative estimate, subject to discovery. Confidential.")
        canvas.drawRightString(w - 18 * mm, 10 * mm, f"{company}  |  Page {doc.page}")
        canvas.restoreState()

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(out_path), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=18 * mm, bottomMargin=22 * mm, title=f"{est.ref_no} estimate", author=company)
    S = []
    S.append(Spacer(1, 92 * mm))

    # ---- Executive summary tiles
    S.append(Paragraph("Executive summary", styles["h2"]))
    tiles = [
        [Paragraph("Total estimate", styles["muted"]), Paragraph("Timeline", styles["muted"]),
         Paragraph("Sprints", styles["muted"]), Paragraph("Estimate basis", styles["muted"])],
        [Paragraph(_money(t.get("total", 0), cur), ParagraphStyle("big", fontName=bold, fontSize=16, leading=20, textColor=INK)),
         Paragraph(f"{t.get('weeks', 0)} weeks", ParagraphStyle("big2", fontName=bold, fontSize=16, leading=20, textColor=INK)),
         Paragraph(f"{t.get('sprints', 0)} x 2 weeks", ParagraphStyle("big3", fontName=bold, fontSize=16, leading=20, textColor=INK)),
         Paragraph("Claude-assisted" if est.engine == "claude" else "Rule-based (analyst review)",
                   ParagraphStyle("big4", fontName=bold, fontSize=11, leading=15, textColor=INK))],
    ]
    tt = Table(tiles, colWidths=[43 * mm] * 4)
    tt.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), TINT), ("BOX", (0, 0), (-1, -1), 0.5, LINE),
                            ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.white),
                            ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                            ("LEFTPADDING", (0, 0), (-1, -1), 8)]))
    S.append(tt)
    S.append(Spacer(1, 6))
    n_stories = sum(len(e.get("stories", [])) for e in est.backlog.get("epics", []))
    S.append(Paragraph(
        f"The scope covers {len(est.backlog.get('epics', []))} epics and {n_stories} user stories, delivered in "
        f"{t.get('sprints', 0)} two-week sprints by a {t.get('team_name', 'delivery team').lower()} "
        f"({t.get('squads', 1)} squad{'s' if t.get('squads', 1) > 1 else ''}). Each sprint delivers at most "
        f"{est.plan.get('per_sprint_capacity', 6)} stories. Infrastructure is provided and paid for by the client.",
        styles["body"]))

    # ---- Cost breakdown
    S.append(Paragraph("Cost breakdown", styles["h2"]))
    rows = [[Paragraph("Line", styles["cellb"]), Paragraph("How it is calculated", styles["cellb"]),
             Paragraph(f"Amount ({cur.get('code', 'INR')})", styles["numb"])]]

    def add(label, how, amount, strong=False):
        st, nm = (styles["cellb"], styles["numb"]) if strong else (styles["cell"], styles["num"])
        rows.append([Paragraph(label, st), Paragraph(how, styles["cell"]),
                     Paragraph(_money(amount, cur) if amount is not None else "Excluded", nm)])

    add("Resourcing", f"{t.get('sprints')} sprints x {_money(t.get('per_sprint', 0), cur)} per sprint", t.get("resourcing", 0))
    if t.get("licences"):
        add("Third-party licences", "Supplied by HoverIQ", t.get("licences"))
    add("Contingency", f"{t.get('contingency_pct'):g}% of resourcing", t.get("contingency", 0))
    add("Software development cost", "", t.get("development", 0), True)
    if t.get("maintenance_years"):
        add("Software maintenance", f"{t.get('maintenance_pct'):g}% of development x {t.get('maintenance_years')} year(s)",
            t.get("maintenance", 0))
    add("Subtotal before tax", "", t.get("subtotal", 0), True)
    tax = t.get("tax", {})
    add(tax.get("name", "Tax"), f"{tax.get('rate_pct', 0):g}% of subtotal", t.get("tax_amount", 0))
    add("Total estimate", "", t.get("total", 0), True)
    add("Infrastructure", "Provided and paid by the client", None)
    ct = Table(rows, colWidths=[52 * mm, 78 * mm, 44 * mm], repeatRows=1)
    ct.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE), ("BACKGROUND", (0, 0), (-1, 0), TINT),
                            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 4),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                            ("BACKGROUND", (0, len(rows) - 2), (-1, len(rows) - 2), colors.HexColor("#EAF0FF"))]))
    S.append(ct)
    if t.get("optional_count"):
        S.append(Spacer(1, 4))
        S.append(Paragraph(f"Optional (Could-have) items: {t['optional_count']} stories, about "
                           f"{_money(t.get('optional_cost', 0), cur)} before tax, not included in the total.", styles["muted"]))

    # ---- Team
    team_head = Paragraph("Team per sprint", styles["h2"])
    trows = [[Paragraph(h, styles["cellb"]) for h in ("Role", "Allocation (FTE)", "Day rate", "Per sprint")]]
    for r in t.get("roles", []):
        trows.append([Paragraph(r["role"], styles["cell"]), Paragraph(f"{r['fte']:g}", styles["num"]),
                      Paragraph(_money(r["day_rate"], cur), styles["num"]), Paragraph(_money(r["per_sprint"], cur), styles["num"])])
    tr = Table(trows, colWidths=[64 * mm, 34 * mm, 36 * mm, 40 * mm])
    tr.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE), ("BACKGROUND", (0, 0), (-1, 0), TINT)]))
    S.append(KeepTogether([team_head, tr]))

    # ---- Delivery plan
    S.append(PageBreak())
    S.append(Paragraph("Delivery plan", styles["h2"]))
    prow = [[Paragraph(h, styles["cellb"]) for h in ("Sprint", "Weeks", "Stories", "Points", "Highlights")]]
    week = 1
    for s in est.plan.get("sprints", []):
        hl = "; ".join(x["title"] for x in s["stories"][:3]) + ("..." if len(s["stories"]) > 3 else "")
        prow.append([Paragraph(s["name"], styles["cell"]), Paragraph(f"{week}-{week + 1}", styles["cell"]),
                     Paragraph(str(len(s["stories"])), styles["num"]), Paragraph(str(s["points"]), styles["num"]),
                     Paragraph(hl or "-", styles["cell"])])
        week += 2
    pt = Table(prow, colWidths=[42 * mm, 16 * mm, 16 * mm, 14 * mm, 86 * mm], repeatRows=1)
    pt.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE), ("BACKGROUND", (0, 0), (-1, 0), TINT),
                            ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    S.append(pt)

    if t.get("milestones"):
        S.append(Paragraph("Suggested payment milestones", styles["h3"]))
        mrows = [[Paragraph(m["label"], styles["cell"]), Paragraph(_money(m["amount"], cur), styles["num"])]
                 for m in t["milestones"]]
        mt = Table(mrows, colWidths=[120 * mm, 54 * mm])
        mt.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.3, LINE)]))
        S.append(mt)
        S.append(Paragraph("Amounts before tax.", styles["muted"]))

    # ---- Scope
    S.append(PageBreak())
    S.append(Paragraph("Scope: epics and user stories", styles["h2"]))
    for e in est.backlog.get("epics", []):
        block = [Paragraph(f"{e['title']} <font color='#5A6474' size='8'>({e.get('priority', 'Must')})</font>", styles["h3"])]
        srows = []
        for st in e.get("stories", []):
            ac = "".join(f"<br/>- {a}" for a in st.get("acceptance", [])[:4])
            srows.append([Paragraph(f"<b>{st['title']}</b><br/><font color='#5A6474'>{st.get('story', '')}</font>"
                                    f"<font size='7.5' color='#5A6474'>{ac}</font>", styles["cell"]),
                          Paragraph(st.get("priority", "Must"), styles["cell"]),
                          Paragraph(f"{st['points']} pts", styles["num"])])
        if srows:
            stbl = Table(srows, colWidths=[138 * mm, 18 * mm, 18 * mm])
            stbl.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.3, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
            block.append(stbl)
        S.append(KeepTogether(block[:2]) if len(srows) < 6 else block[0])
        if len(srows) >= 6:
            S.append(block[1])

    # ---- Assumptions
    S.append(Paragraph("Assumptions, exclusions and open questions", styles["h2"]))
    items = ["Infrastructure (cloud hosting, environments, domains, third-party subscriptions, app-store accounts) "
             "is provided and paid for by the client."]
    items += [f"Client to provide: {x}" for x in est.backlog.get("infrastructure", [])]
    items += est.backlog.get("risks", [])
    items += [f"Question: {q}" for q in est.backlog.get("questions", [])]
    items += [f"Tax basis: {tax.get('name', '')}. {tax.get('note', '')}",
              f"This estimate is valid until {est.valid_until:%d %b %Y}." if est.valid_until else "",
              "Final scope, timeline and price are confirmed after a discovery workshop."]
    for it in [i for i in items if i]:
        S.append(Paragraph(f"&bull; {it}", styles["body"]))
    S.append(Spacer(1, 10))
    S.append(Paragraph(f"Next step: reply to {setting('company.email')} or use 'Request formal proposal' in your client portal.",
                       styles["muted"]))

    doc.build(S, onFirstPage=page_decor, onLaterPages=page_decor)
    return out_path
