"""Server-side authority for the 1-to-1 map: gates + transitions.

The web app's XState machine mirrors these rules for instant feedback,
but only this module can move a case forward.
"""
from __future__ import annotations

from typing import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from cf2 import registry
from cf2.models import Case, Clock, EduProgress, Exhibit, Fact, Filing, Party, ServiceEvent, StationGate

VALID_ROLES = {"plaintiff", "defendant"}
VALID_TIERS = {"jp", "county", "district"}


class TransitionError(Exception):
    def __init__(self, code: str, detail: str, missing: list[str] | None = None):
        super().__init__(detail)
        self.code = code
        self.detail = detail
        self.missing = missing or []


def heard(db: Session, case_id: str, station_id: str) -> bool:
    return db.scalar(
        select(EduProgress.id).where(EduProgress.case_id == case_id, EduProgress.station_id == station_id)
    ) is not None


# ---- per-station gate checks (M0: S01 real, others = education heard; real checks land per milestone)
def _gate_s01(case: Case, _db: Session) -> list[str]:
    missing = []
    if case.role not in VALID_ROLES:
        missing.append("Choose your bench (Plaintiff or Defendant)")
    if case.court_tier not in VALID_TIERS:
        missing.append("Choose the court (amount range)")
    if not registry.posture(case.posture or ""):
        missing.append("Choose where your case stands today")
    return missing


def _gate_s02(case: Case, db: Session) -> list[str]:
    missing: list[str] = []
    parties = db.scalars(select(Party).where(Party.case_id == case.id)).all()
    facts = db.scalars(select(Fact).where(Fact.case_id == case.id)).all()
    for side, label in (("plaintiff", "Plaintiff"), ("defendant", "Defendant")):
        if not any(p.side == side and p.confirmed and p.name for p in parties):
            missing.append(f"Confirm the {label}'s name")
    me = next((p for p in parties if p.is_user and p.side == case.role), None)
    for field, label in (("address", "mailing address"), ("phone", "phone number"), ("email", "email")):
        if not (me and getattr(me, field)):
            missing.append(f"Say your {label} (TRCP 57 signature block)")
    if not any(f.confirmed and f.kind == "event" for f in facts):
        missing.append("Confirm at least one event from your story")
    pending = sum(1 for f in facts if not f.confirmed) + sum(1 for p in parties if not p.confirmed and p.name)
    if pending:
        missing.append(f"Tap ✓ or ✕ on {pending} remaining card{'s' if pending != 1 else ''}")
    return missing


def _gate_s03(case: Case, db: Session) -> list[str]:
    missing: list[str] = []
    if case.role == "defendant":
        if case.posture != "pre_suit" and not case.served_on:
            missing.append("Tap the date you were served")
    else:
        if not case.claim_family:
            missing.append("Pick what kind of claim this is")
        if not case.incident_on:
            missing.append("Tap the date it happened")
        if case.claim_family == "dtpa" and case.posture == "pre_suit":
            if case.dtpa_notice not in ("sent", "not_yet"):
                missing.append("Answer whether a DTPA notice letter was sent")
            elif case.dtpa_notice == "sent" and not case.dtpa_notice_on:
                missing.append("Tap the date the notice letter was sent")
    if not missing and not db.scalars(select(Clock).where(Clock.case_id == case.id, Clock.station_id == "S03")).first():
        if case.role != "defendant" or case.posture != "pre_suit":
            missing.append("Clock has not been computed yet")
    return missing


def _gate_s04(case: Case, db: Session) -> list[str]:
    missing: list[str] = []
    exhibits = db.scalars(select(Exhibit).where(Exhibit.case_id == case.id).order_by(Exhibit.locker_no)).all()
    if not exhibits:
        if not case.vault_deferred:
            missing.append("Drop at least one exhibit into a locker (or tap 'I'll add exhibits later')")
        return missing
    linkable = db.scalars(
        select(Fact.id).where(Fact.case_id == case.id, Fact.confirmed.is_(True), Fact.kind.in_(("event", "money")))
    ).all()
    if linkable:
        unlinked = [ex for ex in exhibits if not (ex.linked_fact_ids or [])]
        if unlinked:
            nums = ", ".join(f"#{ex.locker_no}" for ex in unlinked[:3])
            missing.append(f"Tap which fact Locker {nums} proves")
    return missing


def _gate_s05(case: Case, _db: Session) -> list[str]:
    reviewed = set(case.reviewed_rules or [])
    if len(reviewed) < 2:
        need = 2 - len(reviewed)
        return [f"Tap at least {need} more glowing rule book{'s' if need != 1 else ''} to hear the rule"]
    return []


def _gate_s06(case: Case, db: Session) -> list[str]:
    filing = db.scalars(select(Filing).where(Filing.case_id == case.id, Filing.station_id == "S06")).first()
    if not filing or filing.status not in ("final", "filed"):
        return ["Move your pleading from DRAFT to the FINAL notebook"]
    return []


def _gate_s07(case: Case, _db: Session) -> list[str]:
    if case.fee_path == "pay_fee":
        return []
    if case.fee_path == "fee_waiver":
        w = case.fee_waiver_data or {}
        if w.get("public_benefits") or w.get("legal_aid") or w.get("unable_to_afford"):
            return []
        return ["Tap at least one TRCP 145 reason you cannot afford court costs"]
    return ["Choose whether to pay court fees or request a TRCP 145 fee waiver"]


def _gate_s08(case: Case, db: Session) -> list[str]:
    filing = db.scalars(select(Filing).where(Filing.case_id == case.id, Filing.station_id == "S06")).first()
    if not filing or filing.status != "filed":
        return ["Drop your eFile receipt (or tap 'Confirm filed') at Window 1"]
    return []


def _gate_s09(case: Case, db: Session) -> list[str]:
    ev = db.scalars(select(ServiceEvent).where(ServiceEvent.case_id == case.id)).first()
    missing: list[str] = []
    if not ev or not ev.method:
        missing.append("Tap how the papers were served")
    if not ev or not ev.served_on:
        missing.append("Tap the date of service")
    return missing


def _gate_s10(case: Case, _db: Session) -> list[str]:
    d = case.default_packet or {}
    if case.role == "defendant":
        if not (d.get("accident_mistake") and d.get("meritorious_defense") and d.get("no_delay")):
            return ["Confirm all three Craddock elements for your Motion to Set Aside"]
    else:
        if not (d.get("scra_checked") and d.get("last_known_address")):
            return ["Confirm both SCRA Military Status and Last Known Address (TRCP 239a)"]
    return []


GATE_CHECKS: dict[str, Callable[[Case, Session], list[str]]] = {
    "S01": _gate_s01,
    "S02": _gate_s02,
    "S03": _gate_s03,
    "S04": _gate_s04,
    "S05": _gate_s05,
    "S06": _gate_s06,
    "S07": _gate_s07,
    "S08": _gate_s08,
    "S09": _gate_s09,
    "S10": _gate_s10,
}


def evaluate_gate(db: Session, case: Case, station_id: str) -> list[str]:
    missing: list[str] = []
    if not heard(db, case.id, station_id):
        missing.append("Listen to this station's lesson")
    check = GATE_CHECKS.get(station_id)
    if check:
        missing.extend(check(case, db))
    row = db.scalar(select(StationGate).where(StationGate.case_id == case.id, StationGate.station_id == station_id))
    if row is None:
        row = StationGate(case_id=case.id, station_id=station_id)
        db.add(row)
    row.passed = not missing
    row.missing = missing
    return missing


def _main_path(start: str, stop: str) -> list[str]:
    """Stations strictly between start and stop on the shortest path through the map."""
    t = registry.transitions()
    prev: dict[str, str] = {}
    queue, seen = [start], {start}
    while queue:
        cur = queue.pop(0)
        if cur == stop:
            break
        for nxt in t.get(cur) or []:
            if nxt not in seen and nxt != registry.CLOSED:
                seen.add(nxt)
                prev[nxt] = cur
                queue.append(nxt)
    if stop not in prev:
        return []
    path, cur = [], prev[stop]
    while cur != start:
        path.append(cur)
        cur = prev[cur]
    return path[::-1]


def _unlock(case: Case, station_id: str) -> None:
    if station_id not in (case.unlocked or []):
        case.unlocked = [*(case.unlocked or []), station_id]


def advance(db: Session, case: Case, event: str | None = None) -> Case:
    cur = case.current_station
    if cur == registry.CLOSED:
        raise TransitionError("CASE_CLOSED", "This case is closed.")

    missing = evaluate_gate(db, case, cur)
    if missing:
        raise TransitionError("GATE_INCOMPLETE", f"{cur} is not complete yet.", missing)

    options = registry.branches(cur)
    if options:
        match = next((b for b in options if b["event"] == event), None)
        if not match:
            raise TransitionError(
                "BRANCH_REQUIRED", f"{cur} needs a choice: " + ", ".join(b["event"] for b in options)
            )
        target = match["to"]
    elif cur == "S01":
        target = registry.posture(case.posture)["jumpTo"]
        skipped = _main_path("S01", target)
        case.review_stations = [*skipped]
        for sid in skipped:
            _unlock(case, sid)
    else:
        nexts = registry.transitions().get(cur) or []
        if not nexts:
            raise TransitionError("END_OF_MAP", "This is the last station.")
        target = nexts[0]

    case.current_station = target
    if target != registry.CLOSED:
        _unlock(case, target)
    return case
