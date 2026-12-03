"""Document-Driven Discovery & Conflict Proposal Engine.

Strictly generates read-only Accept/Reject proposals from real dropped files—never invents
unsupported items on a blank case and never silently alters the official CaseTruthRecord
until the user explicitly taps Accept.
"""
from __future__ import annotations

import re
import pymupdf as fitz
from sqlalchemy.orm import Session

from app.db.models import CaseRecord, ConflictEntry, DiscoveryItem, EvidenceItem
from app.services.ai_helpers import scan_exhibit_facts
from app.services.cartridge_loader import get_rule, load_cartridge
from app.services.efile_preflight import redact_sensitive_text
from app.services.evidence_vault import read_evidence_bytes


def _word_trim(text: str, limit: int = 140) -> str:
    clean = re.sub(r"\s+", " ", (text or "")).strip()
    if len(clean) <= limit:
        return clean
    cut = clean[:limit].rsplit(" ", 1)[0]
    return (cut or clean[:limit]).rstrip(" ,;:-") + "..."


def _extract_full_safe_text(item: EvidenceItem, fallback_excerpt: str) -> str:
    """Extract full PII-redacted text (up to 40,000 chars) so multi-page filings never miss references past char 320."""
    raw = read_evidence_bytes(item)
    if not raw:
        return fallback_excerpt
    text = ""
    if item.mime_type == "application/pdf":
        try:
            doc = fitz.open(stream=raw, filetype="pdf")
            try:
                if not doc.is_encrypted:
                    text = "\n".join((p.get_text("text") or "") for p in doc)
            finally:
                doc.close()
        except Exception:
            text = ""
    elif item.mime_type.startswith("text/") or item.filename.lower().endswith((".txt", ".csv", ".md")):
        text = raw.decode("utf-8", errors="ignore")
    if not text.strip():
        return fallback_excerpt
    safe, _ = redact_sensitive_text(text[:40000])
    return safe


REFERENCED_RECORD_PATTERNS: list[tuple[str, str]] = [
    (r"\bbodycam\b|\bdashcam\b|\bcctv\b", "Referenced Video / Bodycam Recording"),
    (r"\binspection\s+report\b|\bwork\s+order\b|\bmaintenance\s+log\b", "Referenced Inspection / Maintenance Record"),
    (r"\bpayment\s+ledger\b|\baccount\s+ledger\b|\bbilling\s+ledger\b|\bsigned\s+invoice\b", "Referenced Account / Billing Ledger or Invoice"),
    (r"\bwitness\s+statement\b|\baffidavit\b", "Referenced Witness Statement / Affidavit"),
    (r"\blab\s+report\b|\bforensic\b|\bpolice\s+report\b|\bincident\s+report\b", "Referenced Official Incident / Lab Report"),
    (r"\bpaystub\b|\btax\s+return\b|\bfinancial\s+inventory\b", "Referenced Financial / Income Record"),
    (r"\bagency\s+file\b|\baudit\s+record\b|\bclaims\s+file\b|\bc-file\b", "Referenced Agency File / Claims Record"),
    (r"\bc&p\b|\bmedical\s+exam\s+report\b|\bservice\s+treatment\s+records?\b", "Referenced Medical / C&P Exam Record"),
]


def _track_discovery_citation(case: CaseRecord, cartridge: dict) -> str:
    proc_id = getattr(case, "proceeding_type", "civil_defense") or "civil_defense"
    if proc_id == "criminal_defense":
        return {
            "tx_trcp": "Tex. Code Crim. Proc. Art. 39.14 & Brady v. Maryland",
            "fed_frcp": "Fed. R. Crim. P. 16 & Brady v. Maryland",
            "ca_ccp": "Cal. Penal Code § 1054.1 & Brady v. Maryland",
        }.get(case.jurisdiction_id, "Brady v. Maryland ([NOT SOURCED FOR THIS STATE])")
    if proc_id == "administrative":
        return "[NOT SOURCED — verify Agency Hearing Rules]"
    return get_rule(cartridge, "discovery").get("citation", "[NOT SOURCED]")


def generate_proposals_for_upload(
    db: Session,
    case: CaseRecord,
    new_item: EvidenceItem,
    scan: dict | None = None,
) -> dict[str, int]:
    """Inspect a newly uploaded exhibit and queue read-only Accept/Reject proposals strictly inferred from uploaded text + state rules."""
    scan_data = scan or scan_exhibit_facts(new_item)
    excerpt = str(scan_data.get("excerpt") or "")
    full_safe = _extract_full_safe_text(new_item, excerpt)
    low = (new_item.filename + " " + full_safe).lower()
    cartridge = load_cartridge(case.jurisdiction_id)
    rule_cite = _track_discovery_citation(case, cartridge)

    existing_disc_titles = {d.item_title.lower() for d in case.discovery_items if d.status != "rejected"}
    existing_cf_keys = {(c.linked_bates, c.category.lower()) for c in case.conflicts if c.status != "rejected"}

    disc_added = 0
    cf_added = 0

    # 1. Queue Discovery proposal ONLY when exact text in the uploaded file mentions an unproduced record
    for pattern, title in REFERENCED_RECORD_PATTERNS:
        m = re.search(pattern, low)
        if m and title.lower() not in existing_disc_titles:
            matched_term = m.group(0)
            db.add(
                DiscoveryItem(
                    case_id=case.id,
                    direction="outgoing",
                    item_title=title,
                    category=f"Discovery ({rule_cite})",
                    reason_text=(
                        f"Exact phrase \"{matched_term}\" found inside uploaded file '{new_item.filename}' ({new_item.bates_number}). "
                        f"Governing rule: {rule_cite}. Tap Accept to track this referenced item, or Reject to dismiss."
                    ),
                    status="proposed",
                    linked_bates="",
                    source_bates=new_item.bates_number,
                )
            )
            existing_disc_titles.add(title.lower())
            disc_added += 1
            if disc_added >= 2:
                break

    # 2. Queue Conflict proposal ONLY when an explicit contradiction/dispute phrase OR differing dollar amount on a shared date
    # is literally found across two uploaded vault files (never fabricating conflicts on unrelated receipts!)
    prior_items = [ev for ev in case.evidence_items if ev.id != new_item.id]
    new_dates = set(scan_data.get("extracted_dates") or [])
    new_amounts = set(scan_data.get("extracted_amounts") or [])
    explicit_dispute_words = ("contradict", "alibi", "dispute", "unpaid", "never arrived", "notice to vacate", "inconsistent")

    matched_conflict: tuple[EvidenceItem, str] | None = None
    if prior_items:
        hit_word = next((w for w in explicit_dispute_words if w in low), None)
        if hit_word:
            # Prefer a prior file sharing an extracted date, else most recent prior file
            best_anchor = prior_items[0]
            for prev in prior_items:
                prev_scan = scan_exhibit_facts(prev)
                if new_dates and (new_dates & set(prev_scan.get("extracted_dates") or [])):
                    best_anchor = prev
                    break
            matched_conflict = (best_anchor, f"Explicit term \"{hit_word}\" found in '{new_item.filename}'")
        elif new_dates and new_amounts:
            for prev in prior_items:
                prev_scan = scan_exhibit_facts(prev)
                shared_dates = sorted(new_dates & set(prev_scan.get("extracted_dates") or []))
                prev_amounts = set(prev_scan.get("extracted_amounts") or [])
                if shared_dates and prev_amounts and prev_amounts != new_amounts:
                    matched_conflict = (
                        prev,
                        f"Same date ({shared_dates[0]}) shows {', '.join(sorted(new_amounts)[:2])} in '{new_item.filename}' "
                        f"vs. {', '.join(sorted(prev_amounts)[:2])} in '{prev.filename}'",
                    )
                    break

    if matched_conflict:
        anchor, reason_detail = matched_conflict
        key = (new_item.bates_number, "document discrepancy")
        if key not in existing_cf_keys:
            date_note = f" (dates: {', '.join(sorted(new_dates)[:2])})" if new_dates else ""
            amt_note = f" (amounts: {', '.join(sorted(new_amounts)[:2])})" if new_amounts else ""
            db.add(
                ConflictEntry(
                    case_id=case.id,
                    category="Document Discrepancy",
                    opposing_claim=f"Uploaded file '{new_item.filename}' ({new_item.bates_number}){date_note}{amt_note}: \"{_word_trim(excerpt, 140)}\"",
                    evidence_rebuttal=f"Cross-check against uploaded file '{anchor.filename}' ({anchor.bates_number}).",
                    linked_bates=new_item.bates_number,
                    status="proposed",
                    reason_text=(
                        f"Inferred strictly from your uploaded files: {reason_detail}. "
                        f"Tap Accept to log this discrepancy in your Trial Binder, or Reject to dismiss."
                    ),
                )
            )
            cf_added += 1

    if disc_added or cf_added:
        db.commit()

    return {"discovery_proposed": disc_added, "conflicts_proposed": cf_added}
