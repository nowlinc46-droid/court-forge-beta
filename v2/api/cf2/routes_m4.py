"""M4 routes: Clerk's Hall (Station 8 E-Filing, Station 9 Service, Station 10 Default/Set-Aside)."""
from __future__ import annotations

import os
import re
import uuid
from datetime import date, timedelta
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.services.case_truth import roll_non_court_day
from cf2 import clocks, docx_builder
from cf2.db import API_ROOT, get_db
from cf2.models import Case, Clock, Filing, Party, ServiceEvent

router = APIRouter(prefix="/api/v2/cases/{case_id}")
MAX_UPLOAD = 25 * 1024 * 1024

CAUSE_RE = re.compile(
    r"(?:cause\s*(?:no\.?|number)\s*[:#]?\s*)?(\b\d{2,4}[-/][A-Z0-9]{1,6}[-/]\d{3,8}\b|\b[A-Z]{1,4}-\d{2,4}-\d{3,8}\b)",
    re.IGNORECASE,
)

PLAINTIFF_SERVICE_METHODS = [
    {"id": "constable", "label": "County Constable", "hint": "Most common in Texas JP & County Courts (TRCP 103)"},
    {"id": "sheriff", "label": "County Sheriff", "hint": "Official county service (TRCP 103)"},
    {"id": "process_server", "label": "Certified Process Server", "hint": "JBCC-certified private server (TRCP 103)"},
    {"id": "certified_mail", "label": "Clerk Certified Mail", "hint": "Sent by the Court Clerk, return receipt requested (TRCP 106)"},
    {"id": "substituted", "label": "Court-Ordered Substituted Service", "hint": "Requires judge's order after failed attempts (TRCP 106(b))"},
]

DEFENDANT_SERVICE_METHODS = [
    {"id": "efile_eservice", "label": "eFileTexas Electronic Service", "hint": "Automatic copy sent to Plaintiff's lawyer/email (TRCP 21a)"},
    {"id": "certified_mail", "label": "Certified Mail", "hint": "USPS certified mail to Plaintiff or counsel (TRCP 21a)"},
    {"id": "email", "label": "Email Service", "hint": "Direct email copy when permitted (TRCP 21a)"},
    {"id": "hand_delivery", "label": "Hand Delivery", "hint": "Delivered in person with signed receipt (TRCP 21a)"},
]


def _vault_dir() -> Path:
    return Path(os.environ.get("CF2_VAULT_DIR") or (API_ROOT / "data" / "vault"))


def _case(db: Session, case_id: str, require_station: str | None = None) -> Case:
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(404, "Case not found")
    if require_station and require_station not in (case.unlocked or []):
        raise HTTPException(409, f"{require_station} is locked. Its lesson is open, but actions unlock in order.")
    return case


def _extract_cause_number(text: str) -> str:
    m = CAUSE_RE.search(text or "")
    return m.group(1).upper() if m else ""


def _s06_filing(db: Session, case: Case) -> Filing | None:
    return db.scalars(select(Filing).where(Filing.case_id == case.id, Filing.station_id == "S06")).first()


# ---------- Station 8: Clerk Window 1 — E-Filing & Cause Number (Gate C)
def _s08_out(db: Session, case: Case, notice: str = "") -> dict:
    filing = _s06_filing(db, case)
    chk = dict(case.efile_checklist or {})
    return {
        "notice": notice,
        "doc_title": "Defendant's Original Answer" if case.role == "defendant" else "Plaintiff's Original Petition",
        "filing_status": filing.status if filing else "missing",
        "has_final_draft": bool(filing and filing.status in ("final", "filed")),
        "docx_url": f"/api/v2/cases/{case.id}/stations/S06/docx",
        "has_waiver": case.fee_path == "fee_waiver",
        "waiver_docx_url": f"/api/v2/cases/{case.id}/stations/S07/docx",
        "cause_number": case.cause_number or "",
        "receipt_uploaded": bool(filing and filing.receipt_key),
        "filed_outside_app": bool(chk.get("filed_outside_app")),
        "checklist": {
            "downloaded": bool(chk.get("downloaded")),
            "redacted": bool(chk.get("redacted")),
            "submitted": bool(chk.get("submitted")),
        },
    }


class S08ChecklistIn(BaseModel):
    downloaded: bool | None = None
    redacted: bool | None = None
    submitted: bool | None = None


class S08ConfirmIn(BaseModel):
    cause_number: str | None = None
    filed_outside_app: bool = False


@router.get("/stations/S08")
def get_s08(case_id: str, db: Session = Depends(get_db)):
    return _s08_out(db, _case(db, case_id))


@router.put("/stations/S08/checklist")
def put_s08_checklist(case_id: str, body: S08ChecklistIn, db: Session = Depends(get_db)):
    case = _case(db, case_id, require_station="S08")
    chk = dict(case.efile_checklist or {})
    for k in ("downloaded", "redacted", "submitted"):
        v = getattr(body, k)
        if v is not None:
            chk[k] = v
    case.efile_checklist = chk
    db.commit()
    return _s08_out(db, case)


@router.post("/stations/S08/receipt")
async def upload_s08_receipt(case_id: str, file: UploadFile = File(...), db: Session = Depends(get_db)):
    case = _case(db, case_id, require_station="S08")
    filing = _s06_filing(db, case)
    if not filing or filing.status not in ("final", "filed"):
        raise HTTPException(422, "Promote your pleading to FINAL in Station 6 before logging a filing receipt.")

    data = await file.read()
    if not data:
        raise HTTPException(422, "That receipt file is empty.")
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "File is larger than 25 MB.")

    name = re.sub(r"[^A-Za-z0-9._ -]", "_", file.filename or "efile_receipt")[:120]
    folder = _vault_dir() / case.id
    folder.mkdir(parents=True, exist_ok=True)
    key = f"receipt_{uuid.uuid4().hex[:8]}_{name}"
    (folder / key).write_bytes(data)

    text = ""
    if name.lower().endswith(".pdf"):
        import fitz

        with fitz.open(stream=data, filetype="pdf") as pdf:
            text = "\n".join(p.get_text() for p in pdf)
    elif name.lower().endswith(".txt"):
        text = data.decode("utf-8", errors="ignore")

    found = _extract_cause_number(text) or _extract_cause_number(name)
    if found:
        case.cause_number = found
    filing.receipt_key = f"{case.id}/{key}"
    filing.status = "filed"
    chk = dict(case.efile_checklist or {})
    chk["submitted"] = True
    case.efile_checklist = chk
    db.commit()

    notice = (
        f"Receipt logged & Cause No. {found} captured automatically."
        if found
        else "Filing receipt logged — your pleading is marked FILED."
    )
    return _s08_out(db, case, notice=notice)


@router.post("/stations/S08/confirm-filed")
def confirm_s08_filed(case_id: str, body: S08ConfirmIn, db: Session = Depends(get_db)):
    """Server-enforced Gate C: requires a FINAL draft OR explicit filed_outside_app."""
    case = _case(db, case_id, require_station="S08")
    filing = _s06_filing(db, case)
    if not body.filed_outside_app and (not filing or filing.status not in ("final", "filed")):
        raise HTTPException(422, "Promote your pleading to FINAL in Station 6 first, or tap 'Filed outside app'.")

    if body.cause_number is not None and body.cause_number.strip():
        cleaned = re.sub(r"[^A-Za-z0-9\-/ ]", "", body.cause_number.strip()).upper()[:64]
        case.cause_number = cleaned

    if not filing:
        filing = Filing(case_id=case.id, station_id="S06", doc_type="answer" if case.role == "defendant" else "petition", status="filed")
        db.add(filing)
    else:
        filing.status = "filed"

    chk = dict(case.efile_checklist or {})
    chk["submitted"] = True
    if body.filed_outside_app:
        chk["filed_outside_app"] = True
    case.efile_checklist = chk
    db.commit()
    return _s08_out(db, case, notice="Filing confirmed at Clerk Window 1.")


# ---------- Station 9: Clerk Window 2 — Citation & Service of Process
def _s09_out(db: Session, case: Case, notice: str = "") -> dict:
    ev = db.scalars(select(ServiceEvent).where(ServiceEvent.case_id == case.id)).first()
    methods = DEFENDANT_SERVICE_METHODS if case.role == "defendant" else PLAINTIFF_SERVICE_METHODS
    answer_clock = None
    if ev and ev.served_on and case.role == "plaintiff" and case.court_tier:
        answer_clock = clocks.answer_deadline(case.court_tier, ev.served_on).as_dict()
    return {
        "notice": notice,
        "role": case.role,
        "methods": methods,
        "today": clocks.today_tx().isoformat(),
        "event": {
            "method": ev.method,
            "served_on": ev.served_on.isoformat() if ev.served_on else None,
            "return_uploaded": bool(ev.return_key),
        } if ev else None,
        "answer_clock": answer_clock,
    }


class S09In(BaseModel):
    method: str | None = None
    served_on: date | None = None


@router.get("/stations/S09")
def get_s09(case_id: str, db: Session = Depends(get_db)):
    return _s09_out(db, _case(db, case_id))


@router.put("/stations/S09")
def put_s09(case_id: str, body: S09In, db: Session = Depends(get_db)):
    case = _case(db, case_id, require_station="S09")
    valid_methods = {m["id"] for m in (DEFENDANT_SERVICE_METHODS if case.role == "defendant" else PLAINTIFF_SERVICE_METHODS)}
    ev = db.scalars(select(ServiceEvent).where(ServiceEvent.case_id == case.id)).first()
    if not ev:
        ev = ServiceEvent(case_id=case.id, method="")
        db.add(ev)

    if body.method is not None:
        if body.method not in valid_methods:
            raise HTTPException(422, "Unknown service method")
        ev.method = body.method
    if body.served_on is not None:
        if body.served_on > clocks.today_tx():
            raise HTTPException(422, "Service date cannot be in the future.")
        ev.served_on = body.served_on
        if case.role == "plaintiff" and case.court_tier:
            ans = clocks.answer_deadline(case.court_tier, body.served_on)
            db.execute(delete(Clock).where(Clock.case_id == case.id, Clock.station_id == "S09"))
            db.add(Clock(case_id=case.id, station_id="S09", kind="answer", label=ans.label, basis=ans.basis,
                         roll_note=ans.roll_note, trigger_date=ans.trigger_date, due_date=ans.due_date, rule_cite=ans.rule_cite))
    db.commit()
    return _s09_out(db, case)


@router.post("/stations/S09/return")
async def upload_s09_return(case_id: str, file: UploadFile = File(...), db: Session = Depends(get_db)):
    case = _case(db, case_id, require_station="S09")
    data = await file.read()
    if not data:
        raise HTTPException(422, "That file is empty.")
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "File is larger than 25 MB.")

    name = re.sub(r"[^A-Za-z0-9._ -]", "_", file.filename or "return_of_service")[:120]
    folder = _vault_dir() / case.id
    folder.mkdir(parents=True, exist_ok=True)
    key = f"return_{uuid.uuid4().hex[:8]}_{name}"
    (folder / key).write_bytes(data)

    ev = db.scalars(select(ServiceEvent).where(ServiceEvent.case_id == case.id)).first()
    if not ev:
        ev = ServiceEvent(case_id=case.id, method="")
        db.add(ev)
    ev.return_key = f"{case.id}/{key}"
    db.commit()
    return _s09_out(db, case, notice="Return of Service filed in your case record.")


# ---------- Station 10: Clerk Window 3 — Default Judgment or Set-Aside Desk
def _s10_out(case: Case) -> dict:
    d = dict(case.default_packet or {})
    set_aside_clock = None
    if case.role == "defendant" and d.get("judgment_on"):
        try:
            jd = date.fromisoformat(d["judgment_on"])
            days = 14 if case.court_tier == "jp" else 30
            due, _, note = roll_non_court_day(jd + timedelta(days=days))
            cite = "TRCP 505.3 (14 days JP)" if case.court_tier == "jp" else "TRCP 329b (30 days County/District)"
            set_aside_clock = clocks.ClockResult(
                "set_aside", "Deadline to file Motion to Set Aside / New Trial", jd, due, cite,
                f"{days} calendar days after the default judgment was signed.", note.strip()
            ).as_dict()
        except ValueError:
            pass

    if case.role == "defendant":
        ready = bool(d.get("accident_mistake") and d.get("meritorious_defense") and d.get("no_delay"))
    else:
        ready = bool(d.get("scra_checked") and d.get("last_known_address"))

    return {
        "role": case.role,
        "today": clocks.today_tx().isoformat(),
        "packet": {
            "scra_checked": bool(d.get("scra_checked")),
            "last_known_address": bool(d.get("last_known_address")),
            "damages_type": d.get("damages_type", "liquidated"),
            "accident_mistake": bool(d.get("accident_mistake")),
            "meritorious_defense": bool(d.get("meritorious_defense")),
            "no_delay": bool(d.get("no_delay")),
            "judgment_on": d.get("judgment_on"),
        },
        "packet_ready": ready,
        "set_aside_clock": set_aside_clock,
        "docx_url": f"/api/v2/cases/{case.id}/stations/S10/docx",
    }


class S10In(BaseModel):
    scra_checked: bool | None = None
    last_known_address: bool | None = None
    damages_type: str | None = None
    accident_mistake: bool | None = None
    meritorious_defense: bool | None = None
    no_delay: bool | None = None
    judgment_on: date | None = None


@router.get("/stations/S10")
def get_s10(case_id: str, db: Session = Depends(get_db)):
    return _s10_out(_case(db, case_id))


@router.put("/stations/S10")
def put_s10(case_id: str, body: S10In, db: Session = Depends(get_db)):
    case = _case(db, case_id, require_station="S10")
    d = dict(case.default_packet or {})
    for k in ("scra_checked", "last_known_address", "accident_mistake", "meritorious_defense", "no_delay"):
        v = getattr(body, k)
        if v is not None:
            d[k] = v
    if body.damages_type is not None:
        if body.damages_type not in ("liquidated", "unliquidated"):
            raise HTTPException(422, "Invalid damages type")
        d["damages_type"] = body.damages_type
    if body.judgment_on is not None:
        if body.judgment_on > clocks.today_tx():
            raise HTTPException(422, "Judgment date cannot be in the future.")
        d["judgment_on"] = body.judgment_on.isoformat()
    case.default_packet = d
    db.commit()
    return _s10_out(case)


@router.get("/stations/S10/docx")
def download_s10_docx(case_id: str, db: Session = Depends(get_db)):
    case = _case(db, case_id)
    parties = db.scalars(select(Party).where(Party.case_id == case.id)).all()
    blob, filename = docx_builder.build_default_or_set_aside_docx(case, parties)
    return Response(
        content=blob,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
