"""Remote Online Notarization (RON) Guided Session Service (S04 / S06).

Educates Texas litigants on when a free Unsworn Declaration (CPRC § 132.001)
suffices vs. when a Remote Online Notary (Proof / BlueNotary) is helpful
(e.g., TRCP 185 Sworn Accounts, Business Records Affidavits, real-estate/lien affidavits).
"""
from __future__ import annotations

import os
import uuid
from typing import Any

from sqlalchemy.orm import Session

from cf2.models import Case, ServiceOrder

DEFAULT_RON_PARTNER_URL = "https://www.notarize.com/"
DEFAULT_BC_NOTARY_URL = "https://www.snpbc.ca/find-a-notary/"


def start_ron_session(db: Session, case: Case, doc_label: str = "Sworn Affidavit / Verification") -> dict[str, Any]:
    is_bc = (case.jurisdiction or "TX").upper() == "BC"
    live_key = (os.getenv("CF2_RON_API_KEY") or "").strip()
    partner_url = (os.getenv("CF2_RON_PARTNER_URL") or (DEFAULT_BC_NOTARY_URL if is_bc else DEFAULT_RON_PARTNER_URL)).strip()
    mode = "live" if live_key else "guided_partner"
    order_ref = f"RON-{uuid.uuid4().hex[:8].upper()}"

    order = ServiceOrder(
        case_id=case.id,
        service_kind="ron_notary",
        status="session_created" if mode == "live" else "guided_link_ready",
        payload={
            "order_ref": order_ref,
            "mode": mode,
            "doc_label": doc_label,
            "partner_url": partner_url,
        },
    )
    db.add(order)
    db.commit()

    return {
        "order_id": order.id,
        "order_ref": order_ref,
        "mode": mode,
        "doc_label": doc_label,
        "session_url": partner_url,
        "cprc_132_note": (
            "BC Tip (BC Evidence Act, s. 60): Court affidavits (such as an Affidavit of Personal Service or Chambers Affidavit) "
            "must be sworn or affirmed before a BC Notary Public, lawyer, or Commissioner for Taking Affidavits "
            "(available at most BC Court Registries or via Remote Commissioning)."
            if is_bc
            else "Texas Tip (CPRC § 132.001): Most Texas civil pleadings and affidavits can use a free Unsworn Declaration "
            "instead of a notary. Use Remote Online Notarization for Sworn Accounts (TRCP 185), real-property/lien affidavits, "
            "or when a clerk/recipient specifically requests notarization."
        ),
        "next_step": "After commissioning/notarization, drop the signed PDF back into S04 Evidence Vault so it compiles into your Case Binder.",
    }
