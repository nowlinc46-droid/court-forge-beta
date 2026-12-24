"""Tier 1 Services Router — Integration Law: every service reads SQLite and writes a verified document/record back.

Provides:
- RFC 5545 .ics calendar export of all computed Texas deadlines & settings
- Deterministic Door B (Appeal / Trial De Novo bond) & Door C (Writ of Execution 30-day eligibility) calculators
- Paid Binder preview + transparent price-shown-first gate (bypassable locally with CF2_PAYWALL_MODE=off)
- 2-step PENDING Confirmation parser/commit for Trial Setting / Scheduling Order PDFs (zero silent writes)
- ServiceOrder audit log
"""
from __future__ import annotations

import os
import re
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import fitz

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.services.case_truth import roll_non_court_day
from cf2 import binder_compiler, clocks, deadline_alerts, deadlines, departure_packet, mail_fulfillment, routes_billing
from cf2.db import API_ROOT, get_db
from cf2.models import Case, Clock, DeadlineOverride, Exhibit, Fact, Filing, Party, ServiceOrder, TrafficEvent, User, WhopEntitlement

router = APIRouter(prefix="/api/v2/cases/{case_id}")
beta_router = APIRouter(prefix="/api/v2")
MAX_UPLOAD = 25 * 1024 * 1024

_MONTHS = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3,
    "april": 4, "apr": 4, "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7,
    "august": 8, "aug": 8, "september": 9, "sep": 9, "sept": 9,
    "october": 10, "oct": 10, "november": 11, "nov": 11, "december": 12, "dec": 12,
}
_DATE_PATTERNS = [
    re.compile(r"\b(20\d{2})-(\d{2})-(\d{2})\b"),
    re.compile(r"\b(\d{1,2})/(\d{1,2})/(20\d{2})\b"),
    re.compile(
        r"\b(January|February|March|April|May|June|July|August|September|October|November|December|"
        r"Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\.?\s+(\d{1,2}),?\s+(20\d{2})\b",
        re.I,
    ),
]


def _vault_dir() -> Path:
    return Path(os.environ.get("CF2_VAULT_DIR") or (API_ROOT / "data" / "vault"))


def _case(db: Session, case_id: str) -> Case:
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(404, "Case not found")
    return case


def _ics_escape(txt: str) -> str:
    return (txt or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _extract_date_from_line(line: str) -> date | None:
    m1 = _DATE_PATTERNS[0].search(line)
    if m1:
        try:
            return date(int(m1.group(1)), int(m1.group(2)), int(m1.group(3)))
        except ValueError:
            pass
    m2 = _DATE_PATTERNS[1].search(line)
    if m2:
        try:
            return date(int(m2.group(3)), int(m2.group(1)), int(m2.group(2)))
        except ValueError:
            pass
    m3 = _DATE_PATTERNS[2].search(line)
    if m3:
        mon = _MONTHS.get(m3.group(1).lower())
        if mon:
            try:
                return date(int(m3.group(3)), mon, int(m3.group(2)))
            except ValueError:
                pass
    return None


@router.get("/calendar.ics")
def export_calendar_ics(case_id: str, db: Session = Depends(get_db)):
    """Export all computed Texas deadlines, court overrides, and trial settings as an RFC 5545 .ics calendar."""
    case = _case(db, case_id)
    clock_rows = list(db.scalars(select(Clock).where(Clock.case_id == case.id)).all())
    overrides = list(db.scalars(select(DeadlineOverride).where(DeadlineOverride.case_id == case.id)).all())
    bw = dict(case.back_wing_dates or {})

    events: list[tuple[str, str, date, str]] = []
    seen: set[tuple[str, str]] = set()
    for clk in clock_rows:
        if not clk.due_date:
            continue
        key = (clk.kind or clk.label, clk.due_date.isoformat())
        if key in seen:
            continue
        seen.add(key)
        desc = f"{clk.basis or ''} ({clk.rule_cite or 'Texas Rules'}) {clk.roll_note or ''}".strip()
        events.append((f"clk-{clk.id}", clk.label or clk.kind, clk.due_date, desc))

    for ov in overrides:
        key = (ov.kind or ov.label, ov.due_date.isoformat())
        if key in seen:
            continue
        seen.add(key)
        events.append((f"ov-{ov.id}", ov.label or ov.kind, ov.due_date, f"{ov.rule_cite} — {ov.note}".strip(" —")))

    bw_labels = [
        ("trial_on", "Trial Date (Court Setting)", "Court Trial Setting / Docket Call"),
        ("msj_hearing_on", "Summary Judgment Hearing", "TRCP 166a / TRCP 503.2"),
        ("judgment_on", "Final Judgment Signed", "Post-Judgment Clock Anchor"),
    ]
    for field, lbl, desc in bw_labels:
        raw = bw.get(field)
        if not raw:
            continue
        try:
            d_val = date.fromisoformat(str(raw))
        except ValueError:
            continue
        key = (field, d_val.isoformat())
        if key not in seen:
            seen.add(key)
            events.append((f"bw-{field}-{case.id[:8]}", lbl, d_val, desc))

    muni = dict((case.m6_state or {}).get("municipal_meta") or {})
    app_raw = str(muni.get("appearance_date") or "")[:10]
    if app_raw:
        try:
            app_dt = date.fromisoformat(app_raw)
            status = ((muni.get("pending_fields") or {}).get("appearance_date") or {}).get("status")
            suffix = "" if status == "accepted" else " (PENDING — confirm against your ticket)"
            if ("municipal_appearance", app_dt.isoformat()) not in seen:
                seen.add(("municipal_appearance", app_dt.isoformat()))
                events.append((f"muni-app-{case.id[:8]}", f"Ticket Appearance Deadline{suffix}", app_dt,
                               "Appearance date printed on / derived from your citation (Tex. Code Crim. Proc. art. 27.14)"))
        except ValueError:
            pass

    if (case.track or "").lower() == "eviction":
        from cf2.cartridges import tx_eviction

        ev_meta = dict((case.m6_state or {}).get("eviction") or {})
        for ec in tx_eviction.compute_eviction_clocks(ev_meta):
            raw_d = str(ec.get("due_date") or "")[:10]
            try:
                d_val = date.fromisoformat(raw_d)
            except ValueError:
                continue
            key = (str(ec.get("kind") or ec.get("label")), d_val.isoformat())
            if key in seen:
                continue
            seen.add(key)
            desc = f"{ec.get('basis') or ''} ({ec.get('rule_cite') or 'TRCP 510'}) {ec.get('roll_note') or ''}".strip()
            events.append((f"ev-{ec.get('kind')}-{case.id[:8]}", str(ec.get("label") or ec.get("kind")), d_val, desc))
    elif (case.track or "").lower() == "family":
        from cf2.cartridges import tx_family
        from cf2.models import ServiceEvent

        filings = list(db.scalars(select(Filing).where(Filing.case_id == case.id)).all())
        svc_events = list(db.scalars(select(ServiceEvent).where(ServiceEvent.case_id == case.id)).all())
        for fc in tx_family.compute_family_clocks(case, filings, svc_events):
            raw_d = str(fc.get("due_date") or "")[:10]
            try:
                d_val = date.fromisoformat(raw_d)
            except ValueError:
                continue
            key = (str(fc.get("kind") or fc.get("label")), d_val.isoformat())
            if key in seen:
                continue
            seen.add(key)
            desc = f"{fc.get('basis') or ''} ({fc.get('rule_cite') or 'Tex. Fam. Code'})".strip()
            events.append((f"fam-{fc.get('kind')}-{case.id[:8]}", str(fc.get("label") or fc.get("kind")), d_val, desc))

    now_stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//CourtForge TX//Texas Pro Se Deadlines//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{_ics_escape(f'CourtForge TX ({case.cause_number or case.county or case.id[:8]})')}",
    ]
    for uid, summary, dt, desc in events:
        dt_start = dt.strftime("%Y%m%d")
        dt_end = (dt + timedelta(days=1)).strftime("%Y%m%d")
        lines.extend([
            "BEGIN:VEVENT",
            f"UID:{uid}@courtforge.tx",
            f"DTSTAMP:{now_stamp}",
            f"DTSTART;VALUE=DATE:{dt_start}",
            f"DTEND;VALUE=DATE:{dt_end}",
            f"SUMMARY:{_ics_escape(summary)}",
            f"DESCRIPTION:{_ics_escape(desc)}",
            "BEGIN:VALARM",
            "ACTION:DISPLAY",
            "TRIGGER:-P3D",
            f"DESCRIPTION:3-day Texas court deadline reminder: {_ics_escape(summary)}",
            "END:VALARM",
            "END:VEVENT",
        ])
    lines.append("END:VCALENDAR")
    ics_body = "\r\n".join(lines) + "\r\n"
    fname = f"CourtForge_TX_Deadlines_{case.cause_number or case.id[:8]}.ics"
    return Response(
        content=ics_body.encode("utf-8"),
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@router.get("/services/exit-doors")
def get_exit_door_calculators(case_id: str, db: Session = Depends(get_db)):
    """Deterministic Texas Door B (Appeal / Trial De Novo Bond) & Door C (Writ of Execution) calculators."""
    case = _case(db, case_id)
    tier = (case.court_tier or "county").lower()
    is_jp = tier == "jp"
    role = (case.role or "plaintiff").lower()
    st = dict(case.m6_state or {})
    bw = dict(case.back_wing_dates or {})
    ledger = deadlines.compute_money_ledger(db, case.id)

    judg_amt = st.get("judgment_amount")
    if judg_amt is None:
        judg_amt = float(ledger.get("claimed_total") or 0.0)
    else:
        judg_amt = float(judg_amt)

    judg_on: date | None = None
    if bw.get("judgment_on"):
        try:
            judg_on = date.fromisoformat(str(bw["judgment_on"]))
        except ValueError:
            judg_on = None

    today = clocks.today_tx()

    # Door B: Appeal / Trial De Novo
    if is_jp:
        appeal_days = 21
        appeal_rule = "TRCP 506.1(a)–(b)"
        plaintiff_bond = 500.0
        defendant_bond = round(max(500.0, judg_amt * 2.0), 2)
        bond_amount = plaintiff_bond if role == "plaintiff" else defendant_bond
        bond_formula = (
            "Plaintiff appealing JP judgment: $500.00 bond (TRCP 506.1(b))."
            if role == "plaintiff"
            else f"Defendant appealing JP judgment: 2× judgment (${judg_amt:,.2f} × 2 = ${defendant_bond:,.2f}, minimum $500 under TRCP 506.1(b))."
        )
    else:
        appeal_days = 30
        appeal_rule = "TRAP 26.1 & CPRC § 52.006"
        bond_amount = round(judg_amt, 2)
        bond_formula = (
            f"County/District supersedeas security generally equals compensatory damages (${judg_amt:,.2f}) + estimated interest + costs (CPRC § 52.006); "
            "Notice of Appeal due 30 days after judgment (90 days if timely Motion for New Trial filed)."
        )

    appeal_due = None
    appeal_roll = ""
    if judg_on:
        due_d, _, r_note = roll_non_court_day(judg_on + timedelta(days=appeal_days))
        appeal_due = due_d.isoformat()
        appeal_roll = r_note.strip()

    # Door C: Judgment Enforcement (Abstract of Judgment + Writ of Execution)
    writ_eligible_on = None
    writ_eligible_now = False
    if judg_on:
        w_due, _, _ = roll_non_court_day(judg_on + timedelta(days=30))
        writ_eligible_on = w_due.isoformat()
        writ_eligible_now = today >= w_due

    return {
        "court_tier": tier,
        "is_jp": is_jp,
        "judgment_amount": round(judg_amt, 2),
        "judgment_on": judg_on.isoformat() if judg_on else None,
        "door_b_appeal": {
            "rule": appeal_rule,
            "deadline_days": appeal_days,
            "due_date": appeal_due,
            "roll_note": appeal_roll,
            "bond_amount": bond_amount,
            "bond_formula": bond_formula,
            "indigent_option": "Statement of Inability to Afford Costs (TRCP 145 / 506.1(d)) may be filed in place of bond.",
        },
        "door_c_enforcement": {
            "abstract_rule": "Tex. Prop. Code § 52.001 — Abstract of Judgment may be requested once Final Judgment is signed.",
            "abstract_ready": bool(judg_on),
            "writ_rule": "TRCP 627 — Writ of Execution issues 30 days after Final Judgment is signed.",
            "writ_eligible_on": writ_eligible_on,
            "writ_eligible_now": writ_eligible_now,
        },
    }


@router.get("/mediation/worksheet.pdf")
def download_mediation_worksheet_pdf(case_id: str, db: Session = Depends(get_db)):
    """Generate a printable Confidential Civil Mediation Position & TRCP 11 Worksheet PDF (CPRC Ch. 154 / TRE 408)."""
    import fitz
    from fastapi.responses import Response

    case = _case(db, case_id)
    parties = list(db.scalars(select(Party).where(Party.case_id == case.id, Party.confirmed.is_(True))).all())
    facts = list(db.scalars(select(Fact).where(Fact.case_id == case.id, Fact.confirmed.is_(True))).all())
    exhibits = list(db.scalars(select(Exhibit).where(Exhibit.case_id == case.id)).all())
    ledger = deadlines.compute_money_ledger(db, case.id)

    p_names = [p.name for p in parties if p.side == "plaintiff" and p.name]
    d_names = [p.name for p in parties if p.side == "defendant" and p.name]
    caption = f"{' & '.join(p_names)} v. {' & '.join(d_names)}" if p_names and d_names else "Texas Civil Case"
    claimed = float(ledger.get("claimed_total") or 0.0)
    offers = float(ledger.get("offer_total_excluded") or 0.0)

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    y = 48

    # Confidential TRE 408 Banner
    page.draw_rect(fitz.Rect(46, y - 14, 566, y + 24), color=(0.12, 0.23, 0.37), fill=(0.12, 0.23, 0.37))
    page.insert_text((56, y + 3), "CONFIDENTIAL MEDIATION WORKSHEET — TRE 408 SETTLEMENT PRIVILEGE", fontsize=10.5, fontname="hebo", color=(0.95, 0.76, 0.31))
    page.insert_text((56, y + 17), "DO NOT FILE THIS PRIVATE WORKSHEET WITH THE CLERK · Tex. Civ. Prac. & Rem. Code Ch. 154", fontsize=8, fontname="helv", color=(0.9, 0.94, 0.98))
    y += 42

    page.insert_text((48, y), f"Case: {caption}", fontsize=11, fontname="hebo")
    y += 16
    page.insert_text((48, y), f"County / Tier: {case.county or 'Texas'} · {(case.court_tier or 'Civil').upper()}   |   Cause No.: {case.cause_number or 'Pending'}", fontsize=9.5, fontname="helv")
    y += 16
    page.insert_text((48, y), f"Confirmed Claimed Ledger: ${claimed:,.2f}   |   Prior Settlement Offers (Excluded under TRE 408): ${offers:,.2f}", fontsize=9.5, fontname="hebo")
    y += 24

    # Section 1: Key Confirmed Facts & Exhibits for Caucus
    page.insert_text((48, y), "1. CONFIRMED FACTS & EXHIBITS FOR MEDIATOR CAUCUS", fontsize=10, fontname="hebo", color=(0.12, 0.23, 0.37))
    y += 15
    if facts:
        for idx, f in enumerate(facts[:6], start=1):
            dt = f.occurred_on.isoformat() if f.occurred_on else "Undated"
            snippet = (f.text or "").replace("\n", " ")[:78]
            page.insert_text((54, y), f"{idx}. [{dt}] {snippet}", fontsize=8.8, fontname="helv")
            y += 13
    else:
        page.insert_text((54, y), "• No confirmed timeline facts yet — accept facts on your Civil Prep Desk first.", fontsize=8.8, fontname="helv")
        y += 14
    page.insert_text((54, y + 2), f"Exhibits in Vault ready to show mediator: {len(exhibits)} item(s)", fontsize=8.8, fontname="hebo")
    y += 24

    # Section 2: User-Authored Private Negotiation Anchors (Blank Worksheet Lines)
    page.insert_text((48, y), "2. YOUR PRIVATE NEGOTIATION NUMBERS (FILL IN BY HAND — KEEP CONFIDENTIAL)", fontsize=10, fontname="hebo", color=(0.12, 0.23, 0.37))
    y += 18
    for row_lbl in (
        "Opening Offer / Demand:  $______________________   Target Resolution:  $______________________",
        "Walk-Away Anchor (BATNA if no deal at mediation):  $______________________",
        "Non-Money Terms (payment deadline, mutual release, credit deletion, item return):",
        "__________________________________________________________________________________________",
    ):
        page.insert_text((54, y), row_lbl, fontsize=9, fontname="helv")
        y += 20

    y += 6
    # Section 3: TRCP 11 Enforceable Settlement Checklist
    page.insert_text((48, y), "3. TEXAS RULE 11 (TRCP 11) ENFORCEABLE SETTLEMENT CHECKLIST", fontsize=10, fontname="hebo", color=(0.12, 0.23, 0.37))
    y += 16
    for chk in (
        "[  ] Written down in full before leaving mediation (oral side-deals are not enforceable under TRCP 11).",
        "[  ] Exact dollar amount, payment due date(s), and payment method stated clearly.",
        "[  ] States whether dismissal/nonsuit (TRCP 162) is WITH prejudice AFTER cleared payment.",
        "[  ] Signed & dated by ALL parties (or their attorneys of record).",
        "[  ] Signed Rule 11 Agreement filed with the Court Clerk (or read into the open court record).",
    ):
        page.insert_text((54, y), chk, fontsize=8.8, fontname="helv")
        y += 15

    page.insert_text(
        (48, 756),
        "Clerical self-help worksheet only (Tex. Gov't Code § 81.101(c)) — not legal advice or a substitute for an attorney.",
        fontsize=7.8,
        fontname="helv",
        color=(0.42, 0.46, 0.52),
    )
    pdf_bytes = doc.tobytes()
    doc.close()
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="CourtForge_TX_Mediation_Worksheet_{case.id[:8]}.pdf"'},
    )


@router.get("/binder/preview")
def get_binder_preview(case_id: str, db: Session = Depends(get_db)):
    """Transparent price-shown-first preview for the Interactive Case Binder artifact."""
    case = _case(db, case_id)
    parties = list(db.scalars(select(Party).where(Party.case_id == case.id, Party.confirmed.is_(True))).all())
    facts = list(db.scalars(select(Fact).where(Fact.case_id == case.id, Fact.confirmed.is_(True))).all())
    exhibits = list(db.scalars(select(Exhibit).where(Exhibit.case_id == case.id)).all())
    ledger = deadlines.compute_money_ledger(db, case.id)

    paywall_mode = (os.getenv("CF2_PAYWALL_MODE") or "beta_earned").strip().lower()
    unlocked = routes_billing.is_binder_unlocked(db, case.id)
    earned_info = routes_billing.check_pipeline_earned(db, case)
    cents = routes_billing.binder_price_cents()
    checkout_url = ""
    if paywall_mode == "whop":
        from cf2.cartridges import tx_municipal
        trk_low = (case.track or "civil").lower()
        if trk_low == "family":
            checkout_url = (
                os.getenv("CF2_WHOP_FAMILY_URL")
                or "https://whop.com/courtforge-pro-se-courthouse/texas-family-custody-suite"
            ).strip()
        elif trk_low == "eviction":
            checkout_url = (
                os.getenv("CF2_WHOP_EVICTION_URL")
                or "https://whop.com/courtforge-pro-se-courthouse/texas-housing-evictions-pass-trcp-510/"
            ).strip()
        else:
            checkout_url = (os.getenv("CF2_WHOP_CIVIL_URL") or tx_municipal.WHOP_CIVIL_SUITE_URL).strip()

    p_names = [p.name for p in parties if p.side == "plaintiff" and p.name]
    d_names = [p.name for p in parties if p.side == "defendant" and p.name]
    caption = f"{' & '.join(p_names)} v. {' & '.join(d_names)}" if p_names and d_names else "Texas Civil Case Record"

    return {
        "caption": caption,
        "cause_number": case.cause_number or "Pending",
        "claimed_total": float(ledger.get("claimed_total") or 0.0),
        "offer_total_excluded": float(ledger.get("offer_total_excluded") or 0.0),
        "accepted_facts": len(facts),
        "exhibits_count": len(exhibits),
        "estimated_pages": 9,
        "price_cents": cents,
        "price_display": routes_billing.binder_price_display(),
        "paywall_mode": paywall_mode,
        "unlocked": unlocked,
        "checkout_url": checkout_url,
        "pipeline_earned": earned_info["earned"],
        "pipeline_missing": earned_info["missing"],
        "download_url": f"/api/v2/cases/{case.id}/binder.pdf",
    }


@router.post("/services/trial-setting/parse")
async def parse_trial_setting_pdf(
    case_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Step 1 (PENDING Rule): Parse a dropped Trial Setting / Scheduling Order PDF WITHOUT mutating Case/Clock yet."""
    case = _case(db, case_id)
    data = await file.read()
    if not data:
        raise HTTPException(422, "That file is empty.")
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "File is larger than 25 MB.")

    from cf2 import vault_storage

    name = re.sub(r"[^A-Za-z0-9._ -]", "_", file.filename or "trial_setting.pdf")[:120]
    key = f"pending_ts_{uuid.uuid4().hex[:8]}_{name}"
    vault_storage.put_bytes(f"{case.id}/{key}", data, content_type=file.content_type or "application/octet-stream")

    pages_lines: list[list[str]] = []
    if name.lower().endswith(".pdf") or data.startswith(b"%PDF"):
        import fitz

        with fitz.open(stream=data, filetype="pdf") as pdf:
            for page in pdf:
                pages_lines.append([ln.strip() for ln in (page.get_text("text") or "").splitlines() if ln.strip()])
    else:
        txt = data.decode("utf-8", errors="ignore")
        pages_lines.append([ln.strip() for ln in txt.splitlines() if ln.strip()])

    pending_fields: list[dict] = []
    seen_fields: set[str] = set()
    for p_idx, lines in enumerate(pages_lines, start=1):
        for l_idx, ln in enumerate(lines, start=1):
            low = ln.lower()
            dt = _extract_date_from_line(ln)
            if not dt:
                continue
            field_id = ""
            label = ""
            if any(k in low for k in ("trial", "jury trial", "bench trial", "docket call")):
                field_id, label = "trial_on", "Trial Date / Docket Call"
            elif any(k in low for k in ("mediation", "adr deadline")):
                field_id, label = "mediation_due", "Court-Ordered Mediation Deadline"
            elif any(k in low for k in ("pretrial", "pre-trial", "exchange")):
                field_id, label = "pretrial_due", "Pretrial Conference / Exchange Deadline"
            elif any(k in low for k in ("discovery", "close of discovery")):
                field_id, label = "discovery_due", "Discovery Cutoff Date"
            if field_id and field_id not in seen_fields:
                seen_fields.add(field_id)
                pending_fields.append({
                    "field": field_id,
                    "label": label,
                    "value": dt.isoformat(),
                    "page": p_idx,
                    "line": l_idx,
                    "excerpt": ln[:180],
                })

    order = ServiceOrder(
        case_id=case.id,
        service_kind="trial_setting_parse",
        station_id="S13",
        status="pending",
        provider="local_parser",
        artifact_key=f"{case.id}/{key}",
        payload={"filename": name, "pending_fields": pending_fields},
    )
    db.add(order)
    db.commit()
    return {
        "order_id": order.id,
        "status": "pending",
        "filename": name,
        "pending_fields": pending_fields,
        "notice": (
            f"Found {len(pending_fields)} date(s) — tap ✓ Accept on each date you want written to your record."
            if pending_fields
            else "PDF stored as pending — no dates auto-detected; tap your trial date manually or confirm to file the notice."
        ),
    }


class CommitFieldIn(BaseModel):
    field: str
    value: str


class TrialSettingCommitIn(BaseModel):
    order_id: str
    accepted_fields: list[CommitFieldIn] = []


@router.post("/services/trial-setting/commit")
def commit_trial_setting_parse(
    case_id: str,
    body: TrialSettingCommitIn,
    db: Session = Depends(get_db),
):
    """Step 2 (PENDING Rule): Write ONLY user-accepted fields from a pending Trial Setting parse into SQLite."""
    case = _case(db, case_id)
    order = db.get(ServiceOrder, body.order_id)
    if not order or order.case_id != case.id or order.service_kind != "trial_setting_parse":
        raise HTTPException(404, "Pending Trial Setting order not found.")

    bw = dict(case.back_wing_dates or {})
    written: list[str] = []
    trial_date_val: date | None = None

    for item in body.accepted_fields:
        try:
            dt = date.fromisoformat(item.value.strip())
        except ValueError:
            continue
        if item.field == "trial_on":
            bw["trial_on"] = dt.isoformat()
            trial_date_val = dt
            written.append(f"Trial Date ({dt.isoformat()})")
        elif item.field in ("mediation_due", "pretrial_due", "discovery_due"):
            label_map = {
                "mediation_due": "Court-Ordered Mediation Deadline",
                "pretrial_due": "Pretrial Conference / Exchange Deadline",
                "discovery_due": "Discovery Cutoff Date",
            }
            db.add(
                DeadlineOverride(
                    case_id=case.id,
                    kind=item.field,
                    label=label_map[item.field],
                    due_date=dt,
                    rule_cite="Court Scheduling Order",
                    note=f"Confirmed from {(order.payload or {}).get('filename', 'Trial Setting Order')}",
                )
            )
            written.append(f"{label_map[item.field]} ({dt.isoformat()})")

    case.back_wing_dates = bw

    # Record the official Trial Setting Filing in S13
    fname = (order.payload or {}).get("filename", "trial_setting.pdf")
    existing = db.scalars(
        select(Filing).where(Filing.case_id == case.id, Filing.station_id == "S13", Filing.doc_type == "trial_setting")
    ).first()
    if existing:
        existing.status = "filed"
        existing.file_stamp_date = trial_date_val or clocks.today_tx()
        existing.receipt_key = order.artifact_key
        existing.content = {"filename": fname, "doc_date": (trial_date_val or clocks.today_tx()).isoformat()}
    else:
        db.add(
            Filing(
                case_id=case.id,
                station_id="S13",
                filed_by="mine",
                doc_type="trial_setting",
                status="filed",
                file_stamp_date=trial_date_val or clocks.today_tx(),
                receipt_key=order.artifact_key,
                content={"filename": fname, "doc_date": (trial_date_val or clocks.today_tx()).isoformat()},
            )
        )

    order.status = "completed"
    order.completed_at = datetime.utcnow()
    db.commit()
    return {
        "order_id": order.id,
        "status": "completed",
        "written": written,
        "notice": (
            f"✓ Confirmed & written to record: {', '.join(written)}."
            if written
            else "✓ Trial Setting notice filed in your record (no dates modified)."
        ),
    }


_CAUSE_RE = re.compile(
    r"(?:cause|case)\s*(?:no\.?|number|#)\s*[:.]?\s*([A-Z0-9]{1,6}[-/][A-Z0-9\-/]{3,24})",
    re.I,
)
_COUNTY_RE = re.compile(r"\b([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)?)\s+County\b")
_VERSUS_RE = re.compile(r"([A-Z][A-Za-z0-9.,'&\-\s]{2,60}?)\s+v(?:s)?\.?\s+([A-Z][A-Za-z0-9.,'&\-\s]{2,60}?)(?=[,\n;]|$)")


@router.post("/services/served-petition/parse")
async def parse_served_petition_pdf(
    case_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Step 1 (PENDING Rule — Defendant Track): Parse a dropped Served Petition/Citation WITHOUT mutating Case/Party/Clock yet."""
    case = _case(db, case_id)
    data = await file.read()
    if not data:
        raise HTTPException(422, "That file is empty.")
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "File is larger than 25 MB.")

    from cf2 import vault_storage

    name = re.sub(r"[^A-Za-z0-9._ -]", "_", file.filename or "served_petition.pdf")[:120]
    key = f"pending_served_{uuid.uuid4().hex[:8]}_{name}"
    vault_storage.put_bytes(f"{case.id}/{key}", data, content_type=file.content_type or "application/octet-stream")

    pages_lines: list[list[str]] = []
    if name.lower().endswith(".pdf") or data.startswith(b"%PDF"):
        import fitz

        with fitz.open(stream=data, filetype="pdf") as pdf:
            for page in pdf:
                pages_lines.append([ln.strip() for ln in (page.get_text("text") or "").splitlines() if ln.strip()])
    else:
        txt = data.decode("utf-8", errors="ignore")
        pages_lines.append([ln.strip() for ln in txt.splitlines() if ln.strip()])

    pending_fields: list[dict] = []
    seen: set[str] = set()

    def _add(field: str, label: str, val: str, p_idx: int, l_idx: int, excerpt: str) -> None:
        if field in seen or not val.strip():
            return
        seen.add(field)
        pending_fields.append({
            "field": field,
            "label": label,
            "value": val.strip()[:160],
            "page": p_idx,
            "line": l_idx,
            "excerpt": excerpt[:180],
        })

    for p_idx, lines in enumerate(pages_lines, start=1):
        for l_idx, ln in enumerate(lines, start=1):
            low = ln.lower()
            cm = _CAUSE_RE.search(ln)
            if cm:
                _add("cause_number", "Cause Number", cm.group(1).upper(), p_idx, l_idx, ln)
            if "court_tier" not in seen:
                if any(k in low for k in ("justice court", "justice of the peace", "jp court", "small claims", "precinct")):
                    _add("court_tier", "Court Tier", "jp", p_idx, l_idx, ln)
                    _add("court_name", "Court Name", ln, p_idx, l_idx, ln)
                elif any(k in low for k in ("district court", "judicial district")):
                    _add("court_tier", "Court Tier", "district", p_idx, l_idx, ln)
                    _add("court_name", "Court Name", ln, p_idx, l_idx, ln)
                elif any(k in low for k in ("county court at law", "county civil court")):
                    _add("court_tier", "Court Tier", "county", p_idx, l_idx, ln)
                    _add("court_name", "Court Name", ln, p_idx, l_idx, ln)
            cty = _COUNTY_RE.search(ln)
            if cty:
                _add("county", "Texas County", cty.group(1), p_idx, l_idx, ln)
            vs = _VERSUS_RE.search(ln)
            if vs:
                _add("plaintiff_name", "Opposing Plaintiff", vs.group(1).strip(" ,.;"), p_idx, l_idx, ln)
            if any(k in low for k in ("served", "citation", "delivered")):
                dt = _extract_date_from_line(ln)
                if dt and dt <= clocks.today_tx():
                    _add("served_on", "Date Served", dt.isoformat(), p_idx, l_idx, ln)

    order = ServiceOrder(
        case_id=case.id,
        service_kind="served_petition_parse",
        station_id="S02",
        status="pending",
        provider="local_parser",
        artifact_key=f"{case.id}/{key}",
        payload={"filename": name, "pending_fields": pending_fields},
    )
    db.add(order)
    db.commit()
    return {
        "order_id": order.id,
        "status": "pending",
        "filename": name,
        "pending_fields": pending_fields,
        "notice": (
            f"Extracted {len(pending_fields)} field(s) from served papers — tap ✓ Accept on each field before writing to your record."
            if pending_fields
            else "Served papers stored as pending — confirm to file them into your Evidence Vault."
        ),
    }


@router.get("/services/served-petition/pending")
def get_pending_served_petition(case_id: str, db: Session = Depends(get_db)):
    """Rehydrate the latest unconfirmed PENDING served-petition parse so reopening Intake never loses it."""
    case = _case(db, case_id)
    orders = list(
        db.scalars(
            select(ServiceOrder)
            .where(
                ServiceOrder.case_id == case.id,
                ServiceOrder.service_kind == "served_petition_parse",
                ServiceOrder.status == "pending",
            )
            .order_by(ServiceOrder.created_at.desc())
        ).all()
    )
    if not orders:
        return {"pending": None}
    order = orders[0]
    payload = dict(order.payload or {})
    pending_fields = list(payload.get("pending_fields") or [])
    return {
        "pending": {
            "order_id": order.id,
            "status": "pending",
            "filename": payload.get("filename") or "served_petition.pdf",
            "pending_fields": pending_fields,
            "notice": (
                f"Pending review restored: {len(pending_fields)} field(s) awaiting your explicit ✓ Accept."
                if pending_fields
                else "Served papers stored as pending — confirm to file them into your Evidence Vault."
            ),
        }
    }


@router.post("/services/served-petition/dismiss")
def dismiss_served_petition_parse(case_id: str, body: dict, db: Session = Depends(get_db)):
    """Dismiss an unconfirmed PENDING served-petition parse without writing any fields to the case."""
    case = _case(db, case_id)
    oid = str((body or {}).get("order_id") or "").strip()
    order = db.get(ServiceOrder, oid) if oid else None
    if order and order.case_id == case.id and order.service_kind == "served_petition_parse":
        order.status = "dismissed"
        db.commit()
    return {"ok": True}


@router.post("/services/served-petition/commit")
def commit_served_petition_parse(
    case_id: str,
    body: TrialSettingCommitIn,
    db: Session = Depends(get_db),
):
    """Step 2 (PENDING Rule — Defendant Track): Write ONLY user-accepted fields from Served Petition + file opposing Exhibit."""
    from cf2.routes_m1 import compute_clocks

    case = _case(db, case_id)
    order = db.get(ServiceOrder, body.order_id)
    if not order or order.case_id != case.id or order.service_kind != "served_petition_parse":
        raise HTTPException(404, "Pending Served Petition order not found.")

    written: list[str] = []
    for item in body.accepted_fields:
        val = (item.value or "").strip()
        if not val:
            continue
        if item.field == "cause_number":
            case.cause_number = val[:64]
            written.append(f"Cause No. {case.cause_number}")
        elif item.field == "court_tier" and val.lower() in ("jp", "county", "district"):
            case.court_tier = val.lower()
            written.append(f"Court Tier ({case.court_tier.upper()})")
        elif item.field == "court_name":
            case.court_name = val[:160]
            written.append(f"Court ({case.court_name})")
        elif item.field == "county":
            case.county = val[:64]
            written.append(f"{case.county} County")
        elif item.field == "plaintiff_name":
            opp = db.scalars(select(Party).where(Party.case_id == case.id, Party.side == "plaintiff")).first()
            if opp:
                opp.name = val[:200]
                opp.confirmed = True
            else:
                db.add(Party(case_id=case.id, side="plaintiff", name=val[:200], is_user=False, confirmed=True, source="doc"))
            written.append(f"Plaintiff ({val[:60]})")
        elif item.field == "served_on":
            try:
                dt = date.fromisoformat(val)
                if dt <= clocks.today_tx():
                    case.served_on = dt
                    written.append(f"Date Served ({dt.isoformat()})")
            except ValueError:
                pass

    # File the served petition into Evidence Vault as opposing exhibit
    fname = (order.payload or {}).get("filename", "served_petition.pdf")
    ex_count = len(db.scalars(select(Exhibit.id).where(Exhibit.case_id == case.id)).all())
    db.add(
        Exhibit(
            case_id=case.id,
            locker_no=ex_count + 1,
            owner="opposing",
            label=f"Served Petition / Citation ({fname})"[:200],
            filename=fname,
            storage_key=order.artifact_key,
            mime="application/pdf" if fname.lower().endswith(".pdf") else "text/plain",
            origin="served_papers",
        )
    )

    if case.served_on:
        compute_clocks(db, case)

    order.status = "completed"
    order.completed_at = datetime.utcnow()
    db.commit()
    return {
        "order_id": order.id,
        "status": "completed",
        "written": written,
        "notice": (
            f"✓ Confirmed & written to record: {', '.join(written)}."
            if written
            else "✓ Served Petition filed in your Evidence Vault."
        ),
    }


@router.get("/services/orders")
def list_service_orders(case_id: str, db: Session = Depends(get_db)):
    case = _case(db, case_id)
    rows = list(db.scalars(select(ServiceOrder).where(ServiceOrder.case_id == case.id)).all())
    return {
        "orders": [
            {
                "id": o.id,
                "service_kind": o.service_kind,
                "station_id": o.station_id,
                "status": o.status,
                "provider": o.provider,
                "amount_cents": o.amount_cents,
                "artifact_key": o.artifact_key,
                "created_at": o.created_at.isoformat() if o.created_at else None,
                "completed_at": o.completed_at.isoformat() if o.completed_at else None,
            }
            for o in rows
        ]
    }


class AiFlagIn(BaseModel):
    category: str = "extraction_error"  # extraction_error | money_type | date_clock | other
    note: str = ""


@router.post("/services/ai-flag", status_code=201)
def flag_ai_output(case_id: str, body: AiFlagIn, db: Session = Depends(get_db)):
    """Log a PII-free user defect flag on AI extraction output (for Texas Beta defect catalogue)."""
    case = _case(db, case_id)
    order = ServiceOrder(
        case_id=case.id,
        service_kind="ai_flag",
        station_id="S02",
        status="completed",
        provider="user_beta_flag",
        payload={
            "category": (body.category or "extraction_error")[:40],
            "note": (body.note or "").strip()[:240],
            "role": case.role or "",
            "court_tier": case.court_tier or "",
        },
        completed_at=datetime.utcnow(),
    )
    db.add(order)
    db.commit()
    return {"flag_id": order.id, "notice": "✓ Flag logged — thank you for helping improve CourtForge TX."}


_ALLOWED_TRAFFIC_EVENTS = {
    "wing_gate_click",
    "family_wing_open",
    "ticket_window_open",
    "ticket_photo_scan",
    "ticket_kit_unlock_click",
    "ticket_partner_click",
    "demo_mode_enter",
    "kiosk_open",
}


class TrafficEventIn(BaseModel):
    event_name: str
    target: str = ""
    jurisdiction: str = "TX"


@beta_router.post("/events", status_code=201)
def record_passerby_event(body: TrafficEventIn, db: Session = Depends(get_db)):
    """Anonymous, PII-free passerby funnel & locked-wing demand counter."""
    ev_name = (body.event_name or "").strip().lower()
    if ev_name not in _ALLOWED_TRAFFIC_EVENTS:
        raise HTTPException(422, f"Unsupported event '{ev_name}'.")
    row = TrafficEvent(
        event_name=ev_name,
        target=(body.target or "").strip().lower()[:64],
        jurisdiction=(body.jurisdiction or "TX").strip().upper()[:8],
    )
    db.add(row)
    db.commit()
    return {"ok": True, "id": row.id}


@beta_router.get("/beta/summary")
def get_beta_summary(admin_token: str = "", db: Session = Depends(get_db)):
    """PII-free aggregate beta telemetry (tracks, scanner halts, AI flags). Fails closed in auth-required mode."""
    expected = (os.getenv("CF2_ADMIN_TOKEN") or "").strip()
    if expected:
        if admin_token != expected:
            raise HTTPException(403, "Admin token required.")
    elif (os.getenv("CF2_AUTH_REQUIRED") or "off").strip().lower() in ("on", "true", "1", "yes"):
        raise HTTPException(403, "Admin token not configured.")

    cases = list(db.scalars(select(Case)).all())
    orders = list(db.scalars(select(ServiceOrder)).all())
    tracks = {"plaintiff": 0, "defendant": 0, "unset": 0}
    scanner_halts: dict[str, int] = {}
    for c in cases:
        r = (c.role or "").lower()
        if r in ("plaintiff", "defendant"):
            tracks[r] += 1
        else:
            tracks["unset"] += 1
        scan = (c.m6_state or {}).get("preflight_scan") or {}
        halted = scan.get("halted_on")
        if isinstance(halted, dict) and halted.get("id"):
            hid = str(halted["id"])
            scanner_halts[hid] = scanner_halts.get(hid, 0) + 1

    ai_flags = [o for o in orders if o.service_kind == "ai_flag"]
    paid_binders = [o for o in orders if o.service_kind == "binder_artifact" and o.status == "completed"]
    wtp_orders = [o for o in orders if o.service_kind == "wtp_signal"]
    wtp_breakdown = {"yes_anchor": 0, "lower_29": 0, "only_free": 0, "skip": 0}
    for w in wtp_orders:
        a = str((w.payload or {}).get("answer") or "skip")
        if a in wtp_breakdown:
            wtp_breakdown[a] += 1
    events = list(db.scalars(select(TrafficEvent)).all())
    by_event: dict[str, int] = {}
    locked_wing_demand = {"family": 0, "criminal": 0, "probate": 0, "mediation": 0}
    for ev in events:
        by_event[ev.event_name] = by_event.get(ev.event_name, 0) + 1
        if ev.event_name == "wing_gate_click" and ev.target in locked_wing_demand:
            locked_wing_demand[ev.target] += 1

    return {
        "total_cases": len(cases),
        "tracks": tracks,
        "top_scanner_halts": scanner_halts,
        "ai_flags_count": len(ai_flags),
        "completed_binder_orders": len(paid_binders),
        "wtp_total": len(wtp_orders),
        "wtp_breakdown": wtp_breakdown,
        "passerby_funnel": {
            "total_events": len(events),
            "by_event": by_event,
            "locked_wing_demand": locked_wing_demand,
        },
    }


# ---------- Service #1: 1-Click USPS Certified Mail (Lob API + $0 Sandbox) ----------

class CertifiedMailIn(BaseModel):
    notice_kind: str = "dtpa_60"
    recipient_name: str
    recipient_address: str
    sender_name: str
    sender_address: str
    summary_note: str = ""


@router.get("/services/certified-mail")
def get_certified_mail(case_id: str, db: Session = Depends(get_db)):
    case = _case(db, case_id)
    return mail_fulfillment.list_certified_mail_state(db, case)


@router.post("/services/certified-mail", status_code=201)
def create_certified_mail(case_id: str, body: CertifiedMailIn, db: Session = Depends(get_db)):
    case = _case(db, case_id)
    if not body.recipient_name.strip() or not body.recipient_address.strip():
        raise HTTPException(422, "Recipient name and mailing address are required.")
    if not body.sender_name.strip() or not body.sender_address.strip():
        raise HTTPException(422, "Sender name and return address are required.")
    result = mail_fulfillment.dispatch_certified_mail(
        db=db,
        case=case,
        notice_kind=body.notice_kind,
        recipient_name=body.recipient_name.strip(),
        recipient_address=body.recipient_address.strip(),
        sender_name=body.sender_name.strip(),
        sender_address=body.sender_address.strip(),
        summary_note=body.summary_note,
    )
    return result


class LobWebhookIn(BaseModel):
    event_type: dict | str | None = None
    body: dict | None = None


@beta_router.post("/webhooks/lob")
def lob_tracking_webhook(payload: LobWebhookIn, db: Session = Depends(get_db)):
    """Receive Lob Certified Mail tracking events (delivered / return receipt) and update ServiceOrder."""
    ev_type = payload.event_type.get("id", "") if isinstance(payload.event_type, dict) else str(payload.event_type or "")
    body = payload.body or {}
    letter_id = str(body.get("id") or "")
    if not letter_id:
        return {"ok": True, "updated": False}
    order = db.scalars(
        select(ServiceOrder).where(ServiceOrder.service_kind == "certified_mail", ServiceOrder.external_ref == letter_id)
    ).first()
    if not order:
        return {"ok": True, "updated": False}
    new_status = "delivered" if "delivered" in ev_type.lower() or "returned" in ev_type.lower() else (ev_type or "updated")[:24]
    order.status = new_status
    meta = dict(order.payload or {})
    meta["status"] = new_status
    meta["last_webhook_event"] = ev_type
    order.payload = meta
    db.commit()
    return {"ok": True, "updated": True, "order_id": order.id, "status": order.status}


# ---------- Service #2: Automated Deadline Alerts (Resend Email + Twilio SMS + $0 Sandbox) ----------

class AlertPrefsIn(BaseModel):
    email: str | None = None
    phone: str | None = None
    email_opt_in: bool | None = None
    sms_opt_in: bool | None = None
    cadence_days: list[int] | None = None


@router.get("/services/alerts")
def get_deadline_alerts(case_id: str, db: Session = Depends(get_db)):
    case = _case(db, case_id)
    return deadline_alerts.get_alert_state(db, case)


@router.put("/services/alerts")
def put_deadline_alerts(case_id: str, body: AlertPrefsIn, db: Session = Depends(get_db)):
    case = _case(db, case_id)
    return deadline_alerts.save_alert_prefs(
        db=db,
        case=case,
        email=body.email,
        phone=body.phone,
        email_opt_in=body.email_opt_in,
        sms_opt_in=body.sms_opt_in,
        cadence_days=body.cadence_days,
    )


@router.post("/services/alerts/send-test")
def send_test_deadline_alert(case_id: str, db: Session = Depends(get_db)):
    case = _case(db, case_id)
    return deadline_alerts.dispatch_due_alerts_for_case(db, case, force_test=True)


@beta_router.post("/services/alerts/dispatch-due")
def dispatch_all_due_alerts(admin_token: str = "", db: Session = Depends(get_db)):
    """Daily cron hook to dispatch due deadline alerts across all opted-in cases."""
    expected = (os.getenv("CF2_ADMIN_TOKEN") or "").strip()
    if expected and admin_token != expected:
        raise HTTPException(403, "Admin token required.")
    total_sent = 0
    cases_checked = 0
    for c in db.scalars(select(Case)).all():
        prefs = (c.m6_state or {}).get("alert_prefs") or {}
        if prefs.get("email_opt_in") or prefs.get("sms_opt_in"):
            cases_checked += 1
            res = deadline_alerts.dispatch_due_alerts_for_case(db, c, force_test=False)
            total_sent += int(res.get("sent_count") or 0)
    return {"cases_checked": cases_checked, "total_sent": total_sent}


# ---------- Free Public Front-Door Calculator (No Sign-In, Zero DB Writes) ----------

class PublicCalcIn(BaseModel):
    mode: str = "limitations"  # "limitations" | "answer"
    jurisdiction: str = "TX"
    claim_family: str = "debt_contract"
    incident_date: date | None = None
    amount: float = 0.0
    court_tier: str = "county"
    served_date: date | None = None


@beta_router.post("/public/calculator")
def run_public_calculator(body: PublicCalcIn):
    """Free deterministic Court Tier, Limitations & Answer Deadline Calculator (Non-UPL)."""
    jur = (body.jurisdiction or "TX").strip().upper()
    if jur not in ("TX", "BC"):
        jur = "TX"

    if body.mode == "answer":
        served = body.served_date or clocks.today_tx()
        if jur == "BC":
            from cf2.cartridges.bc import compute_bc_answer_deadline
            res = compute_bc_answer_deadline(served, "canada")
            return {
                "mode": "answer",
                "jurisdiction": "BC",
                "label": res["label"],
                "due_date": res["due_date"].isoformat(),
                "rule_cite": res["rule_cite"],
                "roll_note": res.get("roll_note", ""),
                "tier_summary": "Supreme Court of British Columbia (Form 2 Response — 21 days in Canada)",
                "disclaimer": "Educational deadline math only — not legal advice (BC Legal Profession Act, s. 15).",
            }
        tier = (body.court_tier or "county").lower()
        if tier not in ("jp", "county", "district"):
            tier = "county"
        ans = clocks.answer_deadline(tier, served)
        return {
            "mode": "answer",
            "jurisdiction": "TX",
            "label": ans.label,
            "due_date": ans.due_date.isoformat(),
            "rule_cite": ans.rule_cite,
            "roll_note": ans.roll_note,
            "tier_summary": "Justice Court (14 calendar days)" if tier == "jp" else "County / District Court (Monday next after 20 days at 10:00 a.m.)",
            "disclaimer": "Educational deadline math only — not legal advice (Tex. Gov't Code § 81.101(c)).",
        }

    # Mode: limitations + statutory court tier
    inc = body.incident_date or clocks.today_tx()
    amt = max(0.0, float(body.amount or 0.0))
    if jur == "BC":
        from cf2.cartridges.bc import roll_bc_non_court_day
        raw_due = date(inc.year + 2, inc.month, min(inc.day, 28))
        due, roll_note = roll_bc_non_court_day(raw_due)
        if body.claim_family == "defamation" or amt > 35000:
            tier_rec = "Supreme Court of BC (BCSC — required for defamation or claims over $35,000 CAD)"
        elif amt > 5000:
            tier_rec = "Provincial Court of BC — Small Claims ($5,001 – $35,000 CAD)"
        else:
            tier_rec = "BC Civil Resolution Tribunal (CRT — up to $5,000 CAD)"
        return {
            "mode": "limitations",
            "jurisdiction": "BC",
            "label": "BC Basic Limitation Period (2 Years)",
            "due_date": due.isoformat(),
            "rule_cite": "BC Limitation Act, S.B.C. 2012, c. 13, s. 6",
            "roll_note": roll_note,
            "tier_summary": tier_rec,
            "disclaimer": "Educational deadline math only — not legal advice (BC Legal Profession Act, s. 15).",
        }

    fam = body.claim_family if body.claim_family in clocks.CLAIM_FAMILIES else "debt_contract"
    sol = clocks.limitations_deadline(fam, inc)
    if amt <= 20000:
        tier_rec = "Texas Justice Court (JP — claims up to $20,000, Tex. Gov't Code § 27.031)"
    elif amt <= 250000:
        tier_rec = "Texas County Court at Law (claims $20,001 – $250,000, Tex. Gov't Code § 25.0003) or District Court"
    else:
        tier_rec = "Texas District Court (claims over $250,000 — exceeds standard County Court cap)"
    return {
        "mode": "limitations",
        "jurisdiction": "TX",
        "label": sol.label,
        "due_date": sol.due_date.isoformat(),
        "rule_cite": sol.rule_cite,
        "roll_note": sol.roll_note,
        "tier_summary": tier_rec,
        "disclaimer": "Educational deadline math only — not legal advice (Tex. Gov't Code § 81.101(c)).",
    }


# ---------- 1-Tap Unbundled Attorney Review Handoff (.zip) ----------

@router.get("/services/attorney-handoff.zip")
def download_attorney_handoff_zip(case_id: str, db: Session = Depends(get_db)):
    """Package a clean attorney-ready .zip (Cover Memo + Bates Case Binder + Portal Step Card) for optional unbundled review."""
    import io
    import zipfile
    import fitz

    case = _case(db, case_id)
    from cf2 import routes_m4

    kit_gate = routes_m4._s08_kit_gate_info(db, case)
    if kit_gate["kit_locked"]:
        raise HTTPException(
            402,
            {
                "code": "PAYMENT_REQUIRED",
                "detail": f"{kit_gate['kit_track_label']} Attorney Review Handoff ({kit_gate['kit_price_display']} one-time) requires kit unlock.",
                "price_display": kit_gate["kit_price_display"],
                "checkout_url": kit_gate["kit_checkout_url"],
            },
        )
    jur = (case.jurisdiction or "TX").upper()
    is_bc = jur == "BC"
    parties = list(db.scalars(select(Party).where(Party.case_id == case.id)).all())
    clock_rows = list(db.scalars(select(Clock).where(Clock.case_id == case.id)).all())
    exhibits = list(db.scalars(select(Exhibit).where(Exhibit.case_id == case.id)).all())
    ledger = deadlines.compute_money_ledger(db, case.id)
    claimed_total = float(ledger.get("claimed_total") or 0.0)

    plts = [p.name for p in parties if p.side == "plaintiff" and p.name]
    defs = [p.name for p in parties if p.side == "defendant" and p.name]
    caption = f"{plts[0] if plts else 'Plaintiff (TBD)'} v. {', '.join(defs[:2]) if defs else 'Defendant (TBD)'}"

    # 00: 1-page neutral Attorney Review Cover Memo PDF
    memo_doc = fitz.open()
    page = memo_doc.new_page(width=612, height=792)
    m = 48.0
    page.draw_rect(fitz.Rect(m, 36, 612 - m, 88), color=(0.11, 0.21, 0.36), fill=(0.11, 0.21, 0.36))
    page.insert_text((m + 14, 58), "UNBUNDLED ATTORNEY REVIEW HANDOFF — CLERICAL SUMMARY", fontsize=12.5, fontname="hebo", color=(1, 1, 1))
    page.insert_text((m + 14, 76), f"{caption[:72]}  |  {jur} · {(case.role or 'plaintiff').title()}", fontsize=9.0, fontname="helv", color=(0.88, 0.93, 0.99))

    y = 112.0
    for k, v in (
        ("CASE CAPTION:", caption),
        ("JURISDICTION / TIER:", f"{jur} · {case.court_tier or 'TBD'} ({case.county or 'County/Registry TBD'})"),
        ("CAUSE / FILE NO.:", case.cause_number or "Pre-Filing (Pending)"),
        ("ACCEPTED LEDGER:", f"${claimed_total:,.2f} {'CAD' if is_bc else 'USD'} (TRE 408 offers isolated)"),
        ("RECORD INVENTORY:", f"{len(parties)} Parties · {len(clock_rows)} Computed Clocks · {len(exhibits)} Vault Exhibits"),
        ("GENERATED (UTC):", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")),
    ):
        page.insert_text((m, y), k, fontsize=9.0, fontname="hebo", color=(0.11, 0.21, 0.36))
        page.insert_text((m + 135, y), str(v)[:72], fontsize=9.0, fontname="helv", color=(0.12, 0.14, 0.18))
        y += 20.0

    y += 10.0
    page.insert_text((m, y), "ACTIVE COMPUTED DEADLINES:", fontsize=9.5, fontname="hebo", color=(0.11, 0.21, 0.36))
    y += 16.0
    for clk in clock_rows[:8]:
        due_s = clk.due_date.isoformat() if clk.due_date else "TBD"
        page.insert_text((m + 8, y), f"• {clk.label}: {due_s} ({clk.rule_cite})", fontsize=8.8, fontname="helv", color=(0.12, 0.14, 0.18))
        y += 15.0
    if not clock_rows:
        page.insert_text((m + 8, y), "• No deadlines computed yet.", fontsize=8.8, fontname="helv", color=(0.45, 0.49, 0.55))
        y += 15.0

    y += 14.0
    page.insert_textbox(
        fitz.Rect(m, y, 612 - m, y + 76),
        "CONTENTS OF THIS HANDOFF BUNDLE:\n"
        "  00_ATTORNEY_REVIEW_COVER_MEMO.pdf - This 1-page clerical overview & TX attorney referral directory\n"
        "  01_CourtForge_Case_Binder.pdf - Full hyperlinked, Bates-stamped Case Binder of user-accepted records\n"
        "  02_Portal_Step_Card.pdf - Portal filing checklist, dropdowns & upload order\n\n"
        "Prepared by a self-represented litigant using CourtForge for optional unbundled attorney review (Non-UPL).",
        fontsize=8.6,
        fontname="helv",
        color=(0.20, 0.24, 0.30),
    )
    y += 82.0

    # Free & Low-Cost Attorney Referral Directory (Clickable PDF links + printable URLs)
    if not is_bc:
        tx_resources = [
            (
                "State Bar of Texas - Lawyer Referral & Information Service (LRIS)  |  1-800-252-9690",
                "https://www.texasbar.com/lris",
                "Low-cost ~30-minute consultation with a licensed Texas attorney (also ask about Modest Means).",
            ),
            (
                "TexasLawHelp.org - Free Legal Help Finder (by Texas County)",
                "https://texaslawhelp.org/legal-help/legal-help-finder",
                "Find free legal aid & clinics (Lone Star Legal Aid, Legal Aid of NorthWest TX, TX RioGrande Legal Aid).",
            ),
            (
                "Texas Free Legal Answers (State Bar of Texas / ABA)",
                "https://texas.freelegalanswers.org",
                "Free online Q&A answered by volunteer licensed Texas attorneys for income-qualifying Texans.",
            ),
            (
                "Texas Legal Services Center (TLSC)",
                "https://www.tlsc.org",
                "Free statewide civil, housing/eviction, and family law legal advice hotlines.",
            ),
        ]
        box_h = 26.0 + len(tx_resources) * 38.0
        if y + box_h > 760.0:
            y = max(460.0, 760.0 - box_h)
        page.draw_rect(
            fitz.Rect(m, y, 612 - m, y + box_h),
            color=(0.76, 0.60, 0.24),
            fill=(0.99, 0.98, 0.94),
            width=1.0,
        )
        page.insert_text(
            (m + 10, y + 16),
            "WHERE TO FIND FREE OR LOW-COST TEXAS ATTORNEY REVIEW (CLICKABLE LINKS):",
            fontsize=8.8,
            fontname="hebo",
            color=(0.11, 0.21, 0.36),
        )
        ry = y + 32.0
        for title, url, desc in tx_resources:
            page.insert_text((m + 10, ry), title, fontsize=8.3, fontname="hebo", color=(0.11, 0.21, 0.36))
            url_rect = fitz.Rect(m + 10, ry + 3, 612 - m - 10, ry + 15)
            page.insert_text((m + 10, ry + 12), url, fontsize=8.0, fontname="helv", color=(0.06, 0.32, 0.68))
            page.insert_link({"kind": fitz.LINK_URI, "from": url_rect, "uri": url})
            page.insert_text((m + 10, ry + 23), desc, fontsize=7.6, fontname="helv", color=(0.25, 0.29, 0.35))
            ry += 38.0

    memo_bytes = memo_doc.tobytes()

    binder_bytes, _ = binder_compiler.compile_case_binder_pdf(db, case)
    track = (case.track or "civil").lower()
    ev_meta = (case.m6_state or {}).get("eviction") or {}
    subtrack = (
        str(ev_meta.get("subtrack") or "landlord_eviction").lower()
        if track == "eviction"
        else (case.family_subtrack or "").lower()
    )
    tier = (case.court_tier or ("supreme" if is_bc else ("jp" if track == "eviction" else "county"))).lower()
    ordered_specs = departure_packet.resolve_ordered_packet_specs(
        jur, case.role or "plaintiff", tier, case.fee_path or "pay_fee", track=track, family_subtrack=subtrack
    )
    step_card_bytes = departure_packet.build_step_card_pdf(
        case=case,
        parties=parties,
        ledger_total=claimed_total,
        filing_code="",
        fee_mode=case.fee_path or "pay_fee",
        service_method="eservice" if case.role == "defendant" else "constable",
        ordered_specs=ordered_specs,
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("00_ATTORNEY_REVIEW_COVER_MEMO.pdf", memo_bytes)
        zf.writestr("01_CourtForge_Case_Binder.pdf", binder_bytes)
        zf.writestr("02_Portal_Step_Card.pdf", step_card_bytes)

    fname = f"CourtForge_{jur}_Attorney_Review_Handoff_{case.id[:8]}.zip"
    return Response(
        content=buf.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


class FamilyMetaIn(BaseModel):
    family_subtrack: str | None = None
    has_children: bool | None = None
    minor_initials: list[str] | None = None
    family_violence_flag: bool | None = None
    residency_confirmed: bool | None = None
    agreed_mode: bool | None = None
    missing_spouse: bool | None = None
    qdro_or_real_estate: bool | None = None
    net_monthly_resources: float | None = None
    num_children: int | None = None
    other_household_children: int | None = None
    uccjea_home_state: bool | None = None
    tro_kind: str | None = None
    respondent_stage: str | None = None
    petition_filed_date: str | None = None
    waiver_signed_date: str | None = None


@router.get("/family/summary")
def get_family_summary(case_id: str, db: Session = Depends(get_db)):
    """Read-only Texas Family clocks, clerical §§ 154.125/154.129/154.181 child/medical/dental math, and SPO/ESPO reference."""
    from cf2.cartridges import tx_family
    from cf2.models import ServiceEvent

    case = _case(db, case_id)
    filings = list(db.scalars(select(Filing).where(Filing.case_id == case.id)).all())
    svc_events = list(db.scalars(select(ServiceEvent).where(ServiceEvent.case_id == case.id)).all())
    fmeta = dict(case.family_meta or {})
    net_res = float(fmeta.get("net_monthly_resources") or 0.0)
    num_kids = int(fmeta.get("num_children") or len(fmeta.get("minor_initials") or []) or (1 if fmeta.get("has_children") else 0))
    other_kids = int(fmeta.get("other_household_children") or 0)

    return {
        "track": (case.track or "civil").lower(),
        "family_subtrack": (case.family_subtrack or "divorce").lower(),
        "minor_initials": fmeta.get("minor_initials") or [],
        "has_children": bool(fmeta.get("has_children")),
        "family_violence_flag": bool(fmeta.get("family_violence_flag")),
        "residency_confirmed": bool(fmeta.get("residency_confirmed")),
        "agreed_mode": bool(fmeta.get("agreed_mode")),
        "missing_spouse": bool(fmeta.get("missing_spouse")),
        "qdro_or_real_estate": bool(fmeta.get("qdro_or_real_estate")),
        "other_household_children": other_kids,
        "clocks": tx_family.compute_family_clocks(case, filings, svc_events),
        "guideline_support": tx_family.compute_guideline_support(net_res, num_kids, other_household_children=other_kids),
        "spo_reference": tx_family.SPO_QUICK_REFERENCE,
        "portal_links": tx_family.FAMILY_PORTAL_LINKS,
        "safety_hotlines": tx_family.FAMILY_SAFETY_HOTLINES,
    }


@router.put("/family/meta")
def update_family_meta(case_id: str, body: FamilyMetaIn, db: Session = Depends(get_db)):
    """Save user-confirmed Texas Family metadata (subtrack, TRCP 21c minor initials, forks, support inputs)."""
    from cf2.cartridges import tx_family

    case = _case(db, case_id)
    case.track = "family"
    if (case.court_tier or "").lower() in ("", "jp"):
        case.court_tier = "district"
    if body.family_subtrack is not None:
        sub = body.family_subtrack.strip().lower()
        if sub in tx_family.TX_FAMILY_SUBTRACKS:
            case.family_subtrack = sub
    fmeta = dict(case.family_meta or {})
    if body.has_children is not None:
        fmeta["has_children"] = bool(body.has_children)
    if body.minor_initials is not None:
        cleaned = [tx_family.minor_initials(m) for m in body.minor_initials if (m or "").strip()]
        fmeta["minor_initials"] = [x for x in dict.fromkeys(cleaned) if x]
        if fmeta["minor_initials"]:
            fmeta["has_children"] = True
    if body.family_violence_flag is not None:
        fmeta["family_violence_flag"] = bool(body.family_violence_flag)
    if body.residency_confirmed is not None:
        fmeta["residency_confirmed"] = bool(body.residency_confirmed)
    if body.agreed_mode is not None:
        fmeta["agreed_mode"] = bool(body.agreed_mode)
    if body.missing_spouse is not None:
        fmeta["missing_spouse"] = bool(body.missing_spouse)
    if body.qdro_or_real_estate is not None:
        fmeta["qdro_or_real_estate"] = bool(body.qdro_or_real_estate)
    if body.net_monthly_resources is not None:
        fmeta["net_monthly_resources"] = max(0.0, float(body.net_monthly_resources))
    if body.num_children is not None:
        fmeta["num_children"] = max(0, int(body.num_children))
    if body.other_household_children is not None:
        fmeta["other_household_children"] = max(0, int(body.other_household_children))
    if body.uccjea_home_state is not None:
        fmeta["uccjea_home_state"] = bool(body.uccjea_home_state)
    if body.tro_kind is not None:
        tk = body.tro_kind.strip().lower()
        if tk in ("tro", "po"):
            fmeta["tro_kind"] = tk
    if body.respondent_stage is not None:
        rs = body.respondent_stage.strip().lower()
        if rs in ("served", "waiver", "default"):
            fmeta["respondent_stage"] = rs
    if body.petition_filed_date is not None:
        fmeta["petition_filed_date"] = body.petition_filed_date.strip()
    if body.waiver_signed_date is not None:
        fmeta["waiver_signed_date"] = body.waiver_signed_date.strip()
    case.family_meta = fmeta
    db.commit()
    return get_family_summary(case_id, db)


# ---------------- CIVIL TRANSACTIONAL FULFILLMENT SERVICES (ALL 6) ----------------

@router.post("/exhibits/{exhibit_id}/transcript")
def generate_exhibit_transcript(case_id: str, exhibit_id: str, db: Session = Depends(get_db)):
    """Service #3: 1-Click Timestamped Audio/Video Exhibit Transcript PDF auto-filed into S04 Vault."""
    import hashlib
    from sqlalchemy import func
    from cf2 import exhibit_transcript

    case = _case(db, case_id)
    ex = db.get(Exhibit, exhibit_id)
    if not ex or ex.case_id != case.id:
        raise HTTPException(404, "Exhibit not found.")
    if not exhibit_transcript.is_audio_video_exhibit(ex):
        raise HTTPException(422, "Only audio or video exhibits can generate a media transcript.")

    media_path = _vault_dir() / case.id / (ex.storage_key or "")
    pdf_bytes, fname, meta = exhibit_transcript.build_exhibit_transcript_pdf(case, ex, media_path)

    from cf2 import vault_storage

    key = f"{uuid.uuid4().hex}_{fname}"
    vault_storage.put_bytes(f"{case.id}/{key}", pdf_bytes, content_type="application/pdf")

    max_locker = db.scalar(select(func.max(Exhibit.locker_no)).where(Exhibit.case_id == case.id)) or 0
    comp = Exhibit(
        case_id=case.id,
        locker_no=int(max_locker) + 1,
        owner=ex.owner or "mine",
        label=f"Transcript of EX-{ex.locker_no:02d} ({ex.label or ex.filename})",
        filename=fname,
        storage_key=key,
        sha256=hashlib.sha256(pdf_bytes).hexdigest(),
        mime="application/pdf",
        size_bytes=len(pdf_bytes),
        is_image=False,
        linked_fact_ids=list(ex.linked_fact_ids or []),
        linked_claim_ids=list(ex.linked_claim_ids or []),
        proof_note=f"Verbatim transcript companion to EX-{ex.locker_no:02d} (verify accuracy under TRE 901).",
    )
    db.add(comp)
    db.add(ServiceOrder(case_id=case.id, service_kind="exhibit_transcript", status="completed", payload={"source_exhibit_id": ex.id, **meta}))
    db.commit()
    return {
        "exhibit_id": comp.id,
        "exhibit_code": f"EX-{comp.locker_no:02d}",
        "filename": fname,
        **meta,
        "notice": f"Timestamped transcript saved to Vault as EX-{comp.locker_no:02d} ({meta['line_count']} lines · {meta['pii_redacted']} PII scrubbed).",
    }


@router.post("/stations/S10/scra-proof")
async def upload_scra_military_proof(case_id: str, file: UploadFile = File(...), db: Session = Depends(get_db)):
    """Service #4: Upload DoD DMDC SCRA Military Status Certificate (50 U.S.C. § 3931) into S04 & mark S10 verified."""
    import hashlib
    from sqlalchemy import func

    case = _case(db, case_id)
    raw = await file.read()
    if not raw or len(raw) > MAX_UPLOAD:
        raise HTTPException(400, "SCRA certificate file is empty or exceeds 25 MB.")

    from cf2 import vault_storage

    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", file.filename or "SCRA_DMDC_Certificate.pdf")[:120]
    key = f"{uuid.uuid4().hex}_{safe_name}"
    vault_storage.put_bytes(f"{case.id}/{key}", raw, content_type=file.content_type or "application/pdf")

    max_locker = db.scalar(select(func.max(Exhibit.locker_no)).where(Exhibit.case_id == case.id)) or 0
    ex = Exhibit(
        case_id=case.id,
        locker_no=int(max_locker) + 1,
        owner="mine",
        label="SCRA Military Status Certificate (50 U.S.C. § 3931)",
        filename=safe_name,
        storage_key=key,
        sha256=hashlib.sha256(raw).hexdigest(),
        mime=file.content_type or "application/pdf",
        size_bytes=len(raw),
        is_image=False,
        proof_note="DoD DMDC SCRA Active-Duty Status Certificate attached for Default Judgment.",
    )
    db.add(ex)
    dp = dict(case.default_packet or {})
    dp["scra_verified"] = True
    dp["scra_exhibit_code"] = f"EX-{ex.locker_no:02d}"
    dp["scra_filename"] = safe_name
    case.default_packet = dp
    db.add(ServiceOrder(case_id=case.id, service_kind="scra_proof", status="verified", payload={"filename": safe_name, "exhibit_code": f"EX-{ex.locker_no:02d}"}))
    db.commit()
    return {
        "scra_verified": True,
        "exhibit_code": f"EX-{ex.locker_no:02d}",
        "filename": safe_name,
        "notice": f"SCRA Military Status Certificate filed as EX-{ex.locker_no:02d} — Default Judgment non-military requirement satisfied (50 U.S.C. § 3931).",
    }


@router.get("/services/collection-pack.zip")
def download_post_judgment_collection_pack(case_id: str, db: Session = Depends(get_db)):
    """Service #6: Post-Judgment Collection Pack (.zip) — Abstract of Judgment + TRCP 621a Interrogatories + 30d Writ Guide."""
    import io
    import zipfile
    import fitz
    from cf2 import library_42

    case = _case(db, case_id)
    is_bc = (case.jurisdiction or "TX").upper() == "BC"
    parties = list(db.scalars(select(Party).where(Party.case_id == case.id)).all())
    ledger = deadlines.compute_money_ledger(db, case.id)
    claimed_total = float(ledger.get("claimed_total") or 0.0)

    # 1-page Post-Judgment Collection / Enforcement Step Card
    card = fitz.open()
    pg = card.new_page(width=612, height=792)
    m = 48.0
    pg.draw_rect(fitz.Rect(m, 36, 612 - m, 88), color=(0.11, 0.21, 0.36), fill=(0.11, 0.21, 0.36))
    if is_bc:
        pg.insert_text((m + 12, 56), "BC POST-JUDGMENT ENFORCEMENT STEP CARD (S15)", fontsize=12, fontname="hebo", color=(1, 1, 1))
        pg.insert_text((m + 12, 74), f"File No.: {case.cause_number or 'Pending'}  |  Registry: {case.county or 'British Columbia'}  |  Non-UPL Clerical Guide", fontsize=8.5, fontname="helv", color=(0.88, 0.93, 0.99))
        pg.insert_textbox(
            fitz.Rect(m, 108, 612 - m, 430),
            "HOW TO ENFORCE A BRITISH COLUMBIA CIVIL JUDGMENT (3 CORE CLERICAL STEPS):\n\n"
            "1. GARNISHING ORDER AFTER JUDGMENT (Court Order Enforcement Act, s. 3) — Swear 01_Garnishing_Order_After_Judgment_COEA.pdf "
            "before a Commissioner/Notary and file at the BC Court Registry to garnish a debtor's bank account or wages (subject to statutory exemptions).\n\n"
            "2. PAYMENT HEARING / SUBPOENA TO DEBTOR (BCSC Rule 13-3 / Small Claims Rule 12) — File and personally serve "
            "02_Subpoena_to_Debtor_Payment_Hearing.pdf so the debtor must appear under oath with income, bank, and asset records.\n\n"
            "3. WRIT OF SEIZURE AND SALE / LAND TITLE REGISTRATION — Register your judgment against BC real property via the Land Title Office "
            "or request an Order for Seizure and Sale through a Court Bailiff.\n\n"
            "Disclaimer: Clerical information & fillable forms only (BC Legal Profession Act, s. 15). Not legal advice.",
            fontsize=9.5,
            fontname="helv",
            color=(0.12, 0.14, 0.18),
        )
        pf_1 = departure_packet._build_user_accepted_prefill(db, case, parties, claimed_total, "bc_col_01_garnishing_order_after_judgment")
        pdf_1, _ = library_42.generate_library_42_pdf("bc_col_01_garnishing_order_after_judgment", prefill=pf_1)
        pf_2 = departure_packet._build_user_accepted_prefill(db, case, parties, claimed_total, "bc_col_02_subpoena_to_debtor_payment_hearing")
        pdf_2, _ = library_42.generate_library_42_pdf("bc_col_02_subpoena_to_debtor_payment_hearing", prefill=pf_2)

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("00_STEP_CARD_BC_Post_Judgment_Enforcement.pdf", card.tobytes(deflate=True))
            zf.writestr("01_Garnishing_Order_After_Judgment_COEA.pdf", pdf_1)
            zf.writestr("02_Subpoena_to_Debtor_Payment_Hearing.pdf", pdf_2)

        db.add(ServiceOrder(case_id=case.id, service_kind="collection_pack", status="downloaded", payload={"cause_number": case.cause_number or "", "jurisdiction": "BC"}))
        db.commit()
        fname = f"CourtForge_BC_Enforcement_Pack_{case.id[:8]}.zip"
        return Response(content=buf.getvalue(), media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{fname}"'})

    pg.insert_text((m + 12, 56), "TEXAS POST-JUDGMENT COLLECTION STEP CARD (S15)", fontsize=12, fontname="hebo", color=(1, 1, 1))
    pg.insert_text((m + 12, 74), f"Cause No.: {case.cause_number or 'Pending'}  |  County: {case.county or 'Texas'}  |  Non-UPL Clerical Guide", fontsize=8.5, fontname="helv", color=(0.88, 0.93, 0.99))
    pg.insert_textbox(
        fitz.Rect(m, 108, 612 - m, 420),
        "HOW TO COLLECT A TEXAS CIVIL JUDGMENT (3 CORE CLERICAL STEPS):\n\n"
        "1. ABSTRACT OF JUDGMENT (Tex. Prop. Code § 52.001) — File 01_Request_for_Abstract_of_Judgment.pdf with the trial court clerk, "
        "then record the issued Abstract with the County Clerk Real Property Records in every county where the debtor owns real estate.\n\n"
        "2. POST-JUDGMENT DISCOVERY (TRCP 621a) — Serve 02_Post_Judgment_Interrogatories_TRCP621a.pdf on the debtor via Certified Mail RRR "
        "to require sworn disclosure of employer, bank accounts, and non-exempt assets within 30 days.\n\n"
        "3. WRIT OF EXECUTION (TRCP 627) — Wait 30 days after the Final Judgment is signed (unless earlier exception applies), "
        "then request a Writ of Execution from the clerk for Constable/Sheriff levy on non-exempt property.\n\n"
        "Disclaimer: Clerical information & fillable forms only (Tex. Gov't Code § 81.101(c)). Not legal advice.",
        fontsize=9.5,
        fontname="helv",
        color=(0.12, 0.14, 0.18),
    )

    pf_abs = departure_packet._build_user_accepted_prefill(db, case, parties, claimed_total, "tx_col_01_abstract_of_judgment_request")
    abs_pdf, _ = library_42.generate_library_42_pdf("tx_col_01_abstract_of_judgment_request", prefill=pf_abs)
    pf_int = departure_packet._build_user_accepted_prefill(db, case, parties, claimed_total, "tx_col_02_post_judgment_interrogatories")
    int_pdf, _ = library_42.generate_library_42_pdf("tx_col_02_post_judgment_interrogatories", prefill=pf_int)

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("00_STEP_CARD_TX_Post_Judgment_Collection.pdf", card.tobytes(deflate=True))
        zf.writestr("01_Request_for_Abstract_of_Judgment_Prop52.pdf", abs_pdf)
        zf.writestr("02_Post_Judgment_Interrogatories_TRCP621a.pdf", int_pdf)

    db.add(ServiceOrder(case_id=case.id, service_kind="collection_pack", status="downloaded", payload={"cause_number": case.cause_number or ""}))
    db.commit()
    fname = f"CourtForge_TX_Collection_Pack_{case.id[:8]}.zip"
    return Response(content=buf.getvalue(), media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{fname}"'})


class ProcessServerIn(BaseModel):
    target_name: str = ""
    target_address: str = ""


@beta_router.get("/public/tx-entity-search")
def public_tx_entity_search(q: str = "", limit: int = 6):
    """Live public lookup against Texas Open Data (9cir-efmm) for TX business/LLC legal names & SOS IDs."""
    from cf2 import process_service

    results = process_service.search_tx_entities(q, limit=limit)
    return {"query": q.strip(), "results": results, "portal_url": process_service.TX_COMPTROLLER_ENTITY_URL}


@router.get("/services/registered-agents")
def list_registered_agent_guidance(case_id: str, db: Session = Depends(get_db)):
    """Service #1A: Guided TX Comptroller/SOS or BC OrgBook Corporate Registry lookup cards for opposing parties."""
    from cf2 import process_service

    case = _case(db, case_id)
    jur = (case.jurisdiction or "TX").upper()
    parties = list(db.scalars(select(Party).where(Party.case_id == case.id)).all())
    portal = process_service.BC_ORGBOOK_ENTITY_URL if jur == "BC" else process_service.TX_COMPTROLLER_ENTITY_URL
    return {"cards": process_service.registered_agent_guidance(parties, jurisdiction=jur), "portal_url": portal}


@router.post("/services/process-server")
def order_process_server(case_id: str, body: ProcessServerIn, db: Session = Depends(get_db)):
    """Service #1B: 1-Click Process Server Dispatch ($0 sandbox when API key unset, auto-files receipt into S04 Vault)."""
    from cf2 import process_service

    case = _case(db, case_id)
    return process_service.dispatch_process_server(db, case, _vault_dir(), target_name=body.target_name, target_address=body.target_address)


class PrintBindersIn(BaseModel):
    copies: int = 3


@router.post("/services/print-binders")
def order_print_binders(case_id: str, body: PrintBindersIn, db: Session = Depends(get_db)):
    """Service #2: 1-Click 'Print & Ship 3 Court Binders' quote & fulfillment ($0 sandbox print spec ready immediately)."""
    from cf2 import binder_fulfillment

    case = _case(db, case_id)
    res = binder_fulfillment.create_print_binder_order(db, case, copies=body.copies)
    res.pop("spec_pdf_bytes", None)
    res["spec_pdf_url"] = f"/api/v2/cases/{case.id}/services/print-binders/spec.pdf?copies={body.copies}"
    return res


@router.get("/services/print-binders/spec.pdf")
def download_print_binders_spec(case_id: str, copies: int = 3, db: Session = Depends(get_db)):
    """Download printable FedEx Office / UPS Store 3-Binder Specification Sheet PDF."""
    from cf2 import binder_fulfillment

    case = _case(db, case_id)
    res = binder_fulfillment.create_print_binder_order(db, case, copies=copies)
    return Response(
        content=res["spec_pdf_bytes"],
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{res["spec_pdf_filename"]}"'},
    )


class RonSessionIn(BaseModel):
    doc_label: str = "Sworn Affidavit / Verification"


@router.post("/services/ron-session")
def create_ron_notary_session(case_id: str, body: RonSessionIn, db: Session = Depends(get_db)):
    """Service #5: Remote Online Notarization (RON) guided session + CPRC § 132.001 Texas Unsworn Declaration tip."""
    from cf2 import ron_service

    case = _case(db, case_id)
    return ron_service.start_ron_session(db, case, doc_label=body.doc_label)


# ---------------- GEMINI CASE INTELLIGENCE (NON-UPL SUPERPOWERS) ----------------

@router.post("/stations/S04/vision-batch")
def run_vault_vision_batch(case_id: str, db: Session = Depends(get_db)):
    """1-Click Batch Vision Auto-Label & OCR across all unindexed image/PDF exhibits in S04 Vault."""
    from cf2 import case_intelligence

    case = _case(db, case_id)
    return case_intelligence.run_batch_vault_vision(db, case)


@router.post("/services/cross-compare")
def run_cross_document_compare(case_id: str, db: Session = Depends(get_db)):
    """Whole-case cross-document comparison surfacing neutral PENDING side-by-side CaseConflict cards."""
    from cf2 import case_intelligence

    case = _case(db, case_id)
    return case_intelligence.run_whole_case_cross_compare(db, case)


@router.post("/services/polish-facts")
def polish_statement_of_facts(case_id: str, db: Session = Depends(get_db)):
    """Organize strictly user-accepted facts (excluding TRE 408 offers) into numbered chronological paragraphs."""
    from cf2 import case_intelligence

    case = _case(db, case_id)
    return case_intelligence.build_polished_statement_of_facts(db, case)


# ---------------- FREE CITY TICKET RESOLUTION ($0 ROADMAP -> $20 FULL KIT) ----------------

class MunicipalMetaIn(BaseModel):
    subtrack: str | None = None
    citation_number: str | None = None
    court_name: str | None = None
    court_city: str | None = None
    court_address: str | None = None
    court_phone: str | None = None
    court_website: str | None = None
    violation_desc: str | None = None
    warnings_desc: str | None = None
    dl_state: str | None = None
    dl_class: str | None = None
    posted_speed: str | None = None
    alleged_speed: str | None = None
    fine_amount: str | None = None
    officer_name: str | None = None
    citation_date: str | None = None
    appearance_date: str | None = None
    appearance_window_days: int | None = None
    chosen_door: str | None = None
    has_cdl: bool | None = None
    over_25_or_95: bool | None = None
    work_zone_workers: bool | None = None
    school_zone: bool | None = None
    dsc_last_12m: bool | None = None
    pending_fields: dict[str, dict[str, str]] | None = None
    ticket_confirmed: bool | None = None
    due_process_done: bool | None = None


def _case_has_whop_entitlement(db: Session, case: Case, product_kind: str) -> bool:
    """Check if the case owner's email holds a verified WhopEntitlement (or VIP/Dev beta comp)."""
    if not case.user_id:
        return False
    from cf2.routes_auth import is_vip_user
    user = db.get(User, case.user_id)
    if user and is_vip_user(user):
        return True
    if not user or not user.email:
        return False
    email_norm = user.email.strip().lower()
    if product_kind == "family_suite":
        allowed = ("family_suite",)
    elif product_kind == "eviction_suite":
        allowed = ("eviction_suite",)
    elif product_kind == "civil_suite":
        allowed = ("civil_suite",)
    else:
        allowed = ("municipal_kit", "civil_suite")
    row = db.scalar(
        select(WhopEntitlement).where(
            WhopEntitlement.email == email_norm,
            WhopEntitlement.product_kind.in_(allowed),
        )
    )
    return row is not None


@beta_router.post("/webhooks/whop")
async def whop_payment_webhook(request: Request, db: Session = Depends(get_db)):
    """Receive Whop payment/membership webhooks and auto-unlock $20 Traffic Kit or $100 Full Civil Suite."""
    import hashlib
    import hmac
    import json

    raw = await request.body()
    paywall_mode = (os.getenv("CF2_PAYWALL_MODE") or "off").strip().lower()
    secret = (os.getenv("CF2_WHOP_WEBHOOK_SECRET") or "").strip()
    if paywall_mode == "whop" and not secret:
        raise HTTPException(503, "Whop webhook secret is not configured.")
    if secret:
        sig_hdr = (
            request.headers.get("x-whop-signature")
            or request.headers.get("whop-signature")
            or request.headers.get("webhook-signature")
            or ""
        ).strip()
        sig_val = sig_hdr.split("=", 1)[-1].strip() if sig_hdr.lower().startswith("sha256=") else sig_hdr
        expected = hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()
        if not sig_val or not hmac.compare_digest(sig_val, expected):
            raise HTTPException(401, "Invalid Whop webhook signature.")

    try:
        payload = json.loads(raw.decode("utf-8") or "{}")
    except Exception:
        raise HTTPException(400, "Invalid JSON payload.")

    action = str(payload.get("action") or payload.get("event") or payload.get("type") or "").lower()
    data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    if not isinstance(data, dict):
        data = {}

    if action and not any(k in action for k in ("succeed", "paid", "valid", "active", "completed", "created")):
        return {"ok": True, "ignored": action}

    email = (
        data.get("email")
        or (data.get("user") or {}).get("email")
        or (data.get("member") or {}).get("email")
        or (data.get("customer") or {}).get("email")
        or ""
    )
    email_norm = str(email).strip().lower()
    if not email_norm or "@" not in email_norm:
        return {"ok": True, "ignored": "no_email"}

    prod_blob = " ".join(
        str(x or "")
        for x in (
            data.get("product_name"),
            (data.get("product") or {}).get("title") if isinstance(data.get("product"), dict) else "",
            (data.get("product") or {}).get("name") if isinstance(data.get("product"), dict) else "",
            (data.get("plan") or {}).get("id") if isinstance(data.get("plan"), dict) else "",
            data.get("checkout_slug"),
        )
    ).lower()
    raw_amt = data.get("final_amount") or data.get("amount") or data.get("subtotal") or 0
    try:
        amt_float = float(raw_amt)
        amt_cents = int(round(amt_float * 100)) if amt_float < 500 else int(round(amt_float))
    except Exception:
        amt_cents = 0

    if any(k in prod_blob for k in ("family", "divorce", "custody", "sapcr")):
        kind = "family_suite"
    elif any(k in prod_blob for k in ("eviction", "housing", "landlord", "tenant")):
        kind = "eviction_suite"
    elif "civil" in prod_blob or "suite" in prod_blob or amt_cents >= 4500:
        kind = "civil_suite"
    elif "ticket" in prod_blob or "traffic" in prod_blob or "municipal" in prod_blob or amt_cents >= 1000:
        kind = "municipal_kit"
    else:
        return {"ok": True, "ignored": "free_tier"}

    whop_ref = str(data.get("id") or data.get("payment_id") or data.get("membership_id") or "")[:120]
    existing = db.scalar(
        select(WhopEntitlement).where(
            WhopEntitlement.email == email_norm,
            WhopEntitlement.product_kind == kind,
        )
    )
    if not existing:
        db.add(
            WhopEntitlement(
                email=email_norm,
                product_kind=kind,
                whop_ref=whop_ref,
                amount_cents=amt_cents,
            )
        )

    unlocked_cases = 0
    user = db.scalar(select(User).where(User.email == email_norm))
    if user:
        user_cases = list(db.scalars(select(Case).where(Case.user_id == user.id)).all())
        for c in user_cases:
            ctrack = (c.track or "civil").lower()
            m6 = dict(c.m6_state or {})
            if kind == "family_suite":
                if ctrack == "family":
                    m6["binder_paid"] = True
                    c.m6_state = m6
                    unlocked_cases += 1
            elif kind == "eviction_suite":
                if ctrack == "eviction":
                    m6["binder_paid"] = True
                    m6["eviction_suite_paid"] = True
                    c.m6_state = m6
                    unlocked_cases += 1
            elif kind == "civil_suite":
                if ctrack not in ("family", "eviction"):
                    m6["binder_paid"] = True
                    m6["municipal_kit_paid"] = True
                    c.m6_state = m6
                    unlocked_cases += 1
            else:
                if ctrack == "municipal":
                    m6["municipal_kit_paid"] = True
                    c.m6_state = m6
                    unlocked_cases += 1

    db.commit()
    return {"ok": True, "email": email_norm, "product_kind": kind, "unlocked_cases": unlocked_cases}


@router.get("/municipal/summary")
def get_municipal_summary(case_id: str, db: Session = Depends(get_db)):
    """Always FREE ($0): Text-only traffic roadmap, Anti-Trap Warning, Appearance Date check & factual eligibility."""
    from cf2.cartridges import tx_municipal

    case = _case(db, case_id)
    m6 = dict(case.m6_state or {})
    meta = dict(m6.get("municipal_meta") or {})
    if not meta.get("citation_number") and case.cause_number:
        meta["citation_number"] = case.cause_number
    if not meta.get("court_city") and case.county:
        meta["court_city"] = case.county
    entitled = _case_has_whop_entitlement(db, case, "municipal_kit")
    return tx_municipal.evaluate_municipal_summary(meta, case_m6_state=m6, has_whop_entitlement=entitled)


@router.put("/municipal/meta")
def update_municipal_meta(case_id: str, body: MunicipalMetaIn, db: Session = Depends(get_db)):
    """Save zero-typing municipal ticket eligibility toggles & citation metadata."""
    from cf2.cartridges import tx_municipal

    case = _case(db, case_id)
    m6 = dict(case.m6_state or {})
    meta = {**tx_municipal.DEFAULT_MUNICIPAL_META, **dict(m6.get("municipal_meta") or {})}
    updates = body.model_dump(exclude_none=True)
    meta.update(updates)
    # Re-classify subtrack automatically when user edits violation_desc or alleged_speed without setting subtrack
    if "subtrack" not in updates and ("violation_desc" in updates or "alleged_speed" in updates):
        vlow = str(meta.get("violation_desc") or "").lower()
        has_speed = bool(str(meta.get("alleged_speed") or "").strip()) or any(
            k in vlow for k in ("speed", "mph", "red light", "stop sign", "moving", "unsafe", "lane", "fail to yield", "tailgat")
        )
        is_paperwork = any(
            k in vlow for k in ("expired registration", "expired dl", "expired driver", "fail to display", "no dl", "inspection", "registration")
        )
        if has_speed:
            meta["subtrack"] = "cdl_high_speed" if (meta.get("has_cdl") or meta.get("over_25_or_95")) else "moving"
        elif is_paperwork:
            meta["subtrack"] = "paperwork"
    m6["municipal_meta"] = meta
    case.m6_state = m6
    if updates.get("citation_number"):
        case.cause_number = str(updates["citation_number"]).strip()[:64]
    if updates.get("court_city"):
        case.county = str(updates["court_city"]).strip()[:80]
    db.commit()
    entitled = _case_has_whop_entitlement(db, case, "municipal_kit")
    return tx_municipal.evaluate_municipal_summary(meta, case_m6_state=m6, has_whop_entitlement=entitled)


@router.get("/municipal/kit.zip")
def download_municipal_resolution_kit(case_id: str, door: str = "", db: Session = Depends(get_db)):
    """$20 One-Time Full Resolution Kit (.zip): Pre-filled Motion/Affidavit PDF(s) + Printable Step Card."""
    import io
    import zipfile
    import fitz
    from cf2 import library_42
    from cf2.cartridges import tx_municipal

    case = _case(db, case_id)
    m6 = dict(case.m6_state or {})
    entitled = _case_has_whop_entitlement(db, case, "municipal_kit")
    summary = tx_municipal.evaluate_municipal_summary(m6.get("municipal_meta"), case_m6_state=m6, has_whop_entitlement=entitled)
    if not summary["kit_unlocked"]:
        raise HTTPException(
            402,
            f"Your text-only ticket resolution is 100% FREE. Unlock the one-time {summary['kit_price_display']} Full Resolution Kit "
            "for pre-filled printable motions, affidavits, and completion tracking.",
        )

    chosen = (door or summary["meta"].get("chosen_door") or "deferred").strip().lower()
    door_obj = next((d for d in summary["doors"] if d["id"] == chosen), summary["doors"][0])
    if not door_obj.get("eligible", True):
        disq = "; ".join(door_obj.get("disqualifiers") or []) or "Statutorily ineligible under Texas CCP Ch. 45A."
        raise HTTPException(
            409,
            f"{door_obj['title']} is not statutorily eligible for this citation: {disq}",
        )

    # 1-page Printable Municipal Ticket Step Card
    card = fitz.open()
    pg = card.new_page(width=612, height=792)
    m = 48.0
    pg.draw_rect(fitz.Rect(m, 36, 612 - m, 88), color=(0.11, 0.21, 0.36), fill=(0.11, 0.21, 0.36))
    pg.insert_text((m + 12, 56), "COURTFORGE - TRAFFIC TICKET RESOLUTION STEP CARD", fontsize=12, fontname="hebo", color=(1, 1, 1))
    pg.insert_text(
        (m + 12, 74),
        f"Door: {door_obj['title']}  |  Citation: {summary['meta'].get('citation_number') or 'On Ticket'}  |  {door_obj['rule']}".replace("\u2014", "-").replace("\u2013", "-"),
        fontsize=8.3,
        fontname="helv",
        color=(0.88, 0.93, 0.99),
    )
    steps_txt = "\n\n".join(door_obj["free_roadmap_steps"]).replace("\u2014", " - ").replace("\u2013", "-")
    pg.insert_textbox(
        fitz.Rect(m, 108, 612 - m, 520),
        (
            f"PLEA / ACTION REQUIRED: {door_obj['plea']}\n"
            f"APPEARANCE DATE: {summary.get('appearance_date') or 'Check printed ticket'}\n\n"
            f"STEP-BY-STEP TICKET RESOLUTION:\n\n{steps_txt}\n\n"
            "Non-UPL Notice (Tex. Gov't Code § 81.101(c)): Clerical preparation & neutral procedural resolution only - not legal advice."
        ).replace("\u2014", " - ").replace("\u2013", "-"),
        fontsize=9.6,
        fontname="helv",
        color=(0.12, 0.14, 0.18),
    )

    parties = list(db.scalars(select(Party).where(Party.case_id == case.id)).all())
    meta_dict = dict(summary.get("meta") or {})
    cite_no = str(meta_dict.get("citation_number") or case.cause_number or "See Ticket").strip()
    court_city = str(meta_dict.get("court_name") or meta_dict.get("court_city") or case.county or "Texas Municipal / JP Court").strip()
    app_date_str = str(summary.get("appearance_date") or "").strip()

    # Build deterministic RFC 5545 .ics calendar reminders ONLY from confirmed dates and ONLY matching the selected option.
    # Never invent deadlines from today's date when no appearance/order date is confirmed, and never emit DSC/Deferred
    # probation deadlines for the Contest / Ability-to-Pay / Compliance options.
    from datetime import date as _date, datetime as _dt, timedelta as _td, timezone as _tz

    anchor_day: _date | None = None
    if app_date_str:
        try:
            anchor_day = _date.fromisoformat(app_date_str[:10])
        except ValueError:
            anchor_day = None

    dtstamp = _dt.now(_tz.utc).strftime("%Y%m%dT%H%M%SZ")

    def _ics_event(uid_suffix: str, day: _date, title: str, desc: str) -> str:
        d_start = day.strftime("%Y%m%d")
        d_end = (day + _td(days=1)).strftime("%Y%m%d")
        return (
            "BEGIN:VEVENT\r\n"
            f"UID:courtforge-{case.id[:8]}-{uid_suffix}@courtforge.local\r\n"
            f"DTSTAMP:{dtstamp}\r\n"
            f"DTSTART;VALUE=DATE:{d_start}\r\n"
            f"DTEND;VALUE=DATE:{d_end}\r\n"
            f"SUMMARY:{title}\r\n"
            f"DESCRIPTION:{desc}\r\n"
            "END:VEVENT\r\n"
        )

    ics_events: list[str] = []
    if anchor_day is not None:
        ics_events.append(
            _ics_event(
                "appearance-date",
                anchor_day,
                f"Appearance Date: Citation {cite_no} ({court_city})",
                f"Confirmed appearance date for citation {cite_no} in {court_city} (CCP Art. 45A.104). Verify exact docket time on your citation.",
            )
        )
        if door_obj["id"] == "dsc":
            dsc_due = anchor_day + _td(days=90)
            dsc_warn = dsc_due - _td(days=7)
            ics_events.append(
                _ics_event(
                    "dsc-7d",
                    dsc_warn,
                    f"Est. 7-Day Check: TX Driving Safety Course ({cite_no})",
                    f"Estimated check based on appearance date — verify your actual 90-day deadline on the court's signed DSC order for {cite_no} in {court_city} (CCP Art. 45A.355).",
                )
            )
            ics_events.append(
                _ics_event(
                    "dsc-90d",
                    dsc_due,
                    f"Est. 90-Day Milestone: TX Driving Safety Course Proof ({cite_no})",
                    f"Estimated 90-day Driving Safety Course milestone for citation {cite_no} in {court_city} (CCP Arts. 45A.351-45A.359). Confirm exact date on your signed court order.",
                )
            )
        elif door_obj["id"] == "deferred":
            def_due = anchor_day + _td(days=180)
            def_warn = def_due - _td(days=7)
            ics_events.append(
                _ics_event(
                    "def-7d",
                    def_warn,
                    f"Est. 7-Day Check: TX Deferred Disposition ({cite_no})",
                    f"Estimated check based on appearance date — verify your actual deferral end date on the court's signed Deferred Disposition order for {cite_no} in {court_city} (CCP Art. 45A.305).",
                )
            )
            ics_events.append(
                _ics_event(
                    "def-180d",
                    def_due,
                    f"Est. 180-Day Milestone: TX Deferred Disposition ({cite_no})",
                    f"Estimated max 180-day Deferred Disposition milestone for citation {cite_no} in {court_city} (CCP Arts. 45A.301-45A.307). Confirm exact deferral length on your signed court order.",
                )
            )

    ics_content = (
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//CourtForge TX//Municipal Court Reminders//EN\r\n"
        "CALSCALE:GREGORIAN\r\n"
        + "".join(ics_events)
        + "END:VCALENDAR\r\n"
    ) if ics_events else ""

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("00_STEP_CARD_TX_Traffic_Ticket.pdf", card.tobytes(deflate=True))
        for idx, doc_id in enumerate(door_obj["pdf_ids"], start=1):
            pf = departure_packet._build_user_accepted_prefill(db, case, parties, 0.0, doc_id)
            pdf_bytes, _ = library_42.generate_library_42_pdf(doc_id, prefill=pf)
            zf.writestr(f"{idx:02d}_{doc_id}.pdf", pdf_bytes)
        # Bonus 05: Safe-Harbor Motion to Recall Arrest / Capias Warrant (CCP Arts. 45A.104, 45A.251, 45A.259)
        warrant_pf = departure_packet._build_user_accepted_prefill(db, case, parties, 0.0, "tx_mun_06_warrant_recall_safe_harbor")
        warrant_pf["section_1"] = f"Citation / Cause #: {cite_no} | Court: {court_city} | Appearance Date: {app_date_str or 'See Ticket'}"
        warrant_pf["section_2"] = (
            "Defendant voluntarily appears in good faith under Texas Safe-Harbor law (Tex. Code Crim. Proc. Art. 45A.104 & Art. 45A.259) "
            "and respectfully requests immediate recall of any Arrest / Capias / FTA warrant and a docket setting."
        )
        warrant_pf["section_3"] = f"Requested Resolution Path: {door_obj['title']} ({door_obj['rule']})."
        warrant_pf["opt_1"] = True
        warrant_pf["opt_2"] = True
        warrant_pdf, _ = library_42.generate_library_42_pdf("tx_mun_06_warrant_recall_safe_harbor", prefill=warrant_pf)
        zf.writestr("05_Motion_to_Recall_Warrant_Safe_Harbor_45A104.pdf", warrant_pdf)
        # Bonus 06: Calendar Reminders (.ics) — included ONLY when confirmed dates exist
        if ics_content:
            zf.writestr("06_Probation_Completion_Reminders.ics", ics_content.encode("utf-8"))

    db.add(ServiceOrder(case_id=case.id, service_kind="municipal_kit", status="downloaded", payload={"door": door_obj["id"]}))
    db.commit()
    fname = f"CourtForge_TX_Traffic_Kit_{door_obj['id']}_{case.id[:8]}.zip"
    return Response(content=buf.getvalue(), media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{fname}"'})


def _ticket_date(s: str) -> str:
    import re
    from datetime import date

    s = s.strip()
    m = re.match(r"(\d{4})-(\d{1,2})-(\d{1,2})", s)
    try:
        if m:
            return date(int(m[1]), int(m[2]), int(m[3])).isoformat()
        m = re.match(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{2,4})", s)
        if m:
            y = int(m[3]) + (2000 if len(m[3]) == 2 else 0)
            return date(y, int(m[1]), int(m[2])).isoformat()
    except ValueError:
        return ""
    return ""


def _parse_ticket_text_locally(text: str) -> dict[str, Any]:
    """Regex field parse of a ticket's PDF text layer. Every value still lands as a PENDING card."""
    import re

    out: dict[str, Any] = {}
    date_pat = r"(\d{4}-\d{1,2}-\d{1,2}|\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4})"
    pats: dict[str, str] = {
        "citation_number": r"(?i)citation\s*(?:no\.?|number|#)\s*[:#]?\s*([A-Z0-9-]{4,})",
        "court_name": r"(?im)^\s*((?:[A-Z][\w.'-]*\s+){0,4}(?:Municipal|Justice)\s+Court[^\n]*)$",
        "court_address": r"(?i)court\s+address\s*[:#]?\s*([^\n]+)",
        "court_phone": r"(?i)(?:court\s+)?phone\s*[:#]?\s*(\(?\d{3}\)?[ .-]?\d{3}[ .-]\d{4})",
        "court_website": r"(?i)(https?://[^\s]+|www\.[^\s]+)",
        "violation_desc": r"(?i)(?:violation|offense|charge)s?\s*[:#]\s*([^\n]+)",
        "officer_name": r"(?i)officer(?:\s+name)?\s*[:#]\s*([^\n]+)",
        "dl_state": r"(?i)(?:dl|license)\s+state\s*[:#]?\s*([A-Z]{2})\b",
        "dl_class": r"(?i)(?:dl\s+)?class\s*[:#]\s*([A-Z0-9]{1,3})\b",
        "posted_speed": r"(?i)(?:posted|limit)\s*(?:speed)?\s*[:#]?\s*(\d{2,3})",
        "alleged_speed": r"(?i)(?:alleged|actual|cited)\s*(?:speed)?\s*[:#]?\s*(\d{2,3})",
        "fine_amount": r"(?i)fine(?:\s+amount)?\s*[:#]?\s*(\$\s?[\d,]+(?:\.\d{2})?)",
    }
    for key, pat in pats.items():
        m = re.search(pat, text)
        if m:
            out[key] = m.group(1).strip()
    for key, pat in (
        ("citation_date", r"(?i)(?:citation|offense|issue|violation)\s+date\s*[:#]?\s*" + date_pat),
        ("appearance_date", r"(?i)(?:appearance|appear\s+by|court)\s+date\s*[:#]?\s*" + date_pat),
    ):
        m = re.search(pat, text)
        if m:
            iso = _ticket_date(m.group(1))
            if iso:
                out[key] = iso
    m = re.search(r"(?i)within\s+(\d{1,3})\s+days", text)
    if m:
        out["appearance_window_days"] = int(m.group(1))
    if not out.get("court_city"):
        m = re.search(r"(?i)city\s+of\s+([A-Z][A-Za-z ]+?)(?:\s+municipal|\n|,)", text)
        if m:
            out["court_city"] = f"{m.group(1).strip()}, TX"
    return out


@router.post("/municipal/scan-ticket")
async def scan_municipal_ticket_photo(case_id: str, file: UploadFile = File(...), db: Session = Depends(get_db)):
    """Scan a paper traffic ticket photo or PDF via Gemini Vision and extract all fields as PENDING Accept/Edit/Reject cards."""
    import base64
    import json
    import re
    from datetime import date, timedelta
    import httpx as _httpx
    from cf2 import ai_brain, clocks
    from cf2.cartridges import tx_municipal

    case = _case(db, case_id)
    raw = await file.read()
    if not raw:
        raise HTTPException(422, "Empty ticket file.")
    mime = (file.content_type or "image/png").split(";")[0].strip()
    if (file.filename or "").lower().endswith(".pdf"):
        mime = "application/pdf"

    extracted: dict[str, Any] = {}
    scan_diag = ""
    pdf_text = ""
    if mime == "application/pdf":
        try:
            doc = fitz.open(stream=raw, filetype="pdf")
            pdf_text = "\n".join(page.get_text("text") for page in doc).strip()[:6000]
            doc.close()
        except Exception:
            pdf_text = ""

    api_key = ai_brain.api_key()
    if api_key:
        model = ai_brain.active_model()
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        prompt = (
            "Read this Texas traffic citation / municipal ticket image or PDF carefully (even if rotated, crumpled, faded thermal paper, "
            "or only showing the top or bottom half of the ticket) and return ONLY valid JSON with these exact keys "
            '(use empty string "" if not visible, never invent data):\n'
            '{"citation_number": "", "court_name": "", "court_city": "", "court_address": "", "court_phone": "", "court_website": "", '
            '"violation_desc": "", "warnings_desc": "", "dl_state": "", "dl_class": "", '
            '"posted_speed": "", "alleged_speed": "", "fine_amount": "", "officer_name": "", '
            '"citation_date": "YYYY-MM-DD or empty", "appearance_date": "YYYY-MM-DD or empty", "appearance_window_days": 0, '
            '"subtrack": "moving|paperwork|cdl_high_speed", '
            '"has_cdl": false, "over_25_or_95": false, "work_zone_workers": false, "school_zone": false}.\n'
            "Rules:\n"
            "- Put actual CITATION offenses in violation_desc (e.g. 'Speeding 48 in 35' or 'Expired Registration'), and put WARNING-only items in warnings_desc.\n"
            "- If the ticket says 'WITHIN 30 DAYS FROM THE DATE OF THIS CITATION' (or similar N days), set appearance_window_days to that integer (e.g. 30).\n"
            "- If court_name is not printed on the top half, check the agency header (e.g. 'Sample City Police Department' -> court_city='Sample City, TX').\n"
            "- Set has_cdl=true if CDL is YES; over_25_or_95=true if >=25 mph over limit or >=95 mph; work_zone_workers=true if workers present is YES; school_zone=true if school zone is YES.\n"
            "- Set subtrack='paperwork' for DWLI, expired registration/inspection/DL, or fail to display license plates/DL."
        )
        if pdf_text:
            prompt += f"\n\nExtracted PDF text for reference:\n{pdf_text}"
        payload = {
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {"text": prompt},
                        {"inlineData": {"mimeType": mime, "data": base64.b64encode(raw).decode("ascii")}},
                    ],
                }
            ],
            "generationConfig": {
                "temperature": 0.0,
                "maxOutputTokens": 2048,
                "responseMimeType": "application/json",
            },
        }
        try:
            r = _httpx.post(url, params={"key": api_key}, json=payload, timeout=35.0)
            if r.status_code == 200:
                parts = r.json().get("candidates", [{}])[0].get("content", {}).get("parts", [])
                txt = "".join(p.get("text", "") for p in parts).strip()
                m_json = re.search(r"\{.*\}", txt, re.S)
                if m_json:
                    extracted = json.loads(m_json.group(0))
                else:
                    scan_diag = "Vision response contained no JSON object."
            else:
                scan_diag = f"Vision API returned HTTP {r.status_code}."
        except Exception as exc:
            scan_diag = f"Vision scan error: {type(exc).__name__}"
            extracted = {}

    if not extracted and pdf_text:
        # Local fallback (Vision unavailable / HTTP 403): deterministic regex parse of the PDF text layer.
        extracted = _parse_ticket_text_locally(ai_brain.mask_pii(pdf_text)[0])
        if extracted:
            scan_diag = (scan_diag + " " if scan_diag else "") + "Used local PDF text-layer parse."

    m6 = dict(case.m6_state or {})
    meta = {**tx_municipal.DEFAULT_MUNICIPAL_META, **dict(m6.get("municipal_meta") or {})}
    pending_fields: dict[str, dict[str, str]] = {
        k: dict(v) for k, v in (meta.get("pending_fields") or {}).items() if isinstance(v, dict)
    }

    FIELD_LABELS: dict[str, str] = {
        "citation_number": "Citation #",
        "court_name": "Municipal / JP Court",
        "court_city": "City / Jurisdiction",
        "court_address": "Court Address",
        "court_phone": "Court Phone",
        "court_website": "Court Website / E-Court",
        "citation_date": "Offense / Issue Date",
        "appearance_date": "Appearance Date / Deadline",
        "violation_desc": "Citation Charge(s)",
        "warnings_desc": "Warnings Only (No Plea Required)",
        "dl_state": "Driver's License State",
        "dl_class": "License Class",
        "posted_speed": "Posted Speed Limit",
        "alleged_speed": "Cited Speed",
        "fine_amount": "Listed Fine",
        "officer_name": "Issuing Officer",
    }

    fields_found = 0
    for k, label in FIELD_LABELS.items():
        val = str(extracted.get(k) or "").strip()
        if val:
            # Never overwrite an already-accepted card when scanning a 2nd photo/half
            if pending_fields.get(k, {}).get("status") != "accepted":
                meta[k] = val
                pending_fields[k] = {"label": label, "value": val, "status": "pending"}
            fields_found += 1

    # Capture appearance window days & derive Appearance Date if missing from thermal fade
    win_raw = extracted.get("appearance_window_days")
    try:
        win_days = int(win_raw or 0)
    except (TypeError, ValueError):
        win_days = 0
    if win_days > 0:
        meta["appearance_window_days"] = win_days
    if not meta.get("appearance_date") and meta.get("citation_date") and (meta.get("appearance_window_days") or 0):
        try:
            cit_dt = date.fromisoformat(str(meta["citation_date"])[:10])
            rolled, _, _ = clocks.roll_non_court_day(cit_dt + timedelta(days=int(meta["appearance_window_days"])))
            derived_app = rolled.isoformat()
            meta["appearance_date"] = derived_app
            if pending_fields.get("appearance_date", {}).get("status") != "accepted":
                pending_fields["appearance_date"] = {
                    "label": f"Appearance Deadline ({int(meta['appearance_window_days'])}d rule)",
                    "value": derived_app,
                    "status": "pending",
                }
        except ValueError:
            pass

    if extracted.get("subtrack"):
        meta["subtrack"] = str(extracted["subtrack"]).strip()

    for bk in ("has_cdl", "over_25_or_95", "work_zone_workers", "school_zone"):
        if bk in extracted and isinstance(extracted[bk], bool):
            meta[bk] = extracted[bk]
            if extracted[bk]:
                fields_found += 1

    # Deterministic speed-over-limit check when both speeds are parsed
    try:
        sp_post = int(re.sub(r"[^\d]", "", str(meta.get("posted_speed") or "")) or "0")
        sp_all = int(re.sub(r"[^\d]", "", str(meta.get("alleged_speed") or "")) or "0")
        if sp_post > 0 and sp_all > 0 and ((sp_all - sp_post) >= 25 or sp_all >= 95):
            meta["over_25_or_95"] = True
    except ValueError:
        pass

    # Auto-pick the cleanest recommended door based on extracted flags
    if meta.get("has_cdl") or meta.get("work_zone_workers") or meta.get("over_25_or_95"):
        meta["subtrack"] = "cdl_high_speed"
        meta["chosen_door"] = "contest"
    elif meta.get("subtrack") == "paperwork":
        meta["chosen_door"] = "compliance"

    meta["pending_fields"] = pending_fields
    if fields_found > 0:
        meta["ticket_confirmed"] = False

    m6["municipal_meta"] = meta
    case.m6_state = m6
    if meta.get("citation_number"):
        case.cause_number = str(meta["citation_number"])[:64]
    if meta.get("court_name"):
        case.court_name = str(meta["court_name"])[:120]
    if meta.get("court_city"):
        case.county = str(meta["court_city"])[:80]
    db.commit()

    summary = tx_municipal.evaluate_municipal_summary(meta, case_m6_state=m6)
    fallback_msg = (
        f"Ticket photo received ({scan_diag}) — try a closer photo or upload the bottom half."
        if scan_diag
        else "Ticket photo received — OCR could not read text cleanly. Try a closer photo or add the 2nd half."
    )
    return {
        "fields_found": fields_found,
        "notice": (
            f"✓ Extracted {fields_found} ticket item(s) as PENDING below — Accept, Edit, or Reject each one."
            if fields_found > 0
            else fallback_msg
        ),
        "summary": summary,
    }


@router.post("/municipal/proof/{stage}")
async def upload_municipal_proof_document(
    case_id: str,
    stage: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Document-gated T08–T10 proof upload ('No Document, No Green'): saves to Evidence Vault & marks stage green."""
    import hashlib
    import uuid
    from sqlalchemy import func
    from cf2.cartridges import tx_municipal

    stage_labels = {
        "t08_filing_receipt": "T08 Clerk Filing Receipt / Certified Mail Proof",
        "t09_completion_proof": "T09 Court Order & Completion Proof (DSC Cert / Type 3A / Renewal)",
        "t10_dismissal_order": "T10 Signed Order of Dismissal / Case Closure Receipt",
    }
    if stage not in stage_labels:
        raise HTTPException(422, f"Unknown municipal proof stage '{stage}'.")

    case = _case(db, case_id)
    m6 = dict(case.m6_state or {})
    entitled = _case_has_whop_entitlement(db, case, "municipal_kit")
    summary_check = tx_municipal.evaluate_municipal_summary(m6.get("municipal_meta"), case_m6_state=m6, has_whop_entitlement=entitled)
    if not summary_check["kit_unlocked"]:
        raise HTTPException(402, "Unlock the $20 Full Resolution Kit to store document-gated ticket proofs.")

    raw = await file.read()
    if not raw:
        raise HTTPException(422, "Empty proof file.")
    from cf2 import vault_storage

    fname = (file.filename or f"{stage}.pdf").strip()[:180]
    key = f"{uuid.uuid4().hex}_{fname}"
    vault_storage.put_bytes(f"{case.id}/{key}", raw, content_type=file.content_type or "application/octet-stream")

    max_locker = db.scalar(select(func.max(Exhibit.locker_no)).where(Exhibit.case_id == case.id)) or 0
    ex = Exhibit(
        case_id=case.id,
        locker_no=int(max_locker) + 1,
        owner="mine",
        label=stage_labels[stage],
        filename=fname,
        storage_key=key,
        sha256=hashlib.sha256(raw).hexdigest(),
        mime=(file.content_type or "application/pdf").split(";")[0].strip(),
        size_bytes=len(raw),
        is_image=(file.content_type or "").startswith("image/"),
        proof_note=f"Municipal {stage} proof uploaded",
    )
    db.add(ex)
    db.flush()

    docs_map = dict(m6.get("municipal_docs") or {})
    docs_map[stage] = {
        "exhibit_id": ex.id,
        "exhibit_code": f"EX-{ex.locker_no:02d}",
        "filename": fname,
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
    }
    m6["municipal_docs"] = docs_map
    case.m6_state = m6
    db.commit()

    return {
        "stage": stage,
        "exhibit_code": f"EX-{ex.locker_no:02d}",
        "notice": f"✓ {stage_labels[stage]} logged as EX-{ex.locker_no:02d} — stage is now GREEN.",
        "summary": tx_municipal.evaluate_municipal_summary(m6.get("municipal_meta"), case_m6_state=m6),
    }


@router.post("/municipal/unlock")
def unlock_municipal_kit(case_id: str, db: Session = Depends(get_db)):
    """Start $20 one-time Whop or Stripe checkout for Municipal Full Resolution Kit (or unlock immediately in sandbox/beta_earned)."""
    from cf2.cartridges import tx_municipal

    case = _case(db, case_id)
    price_cents = tx_municipal.municipal_price_cents()
    mode = (os.getenv("CF2_PAYWALL_MODE") or "off").strip().lower()

    if _case_has_whop_entitlement(db, case, "municipal_kit"):
        return {
            "unlocked": True,
            "mode": "whop_verified",
            "price_display": f"${price_cents / 100:.2f}",
            "notice": "Verified Whop purchase found — your Full Traffic Resolution Kit is unlocked!",
        }

    if mode == "whop":
        whop_url = (os.getenv("CF2_WHOP_TICKET_URL") or tx_municipal.WHOP_MUNICIPAL_KIT_URL).strip()
        return {
            "unlocked": False,
            "mode": "whop",
            "checkout_url": whop_url,
            "price_display": f"${price_cents / 100:.2f}",
            "notice": "Complete your $20.00 one-time checkout on Whop using the same email as your CourtForge account to auto-unlock.",
        }

    stripe_key = (os.getenv("STRIPE_SECRET_KEY") or "").strip()
    if mode != "stripe" or not stripe_key:
        m6 = dict(case.m6_state or {})
        m6["municipal_kit_paid"] = True
        case.m6_state = m6
        db.commit()
        return {
            "unlocked": True,
            "mode": "sandbox_unlocked",
            "price_display": f"${price_cents / 100:.2f}",
            "notice": "Full Traffic Resolution Kit unlocked — pre-filled motions & tracking ready.",
        }

    # Live Stripe $20 one-time Checkout Session
    import httpx as _httpx
    origin = (os.getenv("CF2_PUBLIC_ORIGIN") or "https://courtforge-tx-beta.onrender.com").rstrip("/")
    r = _httpx.post(
        "https://api.stripe.com/v1/checkout/sessions",
        auth=(stripe_key, ""),
        data={
            "mode": "payment",
            "line_items[0][price_data][currency]": "usd",
            "line_items[0][price_data][unit_amount]": str(price_cents),
            "line_items[0][price_data][product_data][name]": "CourtForge Traffic Ticket Full Resolution Kit (One-Time)",
            "line_items[0][quantity]": "1",
            "success_url": f"{origin}/?municipal_unlocked={case.id}",
            "cancel_url": f"{origin}/",
            "metadata[case_id]": case.id,
            "metadata[product]": "municipal_kit",
        },
        timeout=15.0,
    )
    if r.status_code >= 400:
        raise HTTPException(502, "Could not start Stripe $20 checkout session right now.")
    data = r.json()
    return {
        "unlocked": False,
        "mode": "stripe",
        "checkout_url": data.get("url"),
        "price_display": f"${price_cents / 100:.2f}",
    }


# ---------------------------------------------------------------------------
# Dedicated Texas Housing & Evictions Wing (TRCP 510 & Tex. Prop. Code Ch. 24/92)
# ---------------------------------------------------------------------------
@router.get("/kit-spec")
def get_case_kit_spec(case_id: str, db: Session = Depends(get_db)):
    """Return the active cartridge-owned KitSpec (guided intake steps, calendar actions, packet docs)."""
    from cf2.cartridges import kit_spec

    case = _case(db, case_id)
    return kit_spec.resolve_case_kit_spec(case)


@router.get("/eviction/summary")
def get_eviction_summary(case_id: str, db: Session = Depends(get_db)):
    from cf2.cartridges import tx_eviction

    case = _case(db, case_id)
    entitled = _case_has_whop_entitlement(db, case, "eviction_suite")
    return tx_eviction.build_eviction_summary(case, has_whop_entitlement=entitled)


class EvictionMetaIn(BaseModel):
    subtrack: str | None = None
    property_address: str | None = None
    precinct: str | None = None
    monthly_rent: float | None = None
    unpaid_rent: float | None = None
    notice_days: int | None = None
    notice_to_vacate_date: str | None = None
    notice_type: str | None = None  # "pay_or_vacate" | "notice_to_vacate"
    delivery_method: str | None = None  # "in_person" | "mail" | "posted_inside" | "commercial" | "electronic"
    notice_delivery_method: str | None = None  # legacy alias for delivery_method
    lease_allows_electronic: bool | None = None
    covered_property: bool | None = None
    prior_late: bool | None = None
    ground: str | None = None  # "nonpayment" | "lease_violation" | "holdover" | "squatter"
    tenants_on_lease: list[str] | None = None
    attorney_fees_sought: bool | None = None
    had_lawful_entry: bool | None = None
    petition_filed_date: str | None = None
    citation_served_date: str | None = None
    trial_date: str | None = None
    judgment_date: str | None = None
    repair_notice_date: str | None = None
    repair_notice_sent: bool | None = None
    lockout_kind: str | None = None  # "lockout" | "deposit"
    surrender_date: str | None = None
    scra_checked: bool | None = None


@router.put("/eviction/meta")
def put_eviction_meta(case_id: str, body: EvictionMetaIn, db: Session = Depends(get_db)):
    from cf2.cartridges import tx_eviction

    case = _case(db, case_id)
    m6 = dict(case.m6_state or {})
    meta = dict(m6.get("eviction") or {})
    updates = body.model_dump(exclude_none=True)
    if "notice_delivery_method" in updates and "delivery_method" not in updates:
        updates["delivery_method"] = updates["notice_delivery_method"]
    for k, v in updates.items():
        meta[k] = v
    sub = str(meta.get("subtrack") or "landlord_eviction").strip().lower()
    if sub not in tx_eviction.TX_EVICTION_SUBTRACKS:
        sub = "landlord_eviction"
    meta["subtrack"] = sub
    m6["eviction"] = meta
    case.m6_state = m6
    # All Texas Evictions, Squatter Summary Disposition, Repair & Remedy, and Writ of Reentry start in JP Court (Prop. Code § 24.004; TRCP 510)
    if (case.track or "").lower() == "eviction" and not case.court_tier:
        case.court_tier = "jp"
    db.commit()
    entitled = _case_has_whop_entitlement(db, case, "eviction_suite")
    return tx_eviction.build_eviction_summary(case, has_whop_entitlement=entitled)


# ---------------------------------------------------------------------------
# FREE Guided eFile Prep (Live By-Appointment Screen-Share Support · Non-UPL)
# ---------------------------------------------------------------------------
_GUIDED_EFILE_WINDOWS = (
    "Next Available",
    "Morning (9 AM–12 PM CT)",
    "Afternoon (12–4 PM CT)",
    "Evening (4–7 PM CT)",
)


class GuidedEFilePrepIn(BaseModel):
    preferred_window: str = "Next Available"
    contact_email: str = ""
    contact_phone: str = ""
    has_efile_account: bool = False
    note: str = ""


def _guided_booking_url() -> str:
    return (os.getenv("CF2_GUIDED_EFILE_BOOKING_URL") or "").strip()


class PublicGuidedEFileRequestIn(BaseModel):
    name: str = ""
    contact_email: str
    contact_phone: str = ""
    preferred_window: str = "Next Available"
    filing_and_court: str = ""
    pdfs_ready: str = "yes"
    has_efile_account: bool = False
    fee_or_waiver: str = "filing_fee"
    deadline_date: str = ""


@beta_router.get("/public/guided-efile-config")
def get_public_guided_efile_config():
    """Public config for /welcome landing page so booking CTA auto-switches to Cal.com/Calendly when configured."""
    url = _guided_booking_url()
    return {
        "booking_url": url,
        "mode": "external_calendar" if url else "in_app_request",
        "windows": list(_GUIDED_EFILE_WINDOWS),
        "availability_note": "By Appointment · Most sessions available within 24–72 hours (subject to availability).",
        "deadline_warning": "Court deadline in under 72 hours? Do not wait for a live session — use your eFile Step Card and submit directly on eFileTexas.gov right away.",
    }


@beta_router.post("/public/guided-efile-request", status_code=201)
def create_public_guided_efile_request(body: PublicGuidedEFileRequestIn):
    """Public /welcome booking step for FREE Guided eFile Prep (no login wall; TRCP 21c PII-scrubbed)."""
    import html as _html
    import httpx
    from cf2 import ai_brain

    contact_email = (body.contact_email or "").strip()[:160]
    if "@" not in contact_email or "." not in contact_email.split("@")[-1]:
        raise HTTPException(422, "Please enter a valid email address so we can send your Google Meet link.")

    window = (body.preferred_window or "Next Available").strip()[:64]
    if window not in _GUIDED_EFILE_WINDOWS:
        window = "Next Available"

    safe_name, _ = ai_brain.mask_pii((body.name or "").strip()[:100])
    safe_filing, _ = ai_brain.mask_pii((body.filing_and_court or "").strip()[:240])
    safe_deadline, _ = ai_brain.mask_pii((body.deadline_date or "").strip()[:60])
    contact_phone = re.sub(r"[^0-9+() .-]", "", (body.contact_phone or "").strip())[:32]
    pdfs_ready = "Yes — PDFs ready to upload" if (body.pdfs_ready or "").strip().lower() in ("yes", "true", "ready") else "Still preparing PDFs"
    fee_choice = "Fee Waiver (TRCP 145 Statement of Inability)" if "waiver" in (body.fee_or_waiver or "").lower() else "Court Filing Fee"
    ref = f"GEP-{uuid.uuid4().hex[:6].upper()}"

    emailed = False
    user_emailed = False
    resend_key = (os.getenv("RESEND_API_KEY") or "").strip()
    support_to = (os.getenv("CF2_SUPPORT_EMAIL") or "admin@iconintelligenceent.com").strip()
    from_addr = (os.getenv("CF2_FROM_EMAIL") or "CourtForge TX <onboarding@resend.dev>").strip()
    if resend_key and support_to:
        try:
            html_body = (
                f"<h3>New Public /welcome FREE Guided eFile Prep Booking ({ref})</h3>"
                f"<p><b>Name:</b> {_html.escape(safe_name or '(not provided)')}<br>"
                f"<b>Email:</b> {_html.escape(contact_email)}"
                f"{(' · <b>Phone:</b> ' + _html.escape(contact_phone)) if contact_phone else ''}</p>"
                f"<p><b>Preferred Time Window:</b> {_html.escape(window)}</p>"
                f"<hr>"
                f"<p><b>1. Filing &amp; Texas Court/County:</b> {_html.escape(safe_filing or '(not provided)')}</p>"
                f"<p><b>2. Finished PDFs Ready?</b> {_html.escape(pdfs_ready)}</p>"
                f"<p><b>3. Existing eFileTexas Account?</b> {'Yes' if body.has_efile_account else 'No / Needs setup walkthrough'}</p>"
                f"<p><b>4. Filing Fee or Fee Waiver:</b> {_html.escape(fee_choice)}</p>"
                f"<p><b>5. Court Deadline Date:</b> {_html.escape(safe_deadline or '(none listed)')}</p>"
                f"<hr><p style='font-size:12px;color:#64748b;'>30-min live screen-share for 1 eFileTexas envelope · Clerical/technical guidance only (Tex. Gov't Code § 81.101(c)). User logs in, types, pays court fees, and presses Submit in their own name.</p>"
            )
            r = httpx.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {resend_key}", "Content-Type": "application/json"},
                json={
                    "from": from_addr,
                    "to": [support_to],
                    "reply_to": contact_email,
                    "subject": f"[CourtForge] FREE Guided eFile Prep Booking ({ref}) — {window}",
                    "html": html_body,
                },
                timeout=10.0,
            )
            emailed = 200 <= r.status_code < 300
        except Exception:
            emailed = False

    if resend_key and contact_email:
        try:
            user_html = (
                "<div style='font-family:system-ui,-apple-system,sans-serif;max-width:560px;color:#0f172a;line-height:1.55;'>"
                f"<h2 style='margin:0 0 8px;color:#111c32;'>🎥 FREE Guided eFile Prep Request Received ({ref})</h2>"
                f"<p>Hi {_html.escape(safe_name or 'there')}, we received your request for a <b>FREE 30-minute live screen-share session</b> (1 eFileTexas envelope).</p>"
                f"<p><b>Preferred Time Window:</b> {_html.escape(window)}<br>"
                f"<b>Filing / Court:</b> {_html.escape(safe_filing or '(not specified)')}</p>"
                "<p>We will email your Google Meet invite shortly (most sessions are scheduled within 24–72 hours, subject to availability). Simply reply to this email if you need to adjust your time.</p>"
                "<p style='padding:10px 12px;background:#fef3c7;border-left:4px solid #d97706;font-size:13px;'>"
                "<b>⏰ Court deadline in under 72 hours?</b> Do not wait for a live session — submit directly on eFileTexas.gov right away.<br>"
                "<b>🔒 Privacy Reminder:</b> Never share your eFileTexas password, card numbers, SSN, or full DOB.</p>"
                "<p style='font-size:12px;color:#475569;'>Step-by-step with you — not done for you. You log in, type, pay any court fees, and press Submit in your own name. Follow-up included until accepted or corrected. <b>No acceptance guarantee — the court clerk decides.</b></p>"
                "<hr style='border:none;border-top:1px solid #e2e8f0;'>"
                "<p style='font-size:11px;color:#64748b;'>Not a law firm, not legal advice (Tex. Gov't Code § 81.101(c)).</p>"
                "</div>"
            )
            ur = httpx.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {resend_key}", "Content-Type": "application/json"},
                json={
                    "from": from_addr,
                    "to": [contact_email],
                    "reply_to": support_to,
                    "subject": f"Your CourtForge TX FREE Guided eFile Prep Request ({ref})",
                    "html": user_html,
                },
                timeout=10.0,
            )
            user_emailed = 200 <= ur.status_code < 300
        except Exception:
            user_emailed = False

    return {
        "ref": ref,
        "status": "requested",
        "preferred_window": window,
        "filing_and_court": safe_filing,
        "emailed": emailed,
        "user_confirmation_emailed": user_emailed,
        "notice": (
            f"Booking request {ref} received for {window}! "
            "We will email your Google Meet time confirmation shortly (most sessions available within 24–72 hours, subject to availability). "
            "If your court deadline is under 72 hours, do not wait — submit directly on eFileTexas.gov right away."
        ),
    }


@router.get("/services/guided-efile-prep")
def get_guided_efile_prep(case_id: str, db: Session = Depends(get_db)):
    """Return Guided eFile Prep booking config and any logged appointment requests for this case."""
    case = _case(db, case_id)
    url = _guided_booking_url()
    orders = list(
        db.scalars(
            select(ServiceOrder)
            .where(ServiceOrder.case_id == case.id, ServiceOrder.service_kind == "guided_efile_prep")
            .order_by(ServiceOrder.created_at.desc())
        ).all()
    )
    return {
        "booking_url": url,
        "mode": "external_calendar" if url else "in_app_request",
        "windows": list(_GUIDED_EFILE_WINDOWS),
        "availability_note": "By Appointment · Most sessions available within 24–72 hours (subject to availability).",
        "deadline_warning": "Court deadline in under 72 hours? Do not wait for a live session — use your eFile Step Card and submit directly on eFileTexas.gov right away.",
        "disclaimer": "Step-by-step clerical & technical screen-share guidance — not done for you. You file in your own name on your own eFileTexas.gov account. No acceptance guarantee — the court clerk decides.",
        "existing_requests": [
            {
                "id": o.id,
                "status": o.status,
                "preferred_window": (o.payload or {}).get("preferred_window", "Next Available"),
                "has_efile_account": bool((o.payload or {}).get("has_efile_account")),
                "created_at": o.created_at.isoformat() if o.created_at else "",
            }
            for o in orders[:5]
        ],
    }


@router.post("/services/guided-efile-prep", status_code=201)
def request_guided_efile_prep(case_id: str, body: GuidedEFilePrepIn, db: Session = Depends(get_db)):
    """Log a $0 Free Guided eFile Prep appointment request (TRCP 21c scrubbed) and notify support via Resend."""
    import httpx
    from cf2 import ai_brain

    case = _case(db, case_id)
    window = (body.preferred_window or "Next Available").strip()[:64]
    if window not in _GUIDED_EFILE_WINDOWS:
        window = "Next Available"
    safe_note, _ = ai_brain.mask_pii((body.note or "").strip()[:400])
    contact_email = (body.contact_email or "").strip()[:160]
    if not contact_email and case.user_id:
        u = db.get(User, case.user_id)
        if u and u.email:
            contact_email = u.email.strip()
    contact_phone = re.sub(r"[^0-9+() .-]", "", (body.contact_phone or "").strip())[:32]

    order = ServiceOrder(
        case_id=case.id,
        service_kind="guided_efile_prep",
        station_id="S08",
        status="pending",
        provider="resend" if (os.getenv("RESEND_API_KEY") or "").strip() else "local",
        external_ref=f"GEP-{uuid.uuid4().hex[:6].upper()}",
        amount_cents=0,
        payload={
            "track": case.track or "civil",
            "role": case.role or "",
            "county": case.county or "",
            "preferred_window": window,
            "has_efile_account": bool(body.has_efile_account),
            "contact_email": contact_email,
            "contact_phone": contact_phone,
            "note": safe_note,
        },
    )
    db.add(order)
    db.commit()
    db.refresh(order)

    emailed = False
    resend_key = (os.getenv("RESEND_API_KEY") or "").strip()
    support_to = (os.getenv("CF2_SUPPORT_EMAIL") or "admin@iconintelligenceent.com").strip()
    from_addr = (os.getenv("CF2_FROM_EMAIL") or "CourtForge TX <onboarding@resend.dev>").strip()
    if resend_key and support_to:
        try:
            html_body = (
                f"<h3>New FREE Guided eFile Prep Request ({order.external_ref})</h3>"
                f"<p><b>Track:</b> {case.track or 'civil'} ({case.role or 'unspecified'}) · <b>County:</b> {case.county or 'unspecified'}</p>"
                f"<p><b>Preferred Window:</b> {window}</p>"
                f"<p><b>Has eFileTexas Account:</b> {'Yes' if body.has_efile_account else 'No / Needs Walkthrough'}</p>"
                f"<p><b>User Contact:</b> {contact_email or '(not provided)'} {('· ' + contact_phone) if contact_phone else ''}</p>"
                f"<p><b>Clerical Note (TRCP 21c Scrubbed):</b> {safe_note or '(none)'}</p>"
                f"<hr><p style='font-size:12px;color:#64748b;'>Reminder: Clerical/technical screen-share only (Tex. Gov't Code § 81.101(c)). User shares their own screen and types their own eFileTexas password.</p>"
            )
            r = httpx.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {resend_key}", "Content-Type": "application/json"},
                json={
                    "from": from_addr,
                    "to": [support_to],
                    "reply_to": contact_email if "@" in contact_email else None,
                    "subject": f"[CourtForge] Free Guided eFile Prep ({order.external_ref}) — {(case.track or 'civil').title()}",
                    "html": html_body,
                },
                timeout=10.0,
            )
            emailed = 200 <= r.status_code < 300
        except Exception:
            emailed = False

    return {
        "order_id": order.id,
        "ref": order.external_ref,
        "status": order.status,
        "preferred_window": window,
        "emailed": emailed,
        "notice": (
            f"Appointment request {order.external_ref} logged for {window}. "
            "Most live screen-share sessions are scheduled within 24–72 hours (subject to availability). "
            "If your court deadline is under 72 hours, do not wait — submit directly on eFileTexas.gov using your Step Card."
        ),
    }
