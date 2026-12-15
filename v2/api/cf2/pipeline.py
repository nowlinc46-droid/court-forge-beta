"""Document-Driven Texas Litigation Pipeline & Objective Motion Trigger Engine.

Strictly non-UPL (Tex. Gov't Code § 81.101(c)) & Strict Document Truth ("No Document, No Green"):
- A pipeline stage turns green ('done') ONLY when its real backing document or computed record
  exists in SQLite (confirmed facts, computed Clock with due_date, uploaded Exhibit, uploaded
  eFile receipt / file-stamped Filing, uploaded Return of Service, filed Answer/Default, or
  filed Judgment). Self-reported posture or checkboxes without the document stay amber/open.
- Evaluates purely objective procedural prerequisites for common Texas motions
  ('triggered' vs. 'not_triggered') without giving legal strategy advice.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from cf2 import clocks
from cf2.models import Case, CaseClaim, Clock, DeadlineOverride, Exhibit, Fact, Filing, Party, ServiceEvent


def derive_case_pipeline(db: Session, case: Case) -> dict:
    """Compute the 7-stage Texas civil pipeline strictly from backing SQLite documents & clocks."""
    parties = list(db.scalars(select(Party).where(Party.case_id == case.id)).all())
    facts = list(db.scalars(select(Fact).where(Fact.case_id == case.id)).all())
    claims = list(db.scalars(select(CaseClaim).where(CaseClaim.case_id == case.id)).all())
    clock_rows = list(db.scalars(select(Clock).where(Clock.case_id == case.id)).all())
    override_rows = list(db.scalars(select(DeadlineOverride).where(DeadlineOverride.case_id == case.id)).all())
    exhibits = list(db.scalars(select(Exhibit).where(Exhibit.case_id == case.id)).all())
    filings = list(db.scalars(select(Filing).where(Filing.case_id == case.id)).all())
    service_events = list(db.scalars(select(ServiceEvent).where(ServiceEvent.case_id == case.id)).all())

    role = (case.role or "").strip().lower()
    tier = (case.court_tier or "county").strip().lower()
    is_jp = tier == "jp"
    is_def = role == "defendant"

    accepted_parties = [p for p in parties if p.confirmed and p.name]
    accepted_facts = [f for f in facts if f.confirmed]
    accepted_claims = [c for c in claims if c.decision == "applies"]
    seen_clk: set[tuple[str, str]] = set()
    computed_clocks: list[tuple[str, str]] = []
    for c in clock_rows:
        if c.due_date is None:
            continue
        k = (c.kind or c.label, c.due_date.isoformat())
        if k not in seen_clk:
            seen_clk.add(k)
            computed_clocks.append(k)
    for ov in override_rows:
        k = (ov.kind or ov.label, ov.due_date.isoformat())
        if k not in seen_clk:
            seen_clk.add(k)
            computed_clocks.append(k)

    # Strict document-backed checks ("No Document, No Green")
    has_efile_receipt = any(
        bool(f.receipt_key)
        and (f.doc_type or "").lower() in {"petition", "original_petition", "answer", "original_answer", "bc_notice_of_civil_claim", "bc_response_to_civil_claim"}
        for f in filings
    )
    has_stamped_initial = any(
        f.status == "filed"
        and bool(f.file_stamp_date)
        and (f.doc_type or "").lower() in {"petition", "original_petition", "answer", "original_answer", "bc_notice_of_civil_claim", "bc_response_to_civil_claim"}
        for f in filings
    )
    has_return_doc = any(bool(ev.return_key) for ev in service_events)
    served_date = next((ev.served_on for ev in service_events if ev.served_on), None) or case.served_on

    has_answer_filing = any(
        f.status == "filed"
        and (f.doc_type or "").lower() in {"answer", "original_answer", "opposing_original_answer", "bc_response_to_civil_claim"}
        for f in filings
    )
    has_default_filing = any(
        f.status == "filed" and "default" in (f.doc_type or "").lower()
        for f in filings
    )
    has_judgment_filing = any(
        f.status == "filed"
        and any(k in (f.doc_type or "").lower() for k in ("judgment", "nonsuit", "settlement"))
        for f in filings
    )

    intake_done = bool(role) and (len(accepted_facts) > 0 or len(accepted_parties) > 0)
    clocks_done = len(computed_clocks) > 0
    evidence_done = len(exhibits) > 0
    efile_done = has_efile_receipt or has_stamped_initial
    service_done = has_return_doc
    answer_or_default_done = has_answer_filing or has_default_filing
    courtroom_done = has_judgment_filing or case.current_station == "CLOSED"

    raw_stages = [
        {
            "id": "intake",
            "num": 1,
            "label": "Intake",
            "room": "R1",
            "target": "kiosk",
            "done": intake_done,
            "truth_doc": (
                f"✓ {len(accepted_facts)} accepted fact(s) · {len(accepted_parties)} party(ies)"
                if intake_done
                else "No accepted intake yet — speak, type, or drop papers in My Clerk Kiosk and tap ✓ Accept"
            ),
            "next_hint": "Open My Clerk Kiosk to index, redact (TRCP 21c), and Accept/Cut facts",
        },
        {
            "id": "clocks",
            "num": 2,
            "label": "Clocks",
            "room": "R2",
            "target": "S03",
            "done": clocks_done,
            "truth_doc": (
                f"✓ {len(computed_clocks)} computed Texas deadline clock(s) on calendar"
                if clocks_done
                else (
                    f"{len(accepted_claims)} rule(s) accepted — add a trigger date on Wall Calendar to compute deadline"
                    if accepted_claims
                    else "No computed deadlines yet — accept a revealed rule & date on the Wall Calendar"
                )
            ),
            "next_hint": "Accept revealed Texas rules & dates on the Wall Calendar to compute live deadlines",
        },
        {
            "id": "evidence",
            "num": 3,
            "label": "Evidence",
            "room": "R2",
            "target": "S04",
            "done": evidence_done,
            "truth_doc": (
                f"✓ {len(exhibits)} exhibit file(s) sealed in Binder"
                if evidence_done
                else "No exhibit files uploaded yet — drop contracts, photos, receipts, or video (up to 500 MB)"
            ),
            "next_hint": "Upload & link your supporting exhibits in the Evidence Binder",
        },
        {
            "id": "efile",
            "num": 4,
            "label": "eFile",
            "room": "R2",
            "target": "S02",
            "done": efile_done,
            "truth_doc": (
                f"✓ File-stamped filing on record{f' (Cause No. {case.cause_number})' if case.cause_number else ''}"
                if efile_done
                else (
                    f"Cause No. {case.cause_number} noted — upload file-stamped copy / eFileTexas receipt to complete"
                    if case.cause_number
                    else (
                        "Upload file-stamped Original Answer (#5) receipt in eFile Workbench"
                        if is_def
                        else (
                            "Upload file-stamped Original Petition (#1) receipt in eFile Workbench"
                            if is_jp
                            else "Upload file-stamped Original Petition (#1 + #2 CIS) receipt in eFile Workbench"
                        )
                    )
                )
            ),
            "next_hint": "Pass 8-point PDF Pre-Flight, submit on eFileTexas, and upload your file-stamped receipt",
        },
        {
            "id": "service",
            "num": 5,
            "label": "Service",
            "room": "R1",
            "target": "S09",
            "done": service_done,
            "truth_doc": (
                f"✓ Return of Service (TRCP 107) on file{f' · served {served_date.isoformat()}' if served_date else ''}"
                if service_done
                else (
                    f"Served date {served_date.isoformat()} noted — upload Return of Service (TRCP 107) to complete"
                    if served_date
                    else "No Return of Service (TRCP 107) uploaded yet"
                )
            ),
            "next_hint": "Upload the signed Return of Service (TRCP 107) to lock the Answer Clock",
        },
        {
            "id": "answer_or_default",
            "num": 6,
            "label": "Answer / Default",
            "room": "R1",
            "target": "S10",
            "done": answer_or_default_done,
            "truth_doc": (
                "✓ Filed Original Answer on record -> Courtroom unlocked"
                if has_answer_filing
                else (
                    "✓ Default Judgment filing on record"
                    if has_default_filing
                    else "No Answer or Default filing on record yet"
                )
            ),
            "next_hint": "Log Defendant's filed Answer or file Default Packet (SCRA + Last-Known-Address Cert)",
        },
        {
            "id": "courtroom",
            "num": 7,
            "label": "Courtroom",
            "room": "R3",
            "target": "S11",
            "done": courtroom_done,
            "truth_doc": (
                "✓ Signed Judgment / Case Closed on record"
                if courtroom_done
                else (
                    "JP Discovery (TRCP 500.9 judge leave) -> Mediation -> Trial -> Judgment"
                    if is_jp
                    else "Disclosures (30d) -> Discovery -> Motions -> Mediation -> Trial -> Judgment"
                )
            ),
            "next_hint": "Proceed through Discovery, Motions, Mediation, Pretrial, Trial, and Post-Judgment Doors",
        },
    ]

    active_stage_id = "courtroom"
    found_current = False
    stages: list[dict] = []
    for st in raw_stages:
        if st["done"]:
            status = "done"
        elif not found_current:
            status = "current"
            active_stage_id = st["id"]
            found_current = True
        else:
            status = "ready"
        stages.append({
            "id": st["id"],
            "num": st["num"],
            "label": st["label"],
            "room": st["room"],
            "target": st["target"],
            "status": status,
            "truth_doc": st["truth_doc"],
            "next_hint": st["next_hint"],
        })

    return {
        "case_id": case.id,
        "role": role or "plaintiff",
        "court_tier": tier,
        "is_jp": is_jp,
        "active_stage": active_stage_id,
        "completed_count": sum(1 for s in stages if s["status"] == "done"),
        "total_stages": len(stages),
        "stages": stages,
        "motion_triggers": grade_motion_triggers(
            case,
            served_date=served_date,
            has_filed_initial=efile_done or bool(case.cause_number),
            has_service_return=service_done,
            has_answer=has_answer_filing,
            has_judgment=courtroom_done,
            is_jp=is_jp,
        ),
    }


def grade_motion_triggers(
    case: Case,
    *,
    served_date,
    has_filed_initial: bool,
    has_service_return: bool,
    has_answer: bool,
    has_judgment: bool,
    is_jp: bool,
) -> list[dict]:
    """Objective procedural prerequisite check for common Texas motions (strictly non-UPL)."""
    today = clocks.today_tx()
    answer_overdue = False
    if served_date and not has_answer:
        due = clocks.answer_deadline(case.court_tier or "county", served_date)
        if due and today > due.due_date:
            answer_overdue = True

    return [
        {
            "id": "default_judgment",
            "title": "Motion for Default Judgment",
            "rule": "TRCP 239 / TRCP 503.1",
            "status": "triggered" if (has_filed_initial and has_service_return and not has_answer and answer_overdue) else "not_triggered",
            "reason": (
                "Petition filed, Return of Service on file, and Answer deadline passed with no Answer on record."
                if (has_filed_initial and has_service_return and not has_answer and answer_overdue)
                else ("Not triggered — Answer is already on file." if has_answer else "Not triggered yet — requires filed Petition, Return of Service on file, and expired Answer deadline.")
            ),
        },
        {
            "id": "motion_to_compel",
            "title": "Motion to Compel Discovery",
            "rule": "TRCP 215.1" + (" (JP: TRCP 500.9 leave required first)" if is_jp else ""),
            "status": "triggered" if (has_answer and not has_judgment) else "not_triggered",
            "reason": (
                "Case has a filed Answer and is pre-Judgment (verify discovery requests are 30+ days past service)."
                if (has_answer and not has_judgment)
                else "Not triggered yet — discovery begins after an Answer is filed."
            ),
        },
        {
            "id": "summary_judgment",
            "title": "Motion for Summary Judgment (MSJ)",
            "rule": "TRCP 166a" + (" (JP: TRCP 503.2)" if is_jp else ""),
            "status": "triggered" if (has_answer and not has_judgment) else "not_triggered",
            "reason": (
                "Case is post-Answer and pre-Judgment (21-day notice before hearing required under TRCP 166a(c))."
                if (has_answer and not has_judgment)
                else "Not triggered yet — typically follows a filed Answer and evidence compilation."
            ),
        },
        {
            "id": "continuance",
            "title": "Motion for Continuance",
            "rule": "TRCP 251 / TRCP 252",
            "status": "triggered" if (has_filed_initial and not has_judgment) else "not_triggered",
            "reason": (
                "Case has an active filing/Cause Number and is pre-Judgment (requires sworn affidavit showing good cause)."
                if (has_filed_initial and not has_judgment)
                else "Not triggered yet — requires an active filed case with a pending setting."
            ),
        },
        {
            "id": "new_trial",
            "title": "Motion for New Trial",
            "rule": "TRCP 329b (30d) / TRCP 505.3 (14d JP)",
            "status": "triggered" if has_judgment else "not_triggered",
            "reason": (
                "Judgment on record — strict post-judgment window applies (14 days JP / 30 days County-District)."
                if has_judgment
                else "Not triggered yet — only available after a Judgment is on record."
            ),
        },
    ]
