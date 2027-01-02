"""Authoritative S01-S14 gate evaluation for the verified civil blueprint."""
from __future__ import annotations

from datetime import date
from typing import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from cf2 import clocks, registry
from cf2.models import Case, Clock, DiscoveryItem, EduProgress, Exhibit, Fact, Filing, Party, ServiceEvent

VALID_ROLES = {"plaintiff", "defendant"}
VALID_TIERS = {"jp", "county", "district"}


def heard(db: Session, case_id: str, station_id: str) -> bool:
    return db.scalar(
        select(EduProgress.id).where(EduProgress.case_id == case_id, EduProgress.station_id == station_id)
    ) is not None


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
    if not any(f.confirmed and f.kind == "event" for f in facts):
        missing.append("Confirm at least one event from your story")
    pending = sum(1 for f in facts if not f.confirmed) + sum(1 for p in parties if not p.confirmed and p.name)
    if pending:
        missing.append(f"Tap ✓ or ✕ on {pending} remaining card{'s' if pending != 1 else ''}")
    return missing


def _gate_s03(case: Case, db: Session) -> list[str]:
    missing: list[str] = []
    s03_state = (case.m6_state or {}).get("s03_options") or {}
    claims_map = s03_state.get("claims") or {}
    notices_map = s03_state.get("notices") or {}
    applied_claims = [claim for claim in claims_map.values() if claim.get("decision") == "applies"]

    if case.role == "defendant":
        if case.posture != "pre_suit" and not case.served_on:
            missing.append("Tap the date you were served")
    else:
        if not case.claim_family and not applied_claims:
            missing.append("Tap 'Applies' on at least one Texas claim option")
        has_date = bool(case.incident_on) or any(claim.get("trigger_date") for claim in applied_claims)
        if not has_date:
            missing.append("Tap the date it happened")
        dtpa_opt = notices_map.get("dtpa_60") or {}
        if case.claim_family == "dtpa" and case.posture == "pre_suit" and dtpa_opt.get("decision") != "not_applicable":
            if case.dtpa_notice not in ("sent", "not_yet"):
                missing.append("Answer whether a DTPA notice letter was sent (or tap Does not apply)")
            elif case.dtpa_notice == "sent" and not case.dtpa_notice_on:
                missing.append("Tap the date the notice letter was sent")
        if case.posture == "pre_suit":
            for notice_id, notice in notices_map.items():
                if notice.get("decision") != "applies":
                    continue
                if notice_id == "dtpa_60" and case.claim_family == "dtpa":
                    continue
                if notice.get("status") == "sent" and not notice.get("trigger_date"):
                    missing.append(f"Tap the date sent for {notice_id}")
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
        unlinked = [exhibit for exhibit in exhibits if not (exhibit.linked_fact_ids or [])]
        if unlinked:
            numbers = ", ".join(f"#{exhibit.locker_no}" for exhibit in unlinked[:3])
            missing.append(f"Tap which fact Locker {numbers} proves")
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
        waiver = case.fee_waiver_data or {}
        if waiver.get("public_benefits") or waiver.get("legal_aid") or waiver.get("unable_to_afford"):
            return []
        return ["Tap at least one TRCP 145 reason you cannot afford court costs"]
    return ["Choose whether to pay court fees or request a TRCP 145 fee waiver"]


def _gate_s08(case: Case, db: Session) -> list[str]:
    missing: list[str] = []
    filing = db.scalars(select(Filing).where(Filing.case_id == case.id, Filing.station_id == "S06")).first()
    if not filing or filing.status != "filed" or not (filing.receipt_key or filing.file_stamp_date):
        missing.append("Drop your eFile receipt or file-stamped copy at Window 1")
    jurisdiction = (case.jurisdiction or "TX").upper()
    tier = (case.court_tier or "").lower()
    if jurisdiction == "TX" and case.role == "plaintiff" and tier in ("county", "district"):
        packet_docs = (case.m6_state or {}).get("packet_docs") or {}
        if not packet_docs.get("civil_case_info_sheet"):
            missing.append("Upload your Civil Case Information Sheet (TRCP 78a — required in County/District Court)")
    return missing


def _gate_s09(case: Case, db: Session) -> list[str]:
    event = db.scalars(select(ServiceEvent).where(ServiceEvent.case_id == case.id)).first()
    missing: list[str] = []
    if not event or not event.method:
        missing.append("Tap how the papers were served")
    if not event or not event.served_on:
        missing.append("Tap the date of service")
    if case.role == "defendant":
        issued = ((case.m6_state or {}).get("service_chain") or {}).get("issued_citation") or {}
        if not (issued.get("confirmed") or (event and event.return_key)):
            missing.append("Upload and confirm the Citation you were served with (TRCP 99 / 501.1)")
    elif not event or not event.return_key:
        missing.append("Upload your signed Return of Service (TRCP 107 / 501.3)")
    return missing


def _gate_s10(case: Case, db: Session) -> list[str]:
    packet = case.default_packet or {}
    if case.role == "defendant":
        if not (packet.get("accident_mistake") and packet.get("meritorious_defense") and packet.get("no_delay")):
            return ["Confirm all three Craddock elements for your Motion to Set Aside"]
        return []

    filings = list(db.scalars(select(Filing).where(Filing.case_id == case.id)).all())
    answer = next(
        (
            filing
            for filing in filings
            if filing.status == "filed"
            and (filing.doc_type or "").lower()
            in {"answer", "original_answer", "opposing_original_answer", "bc_response_to_civil_claim"}
        ),
        None,
    )
    if answer:
        return []

    missing: list[str] = []
    today = clocks.today_tx()
    answer_clock = db.scalars(
        select(Clock).where(Clock.case_id == case.id, Clock.station_id == "S09", Clock.kind == "answer")
    ).first()
    if not answer_clock or not answer_clock.due_date:
        missing.append("Upload Return of Service (S09) to compute Defendant's Answer deadline")
    elif today <= answer_clock.due_date:
        missing.append(f"Defendant's Answer deadline ({answer_clock.due_date.isoformat()}) has not passed yet")

    jurisdiction = (case.jurisdiction or "TX").upper()
    tier = (case.court_tier or "").lower()
    if jurisdiction == "TX" and tier in ("county", "district"):
        return_filed_on = ((case.m6_state or {}).get("service_chain") or {}).get("return_filed_on")
        if not return_filed_on:
            missing.append("Log the date your Return of Service was filed with the clerk (TRCP 107(h) 10-day rule)")
        else:
            try:
                status = clocks.return_on_file_10_day_ready(date.fromisoformat(str(return_filed_on)), today=today)
                if not status["ready"]:
                    missing.append(
                        "Return of Service must be on file 10 full days before default judgment "
                        f"(TRCP 107(h) — earliest: {status['earliest_default_date']})"
                    )
            except ValueError:
                missing.append("Log a valid Return of Service filing date (TRCP 107(h))")

    if not packet.get("scra_affidavit_key"):
        missing.append("Upload your SCRA Military Status Affidavit / DMDC report (50 U.S.C. § 3931)")
    if not packet.get("last_known_address"):
        missing.append("Confirm Certificate of Last Known Mailing Address (TRCP 239a)")

    default_filing = next(
        (filing for filing in filings if filing.status == "filed" and "default" in (filing.doc_type or "").lower()),
        None,
    )
    if not default_filing:
        missing.append("Upload your file-stamped Default Judgment Motion packet (Fork B) or opposing Answer (Fork A)")
    return missing


def _gate_s11(case: Case, db: Session) -> list[str]:
    state = case.m6_state or {}
    has_items = db.scalars(select(DiscoveryItem.id).where(DiscoveryItem.case_id == case.id)).first() is not None
    if state.get("discovery_mode") or has_items:
        return []
    return ["Pick your discovery path or log a discovery item"]


def _gate_s12(case: Case, _db: Session) -> list[str]:
    state = case.m6_state or {}
    if state.get("mediation_status") or state.get("msj_status"):
        return []
    return ["Tap your mediation or summary judgment status"]


def _gate_s13(case: Case, _db: Session) -> list[str]:
    state = case.m6_state or {}
    if state.get("trial_mode") in ("bench", "jury"):
        return []
    return ["Choose Bench Trial (Judge) or Jury Trial"]


def _gate_s14(case: Case, _db: Session) -> list[str]:
    steps = (case.m6_state or {}).get("rehearsed_steps") or []
    if len(steps) >= 2:
        return []
    return ["Tap at least 2 trial stages to rehearse the Order of Proof"]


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
    "S11": _gate_s11,
    "S12": _gate_s12,
    "S13": _gate_s13,
    "S14": _gate_s14,
}


def gate_missing(db: Session, case: Case, station_id: str) -> list[str]:
    missing: list[str] = []
    if not heard(db, case.id, station_id):
        missing.append("Listen to this station's lesson")
    check = GATE_CHECKS.get(station_id)
    if check:
        missing.extend(check(case, db))
    return missing
