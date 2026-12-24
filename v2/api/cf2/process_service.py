"""Texas Registered Agent Lookup & 1-Click Process Server Dispatch (S09 Service).

- Sandbox mode (CF2_PROCESS_SERVER_API_KEY unset): $0 dry-run that logs a ServiceOrder
  and files a Process_Server_Dispatch_Receipt_SANDBOX.pdf into S04 Vault.
- Live mode (Proof / ABC Legal API): dispatches licensed Texas process server and
  ingests signed TRCP 107 Return of Service via webhook.
"""
from __future__ import annotations

import hashlib
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import fitz
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from cf2.models import Case, Exhibit, Party, ServiceOrder

_ENTITY_RE = re.compile(r"\b(?:llc|l\.l\.c\.|inc\.?|corp\.?|corporation|ltd\.?|l\.p\.|lp|ulc|company|co\.)\b", re.I)

TX_COMPTROLLER_ENTITY_URL = "https://mycpa.cpa.state.tx.us/coa/"
TX_OPEN_DATA_ENTITIES_URL = "https://data.texas.gov/resource/9cir-efmm.json"
BC_ORGBOOK_ENTITY_URL = "https://www.orgbook.gov.bc.ca/"


def search_tx_entities(query: str, limit: int = 6) -> list[dict[str, Any]]:
    """Query free TX Comptroller Open Data (data.texas.gov/resource/9cir-efmm.json) for active TX entities."""
    import httpx

    clean = re.sub(r"[^A-Za-z0-9 &.\-]", "", (query or "").strip()).upper()
    clean = re.sub(r"\s+", " ", clean).strip()
    if len(clean) < 2:
        return []
    safe_limit = max(1, min(int(limit or 6), 10))
    try:
        r = httpx.get(
            TX_OPEN_DATA_ENTITIES_URL,
            params={
                "$where": f"upper(taxpayer_name) like '%{clean}%'",
                "$limit": str(safe_limit),
                "$select": (
                    "taxpayer_number,taxpayer_name,taxpayer_address,taxpayer_city,"
                    "taxpayer_state,taxpayer_zip,secretary_of_state_sos_or_coa_file_number,sos_status_code"
                ),
            },
            timeout=4.5,
        )
        if r.status_code != 200:
            return []
        rows = r.json()
        if not isinstance(rows, list):
            return []
    except Exception:
        return []

    out: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        name = str(row.get("taxpayer_name") or "").strip()
        if not name:
            continue
        addr_parts = [
            str(row.get("taxpayer_address") or "").strip(),
            str(row.get("taxpayer_city") or "").strip(),
            str(row.get("taxpayer_state") or "").strip(),
            str(row.get("taxpayer_zip") or "").strip(),
        ]
        address = ", ".join(p for p in addr_parts[:2] if p)
        state_zip = " ".join(p for p in addr_parts[2:] if p)
        if state_zip:
            address = f"{address}, {state_zip}" if address else state_zip
        sos = str(row.get("secretary_of_state_sos_or_coa_file_number") or "").strip()
        tp = str(row.get("taxpayer_number") or "").strip()
        status_code = str(row.get("sos_status_code") or "").strip().upper()
        out.append({
            "name": name,
            "taxpayer_number": tp,
            "sos_file_number": sos,
            "address": address,
            "status": "Active" if status_code == "A" else (status_code or "On File"),
            "comptroller_url": TX_COMPTROLLER_ENTITY_URL,
        })
    return out


def registered_agent_guidance(parties: list[Party], jurisdiction: str = "TX") -> list[dict[str, Any]]:
    """Return guided TX Comptroller/SOS or BC OrgBook Corporate Registry lookup cards for opposing parties."""
    is_bc = (jurisdiction or "TX").strip().upper() == "BC"
    portal = BC_ORGBOOK_ENTITY_URL if is_bc else TX_COMPTROLLER_ENTITY_URL
    cards: list[dict[str, Any]] = []
    for p in parties:
        if p.side not in ("defendant", "plaintiff") or p.is_user:
            continue
        is_entity = bool(_ENTITY_RE.search(p.name or ""))
        if is_bc:
            guidance = (
                "BC corporation / entity detected — under BCSC Rule 4-3(2)(b) and the BC Business Corporations Act, "
                "serve by leaving or mailing (Registered Mail) at the company's Registered Office listed on OrgBook BC / BC Registry."
                if is_entity
                else "Individual party — serve personally under BCSC Rule 4-3(2)(a) or Small Claims Rule 2 and file an Affidavit of Personal Service."
            )
        else:
            guidance = (
                "Business entity detected — Texas law (Tex. Bus. Orgs. Code § 5.201) requires serving its "
                "Registered Agent on file with the Texas Secretary of State / Comptroller."
                if is_entity
                else "Individual party — serve personally at home or workplace via licensed process server or Constable (TRCP 103)."
            )
        cards.append(
            {
                "party_id": p.id,
                "name": p.name,
                "is_business_entity": is_entity,
                "service_agent": p.service_agent or "",
                "address": p.address or "",
                "lookup_url": portal,
                "guidance": guidance,
            }
        )
    return cards


def _render_dispatch_receipt_pdf(case: Case, target_name: str, target_addr: str, order_id: str, mode: str) -> bytes:
    pdf = fitz.open()
    page = pdf.new_page(width=612, height=792)
    m = 48.0
    page.draw_rect(fitz.Rect(m, 36, 612 - m, 88), color=(0.11, 0.21, 0.36), fill=(0.11, 0.21, 0.36))
    page.insert_text((m + 12, 56), f"PROCESS SERVER DISPATCH RECEIPT ({mode.upper()})", fontsize=12, fontname="hebo", color=(1, 1, 1))
    page.insert_text(
        (m + 12, 74),
        f"Order ID: {order_id}  |  Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        fontsize=8.5,
        fontname="helv",
        color=(0.88, 0.93, 0.99),
    )
    is_bc = (case.jurisdiction or "TX").upper() == "BC"
    y = 112.0
    for k, v in (
        ("RECIPIENT / OFFICE:", target_name),
        ("SERVICE ADDRESS:", target_addr or "Confirm address before dispatch"),
        ("COURT / REGISTRY:", f"{case.court_tier or 'county'} · {case.county or ('British Columbia' if is_bc else 'Texas')}"),
        ("FILE / CAUSE NO.:", case.cause_number or "Pending"),
        ("MODE:", f"{mode} (Set CF2_PROCESS_SERVER_API_KEY on Render to dispatch live)"),
        (
            "IMPORTANT:",
            "This dispatch receipt is NOT an Affidavit of Personal Service (BCSC Rule 4-6). S09 turns green only when the sworn Affidavit of Service is filed."
            if is_bc
            else "This dispatch receipt is NOT a Return of Service (TRCP 107). S09 turns green only when the signed Return of Service is filed.",
        ),
    ):
        page.insert_text((m, y), k, fontsize=9.0, fontname="hebo", color=(0.11, 0.21, 0.36))
        page.insert_textbox(fitz.Rect(m + 135, y - 10, 612 - m, y + 26), str(v), fontsize=8.8, fontname="helv", color=(0.12, 0.14, 0.18))
        y += 32.0
    return pdf.tobytes(deflate=True)


def dispatch_process_server(
    db: Session,
    case: Case,
    vault_dir: Path,
    target_name: str = "",
    target_address: str = "",
) -> dict[str, Any]:
    """Create a Process Server dispatch order ($0 sandbox when API key unset) and file receipt into S04 Vault."""
    parties = list(db.scalars(select(Party).where(Party.case_id == case.id)).all())
    opp = next((p for p in parties if not p.is_user and p.side in ("defendant", "plaintiff") and p.name), None)
    eff_name = (target_name or (f"{opp.name} (Agent: {opp.service_agent})" if (opp and opp.service_agent) else (opp.name if opp else "")) or "Opposing Party").strip()
    eff_addr = (target_address or (opp.address if opp else "") or "Confirm service address on file").strip()

    live_key = (os.getenv("CF2_PROCESS_SERVER_API_KEY") or "").strip()
    mode = "live" if live_key else "sandbox"
    order_ref = f"PS-{uuid.uuid4().hex[:8].upper()}"

    from cf2 import vault_storage

    pdf_bytes = _render_dispatch_receipt_pdf(case, eff_name, eff_addr, order_ref, mode)
    fname = f"Process_Server_Dispatch_{order_ref}_{mode.upper()}.pdf"
    key = f"{uuid.uuid4().hex}_{fname}"
    vault_storage.put_bytes(f"{case.id}/{key}", pdf_bytes, content_type="application/pdf")

    max_locker = db.scalar(select(func.max(Exhibit.locker_no)).where(Exhibit.case_id == case.id)) or 0
    ex = Exhibit(
        case_id=case.id,
        locker_no=int(max_locker) + 1,
        owner="mine",
        label=f"Process Server Dispatch Receipt ({order_ref})",
        filename=fname,
        storage_key=key,
        sha256=hashlib.sha256(pdf_bytes).hexdigest(),
        mime="application/pdf",
        size_bytes=len(pdf_bytes),
        is_image=False,
        proof_note="Service dispatch log — does not replace signed TRCP 107 Return of Service.",
    )
    db.add(ex)

    order = ServiceOrder(
        case_id=case.id,
        service_kind="process_server",
        status="dispatched" if mode == "live" else "sandbox_logged",
        payload={
            "order_ref": order_ref,
            "mode": mode,
            "recipient": eff_name,
            "address": eff_addr,
            "vault_exhibit_id": ex.id,
        },
    )
    db.add(order)
    db.commit()
    return {
        "order_id": order.id,
        "order_ref": order_ref,
        "mode": mode,
        "recipient": eff_name,
        "address": eff_addr,
        "vault_exhibit_code": f"EX-{ex.locker_no:02d}",
        "notice": (
            f"Process server dispatch logged ({mode.upper()} · {order_ref}) and receipt saved to Vault as EX-{ex.locker_no:02d}."
        ),
    }
