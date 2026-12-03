"""Shared route dependencies: tenant-scoped case loading, serialization, and referential checks."""
from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.models import CaseRecord
from app.schemas import CaseDetailOut, DeadlineOut
from app.services.cartridge_loader import load_cartridge
from app.services.case_truth import build_case_truth
from app.services.proceeding_profiles import get_proceeding_profile


def case_load_options():
    return (
        selectinload(CaseRecord.evidence_items),
        selectinload(CaseRecord.timeline_events),
        selectinload(CaseRecord.conflicts),
        selectinload(CaseRecord.claim_elements),
        selectinload(CaseRecord.jurors),
        selectinload(CaseRecord.deadlines),
        selectinload(CaseRecord.filing_receipts),
        selectinload(CaseRecord.discovery_items),
        selectinload(CaseRecord.witnesses),
        selectinload(CaseRecord.service_proofs),
        selectinload(CaseRecord.objection_logs),
        selectinload(CaseRecord.ledger_entries),
    )


def load_owned_case_or_404(db: Session, case_id: str, owner_user_id: str) -> CaseRecord:
    """Load a case strictly owned by `owner_user_id`; returns 404 if absent or owned by another user."""
    stmt = (
        select(CaseRecord)
        .options(*case_load_options())
        .where(
            CaseRecord.owner_user_id == owner_user_id,
            (CaseRecord.id == case_id) | (CaseRecord.case_number == case_id),
        )
    )
    case = db.scalar(stmt)
    if not case:
        raise HTTPException(status_code=404, detail=f"Case '{case_id}' not found.")
    return case


def validate_linked_bates(case: CaseRecord, linked_bates: str) -> str:
    ref = (linked_bates or "").strip()
    if not ref:
        return ""
    valid = {ev.bates_number for ev in case.evidence_items}
    if ref not in valid:
        raise HTTPException(
            status_code=422,
            detail=f"Exhibit '{ref}' does not exist in your Evidence Vault. Upload it first or leave unlinked.",
        )
    return ref


def serialize_case(case: CaseRecord) -> CaseDetailOut:
    cartridge = load_cartridge(case.jurisdiction_id)
    proc_type = getattr(case, "proceeding_type", "civil_defense") or "civil_defense"
    proc_profile = get_proceeding_profile(proc_type)
    truth = build_case_truth(case, cartridge)
    return CaseDetailOut(
        id=case.id,
        case_number=case.case_number,
        title=case.title,
        plaintiff_name=case.plaintiff_name,
        defendant_name=case.defendant_name,
        party_role=case.party_role,
        proceeding_type=proc_profile["id"],
        proceeding_profile=proc_profile,
        jurisdiction_id=case.jurisdiction_id,
        court_name=case.court_name,
        judge_name=case.judge_name,
        courtroom_info=case.courtroom_info,
        language=case.language,
        answer_filed=case.answer_filed,
        fee_waiver_filed=case.fee_waiver_filed,
        discovery_open=case.discovery_open,
        jury_demand_filed=case.jury_demand_filed,
        judgment_entered=case.judgment_entered,
        judgment_date_iso=(
            case.judgment_date.date().isoformat()
            if getattr(case, "judgment_date", None) is not None
            else None
        ),
        binders_compiled_this_month=case.binders_compiled_this_month,
        intake_completed=bool(getattr(case, "intake_completed", False)),
        byob_enabled=bool(getattr(case, "byob_enabled", False)),
        byob_bot_choice=str(getattr(case, "byob_bot_choice", "") or ""),
        byob_release_accepted=bool(getattr(case, "byob_release_accepted", False)),
        byob_release_accepted_at=getattr(case, "byob_release_accepted_at", None),
        byob_release_version=str(getattr(case, "byob_release_version", "") or ""),
        readiness=truth.readiness,
        cartridge=cartridge,
        ripeness_actions=truth.ripeness_actions,
        evidence_items=case.evidence_items,
        timeline_events=case.timeline_events,
        conflicts=case.conflicts,
        claim_elements=case.claim_elements,
        jurors=case.jurors,
        deadlines=[DeadlineOut(**d.model_dump()) for d in truth.deadlines],
        filing_receipts=case.filing_receipts,
        discovery_items=case.discovery_items,
        witnesses=case.witnesses,
        service_proofs=case.service_proofs,
        objection_logs=case.objection_logs,
        ledger_entries=case.ledger_entries,
        truth=truth.model_dump(),
    )
