"""M1 routes: Station 2 (story, parties, contact) and Station 3 (clocks)."""
from __future__ import annotations

import os
import re
import uuid
from datetime import date
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from cf2 import clocks, intake
from cf2.db import API_ROOT, get_db
from cf2.models import Case, Clock, Exhibit, Fact, Party

router = APIRouter(prefix="/api/v2/cases/{case_id}")
VAULT = Path(os.environ.get("CF2_VAULT_DIR") or (API_ROOT / "data" / "vault"))
MAX_UPLOAD = 25 * 1024 * 1024


def _case(db: Session, case_id: str, station: str | None = None) -> Case:
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(404, "Case not found")
    if station and station not in (case.unlocked or []):
        raise HTTPException(409, f"{station} is locked. Its lesson is open, but actions unlock in order.")
    return case


def _party_out(p: Party) -> dict:
    return {"id": p.id, "side": p.side, "name": p.name, "is_user": p.is_user, "confirmed": p.confirmed,
            "address": p.address, "phone": p.phone, "email": p.email, "source": p.source}


def _fact_out(f: Fact) -> dict:
    return {"id": f.id, "kind": f.kind, "text": f.text, "quote": f.quote,
            "occurred_on": f.occurred_on.isoformat() if f.occurred_on else None,
            "amount": f.amount, "money_role": f.money_role, "confirmed": f.confirmed, "source": f.source}


def _s02_out(db: Session, case: Case, run: dict | None = None) -> dict:
    parties = db.scalars(select(Party).where(Party.case_id == case.id)).all()
    facts = db.scalars(select(Fact).where(Fact.case_id == case.id).order_by(Fact.occurred_on)).all()
    return {
        "run": run,
        "story_runs": case.story_runs or 0,
        "court_name": case.court_name,
        "county": case.county,
        "cause_number": case.cause_number,
        "served_on_suggested": case.served_on_suggested.isoformat() if case.served_on_suggested else None,
        "parties": [_party_out(p) for p in parties],
        "facts": [_fact_out(f) for f in facts],
    }


# ---------------- Station 2
class StoryIn(BaseModel):
    text: str


class ConfirmIn(BaseModel):
    confirmed: bool = True
    text: str | None = None  # optional pencil edit


class NewPartyIn(BaseModel):
    side: str
    spoken: str


class ContactIn(BaseModel):
    field: str  # address | phone | email
    spoken: str


@router.get("/stations/S02")
def get_s02(case_id: str, db: Session = Depends(get_db)):
    return _s02_out(db, _case(db, case_id))


@router.post("/stations/S02/story")
def post_story(case_id: str, body: StoryIn, db: Session = Depends(get_db)):
    case = _case(db, case_id, "S02")
    if len(body.text.strip()) < 10:
        raise HTTPException(422, "Tell a little more of the story (at least a sentence).")
    run = intake.ingest_story(db, case, body.text[:100_000], source="voice")
    db.commit()
    return _s02_out(db, case, run)


@router.post("/stations/S02/document")
async def post_document(case_id: str, file: UploadFile = File(...), db: Session = Depends(get_db)):
    case = _case(db, case_id, "S02")
    data = await file.read()
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "File is larger than 25 MB.")
    name = re.sub(r"[^A-Za-z0-9._ -]", "_", file.filename or "document")[:120]
    folder = VAULT / case.id
    folder.mkdir(parents=True, exist_ok=True)
    key = f"{uuid.uuid4().hex[:10]}_{name}"
    (folder / key).write_bytes(data)
    count = len(db.scalars(select(Exhibit.id).where(Exhibit.case_id == case.id)).all())
    mime = file.content_type or ""
    stem = re.sub(r"\.[a-z0-9]{2,5}$", "", name, flags=re.IGNORECASE).replace("_", " ").strip() or name
    is_img = mime.startswith("image/") or name.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".gif"))
    db.add(Exhibit(case_id=case.id, locker_no=count + 1, label=stem, filename=name, storage_key=f"{case.id}/{key}",
                   mime=mime, size_bytes=len(data), is_image=is_img, origin="served_papers"))

    text = ""
    lower = name.lower()
    if lower.endswith(".pdf"):
        import fitz  # PyMuPDF

        with fitz.open(stream=data, filetype="pdf") as pdf:
            text = "\n".join(page.get_text() for page in pdf)
    elif lower.endswith(".txt"):
        text = data.decode("utf-8", errors="ignore")

    run = {"status": "stored", "provider": "none", "added": 0}
    if len(text.strip()) >= 10:
        run = intake.ingest_story(db, case, text, source="doc")
    run["vault_locker"] = count + 1
    db.commit()
    return _s02_out(db, case, run)


@router.patch("/facts/{fact_id}")
def confirm_fact(case_id: str, fact_id: str, body: ConfirmIn, db: Session = Depends(get_db)):
    case = _case(db, case_id)
    f = db.get(Fact, fact_id)
    if not f or f.case_id != case.id:
        raise HTTPException(404, "Card not found")
    if body.text is not None and body.text.strip():
        f.text = intake._clip(body.text, 240)
        f.source = "manual"
    f.confirmed = body.confirmed
    db.commit()
    return _s02_out(db, case)


@router.delete("/facts/{fact_id}")
def reject_fact(case_id: str, fact_id: str, db: Session = Depends(get_db)):
    case = _case(db, case_id)
    db.execute(delete(Fact).where(Fact.id == fact_id, Fact.case_id == case.id))
    db.commit()
    return _s02_out(db, case)


@router.post("/parties")
def add_party(case_id: str, body: NewPartyIn, db: Session = Depends(get_db)):
    case = _case(db, case_id, "S02")
    if body.side not in ("plaintiff", "defendant", "witness", "opposing_counsel"):
        raise HTTPException(422, "Unknown side")
    name = intake.safe_name(body.spoken)
    if len(name) < 2:
        raise HTTPException(422, "I didn't catch a name. Try saying it again.")
    is_user = body.side == case.role
    if body.side in ("plaintiff", "defendant"):
        db.execute(delete(Party).where(Party.case_id == case.id, Party.side == body.side, Party.is_user == is_user,
                                       Party.confirmed.is_(False)))
    db.add(Party(case_id=case.id, side=body.side, name=name, is_user=is_user, source="voice"))
    db.commit()
    return _s02_out(db, case)


@router.patch("/parties/{party_id}")
def confirm_party(case_id: str, party_id: str, body: ConfirmIn, db: Session = Depends(get_db)):
    case = _case(db, case_id)
    p = db.get(Party, party_id)
    if not p or p.case_id != case.id:
        raise HTTPException(404, "Card not found")
    if body.text is not None and body.text.strip():
        p.name = intake.safe_name(body.text)
    p.confirmed = body.confirmed
    db.commit()
    return _s02_out(db, case)


@router.delete("/parties/{party_id}")
def reject_party(case_id: str, party_id: str, db: Session = Depends(get_db)):
    case = _case(db, case_id)
    p = db.get(Party, party_id)
    if p and p.case_id == case.id:
        if p.is_user and (p.address or p.phone or p.email):
            p.name, p.confirmed = "", False  # keep contact info, drop the wrong name
        else:
            db.delete(p)
    db.commit()
    return _s02_out(db, case)


@router.put("/stations/S02/contact")
def put_contact(case_id: str, body: ContactIn, db: Session = Depends(get_db)):
    case = _case(db, case_id, "S02")
    norm = {"address": intake.normalize_address, "phone": intake.normalize_phone, "email": intake.normalize_email}
    if body.field not in norm:
        raise HTTPException(422, "Unknown field")
    value = norm[body.field](body.spoken)
    if not value:
        hint = {"address": "street number, street, city, state, and ZIP",
                "phone": "all 10 digits", "email": "like name at example dot com"}[body.field]
        raise HTTPException(422, f"I didn't catch a valid {body.field}. Try again: {hint}.")
    me = db.scalars(select(Party).where(Party.case_id == case.id, Party.is_user.is_(True), Party.side == case.role)).first()
    if not me:
        me = Party(case_id=case.id, side=case.role, is_user=True, source="voice")
        db.add(me)
    setattr(me, body.field, value)
    db.commit()
    return _s02_out(db, case)


# ---------------- Station 3
class S03In(BaseModel):
    served_on: date | None = None
    incident_on: date | None = None
    claim_family: str | None = None
    dtpa_notice: str | None = None
    dtpa_notice_on: date | None = None


def compute_clocks(db: Session, case: Case) -> list[dict]:
    results: list[clocks.ClockResult] = []
    if case.served_on and case.court_tier:
        results.append(clocks.answer_deadline(case.court_tier, case.served_on))
    if case.role == "plaintiff" and case.claim_family in clocks.CLAIM_FAMILIES and case.incident_on:
        results.append(clocks.limitations_deadline(case.claim_family, case.incident_on))
    if case.role == "plaintiff" and case.claim_family == "dtpa" and case.dtpa_notice == "sent" and case.dtpa_notice_on:
        results.append(clocks.dtpa_notice_clock(case.dtpa_notice_on))
    if case.role == "defendant" and case.incident_on:
        results.append(clocks.defendant_limitations_check(case.incident_on))

    db.execute(delete(Clock).where(Clock.case_id == case.id, Clock.station_id == "S03"))
    for r in results:
        db.add(Clock(case_id=case.id, station_id="S03", kind=r.kind, label=r.label, basis=r.basis, roll_note=r.roll_note,
                     trigger_date=r.trigger_date, due_date=r.due_date, rule_cite=r.rule_cite))
    as_of = clocks.today_tx()
    return [r.as_dict(as_of) for r in results]


def _s03_out(case: Case, clock_list: list[dict]) -> dict:
    return {
        "served_on": case.served_on.isoformat() if case.served_on else None,
        "served_on_suggested": case.served_on_suggested.isoformat() if case.served_on_suggested else None,
        "incident_on": case.incident_on.isoformat() if case.incident_on else None,
        "claim_family": case.claim_family,
        "dtpa_notice": case.dtpa_notice,
        "dtpa_notice_on": case.dtpa_notice_on.isoformat() if case.dtpa_notice_on else None,
        "claim_families": [{"id": k, "label": v["label"], "years": v["years"]} for k, v in clocks.CLAIM_FAMILIES.items()],
        "today": clocks.today_tx().isoformat(),
        "clocks": clock_list,
    }


@router.get("/stations/S03")
def get_s03(case_id: str, db: Session = Depends(get_db)):
    case = _case(db, case_id)
    out = _s03_out(case, compute_clocks(db, case))
    db.commit()
    return out


@router.put("/stations/S03")
def put_s03(case_id: str, body: S03In, db: Session = Depends(get_db)):
    case = _case(db, case_id, "S03")
    today = clocks.today_tx()
    for field in ("served_on", "incident_on", "dtpa_notice_on"):
        v = getattr(body, field)
        if v is not None:
            if v > today:
                raise HTTPException(422, "That date is in the future. Tap a date on or before today.")
            setattr(case, field, v)
    if body.claim_family is not None:
        if body.claim_family not in clocks.CLAIM_FAMILIES:
            raise HTTPException(422, "Unknown claim type")
        case.claim_family = body.claim_family
    if body.dtpa_notice is not None:
        if body.dtpa_notice not in ("sent", "not_yet"):
            raise HTTPException(422, "Unknown notice answer")
        case.dtpa_notice = body.dtpa_notice
    out = _s03_out(case, compute_clocks(db, case))
    db.commit()
    return out
