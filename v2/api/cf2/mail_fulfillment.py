"""1-Click USPS Certified Mail + Electronic Return Receipt Fulfillment (Lob API + $0 Sandbox).

Strictly Non-UPL (Tex. Gov't Code § 81.101(c) / BC Legal Profession Act, s. 15):
- Dispatches user-authorized clerical notices / service copies via USPS Certified Mail
  with Electronic Return Receipt (Lob API when LOB_API_KEY is configured; deterministic
  $0 Sandbox mode otherwise).
- Auto-files a timestamped Proof of Certified Mailing Receipt PDF into the case's
  Station 4 Evidence Vault (Exhibit locker) and logs a ServiceOrder row.
"""
from __future__ import annotations

import base64
import hashlib
import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import fitz
import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from cf2.db import API_ROOT
from cf2.models import Case, Exhibit, Party, ServiceOrder

CERTIFIED_MAIL_PRICE_CENTS = 1900

NOTICE_TYPES: dict[str, dict[str, str]] = {
    "dtpa_60": {
        "label": "DTPA 60-Day Pre-Suit Notice",
        "rule": "Tex. Bus. & Com. Code § 17.505(a)",
        "heading": "PRE-SUIT WRITTEN NOTICE (TEX. BUS. & COM. CODE § 17.505)",
    },
    "rcla_60": {
        "label": "RCLA 60-Day Contractor Notice",
        "rule": "Tex. Prop. Code § 27.004",
        "heading": "PRE-SUIT CONSTRUCTION DEFECT NOTICE (TEX. PROP. CODE § 27.004)",
    },
    "ch38_30": {
        "label": "Chapter 38 30-Day Written Demand",
        "rule": "Tex. Civ. Prac. & Rem. Code § 38.002",
        "heading": "WRITTEN PRESENTMENT OF CLAIM (TEX. CIV. PRAC. & REM. CODE § 38.002)",
    },
    "deposit_30": {
        "label": "Security Deposit Demand & Forwarding Address",
        "rule": "Tex. Prop. Code § 92.103 / § 92.109",
        "heading": "WRITTEN SECURITY DEPOSIT DEMAND & FORWARDING ADDRESS",
    },
    "service_copy": {
        "label": "TRCP 21a / Rule 4-2 Service Copy",
        "rule": "TRCP 21a / BCSC Rule 4-2",
        "heading": "FORMAL SERVICE COPY — CERTIFIED MAIL",
    },
    "municipal_motion": {
        "label": "Texas Municipal / JP Written Plea & Motion",
        "rule": "Tex. Code Crim. Proc. Art. 45A.151",
        "heading": "WRITTEN PLEA & MOTION TRANSMITTAL — TEXAS MUNICIPAL / JP COURT",
    },
}

NOTICE_TYPES_BC: dict[str, dict[str, str]] = {
    "bc_demand": {
        "label": "BC Formal Pre-Action Demand Letter",
        "rule": "BC Civil Rules / CRT Pre-Filing",
        "heading": "FORMAL WRITTEN DEMAND — BRITISH COLUMBIA",
    },
    "bc_notice_mediate": {
        "label": "Notice to Mediate (General)",
        "rule": "Notice to Mediate (General) Regulation",
        "heading": "NOTICE TO MEDIATE — BRITISH COLUMBIA",
    },
    "bc_strata_rta": {
        "label": "Residential Tenancy / Strata Notice",
        "rule": "BC RTA / Strata Property Act",
        "heading": "FORMAL WRITTEN NOTICE — BC RTA / STRATA",
    },
    "bc_service_copy": {
        "label": "BC Registered Mail Service Copy",
        "rule": "BCSC Rule 4-2 / Small Claims Rule 18",
        "heading": "FORMAL SERVICE COPY — CANADA POST REGISTERED MAIL",
    },
}


def _vault_dir() -> Path:
    return Path(os.environ.get("CF2_VAULT_DIR") or (API_ROOT / "data" / "vault"))


def lob_mode() -> str:
    key = (os.environ.get("LOB_API_KEY") or "").strip()
    if not key:
        return "sandbox"
    return "test" if key.startswith("test_") else "live"


def _parse_address_dict(name: str, raw_address: str) -> dict[str, str]:
    """Parse a freeform single-line address into Lob-compatible fields with safe defaults."""
    clean = " ".join((raw_address or "").split()).strip()
    parts = [p.strip() for p in clean.split(",") if p.strip()]
    line1 = parts[0] if parts else (clean or "Address On File")
    city = parts[1] if len(parts) >= 2 else "Austin"
    state_zip = parts[2] if len(parts) >= 3 else "TX 78701"
    m = re.match(r"^([A-Za-z]{2})\s+(\d{5}(?:-\d{4})?)$", state_zip)
    state = m.group(1).upper() if m else "TX"
    zip_code = m.group(2) if m else "78701"
    return {
        "name": (name or "Recipient")[:40],
        "address_line1": line1[:64],
        "address_city": city[:50],
        "address_state": state,
        "address_zip": zip_code,
    }


def build_certified_notice_pdf(
    case: Case,
    notice_kind: str,
    recipient_name: str,
    recipient_address: str,
    sender_name: str,
    sender_address: str,
    summary_note: str = "",
) -> bytes:
    """Build a clean US Letter (8.5x11") Certified Mail cover/notice PDF."""
    is_bc = (case.jurisdiction or "TX").upper() == "BC"
    spec = NOTICE_TYPES.get(notice_kind) or NOTICE_TYPES_BC.get(notice_kind) or NOTICE_TYPES["service_copy"]
    today_str = datetime.now(timezone.utc).strftime("%B %d, %Y")

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    m = 54.0

    page.insert_text((m, 58), "VIA USPS CERTIFIED MAIL — RETURN RECEIPT REQUESTED", fontsize=10, fontname="hebo", color=(0.72, 0.16, 0.18))
    page.insert_text((m, 78), spec["heading"], fontsize=12.5, fontname="hebo", color=(0.11, 0.21, 0.36))
    page.draw_line((m, 86), (612 - m, 86), color=(0.11, 0.21, 0.36), width=1.1)

    y = 108.0
    for lbl, val in (
        ("DATE:", today_str),
        ("FROM:", f"{sender_name} — {sender_address}"),
        ("TO:", f"{recipient_name} — {recipient_address}"),
        ("RULE REFERENCE:", spec["rule"]),
        ("CASE / FILE REF:", case.cause_number or f"{sender_name} v. {recipient_name}" or "Pre-Suit Matter"),
    ):
        page.insert_text((m, y), lbl, fontsize=9.5, fontname="hebo", color=(0.11, 0.21, 0.36))
        page.insert_text((m + 115, y), val[:82], fontsize=9.5, fontname="helv", color=(0.12, 0.14, 0.18))
        y += 20.0

    y += 12.0
    body = (summary_note or "").strip() or (
        f"This written notice is delivered via Certified Mail (Return Receipt Requested) pursuant to {spec['rule']}. "
        "Please direct all written responses to the sender address listed above."
    )
    page.insert_textbox(
        fitz.Rect(m, y, 612 - m, y + 320),
        body,
        fontsize=10.5,
        fontname="helv",
        color=(0.10, 0.13, 0.18),
    )

    footer = (
        "Prepared by user via CourtForge BC · Clerical Document Prep (BC Legal Profession Act, s. 15)"
        if is_bc
        else "Prepared by user via CourtForge TX · Clerical Document Prep (Tex. Gov't Code § 81.101(c))"
    )
    page.insert_text((m, 756), footer, fontsize=7.5, fontname="helv", color=(0.45, 0.49, 0.55))
    return doc.tobytes()


def build_mailing_receipt_pdf(order_meta: dict[str, Any], is_bc: bool = False) -> bytes:
    """Generate a court-ready Proof of Certified Mailing Receipt PDF for Station 4 Evidence Vault."""
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    m = 50.0

    page.draw_rect(fitz.Rect(m, 40, 612 - m, 92), color=(0.11, 0.21, 0.36), fill=(0.11, 0.21, 0.36))
    page.insert_text((m + 14, 62), "PROOF OF CERTIFIED MAILING — RETURN RECEIPT REQUESTED", fontsize=12.5, fontname="hebo", color=(1, 1, 1))
    page.insert_text(
        (m + 14, 80),
        f"DISPATCH MODE: {str(order_meta.get('mode', 'sandbox')).upper()}  |  TRACKING: {order_meta.get('tracking_number', '')}",
        fontsize=9.0,
        fontname="helv",
        color=(0.88, 0.93, 0.99),
    )

    y = 118.0
    rows = [
        ("NOTICE TYPE:", order_meta.get("notice_label", "")),
        ("RULE REFERENCE:", order_meta.get("rule", "")),
        ("USPS TRACKING #:", order_meta.get("tracking_number", "")),
        ("PROVIDER / ID:", f"Lob ({order_meta.get('provider_id', '')})"),
        ("RECIPIENT:", f"{order_meta.get('recipient_name', '')} — {order_meta.get('recipient_address', '')}"),
        ("SENDER:", f"{order_meta.get('sender_name', '')} — {order_meta.get('sender_address', '')}"),
        ("DISPATCHED (UTC):", order_meta.get("dispatched_at", "")),
        ("EXPECTED DELIVERY:", order_meta.get("expected_delivery_date", "")),
        ("STATUS:", order_meta.get("status", "dispatched")),
    ]
    for k, v in rows:
        page.draw_rect(fitz.Rect(m, y, m + 150, y + 24), color=(0.80, 0.84, 0.89), fill=(0.95, 0.97, 0.99), width=0.5)
        page.draw_rect(fitz.Rect(m + 150, y, 612 - m, y + 24), color=(0.80, 0.84, 0.89), fill=(1, 1, 1), width=0.5)
        page.insert_text((m + 8, y + 15), k, fontsize=8.5, fontname="hebo", color=(0.11, 0.21, 0.36))
        page.insert_text((m + 158, y + 15), str(v)[:68], fontsize=8.5, fontname="helv", color=(0.12, 0.14, 0.18))
        y += 24.0

    y += 18.0
    page.insert_textbox(
        fitz.Rect(m, y, 612 - m, y + 80),
        "AUTO-FILED TO COURTFORGE EVIDENCE VAULT: Keep this receipt alongside your Electronic Return Receipt "
        "once USPS confirms delivery. Electronic Return Receipt updates automatically via webhook when Lob live mode is active.",
        fontsize=9.2,
        fontname="helv",
        color=(0.25, 0.30, 0.38),
    )

    footer = (
        "COURTFORGE BC · CLERICAL MAILING RECEIPT · NON-UPL (BC LEGAL PROFESSION ACT, S. 15)"
        if is_bc
        else "COURTFORGE TX · CLERICAL MAILING RECEIPT · NON-UPL (TEX. GOV'T CODE § 81.101(c))"
    )
    page.insert_text((m, 756), footer, fontsize=7.5, fontname="helv", color=(0.45, 0.49, 0.55))
    return doc.tobytes()


def dispatch_certified_mail(
    db: Session,
    case: Case,
    notice_kind: str,
    recipient_name: str,
    recipient_address: str,
    sender_name: str,
    sender_address: str,
    summary_note: str = "",
) -> dict[str, Any]:
    """Dispatch Certified Mail (Lob live/test or $0 sandbox), log ServiceOrder, and auto-file Proof PDF to S04."""
    spec = NOTICE_TYPES.get(notice_kind) or NOTICE_TYPES_BC.get(notice_kind) or NOTICE_TYPES["service_copy"]
    is_bc = (case.jurisdiction or "TX").upper() == "BC"
    mode = lob_mode()
    now_iso = datetime.now(timezone.utc).isoformat()
    est_delivery = (datetime.now(timezone.utc).date() + timedelta(days=5)).isoformat()

    notice_pdf = build_certified_notice_pdf(
        case=case,
        notice_kind=notice_kind,
        recipient_name=recipient_name,
        recipient_address=recipient_address,
        sender_name=sender_name,
        sender_address=sender_address,
        summary_note=summary_note,
    )

    provider_id = f"ltr_sandbox_{uuid.uuid4().hex[:10]}"
    tracking_number = f"SANDBOX-9414-{uuid.uuid4().hex[:8].upper()}"
    status = "sandbox_dispatched"

    lob_key = (os.environ.get("LOB_API_KEY") or "").strip()
    if lob_key:
        b64_pdf = base64.b64encode(notice_pdf).decode("ascii")
        req_body = {
            "description": f"CourtForge {spec['label']} ({case.id[:8]})",
            "to": _parse_address_dict(recipient_name, recipient_address),
            "from": _parse_address_dict(sender_name, sender_address),
            "file": f"data:application/pdf;base64,{b64_pdf}",
            "color": False,
            "mail_type": "usps_first_class",
            "extra_service": "certified_return_receipt",
            "use_type": "operational",
        }
        try:
            with httpx.Client(timeout=20.0) as client:
                resp = client.post(
                    "https://api.lob.com/v1/letters",
                    auth=(lob_key, ""),
                    json=req_body,
                )
            if resp.status_code in (200, 201):
                data = resp.json()
                provider_id = str(data.get("id") or provider_id)
                tracking_number = str(data.get("tracking_number") or tracking_number)
                est_delivery = str(data.get("expected_delivery_date") or est_delivery)
                status = "dispatched"
            else:
                raise RuntimeError(f"Lob API returned HTTP {resp.status_code}: {resp.text[:180]}")
        except Exception as exc:
            # Never crash sandbox/local testing; surface error cleanly if live key failed
            if mode == "live":
                raise
            status = f"sandbox_fallback ({str(exc)[:60]})"

    meta = {
        "mode": mode,
        "notice_kind": notice_kind,
        "notice_label": spec["label"],
        "rule": spec["rule"],
        "provider_id": provider_id,
        "tracking_number": tracking_number,
        "recipient_name": recipient_name,
        "recipient_address": recipient_address,
        "sender_name": sender_name,
        "sender_address": sender_address,
        "dispatched_at": now_iso,
        "expected_delivery_date": est_delivery,
        "status": status,
    }

    # Auto-file Proof of Certified Mailing Receipt PDF into Station 4 Evidence Vault
    from cf2 import vault_storage

    receipt_pdf = build_mailing_receipt_pdf(meta, is_bc=is_bc)
    receipt_fname = f"Certified_Mail_Receipt_{notice_kind}_{tracking_number[-6:]}.pdf"
    storage_name = f"certmail_{uuid.uuid4().hex[:8]}_{receipt_fname}"
    vault_storage.put_bytes(f"{case.id}/{storage_name}", receipt_pdf, content_type="application/pdf")

    max_locker = db.scalar(select(func.max(Exhibit.locker_no)).where(Exhibit.case_id == case.id)) or 0
    ex = Exhibit(
        case_id=case.id,
        locker_no=int(max_locker) + 1,
        label=f"Certified Mail Proof — {spec['label']}",
        filename=receipt_fname,
        storage_key=f"{case.id}/{storage_name}",
        sha256=hashlib.sha256(receipt_pdf).hexdigest(),
        mime="application/pdf",
        size_bytes=len(receipt_pdf),
        is_image=False,
        origin="certified_mail",
    )
    db.add(ex)
    db.flush()
    meta["exhibit_id"] = ex.id
    meta["locker_no"] = ex.locker_no

    order = ServiceOrder(
        case_id=case.id,
        service_kind="certified_mail",
        station_id="S03",
        status=status,
        amount_cents=CERTIFIED_MAIL_PRICE_CENTS,
        provider="lob",
        external_ref=provider_id,
        artifact_key=f"{case.id}/{storage_name}",
        payload=meta,
        completed_at=datetime.now(timezone.utc),
    )
    db.add(order)
    db.commit()
    db.refresh(order)

    return {
        "order_id": order.id,
        "exhibit_id": ex.id,
        "exhibit_code": f"EX-{ex.locker_no:02d}",
        "receipt_file_url": f"/api/v2/cases/{case.id}/exhibits/{ex.id}/file",
        **meta,
    }


def list_certified_mail_state(db: Session, case: Case) -> dict[str, Any]:
    parties = list(db.scalars(select(Party).where(Party.case_id == case.id)).all())
    me = next((p for p in parties if p.is_user and p.name), None)
    opp = next((p for p in parties if not p.is_user and p.side != (case.role or "plaintiff") and p.name), None)
    orders = list(
        db.scalars(
            select(ServiceOrder)
            .where(ServiceOrder.case_id == case.id, ServiceOrder.service_kind == "certified_mail")
            .order_by(ServiceOrder.created_at.desc())
        ).all()
    )
    is_bc = (case.jurisdiction or "TX").upper() == "BC"
    active_notices = NOTICE_TYPES_BC if is_bc else NOTICE_TYPES
    return {
        "mode": lob_mode(),
        "price_cents": CERTIFIED_MAIL_PRICE_CENTS,
        "price_display": "$19.00",
        "notice_types": [{"id": k, "label": v["label"], "rule": v["rule"]} for k, v in active_notices.items()],
        "defaults": {
            "sender_name": me.name if me else "",
            "sender_address": me.address if me else "",
            "recipient_name": opp.name if opp else "",
            "recipient_address": opp.address if opp else "",
        },
        "orders": [
            {
                "order_id": o.id,
                "status": o.status,
                "provider_id": o.external_ref,
                **(o.payload or {}),
            }
            for o in orders
        ],
    }
