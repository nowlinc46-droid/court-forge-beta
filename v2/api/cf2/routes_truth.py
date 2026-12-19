"""Unified 8-table Truth API, Typed Money Ledger, Opposing Answer Filing, Deadline Overrides & Health Check."""
from __future__ import annotations

import asyncio
import hashlib
import os
import subprocess
from datetime import date
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.services.llm_extractor import resolve_gemini_api_key
from cf2 import binder_compiler, clocks, deadlines, pipeline, preflight_scanner
from cf2.db import API_ROOT, get_db
from cf2.models import Case, CaseClaim, CaseConflict, CaseStatement, DeadlineOverride, Exhibit, Fact, Filing, MoneyItem, Party

router = APIRouter(prefix="/api/v2")

VALID_MONEY_TYPES = {
    "damages", "quote", "paid", "offer", "total",
    "plaintiff_claim", "counterclaim_damages",
    "claimed", "alternative_to", "treble",
}


def _case(db: Session, case_id: str) -> Case:
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(404, "Case not found")
    return case


class MoneyItemIn(BaseModel):
    money_type: str = "claimed"  # claimed | offer | alternative_to | treble
    amount: float
    description: str = ""
    alternative_of_id: str = ""
    occurred_on: date | None = None
    confirmed: bool = True


class OpposingAnswerIn(BaseModel):
    file_stamp_date: date
    doc_type: str = "opposing_original_answer"
    receipt_key: str = ""
    storage_key: str = ""
    summary: str = ""
    defenses: list[str] = []
    has_counterclaim: bool = False
    counterclaim_amount: float | None = None


class DeadlineOverrideIn(BaseModel):
    kind: str
    label: str
    due_date: date
    rule_cite: str = "Court Scheduling Order"
    note: str = ""


@router.get("/tts")
async def synthesize_tts(
    text: str = Query(..., min_length=1, max_length=1500),
    voice: str = Query("en-US-AndrewNeural", max_length=64),
):
    """Synthesize warm natural neural speech via edge-tts (ephemeral, never persisted outside the vault)."""
    import tempfile

    clean = " ".join(text.split())[:1500]
    with tempfile.TemporaryDirectory(prefix="cf2_tts_") as tmpdir:
        tmp = Path(tmpdir)
        mp3_path = tmp / "speech.mp3"

        # 1. Primary: Microsoft Neural Voice via edge-tts
        try:
            import edge_tts

            comm = edge_tts.Communicate(clean, voice=voice, rate="-4%")
            await comm.save(str(mp3_path))
            if mp3_path.exists() and mp3_path.stat().st_size > 200:
                return Response(
                    content=mp3_path.read_bytes(),
                    media_type="audio/mpeg",
                    headers={"Cache-Control": "no-store"},
                )
        except Exception:
            pass

        # 2. Offline fallback: Windows SAPI WAV (only on Windows hosts with powershell)
        wav_path = tmp / "speech.wav"
        safe_txt = clean.replace("'", "''")
        ps = (
            "Add-Type -AssemblyName System.Speech; "
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            "$s.Rate = -1; "
            "try { $s.SelectVoice('Microsoft Zira Desktop') } catch {} "
            f"$s.SetOutputToWaveFile('{str(wav_path)}'); "
            f"$s.Speak('{safe_txt}'); "
            "$s.Dispose();"
        )
        try:
            res = subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps],
                capture_output=True,
                timeout=20,
                check=False,
            )
        except OSError:
            raise HTTPException(503, "TTS unavailable")
        if res.returncode != 0 or not wav_path.exists():
            raise HTTPException(503, "TTS unavailable")
        return Response(
            content=wav_path.read_bytes(),
            media_type="audio/wav",
            headers={"Cache-Control": "no-store"},
        )


@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    """Production health check: verifies DB connectivity, Vault writability, and Gemini configuration."""
    from cf2 import ai_brain

    mode = "postgres"
    try:
        dialect = getattr(getattr(db, "bind", None), "dialect", None)
        if dialect and dialect.name == "sqlite":
            mode = str(db.execute(text("PRAGMA journal_mode")).scalar() or "").lower()
        else:
            db.execute(text("SELECT 1")).scalar()
            mode = dialect.name if dialect else "ok"
    except Exception:
        mode = "unknown"
    vault = Path(os.environ.get("CF2_VAULT_DIR") or (API_ROOT / "data" / "vault"))
    vault.mkdir(parents=True, exist_ok=True)
    return {
        "status": "ok",
        "db_journal_mode": mode,
        "vault_writable": os.access(vault, os.W_OK),
        "gemini_configured": bool(resolve_gemini_api_key()),
        "gemini_model": ai_brain.active_model(),
    }


@router.get("/cases/{case_id}/truth")
def get_case_truth(case_id: str, db: Session = Depends(get_db)):
    """Normalized 8-table Case Truth view: query-computed money ledger & on-read deadlines."""
    case = _case(db, case_id)
    parties = db.scalars(select(Party).where(Party.case_id == case.id)).all()
    facts = db.scalars(select(Fact).where(Fact.case_id == case.id).order_by(Fact.occurred_on)).all()
    claims = db.scalars(select(CaseClaim).where(CaseClaim.case_id == case.id)).all()
    exhibits = db.scalars(select(Exhibit).where(Exhibit.case_id == case.id).order_by(Exhibit.locker_no)).all()
    filings = db.scalars(select(Filing).where(Filing.case_id == case.id)).all()

    return {
        "case": {
            "id": case.id,
            "role": case.role,
            "court_tier": case.court_tier,
            "posture": case.posture,
            "cause_number": case.cause_number,
            "county": case.county,
            "current_station": case.current_station,
        },
        "parties": [
            {
                "id": p.id,
                "side": p.side,
                "name": p.name,
                "service_agent": p.service_agent,
                "address": p.address,
                "phone": p.phone,
                "email": p.email,
                "confirmed": p.confirmed,
            }
            for p in parties
        ],
        "facts": [
            {
                "id": f.id,
                "fact_type": f.fact_type or ("offer" if f.money_role == "offer" else "fact"),
                "kind": f.kind,
                "text": f.text,
                "occurred_on": f.occurred_on.isoformat() if f.occurred_on else None,
                "confirmed": f.confirmed,
            }
            for f in facts
        ],
        "money": deadlines.compute_money_ledger(db, case.id),
        "claims": [
            {
                "id": c.id,
                "family": c.family,
                "label": clocks.CLAIM_FAMILIES.get(c.family, {}).get("label", c.family),
                "decision": c.decision,
                "accrual_date": c.accrual_date.isoformat() if c.accrual_date else None,
                "limitations": (
                    clocks.limitations_deadline(c.family, c.accrual_date).as_dict()
                    if c.decision == "applies" and c.accrual_date and c.family in clocks.CLAIM_FAMILIES
                    else None
                ),
            }
            for c in claims
        ],
        "evidence": [
            {
                "id": ex.id,
                "code": f"EX-{ex.locker_no:02d}",
                "owner": ex.owner or ("opposing" if ex.origin == "served_papers" else "mine"),
                "label": ex.label or ex.filename,
                "linked_fact_ids": list(ex.linked_fact_ids or []),
                "linked_claim_ids": list(ex.linked_claim_ids or []),
                "proof_note": ex.proof_note or "",
                "has_integrity_hash": bool(ex.sha256),
            }
            for ex in exhibits
        ],
        "deadlines": deadlines.compute_all_deadlines(db, case),
        "filings": [
            {
                "id": fl.id,
                "station_id": fl.station_id,
                "filed_by": fl.filed_by or "mine",
                "doc_type": fl.doc_type,
                "status": fl.status,
                "audit_score": fl.audit_score or "",
                "envelope_id": fl.envelope_id or "",
                "envelope_status": fl.envelope_status or "",
                "clerk_status": fl.clerk_status or "",
                "file_stamp_date": fl.file_stamp_date.isoformat() if fl.file_stamp_date else None,
                "has_receipt": bool(fl.receipt_key),
            }
            for fl in filings
        ],
    }


@router.post("/cases/{case_id}/money", status_code=201)
def add_money_item(case_id: str, body: MoneyItemIn, db: Session = Depends(get_db)):
    case = _case(db, case_id)
    if body.money_type not in VALID_MONEY_TYPES:
        raise HTTPException(422, f"money_type must be one of {sorted(VALID_MONEY_TYPES)}")
    item = MoneyItem(
        case_id=case.id,
        money_type=body.money_type,
        amount=round(float(body.amount), 2),
        description=body.description.strip()[:300],
        alternative_of_id=body.alternative_of_id.strip()[:32],
        occurred_on=body.occurred_on,
        confirmed=body.confirmed,
    )
    db.add(item)
    db.commit()
    return {"item_id": item.id, "money": deadlines.compute_money_ledger(db, case.id)}


@router.post("/cases/{case_id}/filings/opposing-answer", status_code=201)
def log_opposing_answer(case_id: str, body: OpposingAnswerIn, db: Session = Depends(get_db)):
    """Record an opposing party Answer in filings (filed_by='opposing'), requiring an uploaded Answer document."""
    from cf2 import vault_storage

    case = _case(db, case_id)
    doc_key = (body.receipt_key or body.storage_key or "").strip().lstrip("/\\")
    if not doc_key or not doc_key.startswith(f"{case.id}/"):
        raise HTTPException(
            422,
            "Upload or reference an actual opposing Answer document in this case's vault before marking it filed.",
        )
    if vault_storage.ensure_local(doc_key) is None:
        raise HTTPException(
            422,
            "Referenced opposing Answer document was not found in the case vault.",
        )
    fl = Filing(
        case_id=case.id,
        station_id="S10",
        filed_by="opposing",
        doc_type=body.doc_type,
        status="filed",
        receipt_key=doc_key,
        file_stamp_date=body.file_stamp_date,
        amount=body.counterclaim_amount,
        content={
            "summary": body.summary,
            "defenses": body.defenses,
            "has_counterclaim": body.has_counterclaim,
        },
    )
    db.add(fl)
    bw = dict(case.back_wing_dates or {})
    bw["answer_on"] = body.file_stamp_date.isoformat()
    case.back_wing_dates = bw
    dp = dict(case.default_packet or {})
    dp["defendant_answered"] = True
    dp["answer_filed_on"] = body.file_stamp_date.isoformat()
    case.default_packet = dp
    db.commit()
    return {
        "filing_id": fl.id,
        "deadlines": deadlines.compute_all_deadlines(db, case),
    }


@router.post("/cases/{case_id}/deadline-overrides", status_code=201)
def add_deadline_override(case_id: str, body: DeadlineOverrideIn, db: Session = Depends(get_db)):
    """Record a judge-signed Scheduling Order / Docket Control date that overrides default TRCP math."""
    case = _case(db, case_id)
    ov = DeadlineOverride(
        case_id=case.id,
        kind=body.kind.strip()[:48],
        label=body.label.strip()[:160],
        due_date=body.due_date,
        rule_cite=body.rule_cite.strip()[:120],
        note=body.note.strip()[:400],
    )
    db.add(ov)
    db.commit()
    return {"override_id": ov.id, "deadlines": deadlines.compute_all_deadlines(db, case)}


@router.get("/cases/{case_id}/pipeline")
def get_case_pipeline(case_id: str, db: Session = Depends(get_db)):
    """Return the document-driven 7-stage Texas litigation pipeline and objective motion trigger checks."""
    case = _case(db, case_id)
    return pipeline.derive_case_pipeline(db, case)


def _graph_out(db: Session, case_id: str) -> dict:
    stmts = list(db.scalars(select(CaseStatement).where(CaseStatement.case_id == case_id)).all())
    confs = list(db.scalars(select(CaseConflict).where(CaseConflict.case_id == case_id)).all())
    return {
        "statements": [
            {
                "id": s.id,
                "code": s.code or f"STMT-{idx + 1:02d}",
                "speaker": s.speaker,
                "quote": s.quote,
                "occurred_on": s.occurred_on.isoformat() if s.occurred_on else None,
                "source_type": s.source_type,
                "exhibit_id": s.exhibit_id,
                "confirmed": s.confirmed,
            }
            for idx, s in enumerate(stmts)
        ],
        "conflicts": [
            {
                "id": c.id,
                "code": c.code or f"CONF-{idx + 1:02d}",
                "topic": c.topic,
                "record_a": c.record_a,
                "record_b": c.record_b,
                "statement_id": c.statement_id,
                "exhibit_id": c.exhibit_id,
                "confirmed": c.confirmed,
            }
            for idx, c in enumerate(confs)
        ],
    }


@router.get("/cases/{case_id}/graph")
def get_case_graph(case_id: str, db: Session = Depends(get_db)):
    """Return the user's extracted Statements (STMT) and Side-by-Side Conflicts (CONF) for Accept/Cut review."""
    _case(db, case_id)
    return _graph_out(db, case_id)


@router.patch("/cases/{case_id}/statements/{stmt_id}")
def confirm_statement(case_id: str, stmt_id: str, db: Session = Depends(get_db)):
    _case(db, case_id)
    row = db.get(CaseStatement, stmt_id)
    if not row or row.case_id != case_id:
        raise HTTPException(404, "Statement not found")
    row.confirmed = True
    db.commit()
    return _graph_out(db, case_id)


@router.delete("/cases/{case_id}/statements/{stmt_id}")
def delete_statement(case_id: str, stmt_id: str, db: Session = Depends(get_db)):
    _case(db, case_id)
    row = db.get(CaseStatement, stmt_id)
    if not row or row.case_id != case_id:
        raise HTTPException(404, "Statement not found")
    db.delete(row)
    db.commit()
    return _graph_out(db, case_id)


@router.patch("/cases/{case_id}/conflicts/{conf_id}")
def confirm_conflict(case_id: str, conf_id: str, db: Session = Depends(get_db)):
    _case(db, case_id)
    row = db.get(CaseConflict, conf_id)
    if not row or row.case_id != case_id:
        raise HTTPException(404, "Conflict not found")
    row.confirmed = True
    db.commit()
    return _graph_out(db, case_id)


@router.delete("/cases/{case_id}/conflicts/{conf_id}")
def delete_conflict(case_id: str, conf_id: str, db: Session = Depends(get_db)):
    _case(db, case_id)
    row = db.get(CaseConflict, conf_id)
    if not row or row.case_id != case_id:
        raise HTTPException(404, "Conflict not found")
    db.delete(row)
    db.commit()
    return _graph_out(db, case_id)


@router.get("/cases/{case_id}/binder.pdf")
def export_case_binder_pdf(case_id: str, db: Session = Depends(get_db)):
    """Compile and stream a Bates-stamped, hyperlinked Texas Case Binder PDF from accepted SQLite records."""
    from cf2 import routes_billing

    case = _case(db, case_id)
    if not routes_billing.is_binder_unlocked(db, case.id):
        raise HTTPException(
            402,
            f"Compiled Case Binder requires checkout ({routes_billing.binder_price_display()}). Call POST /api/v2/cases/{case.id}/billing/checkout.",
        )
    blob, filename = binder_compiler.compile_case_binder_pdf(db, case)
    return Response(
        content=blob,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/cases/{case_id}/preflight/inspect")
async def inspect_preflight_pdf(
    case_id: str,
    file: UploadFile = File(...),
    filing_code: str = Form(""),
    doc_id: str = Form(""),
    db: Session = Depends(get_db),
):
    """Run real page-and-line Texas eFileTexas Pre-Flight inspection across any of the 42 library docs."""
    case = _case(db, case_id)
    data = await file.read()
    result = preflight_scanner.inspect_filing_pdf(
        db,
        case,
        data,
        file.filename or "filing.pdf",
        filing_code=filing_code,
        doc_id=doc_id,
    )
    m6 = dict(case.m6_state or {})
    m6["preflight_scan"] = result
    case.m6_state = m6
    if result.get("ready"):
        doc_type = doc_id.strip() if doc_id.strip() else ("answer" if case.role == "defendant" else "petition")
        station_for_doc = "S06" if doc_type in ("petition", "answer", "tx_01_original_petition", "tx_05_original_answer") else "S08"
        lead = db.scalars(
            select(Filing).where(Filing.case_id == case.id, Filing.station_id == station_for_doc, Filing.doc_type == doc_type)
        ).first()
        if not lead:
            lead = Filing(
                case_id=case.id,
                station_id=station_for_doc,
                filed_by="mine",
                doc_type=doc_type,
                status="final",
                audit_score=f"{result.get('passed', 6)}/{result.get('total', 6)}",
            )
            db.add(lead)
        else:
            if lead.status != "filed":
                lead.status = "final"
            lead.audit_score = f"{result.get('passed', 6)}/{result.get('total', 6)}"
        unlocked = list(case.unlocked or ["S01", "S02"])
        if "S08" not in unlocked:
            unlocked.append("S08")
            case.unlocked = unlocked
    db.commit()
    return result
