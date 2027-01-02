"""Typed, serialized views shared by the spine adapter and event replay."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class SpineFact:
    id: str
    kind: str
    text: str
    occurred_on: str | None
    amount: float | None
    confirmed: bool
    source: str


@dataclass(frozen=True)
class SpineGate:
    station_id: str
    passed: bool
    missing: tuple[str, ...]


@dataclass(frozen=True)
class SpineClock:
    id: str
    station_id: str
    kind: str
    label: str
    trigger_date: str | None
    due_date: str | None
    rule_cite: str


@dataclass(frozen=True)
class SpineSnapshot:
    blueprint_id: str
    stage: str
    station_id: str
    facts: tuple[SpineFact, ...]
    gates: tuple[SpineGate, ...]
    clocks: tuple[SpineClock, ...]
    available_transitions: tuple[dict[str, Any], ...]
    blocking_reasons: tuple[str, ...]
    verification_warnings: tuple[dict[str, str], ...]

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)
