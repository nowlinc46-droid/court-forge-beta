"""Exports, E-File Preflight, Trial Binder PDF, Completeness Audit, and Law Library routes."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import load_owned_case_or_404, serialize_case
from app.db.database import get_db
from app.db.models import AuditEvent, DraftFiling, FilingReceipt
from app.schemas import (
    CaseDetailOut,
    DraftFilingCreateRequest,
    DraftFilingUpdateRequest,
    DraftRequest,
    FilingReceiptCreate,
    FilingReceiptOut,
)
from app.services.ai_helpers import audit_missing_fields
from app.services.archive_and_calendar import build_deadlines_ics, build_portable_case_archive_zip
from app.services.auth_service import get_current_user_id
from app.services.binder_compiler import compile_clickable_binder_pdf
from app.services.cartridge_loader import load_cartridge
from app.services.courtlistener import search_courtlistener_opinions
from app.services.docx_generator import generate_draft_docx
from app.services.efile_preflight import build_efile_envelope_zip, run_case_efile_preflight, scan_pii_text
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
    if case.judgment_entered and payload.template_id in (
        "original_answer",
        "original_petition",
        "family_response",
        "criminal_discovery",
        "jury_demand",
    ):
        raise HTTPException(
            status_code=409,
            detail={
                "code": "POST_JUDGMENT_LOCKED",
                "message": "CLOSED · POST-JUDGMENT — Pre-trial pleadings are locked after final judgment is entered. Use Notice of Appeal, Fee Waiver, or Exhibit List.",
            },
        )
    cartridge = load_cartridge(case.jurisdiction_id)
    draft_filing = None
    if payload.draft_filing_id:
        draft_filing = db.scalar(
            select(DraftFiling).where(
                DraftFiling.id == payload.draft_filing_id,
                DraftFiling.case_id == case.id,
            )
        )
    docx_bytes, filename = generate_draft_docx(
        case=case,
        cartridge=cartridge,
        template_id=payload.template_id,
        include_spanish_summary=payload.include_spanish_summary,
        draft_filing=draft_filing,
    )
    return Response(
        content=docx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/cases/{case_id}/binder/pdf")
def export_clickable_binder(
    case_id: str,
    unredacted: bool = False,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> Response:
    case = load_owned_case_or_404(db, case_id, user_id)
    cartridge = load_cartridge(case.jurisdiction_id)
    # Default to court-safe PII-redacted Binder PDF so SSN/account/minor-DOB never leak on export!
    pdf_bytes, filename, link_count, pdf_sha256 = compile_clickable_binder_pdf(
        db, case, cartridge, redact_for_filing=not unredacted, count_usage=True
    )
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
    if case.judgment_entered and payload.template_id in (
        "original_answer",
        "original_petition",
        "family_response",
        "criminal_discovery",
        "jury_demand",
    ):
        raise HTTPException(
            status_code=409,
            detail={
                "code": "POST_JUDGMENT_LOCKED",
                "message": "CLOSED · POST-JUDGMENT — Pre-trial pleadings are locked after final judgment is entered. Use Notice of Appeal, Fee Waiver, or Exhibit List.",
            },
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

    # Server Gate C: Verify caption parties and either a Gate-B FINAL filing or explicit filed_outside_app=True
    gate_c_blockers: list[str] = []
    p_name = (case.plaintiff_name or "").strip()
    d_name = (case.defendant_name or "").strip()
    if not p_name or "[MISSING:" in p_name:
        gate_c_blockers.append("Plaintiff name is missing — confirm parties in Gate A before logging a filing receipt.")
    if not d_name or "[MISSING:" in d_name:
        gate_c_blockers.append("Defendant name is missing — confirm parties in Gate A before logging a filing receipt.")

    final_drafts = db.scalars(
        select(DraftFiling).where(
            DraftFiling.case_id == case.id,
            DraftFiling.status.in_(("final", "filed")),
        )
    ).all()
    if not final_drafts and not payload.filed_outside_app:
        gate_c_blockers.append(
            "No FINAL filing has passed Gate B in the Law Library yet. Promote a draft to FINAL first, "
            "or check 'Filed outside app' if you filed your own document."
        )
    if gate_c_blockers:
        raise HTTPException(
            status_code=422,
            detail={
                "message": "Gate C blocked: resolve these filing readiness items before logging an eFileTexas receipt.",
                "blockers": gate_c_blockers,
            },
        )

    receipt = FilingReceipt(
        case_id=case.id,
        filing_title=payload.filing_title,
        portal_name=payload.portal_name,
        envelope_number=payload.envelope_number,
        milestone_flag=payload.milestone_flag,
        notes=payload.notes,
    )
    db.add(receipt)
    if payload.milestone_flag in ("answer_filed", "fee_waiver_filed", "jury_demand_filed"):
        setattr(case, payload.milestone_flag, True)
    if (payload.assigned_cause_number or "").strip():
        case.case_number = payload.assigned_cause_number.strip()[:80]
    for df in final_drafts:
        if df.status == "final":
            df.status = "filed"
    db.add(
        AuditEvent(
            case_id=case.id,
            action="efile_receipt_logged",
            detail=f"{payload.filing_title} | Envelope #{payload.envelope_number} | {payload.portal_name}",
        )
    )
    # Gate C: Filing receipt logged -> transition posture to filed and unlock free_roam
    case.pipeline_stage = "free_roam"
    case.pre_suit = False
    case.posture = "filed"
    db.commit()
    db.refresh(receipt)
    return receipt


# =========================================================================
# Phase 3: Unified Server-Persisted DraftFiling CRUD & Server Gate B
# =========================================================================

@router.post("/cases/{case_id}/draft-filings", response_model=CaseDetailOut, status_code=201)
def create_draft_filing(
    case_id: str,
    payload: DraftFilingCreateRequest,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    case = load_owned_case_or_404(db, case_id, user_id)

    if payload.fact_bullets is not None:
        facts = [str(b).strip()[:400] for b in payload.fact_bullets if str(b).strip()][:30]
    else:
        facts = []
        for tl in (case.timeline_events or [])[:8]:
            clean_t = (tl.title or "").replace("[User Debrief — Unverified] ", "").strip()
            if clean_t:
                facts.append(f"{tl.event_date}: {clean_t}" if tl.event_date else clean_t)
        for cl in (case.claim_elements or [])[:6]:
            if cl.claim_title:
                facts.append(f"Issue noted: {cl.claim_title}")
        if not facts:
            facts.append("Factual summary to be confirmed from your Desk PC intake & sealed Wall Safe exhibits.")

    if payload.selected_exhibit_bates is not None:
        bates = [str(b).strip()[:32] for b in payload.selected_exhibit_bates if str(b).strip()][:40]
    else:
        bates = [ev.bates_number for ev in (case.evidence_items or []) if ev.bates_number]

    df = DraftFiling(
        case_id=case.id,
        option_id=payload.option_id.strip(),
        backend_template_id=payload.backend_template_id.strip(),
        title=payload.title.strip(),
        rule_citation=payload.rule_citation.strip(),
        status="draft",
        fact_bullets_json=json.dumps(facts),
        selected_exhibit_bates_json=json.dumps(bates),
        include_certificate_of_service=bool(payload.include_certificate_of_service),
        include_unsworn_declaration=bool(payload.include_unsworn_declaration),
        confirmed_separate_pdf_rule=False,
    )
    db.add(df)
    if (getattr(case, "pipeline_stage", "seat") or "seat") in ("seat", "intake", "confirm", "vault"):
        case.pipeline_stage = "library"
    db.commit()
    db.expire_all()
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))


@router.patch("/cases/{case_id}/draft-filings/{filing_id}", response_model=CaseDetailOut)
def update_draft_filing(
    case_id: str,
    filing_id: str,
    payload: DraftFilingUpdateRequest,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    case = load_owned_case_or_404(db, case_id, user_id)
    df = db.scalar(select(DraftFiling).where(DraftFiling.id == filing_id, DraftFiling.case_id == case.id))
    if not df:
        raise HTTPException(status_code=404, detail="Draft filing not found.")
    if payload.fact_bullets is not None:
        clean_facts = [str(b).strip()[:400] for b in payload.fact_bullets if str(b).strip()][:30]
        df.fact_bullets_json = json.dumps(clean_facts)
    if payload.selected_exhibit_bates is not None:
        clean_bates = [str(b).strip()[:32] for b in payload.selected_exhibit_bates if str(b).strip()][:40]
        df.selected_exhibit_bates_json = json.dumps(clean_bates)
    if payload.include_certificate_of_service is not None:
        df.include_certificate_of_service = bool(payload.include_certificate_of_service)
    if payload.include_unsworn_declaration is not None:
        df.include_unsworn_declaration = bool(payload.include_unsworn_declaration)
    if payload.confirmed_separate_pdf_rule is not None:
        df.confirmed_separate_pdf_rule = bool(payload.confirmed_separate_pdf_rule)
    db.commit()
    db.expire_all()
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))


@router.post("/cases/{case_id}/draft-filings/{filing_id}/promote", response_model=CaseDetailOut)
def promote_draft_filing_gate_b(
    case_id: str,
    filing_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    """Server-enforced Gate B: verifies caption, facts, TRCP 21c PII clean, and Separate-PDF rule before FINAL."""
    case = load_owned_case_or_404(db, case_id, user_id)
    df = db.scalar(select(DraftFiling).where(DraftFiling.id == filing_id, DraftFiling.case_id == case.id))
    if not df:
        raise HTTPException(status_code=404, detail="Draft filing not found.")

    reasons: list[str] = []
    if "[MISSING:" in (case.plaintiff_name or "") or "[MISSING:" in (case.defendant_name or "") or "[MISSING:" in (case.court_name or ""):
        reasons.append("Complete Plaintiff, Defendant, and Court Name in your Case Caption first.")

    try:
        facts = json.loads(df.fact_bullets_json or "[]")
        if not isinstance(facts, list):
            facts = []
    except Exception:
        facts = []
    if not facts:
        reasons.append("Add at least one factual point before promoting to FINAL.")

    pii_hits = sum(scan_pii_text("\n".join(str(x) for x in facts)).values())
    if pii_hits > 0:
        reasons.append(f"TRCP 21c PII check found {pii_hits} sensitive number(s) (SSN/account/DOB) in your draft facts — redact before promoting.")

    if not df.confirmed_separate_pdf_rule:
        reasons.append("Confirm the eFileTexas Separate-PDF rule checkbox (Motion, Exhibits, and Proposed Order uploaded as separate PDFs).")

    if reasons:
        raise HTTPException(
            status_code=422,
            detail={"code": "GATE_B_INCOMPLETE", "missing_reasons": reasons, "message": " ".join(reasons)},
        )

    df.status = "final"
    df.promoted_at = datetime.now(timezone.utc)
    if (getattr(case, "pipeline_stage", "seat") or "seat") != "free_roam":
        case.pipeline_stage = "clerk"
    db.add(
        AuditEvent(
            case_id=case.id,
            action="draft_promoted_final_gate_b",
            detail=f"Promoted '{df.title}' to FINAL (eFile-Ready Gate B passed).",
        )
    )
    db.commit()
    db.expire_all()
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))


@router.delete("/cases/{case_id}/draft-filings/{filing_id}", response_model=CaseDetailOut)
def delete_draft_filing(
    case_id: str,
    filing_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    case = load_owned_case_or_404(db, case_id, user_id)
    df = db.scalar(select(DraftFiling).where(DraftFiling.id == filing_id, DraftFiling.case_id == case.id))
    if not df:
        raise HTTPException(status_code=404, detail="Draft filing not found.")
    db.delete(df)
    db.commit()
    db.expire_all()
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))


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


@router.get("/cases/{case_id}/ai/audit")
def get_missing_fields_audit(
    case_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> dict:
    case = load_owned_case_or_404(db, case_id, user_id)
    cartridge = load_cartridge(case.jurisdiction_id)
    return audit_missing_fields(case, cartridge)
