"""Fillable AcroForm PDF Templates Shelf service (Motions & Document Templates).

Stores user-uploaded and starter Texas fillable PDF templates under
`<LOCAL_STORAGE_DIR>/library_templates/`, inspects AcroForm fields with PyMuPDF (`fitz`),
optionally pre-fills matching case caption fields into a non-destructive working copy,
and launches Adobe Acrobat (or system default PDF viewer) on localhost Windows setups.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import fitz  # PyMuPDF

from app.config import settings


ALLOWED_CATEGORIES = {
    "early_threshold",
    "scheduling_case",
    "discovery_evidence",
    "dispositive_trial",
    "post_judgment",
    "companions",
    "motion",
    "pleading",
    "affidavit",
    "order",
    "court_form",
    "uploaded",
}


def _templates_root() -> Path:
    root = Path(settings.local_storage_dir) / "library_templates"
    root.mkdir(parents=True, exist_ok=True)
    return root


def _files_dir() -> Path:
    d = _templates_root() / "files"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _working_dir() -> Path:
    d = _templates_root() / "working"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _manifest_path() -> Path:
    return _templates_root() / "catalog.json"


def _safe_filename(name: str, fallback: str = "template.pdf") -> str:
    base = Path(name or fallback).name
    cleaned = re.sub(r"[^A-Za-z0-9._ -]+", "_", base).strip(" ._")
    if not cleaned:
        cleaned = fallback
    if not cleaned.lower().endswith(".pdf"):
        cleaned = f"{cleaned}.pdf"
    return cleaned[:140]


def inspect_pdf_bytes(raw: bytes) -> dict[str, Any]:
    """Validate PDF bytes and inspect page count + interactive AcroForm widget fields."""
    if not raw or not raw.lstrip()[:5].startswith(b"%PDF-"):
        raise ValueError("Uploaded file is not a valid PDF document.")
    try:
        doc = fitz.open(stream=raw, filetype="pdf")
    except Exception as exc:
        raise ValueError(f"Could not parse PDF file: {exc}") from exc

    try:
        page_count = int(doc.page_count)
        field_names: list[str] = []
        for page in doc:
            widgets = page.widgets()
            if not widgets:
                continue
            for w in widgets:
                fname = (getattr(w, "field_name", None) or "").strip()
                if fname:
                    field_names.append(fname)
                else:
                    field_names.append(f"field_{len(field_names) + 1}")
        return {
            "page_count": page_count,
            "fillable_field_count": len(field_names),
            "is_fillable": len(field_names) > 0,
            "field_names": field_names[:40],
        }
    finally:
        doc.close()


def _add_text_widget(
    page: fitz.Page,
    rect: fitz.Rect,
    field_name: str,
    label: str = "",
    multiline: bool = False,
    fontsize: float = 10.5,
) -> None:
    if label:
        page.insert_text(
            fitz.Point(rect.x0, rect.y0 - 4),
            label,
            fontsize=8.5,
            fontname="helv",
            color=(0.22, 0.25, 0.30),
        )
    w = fitz.Widget()
    w.field_name = field_name
    w.field_type = fitz.PDF_WIDGET_TYPE_TEXT
    w.rect = rect
    w.text_fontsize = fontsize
    w.text_font = "Helv"
    w.border_width = 0.75
    w.border_color = (0.45, 0.50, 0.58)
    w.fill_color = (0.96, 0.97, 0.99)
    if multiline:
        w.field_flags = fitz.PDF_TX_FIELD_IS_MULTILINE
    page.add_widget(w)


def _add_checkbox_widget(
    page: fitz.Page,
    rect: fitz.Rect,
    field_name: str,
    label: str,
) -> None:
    w = fitz.Widget()
    w.field_name = field_name
    w.field_type = fitz.PDF_WIDGET_TYPE_CHECKBOX
    w.rect = rect
    w.border_width = 0.9
    w.border_color = (0.3, 0.35, 0.42)
    w.fill_color = (0.97, 0.98, 1.0)
    page.add_widget(w)
    page.insert_text(
        fitz.Point(rect.x1 + 6, rect.y1 - 2),
        label,
        fontsize=9.5,
        fontname="helv",
        color=(0.12, 0.14, 0.18),
    )


def _draw_tx_caption_block(page: fitz.Page, doc_heading: str, rule_sub: str) -> float:
    """Draw a clean Texas 8.5x11 caption header with interactive AcroForm fields. Returns next Y."""
    page.insert_text(fitz.Point(54, 46), "CAUSE NO.", fontsize=10, fontname="hebo")
    _add_text_widget(page, fitz.Rect(122, 34, 300, 52), "cause_number")

    # Left party box & right court box (standard Texas split caption)
    _add_text_widget(page, fitz.Rect(54, 72, 290, 92), "plaintiff_name", "PLAINTIFF(S):")
    page.insert_text(fitz.Point(54, 108), "v.", fontsize=10.5, fontname="hebo")
    _add_text_widget(page, fitz.Rect(54, 124, 290, 144), "defendant_name", "DEFENDANT(S):")

    # Vertical section symbols
    for sy in (78, 96, 114, 132, 150):
        page.insert_text(fitz.Point(306, sy), "§", fontsize=11, fontname="helv")

    _add_text_widget(page, fitz.Rect(330, 72, 558, 92), "court_name", "IN THE COURT OF TEXAS:")
    _add_text_widget(page, fitz.Rect(330, 116, 558, 136), "county_name", "COUNTY, TEXAS:")

    page.draw_line(fitz.Point(54, 162), fitz.Point(558, 162), color=(0.25, 0.28, 0.33), width=0.8)

    # Centered title
    page.insert_textbox(
        fitz.Rect(54, 170, 558, 196),
        doc_heading,
        fontsize=13,
        fontname="hebo",
        align=fitz.TEXT_ALIGN_CENTER,
    )
    page.insert_textbox(
        fitz.Rect(54, 194, 558, 210),
        rule_sub,
        fontsize=8.5,
        fontname="helv",
        color=(0.35, 0.38, 0.44),
        align=fitz.TEXT_ALIGN_CENTER,
    )
    return 224.0


def _build_tx_general_motion_pdf(out_path: Path) -> None:
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)  # US Letter 8.5 x 11
    y = _draw_tx_caption_block(
        page,
        "TEXAS CIVIL MOTION TEMPLATE (FILLABLE)",
        "Editable AcroForm PDF · TRCP 21, 21a, 21c & 57 · File Proposed Order as a Separate PDF",
    )
    _add_text_widget(page, fitz.Rect(54, y + 12, 558, y + 32), "motion_title", "MOTION TITLE (e.g., Motion for Continuance / Motion to Compel):")
    _add_text_widget(page, fitz.Rect(54, y + 54, 558, y + 204), "facts_and_grounds", "1. FACTUAL BACKGROUND & SPECIFIC GROUNDS (Plain Facts + Rule Citation):", multiline=True)
    _add_text_widget(page, fitz.Rect(54, y + 226, 558, y + 286), "relief_requested", "2. PRAYER / SPECIFIC RELIEF REQUESTED FROM THE COURT:", multiline=True)
    _add_text_widget(page, fitz.Rect(54, y + 308, 558, y + 350), "certificate_of_conference", "3. CERTIFICATE OF CONFERENCE (TRCP 191.2 / Local Rules — Date & Outcome):", multiline=True)

    # Signature Block (TRCP 57)
    sy = y + 374
    page.insert_text(fitz.Point(54, sy), "RESPECTFULLY SUBMITTED (TRCP 57 Pro Se Signature Block):", fontsize=9.5, fontname="hebo")
    _add_text_widget(page, fitz.Rect(54, sy + 18, 295, sy + 36), "signer_name", "Printed Name:")
    _add_text_widget(page, fitz.Rect(315, sy + 18, 558, sy + 36), "signer_email", "Required e-Service Email (TRCP 57):")
    _add_text_widget(page, fitz.Rect(54, sy + 52, 295, sy + 70), "signer_address", "Mailing Address:")
    _add_text_widget(page, fitz.Rect(315, sy + 52, 558, sy + 70), "signer_phone", "Telephone Number:")

    # Certificate of Service (TRCP 21a)
    cy = sy + 94
    page.insert_text(fitz.Point(54, cy), "CERTIFICATE OF SERVICE (TRCP 21a):", fontsize=9.5, fontname="hebo")
    _add_checkbox_widget(page, fitz.Rect(54, cy + 10, 68, cy + 24), "served_efile", "Served via eFileTexas Electronic Service Manager")
    _add_checkbox_widget(page, fitz.Rect(320, cy + 10, 334, cy + 24), "served_mail", "Served via Mail / Email / Hand Delivery")
    _add_text_widget(page, fitz.Rect(54, cy + 40, 220, cy + 58), "service_date", "Date Served:")
    _add_text_widget(page, fitz.Rect(240, cy + 40, 558, cy + 58), "served_party", "Opposing Party / Counsel Served:")

    doc.save(str(out_path))
    doc.close()


def _build_tx_unsworn_declaration_pdf(out_path: Path) -> None:
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    y = _draw_tx_caption_block(
        page,
        "TEXAS UNSWORN DECLARATION (NO NOTARY REQUIRED)",
        "Tex. Civ. Prac. & Rem. Code § 132.001 · Personal-Knowledge Sworn Statement Under Penalty of Perjury",
    )
    _add_text_widget(page, fitz.Rect(54, y + 12, 558, y + 32), "declarant_name", "DECLARANT FULL NAME:")
    _add_text_widget(
        page,
        fitz.Rect(54, y + 54, 558, y + 324),
        "declaration_facts",
        "SWORN STATEMENT OF PERSONAL-KNOWLEDGE FACTS (Numbered Paragraphs; Reference Exhibits EX-0001, etc.):",
        multiline=True,
    )

    jy = y + 346
    page.insert_text(fitz.Point(54, jy), "STATUTORY JURAT (Tex. Civ. Prac. & Rem. Code § 132.001(d)):", fontsize=9.5, fontname="hebo")
    _add_text_widget(page, fitz.Rect(54, jy + 20, 315, jy + 38), "jurat_name", "My full name is:")
    _add_text_widget(page, fitz.Rect(335, jy + 20, 558, jy + 38), "jurat_dob", "Date of Birth (check TRCP 21c):")
    _add_text_widget(page, fitz.Rect(54, jy + 56, 558, jy + 74), "jurat_address", "My address (Street, City, State, Zip, Country):")
    page.insert_textbox(
        fitz.Rect(54, jy + 82, 558, jy + 106),
        "I declare under penalty of perjury that the foregoing is true and correct.",
        fontsize=10,
        fontname="hebo",
    )
    _add_text_widget(page, fitz.Rect(54, jy + 118, 290, jy + 136), "executed_county", "Executed in County, State of Texas:")
    _add_text_widget(page, fitz.Rect(310, jy + 118, 430, jy + 136), "executed_date", "Date Signed:")
    _add_text_widget(page, fitz.Rect(445, jy + 118, 558, jy + 136), "declarant_signature", "Declarant Signature (/s/):")

    doc.save(str(out_path))
    doc.close()


def _build_tx_proposed_order_pdf(out_path: Path) -> None:
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    y = _draw_tx_caption_block(
        page,
        "PROPOSED ORDER (SEPARATE PDF FOR JUDGE SIGNATURE)",
        "eFileTexas Rule: Always Submit Proposed Orders as a Separate PDF — Never Merged Inside a Motion",
    )
    _add_text_widget(page, fitz.Rect(54, y + 14, 558, y + 34), "order_title", "ORDER TITLE (e.g., Order Granting Motion for Continuance):")
    _add_text_widget(
        page,
        fitz.Rect(54, y + 58, 558, y + 230),
        "order_terms",
        "IT IS ORDERED, ADJUDGED, AND DECREED THAT:",
        multiline=True,
    )
    _add_checkbox_widget(page, fitz.Rect(54, y + 252, 68, y + 266), "order_granted", "GRANTED")
    _add_checkbox_widget(page, fitz.Rect(180, y + 252, 194, y + 266), "order_denied", "DENIED")
    _add_checkbox_widget(page, fitz.Rect(300, y + 252, 314, y + 266), "order_granted_part", "GRANTED IN PART")

    _add_text_widget(page, fitz.Rect(54, y + 300, 260, y + 320), "signed_date", "SIGNED ON (Date left blank for Judge):")
    page.draw_line(fitz.Point(300, y + 356), fitz.Point(558, y + 356), color=(0.15, 0.18, 0.22), width=1.0)
    page.insert_text(fitz.Point(360, y + 370), "JUDGE PRESIDING", fontsize=10, fontname="hebo")

    doc.save(str(out_path))
    doc.close()


def _build_tx_business_records_affidavit_pdf(out_path: Path) -> None:
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    y = _draw_tx_caption_block(
        page,
        "BUSINESS RECORDS AFFIDAVIT / DECLARATION",
        "Tex. R. Evid. 902(10) & 803(6) · Serve on Opposing Party at Least 14 Days Before Trial",
    )
    _add_text_widget(page, fitz.Rect(54, y + 14, 340, y + 34), "custodian_name", "CUSTODIAN OF RECORDS / QUALIFIED WITNESS NAME:")
    _add_text_widget(page, fitz.Rect(360, y + 14, 558, y + 34), "business_name", "BUSINESS / ORGANIZATION NAME:")
    _add_text_widget(page, fitz.Rect(54, y + 58, 220, y + 78), "attached_pages", "EXACT PAGE COUNT ATTACHED:")
    _add_text_widget(page, fitz.Rect(240, y + 58, 558, y + 78), "exhibit_label", "EXHIBIT LABEL(S) (e.g., EX-0001 through EX-0004):")
    _add_text_widget(
        page,
        fitz.Rect(54, y + 102, 558, y + 250),
        "records_description",
        "DESCRIPTION OF REGULAR-COURSE BUSINESS RECORDS (Invoices, Receipts, Ledgers, Repair Orders):",
        multiline=True,
    )
    page.insert_textbox(
        fitz.Rect(54, y + 266, 558, y + 332),
        "The attached records are kept in the regular course of business, made at or near the time of the event "
        "by a person with knowledge, and are exact duplicates of the originals (Tex. R. Evid. 902(10)(B)). "
        "I declare under penalty of perjury under Tex. Civ. Prac. & Rem. Code § 132.001 that the foregoing is true and correct.",
        fontsize=9.2,
        fontname="helv",
    )
    _add_text_widget(page, fitz.Rect(54, y + 356, 290, y + 376), "signer_name", "Custodian Signature (/s/) / Printed Name:")
    _add_text_widget(page, fitz.Rect(310, y + 356, 558, y + 376), "signed_date", "Date Executed & County, Texas:")

    doc.save(str(out_path))
    doc.close()


BUILTIN_STARTERS = [
    {
        "id": "builtin_tx_motion_fillable",
        "title": "Texas Civil Motion Template (Fillable PDF)",
        "category": "motion",
        "rule_citation": "TRCP 21, 21a, 21c & 57",
        "description": "General Texas civil motion form with interactive Acrobat fields for caption, grounds, prayer, conference, signature block, and TRCP 21a service.",
        "filename": "TX_Civil_Motion_Fillable_Template.pdf",
        "builder": _build_tx_general_motion_pdf,
    },
    {
        "id": "builtin_tx_unsworn_decl_fillable",
        "title": "Texas Unsworn Declaration (No-Notary Fillable PDF)",
        "category": "affidavit",
        "rule_citation": "Tex. Civ. Prac. & Rem. Code § 132.001",
        "description": "Sworn personal-knowledge statement with statutory § 132.001 jurat fields that open cleanly in Adobe Acrobat.",
        "filename": "TX_Unsworn_Declaration_CPRC_132_001.pdf",
        "builder": _build_tx_unsworn_declaration_pdf,
    },
    {
        "id": "builtin_tx_proposed_order_fillable",
        "title": "Texas Proposed Order (Separate PDF Rule)",
        "category": "order",
        "rule_citation": "eFileTexas Separate-PDF Standard",
        "description": "Standalone Proposed Order PDF with caption, GRANTED/DENIED checkboxes, and Judge signature line.",
        "filename": "TX_Proposed_Order_Fillable_Template.pdf",
        "builder": _build_tx_proposed_order_pdf,
    },
    {
        "id": "builtin_tx_business_records_902_fillable",
        "title": "Business Records Affidavit (Self-Authentication)",
        "category": "affidavit",
        "rule_citation": "Tex. R. Evid. 902(10) & 803(6)",
        "description": "Fillable custodian declaration for self-authenticating invoices, receipts, and account records (serve 14+ days before trial).",
        "filename": "TX_Business_Records_Affidavit_TRE_902_10.pdf",
        "builder": _build_tx_business_records_affidavit_pdf,
    },
]


def _load_manifest() -> list[dict[str, Any]]:
    path = _manifest_path()
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _save_manifest(items: list[dict[str, Any]]) -> None:
    path = _manifest_path()
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(items, indent=2), encoding="utf-8")
    tmp.replace(path)


def ensure_builtin_templates() -> list[dict[str, Any]]:
    """Return stored templates cleanly; no temporary placeholder templates are auto-seeded."""
    items = _load_manifest()
    # Clean up any legacy temporary builtin starters so the shelf holds only user-approved/uploaded templates
    cleaned = [it for it in items if it.get("source") == "user_upload"]
    if len(cleaned) != len(items):
        _save_manifest(cleaned)
    return cleaned


def find_adobe_acrobat_executable() -> str | None:
    """Locate Adobe Acrobat / Acrobat Reader executable on Windows if installed."""
    if sys.platform != "win32":
        for name in ("acroread", "Acrobat"):
            found = shutil.which(name)
            if found:
                return found
        return None

    # 1. Check Windows Registry App Paths (most reliable across custom installs)
    try:
        import winreg  # type: ignore

        for subkey in (
            r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\Acrobat.exe",
            r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\AcroRd32.exe",
        ):
            for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
                try:
                    with winreg.OpenKey(hive, subkey) as key:
                        val, _ = winreg.QueryValueEx(key, None)
                        if val and Path(str(val).strip('"')).exists():
                            return str(val).strip('"')
                except OSError:
                    continue
    except Exception:
        pass

    # 2. Check standard Adobe Acrobat & Acrobat Reader paths
    candidates = [
        r"C:\Program Files\Adobe\Acrobat DC\Acrobat\Acrobat.exe",
        r"C:\Program Files (x86)\Adobe\Acrobat DC\Acrobat\Acrobat.exe",
        r"C:\Program Files\Adobe\Acrobat Reader DC\Reader\AcroRd32.exe",
        r"C:\Program Files (x86)\Adobe\Acrobat Reader DC\Reader\AcroRd32.exe",
        r"C:\Program Files\Adobe\Acrobat\Acrobat.exe",
        r"C:\Program Files (x86)\Adobe\Acrobat\Acrobat.exe",
    ]
    for cand in candidates:
        if Path(cand).exists():
            return cand

    for exe in ("Acrobat.exe", "AcroRd32.exe"):
        found = shutil.which(exe)
        if found:
            return found

    return None


def list_library_templates() -> dict[str, Any]:
    items = ensure_builtin_templates()
    # Put user-uploaded templates first (newest first), followed by built-in starters
    user_items = [it for it in items if it.get("source") == "user_upload"]
    builtin_items = [it for it in items if it.get("source") != "user_upload"]
    user_items.sort(key=lambda x: str(x.get("created_at") or ""), reverse=True)
    acrobat_exe = find_adobe_acrobat_executable()
    return {
        "templates": user_items + builtin_items,
        "acrobat_detected": bool(acrobat_exe),
        "acrobat_name": Path(acrobat_exe).name if acrobat_exe else None,
        "storage_dir": str(_files_dir()),
    }


def get_template_record(template_id: str) -> dict[str, Any] | None:
    items = ensure_builtin_templates()
    for it in items:
        if str(it.get("id")) == template_id:
            return it
    return None


def get_template_file_path(record: dict[str, Any]) -> Path:
    return _files_dir() / str(record.get("stored_name") or record.get("filename"))


def save_uploaded_template(
    filename: str,
    raw: bytes,
    title: str = "",
    category: str = "uploaded",
    rule_citation: str = "",
    description: str = "",
) -> dict[str, Any]:
    if len(raw) > settings.max_upload_bytes:
        raise ValueError(f"PDF exceeds maximum upload size ({settings.max_upload_bytes // (1024 * 1024)} MB).")

    meta = inspect_pdf_bytes(raw)
    clean_name = _safe_filename(filename, "uploaded_template.pdf")
    tid = f"tpl_{uuid.uuid4().hex[:12]}"
    stored_name = f"{tid}_{clean_name}"
    dest = _files_dir() / stored_name
    dest.write_bytes(raw)

    cat = (category or "uploaded").strip().lower()
    if cat not in ALLOWED_CATEGORIES:
        cat = "uploaded"

    display_title = (title or "").strip() or Path(clean_name).stem.replace("_", " ").replace("-", " ").strip()
    rec = {
        "id": tid,
        "title": display_title[:160],
        "category": cat,
        "rule_citation": (rule_citation or "").strip()[:120],
        "description": (
            (description or "").strip()[:400]
            or (
                f"User-uploaded fillable PDF template ({meta['fillable_field_count']} Acrobat fields across {meta['page_count']} page(s))."
                if meta["is_fillable"]
                else f"User-uploaded PDF template ({meta['page_count']} page(s)) ready to open in Adobe Acrobat."
            )
        ),
        "filename": clean_name,
        "stored_name": stored_name,
        "size_bytes": len(raw),
        "page_count": meta["page_count"],
        "fillable_field_count": meta["fillable_field_count"],
        "is_fillable": meta["is_fillable"],
        "field_names": meta["field_names"],
        "source": "user_upload",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    items = ensure_builtin_templates()
    items.append(rec)
    _save_manifest(items)
    return rec


def delete_uploaded_template(template_id: str) -> bool:
    items = ensure_builtin_templates()
    target = next((it for it in items if str(it.get("id")) == template_id), None)
    if not target:
        return False
    if target.get("source") != "user_upload":
        raise ValueError("Built-in starter templates cannot be deleted.")

    file_path = get_template_file_path(target)
    if file_path.exists():
        try:
            file_path.unlink()
        except OSError:
            pass
    remaining = [it for it in items if str(it.get("id")) != template_id]
    _save_manifest(remaining)
    return True


def _clean_case_val(val: str | None) -> str:
    s = (val or "").strip()
    if not s or "[MISSING" in s:
        return ""
    return s


def build_working_pdf_copy(
    record: dict[str, Any],
    case_fields: dict[str, str] | None = None,
    case_tag: str = "working",
) -> Path:
    """Create a non-destructive editable copy of a template PDF, pre-filling matching AcroForm fields."""
    src_path = get_template_file_path(record)
    if not src_path.exists():
        raise FileNotFoundError("Template PDF file is missing from storage.")

    safe_tag = re.sub(r"[^A-Za-z0-9_-]+", "_", case_tag or "working").strip("_") or "working"
    out_name = f"{safe_tag}_{record['filename']}"
    out_path = _working_dir() / out_name

    if not case_fields:
        shutil.copy2(src_path, out_path)
        return out_path

    # Pre-fill matching AcroForm fields while keeping every field editable in Adobe Acrobat
    doc = fitz.open(str(src_path))
    try:
        # Map flexible field name aliases so even user-uploaded Texas PDFs get helpful prefills
        norm_values = {k.lower(): _clean_case_val(v) for k, v in case_fields.items() if _clean_case_val(v)}
        filled_any = False
        for page in doc:
            widgets = page.widgets()
            if not widgets:
                continue
            for w in widgets:
                if w.field_type != fitz.PDF_WIDGET_TYPE_TEXT:
                    continue
                fname = (w.field_name or "").strip().lower()
                if not fname:
                    continue
                val = norm_values.get(fname, "")
                if not val:
                    if "cause" in fname or "docket" in fname or "case_no" in fname or "case no" in fname:
                        val = norm_values.get("cause_number", "")
                    elif "plaintiff" in fname or "petitioner" in fname:
                        val = norm_values.get("plaintiff_name", "")
                    elif "defendant" in fname or "respondent" in fname:
                        val = norm_values.get("defendant_name", "")
                    elif "county" in fname:
                        val = norm_values.get("county_name", "")
                    elif "court" in fname:
                        val = norm_values.get("court_name", "")
                    elif "signer" in fname or "declarant" in fname or "jurat_name" in fname:
                        val = norm_values.get("signer_name", "")
                if val:
                    w.field_value = val
                    w.update()
                    filled_any = True
        doc.save(str(out_path))
    finally:
        doc.close()

    if not out_path.exists():
        shutil.copy2(src_path, out_path)
    return out_path


def launch_pdf_in_acrobat(pdf_path: Path) -> dict[str, Any]:
    """Launch a local PDF directly in Adobe Acrobat if installed, else default OS PDF viewer."""
    acrobat_exe = find_adobe_acrobat_executable()
    abs_path = str(pdf_path.resolve())

    if acrobat_exe:
        subprocess.Popen([acrobat_exe, abs_path], close_fds=True)
        return {
            "opened": True,
            "launcher": "adobe_acrobat",
            "launcher_label": f"Adobe Acrobat ({Path(acrobat_exe).name})",
            "file_path": abs_path,
        }

    if sys.platform == "win32" and hasattr(os, "startfile"):
        os.startfile(abs_path)  # type: ignore[attr-defined]
        return {
            "opened": True,
            "launcher": "system_default_pdf",
            "launcher_label": "Windows Default PDF Viewer (set Adobe Acrobat as default for .pdf)",
            "file_path": abs_path,
        }

    return {
        "opened": False,
        "launcher": "download_only",
        "launcher_label": "Browser PDF Download",
        "file_path": abs_path,
    }
