"""Build the public spine contract from the canonical Case-linked truth tables."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from cf2 import registry
from cf2.cartridges.base import blueprint_id_for, get_cartridge
from cf2.models import Case, Clock, Fact
from cf2.spine.authority import available_transitions
from cf2.spine.contracts import SpineClock, SpineFact, SpineGate, SpineSnapshot


def build_snapshot(db: Session, case: Case) -> SpineSnapshot:
    from cf2 import machine

    station = registry.get_station(case.current_station) or {"stage": "Closed"}
    facts = [
        SpineFact(
            id=fact.id,
            kind=fact.kind,
            text=fact.text,
            occurred_on=fact.occurred_on.isoformat() if fact.occurred_on else None,
            amount=fact.amount,
            confirmed=fact.confirmed,
            source=fact.source,
        )
        for fact in db.scalars(select(Fact).where(Fact.case_id == case.id).order_by(Fact.id)).all()
    ]
    clocks = [
        SpineClock(
            id=clock.id,
            station_id=clock.station_id,
            kind=clock.kind,
            label=clock.label,
            trigger_date=clock.trigger_date.isoformat() if clock.trigger_date else None,
            due_date=clock.due_date.isoformat() if clock.due_date else None,
            rule_cite=clock.rule_cite,
        )
        for clock in db.scalars(select(Clock).where(Clock.case_id == case.id).order_by(Clock.station_id, Clock.kind)).all()
    ]
    missing = () if case.current_station == registry.CLOSED else tuple(machine.gate_missing(db, case, case.current_station))
    gate = SpineGate(station_id=case.current_station, passed=not missing, missing=missing)
    cartridge = get_cartridge(case.jurisdiction)
    return SpineSnapshot(
        blueprint_id=blueprint_id_for(case.jurisdiction, case.track, case.role),
        stage=str(station.get("stage") or "Closed"),
        station_id=case.current_station,
        facts=tuple(facts),
        gates=(gate,),
        clocks=tuple(clocks),
        available_transitions=tuple(available_transitions(case.current_station, case.posture)),
        blocking_reasons=missing,
        verification_warnings=tuple(cartridge.verification_warnings),
    )
