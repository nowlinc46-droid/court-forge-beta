"""Courtroom & Clerk Clerical Logs: Jurors, Claim-to-Proof, Witnesses, Service Proofs, Objections, Ledger."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import load_owned_case_or_404, serialize_case, validate_linked_bates
from app.db.database import get_db
from app.db.models import (
    ClaimElement,
    JurorSeat,
    LedgerEntry,
    ObjectionLogEntry,
    ServiceProofEntry,
    WitnessEntry,
)
from app.schemas import (
    CaseDetailOut,
    ClaimElementCreate,
    ClaimElementUpdate,
    JurorSeatOut,
    JurorSeatUpdate,
    LedgerEntryCreate,
    ObjectionLogCreate,
    ObjectionLogUpdate,
    ServiceProofCreate,
    ServiceProofUpdate,
    WitnessCreate,
    WitnessUpdate,
)
from app.services.auth_service import get_current_user_id

router = APIRouter(tags=["courtroom"])


@router.patch("/cases/{case_id}/jurors/{seat_id}", response_model=JurorSeatOut)
def update_juror_seat(
    case_id: str,
    seat_id: str,
    payload: JurorSeatUpdate,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> JurorSeatOut:
    case = load_owned_case_or_404(db, case_id, user_id)
    seat = db.scalar(select(JurorSeat).where(JurorSeat.id == seat_id, JurorSeat.case_id == case.id))
    if not seat:
        raise HTTPException(status_code=404, detail="Juror seat not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(seat, k, v)
    db.commit()
    db.refresh(seat)
    return seat


@router.post("/cases/{case_id}/claims", response_model=CaseDetailOut, status_code=201)
def add_claim_element(
    case_id: str,
    payload: ClaimElementCreate,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    """User-driven Claim-to-Proof slot linking user-stated elements to sealed exhibits."""
    case = load_owned_case_or_404(db, case_id, user_id)
    ref = validate_linked_bates(case, payload.linked_bates)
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
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))


@router.patch("/cases/{case_id}/claims/{claim_id}", response_model=CaseDetailOut)
def update_claim_element(
    case_id: str,
    claim_id: str,
    payload: ClaimElementUpdate,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    case = load_owned_case_or_404(db, case_id, user_id)
    el = db.scalar(select(ClaimElement).where(ClaimElement.id == claim_id, ClaimElement.case_id == case.id))
    if not el:
        raise HTTPException(status_code=404, detail="Claim element not found.")
    if payload.linked_bates is not None:
        el.linked_bates = validate_linked_bates(case, payload.linked_bates)
    if payload.status is not None:
        el.status = payload.status
    if payload.missing_note is not None:
        el.missing_note = payload.missing_note.strip()
    db.commit()
    db.expire_all()
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))


@router.delete("/cases/{case_id}/claims/{claim_id}", response_model=CaseDetailOut)
def delete_claim_element(
    case_id: str,
    claim_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    case = load_owned_case_or_404(db, case_id, user_id)
    el = db.scalar(select(ClaimElement).where(ClaimElement.id == claim_id, ClaimElement.case_id == case.id))
    if not el:
        raise HTTPException(status_code=404, detail="Claim element not found.")
    db.delete(el)
    db.commit()
    db.expire_all()
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))


@router.post("/cases/{case_id}/witnesses", response_model=CaseDetailOut, status_code=201)
def add_witness(
    case_id: str,
    payload: WitnessCreate,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    case = load_owned_case_or_404(db, case_id, user_id)
    ref = validate_linked_bates(case, payload.linked_bates)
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
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))


@router.patch("/cases/{case_id}/witnesses/{witness_id}", response_model=CaseDetailOut)
def update_witness(
    case_id: str,
    witness_id: str,
    payload: WitnessUpdate,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    case = load_owned_case_or_404(db, case_id, user_id)
    row = db.scalar(select(WitnessEntry).where(WitnessEntry.id == witness_id, WitnessEntry.case_id == case.id))
    if not row:
        raise HTTPException(status_code=404, detail="Witness not found.")
    if payload.subpoena_status is not None:
        row.subpoena_status = payload.subpoena_status
    if payload.linked_bates is not None:
        row.linked_bates = validate_linked_bates(case, payload.linked_bates)
    if payload.notes is not None:
        row.notes = payload.notes.strip()
    db.commit()
    db.expire_all()
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))


@router.delete("/cases/{case_id}/witnesses/{witness_id}", response_model=CaseDetailOut)
def delete_witness(
    case_id: str,
    witness_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    case = load_owned_case_or_404(db, case_id, user_id)
    row = db.scalar(select(WitnessEntry).where(WitnessEntry.id == witness_id, WitnessEntry.case_id == case.id))
    if not row:
        raise HTTPException(status_code=404, detail="Witness not found.")
    db.delete(row)
    db.commit()
    db.expire_all()
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))


@router.post("/cases/{case_id}/service-proofs", response_model=CaseDetailOut, status_code=201)
def add_service_proof(
    case_id: str,
    payload: ServiceProofCreate,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    case = load_owned_case_or_404(db, case_id, user_id)
    ref = validate_linked_bates(case, payload.linked_bates)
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
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))


@router.patch("/cases/{case_id}/service-proofs/{proof_id}", response_model=CaseDetailOut)
def update_service_proof(
    case_id: str,
    proof_id: str,
    payload: ServiceProofUpdate,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    case = load_owned_case_or_404(db, case_id, user_id)
    row = db.scalar(select(ServiceProofEntry).where(ServiceProofEntry.id == proof_id, ServiceProofEntry.case_id == case.id))
    if not row:
        raise HTTPException(status_code=404, detail="Service proof not found.")
    if payload.date_served is not None:
        row.date_served = payload.date_served.strip()
    if payload.tracking_number is not None:
        row.tracking_number = payload.tracking_number.strip()
    if payload.linked_bates is not None:
        row.linked_bates = validate_linked_bates(case, payload.linked_bates)
    db.commit()
    db.expire_all()
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))


@router.delete("/cases/{case_id}/service-proofs/{proof_id}", response_model=CaseDetailOut)
def delete_service_proof(
    case_id: str,
    proof_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    case = load_owned_case_or_404(db, case_id, user_id)
    row = db.scalar(select(ServiceProofEntry).where(ServiceProofEntry.id == proof_id, ServiceProofEntry.case_id == case.id))
    if not row:
        raise HTTPException(status_code=404, detail="Service proof not found.")
    db.delete(row)
    db.commit()
    db.expire_all()
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))


@router.post("/cases/{case_id}/objections", response_model=CaseDetailOut, status_code=201)
def add_objection_log(
    case_id: str,
    payload: ObjectionLogCreate,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    case = load_owned_case_or_404(db, case_id, user_id)
    ref = validate_linked_bates(case, payload.linked_bates)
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
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))


@router.patch("/cases/{case_id}/objections/{log_id}", response_model=CaseDetailOut)
def update_objection_log(
    case_id: str,
    log_id: str,
    payload: ObjectionLogUpdate,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    case = load_owned_case_or_404(db, case_id, user_id)
    row = db.scalar(select(ObjectionLogEntry).where(ObjectionLogEntry.id == log_id, ObjectionLogEntry.case_id == case.id))
    if not row:
        raise HTTPException(status_code=404, detail="Objection log entry not found.")
    if payload.ruling is not None:
        row.ruling = payload.ruling
    if payload.notes is not None:
        row.notes = payload.notes.strip()
    db.commit()
    db.expire_all()
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))


@router.delete("/cases/{case_id}/objections/{log_id}", response_model=CaseDetailOut)
def delete_objection_log(
    case_id: str,
    log_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    case = load_owned_case_or_404(db, case_id, user_id)
    row = db.scalar(select(ObjectionLogEntry).where(ObjectionLogEntry.id == log_id, ObjectionLogEntry.case_id == case.id))
    if not row:
        raise HTTPException(status_code=404, detail="Objection log entry not found.")
    db.delete(row)
    db.commit()
    db.expire_all()
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))


@router.post("/cases/{case_id}/ledger", response_model=CaseDetailOut, status_code=201)
def add_ledger_entry(
    case_id: str,
    payload: LedgerEntryCreate,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    """Pure clerical arithmetic ledger (documented expenses, credits, demands, offers — zero multiplier advice)."""
    case = load_owned_case_or_404(db, case_id, user_id)
    ref = validate_linked_bates(case, payload.linked_bates)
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
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))


@router.delete("/cases/{case_id}/ledger/{entry_id}", response_model=CaseDetailOut)
def delete_ledger_entry(
    case_id: str,
    entry_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    case = load_owned_case_or_404(db, case_id, user_id)
    row = db.scalar(select(LedgerEntry).where(LedgerEntry.id == entry_id, LedgerEntry.case_id == case.id))
    if not row:
        raise HTTPException(status_code=404, detail="Ledger entry not found.")
    db.delete(row)
    db.commit()
    db.expire_all()
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))
