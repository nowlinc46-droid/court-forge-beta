"""Deterministic Exhibit Fact Scanner & Pre-Filing Missing-Fields Auditor.

Zero AI chatbot and zero external-bot prompt harness:
1. Exhibit Fact Scanner: deterministically extracts dates, dollar amounts, PII flags, and a proposed
   Timeline entry from uploaded PDFs/text (with optional Vision OCR fallback when GEMINI_API_KEY is set).
2. Missing-Fields Auditor: lists every [MISSING: ...] gap deterministically before compiling or filing.
"""
from __future__ import annotations

from datetime import datetime
import re
import struct
from typing import Any

import pymupdf as fitz

from app.db.models import CaseRecord, EvidenceItem
from app.services.case_truth import build_case_truth
from app.services.efile_preflight import DOB_RE, redact_sensitive_text, scan_pii_text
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
CASE_NO_RE = re.compile(
    r"\b(?:cause|case|docket|claim|index)(?:\s*/\s*(?:cause|case|docket|claim|index))?\s*(?:no\.?|number|id|#)?\s*[:#]\s*([A-Z0-9:./-]{4,36})"
    r"|\b(?:cause|case|docket|claim|index)\s+(?:no\.?|number|#)\s+([A-Z0-9:./-]{4,36})",
    re.IGNORECASE,
)
COURT_LINE_RE = re.compile(
    r"\b((?:in\s+the\s+[^\n]{6,90}(?:court|tribunal|hearings|appeals)[^\n]{0,40})"
    r"|(?:(?:superior|supreme|district|county|justice|circuit|municipal|u\.s\.\s+district|united\s+states\s+district)\s+court[^\n]{0,90})"
    r"|(?:(?:social\s+security\s+administration|office\s+of\s+hearings\s+operations|board\s+of\s+veterans['’]?\s+appeals)[^\n]{0,70}))",
    re.IGNORECASE,
)
HEADER_DATE_LINE_RE = re.compile(
    r"(?im)^[ \t]*(?:date|dated|report\s+date|decision\s+date|notice\s+date|issued|filed|effective\s+date)\s*[:#-]?\s*([^\n]{6,40})$"
)
DIVISION_LINE_RE = re.compile(
    r"(?im)^[ \t]*((?:unlimited|limited|small\s+claims|family|criminal|misdemeanor|felony)\s+(?:civil\s+)?(?:division|department|jurisdiction|court)[^\n]{0,40})$"
)


def _normalize_date_to_iso(raw: str) -> str | None:
    s = raw.strip().replace(",", "")
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%B %d %Y", "%b %d %Y"):
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            continue
    return None


EXIF_DT_RE = re.compile(rb"\b((?:19|20)\d{2}):(0[1-9]|1[0-2]):(0[1-9]|[12]\d|3[01]) ([01]\d|2[0-3]):([0-5]\d):([0-5]\d)\b")
EXIF_TZ_RE = re.compile(rb"([+-](?:0\d|1[0-4]):[0-5]\d)")
FNAME_SCREENSHOT_DT_RE = re.compile(r"(?:^|[^0-9])((?:19|20)\d{2})(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])[-_T ]([01]\d|2[0-3])([0-5]\d)([0-5]\d)")


def extract_image_exif_metadata(raw: bytes, mime_type: str, filename: str = "") -> dict[str, str]:
    """Deterministic zero-dependency EXIF metadata reader for PNG (eXIf/tEXt/iTXt) & JPEG (APP1).

    Extracts ONLY capture timestamp + optional device string — NEVER invents dates and NEVER
    treats a screenshot capture date as the date a text message inside the image was sent.
    """
    exif_blob = b""
    try:
        if mime_type == "image/png" or raw.startswith(b"\x89PNG\r\n\x1a\n"):
            pos = 8
            while pos + 8 <= len(raw):
                length, ctype = struct.unpack(">I4s", raw[pos:pos + 8])
                if pos + 12 + length > len(raw):
                    break
                if ctype in (b"eXIf", b"tEXt", b"iTXt"):
                    exif_blob += b"\n" + raw[pos + 8:pos + 8 + length]
                pos += 12 + length
                if ctype == b"IEND":
                    break
        elif mime_type == "image/jpeg" or raw.startswith(b"\xff\xd8"):
            pos = 2
            while pos + 4 <= len(raw) and raw[pos] == 0xFF:
                marker = raw[pos + 1]
                if marker == 0xDA:  # Start of Scan (image data)
                    break
                if marker in (0xD8, 0xD9, 0x01) or (0xD0 <= marker <= 0xD7):
                    pos += 2
                    continue
                seg_len = struct.unpack(">H", raw[pos + 2:pos + 4])[0]
                if seg_len < 2 or pos + 2 + seg_len > len(raw):
                    break
                if marker == 0xE1:  # APP1 (Exif / XMP)
                    exif_blob += b"\n" + raw[pos + 4:pos + 2 + seg_len]
                pos += 2 + seg_len
    except Exception:
        exif_blob = b""

    captured_at = ""
    date_iso = ""
    device = ""
    source = ""

    if exif_blob:
        m_dt = EXIF_DT_RE.search(exif_blob)
        if m_dt:
            yr, mo, dy, hr, mn, sc = [p.decode("ascii") for p in m_dt.groups()]
            date_iso = f"{yr}-{mo}-{dy}"
            tz_m = EXIF_TZ_RE.search(exif_blob)
            tz_str = f" {tz_m.group(1).decode('ascii')}" if tz_m else ""
            captured_at = f"{date_iso} {hr}:{mn}:{sc}{tz_str}"
            source = "exif"
        # Extract recognizable OS / phone / camera tag (e.g. Android, Apple, iPhone, Samsung, Pixel, Canon)
        for token in re.findall(rb"[A-Za-z][A-Za-z0-9 _.-]{3,32}", exif_blob):
            s_tok = token.decode("ascii", errors="ignore").strip()
            low_t = s_tok.lower()
            if any(k in low_t for k in ("android", "iphone", "apple", "samsung", "pixel", "motorola", "oneplus", "canon", "nikon", "sony", "ios")):
                device = s_tok
                break

    if not captured_at and filename:
        fm = FNAME_SCREENSHOT_DT_RE.search(filename)
        if fm:
            yr, mo, dy, hr, mn, sc = fm.groups()
            date_iso = f"{yr}-{mo}-{dy}"
            captured_at = f"{date_iso} {hr}:{mn}:{sc}"
            source = "filename"

    return {
        "exif_captured_at": captured_at,
        "exif_date_iso": date_iso,
        "exif_device": device,
        "exif_source": source,
    }


def scan_exhibit_facts(
    item: EvidenceItem,
    gemini_api_key: str | None = None,
    privacy_rule: str = "TRCP 21c / FRCP 5.2",
) -> dict[str, Any]:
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
    exif_meta: dict[str, str] = {"exif_captured_at": "", "exif_date_iso": "", "exif_device": "", "exif_source": ""}
    if item.mime_type == "application/pdf":
        try:
            doc = fitz.open(stream=raw, filetype="pdf")
        except Exception:
            return {
                "bates_number": item.bates_number,
                "filename": item.filename,
                "mode": "corrupt_pdf",
                "doc_kind": "Unreadable / Damaged PDF",
                "suggested_source": "my_proof",
                "case_number_hint": "",
                "court_hint": "",
                "extracted_dates": [],
                "extracted_amounts": [],
                "pii_counts": {},
                "pii_total": 0,
                "excerpt": "This PDF file looks damaged or unreadable. Re-save or re-scan it as a normal PDF and upload it again.",
                "needs_vision_ocr": False,
                "suggested_timeline": None,
            }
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
    elif item.mime_type == "message/rfc822" or item.filename.lower().endswith(".eml"):
        from app.services.email_extractor import parse_eml_bytes

        parsed_eml = parse_eml_bytes(raw)
        text = parsed_eml.get("readable_text") or ""
    elif item.mime_type.startswith("text/") or item.filename.lower().endswith((".txt", ".csv", ".md")):
        text = raw.decode("utf-8", errors="ignore")
    elif item.mime_type.startswith("image/"):
        needs_ocr = True
        exif_meta = extract_image_exif_metadata(raw, item.mime_type, item.filename)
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

    # Exclude DOB-matched dates so a minor's birthday NEVER becomes EX-### event_date or leaks into redacted Binders!
    dob_iso_dates: set[str] = set()
    for dob_chunk in DOB_RE.findall(text):
        for rx in (DATE_ISO_RE, DATE_US_RE, DATE_TEXT_RE):
            for dm in rx.findall(dob_chunk):
                iso_d = _normalize_date_to_iso(dm)
                if iso_d:
                    dob_iso_dates.add(iso_d)

    header_dates: list[str] = []
    for hline in HEADER_DATE_LINE_RE.findall(text[:2500]):
        for rx in (DATE_ISO_RE, DATE_US_RE, DATE_TEXT_RE):
            for hm in rx.findall(hline):
                iso_h = _normalize_date_to_iso(hm)
                if iso_h and iso_h not in dob_iso_dates and iso_h not in header_dates:
                    header_dates.append(iso_h)

    found_dates: list[str] = []
    for rx in (DATE_ISO_RE, DATE_US_RE, DATE_TEXT_RE):
        for m in rx.findall(text):
            iso = _normalize_date_to_iso(m)
            if iso and iso not in dob_iso_dates and iso not in found_dates:
                found_dates.append(iso)
    found_dates.sort()
    # Put labeled header dates first so demand letters/reports stamp their issue date instead of old historical prose dates
    ordered_dates = header_dates + [d for d in found_dates if d not in header_dates]

    amounts = list(dict.fromkeys(MONEY_RE.findall(text)))[:10]
    safe_text, _ = redact_sensitive_text(text, privacy_rule=privacy_rule)
    excerpt = re.sub(r"\s+", " ", safe_text).strip()[:320]
    if needs_ocr and not excerpt:
        if exif_meta["exif_captured_at"]:
            src_lbl = "EXIF metadata" if exif_meta["exif_source"] == "exif" else "filename timestamp"
            dev_part = f" ({exif_meta['exif_device']})" if exif_meta["exif_device"] else ""
            excerpt = (
                f"Image captured {exif_meta['exif_captured_at']}{dev_part} per {src_lbl}. "
                "No selectable text layer — for screenshots of text messages, verify the actual message date separately."
            )
        else:
            excerpt = "Photo or scanned image detected with no selectable text. Add the document date and a short note manually if needed."

    # Strict Provenance: NEVER invent today's upload date when the file itself contains no date!
    best_date = ordered_dates[0] if ordered_dates else (item.event_date or "")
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

    low_name = (item.filename or "").lower()
    low_all = (low_name.replace("_", " ").replace("-", " ") + " " + text[:1500]).lower()
    is_receipt_or_invoice = any(k in low_name for k in ("receipt", "invoice", "statement", "ledger", "bill", "photo"))
    if any(
        k in low_all
        for k in (
            "notice of decision",
            "alj decision",
            "rating decision",
            "notice of right to sue",
            "right to sue",
            "order of",
            "final judgment",
            "determination",
        )
    ):
        doc_kind = "Court / Agency Decision Notice"
        suggested_source = "court_clerk"
    elif (not is_receipt_or_invoice) and re.search(
        r"\b(?:summons|citation|original\s+petition|complaint|indictment)\b", low_all
    ):
        doc_kind = "Court Summons / Opening Pleading"
        suggested_source = "court_clerk"
    elif any(k in low_all for k in ("file-stamped", "filed stamp", "envelope #", "original answer")):
        doc_kind = "Filed Court Pleading / Receipt"
        suggested_source = "court_clerk"
    elif any(k in low_all for k in ("notice to vacate", "demand", "police report", "incident report")):
        doc_kind = "Opposing Notice / Official Report"
        suggested_source = "opposing_side"
    else:
        doc_kind = "Supporting Record / Proof"
        suggested_source = "my_proof"

    case_no_match = CASE_NO_RE.search(text)
    case_no_hint = ""
    if case_no_match:
        case_no_hint = (case_no_match.group(1) or case_no_match.group(2) or "").strip(" .,;:")
    court_match = COURT_LINE_RE.search(text)
    court_hint = re.sub(r"\s+", " ", court_match.group(1)).strip() if court_match else ""
    if court_hint:
        div_match = DIVISION_LINE_RE.search(text[:1200])
        if div_match:
            div_txt = re.sub(r"\s+", " ", div_match.group(1)).strip()
            if div_txt.lower() not in court_hint.lower():
                court_hint = f"{court_hint} — {div_txt}"

    return {
        "bates_number": item.bates_number,
        "filename": item.filename,
        "mode": "gemini_vision_ocr" if ocr_used else ("vision_ocr_needed" if needs_ocr else "deterministic_text_extract"),
        "doc_kind": doc_kind,
        "suggested_source": suggested_source,
        "case_number_hint": case_no_hint,
        "court_hint": court_hint,
        "extracted_dates": ordered_dates[:8],
        "extracted_amounts": amounts,
        "pii_counts": pii_counts,
        "pii_total": pii_total,
        "excerpt": excerpt,
        "needs_vision_ocr": needs_ocr,
        "exif_captured_at": exif_meta["exif_captured_at"],
        "exif_date_iso": exif_meta["exif_date_iso"],
        "exif_device": exif_meta["exif_device"],
        "exif_source": exif_meta["exif_source"],
        "suggested_timeline": suggested,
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
            "action": "Open Judge's Chambers and save the official Court Name (pick your Court Tier: Justice, County Court at Law, District, Limited, or Unlimited).",
        })
    elif case.jurisdiction_id == "ca_ccp" and proc["id"] in ("civil_defense", "civil_plaintiff", "business_litigation"):
        cl = (case.court_name or "").lower()
        if not any(k in cl for k in ("unlimited", "limited", "small claims")):
            gaps.append({
                "room": "judge",
                "field": "California Court Tier (Limited vs. Unlimited)",
                "action": "Open Judge's Chambers and pick Limited Civil, Unlimited Civil, or Small Claims so appeal deadlines compute accurately.",
            })
    if "[MISSING:" in (case.judge_name or ""):
        gaps.append({
            "room": "judge",
            "field": "Assigned Presiding Judge",
            "action": "Open Judge's Chambers and enter your assigned Judge (or Hearing Officer / ALJ) once assigned.",
        })
    # Only flag Date Served when the active track + state computes a pre-judgment defendant Answer clock
    party_role = getattr(case, "party_role", "defendant") or "defendant"
    uses_answer_clock = (
        case.jurisdiction_id != "us_univ"
        and (proc["id"] == "civil_defense" or (proc["id"] == "business_litigation" and party_role != "plaintiff"))
    )
    if (
        truth.served_date_iso is None
        and not case.judgment_entered
        and uses_answer_clock
    ):
        gaps.append({
            "room": "podium_deadlines",
            "field": "Date Served / Notice Date",
            "action": "Open Deadlines & Next Step (or Clerk's Office) and set Date Served so statutory calendar deadlines compute automatically.",
        })
    if case.judgment_entered and truth.judgment_date_iso is None:
        gaps.append({
            "room": "appeals",
            "field": "Final Judgment Date",
            "action": "Open Appeals & Records and record the exact date the Judgment / Decision was entered.",
        })
    if truth.counts.evidence_sealed == 0:
        gaps.append({
            "room": "podium_vault",
            "field": "Case Exhibits",
            "action": "Drop your first PDF or photo into My Case Vault to seal EX-001 with dual SHA-256 verification.",
        })
    if truth.counts.timeline_events == 0:
        gaps.append({
            "room": "podium_vault",
            "field": "Plotted Chronology",
            "action": "Open My Case Vault and click '🔍 Re-Read' on an exhibit (or open Timeline & Facts) to log your first dated event.",
        })

    return {
        "gap_count": len(gaps),
        "proceeding_name": proc["name"],
        "truth_hash": truth.consistency.truth_hash,
        "gaps": gaps,
    }
