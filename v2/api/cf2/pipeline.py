"""Document-Driven Texas Litigation Pipeline & Objective Motion Trigger Engine.

Strictly non-UPL (Tex. Gov't Code § 81.101(c)):
- Derives the 7-stage Texas civil spine state directly from accepted SQLite records
  and filed/stamped court documents (never guessing or advising).
- Evaluates purely objective procedural prerequisites for common Texas motions
  ('triggered' vs. 'not_triggered') so users can see which motions fit their
  current procedural stage without receiving legal strategy advice.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from cf2 import clocks
from cf2.models import Case, CaseClaim, Clock, Exhibit, Fact, Filing, Party


def derive_case_pipeline(db: Session, case: Case) -> dict:
    """Compute the 7-stage Texas civil pipeline strictly from accepted case truth."""
    parties = list(db.scalars(select(Party).where(Party.case_id == case.id)).all())
    facts = list(db.scalars(select(Fact).where(Fact.case_id == case.id)).all())
    claims = list(db.scalars(select(CaseClaim).where(CaseClaim.case_id == case.id)).all())
    clock_rows = list(db.scalars(select(Clock).where(Clock.case_id == case.id)).all())
    exhibits = list(db.scalars(select(Exhibit).where(Exhibit.case_id == case.id)).all())
    filings = list(db.scalars(select(Filing).where(Filing.case_id == case.id)).all())

    role = (case.role or "").strip().lower()
    tier = (case.court_tier or "county").strip().lower()
    posture = (case.posture or "pre_suit").strip().lower()
    is_jp = tier == "jp"
    is_def = role == "defendant"

    accepted_parties = [p for p in parties if p.confirmed and p.name]
    accepted_facts = [f for f in facts if f.confirmed]
    accepted_claims = [c for c in claims if c.decision == "applies"]

    checklist = case.efile_checklist or {}
    dp = case.default_packet or {}
    bw = case.back_wing_dates or {}
    m6 = case.m6_state or {}

    has_filed_initial = bool(
        case.cause_number
        or checklist.get("submitted")
        or checklist.get("file_stamp_date")
        or posture in {"filed", "served", "answered", "discovery", "mediation", "trial", "post_judgment"}
        or any(f.status == "filed" for f in filings)
    )
    has_service_return = bool(
        case.served_on
        or posture in {"served", "answered", "discovery", "mediation", "trial", "post_judgment"}
    )
    has_answer = bool(
        dp.get("defendant_answered")
        or bw.get("answer_on")
        or posture in {"answered", "discovery", "mediation", "trial", "post_judgment"}
        or any(f.doc_type in {"original_answer", "opposing_original_answer"} and f.status == "filed" for f in filings)
    )
    has_default_judgment = bool(
        dp.get("default_entered")
        or (m6.get("judgment_outcome") == "default")
    )
    has_judgment = bool(
        has_default_judgment
        or bw.get("judgment_on")
        or posture == "post_judgment"
        or bool(m6.get("judgment_outcome"))
    )

    intake_done = bool(role) and (len(accepted_facts) > 0 or len(accepted_parties) > 0 or has_filed_initial)
    clocks_done = len(accepted_claims) > 0 or len(clock_rows) > 0 or bool(case.served_on)
    evidence_done = len(exhibits) > 0 or bool(case.vault_deferred)
    efile_done = has_filed_initial
    service_done = has_service_return
    answer_or_default_done = has_answer or has_default_judgment
    courtroom_done = has_judgment or case.current_station == "CLOSED"

    raw_stages = [
        {
            "id": "intake",
            "num": 1,
            "label": "Intake",
            "room": "R1",
            "target": "kiosk",
            "done": intake_done,
            "truth_doc": (
                f"{len(accepted_facts)} accepted fact(s) · {len(accepted_parties)} party(ies)"
                if (accepted_facts or accepted_parties)
                else ("Existing case detected" if has_filed_initial else "Speak, type, or drop case papers in My Clerk Kiosk")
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
                f"{len(clock_rows)} active Texas clock(s)"
                if clock_rows
                else (f"{len(accepted_claims)} rule(s) accepted" if accepted_claims else "Accept revealed deadlines on Wall Calendar")
            ),
            "next_hint": "Review accepted Texas deadlines and add daily notes on the Wall Calendar",
        },
        {
            "id": "evidence",
            "num": 3,
            "label": "Evidence",
            "room": "R2",
            "target": "S04",
            "done": evidence_done,
            "truth_doc": (
                f"{len(exhibits)} exhibit(s) in Binder"
                if exhibits
                else ("Binder deferred for now" if case.vault_deferred else "Upload contracts, photos, receipts, or video (500 MB)")
            ),
            "next_hint": "Organize exhibits and link them to your facts & claims in the Evidence Binder",
        },
        {
            "id": "efile",
            "num": 4,
            "label": "eFile",
            "room": "R2",
            "target": "S02",
            "done": efile_done,
            "truth_doc": (
                f"Cause No. {case.cause_number}"
                if case.cause_number
                else (
                    f"File-stamped {checklist.get('file_stamp_date')}"
                    if checklist.get("file_stamp_date")
                    else (
                        "Blank PDF #5 + Certificate of Service (#13) -> eFileTexas"
                        if is_def
                        else (
                            "Blank PDF #1 + Citation (#3) + Fee/TRCP 145 -> eFileTexas"
                            if is_jp
                            else "Blank PDF #1 + CIS (#2) + Citation (#3) + Fee/TRCP 145 -> eFileTexas"
                        )
                    )
                )
            ),
            "next_hint": "Download blank 2-page PDF, pass 8-point Pre-Flight, and record your Cause #",
        },
        {
            "id": "service",
            "num": 5,
            "label": "Service",
            "room": "R1",
            "target": "S09",
            "done": service_done,
            "truth_doc": (
                f"Served {case.served_on.isoformat()} (TRCP 107)"
                if case.served_on
                else ("Service recorded" if service_done else "Record Return of Service (TRCP 107) to start Answer Clock")
            ),
            "next_hint": "Log citation service date to start the 14-day (JP) or Mon. 10 a.m. after 20-day Answer Clock",
        },
        {
            "id": "answer_or_default",
            "num": 6,
            "label": "Answer / Default",
            "room": "R1",
            "target": "S10",
            "done": answer_or_default_done,
            "truth_doc": (
                "Original Answer on file -> Courtroom unlocked"
                if has_answer
                else (
                    "Default Judgment recorded"
                    if has_default_judgment
                    else "Fork: Answer filed -> Discovery | No Answer -> SCRA + Last-Known-Address Default Packet"
                )
            ),
            "next_hint": "Track Defendant's Answer or prepare Default Packet (SCRA + Last-Known-Address Cert)",
        },
        {
            "id": "courtroom",
            "num": 7,
            "label": "Courtroom",
            "room": "R3",
            "target": "S11",
            "done": courtroom_done,
            "truth_doc": (
                "Judgment / Post-Judgment Doors (A/B/C)"
                if has_judgment
                else (
                    "JP Discovery (TRCP 500.9 judge leave) -> Mediation -> Trial -> Post-Judgment"
                    if is_jp
                    else "Disclosures (30d) -> Discovery -> Motions -> Mediation -> Trial -> Post-Judgment"
                )
            ),
            "next_hint": "Move through Discovery, Motions, Mediation, Pretrial, Trial, and Post-Judgment Doors",
        },
    ]

    # Mark the first incomplete stage as "current"; all earlier completed stages as "done"; rest as "ready".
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
            has_filed_initial=has_filed_initial,
            has_service_return=has_service_return,
            has_answer=has_answer,
            has_judgment=has_judgment,
            is_jp=is_jp,
        ),
    }


def grade_motion_triggers(
    case: Case,
    *,
    has_filed_initial: bool,
    has_service_return: bool,
    has_answer: bool,
    has_judgment: bool,
    is_jp: bool,
) -> list[dict]:
    """Objective procedural prerequisite check for common Texas motions (strictly non-UPL)."""
    today = clocks.today_tx()
    answer_overdue = False
    if case.served_on and not has_answer:
        due = clocks.answer_deadline(case.served_on, case.court_tier or "county")
        if due and today > due.due_date:
            answer_overdue = True

    return [
        {
            "id": "default_judgment",
            "title": "Motion for Default Judgment",
            "rule": "TRCP 239 / TRCP 503.1",
            "status": "triggered" if (has_filed_initial and has_service_return and not has_answer and answer_overdue) else "not_triggered",
            "reason": (
                "Petition filed, Return of Service recorded, Answer deadline passed with no Answer on file."
                if (has_filed_initial and has_service_return and not has_answer and answer_overdue)
                else ("Not triggered — Answer is already on file." if has_answer else "Not triggered yet — requires filed Petition, Return of Service, and expired Answer deadline.")
            ),
        },
        {
            "id": "motion_to_compel",
            "title": "Motion to Compel Discovery",
            "rule": "TRCP 215.1" + (" (JP: TRCP 500.9 leave required first)" if is_jp else ""),
            "status": "triggered" if (has_answer and not has_judgment) else "not_triggered",
            "reason": (
                "Case is in active post-Answer litigation (verify discovery requests are 30+ days past service)."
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
                else "Not triggered yet — typically follows Answer and evidence compilation."
            ),
        },
        {
            "id": "continuance",
            "title": "Motion for Continuance",
            "rule": "TRCP 251 / TRCP 252",
            "status": "triggered" if (has_filed_initial and not has_judgment) else "not_triggered",
            "reason": (
                "Case has an active Cause Number and is pre-Judgment (requires sworn affidavit showing good cause)."
                if (has_filed_initial and not has_judgment)
                else "Not triggered yet — requires a pending court setting or hearing."
            ),
        },
        {
            "id": "new_trial",
            "title": "Motion for New Trial",
            "rule": "TRCP 329b (30d) / TRCP 505.3 (14d JP)",
            "status": "triggered" if has_judgment else "not_triggered",
            "reason": (
                "Judgment recorded — strict post-judgment window applies (14 days JP / 30 days County-District)."
                if has_judgment
                else "Not triggered yet — only available after a Judgment is signed."
            ),
        },
    ]
