"""M6 routes: Interactive back-wing actions & clerk-acceptable .docx builders for Stations 11-15."""
from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.services.case_truth import roll_non_court_day
from cf2 import clocks, docx_builder
from cf2.db import get_db
from cf2.models import Case, DiscoveryItem, Exhibit, Fact, Party
from cf2.routes_m5 import _out as m5_out

router = APIRouter(prefix="/api/v2/cases/{case_id}/m6")

VALID_DOC_KINDS = {
    "jp_discovery_leave",
    "initial_disclosures",
    "nonsuit",
    "msj_response",
    "jury_demand",
    "trial_binder",
    "new_trial",
    "notice_of_appeal",
    "abstract_of_judgment",
}


def _case(db: Session, case_id: str) -> Case:
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(404, "Case not found")
    return case


def _m6_payload(db: Session, case: Case) -> dict:
    base = m5_out(case)
    st = dict(case.m6_state or {})
    items = db.scalars(select(DiscoveryItem).where(DiscoveryItem.case_id == case.id)).all()
    exhibits = db.scalars(select(Exhibit).where(Exhibit.case_id == case.id).order_by(Exhibit.locker_no)).all()
    facts = db.scalars(
        select(Fact).where(Fact.case_id == case.id, Fact.confirmed.is_(True), Fact.kind.in_(("event", "money")))
    ).all()
    witnesses = db.scalars(select(Party).where(Party.case_id == case.id, Party.side == "witness")).all()

    return {
        **base,
        "state": {
            "discovery_mode": st.get("discovery_mode", ""),  # jp_leave | jp_none | disclosures_ready
            "mediation_status": st.get("mediation_status", ""),  # scheduled | settled | no_settlement
            "msj_status": st.get("msj_status", ""),  # none | traditional | no_evidence | jp_summary
            "trial_mode": st.get("trial_mode", ""),  # bench | jury
            "rehearsed_steps": list(st.get("rehearsed_steps") or []),
            "post_door": st.get("post_door", ""),  # new_trial | appeal | enforcement
            "judgment_outcome": st.get("judgment_outcome", ""),  # plaintiff_won | defendant_won | agreed
            "judgment_amount": st.get("judgment_amount", None),
        },
        "discovery_items": [
            {
                "id": it.id,
                "direction": it.direction,
                "kind": it.kind,
                "served_on": it.served_on.isoformat() if it.served_on else None,
                "due_on": it.due_on.isoformat() if it.due_on else None,
            }
            for it in items
        ],
        "exhibits": [
            {
                "id": ex.id,
                "code": f"EX-{ex.locker_no:02d}",
                "label": ex.label or ex.filename,
                "affidavit": bool(ex.affidavit),
                "claims": [
                    clocks.CLAIM_FAMILIES[c]["label"]
                    for c in ((st.get("exhibit_claims") or {}).get(ex.id) or [])
                    if c in clocks.CLAIM_FAMILIES
                ],
                "proof_note": str((st.get("exhibit_notes") or {}).get(ex.id) or ""),
            }
            for ex in exhibits
        ],
        "facts": [{"id": f.id, "kind": f.kind, "text": f.text} for f in facts],
        "witnesses": [{"id": w.id, "name": w.name} for w in witnesses if w.name],
    }


class M6StateIn(BaseModel):
    discovery_mode: str | None = None
    mediation_status: str | None = None
    msj_status: str | None = None
    trial_mode: str | None = None
    rehearse_step: int | None = None
    post_door: str | None = None
    judgment_outcome: str | None = None
    judgment_amount: float | None = None


class DiscoveryItemIn(BaseModel):
    direction: str  # sent | received
    kind: str  # production | interrogatories | admissions
    served_on: date | None = None


@router.get("")
def get_m6(case_id: str, db: Session = Depends(get_db)):
    return _m6_payload(db, _case(db, case_id))


@router.put("/state")
def put_m6_state(case_id: str, body: M6StateIn, db: Session = Depends(get_db)):
    case = _case(db, case_id)
    st = dict(case.m6_state or {})
    for k in ("discovery_mode", "mediation_status", "msj_status", "trial_mode", "post_door", "judgment_outcome", "judgment_amount"):
        v = getattr(body, k)
        if v is not None:
            st[k] = v
    if body.rehearse_step is not None:
        steps = list(st.get("rehearsed_steps") or [])
        if body.rehearse_step not in steps:
            steps.append(body.rehearse_step)
        st["rehearsed_steps"] = sorted(steps)
    case.m6_state = st
    db.commit()
    return _m6_payload(db, case)


@router.post("/discovery", status_code=201)
def add_discovery_item(case_id: str, body: DiscoveryItemIn, db: Session = Depends(get_db)):
    case = _case(db, case_id)
    if body.direction not in ("sent", "received"):
        raise HTTPException(422, "Invalid direction")
    if body.kind not in ("production", "interrogatories", "admissions"):
        raise HTTPException(422, "Invalid discovery type")
    served = body.served_on or clocks.today_tx()
    due, _, _ = roll_non_court_day(served + timedelta(days=30))
    db.add(DiscoveryItem(case_id=case.id, direction=body.direction, kind=body.kind, served_on=served, due_on=due))
    db.commit()
    return _m6_payload(db, case)


@router.delete("/discovery/{item_id}")
def delete_discovery_item(case_id: str, item_id: str, db: Session = Depends(get_db)):
    case = _case(db, case_id)
    it = db.get(DiscoveryItem, item_id)
    if it and it.case_id == case.id:
        db.delete(it)
        db.commit()
    return _m6_payload(db, case)


@router.get("/docx/{doc_kind}")
def download_m6_docx(case_id: str, doc_kind: str, db: Session = Depends(get_db)):
    if doc_kind not in VALID_DOC_KINDS:
        raise HTTPException(404, "Unknown document type")
    case = _case(db, case_id)
    parties = db.scalars(select(Party).where(Party.case_id == case.id)).all()
    facts = db.scalars(select(Fact).where(Fact.case_id == case.id, Fact.confirmed.is_(True))).all()
    exhibits = db.scalars(select(Exhibit).where(Exhibit.case_id == case.id).order_by(Exhibit.locker_no)).all()
    blob, filename = docx_builder.build_m6_docx(doc_kind, case, parties, facts, exhibits)
    return Response(
        content=blob,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/complete")
def complete_case(case_id: str, db: Session = Depends(get_db)):
    """Mark a case complete from Station 15."""
    case = _case(db, case_id)
    case.current_station = "CLOSED"
    db.commit()
    return {"id": case.id, "current_station": case.current_station}
