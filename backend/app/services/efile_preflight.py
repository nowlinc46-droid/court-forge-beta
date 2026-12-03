"""Clerk E-File Preflight, FRCP 5.2 / TRCP 21c PII Redaction Shield, Auto-PDF Splitter & Envelope ZIP.

Level-1 E-File Provisions ($0/mo, zero state EFSP certification required):
- Portal-specific rejection checks for Texas (eFileTexas/Odyssey), Federal (CM/ECF), California (EFSP), and Universal U.S.
- Scans text drafts and uploaded PDFs/files for unredacted SSNs, 13-16 digit bank/card numbers, and DOBs.
- Flags encrypted PDFs, non-searchable image-only PDFs, and oversized files/envelopes.
- Automatically splits oversized PDFs with PyMuPDF and packages a Ready-to-Upload E-File Envelope (.zip).
"""
from __future__ import annotations

import io
import re
import zipfile
from typing import Any

import pymupdf as fitz
from sqlalchemy.orm import Session

from app.db.models import CaseRecord
from app.services.binder_compiler import compile_clickable_binder_pdf
from app.services.docx_generator import generate_draft_docx
from app.services.evidence_vault import read_evidence_bytes, sanitize_export_token


PORTAL_PROFILES: dict[str, dict[str, Any]] = {
    "tx_trcp": {
        "name": "eFileTexas / Tyler Odyssey",
        "portal_url": "https://efile.txcourts.gov/",
        "max_file_mb": 25.0,
        "max_envelope_mb": 35.0,
        "requires_searchable_pdf": True,
        "requires_bookmarks": True,
        "privacy_rule": "Tex. R. Civ. P. 21c (Sensitive Data Protection)",
        "lead_category": "Answer / Motion / Pleading (or Statement of Inability TRCP 145)",
    },
    "fed_frcp": {
        "name": "Federal PACER / CM-ECF",
        "portal_url": "https://pacer.uscourts.gov/",
        "max_file_mb": 35.0,
        "max_envelope_mb": 50.0,
        "requires_searchable_pdf": True,
        "requires_bookmarks": True,
        "privacy_rule": "Fed. R. Civ. P. 5.2 (Privacy Protection For Filings)",
        "lead_category": "Main Document + Numbered Exhibit Attachments",
    },
    "ca_ccp": {
        "name": "California Superior Court EFSP (CRC 2.100 / 3.1110)",
        "portal_url": "https://www.courts.ca.gov/42512.htm",
        "max_file_mb": 25.0,
        "max_envelope_mb": 35.0,
        "requires_searchable_pdf": True,
        "requires_bookmarks": True,
        "privacy_rule": "Cal. R. Ct. 1.201 (Protection of Privacy)",
        "lead_category": "Lead Pleading (28-Line Format) + Electronic Bookmarked Exhibits",
    },
    "us_univ": {
        "name": "State Court Clerk / Official e-Filing Portal",
        "portal_url": "",
        "max_file_mb": 25.0,
        "max_envelope_mb": 35.0,
        "requires_searchable_pdf": True,
        "requires_bookmarks": False,
        "privacy_rule": "General U.S. Court Privacy Rules (Redact SSN, DOB, Bank/Card Numbers)",
        "lead_category": "Lead Pleading + Separate Numbered Exhibits",
    },
}

SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
CARD_ACCT_RE = re.compile(r"\b(?:\d[ -]?){13,16}\b")
DOCKET_PREFIX_RE = re.compile(r"(?i)(?:case|cause|docket|index|claim)\s*(?:no\.?|number|#|:)?\s*[:#-]?\s*$")
DOCKET_SUFFIX_RE = re.compile(r"(?i)^-(?:cl|cu|cv|fl|cr|pr|sc|ud|bc|pl)(?:-|\b)")
DOB_RE = re.compile(
    r"(?i)\b(?:date\s+of\s+birth|birth\s*date|dob)\s*(?:is|:|#|-)?\s*"
    r"(?:\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}|\d{4}[-/]\d{1,2}[-/]\d{1,2})"
)
LABELED_ACCT_RE = re.compile(
    r"(?i)\b(?:account|routing|acct|ssn)\s*(?:no\.?|number|#|:)?\s*[:#-]?\s*\d{6,17}\b"
)


def _is_court_docket_match(text: str, start: int, end: int) -> bool:
    """Prevent court docket/case numbers (e.g., CA '30-2026-01488211-CL-CL') from false-matching credit cards."""
    before = text[max(0, start - 28):start]
    after = text[end:min(len(text), end + 12)]
    if DOCKET_PREFIX_RE.search(before):
        return True
    if DOCKET_SUFFIX_RE.search(after):
        return True
    # Pattern like 2-digit county + 4-digit year (19xx/20xx) + 6-8 digit seq: 30-2026-01488211
    val = text[start:end].strip()
    if re.match(r"^\d{2}-(?:19|20)\d{2}-\d{6,8}$", val):
        return True
    return False


def _find_card_acct_tokens(text: str) -> list[str]:
    tokens: list[str] = []
    for m in CARD_ACCT_RE.finditer(text):
        if _is_court_docket_match(text, m.start(), m.end()):
            continue
        tokens.append(m.group(0).strip())
    return tokens


def privacy_rule_for_case(case: CaseRecord) -> str:
    profile = PORTAL_PROFILES.get(case.jurisdiction_id, PORTAL_PROFILES["us_univ"])
    proc_id = getattr(case, "proceeding_type", "civil_defense") or "civil_defense"
    if proc_id == "criminal_defense" and case.jurisdiction_id == "fed_frcp":
        return "Fed. R. Crim. P. 49.1 (Criminal Privacy Protection)"
    if proc_id == "criminal_defense" and case.jurisdiction_id == "tx_trcp":
        return "Tex. Code Crim. Proc. & Tex. R. App. P. 9.10 (Criminal Sensitive Data)"
    return str(profile["privacy_rule"])


def scan_pii_text(text: str) -> dict[str, int]:
    return {
        "ssn": len(SSN_RE.findall(text)),
        "card_or_account": len(_find_card_acct_tokens(text)),
        "dob": len(DOB_RE.findall(text)),
        "labeled_account": len(LABELED_ACCT_RE.findall(text)),
    }


def redact_sensitive_text(text: str, privacy_rule: str = "TRCP 21c / FRCP 5.2") -> tuple[str, int]:
    total = 0

    def _sub(pat: re.Pattern[str], repl, s: str) -> str:
        nonlocal total
        out, n = pat.subn(repl, s)
        total += n
        return out

    cleaned = _sub(SSN_RE, f"[REDACTED-SSN ({privacy_rule})]", text)

    def _card_repl(m: re.Match[str]) -> str:
        nonlocal total
        if _is_court_docket_match(cleaned, m.start(), m.end()):
            return m.group(0)
        total += 1
        return f"[REDACTED-ACCT-****{re.sub(r'[^0-9]', '', m.group(0))[-4:]}]"

    cleaned = CARD_ACCT_RE.sub(_card_repl, cleaned)
    cleaned = _sub(DOB_RE, f"[REDACTED-DOB ({privacy_rule})]", cleaned)
    cleaned = _sub(LABELED_ACCT_RE, f"[REDACTED-ACCOUNT ({privacy_rule})]", cleaned)
    return cleaned, total


def _inspect_pdf_bytes(raw: bytes) -> dict[str, Any]:
    try:
        doc = fitz.open(stream=raw, filetype="pdf")
    except Exception:
        return {"pages": 0, "searchable": False, "encrypted": False, "corrupt": True, "text": "", "non_portrait": False}
    try:
        encrypted = bool(doc.is_encrypted)
        if encrypted:
            return {"pages": 0, "searchable": False, "encrypted": True, "corrupt": False, "text": "", "non_portrait": False}
        pages = len(doc)
        texts: list[str] = []
        non_portrait = False
        for page in doc:
            texts.append(page.get_text("text") or "")
            if page.rect.width > page.rect.height + 12:
                non_portrait = True
        joined = "\n".join(texts)
        return {
            "pages": max(1, pages),
            "searchable": len(joined.strip()) >= 15,
            "encrypted": False,
            "corrupt": False,
            "text": joined,
            "non_portrait": non_portrait,
        }
    finally:
        doc.close()


def run_case_efile_preflight(case: CaseRecord, cartridge: dict) -> dict[str, Any]:
    profile = PORTAL_PROFILES.get(case.jurisdiction_id, PORTAL_PROFILES["us_univ"])
    max_file_mb = float(profile["max_file_mb"])
    max_env_mb = float(profile["max_envelope_mb"])

    issues: list[dict[str, str]] = []
    inspected_files: list[dict[str, Any]] = []
    total_bytes = 0
    total_pii_hits = 0

    # 1. Caption & Case Metadata Completeness Checks
    proc_id = getattr(case, "proceeding_type", "civil_defense") or "civil_defense"
    privacy_rule = privacy_rule_for_case(case)

    if "[MISSING:" in case.court_name or not case.court_name.strip():
        issues.append({
            "severity": "WARNING",
            "code": "MISSING_COURT_NAME",
            "message": "Court Name still has a [MISSING] placeholder — update in Judge's Chambers before filing.",
        })
    if "[MISSING:" in case.plaintiff_name or "[MISSING:" in case.defendant_name:
        issues.append({
            "severity": "BLOCKER",
            "code": "MISSING_PARTY_NAMES",
            "message": "Plaintiff or Defendant caption name is incomplete.",
        })
    if proc_id in ("business_litigation", "civil_defense", "civil_plaintiff"):
        party_blob = f"{case.plaintiff_name or ''} {case.defendant_name or ''}".lower()
        if any(tok in party_blob for tok in ("llc", "inc.", "corp.", "corporation", "l.l.c.", " lp")):
            issues.append({
                "severity": "WARNING",
                "code": "ENTITY_COUNSEL_NOTICE",
                "message": "Entity Representation Notice: Business entities (LLC/Corp/LP) generally must appear through a licensed attorney in state and federal courts (verify local small-claims exceptions).",
            })
    if not case.evidence_items:
        issues.append({
            "severity": "WARNING",
            "code": "NO_EXHIBITS",
            "message": "No exhibits are sealed in the Evidence Vault yet.",
        })

    # 2. Exhibit File-Level Inspection (R2 + Local compatible via read_evidence_bytes)
    for ev in case.evidence_items:
        raw_opt = read_evidence_bytes(ev)
        on_disk = raw_opt is not None
        raw = raw_opt or b""
        is_local_only_media = (not on_disk) and ev.mime_type.startswith(("audio/", "video/"))
        size_bytes = len(raw) if on_disk else ev.size_bytes
        size_mb = round(size_bytes / (1024 * 1024), 3)

        # Local-only media receipts (e.g. 340 MB bodycam/deposition video) stay on user's device and are NOT e-filed in PDF envelopes!
        if is_local_only_media:
            issues.append({
                "severity": "WARNING",
                "code": "LOCAL_MEDIA_PHYSICAL_SUBMISSION",
                "message": (
                    f"{ev.bates_number} ({ev.filename}, {size_mb} MB) is a locally hashed media exhibit "
                    f"(not included in electronic PDF envelope). Submit playable USB/disc + written transcript per court rules."
                ),
            })
            inspected_files.append({
                "bates_number": ev.bates_number,
                "filename": ev.filename,
                "mime_type": ev.mime_type,
                "size_mb": size_mb,
                "pages": 0,
                "searchable": False,
                "encrypted": False,
                "pii_hits": 0,
                "needs_split": False,
                "split_parts": 0,
                "hash_verified": ev.hash_verified,
                "on_disk": False,
            })
            continue

        total_bytes += size_bytes
        needs_split = (ev.mime_type == "application/pdf") and (size_mb > max_file_mb)
        split_parts = max(1, int((size_mb // max_file_mb) + (1 if size_mb % max_file_mb > 0 else 0))) if needs_split else 1

        searchable = True
        encrypted = False
        pages = 1
        pii_hits = 0

        if on_disk and size_bytes == 0:
            issues.append({
                "severity": "WARNING",
                "code": "EMPTY_FILE",
                "message": f"{ev.bates_number} ({ev.filename}) is an empty 0-byte file. Remove or replace it before filing.",
            })
        elif on_disk and ev.filename.lower().endswith(".pdf") and ev.mime_type != "application/pdf":
            issues.append({
                "severity": "BLOCKER",
                "code": "INVALID_PDF_FORMAT",
                "message": f"{ev.bates_number} ({ev.filename}) has a .pdf name but is not a valid PDF file. Re-export as PDF before filing.",
            })

        if on_disk and ev.mime_type == "application/pdf":
            info = _inspect_pdf_bytes(raw)
            pages = info["pages"]
            searchable = info["searchable"]
            encrypted = info["encrypted"]
            if info.get("corrupt"):
                issues.append({
                    "severity": "BLOCKER",
                    "code": "CORRUPT_PDF",
                    "message": f"{ev.bates_number} ({ev.filename}) appears damaged or unreadable as a PDF. Re-scan or re-export before filing.",
                })
            elif encrypted:
                issues.append({
                    "severity": "BLOCKER",
                    "code": "ENCRYPTED_PDF",
                    "message": f"{ev.bates_number} ({ev.filename}) is password-protected/encrypted. Clerks reject encrypted PDFs.",
                })
            else:
                if not searchable and profile["requires_searchable_pdf"]:
                    issues.append({
                        "severity": "WARNING",
                        "code": "NON_SEARCHABLE_PDF",
                        "message": f"{ev.bates_number} ({ev.filename}) appears image-only (no text layer). Run OCR before filing.",
                    })
                if info["non_portrait"]:
                    issues.append({
                        "severity": "WARNING",
                        "code": "LANDSCAPE_PAGE",
                        "message": f"{ev.bates_number} ({ev.filename}) contains landscape page(s); verify 8.5x11 portrait preference.",
                    })
                counts = scan_pii_text(info["text"])
                pii_hits = sum(counts.values())
        elif on_disk and ev.mime_type.startswith("text/"):
            txt = raw.decode("utf-8", errors="ignore")
            counts = scan_pii_text(txt)
            pii_hits = sum(counts.values())
        elif ev.mime_type.startswith("image/"):
            issues.append({
                "severity": "WARNING",
                "code": "IMAGE_VISUAL_PII_CHECK",
                "message": f"{ev.bates_number} ({ev.filename}): Visually confirm SSN, driver's license, and full bank digits are masked under {privacy_rule}.",
            })
        elif ev.mime_type.startswith(("audio/", "video/")):
            issues.append({
                "severity": "WARNING",
                "code": "MEDIA_EXHIBIT_CHECK",
                "message": f"{ev.bates_number} ({ev.filename}): Electronic portals rarely accept audio/video directly; bring playable copy + written transcript.",
            })

        if pii_hits > 0:
            total_pii_hits += pii_hits
            issues.append({
                "severity": "BLOCKER",
                "code": "UNREDACTED_PII_DETECTED",
                "message": f"{ev.bates_number} ({ev.filename}) contains {pii_hits} unredacted SSN/Account/DOB pattern(s). Redact under {privacy_rule} before e-filing!",
            })

        if needs_split:
            issues.append({
                "severity": "WARNING",
                "code": "OVERSIZED_FILE_SPLIT",
                "message": f"{ev.bates_number} ({ev.filename}) is {size_mb} MB (exceeds {max_file_mb} MB cap) — will auto-split into {split_parts} parts in Envelope ZIP.",
            })

        if not ev.hash_verified:
            issues.append({
                "severity": "BLOCKER",
                "code": "HASH_MISMATCH",
                "message": f"{ev.bates_number} ({ev.filename}) failed client-vs-server SHA-256 verification. Re-upload original file to preserve chain of custody.",
            })

        inspected_files.append({
            "bates_number": ev.bates_number,
            "filename": ev.filename,
            "mime_type": ev.mime_type,
            "size_mb": size_mb,
            "pages": pages,
            "searchable": searchable,
            "encrypted": encrypted,
            "pii_hits": pii_hits,
            "needs_split": needs_split,
            "split_parts": split_parts,
            "hash_verified": ev.hash_verified,
            "on_disk": on_disk,
        })

    total_mb = round(total_bytes / (1024 * 1024), 3)
    if total_mb > max_env_mb:
        issues.append({
            "severity": "WARNING",
            "code": "ENVELOPE_SIZE_EXCEEDED",
            "message": f"Total envelope ({total_mb} MB) exceeds {max_env_mb} MB limit — submit exhibits in a second envelope.",
        })

    blockers = [i for i in issues if i["severity"] == "BLOCKER"]
    warnings = [i for i in issues if i["severity"] == "WARNING"]
    verdict = "CLERK_BLOCKED" if blockers else ("CLERK_WARNING" if warnings else "CLERK_READY")

    from app.services.proceeding_profiles import get_proceeding_profile
    proc = get_proceeding_profile(proc_id)
    lead_cat = (
        profile["lead_category"]
        if proc_id == "civil_defense"
        else f"{proc['primary_action_title']} / Motion / Exhibit List"
    )

    return {
        "verdict": verdict,
        "jurisdiction_id": case.jurisdiction_id,
        "portal_name": profile["name"],
        "portal_url": profile["portal_url"],
        "privacy_rule": privacy_rule,
        "max_file_mb": max_file_mb,
        "max_envelope_mb": max_env_mb,
        "total_envelope_mb": total_mb,
        "blocker_count": len(blockers),
        "warning_count": len(warnings),
        "total_pii_hits": total_pii_hits,
        "issues": issues,
        "files": inspected_files,
        "upload_checklist": [
            f"1. Log into official portal: {profile['name']}" + (f" ({profile['portal_url']})" if profile["portal_url"] else ""),
            f"2. Choose Filing Code / Category: {lead_cat}",
            "3. Upload Lead Document FIRST (replace all [MISSING: ...] placeholders & remove DRAFT header after review).",
            "4. Upload Bates-stamped exhibits as separate Attachments (never exceeding per-file MB cap).",
            f"5. Verify privacy redaction under {privacy_rule}.",
            "6. Copy your official Clerk Envelope / Confirmation Number back into CourtForge to log proof of filing.",
        ],
    }


def redact_pdf_bytes_for_filing(raw_pdf: bytes) -> tuple[bytes, int]:
    """Create a SEPARATE REDACTED_FOR_FILING PDF copy with permanent PyMuPDF black redactions.

    Never alters the original SHA-256 hashed exhibit stored in the private vault.
    """
    try:
        doc = fitz.open(stream=raw_pdf, filetype="pdf")
    except Exception:
        return raw_pdf, 0
    redacted_boxes = 0
    try:
        if doc.is_encrypted:
            return raw_pdf, 0
        for page in doc:
            page_text = page.get_text("text") or ""
            tokens: set[str] = set()
            for pat in (SSN_RE, DOB_RE, LABELED_ACCT_RE):
                for m in pat.finditer(page_text):
                    val = m.group(0).strip()
                    if val:
                        tokens.add(val)
            for tok in _find_card_acct_tokens(page_text):
                if tok:
                    tokens.add(tok)
            if not tokens:
                continue
            for tok in tokens:
                for rect in page.search_for(tok):
                    page.add_redact_annot(rect, fill=(0, 0, 0))
                    redacted_boxes += 1
            page.apply_redactions()
        out_bytes = doc.tobytes(deflate=True)
        return out_bytes, redacted_boxes
    finally:
        doc.close()


def _split_pdf_bytes(raw_pdf: bytes, parts: int) -> list[bytes]:
    src = fitz.open(stream=raw_pdf, filetype="pdf")
    chunks: list[bytes] = []
    try:
        total = len(src)
        per_part = max(1, (total + parts - 1) // parts)
        for idx in range(parts):
            start = idx * per_part
            end = min(total - 1, (idx + 1) * per_part - 1)
            if start > end:
                break
            sub = fitz.open()
            sub.insert_pdf(src, from_page=start, to_page=end)
            chunks.append(sub.tobytes(deflate=True))
            sub.close()
    finally:
        src.close()
    return chunks


def build_efile_envelope_zip(
    db: Session,
    case: CaseRecord,
    cartridge: dict,
    template_id: str = "original_answer",
    include_spanish_summary: bool = True,
) -> tuple[bytes, str, dict[str, Any]]:
    """Build a Ready-to-Upload E-File Envelope .zip containing preflight sheet, lead .docx, PII-redacted filing Binder PDF, and split attachments."""
    preflight = run_case_efile_preflight(case, cartridge)
    docx_bytes, docx_name = generate_draft_docx(case, cartridge, template_id, include_spanish_summary)
    # CRITICAL: E-File Envelope Binder copy MUST apply permanent PII redactions so zero SSN/account leaks enter public filings!
    binder_bytes, binder_name, link_count, binder_sha = compile_clickable_binder_pdf(
        db, case, cartridge, redact_for_filing=True
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        # 00 Upload Order & Preflight Report
        report_lines = [
            "COURTFORGE // READY-TO-UPLOAD E-FILE ENVELOPE GUIDE (DRAFT — NOT FILED)",
            f"Case: {case.case_number} — {case.title}",
            f"Portal Profile: {preflight['portal_name']}",
            f"Official Portal: {preflight['portal_url'] or 'Verify local county court portal'}",
            f"Preflight Verdict: {preflight['verdict']} (Blockers: {preflight['blocker_count']}, Warnings: {preflight['warning_count']})",
            f"Privacy Rule: {preflight['privacy_rule']}",
            f"Clickable Bates Binder Links: {link_count} | Filing Binder SHA-256: {binder_sha}",
            "",
            "--- UPLOAD ORDER ---",
            *preflight["upload_checklist"],
            "",
            "--- PREFLIGHT ISSUES ---",
        ]
        if preflight["issues"]:
            for iss in preflight["issues"]:
                report_lines.append(f"[{iss['severity']}] {iss['code']}: {iss['message']}")
        else:
            report_lines.append("None — all automated checks passed.")

        zf.writestr("00_UPLOAD_ORDER_AND_PREFLIGHT.txt", "\n".join(report_lines))
        zf.writestr(f"01_LEAD_{docx_name}", docx_bytes)
        zf.writestr(f"02_BINDER_{binder_name}", binder_bytes)

        # Include actual stored exhibit attachments via R2-safe read_evidence_bytes (auto-redacting PII copies & splitting oversized PDFs)
        max_bytes = int(preflight["max_file_mb"] * 1024 * 1024)
        redacted_notes: list[str] = []
        for ev in case.evidence_items:
            raw = read_evidence_bytes(ev)
            if raw is None:
                continue
            out_prefix = f"{ev.bates_number}_"
            if ev.mime_type == "application/pdf":
                red_bytes, red_count = redact_pdf_bytes_for_filing(raw)
                if red_count > 0:
                    raw = red_bytes
                    out_prefix = f"REDACTED_FOR_FILING_{ev.bates_number}_"
                    redacted_notes.append(
                        f"{ev.bates_number} ({ev.filename}): Generated separate REDACTED_FOR_FILING copy ({red_count} PII box(es) permanently blacked out in both Binder copy and 03_EXHIBITS/; original vault file untouched)."
                    )
            elif ev.mime_type.startswith("text/"):
                raw_txt = raw.decode("utf-8", errors="ignore")
                red_txt, txt_hits = redact_sensitive_text(raw_txt, preflight["privacy_rule"])
                if txt_hits > 0:
                    raw = red_txt.encode("utf-8")
                    out_prefix = f"REDACTED_FOR_FILING_{ev.bates_number}_"
                    redacted_notes.append(
                        f"{ev.bates_number} ({ev.filename}): Generated separate REDACTED_FOR_FILING text copy ({txt_hits} PII hit(s) scrubbed; original vault file untouched)."
                    )
            if ev.mime_type == "application/pdf" and len(raw) > max_bytes:
                parts = max(2, (len(raw) + max_bytes - 1) // max_bytes)
                for p_idx, chunk in enumerate(_split_pdf_bytes(raw, parts), 1):
                    zf.writestr(f"03_EXHIBITS/{out_prefix}Part{p_idx}of{parts}_{ev.filename}", chunk)
            else:
                zf.writestr(f"03_EXHIBITS/{out_prefix}{ev.filename}", raw)

        if redacted_notes:
            zf.writestr("00_REDACTION_LOG.txt", "AUTOMATIC FILING REDACTION LOG\n\n" + "\n".join(redacted_notes))

    safe_case = sanitize_export_token(case.case_number, "case")
    zip_name = f"EFILE_ENVELOPE_{safe_case}_{case.jurisdiction_id}.zip"
    return buf.getvalue(), zip_name, preflight
