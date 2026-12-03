"""Clean blank starter case bootstrapper (zero demo exhibits, zero fake conflicts or PII)."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import CaseRecord, JurorSeat


DEFAULT_CASE_NUMBER = "PRO-SE-001"


def ensure_sample_case(db: Session) -> CaseRecord:
    """Ensure one clean, blank active Pro Se workspace exists (no pre-seeded demo files)."""
    existing = db.scalar(select(CaseRecord).order_by(CaseRecord.created_at.asc()))
    if existing:
        return existing

    case = CaseRecord(
        case_number=DEFAULT_CASE_NUMBER,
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
    case.case_number = DEFAULT_CASE_NUMBER
    case.title = "Untitled Case Workspace (Upload First Document)"
    case.proceeding_type = "civil_defense"
    case.plaintiff_name = "[MISSING: PLAINTIFF_NAME]"
    case.defendant_name = "[MISSING: DEFENDANT_NAME]"
    case.court_name = "[MISSING: COURT_NAME]"
    case.judge_name = "[MISSING: ASSIGNED_JUDGE_NAME]"
    case.courtroom_info = "[MISSING: COURTROOM_OR_ZOOM]"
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
    case.audit_events.clear()

    for seat in case.jurors:
        seat.label = f"Juror #{seat.seat_number}"
        seat.notes = ""
        seat.status = "neutral"
        seat.strike_type = "none"

    db.commit()
    db.refresh(case)
    return case
