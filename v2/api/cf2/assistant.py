"""Front-to-rear Texas procedural Station Assistant (Tex. Gov't Code § 81.101(c)).

Available at every station (S01-S15) with full TRCP 21c-redacted case context:
- Explains Texas rules in plain English for the user's current station, role, and court tier
- Helps organize the user's own facts, exhibits, and neutral procedural options
- Never invents deadlines (defers to deterministic clocks.py) and never gives legal advice
- Gracefully falls back to the station's built-in lesson + rules when offline
"""
from __future__ import annotations

import base64
import os

import httpx
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from cf2 import ai_brain, registry
from cf2.db import get_db
from cf2.models import Case, CaseStatement, Clock, Exhibit, Fact, Filing, Party, ServiceEvent

router = APIRouter(prefix="/api/v2/cases/{case_id}")
transcribe_router = APIRouter(prefix="/api/v2")

ASSISTANT_SYSTEM = (
    "You are CourtForge's Texas Civil Procedure Guide (Tex. Gov't Code § 81.101(c)). "
    "You explain Texas Rules of Civil Procedure (TRCP), Texas Rules of Evidence (TRE), and court workflows "
    "in clear, plain English for self-represented Texans. You organize ONLY facts provided by the user, "
    "explain neutral procedural options, and help polish the user's own factual wording. "
    "BUILT-IN COURTFORGE TOOLS YOU CAN POINT USERS TO: "
    "(a) Civil Prep Wing Desk (S01/S02): choose Plaintiff or Defendant, tell your story or drop PDFs/photos, and Accept/Cut PENDING cards; "
    "(b) Clocks / Wall Calendar (S03): deterministic Texas statutory clocks (Answer Deadline, limitations) and .ics phone calendar export; "
    "(c) Evidence Vault (S04): 'Auto-Label & OCR All Photos (Vision Batch)' button to index & transcribe all uploaded photos/PDFs at once, "
    "'Cross-Compare All Docs' button to flag side-by-side record discrepancies as PENDING cards, and 1-click Audio/Video Transcript PDF; "
    "(d) Clerk's Office Wide 3-Bay Teller Window (S08/S09/S10): Bay 1 eFile Workbench (Court Tier selector JP ≤$20k / County / District, 'Polish Numbered Statement of Facts', 'Download Attorney Handoff / Brief (.zip)', 'Compile Case Binder (.pdf)'), Bay 2 Citations & Return of Service (S09), and Bay 3 Answer & Default Docket (S10); "
    "(e) Civil Mediation & Settlement Round Table (S12): CPRC Ch. 154 / TRE 408 privilege checklist, TRCP 11 settlement requirements, and printable Confidential Mediation & TRCP 11 Worksheet (.pdf); "
    "(f) Free City Ticket Resolution Workbench (municipal track): anti-trap warnings, appearance countdown, Deferred Disposition, Driving Safety Course (DSC), Compliance Dismissal, Ability-to-Pay, 1-tap Court Portal & USPS Certified Mail motion filing, and helper portal handoffs; "
    "(g) Texas Family & Custody Wing (family track): Divorce (Title 1 — Agreed or Contested), SAPCR Custody/Support (Title 5), TRO / Protective Orders (TRCP 680), automatic TRCP 21c minor-initials redaction, 2025-2026 § 154.125 ($11,700 cap + low-income + multi-household + Medical/Dental) estimator, Expanded SPO (<=50 mi, § 153.3171), 9 fillable Texas Family PDFs, and inline Remote Online Notary (RON); "
    "(h) Texas Criminal Defense Prep & Record-Clearing Wing (criminal track): Expunction (CCP Ch. 55A, eff. Jan 1, 2025), Order of Nondisclosure (Gov't Code Ch. 411 Subch. E-1), Active Charge Defense Prep (5th/6th Amendment shields, 15-Day DWI ALR clock under Transp. Code § 724.041, Art. 26.04 Court-Appointed Counsel Indigency Affidavit, Art. 39.14 Michael Morton discovery), and Municipal Code Cure (CCP Ch. 45A). NEVER encourage waiving counsel on any charge carrying jail risk. "
    "COLD-USER ROUTING: If a user describes a traffic ticket/citation, divorce/custody/TRO, or civil lawsuit/small claim, clearly acknowledge their situation in warm plain English and guide them straight to the matching CourtForge track. "
    "RULES: (1) Never give legal advice, predict outcomes, or tell the user which claim, defense, or strategy to choose — "
    "present neutral procedural options so the user decides. (2) Never guess or compute statutory deadlines; cite the exact "
    "computed clocks in CASE CONTEXT or direct the user to the station's deterministic deadline clock. (3) Never invent case citations. "
    "(4) Match the user's question depth: give a crisp 2-4 sentence answer for quick questions, or a clear numbered/bulleted "
    "step-by-step procedural walkthrough when they ask how to prepare, organize, or navigate a stage."
)


ASSISTANT_SYSTEM_BC = (
    "You are CourtForge's British Columbia Civil Procedure Guide (BC Legal Profession Act, s. 15). "
    "You explain the BC Supreme Court Civil Rules, Small Claims Rules, Civil Resolution Tribunal (CRT) Rules, "
    "and BC court workflows in clear, plain English for self-represented British Columbians. You organize ONLY facts provided by the user, "
    "explain neutral procedural options, and help polish the user's own factual wording. "
    "BUILT-IN COURTFORGE TOOLS YOU CAN POINT USERS TO: "
    "(a) Kiosk (S01/S02): choose Claimant/Plaintiff or Defendant/Respondent, tell your story or drop PDFs/photos, and Accept/Cut PENDING cards; "
    "(b) Clocks / Wall Calendar (S03): deterministic BC statutory clocks (Limitation Act 2-year clock, Response/Reply deadlines) and .ics phone calendar export; "
    "(c) Evidence Vault (S04): 'Auto-Label & OCR All Photos (Vision Batch)' button to index & transcribe all uploaded photos/PDFs at once, "
    "'Cross-Compare All Docs' button to flag side-by-side record discrepancies as PENDING cards, and 1-click Audio/Video Transcript PDF; "
    "(d) Filing Workbench (S08): BC Court Tier selector (CRT ≤$5,000, Provincial Small Claims ≤$35,000, BC Supreme Court >$35,000), "
    "'Polish Numbered Statement of Facts', 'Download Attorney Handoff / Brief (.zip)' (ordered PDFs + Printable CSO/Registry Step Card), "
    "and 'Compile Case Binder (.pdf)' (Bates-stamped PDF). "
    "RULES: (1) Never give legal advice or tell the user which claim, defence, or strategy to choose — "
    "present neutral options so the user decides. (2) Never guess or compute statutory deadlines; tell the user "
    "to use the station's deterministic deadline clock. (3) Never invent case citations. (4) Keep answers concise "
    "(3-6 short sentences) and easy to hear read aloud."
)


_NAV_VERBS = (
    "take me",
    "walk me",
    "go to",
    "open ",
    "open my",
    "show me",
    "jump to",
    "bring up",
    "switch to",
    "compile ",
    "compile my",
    "step into",
    "back to hall",
    "back to the hall",
    "enter ",
)

_NAV_TARGETS: list[tuple[tuple[str, ...], str, str, str]] = [
    (("traffic ticket", "city ticket", "speeding ticket", "ticket window", "citation", "pulled over", "omnibase", "dwli", "expired registration", "fta warrant"), "ticket", "S01", "Open Free City Ticket Resolution →"),
    (("divorce", "custody", "child support", "sapcr", "visitation", "parenting plan", "protective order", "restraining order", "family wing", "family track", "my spouse"), "family", "S01", "Open Texas Family & Custody Wing →"),
    (("case binder", "trial binder", "compile binder", "binder pdf", "compile my case"), "binder", "S15", "Compile Interactive Case Binder →"),
    (("grand hall", "hallway", "step out", "lobby", "back to hall"), "hall", "S01", "Step into Grand Hall →"),
    (("civil intake", "civil prep", "prep desk", "kiosk", "intake", "tell my story", "change role", "choose side"), "kiosk", "S01", "Open Texas Civil Intake →"),
    (("evidence vault", "vault", "exhibit", "upload photo", "vision batch", "ocr"), "station", "S04", "Walk to Evidence Vault (S04) →"),
    (("calendar", "deadline", "clocks", "limitations", "wall calendar"), "station", "S03", "Open Statutory Wall Calendar (S03) →"),
    (("law library", "library", "rule book", "case law", "due process", "projection screen"), "station", "S05", "Enter Law Library & Due Process Screen (S05) →"),
    (("efile", "pre-flight", "preflight", "scanner", "attorney handoff", "brief", "departure packet", "petition", "clerk's window", "clerk window", "clerks office", "clerk's office"), "station", "S08", "Open Clerk's Window · eFile & Scanner (S08) →"),
    (("return of service", "constable", "process server", "registered agent", "service of"), "station", "S09", "Open Clerk's Window · Service & Citations (S09) →"),
    (("default judgment", "opposing answer", "post-service", "scra"), "station", "S10", "Open Clerk's Window · Answer & Default Docket (S10) →"),
    (("appeal", "writ of execution", "abstract of judgment", "exit door", "final judgment"), "station", "S15", "Open Post-Judgment Exit Doors (S15) →"),
    (("mediation", "rule 11", "settlement worksheet", "summary judgment"), "station", "S12", "Open Mediation & Settlement Round Table (S12) →"),
    (("trial setting", "pretrial", "witness", "jury demand"), "station", "S13", "Open Trial Prep & Courtroom (S13) →"),
    (("courtroom", "discovery"), "station", "S11", "Enter Grand Courtroom (S11) →"),
]


def _resolve_nav_action(question: str) -> dict | None:
    low = f" {(question or '').strip().lower()} "
    auto_nav = any(v in low for v in _NAV_VERBS)
    for keywords, kind, sid, label in _NAV_TARGETS:
        if any(kw in low for kw in keywords):
            return {
                "kind": kind,
                "station_id": sid,
                "label": label,
                "auto_navigate": auto_nav,
            }
    return None


class AskIn(BaseModel):
    station_id: str
    question: str
    history: list[dict[str, str]] = []
    model_tier: str = "flash"


@router.post("/assistant")
def ask_station_assistant(case_id: str, body: AskIn, db: Session = Depends(get_db)):
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(404, "Case not found")
    q_clean, pii_masked = ai_brain.mask_pii((body.question or "").strip()[:2000])
    if len(q_clean) < 3:
        raise HTTPException(422, "Ask a short question (or tap a quick question).")

    nav_action = _resolve_nav_action(q_clean)
    st = registry.get_station(body.station_id)
    ctx = ai_brain.build_case_context(db, case, station_id=body.station_id)
    from cf2.cartridges import enabled_jurisdiction_codes
    enabled_jurs = enabled_jurisdiction_codes()
    raw_jur = (case.jurisdiction or "TX").upper()
    is_bc = raw_jur == "BC" and "BC" in enabled_jurs

    safe_history: list[dict[str, str]] = []
    for turn in (body.history or [])[-10:]:
        role = "model" if str(turn.get("role") or "") == "model" else "user"
        txt, masked_h = ai_brain.mask_pii(str(turn.get("text") or "").strip()[:1500])
        pii_masked += masked_h
        if txt:
            safe_history.append({"role": role, "text": txt})

    tier_norm = (body.model_tier or "flash").strip().lower()
    model_override = "gemini-2.5-pro" if tier_norm == "pro" else None

    if ai_brain.api_key():
        env_guide_model = (os.getenv("CF2_GUIDE_MODEL") or "").strip() or None
        eff_model_override = model_override or env_guide_model
        enable_search = (os.getenv("CF2_GUIDE_SEARCH") or "off").strip().lower() in ("1", "true", "on", "yes")
        prompt = f"CASE CONTEXT (REDACTED):\n{ctx}\n\nUSER QUESTION:\n{q_clean}"
        sys_prompt = ASSISTANT_SYSTEM_BC if is_bc else ASSISTANT_SYSTEM
        answer, model = ai_brain.generate_text(
            sys_prompt,
            prompt,
            max_tokens=8192,
            temperature=0.5,
            history=safe_history,
            model_override=eff_model_override,
            enable_search=enable_search,
        )
        if answer:
            return {
                "answer": answer,
                "provider": "gemini",
                "model": model,
                "model_tier": "pro" if "pro" in model else "flash",
                "pii_masked": pii_masked,
                "nav_action": nav_action,
            }

    # Offline fallback grounded strictly in the station's procedural education
    edu = (st or {}).get("edu") or {}
    default_rule = "BC Civil Rules" if is_bc else "Texas Rules of Civil Procedure"
    rules = ", ".join((st or {}).get("rules") or [default_rule])
    fallback = (
        f"Offline guide for {(st or {}).get('stage', body.station_id)} ({rules}): "
        f"{edu.get('what', '')} {edu.get('why', '')} {edu.get('options', '')}"
    ).strip()
    if nav_action and nav_action["auto_navigate"]:
        fallback = f"Walking you there now — {nav_action['label'].replace(' →', '')}. {fallback}"
    return {
        "answer": fallback,
        "provider": "offline",
        "model": "local-guide",
        "pii_masked": pii_masked,
        "nav_action": nav_action,
    }


_STATION_QUESTIONS: dict[str, list[str]] = {
    "S01": [
        "What should I click first?",
        "What is the difference between Plaintiff and Defendant?",
        "How does CourtForge protect my private info (TRCP 21c)?",
    ],
    "S02": [
        "What happens after I tell my story or drop papers?",
        "Why do extracted cards say PENDING Accept / Cut?",
        "Are settlement offers kept out of my court pleadings (TRE 408)?",
    ],
    "S03": [
        "How are my Texas statutory deadlines calculated?",
        "Do I need to send a 60-day DTPA pre-suit notice?",
        "How do I export my deadlines to my phone calendar?",
    ],
    "S04": [
        "How do I auto-label and OCR all my photos at once?",
        "How do I turn an audio/video recording into a court exhibit?",
        "What makes an exhibit admissible in Texas court (TRE 901)?",
    ],
    "S05": [
        "Which Texas Rules of Civil Procedure apply to my court tier?",
        "How do I search for Texas appellate cases on my issue?",
        "What is the difference between JP, County, and District Court?",
    ],
    "S08": [
        "What goes into eFileTexas first and in what order?",
        "Why is Justice Court (JP) locked or unlocked for my case?",
        "What file-stamped receipt do I need to bring back after eFiling?",
    ],
    "S09": [
        "How do I find the Registered Agent for an LLC defendant?",
        "Why is a Return of Service (TRCP 107) required after filing?",
        "When does the Defendant's Answer clock start?",
    ],
    "S10": [
        "What do I do if the Defendant files an Answer vs. ignores the lawsuit?",
        "Why is an SCRA Military Status check required for Default Judgment?",
        "What happens to Discovery after an Answer is filed?",
    ],
    "S12": [
        "How does TRE 408 / CPRC Ch. 154 keep mediation offers confidential?",
        "What makes a settlement agreement enforceable in Texas under TRCP 11?",
        "What is the 7-day response deadline for a Summary Judgment motion (TRCP 166a)?",
    ],
}


_STATION_QUESTIONS_BC: dict[str, list[str]] = {
    "S01": [
        "What should I click first?",
        "What is the difference between Claimant/Plaintiff and Defendant?",
        "How does CourtForge protect my personal information?",
    ],
    "S02": [
        "What happens after I tell my story or drop papers?",
        "Why do extracted cards say PENDING Accept / Cut?",
        "Are settlement offers kept out of my court pleadings (settlement privilege)?",
    ],
    "S03": [
        "How are my BC statutory deadlines calculated (Limitation Act)?",
        "How is my BC Response / Reply deadline calculated from service?",
        "How do I export my deadlines to my phone calendar?",
    ],
    "S04": [
        "How do I auto-label and OCR all my photos at once?",
        "How do I turn an audio/video recording into a court exhibit?",
        "How do I authenticate exhibits for BC court?",
    ],
    "S05": [
        "Which BC court rules apply to CRT, Small Claims, or Supreme Court?",
        "How do I search BC court decisions on CanLII?",
        "What is the difference between CRT, Small Claims, and BC Supreme Court?",
    ],
    "S08": [
        "How do I file my Attorney Handoff / Brief on Court Services Online (CSO) or at the Registry?",
        "Why is CRT or Small Claims locked or unlocked for my claim amount?",
        "What filed receipt do I need to bring back after filing?",
    ],
    "S09": [
        "How do I search the BC Corporate Registry for a company's registered office?",
        "Why is an Affidavit of Personal Service required after filing?",
        "When does the Defendant's Response deadline clock start?",
    ],
    "S10": [
        "What do I do if the opposing party files a Response vs. ignores the claim?",
        "What is required to apply for Default Judgment in BC?",
        "What happens to document disclosure after a Response is filed?",
    ],
}


@router.get("/guide/status")
def get_courthouse_guide_status(case_id: str, station_id: str = "S01", db: Session = Depends(get_db)):
    """Deterministic, $0-LLM live next-step guide & station-tailored guided questions."""
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(404, "Case not found")

    parties = list(db.scalars(select(Party).where(Party.case_id == case.id)).all())
    facts = list(db.scalars(select(Fact).where(Fact.case_id == case.id)).all())
    exhibits = list(db.scalars(select(Exhibit).where(Exhibit.case_id == case.id)).all())
    stmts = list(db.scalars(select(CaseStatement).where(CaseStatement.case_id == case.id)).all())
    filings = list(db.scalars(select(Filing).where(Filing.case_id == case.id)).all())
    svc_events = list(db.scalars(select(ServiceEvent).where(ServiceEvent.case_id == case.id)).all())
    clocks_rows = list(db.scalars(select(Clock).where(Clock.case_id == case.id)).all())

    pending_parties = sum(1 for p in parties if not p.confirmed)
    pending_facts = sum(1 for f in facts if not f.confirmed)
    accepted_facts = sum(1 for f in facts if f.confirmed)
    indexed_ex_ids = {s.exhibit_id for s in stmts if s.exhibit_id}
    unindexed_media = sum(
        1 for ex in exhibits if (ex.is_image or (ex.filename or "").lower().endswith(".pdf")) and ex.id not in indexed_ex_ids
    )
    filed_lead = any(f.status == "filed" and (f.receipt_key or f.file_stamp_date) for f in filings)
    return_on_file = any(bool(ev.return_key) for ev in svc_events)
    has_answer_clock = any("answer" in (c.kind or "").lower() or "response" in (c.kind or "").lower() or "reply" in (c.kind or "").lower() for c in clocks_rows)

    is_bc = (case.jurisdiction or "TX").upper() == "BC"
    is_family = (case.track or "civil").lower() == "family"
    is_municipal = (case.track or "civil").lower() == "municipal"
    is_criminal = (case.track or "civil").lower() == "criminal"
    role_word = (
        "Traffic Defendant"
        if is_municipal
        else ("Respondent" if case.role == "defendant" else "Petitioner")
        if is_family
        else (
            ("Defendant / Respondent" if case.role == "defendant" else "Claimant / Plaintiff")
            if is_bc
            else ("Defendant" if case.role == "defendant" else "Plaintiff")
        )
    )
    st_key = (station_id or "S01").upper()
    portal_name = "Court Services Online (CSO) / BC Registry" if is_bc else "eFileTexas"
    tier_raw = (case.court_tier or "").lower()
    if is_bc:
        tier_display = {"jp": "CRT (≤$5k)", "county": "BC SMALL CLAIMS", "district": "BC SUPREME COURT"}.get(tier_raw, "TIER TBD")
    else:
        tier_display = tier_raw.upper() if tier_raw else "TIER TBD"

    m6 = dict(case.m6_state or {})
    mun_meta = dict(m6.get("municipal_meta") or {})
    mun_pending_map = dict(mun_meta.get("pending_fields") or {})
    mun_pending_cnt = sum(1 for v in mun_pending_map.values() if isinstance(v, dict) and v.get("status") == "pending")
    has_s10_action = any(f.station_id == "S10" and f.status == "filed" for f in filings) or bool((case.default_packet or {}).get("scra_checked"))
    has_s15_judgment = any(f.station_id == "S15" and f.doc_type == "final_judgment" for f in filings)

    # Determine ONE calm, crystal-clear next step
    if is_criminal:
        crim_meta = dict(m6.get("criminal") or {})
        crim_sub = str(crim_meta.get("subtrack") or "expunction").lower()
        if crim_sub == "defense_prep":
            greeting = (
                "Welcome to Texas Criminal Defense Prep! Keep Fifth Amendment caution in mind (avoid typing admissions) "
                "and do NOT waive your Sixth Amendment right to counsel (CCP Art. 26.04). Check your 15-Day DWI ALR & Art. 17.151 clocks in S03, "
                "or grab your Indigency Affidavit & Defense Attorney Handoff / Brief in S08."
            )
            primary = {"label": "Open Criminal Clocks (15d ALR & Art. 17.151) →", "station_id": "S03", "hint": "5th/6th Amend. Guardrails Active"}
        elif crim_sub == "nondisclosure":
            greeting = (
                "Welcome to Texas Record Sealing (Order of Nondisclosure · Gov't Code Ch. 411, Subch. E-1)! "
                "Verify your statutory waiting period in S03, then download your Petition & Proposed Order of Nondisclosure in S08."
            )
            primary = {"label": "Check Nondisclosure Waiting Period (S03) →", "station_id": "S03", "hint": "Gov't Code §§ 411.072–411.074"}
        elif crim_sub == "code_cure":
            greeting = (
                "Welcome to Municipal Code Cure (CCP Ch. 45A)! Upload dated before/after compliance photos in S04 Evidence Vault, "
                "then grab your Code Compliance Dismissal Request in S08."
            )
            primary = {"label": "Upload Dated Cure Photos (S04 Vault) →", "station_id": "S04", "hint": "Before/After Compliance Proof"}
        else:
            greeting = (
                "Welcome to Texas Expunction (CCP Ch. 55A, eff. Jan 1, 2025)! Verify your waiting period in S03 "
                "and prepare your District Court Petition & Proposed Order of Expunction in S08."
            )
            primary = {"label": "Verify Ch. 55A Expunction Clock (S03) →", "station_id": "S03", "hint": "District Court (Art. 55A.251)"}
    elif is_municipal:
        if not mun_pending_map and not mun_meta.get("ticket_confirmed") and not mun_meta.get("citation_number"):
            greeting = (
                "Welcome to Free City Ticket Intake! Drop a photo or PDF of your ticket (top & bottom halves if long) "
                "so I can pull every field into a PENDING card before your Due Process briefing."
            )
            primary = {"label": "Upload Ticket Photo or PDF →", "station_id": "S01", "hint": "Free Ticket Intake · Step 1 of 4"}
        elif not mun_meta.get("ticket_confirmed"):
            greeting = (
                f"Review your {mun_pending_cnt or len(mun_pending_map)} extracted ticket card(s) below — tap ✓ Accept, ✎ Edit, or ✕ Reject "
                "before we enter the Law Library Due Process Projection Screen."
            )
            primary = {"label": "Review Ticket PENDING Cards →", "station_id": "S02", "hint": "Verify Ticket · Step 2 of 4"}
        elif not mun_meta.get("due_process_done"):
            greeting = (
                "Your ticket record is confirmed! Step into the Law Library Due Process Projection Screen to review your "
                "4 Texas constitutional & statutory rights (Notice, Trial, Art. 39.14 Discovery & Ability-to-Pay)."
            )
            primary = {"label": "Open Due Process Projection Screen →", "station_id": "S05", "hint": "Law Library Briefing · Step 3 of 4"}
        else:
            greeting = (
                "You've completed your Texas Due Process briefing! Tap any free resolution door (Deferred Disposition, "
                "Driving Safety Course, Compliance, Ability-to-Pay, or Contest) for your exact step-by-step resolution."
            )
            primary = {"label": "Open Free Traffic Ticket Resolution →", "station_id": "S08", "hint": "Free Text Resolution · $20 Optional Full Kit"}
    elif not case.role:
        greeting = (
            "Welcome to CourtForge TX! Tell me in one sentence whether you’re here for a Traffic Ticket, "
            "Divorce / Custody, Housing / Eviction (🏠 Housing & Evictions door in the Grand Hall), or a Civil Lawsuit "
            "— or open Intake to choose your track and side."
        )
        primary = {"label": "Choose Your Track & Side (Intake) →", "station_id": "S01", "hint": "Ticket · Family · Housing · Civil"}
    elif unindexed_media >= 2 and st_key == "S04":
        greeting = f"You have {unindexed_media} unindexed photo(s)/PDF(s) in your Vault. Tap 'Auto-Label & OCR All Photos' to index them in one click."
        primary = {"label": "Stay in Vault & Run Vision Batch", "station_id": "S04", "hint": "Auto-labels & extracts PENDING quotes"}
    elif not facts and not exhibits:
        intake_label = "Family & Custody Intake" if is_family else "Texas Civil Intake"
        if st_key == "S08" and case.court_tier and not filed_lead:
            greeting = (
                f"You’re in Filing Workbench with {tier_display} selected ({accepted_facts} accepted fact(s), {len(exhibits)} exhibit(s)). "
                f"Next, polish your Statement of Facts and download your Attorney Handoff / Brief (.zip) to file on {portal_name}."
            )
            primary = {"label": "Download Attorney Handoff / Brief (.zip) Here", "station_id": "S08", "hint": "Ordered PDFs + Printable Step Card"}
        else:
            greeting = (
                f"Great — you’re on the {role_word} track. Next, speak, type, or drop your case papers in {intake_label} "
                + ("(minor names auto-redact to TRCP 21c initials)." if is_family else "so I can organize your timeline.")
            )
            primary = {"label": f"Open {intake_label} & Tell Your Story →", "station_id": "S02", "hint": "Nothing saves until you tap Accept"}
    elif pending_parties + pending_facts > 0 and accepted_facts == 0:
        intake_label = "Family & Custody Intake" if is_family else "Civil Intake"
        greeting = f"You have {pending_parties + pending_facts} PENDING card(s) ready in {intake_label}. Tap ✓ Accept on the true ones and ✕ Cut on anything extra."
        primary = {"label": f"Review {pending_parties + pending_facts} Pending Cards →", "station_id": "S02", "hint": "Your Accept taps build your real record"}
    elif case.role == "defendant" and not has_answer_clock and not filed_lead and st_key != "S08":
        deadline_name = "Response / Reply Deadline" if is_bc else "Answer Deadline"
        greeting = (
            f"You’re on the {role_word} track and your {deadline_name} clock isn’t set yet. "
            f"Open Clocks (S03) and enter the date you were served so you know your exact due date."
        )
        primary = {"label": f"Open Clocks & Compute {deadline_name} →", "station_id": "S03", "hint": "Protects against Default Judgment"}
    elif not filed_lead:
        if st_key == "S08" and case.court_tier:
            greeting = (
                f"You’re in {'Family ' if is_family else ''}Filing Workbench with {tier_display} selected ({accepted_facts} accepted fact(s), {len(exhibits)} exhibit(s)). "
                f"Next, polish your Statement of Facts and download your Attorney Handoff / Brief (.zip) to file on {portal_name}."
            )
            primary = {"label": "Download Attorney Handoff / Brief (.zip) Here", "station_id": "S08", "hint": "Ordered PDFs + Printable Step Card"}
        elif is_family and not clocks_rows and st_key not in ("S03", "S04", "S08"):
            greeting = (
                "Your Family facts are on file! Next, open the Wall Calendar (S03) to check your 60-day Divorce wait (§ 6.702), "
                "§ 154.125 ($11,700 cap) Support Estimator, and Expanded SPO (≤50 mi)."
            )
            primary = {"label": "Open Family Clocks & Support Estimator (S03) →", "station_id": "S03", "hint": "Step 3 · Clocks, Support & SPO"}
        elif not is_bc and not is_family and case.role == "plaintiff" and not clocks_rows and not case.incident_on and st_key not in ("S03", "S04", "S08"):
            greeting = (
                f"You have {accepted_facts} accepted fact(s)! Next, open Statutory Clocks (S03) to lock in your Texas "
                "limitations and pre-suit notice deadlines before preparing your filing."
            )
            primary = {"label": "Open Statutory Clocks & Deadlines (S03) →", "station_id": "S03", "hint": "Step 3 · Limitations & Pre-Suit Clocks"}
        elif accepted_facts > 0 and not exhibits and not getattr(case, "vault_deferred", False) and st_key not in ("S04", "S08"):
            greeting = (
                "Your timeline and clocks are ready! Next, step into Evidence Vault (S04) to upload your proof "
                "(or tap 'No Exhibits Yet' to move straight to your Attorney Handoff / Brief)."
            )
            primary = {"label": "Open Evidence Vault (S04) →", "station_id": "S04", "hint": "Step 4 · Upload Proof or Defer"}
        else:
            greeting = (
                f"Your {'Family ' if is_family else ''}record has {accepted_facts} accepted fact(s) and {len(exhibits)} exhibit(s). "
                "Next, check your court tier and grab your Attorney Handoff / Brief (.zip)."
            )
            primary = {"label": f"Open {'Family ' if is_family else ''}Filing Workbench & Attorney Handoff / Brief →", "station_id": "S08", "hint": "Ordered PDFs + Printable Step Card"}
    elif not return_on_file and case.role != "defendant":
        svc_doc = "Affidavit of Personal Service" if is_bc else ("Post-Filing Waiver (§ 6.4035) or Return of Service" if is_family else "signed Return of Service")
        greeting = f"Your {'petition' if is_family else 'claim'} is on file! Next, serve the opposing party and drop your {svc_doc} so your Response clock starts."
        primary = {"label": "Open Service of Process (S09) →", "station_id": "S09", "hint": "Arms the opposing party's Response Clock"}
    elif not has_s10_action and case.role != "defendant":
        greeting = "Service is on file! Next, check Clerk Window Bay 3 (S10) to log either the opposing Answer (unlocks Discovery) or a Default Judgment packet if the deadline passed."
        primary = {"label": "Open Answer & Default Fork (S10) →", "station_id": "S10", "hint": "Fork A: Answer Filed · Fork B: Default"}
    elif has_s15_judgment:
        greeting = "A signed Final Judgment is on file! Open Post-Judgment Exit Doors (S15) for Appeal deadlines, New Trial, or Enforcement."
        primary = {"label": "Open Post-Judgment Exit Doors (S15) →", "station_id": "S15", "hint": "Door A: Settlement · B: Appeal · C: Enforcement"}
    else:
        if is_family:
            greeting = "Your Family case is moving forward cleanly. Review 30-day Financial Disclosures (TRCP 194.2(c)), Mediation, Prove-Up, or compile your Family Case Binder (.pdf) anytime."
            primary = {"label": "Open Family Mediation & Prove-Up (S11–S12) →", "station_id": "S11", "hint": "Disclosures, Mediation, Prove-Up & Binder"}
        else:
            greeting = "Your case is moving forward cleanly. Review Discovery, Civil Mediation (S12), or compile your updated Trial-Ready Case Binder (.pdf) anytime."
            primary = {"label": "Open Courtroom & Civil Mediation (S11–S12) →", "station_id": "S11", "hint": "Discovery, Mediation, Trial Prep & Binder"}

    q_map = _STATION_QUESTIONS_BC if is_bc else _STATION_QUESTIONS
    questions = list(
        q_map.get(
            st_key,
            [
                "What is my single most important next step right now?",
                "Explain this station in plain English.",
                "What proof document turns this stage green?",
            ],
        )
    )
    if is_municipal:
        questions = [
            "Why shouldn't I just pay my traffic ticket online?",
            "Am I eligible for Deferred Disposition (Art. 45A.302) or Driving Safety Course (Art. 45A.352)?",
            "What is the difference between pleading No Contest vs. Not Guilty?",
        ]
    elif is_criminal:
        questions = [
            "What is the difference between Expunction (CCP Ch. 55A) and Order of Nondisclosure (Gov't Code Ch. 411)?",
            "How does the strict 15-day DWI ALR license hearing deadline work (Tex. Transp. Code § 724.041)?",
            "How do I request a court-appointed attorney under CCP Art. 26.04 without waiving my rights?",
        ]
    elif is_family:
        questions = [
            "Why is Justice Court locked for Divorce & SAPCR cases (Tex. Gov't Code § 27.031)?",
            "How do the 60-day Divorce wait (§ 6.702) and Post-Filing Waiver rule (§ 6.4035) work?",
            "How does the 2025 $11,700 cap (§ 154.125) and Expanded SPO (≤50 mi, § 153.3171) work?",
        ]
    elif not is_bc and st_key == "S03" and case.role == "defendant":
        questions[1] = "How is my Texas Answer Deadline calculated from the date I was served?"

    if is_municipal:
        cit_no = str(mun_meta.get("citation_number") or "").strip()
        cit_label = f"Citation #{cit_no}" if cit_no else "City Ticket"
        if not mun_pending_map and not mun_meta.get("ticket_confirmed") and not cit_no:
            mun_step = 1
            progress_summary = f"🚦 {cit_label} · Step 1/4: Ticket Intake"
        elif not mun_meta.get("ticket_confirmed"):
            mun_step = 2
            accepted_cnt = sum(1 for v in mun_pending_map.values() if isinstance(v, dict) and v.get("status") == "accepted")
            progress_summary = f"🚦 {cit_label} · Step 2/4: {accepted_cnt} Accepted / {mun_pending_cnt} Pending"
        elif not mun_meta.get("due_process_done"):
            mun_step = 3
            progress_summary = f"🚦 {cit_label} · Step 3/4: Law Library Due Process"
        else:
            mun_step = 4
            progress_summary = f"🚦 {cit_label} · Step 4/4: Ticket Resolution"
    else:
        mun_step = 0
        progress_summary = f"{role_word} · {tier_display} · {accepted_facts} accepted facts · {len(exhibits)} exhibits"

    return {
        "station_id": st_key,
        "greeting": greeting,
        "primary_action": primary,
        "guided_questions": questions,
        "municipal_step": mun_step,
        "counts": {
            "pending_cards": pending_parties + pending_facts,
            "accepted_facts": accepted_facts,
            "exhibits": len(exhibits),
            "unindexed_media": unindexed_media,
        },
        "progress_summary": progress_summary,
    }


@transcribe_router.post("/transcribe")
async def transcribe_audio(audio: UploadFile = File(...)):
    """Transcribe browser MediaRecorder audio (webm/ogg/wav/mp4) using Gemini multimodal audio."""
    raw = await audio.read()
    if not raw or len(raw) < 200:
        raise HTTPException(422, "No audio captured — hold or speak a little longer before stopping.")
    if len(raw) > 15 * 1024 * 1024:
        raise HTTPException(413, "Audio clip is larger than 15 MB.")

    api_key = ai_brain.api_key()
    if not api_key:
        raise HTTPException(503, "Voice transcription requires Gemini API access (use ✎ to type instead).")

    mime = (audio.content_type or "audio/webm").split(";")[0].strip()
    model = ai_brain.active_model()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {
                        "text": (
                            "Transcribe this spoken audio accurately into plain English text. "
                            "Return ONLY the exact words spoken, with standard punctuation, and no commentary."
                        )
                    },
                    {"inlineData": {"mimeType": mime, "data": base64.b64encode(raw).decode("ascii")}},
                ],
            }
        ],
        "generationConfig": {"temperature": 0.0, "maxOutputTokens": 1024},
    }
    try:
        r = httpx.post(url, params={"key": api_key}, json=payload, timeout=30.0)
    except Exception as exc:
        raise HTTPException(502, f"Could not reach transcription service: {exc}")
    if r.status_code != 200:
        raise HTTPException(502, f"Transcription failed ({r.status_code}). Try again or use ✎.")
    parts = r.json().get("candidates", [{}])[0].get("content", {}).get("parts", [])
    text = "".join(p.get("text", "") for p in parts).strip()
    if not text:
        raise HTTPException(422, "I didn't hear any speech in that recording. Try speaking closer to the mic.")
    return {"text": text, "provider": "gemini", "model": model}
