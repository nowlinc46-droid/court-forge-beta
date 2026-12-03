"""Hybrid AI Button Helpers (Narrow Native Extractors + Safe PII-Redacted BYOB Export).

Zero open-ended UPL chatbot:
1. Exhibit Fact Scanner: extracts dates, dollar amounts, PII flags, and a proposed Timeline entry
   from uploaded PDFs/text (with automatic Gemini Vision OCR hook when GEMINI_API_KEY is set).
2. Safe BYOB Brief: exports the canonical CaseTruthRecord + Proceeding Profile scrubbed by
   our FRCP 5.2 / TRCP 21c PII redactor so users can safely paste into ChatGPT / Claude / Gemini.
3. Missing-Fields Auditor: lists every [MISSING: ...] gap deterministically.
"""
from __future__ import annotations

from datetime import datetime
import re
from typing import Any

import pymupdf as fitz

from app.db.models import CaseRecord, EvidenceItem
from app.services.case_truth import build_case_truth
from app.services.efile_preflight import PORTAL_PROFILES, redact_sensitive_text, scan_pii_text
from app.services.evidence_vault import read_evidence_bytes
from app.services.proceeding_profiles import get_proceeding_profile
from app.services.vision_ocr import run_vision_ocr_sync


DATE_ISO_RE = re.compile(r"\b((?:19|20)\d{2}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12]\d|3[01]))\b")
DATE_US_RE = re.compile(r"\b((?:0?[1-9]|1[0-2])/(?:0?[1-9]|[12]\d|3[01])/(?:19|20)\d{2})\b")
DATE_TEXT_RE = re.compile(
    r"\b((?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|"
    r"Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+\d{1,2},?\s+(?:19|20)\d{2})\b",
    re.IGNORECASE,
)
MONEY_RE = re.compile(r"\$\s?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{2})?\b")
CASE_NO_RE = re.compile(r"(?i)\b(?:cause|case|docket|claim)\s*(?:no\.?|number|id|#)\s*[:#]?\s*([A-Z0-9-]{4,32})")
COURT_LINE_RE = re.compile(r"(?i)\b(in\s+the\s+[^\n]{6,90}(?:court|tribunal|hearings)[^\n]{0,40})")

BYOB_RELEASE_VERSION = "BYOB-RELEASE-v1.0"
BYOB_BOT_LABELS: dict[str, str] = {
    "chatgpt": "ChatGPT (OpenAI)",
    "claude": "Claude (Anthropic)",
    "gemini": "Gemini (Google)",
    "ollama": "Local Ollama (Private PC Model)",
    "other": "External AI Assistant (User's Choice)",
}
BYOB_MANDATORY_DECLARATION = (
    "RESPONSIBILITY & LIABILITY NOTICE: I am an independent third-party AI chosen by you—NOT CourtForge, "
    "NOT controlled, endorsed, or verified by CourtForge, and NOT a licensed attorney. CourtForge bears zero "
    "liability or responsibility for anything I state, omit, or infer here. Sole responsibility for verifying my "
    "assessment against your official court records, applicable state statutes, or a licensed attorney rests "
    "strictly with you and this external AI session. I will walk ONLY within SOURCE A (your uploaded files) "
    "and SOURCE B (the verified state regulations pasted below), and I will mark anything outside those two "
    "sources as [MISSING] or [NOT SOURCED]."
)


def _normalize_date_to_iso(raw: str) -> str | None:
    s = raw.strip().replace(",", "")
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%B %d %Y", "%b %d %Y"):
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def scan_exhibit_facts(item: EvidenceItem, gemini_api_key: str | None = None) -> dict[str, Any]:
    raw = read_evidence_bytes(item)
    if raw is None:
        is_media = item.mime_type.startswith(("audio/", "video/"))
        return {
            "bates_number": item.bates_number,
            "filename": item.filename,
            "mode": "local_media_receipt" if is_media else "metadata_only",
            "doc_kind": "Audio / Video Media Exhibit" if is_media else "Case Record",
            "suggested_source": "my_proof",
            "case_number_hint": "",
            "court_hint": "",
            "extracted_dates": [],
            "extracted_amounts": [],
            "pii_counts": {},
            "pii_total": 0,
            "excerpt": (
                "Large media exhibit sealed via local SHA-256 hash. Bring playable copy + transcript to court."
                if is_media
                else "File bytes not stored locally."
            ),
            "needs_vision_ocr": False,
            "suggested_timeline": (
                {
                    "event_date": item.event_date,
                    "title": item.filename,
                    "description": item.summary or "Media exhibit sealed in Case Vault.",
                    "linked_bates": item.bates_number,
                }
                if item.event_date
                else None
            ),
        }

    text = ""
    needs_ocr = False
    ocr_used = False
    if item.mime_type == "application/pdf":
        doc = fitz.open(stream=raw, filetype="pdf")
        try:
            if doc.is_encrypted:
                return {
                    "bates_number": item.bates_number,
                    "filename": item.filename,
                    "mode": "encrypted_pdf",
                    "doc_kind": "Password-Locked PDF",
                    "suggested_source": "my_proof",
                    "case_number_hint": "",
                    "court_hint": "",
                    "extracted_dates": [],
                    "extracted_amounts": [],
                    "pii_counts": {},
                    "pii_total": 0,
                    "excerpt": "PDF is password-protected/encrypted and cannot be scanned.",
                    "needs_vision_ocr": False,
                    "suggested_timeline": None,
                }
            text = "\n".join((p.get_text("text") or "") for p in doc)
            if len(text.strip()) < 15:
                needs_ocr = True
        finally:
            doc.close()
    elif item.mime_type.startswith("text/") or item.filename.lower().endswith((".txt", ".csv", ".md")):
        text = raw.decode("utf-8", errors="ignore")
    elif item.mime_type.startswith("image/"):
        needs_ocr = True
    elif item.mime_type.startswith(("audio/", "video/")):
        return {
            "bates_number": item.bates_number,
            "filename": item.filename,
            "mode": "media_exhibit",
            "doc_kind": "Audio / Video Media Exhibit",
            "suggested_source": "my_proof",
            "case_number_hint": "",
            "court_hint": "",
            "extracted_dates": [],
            "extracted_amounts": [],
            "pii_counts": {},
            "pii_total": 0,
            "excerpt": f"Sealed {item.mime_type} file ({item.size_bytes:,} bytes). A Media Exhibit Placeholder sheet will be included automatically in your Trial Binder.",
            "needs_vision_ocr": False,
            "suggested_timeline": (
                {
                    "event_date": item.event_date,
                    "title": item.filename,
                    "description": f"Audio/Video exhibit ({item.mime_type}) sealed with SHA-256.",
                    "linked_bates": item.bates_number,
                }
                if item.event_date
                else None
            ),
        }

    # Attempt Gemini Flash Vision OCR automatically when image-only scan/photo and key is available
    if needs_ocr:
        ocr_text, ocr_status = run_vision_ocr_sync(raw, item.mime_type, api_key_override=gemini_api_key)
        if ocr_status == "ok" and ocr_text:
            text = ocr_text
            needs_ocr = False
            ocr_used = True

    pii_counts = scan_pii_text(text) if text else {}
    pii_total = sum(pii_counts.values())

    found_dates: list[str] = []
    for rx in (DATE_ISO_RE, DATE_US_RE, DATE_TEXT_RE):
        for m in rx.findall(text):
            iso = _normalize_date_to_iso(m)
            if iso and iso not in found_dates:
                found_dates.append(iso)
    found_dates.sort()

    amounts = list(dict.fromkeys(MONEY_RE.findall(text)))[:10]
    safe_text, _ = redact_sensitive_text(text)
    excerpt = re.sub(r"\s+", " ", safe_text).strip()[:320]
    if needs_ocr and not excerpt:
        excerpt = "Image-only file detected — no selectable text layer. Configure GEMINI_API_KEY for automatic Vision OCR or enter date/summary manually."

    # Strict Provenance: NEVER invent today's upload date when the file itself contains no date!
    best_date = found_dates[0] if found_dates else (item.event_date or "")
    suggested = (
        {
            "event_date": best_date,
            "title": f"{item.filename}",
            "description": excerpt[:200] or f"Uploaded file ({item.binder_tab}).",
            "linked_bates": item.bates_number,
        }
        if best_date
        else None
    )

    low_all = (item.filename + " " + text[:1500]).lower()
    if any(k in low_all for k in ("summons", "citation", "petition", "complaint", "indictment")):
        doc_kind = "Court Summons / Opening Pleading"
        suggested_source = "court_clerk"
    elif any(k in low_all for k in ("file-stamped", "filed stamp", "envelope #", "original answer")):
        doc_kind = "Filed Court Pleading / Receipt"
        suggested_source = "court_clerk"
    elif any(k in low_all for k in ("notice to vacate", "demand", "police report", "incident report", "determination")):
        doc_kind = "Opposing Notice / Official Report"
        suggested_source = "opposing_side"
    else:
        doc_kind = "Supporting Record / Proof"
        suggested_source = "my_proof"

    case_no_match = CASE_NO_RE.search(text)
    court_match = COURT_LINE_RE.search(text)

    return {
        "bates_number": item.bates_number,
        "filename": item.filename,
        "mode": "gemini_vision_ocr" if ocr_used else ("vision_ocr_needed" if needs_ocr else "deterministic_text_extract"),
        "doc_kind": doc_kind,
        "suggested_source": suggested_source,
        "case_number_hint": case_no_match.group(1).strip() if case_no_match else "",
        "court_hint": re.sub(r"\s+", " ", court_match.group(1)).strip() if court_match else "",
        "extracted_dates": found_dates[:8],
        "extracted_amounts": amounts,
        "pii_counts": pii_counts,
        "pii_total": pii_total,
        "excerpt": excerpt,
        "needs_vision_ocr": needs_ocr,
        "suggested_timeline": suggested,
    }


def build_redacted_byob_brief(
    case: CaseRecord,
    cartridge: dict,
    bot_choice: str | None = None,
) -> dict[str, Any]:
    """Generate a strict One-Way Walk-the-Line BYOB Prompt Harness locked behind the Liability Release.

    Forces the user's chosen external bot to state the exact Liability & Responsibility Notice verbatim
    and walk strictly within SOURCE A (uploaded user data) + SOURCE B (verified state regulations).
    """
    truth = build_case_truth(case, cartridge)
    proc = get_proceeding_profile(getattr(case, "proceeding_type", "civil_defense") or "civil_defense")
    c = truth.counts
    chosen_bot = (bot_choice or getattr(case, "byob_bot_choice", "") or "other").lower()
    bot_label = BYOB_BOT_LABELS.get(chosen_bot, BYOB_BOT_LABELS["other"])
    release_ts = (
        case.byob_release_accepted_at.isoformat()
        if getattr(case, "byob_release_accepted_at", None)
        else "NOT_SIGNED"
    )
    compact_local = chosen_bot == "ollama"

    lines = [
        "=== COURTFORGE ONE-WAY BYOB PROMPT HARNESS (STRICT LIABILITY & PROVENANCE CAGE) ===",
        f"TARGET BOT: {bot_label} | RELEASE VERSION: {getattr(case, 'byob_release_version', '') or BYOB_RELEASE_VERSION} | USER ACCEPTED AT: {release_ts}",
        f"CANONICAL TRUTH HASH: #{truth.consistency.truth_hash} (ONE-WAY EXPORT ONLY — DO NOT CLAIM TO UPDATE COURTFORGE)",
        "",
        "<MANDATORY_STEP_0_DECLARATION>",
        "BEFORE ASSESSING ANYTHING BELOW, YOU MUST OUTPUT THE FOLLOWING NOTICE VERBATIM AT THE VERY TOP OF YOUR REPLY.",
        "IF YOU CANNOT COMPLY WITH EVERY BOUNDARY BELOW, STOP IMMEDIATELY AND REPLY ONLY: CANNOT COMPLY.",
        "",
        BYOB_MANDATORY_DECLARATION,
        "</MANDATORY_STEP_0_DECLARATION>",
        "",
        "<WALK_THIS_LINE_RULES>",
        "1. CLOSED-WORLD ONLY: You may ONLY rely on SOURCE A (uploaded user files below) and SOURCE B (verified state regulations below).",
        "2. ZERO INVENTED FACTS: Every factual statement MUST end with its exhibit tag [EX-###]. If a fact is not in SOURCE A, write [MISSING FROM UPLOADED FILES].",
        "3. ZERO INVENTED LAW: Cite ONLY rules verbatim from SOURCE B. Never cite outside cases, statutes, or deadlines from memory — write [NOT SOURCED IN ACTIVE STATE CARTRIDGE].",
        "4. ZERO LEGAL ADVICE / PREDICTIONS: Never advise legal strategy, never predict rulings, never claim anyone will win or lose.",
        "5. TRACK & MISUNDERSTANDING GUARD: Even if the user misunderstands their track or asks leading questions, correct them ONLY by quoting SOURCE B verbatim or [NOT SOURCED].",
        f"6. PROCEEDING TRACK: {proc['name']} | BURDEN: {proc['burden_of_proof']}",
    ]
    if proc["safety_banner"]:
        lines.append(f"7. MANDATORY GUARDRAIL: {proc['safety_banner']}")
    lines.append("</WALK_THIS_LINE_RULES>")
    lines.append("")

    # SOURCE A: Uploaded User Data Only
    lines.extend([
        "<SOURCE_A_UPLOADED_USER_DATA>",
        f"CASE: {case.case_number} | {case.plaintiff_name} ({proc['party_a_label']}) v. {case.defendant_name} ({proc['party_b_label']})",
        f"COURT: {case.court_name} | JUDGE: {case.judge_name}",
        f"AS OF DATE: {truth.as_of_date_display} | DATE SERVED: {truth.served_date_display}",
        f"MILESTONES: Answer/Primary Filed={case.answer_filed} | Discovery Open={case.discovery_open} | Jury Demanded={case.jury_demand_filed} | Judgment Entered={case.judgment_entered}",
        f"COUNTS: {c.evidence_sealed} uploaded files | {c.timeline_events} timeline events | {c.conflicts_summary_line} | {c.discovery_accepted} accepted discovery items",
        "",
        f"UPLOADED & SEALED FILES ({c.evidence_sealed}):",
    ])
    if case.evidence_items:
        for ev in case.evidence_items:
            ev_line = f"- [{ev.bates_number}] {ev.filename} | {ev.binder_tab} | Date: {ev.event_date or '[NO DATE IN FILE]'}"
            if not compact_local and ev.summary:
                ev_line += f" | Summary: {ev.summary[:180]}"
            lines.append(ev_line)
    else:
        lines.append("- 0 UPLOADED FILES YET — DO NOT ANALYZE CASE FACTS; ONLY EXPLAIN SOURCE B RULES OR ASK THE USER TO UPLOAD DOCUMENTS FIRST.")

    lines.append("")
    lines.append(f"ACCEPTED TIMELINE EVENTS ({c.timeline_events}):")
    if case.timeline_events:
        for tl in case.timeline_events:
            lines.append(f"- {tl.event_date} [{tl.linked_bates or 'NO_EXHIBIT'}]: {tl.title} — {tl.description[:140]}")
    else:
        lines.append("- 0 timeline events logged.")

    lines.append("")
    lines.append(f"ACCEPTED CONFLICTS ({c.conflicts_summary_line}):")
    accepted_conflicts = [cf for cf in case.conflicts if (getattr(cf, "status", "accepted") or "accepted") == "accepted"]
    if accepted_conflicts:
        for cf in accepted_conflicts:
            lines.append(f"- [{cf.category}] Claim: \"{cf.opposing_claim}\" | Rebuttal ({cf.linked_bates or 'Unlinked'}): {cf.evidence_rebuttal}")
    else:
        lines.append("- 0 accepted conflicts.")

    accepted_disc = [d for d in (getattr(case, "discovery_items", []) or []) if d.status in ("accepted", "received")]
    lines.append("")
    lines.append(f"ACCEPTED DISCOVERY ITEMS ({len(accepted_disc)}):")
    if accepted_disc:
        for d in accepted_disc:
            lines.append(f"- {d.item_title} ({d.category}) [Source: {d.source_bates or 'Vault'}]")
    else:
        lines.append("- 0 accepted discovery items.")
    lines.append("</SOURCE_A_UPLOADED_USER_DATA>")
    lines.append("")

    # SOURCE B: Full Verbatim Active State Cartridge Rules
    lines.extend([
        "<SOURCE_B_VERIFIED_STATE_REGULATIONS>",
        f"ACTIVE CARTRIDGE: {cartridge.get('name')} ({cartridge.get('short')}) | PORTAL: {cartridge.get('efiling_portal')}",
        "COMPUTED STATUTORY DEADLINES:",
    ])
    for dl in truth.deadlines:
        lines.append(f"- {dl.title}: {dl.display_label} [{dl.rule_citation}]")
    lines.append("VERBATIM CARTRIDGE RULES:")
    for key, spec in (cartridge.get("rules") or {}).items():
        rule_txt = str(spec.get("text", ""))
        if compact_local:
            rule_txt = rule_txt[:180]
        lines.append(f"- {key.upper()} ({spec.get('citation', '[NOT SOURCED]')}): {rule_txt}")
    lines.append("</SOURCE_B_VERIFIED_STATE_REGULATIONS>")
    lines.append("")

    lines.extend([
        "<REQUIRED_OUTPUT_FORMAT>",
        "Respond ONLY in these 5 sections, in this exact order:",
        "0. RESPONSIBILITY & LIABILITY NOTICE (verbatim from Step 0 above)",
        "1. FACTS INFERRED FROM SOURCE A (every line tagged [EX-###], or '0 uploaded files')",
        "2. APPLICABLE RULES FROM SOURCE B (verbatim citations only, or [NOT SOURCED])",
        "3. MISSING INFORMATION TO CHECK IN YOUR OWN PAPERS ([MISSING: ...])",
        "4. NEUTRAL CLARIFYING QUESTIONS (plain-English factual questions only — zero legal advice or strategy)",
        "</REQUIRED_OUTPUT_FORMAT>",
    ])

    raw_brief = "\n".join(lines)
    profile = PORTAL_PROFILES.get(case.jurisdiction_id, PORTAL_PROFILES["us_univ"])
    privacy_rule = str(profile["privacy_rule"])
    redacted_brief, redactions_applied = redact_sensitive_text(raw_brief, privacy_rule)

    return {
        "brief_text": redacted_brief,
        "redactions_applied": redactions_applied,
        "privacy_rule": privacy_rule,
        "truth_hash": truth.consistency.truth_hash,
        "proceeding_type": proc["id"],
        "jurisdiction_id": case.jurisdiction_id,
        "bot_choice": chosen_bot,
        "bot_label": bot_label,
        "release_version": getattr(case, "byob_release_version", "") or BYOB_RELEASE_VERSION,
        "release_accepted_at": release_ts,
    }


def audit_missing_fields(case: CaseRecord, cartridge: dict) -> dict[str, Any]:
    truth = build_case_truth(case, cartridge)
    proc = get_proceeding_profile(getattr(case, "proceeding_type", "civil_defense") or "civil_defense")
    gaps: list[dict[str, str]] = []

    if "[MISSING:" in case.plaintiff_name or "[MISSING:" in case.defendant_name:
        gaps.append({
            "room": "judge",
            "field": f"{proc['party_a_label']} / {proc['party_b_label']} Names",
            "action": "Open Judge's Chambers and enter the exact party names from your court summons or citation.",
        })
    if "[MISSING:" in case.court_name:
        gaps.append({
            "room": "judge",
            "field": "Court Name",
            "action": "Open Judge's Chambers and save the official Court Name.",
        })
    if truth.served_date_iso is None:
        gaps.append({
            "room": "clerk",
            "field": "Date Served / Notice Date",
            "action": "Open Clerk's Office and set Date Served so statutory calendar deadlines compute automatically.",
        })
    if truth.counts.evidence_sealed == 0:
        gaps.append({
            "room": "evidence",
            "field": "Discovery Exhibits",
            "action": "Drop your first PDF or photo into Evidence & Appeals to seal EX-001 with dual SHA-256 verification.",
        })
    if truth.counts.timeline_events == 0:
        gaps.append({
            "room": "evidence",
            "field": "Plotted Chronology",
            "action": "Click 'Scan Exhibit' on any uploaded PDF to extract dates and approve your first timeline event.",
        })

    return {
        "gap_count": len(gaps),
        "proceeding_name": proc["name"],
        "truth_hash": truth.consistency.truth_hash,
        "gaps": gaps,
    }
