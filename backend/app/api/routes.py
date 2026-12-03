"""REST API routes for CourtForge Online (Pro Se Edition v1)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.database import get_db
from app.db.models import (
    AuditEvent,
    CaseRecord,
    ClaimElement,
    ConflictEntry,
    DeadlineEntry,
    DiscoveryItem,
    EvidenceItem,
    FilingReceipt,
    JurorSeat,
    LedgerEntry,
    ObjectionLogEntry,
    ServiceProofEntry,
    TimelineEvent,
    WitnessEntry,
)
from app.schemas import (
    ByobReleaseRequest,
    CaseCreateRequest,
    CaseDetailOut,
    CaseUpdateRequest,
    ClaimElementCreate,
    ClaimElementUpdate,
    ConflictEntryCreate,
    ConflictEntryOut,
    CustomDeadlineCreate,
    DeadlineOut,
    DecisionRequest,
    DiscoveryServeRequest,
    DraftRequest,
    EvidenceItemOut,
    EvidenceUpdateRequest,
    FilingReceiptCreate,
    FilingReceiptOut,
    JurorSeatOut,
    JurorSeatUpdate,
    LedgerEntryCreate,
    MediaReceiptCreate,
    ObjectionLogCreate,
    ObjectionLogUpdate,
    ServiceProofCreate,
    ServiceProofUpdate,
    TimelineEventCreate,
    TimelineEventOut,
    WitnessCreate,
    WitnessUpdate,
)
from app.services.ai_helpers import audit_missing_fields, build_redacted_byob_brief, scan_exhibit_facts
from app.services.archive_and_calendar import build_deadlines_ics, build_portable_case_archive_zip
from app.services.binder_compiler import compile_clickable_binder_pdf
from app.services.cartridge_loader import list_cartridges, load_cartridge
from app.services.case_truth import _roll_non_court_day, build_case_truth
from app.services.courtlistener import search_courtlistener_opinions
from app.services.discovery_engine import generate_proposals_for_upload
from app.services.docx_generator import generate_draft_docx
from app.services.efile_preflight import build_efile_envelope_zip, run_case_efile_preflight
from app.services.evidence_vault import DuplicateEvidenceError, store_evidence_file, store_media_hash_receipt
from app.services.proceeding_profiles import get_proceeding_profile, list_proceeding_profiles
from app.services.seed_service import ensure_sample_case, reset_case_to_blank
from app.services.storage_adapter import get_vault_storage

router = APIRouter(prefix="/api", tags=["courtforge"])


def _load_case_or_404(db: Session, case_id: str) -> CaseRecord:
    stmt = (
        select(CaseRecord)
        .options(
            selectinload(CaseRecord.evidence_items),
            selectinload(CaseRecord.timeline_events),
            selectinload(CaseRecord.conflicts),
            selectinload(CaseRecord.claim_elements),
            selectinload(CaseRecord.jurors),
            selectinload(CaseRecord.deadlines),
            selectinload(CaseRecord.filing_receipts),
            selectinload(CaseRecord.discovery_items),
            selectinload(CaseRecord.witnesses),
            selectinload(CaseRecord.service_proofs),
            selectinload(CaseRecord.objection_logs),
            selectinload(CaseRecord.ledger_entries),
        )
        .where((CaseRecord.id == case_id) | (CaseRecord.case_number == case_id))
    )
    case = db.scalar(stmt)
    if not case:
        raise HTTPException(status_code=404, detail=f"Case '{case_id}' not found.")
    return case


def _serialize_case(case: CaseRecord) -> CaseDetailOut:
    cartridge = load_cartridge(case.jurisdiction_id)
    proc_type = getattr(case, "proceeding_type", "civil_defense") or "civil_defense"
    proc_profile = get_proceeding_profile(proc_type)
    truth = build_case_truth(case, cartridge)
    return CaseDetailOut(
        id=case.id,
        case_number=case.case_number,
        title=case.title,
        plaintiff_name=case.plaintiff_name,
        defendant_name=case.defendant_name,
        party_role=case.party_role,
        proceeding_type=proc_profile["id"],
        proceeding_profile=proc_profile,
        jurisdiction_id=case.jurisdiction_id,
        court_name=case.court_name,
        judge_name=case.judge_name,
        courtroom_info=case.courtroom_info,
        language=case.language,
        answer_filed=case.answer_filed,
        fee_waiver_filed=case.fee_waiver_filed,
        discovery_open=case.discovery_open,
        jury_demand_filed=case.jury_demand_filed,
        judgment_entered=case.judgment_entered,
        judgment_date_iso=(
            case.judgment_date.date().isoformat()
            if getattr(case, "judgment_date", None) is not None
            else None
        ),
        binders_compiled_this_month=case.binders_compiled_this_month,
        intake_completed=bool(getattr(case, "intake_completed", False)),
        byob_enabled=bool(getattr(case, "byob_enabled", False)),
        byob_bot_choice=str(getattr(case, "byob_bot_choice", "") or ""),
        byob_release_accepted=bool(getattr(case, "byob_release_accepted", False)),
        byob_release_accepted_at=getattr(case, "byob_release_accepted_at", None),
        byob_release_version=str(getattr(case, "byob_release_version", "") or ""),
        readiness=truth.readiness,
        cartridge=cartridge,
        ripeness_actions=truth.ripeness_actions,
        evidence_items=case.evidence_items,
        timeline_events=case.timeline_events,
        conflicts=case.conflicts,
        claim_elements=case.claim_elements,
        jurors=case.jurors,
        deadlines=[DeadlineOut(**d.model_dump()) for d in truth.deadlines],
        filing_receipts=case.filing_receipts,
        discovery_items=case.discovery_items,
        witnesses=case.witnesses,
        service_proofs=case.service_proofs,
        objection_logs=case.objection_logs,
        ledger_entries=case.ledger_entries,
        truth=truth.model_dump(),
    )


@router.get("/health")
def health_check() -> dict:
    return {"status": "ok", "edition": "pro-se-v1", "upl_mode": "strict-educational-draft-only"}


@router.get("/cartridges")
def get_cartridges() -> list[dict]:
    return list_cartridges()


@router.get("/proceedings")
def get_proceedings() -> list[dict]:
    return list_proceeding_profiles()


@router.get("/cases/default", response_model=CaseDetailOut)
def get_default_case(db: Session = Depends(get_db)) -> CaseDetailOut:
    sample = ensure_sample_case(db)
    case = _load_case_or_404(db, sample.id)
    return _serialize_case(case)


@router.get("/cases", response_model=list[CaseDetailOut])
def list_cases(db: Session = Depends(get_db)) -> list[CaseDetailOut]:
    ensure_sample_case(db)
    rows = db.scalars(
        select(CaseRecord).options(
            selectinload(CaseRecord.evidence_items),
            selectinload(CaseRecord.timeline_events),
            selectinload(CaseRecord.conflicts),
            selectinload(CaseRecord.claim_elements),
            selectinload(CaseRecord.jurors),
            selectinload(CaseRecord.deadlines),
            selectinload(CaseRecord.filing_receipts),
            selectinload(CaseRecord.discovery_items),
            selectinload(CaseRecord.witnesses),
            selectinload(CaseRecord.service_proofs),
            selectinload(CaseRecord.objection_logs),
            selectinload(CaseRecord.ledger_entries),
        )
    ).all()
    return [_serialize_case(c) for c in rows]


@router.post("/cases", response_model=CaseDetailOut, status_code=201)
def create_case(payload: CaseCreateRequest, db: Session = Depends(get_db)) -> CaseDetailOut:
    existing = db.scalar(select(CaseRecord).where(CaseRecord.case_number == payload.case_number))
    if existing:
        raise HTTPException(status_code=409, detail="A case with that case_number already exists.")
    case = CaseRecord(**payload.model_dump())
    db.add(case)
    db.flush()
    for seat in range(1, 7):
        db.add(JurorSeat(case_id=case.id, seat_number=seat, label=f"Juror #{seat}", notes="", status="neutral"))
    db.commit()
    return _serialize_case(_load_case_or_404(db, case.id))


@router.get("/cases/{case_id}", response_model=CaseDetailOut)
def get_case(case_id: str, db: Session = Depends(get_db)) -> CaseDetailOut:
    return _serialize_case(_load_case_or_404(db, case_id))


@router.patch("/cases/{case_id}", response_model=CaseDetailOut)
def update_case(case_id: str, payload: CaseUpdateRequest, db: Session = Depends(get_db)) -> CaseDetailOut:
    case = _load_case_or_404(db, case_id)
    data = payload.model_dump(exclude_unset=True)
    served_iso = data.pop("served_date_iso", None)
    if served_iso is not None:
        if served_iso.strip() == "":
            case.served_date = None
        else:
            try:
                parsed = datetime.strptime(served_iso.strip(), "%Y-%m-%d").replace(tzinfo=timezone.utc)
            except ValueError as exc:
                raise HTTPException(status_code=422, detail="served_date_iso must be YYYY-MM-DD.") from exc
            case.served_date = parsed
    judgment_iso = data.pop("judgment_date_iso", None)
    for k, v in data.items():
        setattr(case, k, v)
    if judgment_iso is not None:
        if judgment_iso.strip() == "":
            case.judgment_date = None
        else:
            try:
                parsed_j = datetime.strptime(judgment_iso.strip(), "%Y-%m-%d").replace(tzinfo=timezone.utc)
            except ValueError as exc:
                raise HTTPException(status_code=422, detail="judgment_date_iso must be YYYY-MM-DD.") from exc
            case.judgment_date = parsed_j
            if "judgment_entered" not in data:
                case.judgment_entered = True
    elif data.get("judgment_entered") is False:
        case.judgment_date = None

    # Re-sync cached discovery response_due_iso whenever jurisdiction or proceeding track changes
    if "jurisdiction_id" in data or "proceeding_type" in data:
        cartridge = load_cartridge(case.jurisdiction_id)
        days = (cartridge.get("deadline_rules") or {}).get("discovery_response_days")
        proc_id = getattr(case, "proceeding_type", "civil_defense") or "civil_defense"
        for di in case.discovery_items:
            s_iso = (getattr(di, "served_date_iso", "") or "").strip()
            if not s_iso:
                continue
            if days is not None and proc_id not in ("criminal_defense", "administrative"):
                try:
                    sd = datetime.strptime(s_iso, "%Y-%m-%d").date()
                    due_d, _, _ = _roll_non_court_day(sd + timedelta(days=int(days)))
                    di.response_due_iso = due_d.isoformat()
                except ValueError:
                    di.response_due_iso = ""
            else:
                di.response_due_iso = ""

    db.commit()
    return _serialize_case(_load_case_or_404(db, case.id))


@router.post("/cases/{case_id}/evidence", response_model=EvidenceItemOut, status_code=201)
async def upload_evidence(
    case_id: str,
    file: UploadFile = File(...),
    sha256_client: str | None = Form(default=None),
    event_date: str = Form(default=""),
    summary: str = Form(default=""),
    allow_duplicate: bool = Form(default=False),
    db: Session = Depends(get_db),
) -> EvidenceItemOut:
    case = _load_case_or_404(db, case_id)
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
    db: Session = Depends(get_db),
) -> dict:
    """One-shot Drop -> Seal -> Auto-Read Proposal endpoint for the 1-Click Confirm Card."""
    case = _load_case_or_404(db, case_id)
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
    except ValueError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc

    proposal = scan_exhibit_facts(item, gemini_api_key=x_gemini_api_key)
    # Backfill item.event_date ONLY when a real date was literally extracted from the uploaded file's bytes!
    if not item.event_date and proposal.get("extracted_dates"):
        item.event_date = str(proposal["extracted_dates"][0])
        db.commit()
        db.refresh(item)
    db.expire_all()
    reloaded = _load_case_or_404(db, case.id)
    queued = generate_proposals_for_upload(db, reloaded, item, proposal)
    db.expire_all()
    fresh_case = _serialize_case(_load_case_or_404(db, case.id))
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
    db: Session = Depends(get_db),
) -> dict:
    """Zero-storage chain-of-custody sealing for large local video/audio files (>25 MB)."""
    case = _load_case_or_404(db, case_id)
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
    fresh_case = _serialize_case(_load_case_or_404(db, case.id))
    return {
        "evidence": EvidenceItemOut.model_validate(item).model_dump(),
        "proposal": proposal,
        "case": fresh_case.model_dump(),
    }


@router.delete("/cases/{case_id}/evidence/{evidence_id}", response_model=CaseDetailOut)
def delete_evidence_item(
    case_id: str,
    evidence_id: str,
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    case = _load_case_or_404(db, case_id)
    item = db.scalar(
        select(EvidenceItem).where(EvidenceItem.id == evidence_id, EvidenceItem.case_id == case.id)
    )
    if not item:
        raise HTTPException(status_code=404, detail="Evidence item not found.")
    # Maintain Invariant 7: detach any conflict/timeline references pointing to the deleted exhibit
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
    return _serialize_case(_load_case_or_404(db, case.id))


@router.post("/cases/{case_id}/reset-blank", response_model=CaseDetailOut)
def reset_blank_workspace(case_id: str, db: Session = Depends(get_db)) -> CaseDetailOut:
    case = _load_case_or_404(db, case_id)
    storage = get_vault_storage()
    for ev in list(case.evidence_items):
        if ev.storage_key:
            storage.delete_key(ev.storage_key)
    reset_case_to_blank(db, case)
    db.expire_all()
    return _serialize_case(_load_case_or_404(db, case.id))


def _validate_linked_bates(case: CaseRecord, linked_bates: str) -> str:
    ref = (linked_bates or "").strip()
    if not ref:
        return ""
    valid = {ev.bates_number for ev in case.evidence_items}
    if ref not in valid:
        raise HTTPException(
            status_code=422,
            detail=f"Exhibit '{ref}' does not exist in your Evidence Vault. Upload it first or leave unlinked.",
        )
    return ref


@router.post("/cases/{case_id}/timeline", response_model=TimelineEventOut, status_code=201)
def add_timeline_event(
    case_id: str, payload: TimelineEventCreate, db: Session = Depends(get_db)
) -> TimelineEventOut:
    case = _load_case_or_404(db, case_id)
    data = payload.model_dump()
    data["linked_bates"] = _validate_linked_bates(case, data.get("linked_bates", ""))
    ev = TimelineEvent(case_id=case.id, **data)
    db.add(ev)
    db.commit()
    db.refresh(ev)
    return ev


@router.post("/cases/{case_id}/conflicts", response_model=ConflictEntryOut, status_code=201)
def add_conflict(
    case_id: str, payload: ConflictEntryCreate, db: Session = Depends(get_db)
) -> ConflictEntryOut:
    case = _load_case_or_404(db, case_id)
    data = payload.model_dump()
    data["linked_bates"] = _validate_linked_bates(case, data.get("linked_bates", ""))
    cf = ConflictEntry(case_id=case.id, **data)
    db.add(cf)
    db.commit()
    db.refresh(cf)
    return cf


@router.post("/cases/{case_id}/conflicts/{conflict_id}/decide", response_model=CaseDetailOut)
def decide_conflict_proposal(
    case_id: str,
    conflict_id: str,
    payload: DecisionRequest,
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    case = _load_case_or_404(db, case_id)
    cf = db.scalar(select(ConflictEntry).where(ConflictEntry.id == conflict_id, ConflictEntry.case_id == case.id))
    if not cf:
        raise HTTPException(status_code=404, detail="Conflict proposal not found.")
    cf.status = "accepted" if payload.decision == "accept" else "rejected"
    db.commit()
    db.expire_all()
    return _serialize_case(_load_case_or_404(db, case.id))


@router.post("/cases/{case_id}/discovery/{item_id}/decide", response_model=CaseDetailOut)
def decide_discovery_proposal(
    case_id: str,
    item_id: str,
    payload: DecisionRequest,
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    case = _load_case_or_404(db, case_id)
    di = db.scalar(select(DiscoveryItem).where(DiscoveryItem.id == item_id, DiscoveryItem.case_id == case.id))
    if not di:
        raise HTTPException(status_code=404, detail="Discovery item not found.")
    di.status = "accepted" if payload.decision == "accept" else "rejected"
    db.commit()
    db.expire_all()
    return _serialize_case(_load_case_or_404(db, case.id))


@router.patch("/cases/{case_id}/jurors/{seat_id}", response_model=JurorSeatOut)
def update_juror_seat(
    case_id: str, seat_id: str, payload: JurorSeatUpdate, db: Session = Depends(get_db)
) -> JurorSeatOut:
    case = _load_case_or_404(db, case_id)
    seat = db.scalar(select(JurorSeat).where(JurorSeat.id == seat_id, JurorSeat.case_id == case.id))
    if not seat:
        raise HTTPException(status_code=404, detail="Juror seat not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(seat, k, v)
    db.commit()
    db.refresh(seat)
    return seat


@router.post("/cases/{case_id}/drafts/docx")
def export_draft_docx(case_id: str, payload: DraftRequest, db: Session = Depends(get_db)) -> Response:
    case = _load_case_or_404(db, case_id)
    cartridge = load_cartridge(case.jurisdiction_id)
    docx_bytes, filename = generate_draft_docx(
        case=case,
        cartridge=cartridge,
        template_id=payload.template_id,
        include_spanish_summary=payload.include_spanish_summary,
    )
    return Response(
        content=docx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/cases/{case_id}/binder/pdf")
def export_clickable_binder(case_id: str, db: Session = Depends(get_db)) -> Response:
    case = _load_case_or_404(db, case_id)
    cartridge = load_cartridge(case.jurisdiction_id)
    pdf_bytes, filename, link_count, pdf_sha256 = compile_clickable_binder_pdf(db, case, cartridge)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-CourtForge-Binder-Links": str(link_count),
            "X-CourtForge-Binder-SHA256": pdf_sha256,
        },
    )


@router.get("/cases/{case_id}/efile/preflight")
def get_efile_preflight(case_id: str, db: Session = Depends(get_db)) -> dict:
    case = _load_case_or_404(db, case_id)
    cartridge = load_cartridge(case.jurisdiction_id)
    return run_case_efile_preflight(case, cartridge)


@router.post("/cases/{case_id}/efile/envelope.zip")
def export_efile_envelope(
    case_id: str,
    payload: DraftRequest,
    db: Session = Depends(get_db),
) -> Response:
    case = _load_case_or_404(db, case_id)
    cartridge = load_cartridge(case.jurisdiction_id)
    zip_bytes, zip_name, preflight = build_efile_envelope_zip(
        db=db,
        case=case,
        cartridge=cartridge,
        template_id=payload.template_id,
        include_spanish_summary=payload.include_spanish_summary,
    )
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{zip_name}"',
            "X-CourtForge-Efile-Verdict": str(preflight["verdict"]),
        },
    )


@router.post("/cases/{case_id}/efile/receipts", response_model=FilingReceiptOut, status_code=201)
def log_filing_receipt(
    case_id: str,
    payload: FilingReceiptCreate,
    db: Session = Depends(get_db),
) -> FilingReceiptOut:
    case = _load_case_or_404(db, case_id)
    receipt = FilingReceipt(case_id=case.id, **payload.model_dump())
    db.add(receipt)
    if payload.milestone_flag in ("answer_filed", "fee_waiver_filed", "jury_demand_filed"):
        setattr(case, payload.milestone_flag, True)
    db.add(
        AuditEvent(
            case_id=case.id,
            action="efile_receipt_logged",
            detail=f"{payload.filing_title} | Envelope #{payload.envelope_number} | {payload.portal_name}",
        )
    )
    db.commit()
    db.refresh(receipt)
    return receipt


@router.get("/law-library/search")
async def search_case_law(
    q: str,
    jurisdiction: str = "tx_trcp",
    limit: int = 6,
) -> dict:
    return await search_courtlistener_opinions(query=q, jurisdiction_id=jurisdiction, limit=limit)


@router.post("/cases/{case_id}/evidence/{evidence_id}/scan")
def scan_exhibit(
    case_id: str,
    evidence_id: str,
    x_gemini_api_key: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> dict:
    case = _load_case_or_404(db, case_id)
    item = db.scalar(
        select(EvidenceItem).where(EvidenceItem.id == evidence_id, EvidenceItem.case_id == case.id)
    )
    if not item:
        raise HTTPException(status_code=404, detail="Evidence item not found.")
    return scan_exhibit_facts(item, gemini_api_key=x_gemini_api_key)


@router.get("/cases/{case_id}/deadlines.ics")
def export_deadlines_ics(case_id: str, db: Session = Depends(get_db)) -> Response:
    case = _load_case_or_404(db, case_id)
    cartridge = load_cartridge(case.jurisdiction_id)
    ics_bytes, fname = build_deadlines_ics(case, cartridge)
    return Response(
        content=ics_bytes,
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@router.get("/cases/{case_id}/archive.zip")
def export_portable_case_archive(case_id: str, db: Session = Depends(get_db)) -> Response:
    case = _load_case_or_404(db, case_id)
    cartridge = load_cartridge(case.jurisdiction_id)
    zip_bytes, fname = build_portable_case_archive_zip(case, cartridge)
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@router.post("/cases/{case_id}/byob/release", response_model=CaseDetailOut)
def record_byob_release(
    case_id: str,
    payload: ByobReleaseRequest,
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    """Record explicit One-Way BYOB Liability Release acceptance (or pure-CourtForge opt-out) and log audit trail."""
    case = _load_case_or_404(db, case_id)
    cartridge = load_cartridge(case.jurisdiction_id)
    truth = build_case_truth(case, cartridge)

    if payload.bot_choice == "none" or not payload.accepted:
        case.byob_enabled = False
        case.byob_bot_choice = "none"
        case.byob_release_accepted = False
        case.byob_release_accepted_at = None
        case.byob_release_version = ""
        case.intake_completed = True
        db.add(
            AuditEvent(
                case_id=case.id,
                action="byob_not_used",
                detail=f"User chose standalone CourtForge (no external bot) | Truth #{truth.consistency.truth_hash}",
            )
        )
    else:
        now_utc = datetime.now(timezone.utc)
        case.byob_enabled = True
        case.byob_bot_choice = payload.bot_choice
        case.byob_release_accepted = True
        case.byob_release_accepted_at = now_utc
        case.byob_release_version = payload.release_version or "BYOB-RELEASE-v1.0"
        case.intake_completed = True
        db.add(
            AuditEvent(
                case_id=case.id,
                action="byob_release_accepted",
                detail=(
                    f"Accepted {case.byob_release_version} for external bot '{payload.bot_choice}' "
                    f"at {now_utc.isoformat()} | Truth #{truth.consistency.truth_hash}"
                ),
            )
        )

    db.commit()
    db.expire_all()
    return _serialize_case(_load_case_or_404(db, case.id))


@router.get("/cases/{case_id}/ai/redacted-brief")
def get_redacted_ai_brief(
    case_id: str,
    bot_choice: str | None = None,
    db: Session = Depends(get_db),
) -> dict:
    case = _load_case_or_404(db, case_id)
    if not getattr(case, "byob_release_accepted", False):
        raise HTTPException(
            status_code=403,
            detail={
                "code": "BYOB_RELEASE_REQUIRED",
                "message": "You must choose your external bot and accept the One-Way BYOB Liability Release before unlocking the Walk-the-Line Prompt Harness.",
            },
        )
    cartridge = load_cartridge(case.jurisdiction_id)
    return build_redacted_byob_brief(case, cartridge, bot_choice=bot_choice)


@router.get("/cases/{case_id}/ai/audit")
def get_missing_fields_audit(case_id: str, db: Session = Depends(get_db)) -> dict:
    case = _load_case_or_404(db, case_id)
    cartridge = load_cartridge(case.jurisdiction_id)
    return audit_missing_fields(case, cartridge)


# ---------- Group 1 & Safe Group 2 Mechanical / Clerical Endpoints ----------


@router.patch("/cases/{case_id}/evidence/{evidence_id}", response_model=CaseDetailOut)
def update_evidence_metadata(
    case_id: str,
    evidence_id: str,
    payload: EvidenceUpdateRequest,
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    """Update clerical metadata on an exhibit: Draft/Executed tag, paired Transcript link, & Audio/Video timestamps."""
    case = _load_case_or_404(db, case_id)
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
        ref = _validate_linked_bates(case, payload.linked_transcript_bates)
        if ref == item.bates_number:
            raise HTTPException(status_code=422, detail="An exhibit cannot link to itself as a transcript.")
        item.linked_transcript_bates = ref
    if payload.media_timestamps is not None:
        item.media_timestamps_json = json.dumps([t.model_dump() for t in payload.media_timestamps])
    db.commit()
    db.expire_all()
    return _serialize_case(_load_case_or_404(db, case.id))


@router.post("/cases/{case_id}/discovery/{item_id}/serve", response_model=CaseDetailOut)
def mark_discovery_served(
    case_id: str,
    item_id: str,
    payload: DiscoveryServeRequest,
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    """Record Date Served on an Accepted Discovery item and compute response due date strictly from active state cartridge."""
    case = _load_case_or_404(db, case_id)
    di = db.scalar(select(DiscoveryItem).where(DiscoveryItem.id == item_id, DiscoveryItem.case_id == case.id))
    if not di:
        raise HTTPException(status_code=404, detail="Discovery item not found.")
    try:
        served_d = datetime.strptime(payload.served_date_iso.strip(), "%Y-%m-%d").date()
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="served_date_iso must be YYYY-MM-DD.") from exc
    cartridge = load_cartridge(case.jurisdiction_id)
    days = (cartridge.get("deadline_rules") or {}).get("discovery_response_days")
    proc_id = getattr(case, "proceeding_type", "civil_defense") or "civil_defense"
    di.served_date_iso = served_d.isoformat()
    if days is not None and proc_id not in ("criminal_defense", "administrative"):
        due_d, _, _ = _roll_non_court_day(served_d + timedelta(days=int(days)))
        di.response_due_iso = due_d.isoformat()
    else:
        di.response_due_iso = ""
    db.commit()
    db.expire_all()
    return _serialize_case(_load_case_or_404(db, case.id))


@router.post("/cases/{case_id}/discovery/{item_id}/received", response_model=CaseDetailOut)
def toggle_discovery_received(case_id: str, item_id: str, db: Session = Depends(get_db)) -> CaseDetailOut:
    """Toggle an accepted discovery item between 'accepted' (open) and 'received' (satisfied)."""
    case = _load_case_or_404(db, case_id)
    di = db.scalar(select(DiscoveryItem).where(DiscoveryItem.id == item_id, DiscoveryItem.case_id == case.id))
    if not di:
        raise HTTPException(status_code=404, detail="Discovery item not found.")
    di.status = "accepted" if di.status == "received" else "received"
    db.commit()
    db.expire_all()
    return _serialize_case(_load_case_or_404(db, case.id))


@router.post("/cases/{case_id}/deadlines", response_model=CaseDetailOut, status_code=201)
def add_custom_deadline(
    case_id: str,
    payload: CustomDeadlineCreate,
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    """Add a Document-Sourced Custom Deadline (e.g. printed on an Agency Notice or Scheduling Order)."""
    case = _load_case_or_404(db, case_id)
    src_bates = _validate_linked_bates(case, payload.source_bates)
    try:
        due_dt = datetime.strptime(payload.due_date_iso.strip(), "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="due_date_iso must be YYYY-MM-DD.") from exc
    cite = payload.rule_citation.strip() or (f"[SOURCE: {src_bates}]" if src_bates else "[USER-ENTERED NOTICE DATE]")
    db.add(
        DeadlineEntry(
            case_id=case.id,
            title=payload.title.strip(),
            due_at=due_dt,
            rule_citation=cite,
            source_bates=src_bates,
            completed=False,
        )
    )
    db.commit()
    db.expire_all()
    return _serialize_case(_load_case_or_404(db, case.id))


@router.patch("/cases/{case_id}/deadlines/{deadline_id}/toggle", response_model=CaseDetailOut)
def toggle_custom_deadline(case_id: str, deadline_id: str, db: Session = Depends(get_db)) -> CaseDetailOut:
    case = _load_case_or_404(db, case_id)
    dl = db.scalar(select(DeadlineEntry).where(DeadlineEntry.id == deadline_id, DeadlineEntry.case_id == case.id))
    if not dl:
        raise HTTPException(status_code=404, detail="Custom deadline not found.")
    dl.completed = not dl.completed
    db.commit()
    db.expire_all()
    return _serialize_case(_load_case_or_404(db, case.id))


@router.delete("/cases/{case_id}/deadlines/{deadline_id}", response_model=CaseDetailOut)
def delete_custom_deadline(case_id: str, deadline_id: str, db: Session = Depends(get_db)) -> CaseDetailOut:
    case = _load_case_or_404(db, case_id)
    dl = db.scalar(select(DeadlineEntry).where(DeadlineEntry.id == deadline_id, DeadlineEntry.case_id == case.id))
    if not dl:
        raise HTTPException(status_code=404, detail="Custom deadline not found.")
    db.delete(dl)
    db.commit()
    db.expire_all()
    return _serialize_case(_load_case_or_404(db, case.id))


@router.post("/cases/{case_id}/claims", response_model=CaseDetailOut, status_code=201)
def add_claim_element(
    case_id: str,
    payload: ClaimElementCreate,
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    """User-driven Claim-to-Proof slot linking user-stated elements to sealed exhibits."""
    case = _load_case_or_404(db, case_id)
    ref = _validate_linked_bates(case, payload.linked_bates)
    db.add(
        ClaimElement(
            case_id=case.id,
            claim_title=payload.claim_title.strip(),
            element_text=payload.element_text.strip(),
            status="proven" if (ref and payload.status == "missing") else payload.status,
            linked_bates=ref,
            missing_note=payload.missing_note.strip(),
        )
    )
    db.commit()
    db.expire_all()
    return _serialize_case(_load_case_or_404(db, case.id))


@router.patch("/cases/{case_id}/claims/{claim_id}", response_model=CaseDetailOut)
def update_claim_element(
    case_id: str,
    claim_id: str,
    payload: ClaimElementUpdate,
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    case = _load_case_or_404(db, case_id)
    el = db.scalar(select(ClaimElement).where(ClaimElement.id == claim_id, ClaimElement.case_id == case.id))
    if not el:
        raise HTTPException(status_code=404, detail="Claim element not found.")
    if payload.linked_bates is not None:
        el.linked_bates = _validate_linked_bates(case, payload.linked_bates)
    if payload.status is not None:
        el.status = payload.status
    if payload.missing_note is not None:
        el.missing_note = payload.missing_note.strip()
    db.commit()
    db.expire_all()
    return _serialize_case(_load_case_or_404(db, case.id))


@router.delete("/cases/{case_id}/claims/{claim_id}", response_model=CaseDetailOut)
def delete_claim_element(case_id: str, claim_id: str, db: Session = Depends(get_db)) -> CaseDetailOut:
    case = _load_case_or_404(db, case_id)
    el = db.scalar(select(ClaimElement).where(ClaimElement.id == claim_id, ClaimElement.case_id == case.id))
    if not el:
        raise HTTPException(status_code=404, detail="Claim element not found.")
    db.delete(el)
    db.commit()
    db.expire_all()
    return _serialize_case(_load_case_or_404(db, case.id))


@router.post("/cases/{case_id}/witnesses", response_model=CaseDetailOut, status_code=201)
def add_witness(case_id: str, payload: WitnessCreate, db: Session = Depends(get_db)) -> CaseDetailOut:
    case = _load_case_or_404(db, case_id)
    ref = _validate_linked_bates(case, payload.linked_bates)
    db.add(
        WitnessEntry(
            case_id=case.id,
            name=payload.name.strip(),
            role=payload.role.strip() or "Fact Witness",
            linked_bates=ref,
            subpoena_status=payload.subpoena_status,
            notes=payload.notes.strip(),
        )
    )
    db.commit()
    db.expire_all()
    return _serialize_case(_load_case_or_404(db, case.id))


@router.patch("/cases/{case_id}/witnesses/{witness_id}", response_model=CaseDetailOut)
def update_witness(case_id: str, witness_id: str, payload: WitnessUpdate, db: Session = Depends(get_db)) -> CaseDetailOut:
    case = _load_case_or_404(db, case_id)
    row = db.scalar(select(WitnessEntry).where(WitnessEntry.id == witness_id, WitnessEntry.case_id == case.id))
    if not row:
        raise HTTPException(status_code=404, detail="Witness not found.")
    if payload.subpoena_status is not None:
        row.subpoena_status = payload.subpoena_status
    if payload.linked_bates is not None:
        row.linked_bates = _validate_linked_bates(case, payload.linked_bates)
    if payload.notes is not None:
        row.notes = payload.notes.strip()
    db.commit()
    db.expire_all()
    return _serialize_case(_load_case_or_404(db, case.id))


@router.delete("/cases/{case_id}/witnesses/{witness_id}", response_model=CaseDetailOut)
def delete_witness(case_id: str, witness_id: str, db: Session = Depends(get_db)) -> CaseDetailOut:
    case = _load_case_or_404(db, case_id)
    row = db.scalar(select(WitnessEntry).where(WitnessEntry.id == witness_id, WitnessEntry.case_id == case.id))
    if not row:
        raise HTTPException(status_code=404, detail="Witness not found.")
    db.delete(row)
    db.commit()
    db.expire_all()
    return _serialize_case(_load_case_or_404(db, case.id))


@router.post("/cases/{case_id}/service-proofs", response_model=CaseDetailOut, status_code=201)
def add_service_proof(case_id: str, payload: ServiceProofCreate, db: Session = Depends(get_db)) -> CaseDetailOut:
    case = _load_case_or_404(db, case_id)
    ref = _validate_linked_bates(case, payload.linked_bates)
    db.add(
        ServiceProofEntry(
            case_id=case.id,
            recipient=payload.recipient.strip(),
            method=payload.method.strip() or "USPS Certified Mail",
            tracking_number=payload.tracking_number.strip(),
            date_mailed=payload.date_mailed.strip(),
            date_served=payload.date_served.strip(),
            linked_bates=ref,
            notes=payload.notes.strip(),
        )
    )
    db.commit()
    db.expire_all()
    return _serialize_case(_load_case_or_404(db, case.id))


@router.patch("/cases/{case_id}/service-proofs/{proof_id}", response_model=CaseDetailOut)
def update_service_proof(
    case_id: str, proof_id: str, payload: ServiceProofUpdate, db: Session = Depends(get_db)
) -> CaseDetailOut:
    case = _load_case_or_404(db, case_id)
    row = db.scalar(select(ServiceProofEntry).where(ServiceProofEntry.id == proof_id, ServiceProofEntry.case_id == case.id))
    if not row:
        raise HTTPException(status_code=404, detail="Service proof not found.")
    if payload.date_served is not None:
        row.date_served = payload.date_served.strip()
    if payload.tracking_number is not None:
        row.tracking_number = payload.tracking_number.strip()
    if payload.linked_bates is not None:
        row.linked_bates = _validate_linked_bates(case, payload.linked_bates)
    db.commit()
    db.expire_all()
    return _serialize_case(_load_case_or_404(db, case.id))


@router.delete("/cases/{case_id}/service-proofs/{proof_id}", response_model=CaseDetailOut)
def delete_service_proof(case_id: str, proof_id: str, db: Session = Depends(get_db)) -> CaseDetailOut:
    case = _load_case_or_404(db, case_id)
    row = db.scalar(select(ServiceProofEntry).where(ServiceProofEntry.id == proof_id, ServiceProofEntry.case_id == case.id))
    if not row:
        raise HTTPException(status_code=404, detail="Service proof not found.")
    db.delete(row)
    db.commit()
    db.expire_all()
    return _serialize_case(_load_case_or_404(db, case.id))


@router.post("/cases/{case_id}/objections", response_model=CaseDetailOut, status_code=201)
def add_objection_log(case_id: str, payload: ObjectionLogCreate, db: Session = Depends(get_db)) -> CaseDetailOut:
    case = _load_case_or_404(db, case_id)
    ref = _validate_linked_bates(case, payload.linked_bates)
    db.add(
        ObjectionLogEntry(
            case_id=case.id,
            hearing_date=payload.hearing_date.strip(),
            motion_or_objection=payload.motion_or_objection.strip(),
            ruling=payload.ruling,
            linked_bates=ref,
            notes=payload.notes.strip(),
        )
    )
    db.commit()
    db.expire_all()
    return _serialize_case(_load_case_or_404(db, case.id))


@router.patch("/cases/{case_id}/objections/{log_id}", response_model=CaseDetailOut)
def update_objection_log(
    case_id: str, log_id: str, payload: ObjectionLogUpdate, db: Session = Depends(get_db)
) -> CaseDetailOut:
    case = _load_case_or_404(db, case_id)
    row = db.scalar(select(ObjectionLogEntry).where(ObjectionLogEntry.id == log_id, ObjectionLogEntry.case_id == case.id))
    if not row:
        raise HTTPException(status_code=404, detail="Objection log entry not found.")
    if payload.ruling is not None:
        row.ruling = payload.ruling
    if payload.notes is not None:
        row.notes = payload.notes.strip()
    db.commit()
    db.expire_all()
    return _serialize_case(_load_case_or_404(db, case.id))


@router.delete("/cases/{case_id}/objections/{log_id}", response_model=CaseDetailOut)
def delete_objection_log(case_id: str, log_id: str, db: Session = Depends(get_db)) -> CaseDetailOut:
    case = _load_case_or_404(db, case_id)
    row = db.scalar(select(ObjectionLogEntry).where(ObjectionLogEntry.id == log_id, ObjectionLogEntry.case_id == case.id))
    if not row:
        raise HTTPException(status_code=404, detail="Objection log entry not found.")
    db.delete(row)
    db.commit()
    db.expire_all()
    return _serialize_case(_load_case_or_404(db, case.id))


@router.post("/cases/{case_id}/ledger", response_model=CaseDetailOut, status_code=201)
def add_ledger_entry(case_id: str, payload: LedgerEntryCreate, db: Session = Depends(get_db)) -> CaseDetailOut:
    """Pure clerical arithmetic ledger (documented expenses, credits, demands, offers — zero multiplier advice)."""
    case = _load_case_or_404(db, case_id)
    ref = _validate_linked_bates(case, payload.linked_bates)
    cents = int(round(payload.amount_dollars * 100))
    db.add(
        LedgerEntry(
            case_id=case.id,
            entry_type=payload.entry_type,
            entry_date=payload.entry_date.strip(),
            description=payload.description.strip(),
            amount_cents=cents,
            linked_bates=ref,
        )
    )
    db.commit()
    db.expire_all()
    return _serialize_case(_load_case_or_404(db, case.id))


@router.delete("/cases/{case_id}/ledger/{entry_id}", response_model=CaseDetailOut)
def delete_ledger_entry(case_id: str, entry_id: str, db: Session = Depends(get_db)) -> CaseDetailOut:
    case = _load_case_or_404(db, case_id)
    row = db.scalar(select(LedgerEntry).where(LedgerEntry.id == entry_id, LedgerEntry.case_id == case.id))
    if not row:
        raise HTTPException(status_code=404, detail="Ledger entry not found.")
    db.delete(row)
    db.commit()
    db.expire_all()
    return _serialize_case(_load_case_or_404(db, case.id))
