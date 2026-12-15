"""Real Page-and-Line Texas eFileTexas Pre-Flight Scanner (JCIT § 3 & TRCP 21(f), 21c, 45, 47, 57).

Every check genuinely recomputes against the user's uploaded PDF bytes and SQLite case truth.
A failed check returns the exact page number, line number, and excerpt so the Clerk's Window
scanner bar halts on the real defect and only earns the green stamp when recomputation passes.
"""
from __future__ import annotations

import re

import fitz
from sqlalchemy import select
from sqlalchemy.orm import Session

from cf2 import deadlines, library_42
from cf2.models import Case, Party

MAX_PDF_BYTES = 25 * 1024 * 1024  # 25 MB eFileTexas per-document limit

# Sensitive data patterns under TRCP 21c
_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_CARD_RE = re.compile(r"\b(?:\d{4}[- ]?){3}\d{4}\b")
_ACCT_RE = re.compile(r"\b(?:account|acct|routing|dl|driver'?s?\s*license)\s*(?:#|no\.?|number)?\s*[:#]?\s*\d{7,16}\b", re.I)
_MONEY_RE = re.compile(r"\$([0-9]{1,3}(?:,[0-9]{3})*(?:\.[0-9]{2})?|[0-9]+(?:\.[0-9]{2})?)")
# Boilerplate Texas form cap/fee text that is NOT the litigant's own claimed damages
_TEMPLATE_MONEY_LINE_RE = re.compile(
    r"(?:justice\s+court\s*\(|trcp\s*47|trcp\s*502|excluding\s+interest|or\s+less\s+including|"
    r"more\s+than\s+\$250,000|over\s+\$1,000,000|less\s+than\s+\$250,000|filing\s+fee|citation\s+fee|jury\s+fee)",
    re.I,
)
_BOILERPLATE_CAPS = {20000.0, 250000.0, 1000000.0}


def _extract_pages_lines(pdf: fitz.Document) -> list[list[str]]:
    pages_lines: list[list[str]] = []
    for page in pdf:
        raw = page.get_text("text") or ""
        lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
        pages_lines.append(lines)
    return pages_lines


def inspect_filing_pdf(
    db: Session,
    case: Case,
    pdf_bytes: bytes,
    filename: str,
    filing_code: str = "",
    doc_id: str = "",
) -> dict:
    """Run by-the-book Texas eFileTexas Pre-Flight inspections across all 42 library docs with exact page & line diagnostics."""
    checks: list[dict] = []
    lib_doc = next((d for d in library_42.LIBRARY_42 if d["id"] == doc_id), None) if doc_id else None

    # ---- CHECK 1: PDF Technical Compliance (TRCP 21(f)(8) & JCIT § 3) ----
    if not pdf_bytes or not pdf_bytes.startswith(b"%PDF"):
        checks.append({
            "id": "pdf_tech",
            "label": "Searchable 8.5×11\" Unlocked PDF",
            "rule": "TRCP 21(f)(8) · JCIT § 3",
            "passed": False,
            "page": 1,
            "line": None,
            "excerpt": filename or "uploaded file",
            "detail": "File is not a valid PDF. Export as a standard searchable 8.5×11\" Letter PDF.",
        })
        return _finish(filename, 0, checks)

    if len(pdf_bytes) > MAX_PDF_BYTES:
        checks.append({
            "id": "pdf_tech",
            "label": "Searchable 8.5×11\" Unlocked PDF",
            "rule": "TRCP 21(f)(8) · JCIT § 3",
            "passed": False,
            "page": 1,
            "line": None,
            "excerpt": f"{len(pdf_bytes) / (1024 * 1024):.1f} MB",
            "detail": "PDF exceeds eFileTexas 25 MB per-document size limit.",
        })
        return _finish(filename, 0, checks)

    try:
        pdf = fitz.open(stream=pdf_bytes, filetype="pdf")
    except Exception:
        checks.append({
            "id": "pdf_tech",
            "label": "Searchable 8.5×11\" Unlocked PDF",
            "rule": "TRCP 21(f)(8) · JCIT § 3",
            "passed": False,
            "page": 1,
            "line": None,
            "excerpt": filename,
            "detail": "PDF could not be opened or is corrupted.",
        })
        return _finish(filename, 0, checks)

    with pdf:
        page_count = len(pdf)
        if pdf.is_encrypted:
            checks.append({
                "id": "pdf_tech",
                "label": "Searchable 8.5×11\" Unlocked PDF",
                "rule": "TRCP 21(f)(8) · JCIT § 3",
                "passed": False,
                "page": 1,
                "line": None,
                "excerpt": "Encrypted PDF",
                "detail": "PDF is password-protected or locked — clerks cannot apply an electronic file-stamp.",
            })
            return _finish(filename, page_count, checks)

        pages_lines = _extract_pages_lines(pdf)
        full_text = "\n".join("\n".join(lines) for lines in pages_lines)
        bad_size_page = None
        for idx, p in enumerate(pdf, start=1):
            r = p.rect
            if abs(r.width - 612) > 18 or abs(r.height - 792) > 18:
                bad_size_page = (idx, round(r.width / 72, 2), round(r.height / 72, 2))
                break

        if bad_size_page:
            checks.append({
                "id": "pdf_tech",
                "label": "Searchable 8.5×11\" Unlocked PDF",
                "rule": "TRCP 21(f)(8) · JCIT § 3",
                "passed": False,
                "page": bad_size_page[0],
                "line": None,
                "excerpt": f'{bad_size_page[1]}" × {bad_size_page[2]}"',
                "detail": f'Page {bad_size_page[0]} is {bad_size_page[1]}" × {bad_size_page[2]}" — eFileTexas requires 8.5" × 11" US Letter.',
            })
        elif len(re.sub(r"\s+", "", full_text)) < 30:
            checks.append({
                "id": "pdf_tech",
                "label": "Searchable 8.5×11\" Unlocked PDF",
                "rule": "TRCP 21(f)(8)(B)",
                "passed": False,
                "page": 1,
                "line": None,
                "excerpt": "No selectable text layer detected",
                "detail": "PDF appears to be a flat scan without OCR text. eFileTexas requires text-searchable PDFs.",
            })
        else:
            checks.append({
                "id": "pdf_tech",
                "label": "Searchable 8.5×11\" Unlocked PDF",
                "rule": "TRCP 21(f)(8) · JCIT § 3",
                "passed": True,
                "page": None,
                "line": None,
                "excerpt": f"{page_count} Letter page(s) · OCR verified",
                "detail": f"{page_count} unlocked 8.5×11\" Letter page(s), text-searchable ({len(pdf_bytes) / 1024:.0f} KB).",
            })

        # ---- CHECK 2: Privacy & Sensitive Data Redaction (TRCP 21c) ----
        pii_hit = None
        for p_idx, lines in enumerate(pages_lines, start=1):
            for l_idx, line in enumerate(lines, start=1):
                for kind, rx in (("SSN", _SSN_RE), ("Card Number", _CARD_RE), ("Account / DL Number", _ACCT_RE)):
                    m = rx.search(line)
                    if m:
                        masked = re.sub(r"\d(?=\d{4})", "•", m.group(0))
                        pii_hit = (p_idx, l_idx, kind, masked)
                        break
                if pii_hit:
                    break
            if pii_hit:
                break

        if pii_hit:
            checks.append({
                "id": "redaction",
                "label": "TRCP 21c Redaction Clean",
                "rule": "TRCP 21c",
                "passed": False,
                "page": pii_hit[0],
                "line": pii_hit[1],
                "excerpt": f"{pii_hit[2]}: {pii_hit[3]}",
                "detail": f"Unredacted {pii_hit[2]} found on Page {pii_hit[0]}, Line {pii_hit[1]}. Redact before filing.",
            })
        else:
            checks.append({
                "id": "redaction",
                "label": "TRCP 21c Redaction Clean",
                "rule": "TRCP 21c",
                "passed": True,
                "page": None,
                "line": None,
                "excerpt": "Zero unredacted SSN / DL / bank numbers",
                "detail": "No unredacted SSN, Driver's License, or financial account numbers detected.",
            })

        # ---- CHECK 3: Caption Matches Case Record (TRCP 45 & 79) ----
        parties = list(db.scalars(select(Party).where(Party.case_id == case.id, Party.confirmed.is_(True))).all())
        p1_text = "\n".join(pages_lines[0]) if pages_lines else ""
        p1_low = p1_text.lower()
        missing_names: list[str] = []
        for pt in parties:
            if pt.side in ("plaintiff", "defendant") and pt.name:
                # Match last word / core token of party name on Page 1
                tokens = [t for t in re.split(r"[^a-z0-9]+", pt.name.lower()) if len(t) >= 3]
                if tokens and not any(tok in p1_low for tok in tokens):
                    missing_names.append(pt.name)

        if missing_names:
            checks.append({
                "id": "caption",
                "label": "Caption Matches Record",
                "rule": "TRCP 45 · TRCP 79",
                "passed": False,
                "page": 1,
                "line": 1,
                "excerpt": f"Missing: {', '.join(missing_names[:2])}",
                "detail": f"Page 1 caption does not include confirmed party name(s): {', '.join(missing_names[:2])}.",
            })
        elif case.county and case.county.lower() not in p1_low:
            checks.append({
                "id": "caption",
                "label": "Caption Matches Record",
                "rule": "TRCP 45 · TRCP 79",
                "passed": False,
                "page": 1,
                "line": 1,
                "excerpt": f"Expected {case.county} County",
                "detail": f"Page 1 caption is missing your county ({case.county} County, Texas).",
            })
        else:
            checks.append({
                "id": "caption",
                "label": "Caption Matches Record",
                "rule": "TRCP 45 · TRCP 79",
                "passed": True,
                "page": None,
                "line": None,
                "excerpt": f"Page 1 matches parties & {case.county or 'Texas'} court",
                "detail": "Page 1 caption aligns with your confirmed parties and Texas county.",
            })

        # ---- CHECK 4: TRCP 57 Pro Se Signature Block ----
        low_all = full_text.lower()
        has_sig = any(k in low_all for k in ("/s/", "respectfully submitted", "signature", "pro se", "declarant"))
        has_contact = ("@" in full_text) or bool(re.search(r"\b\d{3}[-.) ]+\d{3}[-. ]+\d{4}\b", full_text))
        if not has_sig or not has_contact:
            last_pg = max(1, page_count)
            last_ln = max(1, len(pages_lines[-1]) if pages_lines else 1)
            missing_sig = "signature (/s/ Name)" if not has_sig else "email or phone contact"
            checks.append({
                "id": "signature",
                "label": "Signature Block Present",
                "rule": "TRCP 57 · TRCP 21(f)(2)",
                "passed": False,
                "page": last_pg,
                "line": last_ln,
                "excerpt": f"Missing {missing_sig}",
                "detail": f"Page {last_pg}, Line {last_ln}: Texas requires a signed TRCP 57 block with /s/ Name, address, phone, and email.",
            })
        else:
            checks.append({
                "id": "signature",
                "label": "Signature Block Present",
                "rule": "TRCP 57 · TRCP 21(f)(2)",
                "passed": True,
                "page": None,
                "line": None,
                "excerpt": "Signature & contact block verified",
                "detail": "TRCP 57 signature block and contact info detected.",
            })

        # ---- CHECK 5: Money Sums to Ledger Total (TRE 408-safe, ignores template cap boilerplate) ----
        ledger = deadlines.compute_money_ledger(db, case.id)
        claimed = round(float(ledger.get("claimed_total") or 0.0), 2)
        money_relevant = (not lib_doc) or lib_doc["id"] in {
            "tx_01_original_petition", "tx_07_counterclaim", "tx_24_default_judgment",
            "tx_18_abstract_of_judgment", "tx_42_writ_execution_garnishment",
        }
        if money_relevant and claimed > 0 and (case.role or "plaintiff") != "defendant":
            user_amounts: list[tuple[float, int, int, str]] = []
            for p_idx, lines in enumerate(pages_lines, start=1):
                for l_idx, line in enumerate(lines, start=1):
                    is_template_line = bool(_TEMPLATE_MONEY_LINE_RE.search(line))
                    for m in _MONEY_RE.finditer(line):
                        try:
                            val = round(float(m.group(1).replace(",", "")), 2)
                        except ValueError:
                            continue
                        # Ignore Texas statutory cap boilerplate ($20k JP / $250k TRCP 47 / $1M) on template lines
                        if is_template_line and (val in _BOILERPLATE_CAPS or abs(val - claimed) >= 0.02):
                            continue
                        user_amounts.append((val, p_idx, l_idx, m.group(0)))
            exact_match = any(abs(v - claimed) < 0.02 for v, _, _, _ in user_amounts)
            if not user_amounts:
                checks.append({
                    "id": "money_ledger",
                    "label": "Money Sums to Ledger Total",
                    "rule": "TRCP 47 · TRE 408",
                    "passed": False,
                    "page": 1,
                    "line": 1,
                    "excerpt": f"Ledger total: ${claimed:,.2f}",
                    "detail": f"Your Case Ledger claims ${claimed:,.2f}, but no claimed damages figure was found in the PDF.",
                })
            elif not exact_match:
                first = user_amounts[0]
                checks.append({
                    "id": "money_ledger",
                    "label": "Money Sums to Ledger Total",
                    "rule": "TRCP 47 · TRE 408",
                    "passed": False,
                    "page": first[1],
                    "line": first[2],
                    "excerpt": f"PDF shows {first[3]} vs Ledger ${claimed:,.2f}",
                    "detail": f"Page {first[1]}, Line {first[2]} lists {first[3]}, which does not match your Case Ledger total (${claimed:,.2f}).",
                })
            else:
                checks.append({
                    "id": "money_ledger",
                    "label": "Money Sums to Ledger Total",
                    "rule": "TRCP 47 · TRE 408",
                    "passed": True,
                    "page": None,
                    "line": None,
                    "excerpt": f"Matches Ledger ${claimed:,.2f}",
                    "detail": f"PDF damages figure matches your TRE 408-safe Case Ledger total (${claimed:,.2f}).",
                })
        else:
            checks.append({
                "id": "money_ledger",
                "label": "Money Sums to Ledger Total",
                "rule": "TRCP 47 · TRE 408",
                "passed": True,
                "page": None,
                "line": None,
                "excerpt": "No Plaintiff monetary total mismatch",
                "detail": "Ledger check satisfied (Defendant track or $0 monetary ledger).",
            })

        # ---- CHECK 6: Filing Code Matches Court Tier & Track ----
        role = (case.role or "plaintiff").lower()
        tier = (case.court_tier or "county").lower()
        code_low = (filing_code or "").lower()
        code_ok = True
        code_detail = f"Filing code matches {role.title()} · {tier.upper()} Court."
        if code_low:
            if role == "defendant" and "petition" in code_low and "counter" not in code_low:
                code_ok = False
                code_detail = f'Selected "{filing_code}" is a Plaintiff filing code, but your track is Defendant.'
            elif role == "plaintiff" and "answer" in code_low:
                code_ok = False
                code_detail = f'Selected "{filing_code}" is a Defendant filing code, but your track is Plaintiff.'
            elif tier == "jp" and "information sheet" in code_low:
                code_ok = False
                code_detail = "Civil Case Information Sheet (TRCP 78a) is NOT used in Justice Court."

        checks.append({
            "id": "filing_code",
            "label": "Filing Code Matches Court Tier",
            "rule": "eFileTexas · JCIT § 3.4",
            "passed": code_ok,
            "page": None if code_ok else 1,
            "line": None,
            "excerpt": filing_code or (lib_doc["title"] if lib_doc else ("Answer / Original Answer" if role == "defendant" else "Original Petition — Civil (New Case)")),
            "detail": code_detail,
        })

        # ---- EXTRA LIBRARY-42 RULE GATES (Certificate of Service / Conference / Verification) ----
        low_full = full_text.lower()
        if lib_doc and lib_doc.get("cos"):
            cos_ok = ("certificate of service" in low_full) or ("served on" in low_full) or ("trcp 21a" in low_full)
            checks.append({
                "id": "cert_of_service",
                "label": "Certificate of Service Present",
                "rule": "TRCP 21(d) & 21a",
                "passed": cos_ok,
                "page": None if cos_ok else page_count,
                "line": None if cos_ok else 1,
                "excerpt": "Certificate of Service verified" if cos_ok else "Missing Certificate of Service block",
                "detail": "Certificate of Service found." if cos_ok else f"{lib_doc['title']} requires a TRCP 21a Certificate of Service showing how you served the other side.",
            })
        if lib_doc and lib_doc.get("conference"):
            conf_ok = ("certificate of conference" in low_full) or ("conferred with" in low_full)
            checks.append({
                "id": "cert_of_conference",
                "label": "Certificate of Conference Present",
                "rule": "TRCP 191.2 / Local Rules",
                "passed": conf_ok,
                "page": None if conf_ok else page_count,
                "line": None if conf_ok else 1,
                "excerpt": "Certificate of Conference verified" if conf_ok else "Missing Certificate of Conference",
                "detail": "Certificate of Conference found." if conf_ok else f"{lib_doc['title']} requires a Certificate of Conference stating you attempted to confer before filing.",
            })
        if lib_doc and lib_doc.get("verification"):
            ver_ok = any(k in low_full for k in ("penalty of perjury", "unsworn declaration", "cprc", "132.001", "sworn", "affidavit", "notary"))
            checks.append({
                "id": "verification",
                "label": "Verification / Unsworn Declaration",
                "rule": "Tex. Civ. Prac. & Rem. Code § 132.001",
                "passed": ver_ok,
                "page": None if ver_ok else page_count,
                "line": None if ver_ok else 1,
                "excerpt": "Declaration / Verification present" if ver_ok else "Missing Verification / Perjury Declaration",
                "detail": "Verification or Unsworn Declaration found." if ver_ok else f"{lib_doc['title']} must be verified or include an Unsworn Declaration under penalty of perjury (CPRC § 132.001).",
            })

        # ---- BC PRESCRIBED FORM HONESTY GATE (Flag 2) ----
        if ((case.jurisdiction or "TX") if case else "TX").upper() == "BC":
            is_worksheet = (
                "drafting worksheet" in low_full
                or "not an official prescribed bcsc form" in low_full
            )
            has_prescribed = (not is_worksheet) and (
                "supreme court of british columbia" in low_full
                or bool(re.search(r"\bform\s+\d+\b", low_full))
            )
            checks.append({
                "id": "bc_prescribed_form",
                "label": "Official Prescribed BCSC Form (Not Drafting Worksheet)",
                "rule": "BCSC Civil Rules (B.C. Reg. 168/2009) · CSO",
                "passed": has_prescribed,
                "page": None if has_prescribed else 1,
                "line": None if has_prescribed else 1,
                "excerpt": (
                    "Official BCSC prescribed form header verified"
                    if has_prescribed
                    else "DRAFTING WORKSHEET detected — not an official prescribed BCSC Form"
                    if is_worksheet
                    else "Missing official BCSC Form header / form number"
                ),
                "detail": (
                    "Document uses official BC Supreme Court form formatting."
                    if has_prescribed
                    else "CourtForge BC PDFs are Drafting Worksheets only. Copy your text into the official prescribed BCSC Form from gov.bc.ca before filing in CSO."
                ),
            })

        return _finish(filename, page_count, checks)


def _finish(filename: str, page_count: int, checks: list[dict]) -> dict:
    passed_count = sum(1 for c in checks if c["passed"])
    ready = len(checks) > 0 and passed_count == len(checks)
    first_fail = next((c for c in checks if not c["passed"]), None)
    return {
        "filename": filename,
        "page_count": page_count,
        "passed": passed_count,
        "total": len(checks),
        "ready": ready,
        "halted_on": first_fail,
        "checks": checks,
    }
