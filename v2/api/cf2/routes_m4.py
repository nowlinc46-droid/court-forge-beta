"""M4 routes: Clerk's Hall (Station 8 E-Filing, Station 9 Service, Station 10 Default/Set-Aside)."""
from __future__ import annotations

import os
import re
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.services.case_truth import roll_non_court_day
from cf2 import clocks, departure_packet, docx_builder, motion_audit, packet_gates
from cf2.db import API_ROOT, get_db
from cf2.models import Case, ClaimDefense, Clock, Exhibit, Fact, Filing, Party, ServiceEvent

router = APIRouter(prefix="/api/v2/cases/{case_id}")
MAX_UPLOAD = 25 * 1024 * 1024

_PHONE_OR_SSN_RE = re.compile(r"^\d{3}-\d{2,3}-\d{4}$")
_CAUSE_PREFIXED_RE = re.compile(
    r"(?:cause|case|docket|action)\s*(?:no\.?|number|#)\s*[:.]?\s*([A-Z0-9]{1,5}(?:[-/][A-Z0-9]{1,6}){2,4}|[A-Z0-9]{2,6}[-/][A-Z0-9]{1,6}[-/][A-Z0-9\-/]{2,12}|[A-Z]{1,4}-\d{2,4}-\d{3,8})",
    re.IGNORECASE,
)
# Unprefixed Texas cause numbers must include at least one letter (e.g. 26-JP2-09114, 2026-DCV-1109-E, DC-26-04122) — never a 10-digit phone number!
CAUSE_RE = re.compile(
    r"(\b\d{2,4}[-/][A-Z]{1,5}\d{0,3}[-/]\d{3,8}(?:-[A-Z0-9]{1,3})?\b|\b[A-Z]{1,4}-\d{2,4}-\d{3,8}(?:-[A-Z0-9]{1,3})?\b)",
    re.IGNORECASE,
)

PLAINTIFF_SERVICE_METHODS = [
    {"id": "constable", "label": "County Constable", "hint": "Most common in Texas JP & County Courts (TRCP 103)"},
    {"id": "sheriff", "label": "County Sheriff", "hint": "Official county service (TRCP 103)"},
    {"id": "process_server", "label": "Certified Process Server", "hint": "JBCC-certified private server (TRCP 103)"},
    {"id": "certified_mail", "label": "Clerk Certified Mail", "hint": "Sent by the Court Clerk, return receipt requested (TRCP 106)"},
    {"id": "substituted", "label": "Court-Ordered Substituted Service", "hint": "Requires judge's order after failed attempts (TRCP 106(b))"},
]

DEFENDANT_SERVICE_METHODS = [
    {"id": "efile_eservice", "label": "eFileTexas Electronic Service", "hint": "Automatic copy sent to Plaintiff's lawyer/email (TRCP 21a)"},
    {"id": "certified_mail", "label": "Certified Mail", "hint": "USPS certified mail to Plaintiff or counsel (TRCP 21a)"},
    {"id": "email", "label": "Email Service", "hint": "Direct email copy when permitted (TRCP 21a)"},
    {"id": "hand_delivery", "label": "Hand Delivery", "hint": "Delivered in person with signed receipt (TRCP 21a)"},
]


BC_PLAINTIFF_SERVICE_METHODS = [
    {"id": "constable", "label": "Personal Service (Rule 4-3 · Form 15)", "hint": "Personal delivery to Defendant with Form 15 Affidavit of Personal Service (BCSC Rule 4-3 & 4-6)"},
    {"id": "process_server", "label": "BC Process Server", "hint": "Private process server who swears Form 15 Affidavit of Personal Service (Rule 4-6)"},
    {"id": "substituted", "label": "Alternative Service Order (Rule 4-4)", "hint": "Requires Supreme Court order if personal service is impracticable (Rule 4-4)"},
]

BC_DEFENDANT_SERVICE_METHODS = [
    {"id": "efile_eservice", "label": "Ordinary Service — Email / Fax (Rule 4-2)", "hint": "Delivered to Plaintiff's address for service (BCSC Rule 4-2)"},
    {"id": "certified_mail", "label": "Ordinary Mail to Address for Service (Rule 4-2)", "hint": "Deemed served 7 days after mailing (BCSC Rule 4-2(2))"},
    {"id": "hand_delivery", "label": "Personal Delivery to Address for Service", "hint": "Left at Plaintiff's address for service (BCSC Rule 4-2)"},
]


def _service_methods_for(case: Case) -> list[dict]:
    is_bc = (case.jurisdiction or "TX").upper() == "BC"
    if is_bc:
        return BC_DEFENDANT_SERVICE_METHODS if case.role == "defendant" else BC_PLAINTIFF_SERVICE_METHODS
    return DEFENDANT_SERVICE_METHODS if case.role == "defendant" else PLAINTIFF_SERVICE_METHODS


def _vault_dir() -> Path:
    return Path(os.environ.get("CF2_VAULT_DIR") or (API_ROOT / "data" / "vault"))


def _case(db: Session, case_id: str, require_station: str | None = None) -> Case:
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(404, "Case not found")
    if require_station and require_station not in (case.unlocked or []):
        raise HTTPException(409, f"{require_station} is locked. Its lesson is open, but actions unlock in order.")
    return case


def _extract_cause_number(text: str) -> str:
    txt = text or ""
    for m in _CAUSE_PREFIXED_RE.finditer(txt):
        cand = m.group(1).strip(" .,:;").upper()
        if cand and not _PHONE_OR_SSN_RE.match(cand):
            return cand
    for m in CAUSE_RE.finditer(txt):
        cand = m.group(1).strip(" .,:;").upper()
        if cand and not _PHONE_OR_SSN_RE.match(cand):
            return cand
    return ""


def _s06_filing(db: Session, case: Case) -> Filing | None:
    return db.scalars(select(Filing).where(Filing.case_id == case.id, Filing.station_id == "S06")).first()


REJECTION_CURE_GUIDES: dict[str, dict] = {
    "wrong_code": {
        "label": "Wrong Filing Code (#1 rejection cause)",
        "fix": "In eFileTexas, pick the exact Filing Code matching your document type and court (e.g., Original Petition vs. Original Answer) and resubmit promptly under TRCP 21(f)(6).",
    },
    "missing_signature": {
        "label": "Missing Signature or TRCP 57 Contact Info",
        "fix": "Return to Station 6, verify your /s/ signature, address, phone, and email are complete, re-download the PDF, and resubmit.",
    },
    "redaction": {
        "label": "Unredacted Sensitive Data (TRCP 21c)",
        "fix": "Remove any SSN, driver's license, bank/card account numbers, or minor names from your text or attached exhibits, then resubmit.",
    },
    "fee_waiver": {
        "label": "Missing Filing Fee or TRCP 145 Waiver",
        "fix": "Attach your TRCP 145 Statement of Inability from Station 7 or select a payment account in eFileTexas before resubmitting.",
    },
    "wrong_court": {
        "label": "Wrong Court or Cause Number",
        "fix": "Verify the exact Texas county, court tier (JP / County / District), and Cause Number (blank for new suits) and resubmit.",
    },
}


BC_REJECTION_CURE_GUIDES: dict[str, dict] = {
    "wrong_code": {
        "label": "Wrong Prescribed Form or CSO Document Type",
        "fix": "In BC CSO, select the official prescribed BCSC Form matching your filing (e.g., Form 1 Notice of Civil Claim or Form 2 Response to Civil Claim) and resubmit.",
    },
    "missing_signature": {
        "label": "Missing Signature or Address for Service (Rule 4-1)",
        "fix": "Verify your signature, street address for service in BC, email, and phone on the prescribed BCSC form and resubmit.",
    },
    "redaction": {
        "label": "Sensitive Personal Information Included",
        "fix": "Remove SIN, banking/card numbers, or restricted personal identifiers before uploading to BC CSO.",
    },
    "fee_waiver": {
        "label": "Missing CSO Registry Fee or Rule 20-5 Indigent Order",
        "fix": "Pay the BCSC registry fee in CSO or attach your Rule 20-5 Indigent Status Order before resubmitting.",
    },
    "wrong_court": {
        "label": "Wrong BC Registry or Court Tier",
        "fix": "Verify your BC Supreme Court Registry (e.g., Vancouver / Victoria) and tier (BCSC required for defamation or claims over $35,000 CAD).",
    },
}


def _filing_code_guide(case: Case) -> dict:
    is_bc = (case.jurisdiction or "TX").upper() == "BC"
    if is_bc:
        if case.role == "defendant":
            primary = "Response to Civil Claim (Form 2 — Rule 3-3)"
        else:
            primary = "Notice of Civil Claim (Form 1 — Rule 3-1)"
        companion = "Indigent Status Order / Application (BCSC Rule 20-5)" if case.fee_path == "fee_waiver" else ""
        return {"primary": primary, "companion": companion}
    if case.role == "defendant":
        primary = "Answer — Original Answer / General Denial"
    elif case.court_tier == "jp":
        primary = "Original Petition — Small Claims / Debt Claim (Justice Court)"
    else:
        primary = "Original Petition — Civil (New Case)"
    companion = "Statement of Inability to Afford Payment of Court Costs (TRCP 145)" if case.fee_path == "fee_waiver" else ""
    return {"primary": primary, "companion": companion}


# ---------- Station 8: Clerk Window 1 — 12-Step eFileTexas Pre-Flight & Clerk-Review Loop (Gate C)
def _s08_kit_gate_info(db: Session, case: Case) -> dict:
    """Return Whop paywall gate state for S08 Departure Packet (.zip). VIP/dev/paid users stay unlocked."""
    mode = (os.getenv("CF2_PAYWALL_MODE") or "beta_earned").strip().lower()
    trk = (case.track or "civil").strip().lower()
    if trk == "eviction":
        price_disp = "$49.00"
        checkout_url = (
            os.getenv("CF2_WHOP_EVICTION_URL")
            or "https://whop.com/courtforge-pro-se-courthouse/texas-housing-evictions-pass-trcp-510/"
        ).strip()
        product_kind = "eviction_suite"
        track_label = "Texas Housing & Evictions"
    elif trk == "family":
        price_disp = "$49.00"
        checkout_url = (
            os.getenv("CF2_WHOP_FAMILY_URL")
            or "https://whop.com/courtforge-pro-se-courthouse/texas-family-custody-suite"
        ).strip()
        product_kind = "family_suite"
        track_label = "Texas Family & Custody"
    else:
        from cf2 import routes_billing
        from cf2.cartridges import tx_municipal

        price_disp = routes_billing.binder_price_display()
        checkout_url = (os.getenv("CF2_WHOP_CIVIL_URL") or tx_municipal.WHOP_CIVIL_SUITE_URL).strip()
        product_kind = "civil_suite"
        track_label = "Texas Civil & Small Claims"

    if mode != "whop":
        return {
            "kit_locked": False,
            "kit_price_display": price_disp,
            "kit_checkout_url": checkout_url,
            "kit_track_label": track_label,
        }

    from cf2 import routes_billing, routes_services

    unlocked = routes_billing.is_binder_unlocked(db, case.id) or routes_services._case_has_whop_entitlement(
        db, case, product_kind
    )
    return {
        "kit_locked": not unlocked,
        "kit_price_display": price_disp,
        "kit_checkout_url": checkout_url,
        "kit_track_label": track_label,
    }


def _s08_out(db: Session, case: Case, notice: str = "") -> dict:
    filing = _s06_filing(db, case)
    chk = dict(case.efile_checklist or {})
    parties = db.scalars(select(Party).where(Party.case_id == case.id)).all()
    me = next((p for p in parties if p.is_user and p.side == case.role), None)
    signed_ok = bool(
        filing and filing.status in ("final", "filed")
        and me and me.name.strip() and me.address.strip() and me.phone.strip() and me.email.strip()
    )
    is_new_case = case.posture == "pre_suit"
    court_cause_ok = bool(case.court_tier) and (is_new_case or bool(case.cause_number.strip()))
    fee_ok = case.fee_path in ("pay_fee", "fee_waiver")
    code_guide = _filing_code_guide(case)
    rej_reason = chk.get("rejection_reason", "")
    is_bc = (case.jurisdiction or "TX").upper() == "BC"
    rej_guides = BC_REJECTION_CURE_GUIDES if is_bc else REJECTION_CURE_GUIDES
    doc_title = (
        ("Response to Civil Claim (Form 2)" if case.role == "defendant" else "Notice of Civil Claim (Form 1)")
        if is_bc
        else ("Defendant's Original Answer" if case.role == "defendant" else "Plaintiff's Original Petition")
    )

    kit_gate = _s08_kit_gate_info(db, case)
    return {
        "notice": notice,
        "doc_title": doc_title,
        "filing_status": filing.status if filing else "missing",
        "has_final_draft": bool(filing and filing.status in ("final", "filed")),
        "docx_url": f"/api/v2/cases/{case.id}/stations/S06/docx",
        "pdf_url": f"/api/v2/cases/{case.id}/stations/S08/pdf",
        "departure_zip_url": f"/api/v2/cases/{case.id}/stations/S08/departure-packet.zip",
        "kit_locked": kit_gate["kit_locked"],
        "kit_price_display": kit_gate["kit_price_display"],
        "kit_checkout_url": kit_gate["kit_checkout_url"],
        "kit_track_label": kit_gate["kit_track_label"],
        "guided_efile_booking_url": (os.getenv("CF2_GUIDED_EFILE_BOOKING_URL") or "").strip(),
        "has_waiver": case.fee_path == "fee_waiver",
        "waiver_docx_url": f"/api/v2/cases/{case.id}/stations/S07/docx",
        "cause_number": case.cause_number or "",
        "file_stamp_date": chk.get("file_stamp_date") or None,
        "today": clocks.today_tx().isoformat(),
        "receipt_uploaded": bool(filing and filing.receipt_key),
        "filed_outside_app": bool(chk.get("filed_outside_app")),
        "filing_code_guide": code_guide,
        "preflight_scan": (case.m6_state or {}).get("preflight_scan"),
        "preflight": {
            "signed": signed_ok,
            "redacted": True,
            "format_pdf": bool(filing and filing.status in ("final", "filed")),
            "court_cause": court_cause_ok,
            "court_cause_note": (
                "New case: registry file number is assigned by BC CSO upon filing."
                if (is_new_case and is_bc)
                else (
                    "New case: cause number stays blank — clerk assigns at filing."
                    if is_new_case
                    else (f"Existing case: {'File' if is_bc else 'Cause'} No. {case.cause_number}" if case.cause_number else f"Existing case: enter exact {'Registry File' if is_bc else 'Cause'} Number below.")
                )
            ),
            "filing_code_confirmed": bool(chk.get("filing_code_confirmed")),
            "fee_attached": fee_ok,
        },
        "envelope_status": chk.get("envelope_status", ""),  # "" | accepted | tech_rejected
        "clerk_status": chk.get("clerk_status", ""),  # "" | accepted | clerk_rejected
        "rejection_reason": rej_reason,
        "rejection_cure": rej_guides.get(rej_reason),
        "rejection_options": [{"id": k, "label": v["label"]} for k, v in rej_guides.items()],
        "checklist": {
            "downloaded": bool(chk.get("downloaded")),
            "redacted": bool(chk.get("redacted")),
            "submitted": bool(chk.get("submitted")),
            "filing_code_confirmed": bool(chk.get("filing_code_confirmed")),
        },
        "packet_docs": dict((case.m6_state or {}).get("packet_docs") or {}),
        "packet_gates": [g for g in packet_gates.evaluate_packet_gates(db, case) if g["packet"] == "petition"],
    }


class S08ChecklistIn(BaseModel):
    downloaded: bool | None = None
    redacted: bool | None = None
    submitted: bool | None = None
    filing_code_confirmed: bool | None = None
    envelope_status: str | None = None
    clerk_status: str | None = None
    rejection_reason: str | None = None
    file_stamp_date: date | None = None


class S08ConfirmIn(BaseModel):
    cause_number: str | None = None
    filed_outside_app: bool = False


@router.get("/packet-gates")
def get_all_packet_gates(case_id: str, db: Session = Depends(get_db)):
    """Return full foundational gate-document manifest (S06-S08 Petition, S09 Service, S10 Fork A)."""
    case = _case(db, case_id)
    return {
        "case_id": case.id,
        "jurisdiction": (case.jurisdiction or "TX").upper(),
        "role": case.role or "plaintiff",
        "court_tier": case.court_tier or "county",
        "gates": packet_gates.evaluate_packet_gates(db, case),
    }


VALID_COMPANION_KINDS = {"civil_case_info_sheet", "fee_receipt", "inability_statement", "petition_exhibits"}


@router.post("/stations/S08/companion")
async def upload_s08_companion(
    case_id: str,
    doc_kind: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Upload a separate Petition-packet companion document (CIS, fee receipt, inability statement, or petition exhibit).

    Acceptance Check #1: Never greens the Original Petition filing or Stage 4 by itself.
    """
    case = _case(db, case_id)
    if doc_kind not in VALID_COMPANION_KINDS:
        raise HTTPException(422, f"doc_kind must be one of {sorted(VALID_COMPANION_KINDS)}.")
    data = await file.read()
    if not data:
        raise HTTPException(422, "That file is empty.")
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "File is larger than 25 MB.")

    from cf2 import vault_storage

    name = re.sub(r"[^A-Za-z0-9._ -]", "_", file.filename or f"{doc_kind}.pdf")[:120]
    key = f"pkt_{doc_kind}_{uuid.uuid4().hex[:8]}_{name}"
    vault_storage.put_bytes(f"{case.id}/{key}", data, content_type=file.content_type or "application/octet-stream")

    m6 = dict(case.m6_state or {})
    pkt = dict(m6.get("packet_docs") or {})
    entry = {"filename": name, "storage_key": f"{case.id}/{key}", "uploaded_at": datetime.now(timezone.utc).isoformat()}
    if doc_kind == "petition_exhibits":
        ex_list = list(pkt.get("petition_exhibits") or [])
        ex_list.append(entry)
        pkt["petition_exhibits"] = ex_list
    else:
        pkt[doc_kind] = entry
    if doc_kind == "inability_statement":
        case.fee_path = "fee_waiver"
    elif doc_kind == "fee_receipt" and not case.fee_path:
        case.fee_path = "pay_fee"
    m6["packet_docs"] = pkt
    case.m6_state = m6
    db.commit()
    return _s08_out(db, case, notice=f"Uploaded companion document ({doc_kind}): {name}. Original Petition receipt is still required to green filing.")


@router.get("/stations/S08")
def get_s08(case_id: str, db: Session = Depends(get_db)):
    return _s08_out(db, _case(db, case_id))


@router.get("/stations/S08/pdf")
def download_s08_pdf(case_id: str, db: Session = Depends(get_db)):
    """Step [3]: Text-searchable 8.5x11 Letter-size PDF ready for eFileTexas."""
    case = _case(db, case_id)
    parties = db.scalars(select(Party).where(Party.case_id == case.id)).all()
    facts = db.scalars(select(Fact).where(Fact.case_id == case.id, Fact.confirmed.is_(True)).order_by(Fact.occurred_on)).all()
    claims = db.scalars(select(ClaimDefense).where(ClaimDefense.case_id == case.id)).all()
    exhibits = db.scalars(select(Exhibit).where(Exhibit.case_id == case.id).order_by(Exhibit.locker_no)).all()
    blob, filename = docx_builder.build_pleading_pdf(case, parties, facts, claims, exhibits)
    return Response(
        content=blob,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/stations/S08/departure-packet.zip")
def download_s08_departure_packet(
    case_id: str,
    filing_code: str = "",
    fee_mode: str = "",
    service_method: str = "",
    blank: bool = False,
    db: Session = Depends(get_db),
):
    """One-click Departure Packet .zip: 00_STEP_CARD PDF + named PDFs in exact portal upload order.

    Blocked (422) until a valid court tier is chosen for the case's ledger and claim family.
    """
    case = _case(db, case_id)
    kit_gate = _s08_kit_gate_info(db, case)
    if kit_gate["kit_locked"]:
        raise HTTPException(
            402,
            {
                "code": "PAYMENT_REQUIRED",
                "detail": f"{kit_gate['kit_track_label']} eFile Kit ({kit_gate['kit_price_display']} one-time) requires checkout unlock.",
                "price_display": kit_gate["kit_price_display"],
                "checkout_url": kit_gate["kit_checkout_url"],
            },
        )
    violation = departure_packet.tier_violation_for_case(db, case)
    if violation:
        raise HTTPException(422, violation)
    blob, filename = departure_packet.build_departure_packet_zip(
        db=db,
        case=case,
        filing_code=filing_code,
        fee_mode=fee_mode,
        service_method=service_method,
        blank=blank,
    )
    return Response(
        content=blob,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/stations/S08/motion-standards")
def get_s08_motion_standards(case_id: str, db: Session = Depends(get_db)):
    """1-to-1 Top 10 Foundational Motions catalog + saved audit history for Station 8 Side-by-Side Edu UI."""
    case = _case(db, case_id)
    audits = (case.m6_state or {}).get("motion_audits") or {}
    return {"motions": motion_audit.list_motion_standards(), "audits": audits}


@router.post("/stations/S08/motion-check/{motion_id}")
async def check_s08_motion_pdf(
    case_id: str,
    motion_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Side-by-side procedural completeness check of a user-drafted motion PDF — persisted to case Filing record."""
    case = _case(db, case_id)
    if not motion_audit.get_motion_standard(motion_id):
        raise HTTPException(404, "Unknown foundational motion.")
    data = await file.read()
    if not data or not data.startswith(b"%PDF"):
        raise HTTPException(422, "Please upload a valid .pdf file.")
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "PDF is larger than 25 MB.")

    result = motion_audit.audit_user_motion_pdf(motion_id, data, file.filename or "motion.pdf")
    result["checked_at"] = datetime.now(timezone.utc).isoformat()

    # Persist into Case.m6_state["motion_audits"] AND upsert Filing row for this motion
    m6 = dict(case.m6_state or {})
    audits = dict(m6.get("motion_audits") or {})
    audits[motion_id] = result
    m6["motion_audits"] = audits
    case.m6_state = m6

    existing_filing = db.scalars(
        select(Filing).where(Filing.case_id == case.id, Filing.station_id == "S08", Filing.doc_type == motion_id)
    ).first()
    new_status = "final" if result["ready"] else "draft"
    filing_meta = {
        "filename": result["filename"],
        "passed": result["passed"],
        "total": result["total"],
        "ready": result["ready"],
        "checked_at": result["checked_at"],
    }
    score_str = f"{result['passed']}/{result['total']}"
    if existing_filing:
        if existing_filing.status != "filed":
            existing_filing.status = new_status
        existing_filing.audit_score = score_str
        existing_filing.content = filing_meta
    else:
        db.add(Filing(
            case_id=case.id,
            station_id="S08",
            filed_by="mine",
            doc_type=motion_id,
            status=new_status,
            audit_score=score_str,
            content=filing_meta,
        ))

    db.commit()
    return result


@router.put("/stations/S08/checklist")
def put_s08_checklist(case_id: str, body: S08ChecklistIn, db: Session = Depends(get_db)):
    case = _case(db, case_id, require_station="S08")
    chk = dict(case.efile_checklist or {})
    for k in ("downloaded", "redacted", "submitted", "filing_code_confirmed"):
        v = getattr(body, k)
        if v is not None:
            chk[k] = v
    if body.envelope_status is not None:
        if body.envelope_status not in ("", "accepted", "tech_rejected"):
            raise HTTPException(422, "Invalid envelope status")
        chk["envelope_status"] = body.envelope_status
        if body.envelope_status == "tech_rejected":
            chk["clerk_status"] = ""
    if body.clerk_status is not None:
        if body.clerk_status not in ("", "accepted", "clerk_rejected"):
            raise HTTPException(422, "Invalid clerk status")
        chk["clerk_status"] = body.clerk_status
        if body.clerk_status == "accepted":
            chk["rejection_reason"] = ""
            filing = _s06_filing(db, case)
            if filing and filing.status == "final":
                filing.status = "filed"
    if body.rejection_reason is not None:
        if body.rejection_reason and body.rejection_reason not in REJECTION_CURE_GUIDES:
            raise HTTPException(422, "Unknown rejection reason")
        chk["rejection_reason"] = body.rejection_reason
    if body.file_stamp_date is not None:
        if body.file_stamp_date > clocks.today_tx():
            raise HTTPException(422, "File-stamp date cannot be in the future.")
        chk["file_stamp_date"] = body.file_stamp_date.isoformat()
    case.efile_checklist = chk
    db.commit()
    return _s08_out(db, case)


@router.post("/stations/S08/receipt")
async def upload_s08_receipt(case_id: str, file: UploadFile = File(...), db: Session = Depends(get_db)):
    case = _case(db, case_id)
    data = await file.read()
    if not data:
        raise HTTPException(422, "That receipt file is empty.")
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "File is larger than 25 MB.")

    from cf2 import vault_storage

    name = re.sub(r"[^A-Za-z0-9._ -]", "_", file.filename or "efile_receipt")[:120]
    key = f"receipt_{uuid.uuid4().hex[:8]}_{name}"
    vault_storage.put_bytes(f"{case.id}/{key}", data, content_type=file.content_type or "application/octet-stream")

    text = ""
    if name.lower().endswith(".pdf"):
        import fitz

        with fitz.open(stream=data, filetype="pdf") as pdf:
            text = "\n".join(p.get_text() for p in pdf)
    elif name.lower().endswith(".txt"):
        text = data.decode("utf-8", errors="ignore")

    found = _extract_cause_number(text) or _extract_cause_number(name)
    if found:
        cur = (case.cause_number or "").strip()
        if not cur or (found not in cur and len(found) >= len(cur)):
            case.cause_number = found

    filing = _s06_filing(db, case)
    if not filing:
        filing = Filing(
            case_id=case.id,
            station_id="S06",
            filed_by="mine",
            doc_type="answer" if case.role == "defendant" else "petition",
            status="filed",
        )
        db.add(filing)
    filing.receipt_key = f"{case.id}/{key}"
    filing.status = "filed"
    if (case.posture or "pre_suit") == "pre_suit":
        case.posture = "answered" if case.role == "defendant" else "filed"
    elif case.role == "defendant":
        case.posture = "answered"
    unlocked = list(case.unlocked or ["S01", "S02"])
    unlock_targets = ("S08", "S09", "S10", "S11", "S12", "S13", "S14", "S15") if case.role == "defendant" else ("S08", "S09")
    for sid in unlock_targets:
        if sid not in unlocked:
            unlocked.append(sid)
    case.unlocked = unlocked
    chk = dict(case.efile_checklist or {})
    chk["submitted"] = True
    case.efile_checklist = chk
    db.commit()

    notice = (
        f"Receipt logged & Cause No. {found} captured automatically."
        if found
        else "Filing receipt logged — your pleading is marked FILED."
    )
    return _s08_out(db, case, notice=notice)


@router.post("/stations/S08/confirm-filed")
def confirm_s08_filed(case_id: str, body: S08ConfirmIn, db: Session = Depends(get_db)):
    """Server-enforced Gate C: requires a real receipt or file-stamped document to mark FILED.

    'Filed outside app' without proof records status='needs_proof' (never green/filed).
    """
    case = _case(db, case_id, require_station="S08")
    filing = _s06_filing(db, case)
    has_proof = bool(filing and (filing.receipt_key or filing.file_stamp_date))

    if body.cause_number is not None and body.cause_number.strip():
        cleaned = re.sub(r"[^A-Za-z0-9\-/ ]", "", body.cause_number.strip()).upper()[:64]
        case.cause_number = cleaned

    chk = dict(case.efile_checklist or {})
    if body.filed_outside_app and not has_proof:
        if not filing:
            filing = Filing(
                case_id=case.id,
                station_id="S06",
                doc_type="answer" if case.role == "defendant" else "petition",
                status="needs_proof",
            )
            db.add(filing)
        else:
            filing.status = "needs_proof"
        chk["filed_outside_app"] = True
        chk["needs_proof"] = True
        chk.pop("submitted", None)
        case.efile_checklist = chk
        db.commit()
        return _s08_out(
            db,
            case,
            notice="Logged as filed outside app (needs proof) — drop your eFile receipt or file-stamped copy to mark FILED.",
        )

    if not has_proof:
        raise HTTPException(
            422,
            "Upload your eFile receipt or file-stamped copy first (or tap 'Filed outside app' to save as needs_proof).",
        )

    filing.status = "filed"
    chk["submitted"] = True
    chk.pop("needs_proof", None)
    if body.filed_outside_app:
        chk["filed_outside_app"] = True
    case.efile_checklist = chk
    db.commit()
    return _s08_out(db, case, notice="Filing confirmed at Clerk Window 1.")


ALLOWED_COURT_PROOF_EXTS = {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".heic", ".tif", ".tiff", ".txt"}


def _validate_court_proof_upload(filename: str | None, data: bytes, label: str = "file") -> None:
    if not data:
        raise HTTPException(422, f"That {label} is empty.")
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "File is larger than 25 MB.")
    fn = (filename or "").strip().lower()
    if "." in fn:
        ext = "." + fn.rsplit(".", 1)[-1]
        if ext not in ALLOWED_COURT_PROOF_EXTS:
            raise HTTPException(
                422,
                f"Unsupported file type '{ext}' for court proof. Upload a PDF, image (PNG/JPG/WEBP/TIFF/HEIC), or TXT copy.",
            )


def _s06_petition_filed_on(db: Session, case: Case) -> date | None:
    fl = db.scalars(select(Filing).where(Filing.case_id == case.id, Filing.station_id == "S06")).first()
    if fl and fl.file_stamp_date:
        return fl.file_stamp_date
    ev_meta = (case.m6_state or {}).get("eviction") or {}
    raw = ev_meta.get("petition_filed_date")
    if raw:
        try:
            return date.fromisoformat(str(raw))
        except ValueError:
            pass
    return None


# ---------- Station 9: Clerk Window 2 — Citation & Service of Process
def _sync_s09_answer_clock(db: Session, case: Case, ev: ServiceEvent | None) -> None:
    """Create or refresh the S09 Answer clock ONLY when a Return of Service is on file."""
    if not ev or not ev.return_key or not ev.served_on or case.role != "plaintiff" or not case.court_tier:
        return
    pet_on = _s06_petition_filed_on(db, case) if clocks.is_eviction_case(case) else None
    ans = clocks.answer_deadline(case.court_tier, ev.served_on, eviction=clocks.is_eviction_case(case), petition_filed_on=pet_on)
    db.execute(delete(Clock).where(Clock.case_id == case.id, Clock.station_id == "S09"))
    db.add(
        Clock(
            case_id=case.id,
            station_id="S09",
            kind="answer",
            label=ans.label,
            basis=ans.basis,
            roll_note=ans.roll_note,
            trigger_date=ans.trigger_date,
            due_date=ans.due_date,
            rule_cite=ans.rule_cite,
        )
    )


def _s09_out(db: Session, case: Case, notice: str = "") -> dict:
    ev = db.scalars(select(ServiceEvent).where(ServiceEvent.case_id == case.id)).first()
    methods = _service_methods_for(case)
    answer_clock = None
    if ev and ev.return_key and ev.served_on and case.role == "plaintiff" and case.court_tier:
        pet_on = _s06_petition_filed_on(db, case) if clocks.is_eviction_case(case) else None
        answer_clock = clocks.answer_deadline(
            case.court_tier, ev.served_on, eviction=clocks.is_eviction_case(case), petition_filed_on=pet_on
        ).as_dict()
    svc_chain = dict((case.m6_state or {}).get("service_chain") or {})
    return {
        "notice": notice,
        "role": case.role,
        "methods": methods,
        "today": clocks.today_tx().isoformat(),
        "event": {
            "method": ev.method,
            "served_on": ev.served_on.isoformat() if ev.served_on else None,
            "return_uploaded": bool(ev.return_key),
            "return_filed_on": svc_chain.get("return_filed_on"),
        } if ev else None,
        "service_chain": {
            "citation_requested_on": svc_chain.get("citation_requested_on"),
            "issued_citation": svc_chain.get("issued_citation"),
            "return_uploaded": bool(ev and ev.return_key),
            "return_filed_on": svc_chain.get("return_filed_on"),
        },
        "packet_gates": [g for g in packet_gates.evaluate_packet_gates(db, case) if g["packet"] == "service"],
        "answer_clock": answer_clock,
    }


class S09In(BaseModel):
    method: str | None = None
    served_on: date | None = None
    return_filed_on: date | None = None


@router.get("/stations/S09")
def get_s09(case_id: str, db: Session = Depends(get_db)):
    return _s09_out(db, _case(db, case_id))


@router.put("/stations/S09")
def put_s09(case_id: str, body: S09In, db: Session = Depends(get_db)):
    case = _case(db, case_id, require_station="S09")
    valid_methods = {m["id"] for m in _service_methods_for(case)}
    ev = db.scalars(select(ServiceEvent).where(ServiceEvent.case_id == case.id)).first()
    if not ev:
        ev = ServiceEvent(case_id=case.id, method="")
        db.add(ev)

    if body.method is not None:
        if body.method not in valid_methods:
            raise HTTPException(422, "Unknown service method")
        ev.method = body.method
    if body.served_on is not None:
        if body.served_on > clocks.today_tx():
            raise HTTPException(422, "Service date cannot be in the future.")
        ev.served_on = body.served_on
        _sync_s09_answer_clock(db, case, ev)
    if body.return_filed_on is not None:
        if body.return_filed_on > clocks.today_tx():
            raise HTTPException(422, "Return filing date cannot be in the future.")
        m6 = dict(case.m6_state or {})
        sc = dict(m6.get("service_chain") or {})
        sc["return_filed_on"] = body.return_filed_on.isoformat()
        m6["service_chain"] = sc
        case.m6_state = m6
    db.commit()
    return _s09_out(db, case)


class CitationRequestIn(BaseModel):
    requested_on: date | None = None


class IssuedCitationConfirmIn(BaseModel):
    cause_number: str | None = None
    served_on: date | None = None


@router.post("/stations/S09/citation-request")
def log_s09_citation_request(case_id: str, body: CitationRequestIn, db: Session = Depends(get_db)):
    """State 1 of S09: User requests clerk to issue citation (waiting state only; never greens service or arms Answer clock)."""
    case = _case(db, case_id)
    req_d = body.requested_on or clocks.today_tx()
    if req_d > clocks.today_tx():
        raise HTTPException(422, "Citation request date cannot be in the future.")
    m6 = dict(case.m6_state or {})
    sc = dict(m6.get("service_chain") or {})
    sc["citation_requested_on"] = req_d.isoformat()
    m6["service_chain"] = sc
    case.m6_state = m6
    db.commit()
    return _s09_out(db, case, notice=f"Citation request logged ({req_d.isoformat()}). Waiting for court-issued Citation — service is NOT green yet.")


@router.post("/stations/S09/issued-citation")
async def upload_s09_issued_citation(case_id: str, file: UploadFile = File(...), db: Session = Depends(get_db)):
    """State 2 of S09: Court-issued Citation + Petition copy.

    Plaintiff: dispatches for service (does NOT prove service or arm Answer clock).
    Defendant: incoming served document parsed PENDING (never pretends Defendant filed the Petition).
    """
    case = _case(db, case_id)
    data = await file.read()
    if not data:
        raise HTTPException(422, "That file is empty.")
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "File is larger than 25 MB.")

    from cf2 import vault_storage

    name = re.sub(r"[^A-Za-z0-9._ -]", "_", file.filename or "issued_citation.pdf")[:120]
    key = f"citation_{uuid.uuid4().hex[:8]}_{name}"
    vault_storage.put_bytes(f"{case.id}/{key}", data, content_type=file.content_type or "application/octet-stream")

    text = ""
    if name.lower().endswith(".pdf"):
        try:
            import fitz
            with fitz.open(stream=data, filetype="pdf") as pdf:
                text = "\n".join(p.get_text() for p in pdf)
        except Exception:
            text = ""
    elif name.lower().endswith(".txt"):
        text = data.decode("utf-8", errors="ignore")

    parsed_cause = _extract_cause_number(text) or _extract_cause_number(name)
    is_def = (case.role or "plaintiff").lower() == "defendant"
    m6 = dict(case.m6_state or {})
    sc = dict(m6.get("service_chain") or {})
    sc["issued_citation"] = {
        "filename": name,
        "storage_key": f"{case.id}/{key}",
        "direction": "incoming_served" if is_def else "court_issued",
        "parsed_cause_number": parsed_cause,
        "confirmed": not is_def,  # Defendant must explicitly confirm PENDING caption/cause/service date
    }
    m6["service_chain"] = sc
    case.m6_state = m6
    db.commit()
    notice = (
        f"Served Citation + Petition copy logged ({name}) — confirm cause number & service date PENDING before arming your Answer clock."
        if is_def
        else f"Issued Citation + Petition copy logged ({name}) — dispatch to constable/server; Return of Service is still required to green S09."
    )
    return _s09_out(db, case, notice=notice)


@router.post("/stations/S09/issued-citation/confirm")
def confirm_s09_issued_citation(case_id: str, body: IssuedCitationConfirmIn, db: Session = Depends(get_db)):
    """Defendant confirms PENDING fields from served Citation + Petition copy (never marks Defendant as Petitioner)."""
    case = _case(db, case_id)
    m6 = dict(case.m6_state or {})
    sc = dict(m6.get("service_chain") or {})
    iss = dict(sc.get("issued_citation") or {})
    if not iss:
        raise HTTPException(404, "No issued citation uploaded yet.")
    if body.cause_number and body.cause_number.strip():
        case.cause_number = re.sub(r"[^A-Za-z0-9\-/ ]", "", body.cause_number.strip()).upper()[:64]
    if body.served_on is not None:
        if body.served_on > clocks.today_tx():
            raise HTTPException(422, "Service date cannot be in the future.")
        case.served_on = body.served_on
    iss["confirmed"] = True
    sc["issued_citation"] = iss
    m6["service_chain"] = sc
    case.m6_state = m6
    if (case.role or "").lower() == "defendant":
        unlocked = list(case.unlocked or ["S01", "S02"])
        if "S10" not in unlocked:
            unlocked.append("S10")
            case.unlocked = unlocked
    db.commit()
    return _s09_out(db, case, notice="Served Citation details confirmed — Stage 6 (Answer / Default Guard) unlocked.")


@router.post("/stations/S09/return")
async def upload_s09_return(
    case_id: str,
    file: UploadFile = File(...),
    return_filed_on: str = Form(""),
    db: Session = Depends(get_db),
):
    case = _case(db, case_id, require_station="S09")
    data = await file.read()
    _validate_court_proof_upload(file.filename, data, "Return of Service file")

    filed_d = clocks.today_tx()
    if return_filed_on.strip():
        try:
            filed_d = date.fromisoformat(return_filed_on.strip())
        except ValueError:
            raise HTTPException(422, "Invalid return_filed_on date format (use YYYY-MM-DD).")
        if filed_d > clocks.today_tx():
            raise HTTPException(422, "Return of Service filing date cannot be in the future.")

    from cf2 import vault_storage

    name = re.sub(r"[^A-Za-z0-9._ -]", "_", file.filename or "return_of_service")[:120]
    key = f"return_{uuid.uuid4().hex[:8]}_{name}"
    vault_storage.put_bytes(f"{case.id}/{key}", data, content_type=file.content_type or "application/octet-stream")

    ev = db.scalars(select(ServiceEvent).where(ServiceEvent.case_id == case.id)).first()
    if not ev:
        ev = ServiceEvent(case_id=case.id, method="")
        db.add(ev)
    ev.return_key = f"{case.id}/{key}"
    if not ev.served_on and case.served_on:
        ev.served_on = case.served_on
    m6 = dict(case.m6_state or {})
    sc = dict(m6.get("service_chain") or {})
    sc["return_filed_on"] = filed_d.isoformat()
    m6["service_chain"] = sc
    case.m6_state = m6
    _sync_s09_answer_clock(db, case, ev)
    unlocked = list(case.unlocked or ["S01", "S02"])
    if "S10" not in unlocked:
        unlocked.append("S10")
        case.unlocked = unlocked
    db.commit()
    return _s09_out(db, case, notice=f"Return of Service filed in your case record (clerk filing date: {filed_d.isoformat()}) — Stage 6 (Answer / Default) unlocked.")


# ---------- Station 10: Clerk Window 3 — Default Judgment or Set-Aside Desk
def _s10_out(db: Session, case: Case, notice: str = "") -> dict:
    d = dict(case.default_packet or {})
    set_aside_clock = None
    if case.role == "defendant" and d.get("judgment_on"):
        try:
            jd = date.fromisoformat(d["judgment_on"])
            days = 14 if case.court_tier == "jp" else 30
            due, _, note = roll_non_court_day(jd + timedelta(days=days))
            cite = "TRCP 505.3 (14 days JP)" if case.court_tier == "jp" else "TRCP 329b (30 days County/District)"
            set_aside_clock = clocks.ClockResult(
                "set_aside", "Deadline to file Motion to Set Aside / New Trial", jd, due, cite,
                f"{days} calendar days after the default judgment was signed.", note.strip()
            ).as_dict()
        except ValueError:
            pass

    if case.role == "defendant":
        ready = bool(d.get("accident_mistake") and d.get("meritorious_defense") and d.get("no_delay"))
    else:
        ready = bool(d.get("scra_checked") and d.get("last_known_address"))

    filings = list(db.scalars(select(Filing).where(Filing.case_id == case.id)).all())
    ans_fl = next(
        (
            f for f in filings
            if f.status == "filed"
            and (f.doc_type or "").lower() in {"answer", "original_answer", "opposing_original_answer"}
            and (case.role != "defendant" or f.filed_by == "opposing")
        ),
        None,
    )
    def_fl = next(
        (f for f in filings if f.status == "filed" and "default" in (f.doc_type or "").lower()),
        None,
    )
    fork_status = "answer_filed" if ans_fl else ("default_filed" if def_fl else "open")

    ans_clk = db.scalars(select(Clock).where(Clock.case_id == case.id, Clock.station_id == "S09", Clock.kind == "answer")).first()
    today_tx = clocks.today_tx()
    answer_deadline = None
    if ans_clk and ans_clk.due_date:
        answer_deadline = {
            "due_date": ans_clk.due_date.isoformat(),
            "due_display": ans_clk.due_date.strftime("%a, %b %d, %Y"),
            "passed": today_tx > ans_clk.due_date,
            "rule_cite": ans_clk.rule_cite or "",
        }

    jur = (case.jurisdiction or "TX").upper()
    tier = (case.court_tier or "").lower()
    trcp_107h = None
    ret_iso = ((case.m6_state or {}).get("service_chain") or {}).get("return_filed_on")
    if jur == "TX" and case.role == "plaintiff" and tier in ("county", "district"):
        if ret_iso:
            try:
                trcp_107h = clocks.return_on_file_10_day_ready(date.fromisoformat(str(ret_iso)), today=today_tx)
            except ValueError:
                trcp_107h = None

    default_blockers: list[str] = []
    if case.role != "defendant":
        if not answer_deadline:
            default_blockers.append("Upload signed Return of Service (S09) to compute Defendant's Answer deadline.")
        elif not answer_deadline["passed"]:
            default_blockers.append(f"Answer deadline ({answer_deadline['due_display']}) has not passed yet.")
        if jur == "TX" and tier in ("county", "district"):
            if not trcp_107h:
                default_blockers.append("Log the Return of Service clerk filing date (TRCP 107(h) 10-day rule).")
            elif not trcp_107h["ready"]:
                default_blockers.append(
                    f"TRCP 107(h): Return of Service must be on file 10 full days before default judgment (earliest: {trcp_107h['earliest_default_display']})."
                )
        if not d.get("scra_affidavit_key"):
            default_blockers.append("Upload SCRA Military Status Affidavit / DMDC report (50 U.S.C. § 3931).")
        if not d.get("last_known_address"):
            default_blockers.append("Confirm Certificate of Last Known Mailing Address (TRCP 239a).")

    default_eligible = (case.role != "defendant") and (len(default_blockers) == 0)
    if case.role != "defendant":
        ready = default_eligible

    return {
        "notice": notice,
        "role": case.role,
        "today": today_tx.isoformat(),
        "fork_status": fork_status,
        "answer_filing": (
            {
                "filed_on": ans_fl.file_stamp_date.isoformat() if ans_fl.file_stamp_date else None,
                "filename": (ans_fl.content or {}).get("filename", ans_fl.receipt_key or "Answer on file"),
            }
            if ans_fl
            else None
        ),
        "default_filing": (
            {
                "filed_on": def_fl.file_stamp_date.isoformat() if def_fl.file_stamp_date else None,
                "filename": (def_fl.content or {}).get("filename", def_fl.receipt_key or "Default Packet on file"),
            }
            if def_fl
            else None
        ),
        "answer_deadline": answer_deadline,
        "trcp_107h": trcp_107h,
        "scra_affidavit_uploaded": bool(d.get("scra_affidavit_key")),
        "scra_affidavit_filename": d.get("scra_affidavit_filename") or "",
        "default_eligible": default_eligible,
        "default_blockers": default_blockers,
        "packet": {
            "scra_checked": bool(d.get("scra_checked")),
            "scra_affidavit_uploaded": bool(d.get("scra_affidavit_key")),
            "last_known_address": bool(d.get("last_known_address")),
            "damages_type": d.get("damages_type", "liquidated"),
            "accident_mistake": bool(d.get("accident_mistake")),
            "meritorious_defense": bool(d.get("meritorious_defense")),
            "no_delay": bool(d.get("no_delay")),
            "judgment_on": d.get("judgment_on"),
        },
        "answer_packet": dict((case.m6_state or {}).get("answer_packet") or {}),
        "packet_gates": [g for g in packet_gates.evaluate_packet_gates(db, case) if g["packet"] == "answer"],
        "packet_ready": ready,
        "set_aside_clock": set_aside_clock,
        "docx_url": f"/api/v2/cases/{case.id}/stations/S10/docx",
    }


class S10In(BaseModel):
    scra_checked: bool | None = None
    last_known_address: bool | None = None
    damages_type: str | None = None
    accident_mistake: bool | None = None
    meritorious_defense: bool | None = None
    no_delay: bool | None = None
    judgment_on: date | None = None


@router.get("/stations/S10")
def get_s10(case_id: str, db: Session = Depends(get_db)):
    return _s10_out(db, _case(db, case_id))


@router.put("/stations/S10")
def put_s10(case_id: str, body: S10In, db: Session = Depends(get_db)):
    case = _case(db, case_id, require_station="S10")
    d = dict(case.default_packet or {})
    for k in ("scra_checked", "last_known_address", "accident_mistake", "meritorious_defense", "no_delay"):
        v = getattr(body, k)
        if v is not None:
            d[k] = v
    if body.damages_type is not None:
        if body.damages_type not in ("liquidated", "unliquidated"):
            raise HTTPException(422, "Invalid damages type")
        d["damages_type"] = body.damages_type
    if body.judgment_on is not None:
        if body.judgment_on > clocks.today_tx():
            raise HTTPException(422, "Judgment date cannot be in the future.")
        d["judgment_on"] = body.judgment_on.isoformat()
    case.default_packet = d
    db.commit()
    return _s10_out(db, case)


@router.post("/stations/S10/answer")
async def upload_s10_answer(
    case_id: str,
    file: UploadFile = File(...),
    filed_on: str = Form(""),
    db: Session = Depends(get_db),
):
    """Fork A: Record Defendant's filed Original Answer -> greens Stage 6, moots Default, unlocks S11 Courtroom."""
    case = _case(db, case_id)
    data = await file.read()
    if not data:
        raise HTTPException(422, "That Answer file is empty.")
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "File is larger than 25 MB.")

    stamp_date = clocks.today_tx()
    if filed_on.strip():
        try:
            stamp_date = date.fromisoformat(filed_on.strip())
        except ValueError:
            raise HTTPException(422, "Invalid filed date format (use YYYY-MM-DD).")
        if stamp_date > clocks.today_tx():
            raise HTTPException(422, "Answer filed date cannot be in the future.")

    from cf2 import vault_storage

    name = re.sub(r"[^A-Za-z0-9._ -]", "_", file.filename or "opposing_answer")[:120]
    key = f"answer_{uuid.uuid4().hex[:8]}_{name}"
    vault_storage.put_bytes(f"{case.id}/{key}", data, content_type=file.content_type or "application/octet-stream")

    existing = db.scalars(
        select(Filing).where(
            Filing.case_id == case.id,
            Filing.station_id == "S10",
            Filing.doc_type == "opposing_original_answer",
        )
    ).first()
    if existing:
        existing.status = "filed"
        existing.file_stamp_date = stamp_date
        existing.receipt_key = f"{case.id}/{key}"
        existing.content = {"filename": name, "filed_on": stamp_date.isoformat()}
    else:
        db.add(
            Filing(
                case_id=case.id,
                station_id="S10",
                filed_by="opposing",
                doc_type="opposing_original_answer",
                status="filed",
                file_stamp_date=stamp_date,
                receipt_key=f"{case.id}/{key}",
                content={"filename": name, "filed_on": stamp_date.isoformat()},
            )
        )

    case.posture = "answered"
    unlocked = list(case.unlocked or ["S01", "S02"])
    for sid in ("S10", "S11", "S12", "S13", "S14", "S15"):
        if sid not in unlocked:
            unlocked.append(sid)
    case.unlocked = unlocked

    # Auto-anchor Initial Disclosures clock on S11 (triggered event, NOT an Answer attachment)
    is_bc = (case.jurisdiction or "TX").upper() == "BC"
    if is_bc:
        from cf2.cartridges.bc import roll_bc_non_court_day
        due_bc, roll_bc = roll_bc_non_court_day(stamp_date + timedelta(days=35))
        db.execute(delete(Clock).where(Clock.case_id == case.id, Clock.station_id == "S11", Clock.kind == "bc_list_of_documents"))
        db.add(
            Clock(
                case_id=case.id,
                station_id="S11",
                kind="bc_list_of_documents",
                label="Form 22 List of Documents Due (35 Days)",
                basis="35 days after end of pleading period under BCSC Civil Rules, Rule 7-1(1).",
                roll_note=roll_bc,
                trigger_date=stamp_date,
                due_date=due_bc,
                rule_cite="BCSC Civil Rules, Rule 7-1(1)",
            )
        )
    elif (case.court_tier or "county").lower() != "jp":
        due_disc, _, roll_note = roll_non_court_day(stamp_date + timedelta(days=30))
        db.execute(delete(Clock).where(Clock.case_id == case.id, Clock.station_id == "S11", Clock.kind == "disclosures"))
        db.add(
            Clock(
                case_id=case.id,
                station_id="S11",
                kind="disclosures",
                label="Required Initial Disclosures (TRCP 194.2)",
                basis="30 calendar days after Defendant's first Answer is filed.",
                roll_note=roll_note.strip(),
                trigger_date=stamp_date,
                due_date=due_disc,
                rule_cite="TRCP 194.2",
            )
        )

    db.commit()
    return _s10_out(
        db,
        case,
        notice=f"✓ Defendant's Original Answer logged (filed {stamp_date.isoformat()}) — Stage 6 green, Default mooted, Courtroom unlocked.",
    )


class AnswerPacketIn(BaseModel):
    counterclaim_mode: str | None = None  # none | contained_in_answer | separate_upload
    counterclaim_amount: float | None = None
    jury_demand_mode: str | None = None  # none | in_pleading | separate_upload
    certificate_of_service_mode: str | None = None  # none | included_in_pleading | separate_upload


class AnswerCommitIn(BaseModel):
    filed_on: date | None = None
    cause_number: str | None = None
    counterclaim_mode: str | None = None
    counterclaim_amount: float | None = None
    jury_demand_mode: str | None = None
    certificate_of_service_mode: str | None = None


@router.put("/stations/S10/answer-packet")
def put_s10_answer_packet(case_id: str, body: AnswerPacketIn, db: Session = Depends(get_db)):
    """Update conditional Answer-packet items (Counterclaim, Jury Demand, Certificate of Service).

    Counterclaim amount is strictly isolated from the plaintiff damages ledger.
    """
    case = _case(db, case_id)
    m6 = dict(case.m6_state or {})
    ap = dict(m6.get("answer_packet") or {})
    if body.counterclaim_mode is not None:
        if body.counterclaim_mode not in ("none", "contained_in_answer", "separate_upload"):
            raise HTTPException(422, "Invalid counterclaim_mode")
        ap["counterclaim_mode"] = body.counterclaim_mode
        if body.counterclaim_mode == "none":
            ap.pop("counterclaim_amount", None)
    if body.counterclaim_amount is not None:
        if body.counterclaim_amount < 0:
            raise HTTPException(422, "Counterclaim amount cannot be negative.")
        ap["counterclaim_amount"] = round(float(body.counterclaim_amount), 2)
    if body.jury_demand_mode is not None:
        if body.jury_demand_mode not in ("none", "in_pleading", "separate_upload"):
            raise HTTPException(422, "Invalid jury_demand_mode")
        ap["jury_demand_mode"] = body.jury_demand_mode
        if body.jury_demand_mode != "none":
            m6["trial_mode"] = "jury"
    if body.certificate_of_service_mode is not None:
        if body.certificate_of_service_mode not in ("none", "included_in_pleading", "separate_upload"):
            raise HTTPException(422, "Invalid certificate_of_service_mode")
        ap["certificate_of_service_mode"] = body.certificate_of_service_mode
    m6["answer_packet"] = ap
    case.m6_state = m6
    db.commit()
    return _s10_out(db, case)


@router.post("/stations/S10/answer/parse")
async def parse_s10_answer_pending(case_id: str, file: UploadFile = File(...), db: Session = Depends(get_db)):
    """Drop an opposing Answer for PENDING review — does NOT green Fork A or unlock S11 until user confirms."""
    case = _case(db, case_id)
    data = await file.read()
    if not data:
        raise HTTPException(422, "That Answer file is empty.")
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "File is larger than 25 MB.")

    from cf2 import vault_storage

    name = re.sub(r"[^A-Za-z0-9._ -]", "_", file.filename or "opposing_answer.pdf")[:120]
    key = f"pending_answer_{uuid.uuid4().hex[:8]}_{name}"
    vault_storage.put_bytes(f"{case.id}/{key}", data, content_type=file.content_type or "application/octet-stream")

    text = ""
    if name.lower().endswith(".pdf"):
        try:
            import fitz
            with fitz.open(stream=data, filetype="pdf") as pdf:
                text = "\n".join(p.get_text() for p in pdf)
        except Exception:
            text = ""
    elif name.lower().endswith(".txt"):
        text = data.decode("utf-8", errors="ignore")

    low = text.lower()
    detected_cause = _extract_cause_number(text) or _extract_cause_number(name)
    pending = {
        "filename": name,
        "storage_key": f"{case.id}/{key}",
        "detected_cause_number": detected_cause,
        "detected_counterclaim": "counterclaim" in low or "counter-claim" in low,
        "detected_jury_demand": "jury demand" in low or "demands a jury" in low or "trial by jury" in low,
        "detected_certificate_of_service": "certificate of service" in low,
        "suggested_filed_on": clocks.today_tx().isoformat(),
    }
    m6 = dict(case.m6_state or {})
    ap = dict(m6.get("answer_packet") or {})
    ap["pending_answer"] = pending
    m6["answer_packet"] = ap
    case.m6_state = m6
    db.commit()
    return _s10_out(db, case, notice=f"Opposing Answer parsed PENDING ({name}) — confirm below to green Fork A and unlock Discovery.")


@router.post("/stations/S10/answer/commit")
def commit_s10_answer_pending(case_id: str, body: AnswerCommitIn, db: Session = Depends(get_db)):
    """User confirms PENDING opposing Answer -> greens Fork A, clears Default, unlocks S11-S15, spawns Disclosures clock."""
    case = _case(db, case_id)
    m6 = dict(case.m6_state or {})
    ap = dict(m6.get("answer_packet") or {})
    pending = ap.get("pending_answer")
    if not pending:
        raise HTTPException(404, "No pending Answer to confirm.")

    stamp_date = body.filed_on or clocks.today_tx()
    if stamp_date > clocks.today_tx():
        raise HTTPException(422, "Answer filed date cannot be in the future.")

    if body.cause_number and body.cause_number.strip():
        case.cause_number = re.sub(r"[^A-Za-z0-9\-/ ]", "", body.cause_number.strip()).upper()[:64]

    is_bc = (case.jurisdiction or "TX").upper() == "BC"
    doc_type = "bc_response_to_civil_claim" if is_bc else "opposing_original_answer"
    existing = db.scalars(
        select(Filing).where(Filing.case_id == case.id, Filing.station_id == "S10", Filing.doc_type == doc_type)
    ).first()
    if existing:
        existing.status = "filed"
        existing.file_stamp_date = stamp_date
        existing.receipt_key = pending["storage_key"]
        existing.content = {"filename": pending["filename"], "filed_on": stamp_date.isoformat()}
    else:
        db.add(
            Filing(
                case_id=case.id,
                station_id="S10",
                filed_by="opposing",
                doc_type=doc_type,
                status="filed",
                file_stamp_date=stamp_date,
                receipt_key=pending["storage_key"],
                content={"filename": pending["filename"], "filed_on": stamp_date.isoformat()},
            )
        )

    if body.counterclaim_mode in ("none", "contained_in_answer", "separate_upload"):
        ap["counterclaim_mode"] = body.counterclaim_mode
    if body.counterclaim_amount is not None and body.counterclaim_amount >= 0:
        ap["counterclaim_amount"] = round(float(body.counterclaim_amount), 2)
    if body.jury_demand_mode in ("none", "in_pleading", "separate_upload"):
        ap["jury_demand_mode"] = body.jury_demand_mode
        if body.jury_demand_mode != "none":
            m6["trial_mode"] = "jury"
    if body.certificate_of_service_mode in ("none", "included_in_pleading", "separate_upload"):
        ap["certificate_of_service_mode"] = body.certificate_of_service_mode
    ap.pop("pending_answer", None)
    m6["answer_packet"] = ap
    case.m6_state = m6

    case.posture = "answered"
    unlocked = list(case.unlocked or ["S01", "S02"])
    for sid in ("S10", "S11", "S12", "S13", "S14", "S15"):
        if sid not in unlocked:
            unlocked.append(sid)
    case.unlocked = unlocked

    if is_bc:
        from cf2.cartridges.bc import roll_bc_non_court_day
        due_bc, roll_bc = roll_bc_non_court_day(stamp_date + timedelta(days=35))
        db.execute(delete(Clock).where(Clock.case_id == case.id, Clock.station_id == "S11", Clock.kind == "bc_list_of_documents"))
        db.add(
            Clock(
                case_id=case.id,
                station_id="S11",
                kind="bc_list_of_documents",
                label="Form 22 List of Documents Due (35 Days)",
                basis="35 days after end of pleading period under BCSC Civil Rules, Rule 7-1(1).",
                roll_note=roll_bc,
                trigger_date=stamp_date,
                due_date=due_bc,
                rule_cite="BCSC Civil Rules, Rule 7-1(1)",
            )
        )
    elif (case.court_tier or "county").lower() != "jp":
        due_disc, _, roll_note = roll_non_court_day(stamp_date + timedelta(days=30))
        db.execute(delete(Clock).where(Clock.case_id == case.id, Clock.station_id == "S11", Clock.kind == "disclosures"))
        db.add(
            Clock(
                case_id=case.id,
                station_id="S11",
                kind="disclosures",
                label="Required Initial Disclosures (TRCP 194.2)",
                basis="30 calendar days after Defendant's first Answer is filed.",
                roll_note=roll_note.strip(),
                trigger_date=stamp_date,
                due_date=due_disc,
                rule_cite="TRCP 194.2",
            )
        )

    db.commit()
    return _s10_out(
        db,
        case,
        notice=f"✓ Confirmed filed Answer ({stamp_date.isoformat()}) — Fork A green, Default mooted, Courtroom unlocked.",
    )


@router.post("/stations/S10/scra-affidavit")
async def upload_s10_scra_affidavit(
    case_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Upload sworn SCRA Military Status Affidavit / DMDC report (50 U.S.C. § 3931) required before Default Judgment."""
    case = _case(db, case_id)
    data = await file.read()
    _validate_court_proof_upload(file.filename, data, "SCRA Military Status Affidavit")

    from cf2 import vault_storage

    name = re.sub(r"[^A-Za-z0-9._ -]", "_", file.filename or "scra_affidavit.pdf")[:120]
    key = f"scra_{uuid.uuid4().hex[:8]}_{name}"
    vault_storage.put_bytes(f"{case.id}/{key}", data, content_type=file.content_type or "application/octet-stream")

    d = dict(case.default_packet or {})
    d["scra_affidavit_key"] = f"{case.id}/{key}"
    d["scra_affidavit_filename"] = name
    d["scra_checked"] = True
    case.default_packet = d
    db.commit()
    return _s10_out(db, case, notice=f"✓ SCRA Military Status Affidavit archived ({name}).")


@router.post("/stations/S10/default-packet")
async def upload_s10_default_packet(
    case_id: str,
    file: UploadFile = File(...),
    filed_on: str = Form(""),
    db: Session = Depends(get_db),
):
    """Fork B: Record file-stamped Default Judgment Motion Packet -> greens Stage 6, moots Answer fork, unlocks S15.

    Enforces statutory prerequisites: Answer deadline passed, TRCP 107(h) 10-day Return-on-File (County/District),
    and uploaded SCRA Military Status Affidavit (50 U.S.C. § 3931).
    """
    case = _case(db, case_id)
    data = await file.read()
    _validate_court_proof_upload(file.filename, data, "Default Judgment packet file")

    today = clocks.today_tx()
    blockers: list[str] = []
    ans_clk = db.scalars(select(Clock).where(Clock.case_id == case.id, Clock.station_id == "S09", Clock.kind == "answer")).first()
    if not ans_clk or not ans_clk.due_date:
        blockers.append("Upload signed Return of Service (S09) first so Defendant's Answer deadline is on file.")
    elif today <= ans_clk.due_date:
        blockers.append(f"Defendant's Answer deadline ({ans_clk.due_date.isoformat()}) has not passed yet.")

    jur = (case.jurisdiction or "TX").upper()
    tier = (case.court_tier or "").lower()
    if jur == "TX" and tier in ("county", "district"):
        ret_iso = ((case.m6_state or {}).get("service_chain") or {}).get("return_filed_on")
        if not ret_iso:
            blockers.append("Log the Return of Service clerk filing date (TRCP 107(h) 10-day rule).")
        else:
            try:
                ret_status = clocks.return_on_file_10_day_ready(date.fromisoformat(str(ret_iso)), today=today)
                if not ret_status["ready"]:
                    blockers.append(
                        f"TRCP 107(h): Return of Service must be on file 10 full days before default judgment (earliest: {ret_status['earliest_default_date']})."
                    )
            except ValueError:
                blockers.append("Invalid Return of Service filing date (TRCP 107(h)).")

    d = dict(case.default_packet or {})
    if not d.get("scra_affidavit_key"):
        blockers.append("Upload SCRA Military Status Affidavit / DMDC report (50 U.S.C. § 3931) before filing Default Judgment.")
    if blockers:
        raise HTTPException(409, {"detail": "Default Judgment prerequisites not met.", "blockers": blockers})

    stamp_date = clocks.today_tx()
    if filed_on.strip():
        try:
            stamp_date = date.fromisoformat(filed_on.strip())
        except ValueError:
            raise HTTPException(422, "Invalid filed date format (use YYYY-MM-DD).")
        if stamp_date > clocks.today_tx():
            raise HTTPException(422, "Default packet filed date cannot be in the future.")

    from cf2 import vault_storage

    name = re.sub(r"[^A-Za-z0-9._ -]", "_", file.filename or "default_judgment_packet")[:120]
    key = f"default_{uuid.uuid4().hex[:8]}_{name}"
    vault_storage.put_bytes(f"{case.id}/{key}", data, content_type=file.content_type or "application/octet-stream")

    existing = db.scalars(
        select(Filing).where(
            Filing.case_id == case.id,
            Filing.station_id == "S10",
            Filing.doc_type == "default_judgment_motion",
        )
    ).first()
    if existing:
        existing.status = "filed"
        existing.file_stamp_date = stamp_date
        existing.receipt_key = f"{case.id}/{key}"
        existing.content = {"filename": name, "filed_on": stamp_date.isoformat()}
    else:
        db.add(
            Filing(
                case_id=case.id,
                station_id="S10",
                filed_by="mine",
                doc_type="default_judgment_motion",
                status="filed",
                file_stamp_date=stamp_date,
                receipt_key=f"{case.id}/{key}",
                content={"filename": name, "filed_on": stamp_date.isoformat()},
            )
        )

    unlocked = list(case.unlocked or ["S01", "S02"])
    for sid in ("S10", "S15"):
        if sid not in unlocked:
            unlocked.append(sid)
    case.unlocked = unlocked
    db.commit()
    return _s10_out(
        db,
        case,
        notice=f"✓ Default Judgment Packet logged (filed {stamp_date.isoformat()}) — Stage 6 green, Answer fork mooted.",
    )


@router.get("/stations/S10/docx")
def download_s10_docx(case_id: str, db: Session = Depends(get_db)):
    case = _case(db, case_id)
    parties = db.scalars(select(Party).where(Party.case_id == case.id)).all()
    blob, filename = docx_builder.build_default_or_set_aside_docx(case, parties)
    return Response(
        content=blob,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
