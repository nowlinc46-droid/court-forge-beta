"""Pure station-transition authority used by the active S01-S15 runtime."""
from __future__ import annotations

from dataclasses import dataclass

from cf2 import registry


class SpineTransitionError(Exception):
    def __init__(self, code: str, detail: str, missing: list[str] | None = None):
        super().__init__(detail)
        self.code = code
        self.detail = detail
        self.missing = missing or []


@dataclass(frozen=True)
class TransitionDecision:
    target: str
    skipped_stations: tuple[str, ...] = ()
    required_event: str | None = None


def _main_path(start: str, stop: str) -> tuple[str, ...]:
    previous: dict[str, str] = {}
    queue, seen = [start], {start}
    transitions = registry.transitions()
    while queue:
        current = queue.pop(0)
        if current == stop:
            break
        for target in transitions.get(current) or []:
            if target not in seen and target != registry.CLOSED:
                seen.add(target)
                previous[target] = current
                queue.append(target)
    if stop not in previous:
        return ()
    path: list[str] = []
    current = previous[stop]
    while current != start:
        path.append(current)
        current = previous[current]
    return tuple(reversed(path))


def available_transitions(station_id: str, posture_id: str | None = None) -> list[dict[str, str]]:
    if station_id == registry.CLOSED:
        return []
    branches = registry.branches(station_id)
    if branches:
        return [
            {"event": str(branch["event"]), "label": str(branch["label"]), "target": str(branch["to"])}
            for branch in branches
        ]
    if station_id == "S01" and posture_id and registry.posture(posture_id):
        return [
            {
                "event": "ADVANCE",
                "label": "Continue",
                "target": str(registry.posture(posture_id)["jumpTo"]),
            }
        ]
    return [
        {"event": "ADVANCE", "label": "Continue", "target": target}
        for target in registry.transitions().get(station_id) or []
    ]


def resolve_transition(station_id: str, posture_id: str, event: str | None = None) -> TransitionDecision:
    if station_id == registry.CLOSED:
        raise SpineTransitionError("CASE_CLOSED", "This case is closed.")

    branches = registry.branches(station_id)
    if branches:
        match = next((branch for branch in branches if branch["event"] == event), None)
        if not match:
            raise SpineTransitionError(
                "BRANCH_REQUIRED",
                f"{station_id} needs a choice: " + ", ".join(str(branch["event"]) for branch in branches),
            )
        return TransitionDecision(target=str(match["to"]), required_event=str(match["event"]))

    if station_id == "S01":
        posture = registry.posture(posture_id)
        if not posture:
            raise SpineTransitionError("INVALID_POSTURE", "Choose where the case stands today.")
        target = str(posture["jumpTo"])
        return TransitionDecision(target=target, skipped_stations=_main_path("S01", target))

    targets = registry.transitions().get(station_id) or []
    if not targets:
        raise SpineTransitionError("END_OF_MAP", "This is the last station.")
    return TransitionDecision(target=str(targets[0]))
