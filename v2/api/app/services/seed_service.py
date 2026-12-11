"""Clean blank starter case bootstrapper (zero demo exhibits, zero fake conflicts or PII)."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import CaseRecord, JurorSeat


DEFAULT_CASE_NUMBER = "PRO-SE-001"
LOCAL_DEV_USER_ID = "local-dev"


def default_case_number_for_owner(owner_user_id: str) -> str:
    if not owner_user_id or owner_user_id == LOCAL_DEV_USER_ID:
        return DEFAULT_CASE_NUMBER
    return f"PRO-SE-{owner_user_id[:6].upper()}"


def ensure_sample_case(db: Session, owner_user_id: str = LOCAL_DEV_USER_ID) -> CaseRecord:
    """Ensure one clean, blank active Pro Se workspace exists for this owner (no pre-seeded demo files)."""
    owner = owner_user_id or LOCAL_DEV_USER_ID
    existing = db.scalar(
        select(CaseRecord)
        .where(CaseRecord.owner_user_id == owner)
        .order_by(CaseRecord.created_at.asc())
    )
    if existing:
        return existing

    case_num = default_case_number_for_owner(owner)
    # Guard against unlikely case_number collision across users
    if db.scalar(select(CaseRecord).where(CaseRecord.case_number == case_num)):
        case_num = f"PRO-SE-{owner[:10].upper()}"

    case = CaseRecord(
        owner_user_id=owner,
        case_number=case_num,
        title="Untitled Case Workspace (Upload First Document)",
        plaintiff_name="[MISSING: PLAINTIFF_NAME]",
        defendant_name="[MISSING: DEFENDANT_NAME]",
        party_role="defendant",
        jurisdiction_id="tx_trcp",
        court_name="[MISSING: COURT_NAME]",
        judge_name="[MISSING: ASSIGNED_JUDGE_NAME]",
        courtroom_info="[MISSING: COURTROOM_OR_ZOOM]",
        language="en",
        served_date=None,
        answer_filed=False,
        fee_waiver_filed=False,
        discovery_open=False,
        jury_demand_filed=False,
        judgment_entered=False,
        binders_compiled_this_month=0,
        intake_completed=False,
        byob_enabled=False,
        byob_bot_choice="",
        byob_release_accepted=False,
        byob_release_accepted_at=None,
        byob_release_version="",
    )
    db.add(case)
    db.flush()

    for seat_no in range(1, 7):
        db.add(
            JurorSeat(
                case_id=case.id,
                seat_number=seat_no,
                label=f"Juror #{seat_no}",
                notes="",
                status="neutral",
                strike_type="none",
            )
        )

    db.commit()
    db.refresh(case)
    return case


def reset_case_to_blank(db: Session, case: CaseRecord) -> CaseRecord:
    """Clear all uploaded evidence, conflicts, timeline events, claims, receipts, docket number, and milestones."""
    owner = getattr(case, "owner_user_id", LOCAL_DEV_USER_ID) or LOCAL_DEV_USER_ID
    default_num = default_case_number_for_owner(owner)
    other = db.scalar(
        select(CaseRecord).where(CaseRecord.case_number == default_num, CaseRecord.id != case.id)
    )
    case.case_number = default_num if not other else f"{default_num}-{case.id[:4].upper()}"
    case.title = "Untitled Case Workspace (Upload First Document)"
    case.proceeding_type = "civil_defense"
    case.party_role = "defendant"
    case.plaintiff_name = "[MISSING: PLAINTIFF_NAME]"
    case.defendant_name = "[MISSING: DEFENDANT_NAME]"
    case.court_name = "[MISSING: COURT_NAME]"
    case.county_name = ""
    case.court_tier = ""
    case.judge_name = "[MISSING: ASSIGNED_JUDGE_NAME]"
    case.courtroom_info = "[MISSING: COURTROOM_OR_ZOOM]"
    case.pre_suit = False
    case.posture = "pre_suit"
    case.pipeline_stage = "seat"
    case.filer_address = ""
    case.filer_phone = ""
    case.filer_email = ""
    case.relief_band = ""
    case.served_date = None
    case.answer_filed = False
    case.fee_waiver_filed = False
    case.discovery_open = False
    case.jury_demand_filed = False
    case.judgment_entered = False
    case.judgment_date = None
    case.binders_compiled_this_month = 0
    case.intake_completed = False
    case.byob_enabled = False
    case.byob_bot_choice = ""
    case.byob_release_accepted = False
    case.byob_release_accepted_at = None
    case.byob_release_version = ""

    case.evidence_items.clear()
    case.timeline_events.clear()
    case.conflicts.clear()
    case.claim_elements.clear()
    case.filing_receipts.clear()
    case.discovery_items.clear()
    case.deadlines.clear()
    case.witnesses.clear()
    case.service_proofs.clear()
    case.objection_logs.clear()
    case.ledger_entries.clear()
    case.extracted_facts.clear()
    case.unlocked_templates.clear()
    case.declared_evidence.clear()
    case.draft_filings.clear()
    case.audit_events.clear()

    for seat in case.jurors:
        seat.label = f"Juror #{seat.seat_number}"
        seat.notes = ""
        seat.status = "neutral"
        seat.strike_type = "none"

    db.commit()
    db.refresh(case)
    return case
