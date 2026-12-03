"""Evidence Vault routes: upload, Auto-Read intake, media manifest, metadata update, scan, delete."""
from __future__ import annotations

import json
from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import load_owned_case_or_404, serialize_case, validate_linked_bates
from app.db.database import get_db
from app.db.models import EvidenceItem
from app.schemas import CaseDetailOut, EvidenceItemOut, EvidenceUpdateRequest, MediaReceiptCreate
from app.services.ai_helpers import scan_exhibit_facts
from app.services.auth_service import get_current_user_id
from app.services.discovery_engine import generate_proposals_for_upload
from app.services.efile_preflight import privacy_rule_for_case
from app.services.evidence_vault import (
    DuplicateEvidenceError,
    InvalidEvidenceFileError,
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
    db.expire_all()
    reloaded = load_owned_case_or_404(db, case.id, user_id)
    queued = generate_proposals_for_upload(db, reloaded, item, proposal)
    db.expire_all()
    fresh_case = serialize_case(load_owned_case_or_404(db, case.id, user_id))
    return {
        "evidence": EvidenceItemOut.model_validate(item).model_dump(),
        "proposal": proposal,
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
    db.delete(item)
    db.commit()
    db.expire_all()
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))
