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
from app.services.vision_ocr import run_vision_ocr_sync
from cf2 import ai_brain, clocks
from cf2.db import API_ROOT, get_db
from cf2.models import Case, CaseStatement, Exhibit, Fact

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
    exhibit_ocr_map = m6.get("exhibit_ocr") or {}

    # Gather claims from Station 3 applied options + case.claim_family using active jurisdiction cartridge
    from cf2.cartridges import get_cartridge
    cart_claims = get_cartridge(case.jurisdiction).claim_families or clocks.CLAIM_FAMILIES
    s03_claims = (m6.get("s03_options") or {}).get("claims") or {}
    applied_ids = [cid for cid, item in s03_claims.items() if item.get("decision") == "applies" and cid in cart_claims]
    if case.claim_family and case.claim_family in cart_claims and case.claim_family not in applied_ids:
        applied_ids.insert(0, case.claim_family)
    claim_ids_for_ui = applied_ids if applied_ids else list(cart_claims.keys())
    claims_out = [
        {"id": cid, "label": cart_claims[cid]["label"], "cite": cart_claims[cid].get("cite", "")}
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
                "ocr_text": str(exhibit_ocr_map.get(ex.id) or ""),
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
    from cf2 import vault_storage
    try:
        vault_storage.mirror_file_to_r2(f"{case.id}/{key}", dest, content_type=mime)
    except Exception:
        pass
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
    from cf2 import vault_storage
    case = _case(db, case_id)
    ex = db.get(Exhibit, exhibit_id)
    if not ex or ex.case_id != case.id or not ex.storage_key:
        raise HTTPException(404, "Exhibit file not found")
    target = vault_storage.ensure_local(ex.storage_key)
    if not target or not target.is_file():
        raise HTTPException(404, "Exhibit file missing on disk")
    media = ex.mime or mimetypes.guess_type(ex.filename)[0] or "application/octet-stream"
    return FileResponse(target, media_type=media)


@router.post("/exhibits/{exhibit_id}/ocr")
def ocr_exhibit(case_id: str, exhibit_id: str, db: Session = Depends(get_db)):
    """Run Gemini Vision OCR on an uploaded screenshot or PDF exhibit.

    Redacts TRCP 21c sensitive data before saving and records a PENDING CaseStatement
    so the user explicitly taps Accept/Cut (Tex. Gov't Code § 81.101(c)).
    """
    from cf2 import vault_storage
    case = _case(db, case_id, require_unlocked=True)
    ex = db.get(Exhibit, exhibit_id)
    if not ex or ex.case_id != case.id or not ex.storage_key:
        raise HTTPException(404, "Exhibit file not found")
    target = vault_storage.ensure_local(ex.storage_key)
    if not target or not target.is_file():
        raise HTTPException(404, "Exhibit file missing on disk")

    lower = (ex.filename or "").lower()
    mime = (ex.mime or mimetypes.guess_type(ex.filename)[0] or "").split(";", 1)[0].strip().lower()
    if not mime or mime == "application/octet-stream":
        if lower.endswith(".png"):
            mime = "image/png"
        elif lower.endswith((".jpg", ".jpeg")):
            mime = "image/jpeg"
        elif lower.endswith(".webp"):
            mime = "image/webp"
        elif lower.endswith(".pdf"):
            mime = "application/pdf"
    if mime == "image/jpg":
        mime = "image/jpeg"
    if mime not in ("image/png", "image/jpeg", "image/webp", "application/pdf"):
        raise HTTPException(422, "Screenshot OCR supports PNG, JPG, WebP images and PDFs.")

    raw_bytes = target.read_bytes()
    raw_ocr, ocr_status = run_vision_ocr_sync(raw_bytes, mime)
    if ocr_status != "ok" or not raw_ocr:
        msg = (
            "Vision OCR needs GEMINI_API_KEY configured on the server."
            if ocr_status == "no_api_key"
            else f"Could not transcribe text from {ex.filename} ({ocr_status})."
        )
        return {
            "exhibit_id": ex.id,
            "ocr_status": ocr_status,
            "ocr_text": "",
            "pii_masked": 0,
            "statement_id": "",
            "notice": msg,
        }

    safe_text, pii_masked = ai_brain.mask_pii(raw_ocr)
    stmt = CaseStatement(
        case_id=case.id,
        code=f"EX-{ex.locker_no:02d}",
        speaker=(ex.label or ex.filename)[:160],
        quote=safe_text[:900],
        source_type="screenshot" if mime.startswith("image/") else "doc",
        exhibit_id=ex.id,
        confirmed=False,
    )
    db.add(stmt)
    db.flush()

    m6 = dict(case.m6_state or {})
    eo = dict(m6.get("exhibit_ocr") or {})
    eo[ex.id] = safe_text[:4000]
    m6["exhibit_ocr"] = eo
    case.m6_state = m6
    db.commit()

    return {
        "exhibit_id": ex.id,
        "ocr_status": "ok",
        "ocr_text": safe_text,
        "pii_masked": pii_masked,
        "statement_id": stmt.id,
        "notice": (
            f"Transcribed EX-{ex.locker_no:02d} ({pii_masked} sensitive item(s) masked) — "
            "saved as a PENDING statement for your review."
        ),
    }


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


def _extract_exhibit_text(ex: Exhibit, ocr_map: dict) -> str:
    """Return TRCP 21c-redacted OCR text or selectable PDF text for an exhibit."""
    ocr = str(ocr_map.get(ex.id) or "").strip()
    if ocr:
        return ocr[:3000]
    if ex.storage_key and (ex.filename or "").lower().endswith(".pdf"):
        base = _vault_dir().resolve()
        target = (base / ex.storage_key).resolve()
        if base in target.parents and target.is_file():
            try:
                import pymupdf as fitz

                with fitz.open(str(target)) as doc:
                    raw = "\n".join(doc[i].get_text() for i in range(min(len(doc), 6))).strip()
                if raw:
                    safe, _ = ai_brain.mask_pii(raw[:3500])
                    return safe[:3000]
            except Exception:
                return ""
    return ""


@router.post("/stations/S04/check-missed-links")
def check_missed_links(case_id: str, db: Session = Depends(get_db)):
    """Cross-check transcribed screenshots & PDFs against active claims and confirmed facts.

    Returns PENDING link suggestions only (Tex. Gov't Code § 81.101(c)).
    Never auto-links or mutates Exhibit.linked_claim_ids / linked_fact_ids.
    """
    from cf2 import s03_analyzer
    from cf2.cartridges import get_cartridge

    case = _case(db, case_id, require_unlocked=True)
    exhibits = list(
        db.scalars(select(Exhibit).where(Exhibit.case_id == case.id).order_by(Exhibit.locker_no.asc())).all()
    )
    facts = list(
        db.scalars(
            select(Fact)
            .where(Fact.case_id == case.id, Fact.confirmed.is_(True), Fact.kind.in_(("event", "money")))
            .order_by(Fact.occurred_on.asc().nulls_last())
        ).all()
    )

    m6 = case.m6_state or {}
    exhibit_claims_map = m6.get("exhibit_claims") or {}
    exhibit_ocr_map = m6.get("exhibit_ocr") or {}
    fams = get_cartridge(case.jurisdiction or "TX").claim_families

    s03_claims = (m6.get("s03_options") or {}).get("claims") or {}
    active_claim_ids = [cid for cid, item in s03_claims.items() if item.get("decision") == "applies" and cid in fams]
    if case.claim_family and case.claim_family in fams and case.claim_family not in active_claim_ids:
        active_claim_ids.insert(0, case.claim_family)

    ex_texts: dict[str, str] = {}
    untranscribed_images = 0
    for ex in exhibits:
        txt = _extract_exhibit_text(ex, exhibit_ocr_map)
        if txt:
            ex_texts[ex.id] = txt
        elif bool(ex.is_image or _is_image(ex.filename, ex.mime)):
            untranscribed_images += 1

    if not ex_texts:
        notice = (
            f"No transcribed exhibit text found yet ({untranscribed_images} screenshot(s) not yet transcribed). "
            "Tap 🔍 Transcribe on your screenshots first."
            if untranscribed_images
            else "Drop and transcribe screenshots or PDFs first to check for missed links."
        )
        return {
            "provider": "none",
            "untranscribed_images": untranscribed_images,
            "suggestions": [],
            "notice": notice,
        }

    ex_by_id = {ex.id: ex for ex in exhibits}
    fact_by_id = {f.id: f for f in facts}
    existing_claim_links = {
        ex.id: set(ex.linked_claim_ids or []) | set(exhibit_claims_map.get(ex.id) or [])
        for ex in exhibits
    }
    existing_fact_links = {ex.id: set(ex.linked_fact_ids or []) for ex in exhibits}

    suggestions: list[dict] = []
    seen_pairs: set[tuple[str, str, str]] = set()
    provider = "offline"

    def _add_suggestion(ex_id: str, target_type: str, target_id: str, quote: str, reason: str) -> None:
        if ex_id not in ex_by_id:
            return
        if target_type == "claim":
            if target_id not in active_claim_ids or target_id in existing_claim_links.get(ex_id, set()):
                return
            target_label = fams[target_id]["label"]
        elif target_type == "fact":
            if target_id not in fact_by_id or target_id in existing_fact_links.get(ex_id, set()):
                return
            target_label = fact_by_id[target_id].text[:120]
        else:
            return
        key = (ex_id, target_type, target_id)
        if key in seen_pairs:
            return
        seen_pairs.add(key)
        ex = ex_by_id[ex_id]
        suggestions.append({
            "id": f"ml_{len(suggestions) + 1}",
            "exhibit_id": ex.id,
            "exhibit_code": f"EX-{ex.locker_no:02d}",
            "exhibit_label": ex.label or _clean_label(ex.filename),
            "target_type": target_type,
            "target_id": target_id,
            "target_label": target_label,
            "quote": (quote or "").strip()[:200],
            "reason": (reason or "").strip()[:240],
        })

    # 1. Try Gemini LLM cross-check when API key is configured
    if ai_brain.api_key() and (active_claim_ids or facts):
        ex_lines = []
        for ex in exhibits:
            if ex.id not in ex_texts:
                continue
            already_c = sorted(existing_claim_links.get(ex.id, set()))
            already_f = sorted(existing_fact_links.get(ex.id, set()))
            ex_lines.append(
                f"EXHIBIT id={ex.id} code=EX-{ex.locker_no:02d} label={ex.label!r} "
                f"already_linked_claims={already_c} already_linked_facts={already_f}:\n"
                f"{ex_texts[ex.id][:1200]}"
            )
        claim_lines = [
            f"- {cid}: {fams[cid]['label']} (elements: {', '.join(fams[cid].get('elements') or [])})"
            for cid in active_claim_ids
        ]
        fact_lines = [
            f"- {f.id}: [{f.kind}] {f.text[:160]}"
            + (f" (date={f.occurred_on.isoformat()})" if f.occurred_on else "")
            + (f" (${f.amount:,.2f})" if f.amount is not None else "")
            for f in facts[:30]
        ]
        sys_prompt = (
            "You are CourtForge's clerical evidence cross-checker (Tex. Gov't Code § 81.101(c)). "
            "Compare each exhibit's verbatim text against the user's active claims and confirmed facts, "
            "and list ONLY unlinked pairs where the exhibit text directly quotes or corroborates a claim element "
            "or confirmed fact that is NOT in already_linked_claims or already_linked_facts. "
            "RULES: Never give legal advice. Quote an exact short phrase from the exhibit text. "
            "Return valid JSON only: {\"suggestions\": [{\"exhibit_id\": \"...\", \"target_type\": \"claim|fact\", "
            "\"target_id\": \"...\", \"quote\": \"<verbatim snippet>\", \"reason\": \"<1 neutral clerical sentence>\"}]}."
        )
        user_prompt = (
            "ACTIVE CLAIMS:\n" + ("\n".join(claim_lines) or "(none)") + "\n\n"
            "CONFIRMED FACTS:\n" + ("\n".join(fact_lines) or "(none)") + "\n\n"
            "EXHIBITS WITH TRANSCRIBED TEXT:\n" + "\n\n".join(ex_lines)
        )
        safe_prompt, _ = ai_brain.mask_pii(user_prompt)
        parsed, _model = ai_brain.generate_json(sys_prompt, safe_prompt, max_tokens=1600, temperature=0.0, timeout=25.0)
        if isinstance(parsed, dict) and isinstance(parsed.get("suggestions"), list):
            provider = "google_gemini"
            for s in parsed["suggestions"][:12]:
                if not isinstance(s, dict):
                    continue
                _add_suggestion(
                    str(s.get("exhibit_id") or "").strip(),
                    str(s.get("target_type") or "").strip().lower(),
                    str(s.get("target_id") or "").strip(),
                    str(s.get("quote") or ""),
                    str(s.get("reason") or ""),
                )

    # 2. Deterministic offline fallback when no API key or LLM returned nothing
    if provider == "offline":
        for ex in exhibits:
            txt = ex_texts.get(ex.id)
            if not txt:
                continue
            low = txt.lower()
            lines_list = [ln.strip() for ln in txt.splitlines() if ln.strip()]

            def _snippet_for(term: str) -> str:
                for ln in lines_list:
                    if term in ln.lower():
                        return ln[:180]
                return txt[:180]

            for cid in active_claim_ids:
                if cid in existing_claim_links.get(ex.id, set()):
                    continue
                kw_entry = s03_analyzer._CLAIM_KEYWORDS.get(cid)
                kws = kw_entry[1] if kw_entry else []
                hit = next((kw for kw in kws if kw in low), None)
                if hit:
                    _add_suggestion(
                        ex.id,
                        "claim",
                        cid,
                        _snippet_for(hit),
                        f"Exhibit text mentions '{hit}', which may relate to your {fams[cid]['label']} claim.",
                    )

            for f in facts:
                if f.id in existing_fact_links.get(ex.id, set()):
                    continue
                matched_term = None
                if f.amount is not None and f.amount >= 1:
                    amt_int = f"{int(round(f.amount)):,}"
                    amt_plain = f"{int(round(f.amount))}"
                    if amt_int in txt or f"${amt_plain}" in txt:
                        matched_term = amt_int if amt_int in txt else amt_plain
                if not matched_term and f.occurred_on and f.occurred_on.isoformat() in txt:
                    matched_term = f.occurred_on.isoformat()
                if not matched_term:
                    f_words = [
                        w for w in re.findall(r"[a-z]{5,}", f.text.lower())
                        if w not in ("plaintiff", "defendant", "about", "there", "their", "which", "would", "could")
                    ]
                    word_hits = [w for w in dict.fromkeys(f_words) if w in low]
                    if len(word_hits) >= 2:
                        matched_term = word_hits[0]
                if matched_term:
                    _add_suggestion(
                        ex.id,
                        "fact",
                        f.id,
                        _snippet_for(matched_term.lower()),
                        f"Exhibit text matches '{matched_term}' from confirmed fact: {f.text[:90]}.",
                    )

    if suggestions:
        notice = (
            f"Found {len(suggestions)} possible missed link{'s' if len(suggestions) != 1 else ''} — "
            "review each quote and tap Add Link or Dismiss."
        )
    else:
        notice = "No missed links detected across your transcribed exhibits."
    if untranscribed_images:
        notice += f" ({untranscribed_images} screenshot(s) not yet transcribed — tap 🔍 Transcribe to include them.)"

    return {
        "provider": provider,
        "untranscribed_images": untranscribed_images,
        "suggestions": suggestions[:12],
        "notice": notice,
    }


_SCREENSHOT_TIMELINE_SCHEMA: dict = {
    "type": "OBJECT",
    "properties": {
        "messages": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "date_iso": {"type": "STRING"},
                    "time_text": {"type": "STRING"},
                    "sender": {"type": "STRING"},
                    "message_text": {"type": "STRING"},
                    "source_file": {"type": "STRING"},
                },
                "required": ["sender", "message_text"],
            },
        }
    },
    "required": ["messages"],
}

_OPPOSING_DIFF_SCHEMA: dict = {
    "type": "OBJECT",
    "properties": {
        "conflicts": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "topic": {"type": "STRING"},
                    "user_fact": {"type": "STRING"},
                    "opposing_quote": {"type": "STRING"},
                },
                "required": ["topic", "user_fact", "opposing_quote"],
            },
        },
        "opposing_statements": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "speaker": {"type": "STRING"},
                    "quote": {"type": "STRING"},
                    "occurred_on": {"type": "STRING"},
                },
                "required": ["speaker", "quote"],
            },
        },
    },
    "required": ["conflicts", "opposing_statements"],
}


@router.post("/stations/S04/screenshots-to-timeline", status_code=201)
async def batch_screenshots_to_timeline(
    case_id: str,
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
):
    """Batch Text-Screenshot -> Chronological TRCP 21c Log (all extracted items land PENDING for explicit user Accept/Cut)."""
    import base64
    from datetime import date as _date
    from cf2 import ai_brain, vault_storage
    from cf2.models import CaseStatement

    case = _case(db, case_id)
    if not files:
        raise HTTPException(422, "Select at least one screenshot image.")
    batch = files[:10]
    existing_n = len(db.scalars(select(Exhibit.id).where(Exhibit.case_id == case.id)).all())

    media_parts: list[dict] = []
    saved_exhibits: list[Exhibit] = []
    filenames: list[str] = []

    for idx, up in enumerate(batch, start=1):
        raw = await up.read()
        if not raw:
            continue
        if len(raw) > 25 * 1024 * 1024:
            raise HTTPException(413, f"{up.filename or 'Screenshot'} exceeds 25 MB.")
        fname = re.sub(r"[^A-Za-z0-9._ -]", "_", up.filename or f"screenshot_{idx}.png")[:120]
        mime = (up.content_type or "image/png").lower()
        if not mime.startswith("image/"):
            mime = "image/png"
        key = f"s04_ss_{uuid.uuid4().hex[:8]}_{fname}"
        vault_storage.put_bytes(f"{case.id}/{key}", raw, content_type=mime)
        ex = Exhibit(
            case_id=case.id,
            locker_no=existing_n + len(saved_exhibits) + 1,
            owner="user",
            label=f"Text Screenshot — {_clean_label(fname)}"[:200],
            filename=fname,
            storage_key=f"{case.id}/{key}",
            mime=mime,
            size_bytes=len(raw),
            origin="screenshot_batch",
        )
        db.add(ex)
        saved_exhibits.append(ex)
        filenames.append(fname)
        media_parts.append({"mimeType": mime, "data": base64.b64encode(raw).decode("ascii")})

    if not saved_exhibits:
        raise HTTPException(422, "All uploaded screenshot files were empty.")
    db.flush()

    sys_prompt = (
        "You are CourtForge's Texas clerical screenshot transcription engine (strictly non-UPL, Tex. Gov't Code § 81.101(c)). "
        "Read the attached phone text-message / email screenshots in chronological order. "
        "Extract ONLY verbatim messages visible in the screenshots (sender, date_iso YYYY-MM-DD or empty string, time_text, message_text, source_file). "
        "Never invent messages, dates, or legal conclusions. Scrub any SSN, DOB, or financial account numbers."
    )
    user_prompt = (
        f"Attached {len(media_parts)} screenshot(s): {', '.join(filenames)}. "
        "Return strict JSON matching the schema with chronological 'messages' (max 25)."
    )
    parsed, model_used = ai_brain.generate_multimodal_json(
        sys_prompt,
        user_prompt,
        media_parts,
        response_schema=_SCREENSHOT_TIMELINE_SCHEMA,
    )
    provider = "google_gemini" if parsed else "offline"
    messages_raw = list((parsed or {}).get("messages") or [])

    added_facts = 0
    added_stmts = 0
    stmt_seq = len(db.scalars(select(CaseStatement.id).where(CaseStatement.case_id == case.id)).all())
    for m in messages_raw[:25]:
        if not isinstance(m, dict):
            continue
        sender_raw = str(m.get("sender") or "Text Message").strip()[:80]
        body_raw = str(m.get("message_text") or "").strip()[:320]
        if not body_raw:
            continue
        safe_body, _ = ai_brain.mask_pii(body_raw)
        safe_sender, _ = ai_brain.mask_pii(sender_raw)
        dt_str = str(m.get("date_iso") or "").strip()[:10]
        occ_dt = None
        if re.match(r"^\d{4}-\d{2}-\d{2}$", dt_str):
            try:
                occ_dt = _date.fromisoformat(dt_str)
            except ValueError:
                occ_dt = None
        t_txt = str(m.get("time_text") or "").strip()[:24]
        src_f = str(m.get("source_file") or filenames[0]).strip()[:80]
        fact_txt = f"[{safe_sender}{(' · ' + t_txt) if t_txt else ''}]: {safe_body}"[:360]
        db.add(
            Fact(
                case_id=case.id,
                kind="event",
                fact_type="fact",
                text=fact_txt,
                occurred_on=occ_dt,
                source="doc",
                confirmed=False,  # STRICT PENDING LAW
            )
        )
        added_facts += 1
        stmt_seq += 1
        db.add(
            CaseStatement(
                case_id=case.id,
                code=f"STMT-{stmt_seq:02d}",
                speaker=safe_sender[:160],
                quote=safe_body[:320],
                occurred_on=occ_dt,
                source_type="sms",
                exhibit_id=saved_exhibits[0].id if saved_exhibits else "",
                confirmed=False,  # STRICT PENDING LAW
            )
        )
        added_stmts += 1

    db.commit()
    return {
        "provider": provider,
        "model": model_used,
        "exhibits_added": len(saved_exhibits),
        "pending_facts_added": added_facts,
        "pending_statements_added": added_stmts,
        "notice": (
            f"Archived {len(saved_exhibits)} screenshot(s) in Vault and staged {added_facts} chronological message(s) as PENDING (TRCP 21c redacted) for your ✓ Accept / ✕ Cut."
            if added_facts
            else f"Archived {len(saved_exhibits)} screenshot(s) in Vault (offline/no messages auto-extracted — tap 🔍 Transcribe or add facts manually)."
        ),
    }


@router.post("/stations/S04/opposing-diff", status_code=201)
async def opposing_record_diff(
    case_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Side-by-Side Opposing Record Diff (f6 Dialectic Engine): compares uploaded opposing doc against user's CONFIRMED facts only.
    All discrepancies (CONF) and opposing party statements (TRE 801(d)(2)) land as PENDING (confirmed=False).
    """
    import fitz
    from datetime import date as _date
    from cf2 import ai_brain, vault_storage
    from cf2.models import CaseConflict, CaseStatement

    case = _case(db, case_id)
    raw = await file.read()
    if not raw:
        raise HTTPException(422, "That file is empty.")
    if len(raw) > 25 * 1024 * 1024:
        raise HTTPException(413, "File exceeds 25 MB.")

    fname = re.sub(r"[^A-Za-z0-9._ -]", "_", file.filename or "opposing_record.pdf")[:120]
    key = f"s04_opp_{uuid.uuid4().hex[:8]}_{fname}"
    mime = file.content_type or ("application/pdf" if fname.lower().endswith(".pdf") else "text/plain")
    vault_storage.put_bytes(f"{case.id}/{key}", raw, content_type=mime)

    existing_n = len(db.scalars(select(Exhibit.id).where(Exhibit.case_id == case.id)).all())
    ex = Exhibit(
        case_id=case.id,
        locker_no=existing_n + 1,
        owner="opposing",
        label=f"Opposing Record — {_clean_label(fname)}"[:200],
        filename=fname,
        storage_key=f"{case.id}/{key}",
        mime=mime,
        size_bytes=len(raw),
        origin="opposing_diff",
    )
    db.add(ex)
    db.flush()

    extracted_txt = ""
    if fname.lower().endswith(".pdf") or raw.startswith(b"%PDF"):
        try:
            with fitz.open(stream=raw, filetype="pdf") as pdf:
                extracted_txt = "\n".join((p.get_text("text") or "").strip() for p in pdf if p.get_text("text"))
        except Exception:
            extracted_txt = ""
    else:
        extracted_txt = raw.decode("utf-8", errors="ignore")

    safe_opp, _ = ai_brain.mask_pii(extracted_txt.strip())
    confirmed_facts = list(
        db.scalars(select(Fact).where(Fact.case_id == case.id, Fact.confirmed.is_(True)).order_by(Fact.occurred_on)).all()
    )
    user_facts_block = "\n".join(
        f"- [{f.occurred_on.isoformat() if f.occurred_on else 'NO DATE'}] {f.text}"
        for f in confirmed_facts[:25]
    ) or "(No confirmed user facts yet)"

    sys_prompt = (
        "You are CourtForge's neutral Texas Record Diff engine (strictly non-UPL, Tex. Gov't Code § 81.101(c)). "
        "Compare ONLY the user's CONFIRMED FACTS against the OPPOSING DOCUMENT (TRCP 21c redacted). "
        "RULES: (1) Never give legal advice, verdicts, or labels like 'lie', 'perjury', 'fraud', or 'wins'. "
        "(2) Every 'opposing_quote' and 'quote' MUST be copied verbatim from the OPPOSING DOCUMENT. "
        "(3) Preserve negations verbatim ('denies', 'did not', 'never'). "
        "(4) Return strict JSON with 'conflicts' (side-by-side factual discrepancies) and 'opposing_statements' (party assertions under TRE 801(d)(2))."
    )
    user_prompt = (
        f"USER CONFIRMED FACTS:\n{user_facts_block}\n\n"
        f"OPPOSING DOCUMENT ({fname}, TRCP 21c REDACTED):\n{safe_opp[:8000]}\n\n"
        "Return strict JSON matching the schema."
    )
    parsed, model_used = ai_brain.generate_json(
        sys_prompt,
        user_prompt,
        max_tokens=1400,
        temperature=0.0,
        timeout=28.0,
        response_schema=_OPPOSING_DIFF_SCHEMA,
    )
    provider = "google_gemini" if parsed else "offline"

    opp_low = re.sub(r"\s+", " ", safe_opp.lower())
    opp_words = set(re.findall(r"[a-z0-9]{3,}", opp_low))

    def _is_grounded_in_opp(q: str) -> bool:
        qn = re.sub(r"\s+", " ", (q or "").strip().lower())
        if not qn:
            return False
        if qn in opp_low:
            return True
        ws = re.findall(r"[a-z0-9]{4,}", qn)
        return bool(ws) and (sum(1 for w in ws if w in opp_words) / len(ws)) >= 0.6

    added_conflicts = 0
    added_statements = 0
    conf_seq = len(db.scalars(select(CaseConflict.id).where(CaseConflict.case_id == case.id)).all())
    stmt_seq = len(db.scalars(select(CaseStatement.id).where(CaseStatement.case_id == case.id)).all())

    if isinstance(parsed, dict):
        for c in (parsed.get("conflicts") or [])[:6]:
            if not isinstance(c, dict):
                continue
            uf = str(c.get("user_fact") or "").strip()[:260]
            oq = str(c.get("opposing_quote") or "").strip()[:260]
            topic = str(c.get("topic") or "Side-by-side factual discrepancy").strip()[:120]
            if uf and oq and _is_grounded_in_opp(oq):
                conf_seq += 1
                db.add(
                    CaseConflict(
                        case_id=case.id,
                        code=f"CONF-{conf_seq:02d}",
                        topic=topic,
                        record_a=uf,
                        record_b=f"[{fname}] {oq}"[:300],
                        exhibit_id=ex.id,
                        confirmed=False,  # STRICT PENDING LAW
                    )
                )
                added_conflicts += 1
        for s in (parsed.get("opposing_statements") or [])[:6]:
            if not isinstance(s, dict):
                continue
            sp = str(s.get("speaker") or "Opposing Party").strip()[:160]
            q = str(s.get("quote") or "").strip()[:300]
            dt_s = str(s.get("occurred_on") or "").strip()[:10]
            occ_dt = None
            if re.match(r"^\d{4}-\d{2}-\d{2}$", dt_s):
                try:
                    occ_dt = _date.fromisoformat(dt_s)
                except ValueError:
                    occ_dt = None
            if q and _is_grounded_in_opp(q):
                stmt_seq += 1
                db.add(
                    CaseStatement(
                        case_id=case.id,
                        code=f"STMT-{stmt_seq:02d}",
                        speaker=sp,
                        quote=q,
                        occurred_on=occ_dt,
                        source_type="doc",
                        exhibit_id=ex.id,
                        confirmed=False,  # STRICT PENDING LAW
                    )
                )
                added_statements += 1
    else:
        # Deterministic offline fallback: flag explicit opposing denials/assertions grounded verbatim in the uploaded doc
        for line in safe_opp.splitlines():
            ln = line.strip()
            if len(ln) < 18:
                continue
            if re.search(r"\b(denies|denied|never|did not|paid in full|was not|no notice|refuses|admits)\b", ln, flags=re.I):
                stmt_seq += 1
                db.add(
                    CaseStatement(
                        case_id=case.id,
                        code=f"STMT-{stmt_seq:02d}",
                        speaker="Opposing Party",
                        quote=ln[:300],
                        source_type="doc",
                        exhibit_id=ex.id,
                        confirmed=False,
                    )
                )
                added_statements += 1
                if confirmed_facts and added_conflicts < 3:
                    conf_seq += 1
                    db.add(
                        CaseConflict(
                            case_id=case.id,
                            code=f"CONF-{conf_seq:02d}",
                            topic="Opposing record assertion vs. your confirmed record",
                            record_a=confirmed_facts[0].text[:260],
                            record_b=f"[{fname}] {ln[:240]}"[:300],
                            exhibit_id=ex.id,
                            confirmed=False,
                        )
                    )
                    added_conflicts += 1
                if added_statements >= 4:
                    break

    db.commit()
    return {
        "provider": provider,
        "model": model_used,
        "exhibit_id": ex.id,
        "pending_conflicts_added": added_conflicts,
        "pending_statements_added": added_statements,
        "notice": (
            f"Opposing record archived ({fname}) — staged {added_conflicts} PENDING side-by-side discrepancy(ies) and {added_statements} PENDING opposing statement(s) (TRE 801(d)(2)) for your ✓ Accept / ✕ Cut."
            if (added_conflicts or added_statements)
            else f"Opposing record archived ({fname}) — no direct discrepancies auto-detected against your confirmed facts."
        ),
    }
