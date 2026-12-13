"""M2 routes: Station 4 (Evidence Vault — lockers, thumbnails, fact linking, strict 1-to-1 match, affidavit stamp)."""
from __future__ import annotations

import hashlib
import mimetypes
import os
import re
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.services.matrix_orchestrator import score_declared_evidence_match
from cf2 import clocks
from cf2.db import API_ROOT, get_db
from cf2.models import Case, Exhibit, Fact

router = APIRouter(prefix="/api/v2/cases/{case_id}")
MAX_UPLOAD = 500 * 1024 * 1024  # 500 MB (supports video/audio exhibits)
CHUNK_SIZE = 1024 * 1024
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp")
VIDEO_EXTS = (".mp4", ".mov", ".webm", ".m4v", ".avi", ".mkv")
AUDIO_EXTS = (".mp3", ".wav", ".m4a", ".ogg", ".aac")
AFFIDAVIT_TYPES = {
    "": "",
    "business_records": "Business Records Affidavit (Tex. R. Evid. 902(10))",
    "personal_knowledge": "Sworn Affidavit of Personal Knowledge (Tex. R. Evid. 901)",
}


def _vault_dir() -> Path:
    return Path(os.environ.get("CF2_VAULT_DIR") or (API_ROOT / "data" / "vault"))


def _case(db: Session, case_id: str, require_unlocked: bool = False) -> Case:
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(404, "Case not found")
    if require_unlocked and "S04" not in (case.unlocked or []):
        raise HTTPException(409, "S04 is locked. Its lesson is open, but actions unlock in order.")
    return case


def _clean_label(filename: str) -> str:
    stem = re.sub(r"\.[a-z0-9]{2,5}$", "", (filename or "").strip(), flags=re.IGNORECASE)
    stem = re.sub(r"[_-]+", " ", stem).strip()
    return (stem or filename or "Exhibit")[:180]


def _is_image(filename: str, mime: str) -> bool:
    return (mime or "").lower().startswith("image/") or (filename or "").lower().endswith(IMAGE_EXTS)


def _is_video(filename: str, mime: str) -> bool:
    return (mime or "").lower().startswith("video/") or (filename or "").lower().endswith(VIDEO_EXTS)


def _is_audio(filename: str, mime: str) -> bool:
    return (mime or "").lower().startswith("audio/") or (filename or "").lower().endswith(AUDIO_EXTS)


def _match_one_declared(db: Session, case_id: str, filename: str, label: str) -> tuple[str, str]:
    """Strict 1-to-1 match against unsealed Station 2 evidence mentions. Seals at most 1 item."""
    already_sealed = {
        mid
        for mid in db.scalars(
            select(Exhibit.matched_evidence_fact_id).where(
                Exhibit.case_id == case_id, Exhibit.matched_evidence_fact_id != ""
            )
        ).all()
    }
    candidates = db.scalars(
        select(Fact).where(Fact.case_id == case_id, Fact.confirmed.is_(True), Fact.kind == "evidence")
    ).all()

    best_id, best_label, best_score = "", "", 0
    for cand in candidates:
        if cand.id in already_sealed:
            continue
        score = score_declared_evidence_match(cand.text, filename, summary=label)
        if score > best_score:
            best_score = score
            best_id = cand.id
            best_label = cand.text
    return best_id, best_label


def _s04_out(db: Session, case: Case, notice: str = "") -> dict:
    exhibits = db.scalars(select(Exhibit).where(Exhibit.case_id == case.id).order_by(Exhibit.locker_no)).all()
    facts = db.scalars(
        select(Fact)
        .where(Fact.case_id == case.id, Fact.confirmed.is_(True), Fact.kind.in_(("event", "money")))
        .order_by(Fact.occurred_on)
    ).all()
    declared = db.scalars(
        select(Fact).where(Fact.case_id == case.id, Fact.confirmed.is_(True), Fact.kind == "evidence")
    ).all()

    sealed_by = {ex.matched_evidence_fact_id: ex.id for ex in exhibits if ex.matched_evidence_fact_id}
    m6 = case.m6_state or {}
    exhibit_claims_map = m6.get("exhibit_claims") or {}
    exhibit_notes_map = m6.get("exhibit_notes") or {}

    # Gather claims from Station 3 applied options + case.claim_family (or all Texas claim families if none chosen yet)
    s03_claims = (m6.get("s03_options") or {}).get("claims") or {}
    applied_ids = [cid for cid, item in s03_claims.items() if item.get("decision") == "applies" and cid in clocks.CLAIM_FAMILIES]
    if case.claim_family and case.claim_family in clocks.CLAIM_FAMILIES and case.claim_family not in applied_ids:
        applied_ids.insert(0, case.claim_family)
    claim_ids_for_ui = applied_ids if applied_ids else list(clocks.CLAIM_FAMILIES.keys())
    claims_out = [
        {"id": cid, "label": clocks.CLAIM_FAMILIES[cid]["label"], "cite": clocks.CLAIM_FAMILIES[cid]["cite"]}
        for cid in claim_ids_for_ui
    ]

    return {
        "notice": notice,
        "vault_deferred": bool(case.vault_deferred),
        "claims": claims_out,
        "exhibits": [
            {
                "id": ex.id,
                "locker_no": ex.locker_no,
                "exhibit_code": f"EX-{ex.locker_no:02d}",
                "label": ex.label or _clean_label(ex.filename),
                "filename": ex.filename,
                "mime": ex.mime,
                "size_bytes": ex.size_bytes or 0,
                "is_image": bool(ex.is_image or _is_image(ex.filename, ex.mime)),
                "is_video": _is_video(ex.filename, ex.mime),
                "is_audio": _is_audio(ex.filename, ex.mime),
                "file_url": f"/api/v2/cases/{case.id}/exhibits/{ex.id}/file",
                "linked_fact_ids": list(ex.linked_fact_ids or []),
                "linked_claim_ids": list(exhibit_claims_map.get(ex.id) or []),
                "proof_note": str(exhibit_notes_map.get(ex.id) or ""),
                "matched_evidence_fact_id": ex.matched_evidence_fact_id or "",
                "affidavit": bool(ex.affidavit),
                "affidavit_type": ex.affidavit_type or "",
                "origin": ex.origin or "upload",
            }
            for ex in exhibits
        ],
        "facts": [
            {
                "id": f.id,
                "kind": f.kind,
                "text": f.text,
                "occurred_on": f.occurred_on.isoformat() if f.occurred_on else None,
                "amount": f.amount,
            }
            for f in facts
        ],
        "declared_evidence": [
            {
                "id": d.id,
                "text": d.text,
                "sealed_by_exhibit_id": sealed_by.get(d.id),
            }
            for d in declared
        ],
    }


class ExhibitPatchIn(BaseModel):
    linked_fact_ids: list[str] | None = None
    linked_claim_ids: list[str] | None = None
    proof_note: str | None = None
    affidavit_type: str | None = None
    matched_evidence_fact_id: str | None = None
    label: str | None = None


class DeferIn(BaseModel):
    deferred: bool


@router.get("/stations/S04")
def get_s04(case_id: str, db: Session = Depends(get_db)):
    return _s04_out(db, _case(db, case_id))


@router.post("/stations/S04/exhibits", status_code=201)
async def upload_exhibit(case_id: str, file: UploadFile = File(...), db: Session = Depends(get_db)):
    case = _case(db, case_id, require_unlocked=True)
    name = re.sub(r"[^A-Za-z0-9._ -]", "_", file.filename or "exhibit")[:120]
    mime = file.content_type or mimetypes.guess_type(name)[0] or "application/octet-stream"
    if mime == "application/octet-stream":
        guessed = mimetypes.guess_type(name)[0]
        if guessed:
            mime = guessed
    folder = _vault_dir() / case.id
    folder.mkdir(parents=True, exist_ok=True)
    key = f"{uuid.uuid4().hex[:10]}_{name}"
    dest = folder / key

    total_bytes = 0
    hasher = hashlib.sha256()
    try:
        with dest.open("wb") as out_f:
            while True:
                chunk = await file.read(CHUNK_SIZE)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > MAX_UPLOAD:
                    out_f.close()
                    dest.unlink(missing_ok=True)
                    raise HTTPException(413, "File is larger than 500 MB.")
                hasher.update(chunk)
                out_f.write(chunk)
    except HTTPException:
        raise
    except Exception:
        dest.unlink(missing_ok=True)
        raise HTTPException(500, "Could not save uploaded file.")

    if total_bytes == 0:
        dest.unlink(missing_ok=True)
        raise HTTPException(422, "That file is empty.")

    existing = db.scalars(select(Exhibit.locker_no).where(Exhibit.case_id == case.id)).all()
    next_locker = (max(existing) if existing else 0) + 1
    label = _clean_label(name)

    matched_id, matched_label = _match_one_declared(db, case.id, name, label)

    ex = Exhibit(
        case_id=case.id,
        locker_no=next_locker,
        label=label,
        filename=name,
        storage_key=f"{case.id}/{key}",
        sha256=hasher.hexdigest(),
        mime=mime,
        size_bytes=total_bytes,
        is_image=_is_image(name, mime),
        matched_evidence_fact_id=matched_id,
        origin="upload",
    )
    db.add(ex)
    case.vault_deferred = False
    db.commit()

    notice = (
        f"Locker #{next_locker} matched 1-to-1 to your mentioned evidence: “{matched_label}”."
        if matched_id
        else f"Filed in Locker #{next_locker}. Tap which fact it proves below."
    )
    return _s04_out(db, case, notice=notice)


@router.get("/exhibits/{exhibit_id}/file")
def read_exhibit_file(case_id: str, exhibit_id: str, db: Session = Depends(get_db)):
    case = _case(db, case_id)
    ex = db.get(Exhibit, exhibit_id)
    if not ex or ex.case_id != case.id or not ex.storage_key:
        raise HTTPException(404, "Exhibit file not found")
    base = _vault_dir().resolve()
    target = (base / ex.storage_key).resolve()
    if base not in target.parents or not target.is_file():
        raise HTTPException(404, "Exhibit file missing on disk")
    media = ex.mime or mimetypes.guess_type(ex.filename)[0] or "application/octet-stream"
    return FileResponse(target, media_type=media)


@router.patch("/exhibits/{exhibit_id}")
def update_exhibit(case_id: str, exhibit_id: str, body: ExhibitPatchIn, db: Session = Depends(get_db)):
    case = _case(db, case_id, require_unlocked=True)
    ex = db.get(Exhibit, exhibit_id)
    if not ex or ex.case_id != case.id:
        raise HTTPException(404, "Exhibit not found")

    if body.linked_fact_ids is not None:
        valid_ids = set(
            db.scalars(
                select(Fact.id).where(Fact.case_id == case.id, Fact.confirmed.is_(True), Fact.kind.in_(("event", "money")))
            ).all()
        )
        ex.linked_fact_ids = [fid for fid in dict.fromkeys(body.linked_fact_ids) if fid in valid_ids]

    if body.affidavit_type is not None:
        if body.affidavit_type not in AFFIDAVIT_TYPES:
            raise HTTPException(422, "Unknown affidavit type")
        ex.affidavit_type = body.affidavit_type
        ex.affidavit = bool(body.affidavit_type)

    if body.matched_evidence_fact_id is not None:
        mid = body.matched_evidence_fact_id.strip()
        if mid:
            cand = db.get(Fact, mid)
            if not cand or cand.case_id != case.id or cand.kind != "evidence":
                raise HTTPException(404, "Declared evidence item not found")
            holder = db.scalars(
                select(Exhibit).where(
                    Exhibit.case_id == case.id,
                    Exhibit.matched_evidence_fact_id == mid,
                    Exhibit.id != ex.id,
                )
            ).first()
            if holder:
                raise HTTPException(409, f"Already sealed 1-to-1 by Locker #{holder.locker_no}.")
        ex.matched_evidence_fact_id = mid

    if body.label is not None and body.label.strip():
        ex.label = re.sub(r"\s+", " ", body.label.strip())[:180]

    if body.linked_claim_ids is not None:
        clean_claims = [cid for cid in dict.fromkeys(body.linked_claim_ids) if cid in clocks.CLAIM_FAMILIES]
        ex.linked_claim_ids = clean_claims
        m6 = dict(case.m6_state or {})
        ec = dict(m6.get("exhibit_claims") or {})
        ec[ex.id] = clean_claims
        m6["exhibit_claims"] = ec
        case.m6_state = m6

    if body.proof_note is not None:
        clean_note = re.sub(r"\s+", " ", body.proof_note.strip())[:300]
        ex.proof_note = clean_note
        m6 = dict(case.m6_state or {})
        en = dict(m6.get("exhibit_notes") or {})
        en[ex.id] = clean_note
        m6["exhibit_notes"] = en
        case.m6_state = m6

    db.commit()
    return _s04_out(db, case)


@router.delete("/exhibits/{exhibit_id}")
def delete_exhibit(case_id: str, exhibit_id: str, db: Session = Depends(get_db)):
    case = _case(db, case_id, require_unlocked=True)
    ex = db.get(Exhibit, exhibit_id)
    if not ex or ex.case_id != case.id:
        raise HTTPException(404, "Exhibit not found")
    if ex.storage_key:
        base = _vault_dir().resolve()
        target = (base / ex.storage_key).resolve()
        if base in target.parents and target.is_file():
            target.unlink(missing_ok=True)
    db.delete(ex)
    db.commit()
    return _s04_out(db, case, notice=f"Removed Locker #{ex.locker_no}.")


@router.put("/stations/S04/defer")
def defer_vault(case_id: str, body: DeferIn, db: Session = Depends(get_db)):
    case = _case(db, case_id, require_unlocked=True)
    case.vault_deferred = bool(body.deferred)
    db.commit()
    return _s04_out(db, case)
