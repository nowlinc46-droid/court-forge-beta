"""Discovery, Conflicts, Timeline, and Document-Sourced Deadlines routes."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import load_owned_case_or_404, serialize_case, validate_linked_bates
from app.db.database import get_db
from app.db.models import ConflictEntry, DeadlineEntry, DiscoveryItem, TimelineEvent
from app.schemas import (
    CaseDetailOut,
    ConflictEntryCreate,
    ConflictEntryOut,
    CustomDeadlineCreate,
    DecisionRequest,
    DiscoveryServeRequest,
    TimelineEventCreate,
    TimelineEventOut,
)
from app.services.auth_service import get_current_user_id
from app.services.cartridge_loader import load_cartridge
from app.services.case_truth import roll_non_court_day

router = APIRouter(tags=["discovery"])


@router.post("/cases/{case_id}/timeline", response_model=TimelineEventOut, status_code=201)
def add_timeline_event(
    case_id: str,
    payload: TimelineEventCreate,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> TimelineEventOut:
    case = load_owned_case_or_404(db, case_id, user_id)
    data = payload.model_dump()
    data["linked_bates"] = validate_linked_bates(case, data.get("linked_bates", ""))
    ev = TimelineEvent(case_id=case.id, **data)
    db.add(ev)
    db.commit()
    db.refresh(ev)
    return ev


@router.post("/cases/{case_id}/conflicts", response_model=ConflictEntryOut, status_code=201)
def add_conflict(
    case_id: str,
    payload: ConflictEntryCreate,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> ConflictEntryOut:
    case = load_owned_case_or_404(db, case_id, user_id)
    data = payload.model_dump()
    data["linked_bates"] = validate_linked_bates(case, data.get("linked_bates", ""))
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
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    case = load_owned_case_or_404(db, case_id, user_id)
    cf = db.scalar(select(ConflictEntry).where(ConflictEntry.id == conflict_id, ConflictEntry.case_id == case.id))
    if not cf:
        raise HTTPException(status_code=404, detail="Conflict proposal not found.")
    cf.status = "accepted" if payload.decision == "accept" else "rejected"
    db.commit()
    db.expire_all()
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))


@router.post("/cases/{case_id}/discovery/{item_id}/decide", response_model=CaseDetailOut)
def decide_discovery_proposal(
    case_id: str,
    item_id: str,
    payload: DecisionRequest,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    case = load_owned_case_or_404(db, case_id, user_id)
    di = db.scalar(select(DiscoveryItem).where(DiscoveryItem.id == item_id, DiscoveryItem.case_id == case.id))
    if not di:
        raise HTTPException(status_code=404, detail="Discovery item not found.")
    di.status = "accepted" if payload.decision == "accept" else "rejected"
    db.commit()
    db.expire_all()
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))


@router.post("/cases/{case_id}/discovery/{item_id}/serve", response_model=CaseDetailOut)
def mark_discovery_served(
    case_id: str,
    item_id: str,
    payload: DiscoveryServeRequest,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    """Record Date Served on an Accepted Discovery item and compute response due date strictly from active state cartridge."""
    case = load_owned_case_or_404(db, case_id, user_id)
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
        due_d, _, _ = roll_non_court_day(served_d + timedelta(days=int(days)))
        di.response_due_iso = due_d.isoformat()
    else:
        di.response_due_iso = ""
    db.commit()
    db.expire_all()
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))


@router.post("/cases/{case_id}/discovery/{item_id}/received", response_model=CaseDetailOut)
def toggle_discovery_received(
    case_id: str,
    item_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    """Toggle an accepted discovery item between 'accepted' (open) and 'received' (satisfied)."""
    case = load_owned_case_or_404(db, case_id, user_id)
    di = db.scalar(select(DiscoveryItem).where(DiscoveryItem.id == item_id, DiscoveryItem.case_id == case.id))
    if not di:
        raise HTTPException(status_code=404, detail="Discovery item not found.")
    di.status = "accepted" if di.status == "received" else "received"
    db.commit()
    db.expire_all()
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))


@router.post("/cases/{case_id}/deadlines", response_model=CaseDetailOut, status_code=201)
def add_custom_deadline(
    case_id: str,
    payload: CustomDeadlineCreate,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    """Add a Document-Sourced Custom Deadline (e.g. printed on an Agency Notice or Scheduling Order)."""
    case = load_owned_case_or_404(db, case_id, user_id)
    src_bates = validate_linked_bates(case, payload.source_bates)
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
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))


@router.patch("/cases/{case_id}/deadlines/{deadline_id}/toggle", response_model=CaseDetailOut)
def toggle_custom_deadline(
    case_id: str,
    deadline_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    case = load_owned_case_or_404(db, case_id, user_id)
    dl = db.scalar(select(DeadlineEntry).where(DeadlineEntry.id == deadline_id, DeadlineEntry.case_id == case.id))
    if not dl:
        raise HTTPException(status_code=404, detail="Custom deadline not found.")
    dl.completed = not dl.completed
    db.commit()
    db.expire_all()
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))


@router.delete("/cases/{case_id}/deadlines/{deadline_id}", response_model=CaseDetailOut)
def delete_custom_deadline(
    case_id: str,
    deadline_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    case = load_owned_case_or_404(db, case_id, user_id)
    dl = db.scalar(select(DeadlineEntry).where(DeadlineEntry.id == deadline_id, DeadlineEntry.case_id == case.id))
    if not dl:
        raise HTTPException(status_code=404, detail="Custom deadline not found.")
    db.delete(dl)
    db.commit()
    db.expire_all()
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))
