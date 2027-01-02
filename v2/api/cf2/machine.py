"""Server-side facade for the authoritative 1-to-1 blueprint spine.

The web app's XState machine mirrors these rules for instant feedback,
but only this module can move a case forward.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from cf2 import registry
from cf2.models import Case, Filing, StationGate
from cf2.spine.authority import SpineTransitionError, resolve_transition
from cf2.spine.events import record_transition, transition_event_type
from cf2.spine.gates import GATE_CHECKS, VALID_ROLES, VALID_TIERS
from cf2.spine.gates import gate_missing as authority_gate_missing
from cf2.spine.gates import heard as authority_heard


class TransitionError(Exception):
    def __init__(self, code: str, detail: str, missing: list[str] | None = None):
        super().__init__(detail)
        self.code = code
        self.detail = detail
        self.missing = missing or []


def heard(db: Session, case_id: str, station_id: str) -> bool:
    return authority_heard(db, case_id, station_id)


def gate_missing(db: Session, case: Case, station_id: str) -> list[str]:
    return authority_gate_missing(db, case, station_id)


def evaluate_gate(db: Session, case: Case, station_id: str) -> list[str]:
    missing = gate_missing(db, case, station_id)
    row = db.scalar(select(StationGate).where(StationGate.case_id == case.id, StationGate.station_id == station_id))
    if row is None:
        row = StationGate(case_id=case.id, station_id=station_id)
        db.add(row)
    row.passed = not missing
    row.missing = missing
    return missing


def _unlock(case: Case, station_id: str) -> None:
    if station_id not in (case.unlocked or []):
        case.unlocked = [*(case.unlocked or []), station_id]


def _transition_source(db: Session, case: Case, station_id: str) -> tuple[str, str]:
    if station_id != "S08":
        return "transition", ""
    filing = db.scalars(
        select(Filing)
        .where(Filing.case_id == case.id, Filing.station_id == "S06", Filing.status == "filed")
        .order_by(Filing.file_stamp_date.desc())
    ).first()
    return ("filing", filing.id) if filing else ("transition", "")


def advance(db: Session, case: Case, event: str | None = None) -> Case:
    cur = case.current_station
    if cur == registry.CLOSED:
        raise TransitionError("CASE_CLOSED", "This case is closed.")

    missing = evaluate_gate(db, case, cur)
    if missing:
        raise TransitionError("GATE_INCOMPLETE", f"{cur} is not complete yet.", missing)

    try:
        decision = resolve_transition(cur, case.posture or "", event)
    except SpineTransitionError as exc:
        raise TransitionError(exc.code, exc.detail, exc.missing) from exc
    if decision.skipped_stations:
        case.review_stations = [*decision.skipped_stations]
        for sid in decision.skipped_stations:
            _unlock(case, sid)

    target = decision.target
    case.current_station = target
    if target != registry.CLOSED:
        _unlock(case, target)
    source_type, source_id = _transition_source(db, case, cur)
    record_transition(
        db,
        case,
        transition_event_type(case, cur, event),
        cur,
        target,
        source_type=source_type,
        source_id=source_id,
        payload={"role": case.role, "court_tier": case.court_tier, "posture": case.posture},
    )
    return case
