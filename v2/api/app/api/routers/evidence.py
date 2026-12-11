"""Evidence Vault routes: upload, Auto-Read intake, media manifest, metadata update, scan, delete."""
from __future__ import annotations

import io
import json
from pathlib import Path
import zipfile
from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import load_owned_case_or_404, serialize_case, validate_linked_bates
from app.config import settings
from app.db.database import get_db
from app.db.models import EvidenceItem
from app.schemas import (
    AttachTranscriptRequest,
    CaseDetailOut,
    EvidenceItemOut,
    EvidenceUpdateRequest,
    MediaReceiptCreate,
    UpdateTranscriptTextRequest,
)
from app.services.ai_helpers import scan_exhibit_facts
from app.services.auth_service import get_current_user_id
from app.services.case_index_fts import delete_exhibit_from_fts, update_exhibit_origin_in_fts
from app.services.discovery_engine import generate_proposals_for_upload
from app.services.efile_preflight import privacy_rule_for_case
from app.services.email_extractor import parse_eml_bytes
from app.services.matrix_orchestrator import ingest_and_index_exhibit
from app.services.evidence_vault import (
    DuplicateEvidenceError,
    InvalidEvidenceFileError,
    read_evidence_bytes,
    sanitize_filename,
    store_evidence_file,
    store_media_hash_receipt,
)
from app.services.storage_adapter import get_vault_storage

router = APIRouter(tags=["evidence"])


@router.post("/cases/{case_id}/evidence", response_model=EvidenceItemOut, status_code=201)
async def upload_evidence(
    case_id: str,
    file: UploadFile = File(...),
    sha256_client: str | None = Form(default=None),
    event_date: str = Form(default=""),
    summary: str = Form(default=""),
    allow_duplicate: bool = Form(default=False),
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> EvidenceItemOut:
    case = load_owned_case_or_404(db, case_id, user_id)
    raw = await file.read()
    try:
        item = store_evidence_file(
            db=db,
            case=case,
            filename=file.filename or "evidence.bin",
            payload=raw,
            sha256_client=sha256_client,
            event_date=event_date,
            summary=summary,
            allow_duplicate=allow_duplicate,
        )
    except DuplicateEvidenceError as dup:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "DUPLICATE_EXHIBIT",
                "message": str(dup),
                "existing_bates": dup.existing_bates,
                "existing_filename": dup.existing_filename,
            },
        ) from dup
    except InvalidEvidenceFileError as bad:
        raise HTTPException(
            status_code=422,
            detail={"code": "CORRUPT_PDF", "message": str(bad)},
        ) from bad
    except ValueError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    proposal = scan_exhibit_facts(item, privacy_rule=privacy_rule_for_case(case))
    ingest_and_index_exhibit(db, case, item, raw_bytes=raw, proposal=proposal)
    db.refresh(item)
    return item


@router.post("/cases/{case_id}/evidence/intake", status_code=201)
async def intake_and_autoread_evidence(
    case_id: str,
    file: UploadFile = File(...),
    sha256_client: str | None = Form(default=None),
    event_date: str = Form(default=""),
    allow_duplicate: bool = Form(default=False),
    x_gemini_api_key: str | None = Header(default=None),
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> dict:
    """One-shot Drop -> Seal -> Auto-Read Proposal endpoint for the 1-Click Confirm Card."""
    case = load_owned_case_or_404(db, case_id, user_id)
    raw = await file.read()
    try:
        item = store_evidence_file(
            db=db,
            case=case,
            filename=file.filename or "evidence.bin",
            payload=raw,
            sha256_client=sha256_client,
            event_date=event_date,
            allow_duplicate=allow_duplicate,
        )
    except DuplicateEvidenceError as dup:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "DUPLICATE_EXHIBIT",
                "message": str(dup),
                "existing_bates": dup.existing_bates,
                "existing_filename": dup.existing_filename,
            },
        ) from dup
    except InvalidEvidenceFileError as bad:
        raise HTTPException(
            status_code=422,
            detail={"code": "CORRUPT_PDF", "message": str(bad)},
        ) from bad
    except ValueError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc

    proposal = scan_exhibit_facts(
        item,
        gemini_api_key=x_gemini_api_key,
        privacy_rule=privacy_rule_for_case(case),
    )
    if not item.event_date and proposal.get("extracted_dates"):
        item.event_date = str(proposal["extracted_dates"][0])
        db.commit()
        db.refresh(item)
    index_meta = ingest_and_index_exhibit(
        db, case, item, raw_bytes=raw, proposal=proposal, gemini_api_key=x_gemini_api_key
    )
    db.expire_all()
    reloaded = load_owned_case_or_404(db, case.id, user_id)
    # Skip legacy generic 'Document Discrepancy' spam when Gemini verified extraction already ran!
    queued = (
        {"conflicts_created": 0, "discovery_created": 0}
        if index_meta.get("llm_status") == "ok"
        else generate_proposals_for_upload(db, reloaded, item, proposal)
    )
    db.expire_all()
    fresh_case = serialize_case(load_owned_case_or_404(db, case.id, user_id))
    return {
        "evidence": EvidenceItemOut.model_validate(item).model_dump(),
        "proposal": proposal,
        "index_meta": index_meta,
        "queued_proposals": queued,
        "case": fresh_case.model_dump(),
    }


@router.post("/cases/{case_id}/evidence/media-manifest", status_code=201)
def seal_large_media_manifest(
    case_id: str,
    payload: MediaReceiptCreate,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> dict:
    """Zero-storage chain-of-custody sealing for large local video/audio files (>25 MB)."""
    case = load_owned_case_or_404(db, case_id, user_id)
    try:
        item = store_media_hash_receipt(
            db=db,
            case=case,
            filename=payload.filename,
            mime_type=payload.mime_type,
            size_bytes=payload.size_bytes,
            sha256_client=payload.sha256_client,
            event_date=payload.event_date,
        )
    except DuplicateEvidenceError as dup:
        raise HTTPException(
            status_code=409,
            detail={"code": "DUPLICATE_EXHIBIT", "message": str(dup)},
        ) from dup
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    proposal = scan_exhibit_facts(item)
    db.expire_all()
    fresh_case = serialize_case(load_owned_case_or_404(db, case.id, user_id))
    return {
        "evidence": EvidenceItemOut.model_validate(item).model_dump(),
        "proposal": proposal,
        "case": fresh_case.model_dump(),
    }


@router.patch("/cases/{case_id}/evidence/{evidence_id}", response_model=CaseDetailOut)
def update_evidence_metadata(
    case_id: str,
    evidence_id: str,
    payload: EvidenceUpdateRequest,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    """Update clerical metadata on an exhibit: Draft/Executed tag, paired Transcript link, & Audio/Video timestamps."""
    case = load_owned_case_or_404(db, case_id, user_id)
    item = db.scalar(
        select(EvidenceItem).where(EvidenceItem.id == evidence_id, EvidenceItem.case_id == case.id)
    )
    if not item:
        raise HTTPException(status_code=404, detail="Evidence item not found.")
    if payload.doc_status is not None:
        item.doc_status = payload.doc_status
    if payload.event_date is not None:
        item.event_date = payload.event_date.strip()
    if payload.linked_transcript_bates is not None:
        ref = validate_linked_bates(case, payload.linked_transcript_bates)
        if ref == item.bates_number:
            raise HTTPException(status_code=422, detail="An exhibit cannot link to itself as a transcript.")
        item.linked_transcript_bates = ref
    if payload.media_timestamps is not None:
        item.media_timestamps_json = json.dumps([t.model_dump() for t in payload.media_timestamps])
    if payload.trial_exhibit_label is not None:
        item.trial_exhibit_label = payload.trial_exhibit_label.strip()[:24]
    if payload.source_origin is not None:
        item.source_origin = payload.source_origin
        update_exhibit_origin_in_fts(db, item.id, payload.source_origin)
    if payload.foundation_basis is not None:
        item.foundation_basis = payload.foundation_basis.strip()[:160]
    if payload.admission_status is not None:
        item.admission_status = payload.admission_status
    db.commit()
    db.expire_all()
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))


@router.post("/cases/{case_id}/evidence/{evidence_id}/scan")
def scan_exhibit(
    case_id: str,
    evidence_id: str,
    x_gemini_api_key: str | None = Header(default=None),
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> dict:
    case = load_owned_case_or_404(db, case_id, user_id)
    item = db.scalar(
        select(EvidenceItem).where(EvidenceItem.id == evidence_id, EvidenceItem.case_id == case.id)
    )
    if not item:
        raise HTTPException(status_code=404, detail="Evidence item not found.")
    return scan_exhibit_facts(
        item,
        gemini_api_key=x_gemini_api_key,
        privacy_rule=privacy_rule_for_case(case),
    )


@router.get("/cases/{case_id}/evidence/{evidence_id}/original")
def view_original_evidence(
    case_id: str,
    evidence_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> Response:
    """Return the untouched original sealed bytes for inline browser viewing (strictly owner-scoped)."""
    case = load_owned_case_or_404(db, case_id, user_id)
    item = db.scalar(
        select(EvidenceItem).where(EvidenceItem.id == evidence_id, EvidenceItem.case_id == case.id)
    )
    if not item:
        raise HTTPException(status_code=404, detail="Evidence item not found.")
    raw = read_evidence_bytes(item)
    if raw is None:
        raise HTTPException(
            status_code=404,
            detail="This large media exhibit was sealed locally on your device only (original file is not stored on the server).",
        )
    safe_dl = sanitize_filename(item.filename)
    return Response(
        content=raw,
        media_type=item.mime_type or "application/octet-stream",
        headers={
            "Content-Disposition": f'inline; filename="{safe_dl}"',
            "X-Content-Type-Options": "nosniff",
            "X-CourtForge-SHA256": item.sha256_server,
        },
    )


@router.get("/cases/{case_id}/evidence/{evidence_id}/pdf-meta")
def get_original_pdf_meta(
    case_id: str,
    evidence_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> dict:
    """Return page count for an untouched sealed PDF exhibit so the in-app viewer can paginate reliably."""
    case = load_owned_case_or_404(db, case_id, user_id)
    item = db.scalar(
        select(EvidenceItem).where(EvidenceItem.id == evidence_id, EvidenceItem.case_id == case.id)
    )
    if not item:
        raise HTTPException(status_code=404, detail="Evidence item not found.")
    raw = read_evidence_bytes(item)
    if raw is None:
        raise HTTPException(status_code=404, detail="Original PDF bytes not stored on server.")
    import fitz

    try:
        with fitz.open(stream=raw, filetype="pdf") as doc:
            return {"page_count": len(doc), "bates_number": item.bates_number, "filename": item.filename}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not read PDF pages: {exc}") from exc


@router.get("/cases/{case_id}/evidence/{evidence_id}/page/{page_num}.png")
def render_original_pdf_page_png(
    case_id: str,
    evidence_id: str,
    page_num: int,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> Response:
    """Render a single 1-indexed page of an untouched sealed PDF as a crisp PNG for universal in-app viewing."""
    case = load_owned_case_or_404(db, case_id, user_id)
    item = db.scalar(
        select(EvidenceItem).where(EvidenceItem.id == evidence_id, EvidenceItem.case_id == case.id)
    )
    if not item:
        raise HTTPException(status_code=404, detail="Evidence item not found.")
    raw = read_evidence_bytes(item)
    if raw is None:
        raise HTTPException(status_code=404, detail="Original PDF bytes not stored on server.")
    import fitz

    try:
        with fitz.open(stream=raw, filetype="pdf") as doc:
            if page_num < 1 or page_num > len(doc):
                raise HTTPException(status_code=404, detail=f"Page {page_num} out of range (1..{len(doc)}).")
            page = doc[page_num - 1]
            pix = page.get_pixmap(matrix=fitz.Matrix(1.65, 1.65), alpha=False)
            png_bytes = pix.tobytes("png")
            return Response(
                content=png_bytes,
                media_type="image/png",
                headers={"Cache-Control": "private, max-age=300", "X-Content-Type-Options": "nosniff"},
            )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not render PDF page: {exc}") from exc


@router.post("/cases/{case_id}/evidence/intake-zip", status_code=201)
async def intake_and_split_zip(
    case_id: str,
    file: UploadFile = File(...),
    x_gemini_api_key: str | None = Header(default=None),
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> dict:
    """Auto-separate a dropped .zip bundle (e.g. Google Photos export) into individual SHA-256 sealed exhibits."""
    case = load_owned_case_or_404(db, case_id, user_id)
    raw_zip = await file.read()
    max_zip_bytes = max(settings.max_upload_bytes * 4, 100 * 1024 * 1024)
    if len(raw_zip) > max_zip_bytes:
        raise HTTPException(status_code=413, detail="ZIP archive exceeds maximum allowed size (100 MB).")
    try:
        zf = zipfile.ZipFile(io.BytesIO(raw_zip), "r")
    except zipfile.BadZipFile as exc:
        raise HTTPException(
            status_code=422,
            detail={"code": "INVALID_ZIP", "message": "This file is not a readable ZIP archive."},
        ) from exc

    MAX_FILES = 60
    MAX_TOTAL_UNCOMPRESSED = 120 * 1024 * 1024
    items_out: list[dict] = []
    skipped: list[dict[str, str]] = []
    total_uncompressed = 0
    priv_rule = privacy_rule_for_case(case)

    with zf:
        # Sort by basename so timestamped screenshots (Screenshot_...png) seal in chronological order
        entries = [
            info
            for info in zf.infolist()
            if not info.is_dir()
            and "__MACOSX" not in info.filename
            and not Path(info.filename).name.startswith(".")
        ]
        entries.sort(key=lambda i: Path(i.filename).name.lower())
        if len(entries) > MAX_FILES:
            skipped.append({
                "filename": file.filename or "archive.zip",
                "reason": f"Archive has {len(entries)} files; auto-separated the first {MAX_FILES} files.",
            })
            entries = entries[:MAX_FILES]

        for info in entries:
            base_name = Path(info.filename).name
            if not base_name or base_name.lower().endswith(".zip"):
                skipped.append({"filename": base_name or info.filename, "reason": "Nested ZIP skipped."})
                continue
            if info.file_size > settings.max_upload_bytes:
                skipped.append({"filename": base_name, "reason": "Exceeds 25 MB per-file limit."})
                continue
            if total_uncompressed + info.file_size > MAX_TOTAL_UNCOMPRESSED:
                skipped.append({"filename": base_name, "reason": "Archive uncompressed size limit reached."})
                continue
            try:
                inner_bytes = zf.read(info)
            except Exception:
                skipped.append({"filename": base_name, "reason": "Could not read entry from ZIP."})
                continue
            total_uncompressed += len(inner_bytes)
            try:
                item = store_evidence_file(
                    db=db,
                    case=case,
                    filename=base_name,
                    payload=inner_bytes,
                    sha256_client=None,
                    event_date="",
                    allow_duplicate=False,
                )
            except DuplicateEvidenceError as dup:
                skipped.append({"filename": base_name, "reason": str(dup)})
                continue
            except (InvalidEvidenceFileError, ValueError) as exc:
                skipped.append({"filename": base_name, "reason": str(exc)})
                continue

            proposal = scan_exhibit_facts(item, gemini_api_key=x_gemini_api_key, privacy_rule=priv_rule)
            if not item.event_date and proposal.get("extracted_dates"):
                item.event_date = str(proposal["extracted_dates"][0])
                db.commit()
                db.refresh(item)
            ingest_and_index_exhibit(db, case, item, raw_bytes=inner_bytes, proposal=proposal)
            db.expire_all()
            reloaded = load_owned_case_or_404(db, case.id, user_id)
            generate_proposals_for_upload(db, reloaded, item, proposal)
            items_out.append({
                "evidence": EvidenceItemOut.model_validate(item).model_dump(),
                "proposal": proposal,
            })

            # If an .eml email was inside the ZIP, auto-extract its attachments too!
            if base_name.lower().endswith(".eml"):
                try:
                    parsed_inner_eml = parse_eml_bytes(inner_bytes)
                    for att in parsed_inner_eml.get("attachments", [])[:25]:
                        att_bytes = att["payload"]
                        att_name = att["filename"]
                        if len(att_bytes) > settings.max_upload_bytes or att_name.lower().endswith(".zip"):
                            skipped.append({"filename": att_name, "reason": "Email attachment skipped (size/nested zip)."})
                            continue
                        try:
                            att_item = store_evidence_file(
                                db=db,
                                case=case,
                                filename=att_name,
                                payload=att_bytes,
                                sha256_client=None,
                                event_date=parsed_inner_eml.get("date_iso") or "",
                                summary=f"Attachment extracted from {item.bates_number} ({item.filename}).",
                                allow_duplicate=False,
                            )
                        except DuplicateEvidenceError as dup:
                            skipped.append({"filename": att_name, "reason": str(dup)})
                            continue
                        except (InvalidEvidenceFileError, ValueError) as exc:
                            skipped.append({"filename": att_name, "reason": str(exc)})
                            continue
                        att_prop = scan_exhibit_facts(att_item, gemini_api_key=x_gemini_api_key, privacy_rule=priv_rule)
                        if not att_item.event_date and att_prop.get("extracted_dates"):
                            att_item.event_date = str(att_prop["extracted_dates"][0])
                            db.commit()
                            db.refresh(att_item)
                        ingest_and_index_exhibit(db, case, att_item, raw_bytes=att_bytes, proposal=att_prop)
                        db.expire_all()
                        reloaded_att = load_owned_case_or_404(db, case.id, user_id)
                        generate_proposals_for_upload(db, reloaded_att, att_item, att_prop)
                        items_out.append({
                            "evidence": EvidenceItemOut.model_validate(att_item).model_dump(),
                            "proposal": att_prop,
                        })
                except Exception:
                    pass

    db.expire_all()
    fresh_case = serialize_case(load_owned_case_or_404(db, case.id, user_id))
    return {
        "archive_filename": file.filename or "archive.zip",
        "separated_count": len(items_out),
        "skipped_count": len(skipped),
        "items": items_out,
        "skipped": skipped,
        "case": fresh_case.model_dump(),
    }


@router.post("/cases/{case_id}/evidence/intake-email", status_code=201)
async def intake_email_and_extract_attachments(
    case_id: str,
    file: UploadFile = File(...),
    sha256_client: str | None = Form(default=None),
    x_gemini_api_key: str | None = Header(default=None),
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> dict:
    """Seal an .eml email AND automatically extract every attachment into its own SHA-256 sealed exhibit."""
    case = load_owned_case_or_404(db, case_id, user_id)
    raw_eml = await file.read()
    if len(raw_eml) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="Email file exceeds maximum allowed size (25 MB).")

    parsed = parse_eml_bytes(raw_eml)
    priv_rule = privacy_rule_for_case(case)
    email_summary = (
        f"Email: {parsed['subject'] or '(No Subject)'} | From: {parsed['from'] or 'Unknown'} | "
        f"{len(parsed['attachments'])} attachment(s) extracted."
    )
    try:
        email_item = store_evidence_file(
            db=db,
            case=case,
            filename=file.filename or "email_message.eml",
            payload=raw_eml,
            sha256_client=sha256_client,
            event_date=parsed.get("date_iso") or "",
            summary=email_summary,
            allow_duplicate=False,
        )
    except DuplicateEvidenceError as dup:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "DUPLICATE_EXHIBIT",
                "message": str(dup),
                "existing_bates": dup.existing_bates,
                "existing_filename": dup.existing_filename,
            },
        ) from dup
    except ValueError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc

    email_prop = scan_exhibit_facts(email_item, gemini_api_key=x_gemini_api_key, privacy_rule=priv_rule)
    ingest_and_index_exhibit(db, case, email_item, raw_bytes=raw_eml, proposal=email_prop)
    db.expire_all()
    reloaded = load_owned_case_or_404(db, case.id, user_id)
    generate_proposals_for_upload(db, reloaded, email_item, email_prop)

    items_out: list[dict] = [{
        "evidence": EvidenceItemOut.model_validate(email_item).model_dump(),
        "proposal": email_prop,
    }]
    skipped: list[dict[str, str]] = []

    for att in parsed.get("attachments", [])[:40]:
        att_bytes = att["payload"]
        att_name = att["filename"]
        if not att_bytes:
            skipped.append({"filename": att_name, "reason": "Empty 0-byte attachment skipped."})
            continue
        if len(att_bytes) > settings.max_upload_bytes:
            skipped.append({"filename": att_name, "reason": "Exceeds 25 MB per-file limit."})
            continue
        try:
            att_item = store_evidence_file(
                db=db,
                case=case,
                filename=att_name,
                payload=att_bytes,
                sha256_client=None,
                event_date="",
                summary=f"Attachment extracted from {email_item.bates_number} ({email_item.filename}).",
                allow_duplicate=False,
            )
        except DuplicateEvidenceError as dup:
            skipped.append({"filename": att_name, "reason": str(dup)})
            continue
        except (InvalidEvidenceFileError, ValueError) as exc:
            skipped.append({"filename": att_name, "reason": str(exc)})
            continue

        att_prop = scan_exhibit_facts(att_item, gemini_api_key=x_gemini_api_key, privacy_rule=priv_rule)
        if not att_item.event_date and att_prop.get("extracted_dates"):
            att_item.event_date = str(att_prop["extracted_dates"][0])
            db.commit()
            db.refresh(att_item)
        db.expire_all()
        reloaded_a = load_owned_case_or_404(db, case.id, user_id)
        generate_proposals_for_upload(db, reloaded_a, att_item, att_prop)
        items_out.append({
            "evidence": EvidenceItemOut.model_validate(att_item).model_dump(),
            "proposal": att_prop,
        })

    db.expire_all()
    fresh_case = serialize_case(load_owned_case_or_404(db, case.id, user_id))
    return {
        "email_filename": email_item.filename,
        "email_subject": parsed.get("subject") or "",
        "email_from": parsed.get("from") or "",
        "email_date_iso": parsed.get("date_iso") or "",
        "extracted_attachments": max(0, len(items_out) - 1),
        "skipped_count": len(skipped),
        "items": items_out,
        "skipped": skipped,
        "case": fresh_case.model_dump(),
    }


@router.post("/cases/{case_id}/evidence/{evidence_id}/attach-transcript", status_code=201)
def attach_auto_transcript(
    case_id: str,
    evidence_id: str,
    payload: AttachTranscriptRequest,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> dict:
    """Seal an opt-in auto-generated transcript / OCR text copy as a paired exhibit that feeds the Binder Compiler."""
    case = load_owned_case_or_404(db, case_id, user_id)
    parent = db.scalar(
        select(EvidenceItem).where(EvidenceItem.id == evidence_id, EvidenceItem.case_id == case.id)
    )
    if not parent:
        raise HTTPException(status_code=404, detail="Parent evidence item not found.")

    kind_title = (
        "UNVERIFIED AUTO-TRANSCRIPT (AUDIO / VIDEO)"
        if payload.source_kind == "audio_video"
        else "UNVERIFIED OCR TEXT EXTRACT (IMAGE / SCREENSHOT)"
    )
    header = (
        f"{kind_title} — DRAFT, HUMAN REVIEW REQUIRED BEFORE COURT\n"
        f"Source Exhibit: {parent.bates_number} ({parent.filename})\n"
        f"Source SHA-256: {parent.sha256_server}\n"
        f"Generated Locally By: {payload.model_label}\n"
        "Notice: Review every word against the original recording or image before relying on it in court.\n"
        + ("-" * 72)
        + "\n\n"
    )
    full_txt = (header + payload.transcript_text.strip() + "\n").encode("utf-8")
    stem = Path(parent.filename).stem[:60] or parent.bates_number
    suffix = "_AutoTranscript.txt" if payload.source_kind == "audio_video" else "_OCR_Text.txt"
    tx_name = f"{parent.bates_number}_{stem}{suffix}"

    try:
        tx_item = store_evidence_file(
            db=db,
            case=case,
            filename=tx_name,
            payload=full_txt,
            sha256_client=None,
            event_date=parent.event_date or "",
            summary=(
                f"Auto-generated {'transcript' if payload.source_kind == 'audio_video' else 'OCR text'} "
                f"paired to {parent.bates_number} ({parent.filename}). Human review required."
            ),
            allow_duplicate=True,
        )
    except ValueError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc

    tx_item.doc_status = "draft"
    parent.linked_transcript_bates = tx_item.bates_number
    if payload.timestamps:
        try:
            existing_ts = json.loads(parent.media_timestamps_json or "[]")
        except Exception:
            existing_ts = []
        if not existing_ts:
            parent.media_timestamps_json = json.dumps(
                [t.model_dump() for t in payload.timestamps[:20]]
            )
    db.commit()
    db.refresh(tx_item)

    priv_rule = privacy_rule_for_case(case)
    proposal = scan_exhibit_facts(tx_item, privacy_rule=priv_rule)
    if not tx_item.event_date and proposal.get("extracted_dates"):
        tx_item.event_date = str(proposal["extracted_dates"][0])
        db.commit()
        db.refresh(tx_item)
    ingest_and_index_exhibit(db, case, tx_item, raw_bytes=full_txt, proposal=proposal)
    db.expire_all()
    reloaded = load_owned_case_or_404(db, case.id, user_id)
    generate_proposals_for_upload(db, reloaded, tx_item, proposal)
    db.expire_all()
    fresh_case = serialize_case(load_owned_case_or_404(db, case.id, user_id))
    return {
        "parent_bates": parent.bates_number,
        "evidence": EvidenceItemOut.model_validate(tx_item).model_dump(),
        "proposal": proposal,
        "case": fresh_case.model_dump(),
    }


@router.put("/cases/{case_id}/evidence/{evidence_id}/text", response_model=CaseDetailOut)
def update_transcript_text_exhibit(
    case_id: str,
    evidence_id: str,
    payload: UpdateTranscriptTextRequest,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    """Save human-reviewed edits to a plain-text transcript/OCR exhibit and re-seal its SHA-256 hash cleanly."""
    import hashlib

    case = load_owned_case_or_404(db, case_id, user_id)
    item = db.scalar(
        select(EvidenceItem).where(EvidenceItem.id == evidence_id, EvidenceItem.case_id == case.id)
    )
    if not item:
        raise HTTPException(status_code=404, detail="Evidence item not found.")
    if not (item.mime_type.startswith("text/") or item.filename.lower().endswith(".txt")):
        raise HTTPException(
            status_code=400,
            detail="Inline text editing is only allowed on plain-text transcript/OCR exhibits. Original PDFs, photos, emails, and media remain untouched.",
        )

    raw_bytes = (payload.text.rstrip() + "\n").encode("utf-8")
    if len(raw_bytes) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="Updated transcript exceeds maximum file size.")

    storage = get_vault_storage()
    storage.put_bytes(item.storage_key, raw_bytes, content_type="text/plain; charset=utf-8")
    digest = hashlib.sha256(raw_bytes).hexdigest()
    item.sha256_server = digest
    item.sha256_client = digest
    item.hash_verified = True
    item.size_bytes = len(raw_bytes)
    if payload.mark_reviewed:
        item.doc_status = "executed"
    db.commit()
    db.refresh(item)

    priv_rule = privacy_rule_for_case(case)
    proposal = scan_exhibit_facts(item, privacy_rule=priv_rule)
    db.expire_all()
    reloaded = load_owned_case_or_404(db, case.id, user_id)
    generate_proposals_for_upload(db, reloaded, item, proposal)
    db.expire_all()
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))


@router.delete("/cases/{case_id}/evidence/{evidence_id}", response_model=CaseDetailOut)
def delete_evidence_item(
    case_id: str,
    evidence_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    case = load_owned_case_or_404(db, case_id, user_id)
    item = db.scalar(
        select(EvidenceItem).where(EvidenceItem.id == evidence_id, EvidenceItem.case_id == case.id)
    )
    if not item:
        raise HTTPException(status_code=404, detail="Evidence item not found.")
    # Maintain Invariant 7: detach all references pointing to the deleted exhibit
    for cf in case.conflicts:
        if (cf.linked_bates or "").strip() == item.bates_number:
            cf.linked_bates = ""
    for tl in case.timeline_events:
        if (tl.linked_bates or "").strip() == item.bates_number:
            tl.linked_bates = ""
    for di in case.discovery_items:
        if (di.linked_bates or "").strip() == item.bates_number:
            di.linked_bates = ""
        if (di.source_bates or "").strip() == item.bates_number:
            di.source_bates = ""
    for other_ev in case.evidence_items:
        if (getattr(other_ev, "linked_transcript_bates", "") or "").strip() == item.bates_number:
            other_ev.linked_transcript_bates = ""
    for rel_list in (case.witnesses, case.service_proofs, case.objection_logs, case.ledger_entries):
        for row in rel_list:
            if (getattr(row, "linked_bates", "") or "").strip() == item.bates_number:
                row.linked_bates = ""
    for cl_row in case.claim_elements:
        if (getattr(cl_row, "linked_bates", "") or "").strip() == item.bates_number:
            cl_row.linked_bates = ""
            cl_row.status = "missing"
    for dl in case.deadlines:
        if (getattr(dl, "source_bates", "") or "").strip() == item.bates_number:
            dl.source_bates = ""
    if item.storage_key:
        get_vault_storage().delete_key(item.storage_key)
    delete_exhibit_from_fts(db, item.id)
    db.delete(item)
    db.commit()
    db.expire_all()
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))
