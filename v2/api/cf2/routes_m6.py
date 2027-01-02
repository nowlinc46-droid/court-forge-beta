"""M6 routes: Interactive back-wing actions & clerk-acceptable .docx builders for Stations 11-15."""
from __future__ import annotations

import os
import re
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.services.case_truth import roll_non_court_day
from cf2 import clocks, docx_builder, transcript_parser
from cf2.db import API_ROOT, get_db
from cf2.models import Case, CaseConflict, CaseStatement, Clock, DiscoveryItem, Exhibit, Fact, Filing, Party, ServiceOrder
from cf2.routes_m5 import _out as m5_out

router = APIRouter(prefix="/api/v2/cases/{case_id}/m6")
MAX_UPLOAD = 25 * 1024 * 1024


def _vault_dir() -> Path:
    return Path(os.environ.get("CF2_VAULT_DIR") or (API_ROOT / "data" / "vault"))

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
    m6_filings = db.scalars(
        select(Filing).where(Filing.case_id == case.id, Filing.station_id.in_(("S11", "S12", "S13", "S14", "S15")))
    ).all()
    docs_map: dict[str, dict] = {}
    for fl in m6_filings:
        if fl.status == "filed" and fl.doc_type:
            docs_map[fl.doc_type] = {
                "filename": (fl.content or {}).get("filename", fl.receipt_key or fl.doc_type),
                "doc_date": fl.file_stamp_date.isoformat() if fl.file_stamp_date else None,
                "station_id": fl.station_id,
            }

    return {
        **base,
        "documents": docs_map,
        "state": {
            "discovery_mode": st.get("discovery_mode", ""),  # jp_leave | jp_none | disclosures_ready
            "mediation_status": st.get("mediation_status", ""),  # scheduled | settled | no_settlement
            "msj_status": st.get("msj_status", ""),  # none | traditional | no_evidence | jp_summary
            "trial_mode": st.get("trial_mode", ""),  # bench | jury
            "rehearsed_steps": list(st.get("rehearsed_steps") or []),
            "post_door": st.get("post_door", ""),  # new_trial | appeal | enforcement
            "judgment_outcome": st.get("judgment_outcome", ""),  # plaintiff_won | defendant_won | agreed
            "judgment_amount": st.get("judgment_amount", None),
            "mediation_checklist": list(st.get("mediation_checklist") or []),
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
    mediation_checklist: list[str] | None = None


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
    if body.mediation_checklist is not None:
        st["mediation_checklist"] = [str(x) for x in body.mediation_checklist if str(x).strip()]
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


VALID_M6_UPLOAD_TYPES = {
    "mediation_order",
    "settlement_nonsuit",
    "trial_setting",
    "exhibit_witness_list",
    "final_judgment",
    "notice_of_appeal",
    "abstract_of_judgment",
    "writ_of_execution",
}


@router.post("/document")
async def upload_m6_document(
    case_id: str,
    station_id: str = Form(...),
    doc_type: str = Form(...),
    doc_date: str = Form(""),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Operable Courtroom document drop (S12 Mediation/Settlement, S13 Trial Setting, S15 Signed Judgment)."""
    case = _case(db, case_id)
    if station_id not in ("S12", "S13", "S14", "S15"):
        raise HTTPException(422, "station_id must be S12, S13, S14, or S15.")
    if doc_type not in VALID_M6_UPLOAD_TYPES:
        raise HTTPException(422, f"doc_type must be one of {sorted(VALID_M6_UPLOAD_TYPES)}.")

    data = await file.read()
    if not data:
        raise HTTPException(422, "That file is empty.")
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "File is larger than 25 MB.")

    stamp_date = clocks.today_tx()
    if doc_date.strip():
        try:
            stamp_date = date.fromisoformat(doc_date.strip())
        except ValueError:
            raise HTTPException(422, "Invalid date format (use YYYY-MM-DD).")

    from cf2 import vault_storage

    name = re.sub(r"[^A-Za-z0-9._ -]", "_", file.filename or f"{doc_type}.pdf")[:120]
    key = f"m6_{doc_type}_{uuid.uuid4().hex[:8]}_{name}"
    vault_storage.put_bytes(f"{case.id}/{key}", data, content_type=file.content_type or "application/octet-stream")

    existing = db.scalars(
        select(Filing).where(Filing.case_id == case.id, Filing.station_id == station_id, Filing.doc_type == doc_type)
    ).first()
    if existing:
        existing.status = "filed"
        existing.file_stamp_date = stamp_date
        existing.receipt_key = f"{case.id}/{key}"
        existing.content = {"filename": name, "doc_date": stamp_date.isoformat()}
    else:
        db.add(
            Filing(
                case_id=case.id,
                station_id=station_id,
                filed_by="mine",
                doc_type=doc_type,
                status="filed",
                file_stamp_date=stamp_date,
                receipt_key=f"{case.id}/{key}",
                content={"filename": name, "doc_date": stamp_date.isoformat()},
            )
        )

    st = dict(case.m6_state or {})
    bw = dict(case.back_wing_dates or {})
    is_jp = (case.court_tier or "jp").lower() == "jp"
    is_bc = (case.jurisdiction or "TX").upper() == "BC"

    if doc_type == "settlement_nonsuit":
        st["mediation_status"] = "settled"
        case.posture = "post_judgment"
        # Moot pending trial/jury clocks on the unified calendar when settled/nonsuited
        db.execute(delete(Clock).where(Clock.case_id == case.id, Clock.station_id == "S13"))
    elif doc_type == "mediation_order":
        if not st.get("mediation_status"):
            st["mediation_status"] = "scheduled"
        if doc_date.strip():
            bw["mediation_on"] = stamp_date.isoformat()
            db.execute(delete(Clock).where(Clock.case_id == case.id, Clock.station_id == "S12", Clock.kind == "mediation"))
            db.add(
                Clock(
                    case_id=case.id,
                    station_id="S12",
                    kind="mediation",
                    label="Court-Ordered Mediation Session",
                    trigger_date=stamp_date,
                    due_date=stamp_date,
                    rule_cite="BC Notice to Mediate Reg." if is_bc else "Tex. Civ. Prac. & Rem. Code Ch. 154",
                    basis="Scheduled mediation date from dropped Mediation Order.",
                )
            )
    elif doc_type == "trial_setting" and doc_date.strip():
        bw["trial_on"] = stamp_date.isoformat()
        db.execute(delete(Clock).where(Clock.case_id == case.id, Clock.station_id == "S13"))
        jury_days = 14 if is_jp else 30
        jury_due, _, jury_note = roll_non_court_day(stamp_date - timedelta(days=jury_days))
        db.add(
            Clock(
                case_id=case.id,
                station_id="S13",
                kind="trial_date",
                label="Trial Setting Date",
                trigger_date=stamp_date,
                due_date=stamp_date,
                rule_cite="BCSC Rule 12-1" if is_bc else ("TRCP 503.3" if is_jp else "TRCP 245"),
                basis="Trial date logged from dropped Notice of Trial Setting.",
            )
        )
        if not is_bc:
            db.add(
                Clock(
                    case_id=case.id,
                    station_id="S13",
                    kind="jury_demand",
                    label=f"Jury Demand Deadline ({jury_days}d before trial)",
                    trigger_date=stamp_date,
                    due_date=jury_due,
                    rule_cite="TRCP 504.1" if is_jp else "TRCP 216",
                    basis=f"Written jury demand and fee due at least {jury_days} days before trial.",
                    roll_note=jury_note or "",
                )
            )
    elif doc_type == "final_judgment":
        bw["judgment_on"] = stamp_date.isoformat()
        case.posture = "post_judgment"
        db.execute(delete(Clock).where(Clock.case_id == case.id, Clock.station_id == "S15"))
        appeal_days = 30 if is_bc else (21 if is_jp else 30)
        appeal_due, _, appeal_note = roll_non_court_day(stamp_date + timedelta(days=appeal_days))
        appeal_cite = "BC Court of Appeal Act, s. 14" if is_bc else ("TRCP 506.1" if is_jp else "TRAP 26.1")
        db.add(
            Clock(
                case_id=case.id,
                station_id="S15",
                kind="appeal",
                label=f"Appeal Deadline ({appeal_days} days from judgment)",
                trigger_date=stamp_date,
                due_date=appeal_due,
                rule_cite=appeal_cite,
                basis=f"Notice of appeal / appeal bond due within {appeal_days} days of signed judgment.",
                roll_note=appeal_note or "",
            )
        )
    case.m6_state = st
    case.back_wing_dates = bw

    unlocked = list(case.unlocked or ["S01", "S02"])
    for sid in ("S11", "S12", "S13", "S14", "S15"):
        if sid not in unlocked:
            unlocked.append(sid)
    case.unlocked = unlocked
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
    from cf2.spine.events import record_transition

    case = _case(db, case_id)
    previous_station = case.current_station
    if previous_station != "CLOSED":
        case.current_station = "CLOSED"
        record_transition(
            db,
            case,
            "CASE_COMPLETED",
            previous_station,
            "CLOSED",
            payload={"role": case.role, "court_tier": case.court_tier},
        )
    db.commit()
    return {"id": case.id, "current_station": case.current_station}


class TranscriptCommitIn(BaseModel):
    order_id: str
    accepted_admission_ids: list[str] = []
    accepted_request_ids: list[str] = []
    accepted_objection_ids: list[str] = []
    accepted_conflict_ids: list[str] = []


@router.post("/transcript/parse")
async def parse_discovery_transcript(
    case_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Station 11: Upload a Deposition / Examination for Discovery PDF -> deterministic Page:Line PENDING review cards."""
    case = _case(db, case_id)
    blob = await file.read()
    if not blob or len(blob) > MAX_UPLOAD:
        raise HTTPException(400, "Transcript PDF must be between 1 byte and 25 MB.")
    orig_name = file.filename or "discovery_transcript.pdf"
    if not orig_name.lower().endswith(".pdf"):
        raise HTTPException(400, "Please upload a PDF transcript.")

    parsed = transcript_parser.parse_transcript_pdf(blob, filename=orig_name)

    # Save transcript into Evidence Vault + R2
    from cf2 import vault_storage

    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", orig_name)[:90]
    key = f"{case.id}/{uuid.uuid4().hex[:10]}_{safe}"
    vault_storage.put_bytes(key, blob, content_type=file.content_type or "application/pdf")

    existing_ex = list(db.scalars(select(Exhibit).where(Exhibit.case_id == case.id)).all())
    ex = Exhibit(
        case_id=case.id,
        locker_no=len(existing_ex) + 1,
        owner="mine",
        label=f"Discovery Transcript — {parsed['witness']}",
        filename=orig_name,
        storage_key=key,
        mime="application/pdf",
        size_bytes=len(blob),
        proof_note=f"Parsed {parsed['body_pages_parsed']} pages · {parsed['total_questions_parsed']} Q&A turns.",
    )
    db.add(ex)
    db.flush()

    order = ServiceOrder(
        case_id=case.id,
        service_kind="transcript_parse",
        station_id="S11",
        status="pending",
        provider="local_pymupdf",
        artifact_key=key,
        payload={**parsed, "exhibit_id": ex.id},
    )
    db.add(order)
    db.commit()
    return {"order_id": order.id, "exhibit_id": ex.id, **parsed}


@router.post("/transcript/commit")
def commit_discovery_transcript(case_id: str, body: TranscriptCommitIn, db: Session = Depends(get_db)):
    """Commit ONLY user-accepted transcript admissions, open requests, objections, and conflicts into the record."""
    case = _case(db, case_id)
    order = db.get(ServiceOrder, body.order_id)
    if not order or order.case_id != case.id or order.service_kind != "transcript_parse":
        raise HTTPException(404, "Pending transcript parse order not found.")

    data = dict(order.payload or {})
    ex_id = data.get("exhibit_id", "")
    adm_ids = set(body.accepted_admission_ids)
    req_ids = set(body.accepted_request_ids)
    obj_ids = set(body.accepted_objection_ids)
    conf_ids = set(body.accepted_conflict_ids)

    committed_admissions = [a for a in data.get("admissions", []) if a["id"] in adm_ids]
    committed_requests = [r for r in data.get("open_requests", []) if r["id"] in req_ids]
    committed_objections = [o for o in data.get("objections", []) if o["id"] in obj_ids]
    committed_conflicts = [c for c in data.get("conflicts", []) if c["id"] in conf_ids]

    for a in committed_admissions:
        db.add(
            CaseStatement(
                case_id=case.id,
                code=a["cite"],
                speaker=a.get("speaker") or data.get("witness") or "Witness",
                quote=a["quote"],
                source_type="transcript",
                exhibit_id=ex_id,
                confirmed=True,
            )
        )
    for c in committed_conflicts:
        db.add(
            CaseConflict(
                case_id=case.id,
                code=c["id"].upper(),
                topic=c["topic"],
                record_a=c["record_a"],
                record_b=c["record_b"],
                exhibit_id=ex_id,
                confirmed=True,
            )
        )
    for r in committed_requests:
        db.add(
            DiscoveryItem(
                case_id=case.id,
                direction="sent",
                kind=f"request:{r['cite']}",
            )
        )

    order.status = "completed"
    order.completed_at = datetime.utcnow()
    order.payload = {
        **data,
        "committed_admissions": committed_admissions,
        "committed_requests": committed_requests,
        "committed_objections": committed_objections,
        "committed_conflicts": committed_conflicts,
    }
    db.commit()
    return {
        "order_id": order.id,
        "status": "completed",
        "committed": {
            "admissions": len(committed_admissions),
            "open_requests": len(committed_requests),
            "objections": len(committed_objections),
            "conflicts": len(committed_conflicts),
        },
    }
