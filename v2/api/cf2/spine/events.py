"""Case-linked transition audit events and deterministic replay."""
from __future__ import annotations

from typing import Iterable

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from cf2.cartridges.base import blueprint_id_for
from cf2.models import Case, SpineEvent


def record_transition(
    db: Session,
    case: Case,
    event_type: str,
    from_station: str,
    to_station: str,
    *,
    source_type: str = "transition",
    source_id: str = "",
    payload: dict | None = None,
) -> SpineEvent:
    last = db.scalar(
        select(func.max(SpineEvent.sequence)).where(SpineEvent.case_id == case.id)
    ) or 0
    row = SpineEvent(
        case_id=case.id,
        sequence=last + 1,
        event_type=event_type,
        from_station=from_station,
        to_station=to_station,
        blueprint_id=blueprint_id_for(case.jurisdiction, case.track, case.role),
        source_type=source_type,
        source_id=source_id,
        payload=payload or {},
    )
    db.add(row)
    return row


def transition_event_type(case: Case, from_station: str, requested_event: str | None) -> str:
    if requested_event:
        return requested_event
    if from_station == "S08":
        return "PETITION_FILED" if case.role == "plaintiff" else "ANSWER_FILED"
    return "ADVANCE"


def replay_station(events: Iterable[SpineEvent], initial_station: str = "S01") -> str:
    ordered = sorted(events, key=lambda row: (row.sequence, row.id))
    station = initial_station
    expected_sequence = 1
    for row in ordered:
        if row.sequence != expected_sequence:
            raise ValueError(f"Spine event sequence gap: expected {expected_sequence}, got {row.sequence}")
        if row.from_station != station:
            raise ValueError(
                f"Spine event chain mismatch at sequence {row.sequence}: expected {station}, got {row.from_station}"
            )
        station = row.to_station
        expected_sequence += 1
    return station
