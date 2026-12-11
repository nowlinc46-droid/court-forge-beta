"""Core health, reference catalog, and tenant-scoped case lifecycle routes."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import case_load_options, load_owned_case_or_404, serialize_case
from app.db.database import get_db
from app.db.models import CaseRecord, JurorSeat
from app.schemas import CaseCreateRequest, CaseDetailOut, CaseUpdateRequest
from app.services.auth_service import get_current_user_id
from app.services.cartridge_loader import list_cartridges, load_cartridge
from app.services.case_truth import roll_non_court_day
from app.services.proceeding_profiles import list_proceeding_profiles
from app.services.case_index_fts import delete_case_from_fts
from app.services.seed_service import ensure_sample_case, reset_case_to_blank
from app.services.storage_adapter import get_vault_storage

router = APIRouter(tags=["cases"])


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
def get_default_case(
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    sample = ensure_sample_case(db, owner_user_id=user_id)
    case = load_owned_case_or_404(db, sample.id, user_id)
    return serialize_case(case)


@router.get("/cases", response_model=list[CaseDetailOut])
def list_cases(
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> list[CaseDetailOut]:
    ensure_sample_case(db, owner_user_id=user_id)
    rows = db.scalars(
        select(CaseRecord)
        .options(*case_load_options())
        .where(CaseRecord.owner_user_id == user_id)
    ).all()
    return [serialize_case(c) for c in rows]


@router.post("/cases", response_model=CaseDetailOut, status_code=201)
def create_case(
    payload: CaseCreateRequest,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    existing = db.scalar(select(CaseRecord).where(CaseRecord.case_number == payload.case_number))
    if existing:
        raise HTTPException(status_code=409, detail="A case with that case_number already exists.")
    case = CaseRecord(owner_user_id=user_id, **payload.model_dump())
    db.add(case)
    db.flush()
    for seat in range(1, 7):
        db.add(JurorSeat(case_id=case.id, seat_number=seat, label=f"Juror #{seat}", notes="", status="neutral"))
    db.commit()
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))


@router.get("/cases/{case_id}", response_model=CaseDetailOut)
def get_case(
    case_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    return serialize_case(load_owned_case_or_404(db, case_id, user_id))


@router.patch("/cases/{case_id}", response_model=CaseDetailOut)
def update_case(
    case_id: str,
    payload: CaseUpdateRequest,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    case = load_owned_case_or_404(db, case_id, user_id)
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
    # Keep posture <-> pre_suit <-> served_date strictly consistent
    if "posture" in data and data["posture"]:
        p_norm = str(data["posture"]).strip().lower()
        if p_norm in ("pre_suit", "filed", "served", "answered", "judgment"):
            case.posture = p_norm
            case.pre_suit = p_norm == "pre_suit"
            if p_norm == "pre_suit":
                case.served_date = None
    elif "pre_suit" in data:
        if case.pre_suit:
            case.posture = "pre_suit"
            case.served_date = None
        elif (getattr(case, "posture", "") or "pre_suit") == "pre_suit":
            case.posture = "served" if case.served_date else "filed"
    elif served_iso and case.served_date is not None and (getattr(case, "posture", "") or "pre_suit") in ("pre_suit", "filed"):
        case.pre_suit = False
        case.posture = "served"

    # Auto-infer court_tier from court_name if court_name updated and court_tier wasn't explicitly passed
    if "court_name" in data and "court_tier" not in data:
        cn_low = (case.court_name or "").lower()
        if "justice" in cn_low or "small claims" in cn_low or "jp" in cn_low:
            case.court_tier = "jp_small_claims"
        elif "county court" in cn_low or "county civil" in cn_low:
            case.court_tier = "county"
        elif "district court" in cn_low:
            case.court_tier = "district"

    # Advance pipeline_stage cleanly on seat pick
    if "party_role" in data and (getattr(case, "pipeline_stage", "seat") or "seat") == "seat":
        case.pipeline_stage = "intake"

    # Sync default party_role <-> proceeding_type automatically so seat selection and rooms never drift
    if "proceeding_type" in data and "party_role" not in data:
        pt = str(data["proceeding_type"] or "")
        if pt in ("civil_plaintiff", "administrative"):
            case.party_role = "plaintiff"
        elif pt in ("civil_defense", "criminal_defense"):
            case.party_role = "defendant"
    elif "party_role" in data and "proceeding_type" not in data:
        pr = str(data["party_role"] or "").strip().lower()
        cur_pt = getattr(case, "proceeding_type", "civil_defense") or "civil_defense"
        if pr == "plaintiff" and cur_pt == "civil_defense":
            case.proceeding_type = "civil_plaintiff"
        elif pr == "defendant" and cur_pt == "civil_plaintiff":
            case.proceeding_type = "civil_defense"
    # Auto-derive case.title from real party names when still holding the blank starter placeholder
    if (
        "title" not in data
        and (case.title or "").startswith("Untitled Case Workspace")
        and "[MISSING:" not in (case.plaintiff_name or "")
        and "[MISSING:" not in (case.defendant_name or "")
        and (case.plaintiff_name or "").strip()
        and (case.defendant_name or "").strip()
    ):
        case.title = f"{case.plaintiff_name.strip()} v. {case.defendant_name.strip()}"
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

    # Re-sync cached discovery due dates AND governing rule labels whenever jurisdiction, track, or seat role changes
    if "jurisdiction_id" in data or "proceeding_type" in data or "party_role" in data:
        cartridge = load_cartridge(case.jurisdiction_id)
        days = (cartridge.get("deadline_rules") or {}).get("discovery_response_days")
        proc_id = getattr(case, "proceeding_type", "civil_defense") or "civil_defense"
        if proc_id == "criminal_defense":
            active_disc_cite = "Tex. Code Crim. Proc. Art. 39.14 & Brady v. Maryland"
        elif proc_id == "administrative":
            active_disc_cite = "[NOT SOURCED — verify Texas Agency Hearing Rules]"
        else:
            active_disc_cite = ((cartridge.get("rules") or {}).get("discovery") or {}).get("citation", "[NOT SOURCED]")
        for di in case.discovery_items:
            if (di.category or "").startswith("Discovery ("):
                di.category = f"Discovery ({active_disc_cite})"
            if di.reason_text and ("Governing rule:" in di.reason_text or "Governing state rule:" in di.reason_text):
                marker = "Governing state rule:" if "Governing state rule:" in di.reason_text else "Governing rule:"
                prefix = di.reason_text.split(marker, 1)[0]
                di.reason_text = f"{prefix}Governing rule: {active_disc_cite}. Tap Accept to track this referenced item, or Reject to dismiss."
            s_iso = (getattr(di, "served_date_iso", "") or "").strip()
            if not s_iso:
                continue
            if days is not None and proc_id not in ("criminal_defense", "administrative"):
                try:
                    sd = datetime.strptime(s_iso, "%Y-%m-%d").date()
                    due_d, _, _ = roll_non_court_day(sd + timedelta(days=int(days)))
                    di.response_due_iso = due_d.isoformat()
                except ValueError:
                    di.response_due_iso = ""
            else:
                di.response_due_iso = ""

    db.commit()
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))


@router.post("/cases/{case_id}/reset-blank", response_model=CaseDetailOut)
def reset_blank_workspace(
    case_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    case = load_owned_case_or_404(db, case_id, user_id)
    storage = get_vault_storage()
    for ev in list(case.evidence_items):
        if ev.storage_key:
            storage.delete_key(ev.storage_key)
    delete_case_from_fts(db, case.id)
    reset_case_to_blank(db, case)
    db.expire_all()
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))
