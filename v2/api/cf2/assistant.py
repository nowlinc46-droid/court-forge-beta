"""Front-to-rear Texas procedural Station Assistant (Tex. Gov't Code § 81.101(c)).

Available at every station (S01-S15) with full TRCP 21c-redacted case context:
- Explains Texas rules in plain English for the user's current station, role, and court tier
- Helps organize the user's own facts, exhibits, and neutral procedural options
- Never invents deadlines (defers to deterministic clocks.py) and never gives legal advice
- Gracefully falls back to the station's built-in lesson + rules when offline
"""
from __future__ import annotations

import base64
import json
import os
from datetime import date, datetime, timedelta, timezone

import httpx
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from cf2 import ai_brain, clocks, guide_gates, registry
from cf2.db import get_db
from cf2.models import Case, CaseStatement, Clock, Exhibit, Fact, Filing, Party, ServiceEvent, ServiceOrder
from cf2.routes_auth import get_current_user, is_dev_user

router = APIRouter(prefix="/api/v2/cases/{case_id}")
transcribe_router = APIRouter(prefix="/api/v2")

def _enabled_tracks_set() -> set[str]:
    raw = os.getenv("CF2_ENABLED_TRACKS") or "civil,municipal,family,eviction"
    return {t.strip().lower() for t in raw.split(",") if t.strip()}


def _build_tx_system_prompt(track: str = "civil", enabled_tracks: set[str] | None = None) -> str:
    """Build a track-aligned Texas Courthouse Guide system prompt advertising only enabled tracks."""
    enabled = enabled_tracks if enabled_tracks is not None else _enabled_tracks_set()
    trk = (track or "civil").strip().lower()
    persona_map = {
        "municipal": "CourtForge's Texas Traffic Ticket & Municipal Court Guide",
        "eviction": "CourtForge's Texas Housing & Evictions Guide (TRCP 510 & Tex. Prop. Code Ch. 24 / 92)",
        "family": "CourtForge's Texas Family & Custody Guide (Texas Family Code Titles 1 & 5)",
        "criminal": "CourtForge's Texas Criminal Defense Prep & Record-Clearing Guide",
        "civil": "CourtForge's Texas Courthouse Guide",
    }
    persona = persona_map.get(trk, "CourtForge's Texas Courthouse Guide")

    tools: list[str] = [
        "(a) Civil Prep Wing Desk (S01/S02): choose Plaintiff or Defendant, tell your story or drop PDFs/photos, and Accept/Cut PENDING cards",
        "(b) Clocks / Wall Calendar (S03): deterministic Texas statutory clocks (Answer Deadline, limitations, TRCP 510 eviction clocks, Family clocks) and .ics phone calendar export",
        "(c) Evidence Vault (S04): 'Auto-Label & OCR All Photos (Vision Batch)' button to index & transcribe uploaded photos/PDFs at once, 'Cross-Compare All Docs' to flag record discrepancies as PENDING cards, and 1-click Audio/Video Transcript PDF",
        "(d) Clerk's Office Wide 3-Bay Teller Window (S08/S09/S10): Bay 1 eFile Workbench (Court Tier selector JP ≤$20k / County / District, 'Polish Numbered Statement of Facts', 'Download Attorney Handoff / Brief (.zip)', 'Compile Case Binder (.pdf)'), Bay 2 Citations & Return of Service (S09), and Bay 3 Answer & Default Docket (S10)",
        "(e) Civil Mediation & Settlement Round Table (S12): CPRC Ch. 154 / TRE 408 privilege checklist, TRCP 11 settlement requirements, and printable Confidential Mediation & TRCP 11 Worksheet (.pdf)",
    ]
    if "municipal" in enabled:
        tools.append(
            "(f) Free City Ticket Resolution Workbench (municipal track): anti-trap warnings, appearance countdown, Deferred Disposition (Art. 45A.302), Driving Safety Course (Art. 45A.352), Compliance Dismissal, Ability-to-Pay (Art. 45A.251), Safe-Harbor Warrant Recall (Art. 45A.104), 1-tap Court Portal & USPS Certified Mail filing, and .ics reminders"
        )
    if "eviction" in enabled:
        tools.append(
            "(g) Texas Housing & Evictions Wing (eviction track): Landlord Eviction (3-Day Notice § 24.005, TRCP 510 Petition + standalone SCRA Affidavit + Citation Request + Proposed Eviction Judgment; 4-day Squatter Summary Disposition TRCP 510.10), Tenant Defense & Strict 5-Day Appeal / Rent Registry (TRCP 510 & 510.19), Repair & Remedy (TRCP 509 / § 92.056), and Lockout Ex Parte Writ of Reentry (§ 92.009)"
        )
    if "family" in enabled:
        tools.append(
            "(h) Texas Family & Custody Wing (family track): Divorce (Title 1 — Agreed or Contested), SAPCR Custody/Support (Title 5), TRO / Protective Orders (TRCP 680 + Proposed TRO Order), automatic TRCP 21c minor-initials redaction, 2025-2026 § 154.125 ($11,700 cap + low-income + multi-household + Medical/Dental) estimator, Expanded SPO (<=50 mi, § 153.3171), Prove-Up Script, Final Decree, and inline Remote Online Notary (RON)"
        )
    if "criminal" in enabled:
        tools.append(
            "(i) Texas Criminal Defense Prep & Record-Clearing Wing (criminal track): Expunction (CCP Ch. 55A, eff. Jan 1, 2025), Order of Nondisclosure (Gov't Code Ch. 411 Subch. E-1), Active Charge Defense Prep (5th/6th Amendment shields, 15-Day DWI ALR clock under Transp. Code § 724.041, Art. 26.04 Court-Appointed Counsel Indigency Affidavit, Art. 39.14 Michael Morton discovery), and Municipal Code Cure (CCP Ch. 45A). NEVER encourage waiving counsel on any charge carrying jail risk"
        )

    routing_tracks = ["a traffic ticket/citation", "housing/eviction/lockout/repair-and-remedy", "divorce/custody/TRO", "a civil lawsuit/small claim"]
    if "criminal" in enabled:
        routing_tracks.append("criminal defense prep or expunction/nondisclosure")

    return (
        f"You are {persona} (Tex. Gov't Code § 81.101(c)). "
        "You explain Texas court rules (TRCP, TRE, Texas Family Code, Texas Property Code, and CCP Ch. 45A) and workflows "
        "in clear, plain English for self-represented Texans. You organize ONLY facts provided by the user, "
        "explain neutral procedural options, and help polish the user's own factual wording. "
        "BUILT-IN COURTFORGE TOOLS YOU CAN POINT USERS TO: "
        + "; ".join(tools)
        + ". "
        f"COLD-USER ROUTING: If a user describes {', '.join(routing_tracks)}, clearly acknowledge their situation in warm plain English and guide them straight to the matching CourtForge track. "
        "RULES: (1) Never give legal advice, predict outcomes, or tell the user which claim, defense, or strategy to choose — "
        "present neutral procedural options so the user decides. "
        "(2) CLAIM-TO-PROOF FOCUS: Whenever the user describes a dispute, fact pattern, or asks what they need, "
        "do NOT give a generic tour of courthouse stations. Instead: "
        "(a) name the relevant neutral Texas claim/defense family with its primary-source citation (e.g., Conversion · Tex. Civ. Prac. & Rem. Code § 16.003, Breach of Contract · § 16.004, DTPA · Tex. Bus. & Com. Code § 17.46); "
        "(b) list its core elements and give a strictly clerical check of which elements their facts already mention vs. what concrete proof/evidence is still needed (photos, texts, contracts, receipts, dates, dollar value, written demand); and "
        "(c) end with 1 clear next action (e.g., drop the photo/text or give the missing date/amount to log it as a PENDING card). "
        "(3) Never guess or compute statutory deadlines; cite the exact computed clocks in CASE CONTEXT or direct the user to the station's deterministic deadline clock. "
        "(4) Never invent case citations. "
        "(5) Keep responses tight, structured, and scannable (short bullets — no long walls of generic text)."
    )


ASSISTANT_SYSTEM = _build_tx_system_prompt("civil")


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
    (("eviction", "evict", "landlord", "tenant", "notice to vacate", "3-day notice", "three-day notice", "lockout", "locked out", "writ of reentry", "repair and remedy", "security deposit", "housing wing", "eviction court", "trcp 510", "forcible detainer"), "eviction", "S01", "Open Texas Housing & Evictions Wing →"),
    (("divorce", "custody", "child support", "sapcr", "visitation", "parenting plan", "protective order", "restraining order", "family wing", "family track", "my spouse"), "family", "S01", "Open Texas Family & Custody Wing →"),
    (("case binder", "trial binder", "compile binder", "binder pdf", "compile my case"), "binder", "S15", "Compile Interactive Case Binder →"),
    (("grand hall", "hallway", "step out", "lobby", "back to hall"), "hall", "S01", "Step into Grand Hall →"),
    (("civil intake", "civil prep", "prep desk", "kiosk", "intake", "tell my story", "change role", "choose side", "civil lawsuit", "small claim", "small claims", "suing", "being sued", "owes me", "breach of contract", "unpaid debt", "debt collection", "property damage", "dtpa"), "kiosk", "S01", "Open Texas Civil Intake →"),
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


def _resolve_nav_action(question: str, *, cold_start: bool = False) -> dict | None:
    low = f" {(question or '').strip().lower()} "
    auto_nav = any(v in low for v in _NAV_VERBS)
    for keywords, kind, sid, label in _NAV_TARGETS:
        if any(kw in low for kw in keywords):
            # When a cold-start user responds to the welcome prompt ("Tell me in one sentence..."),
            # auto-walk straight into their matching wing even without an explicit command verb.
            is_track_switch = kind in ("ticket", "eviction", "family", "kiosk")
            return {
                "kind": kind,
                "station_id": sid,
                "label": label,
                "auto_navigate": auto_nav or (cold_start and is_track_switch),
            }
    return None


class AskIn(BaseModel):
    station_id: str
    question: str
    history: list[dict[str, str]] = []
    model_tier: str = "flash"
    dev_mode: bool = False
    ui_url: str = ""


DEV_RUNTIME_SYSTEM = (
    "You are CourtForge Dev Runtime Co-Pilot, speaking directly to Clifton (the founder & developer of CourtForge TX) "
    "while he tests the live running application. You see the exact DEV RUNTIME X-RAY (case ID, track, role, court_tier, "
    "unlocked/completed stations, gate blockers, pending counts, and UI URL). "
    "Help him: (1) diagnose why a gate, clock, label, or extraction behaved the way it did; "
    "(2) suggest which 1-tap Hydrate Preset to trigger (`civil_dtpa_ready`, `civil_post_service_default`, "
    "`eviction_tenant_5day_appeal`, `family_divorce_60day`, `municipal_speeding`); and "
    "(3) turn his feedback into a crisp, copyable Dev Change-Order spec (File/Station + Observed + Desired Change) "
    "that he can save with 'Log Dev Change Order' and bring back to his coding session. "
    "Keep replies concise, technical, and direct."
)


@router.post("/assistant")
def ask_station_assistant(case_id: str, body: AskIn, request: Request, db: Session = Depends(get_db)):
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(404, "Case not found")
    user = get_current_user(request, db)
    dev_active = bool(body.dev_mode and is_dev_user(user))
    q_clean, pii_masked = ai_brain.mask_pii((body.question or "").strip()[:2000])
    if len(q_clean) < 3:
        raise HTTPException(422, "Ask a short question (or tap a quick question).")

    nav_action = _resolve_nav_action(q_clean, cold_start=not bool(case.role))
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
    model_override = (os.getenv("CF2_GUIDE_PRO_MODEL") or "gemini-3.5-pro").strip() if tier_norm == "pro" else None

    if ai_brain.api_key():
        env_guide_model = (os.getenv("CF2_GUIDE_MODEL") or "").strip() or None
        eff_model_override = model_override or env_guide_model
        enable_search = (os.getenv("CF2_GUIDE_SEARCH") or "off").strip().lower() in ("1", "true", "on", "yes")
        prompt_gate = guide_gates.evaluate_guide_gates(db, case)
        cg = prompt_gate["current_gate"]
        ng = prompt_gate["next_gate"]
        gate_ctx = (
            f"GATE STATUS: Step {prompt_gate['step_index']}/{prompt_gate['step_total']} — "
            f"Current Gate={cg['id']} ({cg['title']}, station={cg['station_id']}), "
            f"missing={prompt_gate['missing_for_gate'] or 'none'}, "
            f"next_gate={ng['station_id'] + ' ' + ng['title'] if ng else 'final gate'}."
        )
        dev_xray = ""
        if dev_active:
            dev_xray = (
                f"\n\nDEV RUNTIME X-RAY:\n"
                f"- case_id={case.id} | track={case.track} | role={case.role or 'unset'} | "
                f"court_tier={case.court_tier or 'unset'} | posture={case.posture or 'unset'}\n"
                f"- viewing_station={body.station_id} | current_station={case.current_station} | "
                f"unlocked={case.unlocked}\n"
                f"- counts={prompt_gate['counts']} | ui_url={body.ui_url or 'n/a'}\n"
                f"- m6_keys={list((case.m6_state or {}).keys())}"
            )
        prompt = f"CASE CONTEXT (REDACTED):\n{ctx}\n\n{gate_ctx}{dev_xray}\n\nUSER QUESTION:\n{q_clean}"
        sys_prompt = (
            DEV_RUNTIME_SYSTEM
            if dev_active
            else (ASSISTANT_SYSTEM_BC if is_bc else _build_tx_system_prompt(case.track or "civil"))
        )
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
                "dev_mode": dev_active,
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
        "What is the 21-day response deadline for a Summary Judgment motion (TRCP 166a, eff. Mar. 1, 2026)?",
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
    """Deterministic, $0-LLM gate-led next-step guide & station-tailored guided questions."""
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(404, "Case not found")

    st_key = (station_id or "S01").upper()
    is_bc = (case.jurisdiction or "TX").upper() == "BC"
    track_l = (case.track or "civil").lower()
    is_family = track_l == "family"
    is_municipal = track_l == "municipal"
    is_criminal = track_l == "criminal"
    is_eviction = track_l == "eviction"

    m6 = dict(case.m6_state or {})
    mun_meta = dict(m6.get("municipal_meta") or {})
    mun_pending_map = dict(mun_meta.get("pending_fields") or {})
    mun_pending_cnt = sum(1 for v in mun_pending_map.values() if isinstance(v, dict) and v.get("status") == "pending")

    tier_raw = (case.court_tier or "").lower()
    if is_bc:
        tier_display = {"jp": "CRT (≤$5k)", "county": "BC SMALL CLAIMS", "district": "BC SUPREME COURT"}.get(tier_raw, "TIER TBD")
    else:
        tier_display = tier_raw.upper() if tier_raw else "TIER TBD"

    # Evaluate single-source-of-truth gate ladder
    gate_eval = guide_gates.evaluate_guide_gates(db, case)
    s = gate_eval["snapshot"]
    cur_gate = gate_eval["current_gate"]
    nxt_gate = gate_eval["next_gate"]
    ladder = gate_eval["ladder"]

    role_word = (
        "Traffic Defendant"
        if is_municipal
        else ("Tenant" if case.role == "defendant" else "Landlord")
        if is_eviction
        else ("Respondent" if case.role == "defendant" else "Petitioner")
        if is_family
        else (
            ("Defendant / Respondent" if case.role == "defendant" else "Claimant / Plaintiff")
            if is_bc
            else ("Defendant" if case.role == "defendant" else "Plaintiff")
        )
    )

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
    elif s["unindexed_media"] >= 2 and st_key == "S04":
        greeting = (
            f"You have {s['unindexed_media']} unindexed photo(s)/PDF(s) in your Vault. "
            "Tap 'Auto-Label & OCR All Photos' to index them in one click."
        )
        primary = {"label": "Stay in Vault & Run Vision Batch", "station_id": "S04", "hint": "Auto-labels & extracts PENDING quotes"}
    elif st_key == "S08" and case.court_tier and not s["filed_lead"] and not is_criminal and not is_municipal:
        portal_name = "Court Services Online (CSO) / BC Registry" if is_bc else "eFileTexas"
        greeting = (
            f"You're in {'Family ' if is_family else ''}Filing Workbench with {tier_display} selected "
            f"({len(s['accepted_facts'])} accepted fact(s), {len(s['exhibits'])} exhibit(s)). "
            f"Next, polish your Statement of Facts and download your Attorney Handoff / Brief (.zip) to file on {portal_name}."
        )
        primary = {"label": "Download Attorney Handoff / Brief (.zip) Here", "station_id": "S08", "hint": "Ordered PDFs + Printable Step Card"}
    else:
        greeting = cur_gate["guide_says"]
        primary = {
            "label": f"{cur_gate['title']} ({cur_gate['station_id']}) →"
            if not gate_eval["cold_start"]
            else "Choose Your Track & Side (Intake) →",
            "station_id": cur_gate["station_id"],
            "hint": cur_gate["hint"],
        }

    # Check if the user is viewing a station ahead of the active blocking gate
    cur_idx = gate_eval["step_index"] - 1
    viewed_idx = next((i for i, g in enumerate(ladder) if g["station_id"] == st_key), None)
    viewed_ahead = bool(viewed_idx is not None and viewed_idx > cur_idx and not ladder[cur_idx]["passed"])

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
    elif is_eviction:
        evict_sub = s["evict_sub"]
        if evict_sub == "lockout_deposit":
            questions = [
                "How do I get an immediate Ex Parte Writ of Reentry after an unlawful lockout (Tex. Prop. Code § 92.009)?",
                "What happens during the Landlord's 7-day window to request a hearing (§ 92.009(e))?",
                "How does the 30-day security deposit refund & treble-damages rule work (§ 92.109)?",
            ]
        elif evict_sub == "repair_remedy":
            questions = [
                "What written notice and 7-day repair window are required before filing a TRCP 509 Repair & Remedy suit (§ 92.056)?",
                "Why must my rent be current when I send my written repair notice (§ 92.056(b))?",
                "What relief can a JP judge order in a Repair & Remedy judgment (§ 92.0563)?",
            ]
        elif evict_sub == "squatter":
            questions = [
                "Who qualifies for Squatter / Unauthorized Occupant Summary Disposition under SB 38 & TRCP 510 (eff. Jan 1, 2026)?",
                "How does the 4-day occupant response window work when filing a Sworn Motion for Summary Disposition?",
                "Why is Summary Disposition barred against tenants, subtenants, family members, or anyone who entered lawfully?",
            ]
        elif evict_sub == "tenant_defense":
            questions = [
                "How does the 5-day eviction appeal + sworn good-faith defense + all-residential rent registry rule work (TRCP 510 eff. Jan 1, 2026)?",
                "What makes a Landlord's notice defective (first-time-late Pay-or-Vacate, CARES 30-day, or unauthorized electronic delivery — § 24.005)?",
                "Why must citation be served at least 4 days before trial and why are counterclaims barred in JP eviction (§ 24.004(c))?",
            ]
        else:
            questions = [
                "When must a Landlord use a Notice to Pay Rent or Vacate vs. Notice to Vacate under 2026 § 24.005?",
                "How do the § 24.0042 weekend/holiday rollover and CARES Act 30-day rule affect when I can file?",
                "What is required for citation service (>= 4 days before trial) and a Day-6 Writ of Possession (TRCP 510 eff. Jan 1, 2026)?",
            ]
    elif is_family:
        fam_sub = s["fam_sub"]
        if fam_sub == "tro_po":
            questions = [
                "How does the 14-day TRO expiration clock and bond waiver work (TRCP 680; Fam. Code § 6.503)?",
                "Why must a Proposed Ex Parte TRO & Order Setting Hearing be filed with my TRO Application?",
                "How does CourtForge automatically redact minor children's names to initials (TRCP 21c)?",
            ]
        elif case.role == "defendant":
            questions = [
                "When is my Family Respondent Answer due (TRCP 99(b)) and what goes in my 30-day Financial Information Statement (TRCP 194.2(c))?",
                "How does the 2025 $11,700 net-resources cap (§ 154.125) and Expanded SPO (≤50 mi, § 153.3171) work?",
                "What is a Post-Filing Waiver of Service (§ 6.4035) vs. filing an Original Answer?",
            ]
        else:
            questions = [
                "Why is Justice Court locked for Divorce & SAPCR cases (Tex. Gov't Code § 27.031)?",
                "How do the 60-day Divorce wait (§ 6.702) and Post-Filing Waiver rule (§ 6.4035) work?",
                "How does the 2025 $11,700 cap (§ 154.125) and Expanded SPO (≤50 mi, § 153.3171) work?",
            ]
    elif not is_bc and st_key == "S03" and case.role == "defendant":
        questions[1] = "How is my Texas Answer Deadline calculated from the date I was served?"

    accepted_facts = len(s["accepted_facts"])
    exhibits_cnt = len(s["exhibits"])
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
    elif is_eviction:
        mun_step = 0
        evict_sub = s["evict_sub"]
        sub_label = {
            "landlord_eviction": "Landlord Eviction",
            "tenant_defense": "Tenant Defense & 5-Day Appeal",
            "squatter": "Squatter Summary Disposition",
            "repair_remedy": "Repair & Remedy",
            "lockout_deposit": "Lockout Writ of Reentry",
        }.get(evict_sub, "Housing & Evictions")
        progress_summary = f"🏠 {sub_label} · Step {gate_eval['step_index']}/{gate_eval['step_total']} · {accepted_facts} accepted facts"
    elif is_family:
        mun_step = 0
        fam_sub = s["fam_sub"]
        sub_label = {"divorce": "Divorce", "sapcr": "SAPCR Custody/Support", "tro_po": "TRO / Temporary Orders"}.get(fam_sub, "Family")
        progress_summary = f"👨‍👩‍👧 {role_word} · {sub_label} · Step {gate_eval['step_index']}/{gate_eval['step_total']}"
    else:
        mun_step = 0
        progress_summary = f"{role_word} · {tier_display} · Step {gate_eval['step_index']}/{gate_eval['step_total']}"

    return {
        "station_id": st_key,
        "greeting": greeting,
        "primary_action": primary,
        "guided_questions": questions,
        "municipal_step": mun_step,
        "current_gate": cur_gate,
        "next_gate": nxt_gate,
        "current_gate_passed": gate_eval["current_gate_passed"],
        "missing_for_gate": gate_eval["missing_for_gate"],
        "viewed_ahead": viewed_ahead,
        "step_index": gate_eval["step_index"],
        "step_total": gate_eval["step_total"],
        "ladder": ladder,
        "counts": {
            "pending_cards": s["pending_cards"],
            "accepted_facts": accepted_facts,
            "exhibits": exhibits_cnt,
            "unindexed_media": s["unindexed_media"],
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


# ---------- Developer-Only Runtime Iteration Mode (is_dev_user gated -> 403 for ordinary users) ----------
class DevHydrateIn(BaseModel):
    preset: str = "civil_dtpa_ready"


class DevNoteIn(BaseModel):
    station_id: str = "S01"
    note: str
    ui_url: str = ""


def _require_dev_user(request: Request, db: Session):
    user = get_current_user(request, db)
    if not is_dev_user(user):
        raise HTTPException(403, "Developer runtime endpoints require a dev account.")
    return user


@transcribe_router.post("/dev/cases/{case_id}/hydrate")
def dev_hydrate_case(case_id: str, body: DevHydrateIn, request: Request, db: Session = Depends(get_db)):
    """Hydrate the active test case with a synthetic scenario so the developer can inspect any gate in 1 tap."""
    _require_dev_user(request, db)
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(404, "Case not found")

    preset = (body.preset or "civil_dtpa_ready").strip().lower()
    today = clocks.today_tx()

    def _ensure_party(side: str, name: str, is_user: bool):
        existing = db.scalars(select(Party).where(Party.case_id == case.id, Party.side == side)).first()
        if existing:
            existing.name = name
            existing.is_user = is_user
            existing.confirmed = True
            if is_user and not existing.address:
                existing.address = "100 Sample St, Austin, TX 78701"
                existing.phone = "512-555-0199"
                existing.email = "dev-test@example.com"
        else:
            db.add(Party(
                case_id=case.id,
                side=side,
                name=name,
                is_user=is_user,
                confirmed=True,
                address="100 Sample St, Austin, TX 78701" if is_user else "200 Opposing Ave, Dallas, TX 75201",
                phone="512-555-0199" if is_user else "",
                email="dev-test@example.com" if is_user else "",
                source="dev_hydrate",
            ))

    if preset == "civil_dtpa_ready":
        case.track = "civil"
        case.role = "plaintiff"
        case.court_tier = "jp"
        case.posture = "pre_suit"
        case.county = "Travis"
        case.court_name = "Travis County Justice Court Pct. 1"
        case.unlocked = sorted(set(list(case.unlocked or []) + ["S01", "S02", "S03", "S04", "S05", "S06", "S07", "S08"]))
        case.current_station = "S08"
        _ensure_party("plaintiff", "Alex Testperson", True)
        _ensure_party("defendant", "Acme Test Widgets LLC", False)
        db.add(Fact(
            case_id=case.id,
            kind="money",
            fact_type="fact",
            text="DTPA demand for defective widgets",
            amount=4340.0,
            money_role="damages",
            confirmed=True,
            source="dev_hydrate",
        ))
        notice = "Hydrated Civil DTPA Ready ($4,340 damages, JP Plaintiff, S08 unlocked)."
    elif preset == "civil_post_service_default":
        case.track = "civil"
        case.role = "plaintiff"
        case.court_tier = "jp"
        case.posture = "served"
        served_dt = today - timedelta(days=16)
        due_dt, _, _ = clocks.roll_non_court_day(served_dt + timedelta(days=14))
        case.unlocked = sorted(set(list(case.unlocked or []) + ["S01", "S02", "S03", "S04", "S05", "S06", "S07", "S08", "S09", "S10"]))
        case.current_station = "S10"
        _ensure_party("plaintiff", "Alex Testperson", True)
        _ensure_party("defendant", "Acme Test Widgets LLC", False)
        if not db.scalars(select(Clock).where(Clock.case_id == case.id, Clock.kind == "answer_due")).first():
            db.add(Clock(
                case_id=case.id,
                station_id="S03",
                kind="answer_due",
                label="Defendant Answer Deadline (TRCP 502.5)",
                trigger_date=served_dt,
                due_date=due_dt,
                rule_cite="TRCP 502.5",
            ))
        notice = f"Hydrated Civil Post-Service Default (served {served_dt}, Answer expired {due_dt}, at S10)."
    elif preset == "eviction_tenant_5day_appeal":
        case.track = "eviction"
        case.role = "defendant"
        case.court_tier = "jp"
        case.posture = "post_judgment"
        m6 = dict(case.m6_state or {})
        m6["eviction"] = {**dict(m6.get("eviction") or {}), "subtrack": "tenant_defense", "judgment_date": (today - timedelta(days=2)).isoformat()}
        case.m6_state = m6
        case.unlocked = sorted(set(list(case.unlocked or []) + ["S01", "S02", "S03", "S04", "S06", "S08"]))
        case.current_station = "S08"
        _ensure_party("defendant", "Jordan Tenant", True)
        _ensure_party("plaintiff", "Sample Oaks Apartments LLC", False)
        notice = "Hydrated Eviction Tenant 5-Day Appeal (JP, TRCP 510.19)."
    elif preset == "family_divorce_60day":
        case.track = "family"
        case.family_subtrack = "divorce"
        case.role = "plaintiff"
        case.court_tier = "district"
        case.posture = "filed"
        case.county = "Cherokee"
        case.court_name = "Cherokee County Court at Law"
        case.unlocked = sorted(set(list(case.unlocked or []) + ["S01", "S02", "S03", "S04", "S06", "S08"]))
        case.current_station = "S03"
        _ensure_party("plaintiff", "Taylor Petitioner", True)
        _ensure_party("defendant", "Morgan Respondent", False)
        notice = "Hydrated Family Divorce 60-Day Wait (Petitioner, Cherokee County Court at Law)."
    elif preset == "municipal_speeding":
        case.track = "municipal"
        case.role = "defendant"
        case.court_tier = "municipal"
        m6 = dict(case.m6_state or {})
        m6["municipal_meta"] = {
            "citation_number": "TEST-DEV-101",
            "violation_desc": "Speeding 12 mph over posted limit",
            "citation_date": (today - timedelta(days=5)).isoformat(),
            "appearance_date": (today + timedelta(days=15)).isoformat(),
            "has_cdl": False,
            "over_25_or_95": False,
            "work_zone_workers": False,
            "dsc_last_12m": False,
            "ticket_confirmed": True,
            "due_process_done": True,
        }
        case.m6_state = m6
        notice = "Hydrated Municipal Speeding Ticket (TEST-DEV-101, confirmed)."
    else:
        raise HTTPException(422, f"Unknown dev hydrate preset '{preset}'.")

    db.commit()
    return {"preset": preset, "station": case.current_station, "notice": notice}


@transcribe_router.post("/dev/cases/{case_id}/notes", status_code=201)
def dev_save_note(case_id: str, body: DevNoteIn, request: Request, db: Session = Depends(get_db)):
    """Save a structured Dev Change-Order note (is_dev_user only; stored cleanly in ServiceOrder)."""
    _require_dev_user(request, db)
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(404, "Case not found")
    note_txt = (body.note or "").strip()[:2000]
    if not note_txt:
        raise HTTPException(422, "Enter a dev note first.")
    order = ServiceOrder(
        case_id=case.id,
        service_kind="dev_note",
        station_id=(body.station_id or case.current_station or "S01")[:8],
        status="open",
        provider="dev_runtime",
        amount_cents=0,
        payload={
            "track": case.track or "civil",
            "role": case.role or "",
            "court_tier": case.court_tier or "",
            "note": note_txt,
            "ui_url": (body.ui_url or "").strip()[:300],
        },
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return {
        "id": order.id,
        "station_id": order.station_id,
        "track": case.track or "civil",
        "note": note_txt,
        "created_at": order.created_at.isoformat() if order.created_at else "",
    }


@transcribe_router.get("/dev/notes")
def dev_list_notes(request: Request, db: Session = Depends(get_db)):
    """List open Dev Change-Order notes for the signed-in developer."""
    user = _require_dev_user(request, db)
    case_ids = list(db.scalars(select(Case.id).where(Case.user_id == user.id)).all())
    if not case_ids:
        return {"notes": []}
    rows = list(
        db.scalars(
            select(ServiceOrder)
            .where(ServiceOrder.case_id.in_(case_ids), ServiceOrder.service_kind == "dev_note")
            .order_by(ServiceOrder.created_at.desc())
        ).all()
    )
    return {
        "notes": [
            {
                "id": r.id,
                "case_id": r.case_id,
                "station_id": r.station_id,
                "track": (r.payload or {}).get("track", "civil"),
                "note": (r.payload or {}).get("note", ""),
                "ui_url": (r.payload or {}).get("ui_url", ""),
                "created_at": r.created_at.isoformat() if r.created_at else "",
            }
            for r in rows[:50]
        ]
    }


@transcribe_router.delete("/dev/notes/{note_id}")
def dev_delete_note(note_id: str, request: Request, db: Session = Depends(get_db)):
    _require_dev_user(request, db)
    row = db.get(ServiceOrder, note_id)
    if not row or row.service_kind != "dev_note":
        raise HTTPException(404, "Dev note not found")
    db.delete(row)
    db.commit()
    return {"deleted": True}
