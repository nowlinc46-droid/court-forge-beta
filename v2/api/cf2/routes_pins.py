"""Review Pins API (Keep / Edit / Cut + Note bar) across all 15 stations.

Stored inside Case.m6_state['review_pins'] so zero SQLite schema migrations are required.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from cf2.db import get_db
from cf2.models import Case

router = APIRouter(prefix="/api/v2/cases/{case_id}/pins")
VALID_ACTIONS = {"keep", "edit", "cut"}


class PinCreateIn(BaseModel):
    station_id: str
    target_text: str = ""
    action: str = "edit"  # keep | edit | cut
    note: str = ""


class PinPatchIn(BaseModel):
    action: str | None = None
    note: str | None = None
    target_text: str | None = None


def _case(db: Session, case_id: str) -> Case:
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(404, "Case not found")
    return case


def _get_pins(case: Case) -> list[dict]:
    raw = (case.m6_state or {}).get("review_pins")
    return list(raw) if isinstance(raw, list) else []


def _save_pins(case: Case, pins: list[dict]) -> None:
    case.m6_state = {**(case.m6_state or {}), "review_pins": pins}


@router.get("")
def list_pins(case_id: str, db: Session = Depends(get_db)):
    case = _case(db, case_id)
    return {"pins": _get_pins(case)}


@router.post("", status_code=201)
def create_pin(case_id: str, body: PinCreateIn, db: Session = Depends(get_db)):
    case = _case(db, case_id)
    action = (body.action or "edit").strip().lower()
    if action not in VALID_ACTIONS:
        raise HTTPException(422, "Action must be keep, edit, or cut.")
    pin = {
        "id": f"pin_{uuid.uuid4().hex[:10]}",
        "station_id": (body.station_id or case.current_station or "S01").strip()[:16],
        "target_text": (body.target_text or "").strip()[:300],
        "action": action,
        "note": (body.note or "").strip()[:600],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    pins = _get_pins(case)
    pins.insert(0, pin)
    _save_pins(case, pins)
    db.commit()
    return {"pin": pin, "pins": pins}


@router.patch("/{pin_id}")
def update_pin(case_id: str, pin_id: str, body: PinPatchIn, db: Session = Depends(get_db)):
    case = _case(db, case_id)
    pins = _get_pins(case)
    target = next((p for p in pins if p.get("id") == pin_id), None)
    if not target:
        raise HTTPException(404, "Pin not found")
    if body.action is not None:
        act = body.action.strip().lower()
        if act not in VALID_ACTIONS:
            raise HTTPException(422, "Action must be keep, edit, or cut.")
        target["action"] = act
    if body.note is not None:
        target["note"] = body.note.strip()[:600]
    if body.target_text is not None:
        target["target_text"] = body.target_text.strip()[:300]
    _save_pins(case, pins)
    db.commit()
    return {"pin": target, "pins": pins}


@router.delete("/{pin_id}")
def delete_pin(case_id: str, pin_id: str, db: Session = Depends(get_db)):
    case = _case(db, case_id)
    pins = [p for p in _get_pins(case) if p.get("id") != pin_id]
    _save_pins(case, pins)
    db.commit()
    return {"pins": pins}
