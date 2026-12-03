"""Exports, E-File Preflight, Trial Binder PDF, BYOB Liability Firewall, Audit, and Law Library routes."""
from __future__ import annotations

from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.api.deps import load_owned_case_or_404, serialize_case
from app.db.database import get_db
from app.db.models import AuditEvent, FilingReceipt
from app.schemas import ByobReleaseRequest, CaseDetailOut, DraftRequest, FilingReceiptCreate, FilingReceiptOut
from app.services.ai_helpers import audit_missing_fields, build_redacted_byob_brief
from app.services.archive_and_calendar import build_deadlines_ics, build_portable_case_archive_zip
from app.services.auth_service import get_current_user_id
from app.services.binder_compiler import compile_clickable_binder_pdf
from app.services.cartridge_loader import load_cartridge
from app.services.case_truth import build_case_truth
from app.services.courtlistener import search_courtlistener_opinions
from app.services.docx_generator import generate_draft_docx
from app.services.efile_preflight import build_efile_envelope_zip, run_case_efile_preflight
from app.services.proceeding_profiles import validate_template_for_proceeding

router = APIRouter(tags=["exports"])


@router.post("/cases/{case_id}/drafts/docx")
def export_draft_docx(
    case_id: str,
    payload: DraftRequest,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> Response:
    case = load_owned_case_or_404(db, case_id, user_id)
    blocked_reason = validate_template_for_proceeding(
        getattr(case, "proceeding_type", "civil_defense") or "civil_defense",
        payload.template_id,
    )
    if blocked_reason:
        raise HTTPException(
            status_code=409,
            detail={"code": "TEMPLATE_BLOCKED_FOR_TRACK", "message": blocked_reason},
        )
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
def export_clickable_binder(
    case_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> Response:
    case = load_owned_case_or_404(db, case_id, user_id)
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
def get_efile_preflight(
    case_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> dict:
    case = load_owned_case_or_404(db, case_id, user_id)
    cartridge = load_cartridge(case.jurisdiction_id)
    return run_case_efile_preflight(case, cartridge)


@router.post("/cases/{case_id}/efile/envelope.zip")
def export_efile_envelope(
    case_id: str,
    payload: DraftRequest,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> Response:
    case = load_owned_case_or_404(db, case_id, user_id)
    blocked_reason = validate_template_for_proceeding(
        getattr(case, "proceeding_type", "civil_defense") or "civil_defense",
        payload.template_id,
    )
    if blocked_reason:
        raise HTTPException(
            status_code=409,
            detail={"code": "TEMPLATE_BLOCKED_FOR_TRACK", "message": blocked_reason},
        )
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
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> FilingReceiptOut:
    case = load_owned_case_or_404(db, case_id, user_id)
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


@router.get("/cases/{case_id}/deadlines.ics")
def export_deadlines_ics(
    case_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> Response:
    case = load_owned_case_or_404(db, case_id, user_id)
    cartridge = load_cartridge(case.jurisdiction_id)
    ics_bytes, fname = build_deadlines_ics(case, cartridge)
    return Response(
        content=ics_bytes,
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@router.get("/cases/{case_id}/archive.zip")
def export_portable_case_archive(
    case_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> Response:
    case = load_owned_case_or_404(db, case_id, user_id)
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
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    """Record explicit One-Way BYOB Liability Release acceptance (or pure-CourtForge opt-out) and log audit trail."""
    case = load_owned_case_or_404(db, case_id, user_id)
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
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))


@router.get("/cases/{case_id}/ai/redacted-brief")
def get_redacted_ai_brief(
    case_id: str,
    bot_choice: str | None = None,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> dict:
    case = load_owned_case_or_404(db, case_id, user_id)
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
def get_missing_fields_audit(
    case_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> dict:
    case = load_owned_case_or_404(db, case_id, user_id)
    cartridge = load_cartridge(case.jurisdiction_id)
    return audit_missing_fields(case, cartridge)
