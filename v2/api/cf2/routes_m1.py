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

from cf2 import clocks, deadlines, intake, rear_assessor, s03_analyzer
from cf2.db import API_ROOT, get_db
from cf2.models import Case, CaseClaim, Clock, DeadlineOverride, Exhibit, Fact, Filing, MoneyItem, Party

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
    return {"id": p.id, "side": p.side, "name": p.name, "service_agent": p.service_agent or "", "is_user": p.is_user, "confirmed": p.confirmed,
            "address": p.address, "phone": p.phone, "email": p.email, "source": p.source}


def _fact_out(f: Fact) -> dict:
    return {"id": f.id, "kind": f.kind, "text": f.text, "quote": f.quote,
            "occurred_on": f.occurred_on.isoformat() if f.occurred_on else None,
            "amount": f.amount, "money_role": f.money_role, "confirmed": f.confirmed, "source": f.source}


def _s02_out(db: Session, case: Case, run: dict | None = None) -> dict:
    parties = db.scalars(select(Party).where(Party.case_id == case.id)).all()
    facts = db.scalars(select(Fact).where(Fact.case_id == case.id).order_by(Fact.occurred_on)).all()
    exhibits = db.scalars(select(Exhibit).where(Exhibit.case_id == case.id).order_by(Exhibit.locker_no)).all()
    claims = db.scalars(select(CaseClaim).where(CaseClaim.case_id == case.id)).all()
    s03_opt = (case.m6_state or {}).get("s03_options") or {}
    notices_map = s03_opt.get("notices") or {}
    linked_ids = {fid for ex in exhibits for fid in (ex.linked_fact_ids or [])}
    evidence_facts = [f for f in facts if f.kind == "evidence"]
    money_facts = [f for f in facts if f.kind == "money"]
    ledger = deadlines.compute_money_ledger(db, case.id)
    claimed_total = ledger["claimed_total"]
    offers_isolated = sum(1 for f in facts if f.money_role == "offer" or f.fact_type == "offer")
    me = next((p for p in parties if p.is_user and p.side == case.role), None)
    return {
        "run": run,
        "story_runs": case.story_runs or 0,
        "court_name": case.court_name,
        "county": case.county,
        "cause_number": case.cause_number,
        "served_on_suggested": case.served_on_suggested.isoformat() if case.served_on_suggested else None,
        "parties": [_party_out(p) for p in parties],
        "facts": [_fact_out(f) for f in facts],
        "matrix": {
            "track": case.role or "plaintiff",
            "recommended_form": "Doc #5 · Original Answer" if case.role == "defendant" else "Doc #1 · Original Petition",
            "parties_count": len([p for p in parties if p.name]),
            "facts_count": len([f for f in facts if f.kind == "event"]),
            "offers_isolated": offers_isolated,
            "claimed_total": claimed_total,
            "candidate_claims": [
                {
                    "id": c.family,
                    "label": clocks.CLAIM_FAMILIES.get(c.family, {}).get("label", c.family),
                    "decision": c.decision,
                }
                for c in claims
            ],
            "candidate_notices": [
                {
                    "id": nid,
                    "label": clocks.PRE_SUIT_NOTICES.get(nid, {}).get("label", nid),
                    "decision": (nv or {}).get("decision", "undecided"),
                }
                for nid, nv in notices_map.items()
            ],
            "binder_slots": [
                {"id": f.id, "label": f.text, "uploaded": f.id in linked_ids}
                for f in evidence_facts
            ],
            "uploaded_exhibits": len(exhibits),
            "preflight_checks": {
                "has_parties": len([p for p in parties if p.name]) >= 2,
                "has_facts": len([f for f in facts if f.kind == "event"]) >= 1,
                "has_binder_slots": len(evidence_facts) > 0 or len(exhibits) > 0,
                "has_contact": bool(me and me.address and me.phone and me.email),
            },
        },
        "pending_jurisdiction": (
            (case.m6_state or {}).get("pending_jurisdiction")
            if isinstance((case.m6_state or {}).get("pending_jurisdiction"), dict)
            and (case.m6_state or {}).get("pending_jurisdiction", {}).get("code") != (case.jurisdiction or "TX").upper()
            and str((case.m6_state or {}).get("pending_jurisdiction", {}).get("code") or "").upper()
            in __import__("cf2.cartridges", fromlist=["enabled_jurisdiction_codes"]).enabled_jurisdiction_codes()
            else None
        ),
    }


# ---------------- Station 2
class StoryIn(BaseModel):
    text: str


def _tenant_intake_preview(
    text: str,
    pages: list[str] | None = None,
    document_id: str | None = None,
    filename: str | None = None,
) -> dict:
    from app.services.llm_extractor import run_clerical_intake_debrief

    result = run_clerical_intake_debrief(text, user_role_hint="tenant/occupant")
    data = result.get("data") or {}
    source_pages = pages or []

    def page_for_quote(quote: str) -> int | None:
        normalized_quote = " ".join((quote or "").lower().split())
        if not normalized_quote:
            return None
        for page_number, page_text in enumerate(source_pages, start=1):
            if normalized_quote in " ".join(page_text.lower().split()):
                return page_number
        return None

    candidates = []
    for event in data.get("timeline_events") or []:
        quote = str(event.get("exact_quote") or "").strip()[:220]
        candidates.append(
            {
                "id": uuid.uuid4().hex,
                "text": str(event.get("title") or "").strip()[:240],
                "quote": quote,
                "occurred_on": str(event.get("date_iso") or "") or None,
                "source_document_id": document_id,
                "source_filename": filename,
                "source_page": page_for_quote(quote) if document_id else None,
                "confirmed": False,
            }
        )

    return {
        "status": result.get("status", "error"),
        "provider": result.get("provider", "none"),
        "pii_masked": result.get("pii_masked_before_send", 0),
        "candidates": candidates,
        "missing_questions": list(data.get("missing_basic_questions") or [])[:3],
        "document_id": document_id,
        "document_filename": filename,
    }


class ConfirmIn(BaseModel):
    confirmed: bool = True
    text: str | None = None  # optional pencil edit
    money_role: str | None = None  # demand | offer


class NewPartyIn(BaseModel):
    side: str
    spoken: str


class ContactIn(BaseModel):
    field: str  # address | phone | email
    spoken: str


@router.get("/stations/S02")
def get_s02(case_id: str, db: Session = Depends(get_db)):
    return _s02_out(db, _case(db, case_id))


@router.get("/rear-assessment")
def get_rear_assessment(case_id: str, db: Session = Depends(get_db)):
    """Automatic rear-end completeness assessment: timeline gaps, claim-to-proof gaps, and tailored Texas court expectations & rules (strictly non-UPL)."""
    case = _case(db, case_id)
    parties = db.scalars(select(Party).where(Party.case_id == case.id)).all()
    facts = db.scalars(select(Fact).where(Fact.case_id == case.id).order_by(Fact.occurred_on)).all()
    exhibits = db.scalars(select(Exhibit).where(Exhibit.case_id == case.id)).all()
    claims = db.scalars(select(CaseClaim).where(CaseClaim.case_id == case.id)).all()

    role = case.role or "plaintiff"
    tier = case.court_tier or "county"
    is_def = role == "defendant"
    other_side = "plaintiff" if is_def else "defendant"

    gaps: list[dict] = []
    # 1. Party & Service address gaps
    other_party = next((p for p in parties if p.side == other_side and p.name), None)
    if not other_party:
        gaps.append({
            "id": "gap_other_party",
            "category": "Party",
            "question": f"What is the exact full legal name of the {'Plaintiff' if is_def else 'Defendant'}?",
        })
    elif not is_def and not (other_party.address or other_party.service_agent):
        gaps.append({
            "id": "gap_service_addr",
            "category": "Service (TRCP 99)",
            "question": f"What is the street address or Registered Agent address where {other_party.name} can be served with citation?",
        })

    # 2. County gap
    if not case.county:
        gaps.append({
            "id": "gap_county",
            "category": "Venue",
            "question": "Which Texas county did this happen in (or where is the other party located)?",
        })

    # 3. Timeline gaps (undated events or missing core date)
    events = [f for f in facts if f.kind == "event"]
    undated = [f for f in events if not f.occurred_on]
    if not events:
        gaps.append({
            "id": "gap_core_date",
            "category": "Timeline",
            "question": "What exact date were you served with the lawsuit papers?" if is_def else "What exact date did the main event or breach happen?",
        })
    elif undated:
        sample = undated[0].text[:85]
        gaps.append({
            "id": f"gap_date_{undated[0].id}",
            "category": "Timeline",
            "question": f"On your timeline, what exact or approximate date did this happen: \"{sample}\"?",
        })

    # 4. Money / Damages gap
    money_facts = [f for f in facts if f.kind == "money" and f.money_role != "offer" and f.fact_type != "offer"]
    claimed_total = round(sum(float(f.amount or 0) for f in money_facts), 2)
    if not money_facts:
        gaps.append({
            "id": "gap_money",
            "category": "Damages Ledger",
            "question": "What exact dollar amount is being claimed (excluding any settlement offers)?",
        })

    # 5. Claim-to-Proof gaps (active/candidate claims or mentioned evidence without uploaded exhibits)
    linked_claim_ids = {cid for ex in exhibits for cid in (ex.linked_claim_ids or [])}
    unproved_claims = [c for c in claims if c.decision != "not_applicable" and c.family not in linked_claim_ids]
    if unproved_claims:
        lbl = clocks.CLAIM_FAMILIES.get(unproved_claims[0].family, {}).get("label", unproved_claims[0].family)
        gaps.append({
            "id": f"gap_proof_{unproved_claims[0].family}",
            "category": "Claim-to-Proof",
            "question": f"For your {lbl} item, what document, receipt, contract, photo, or video proves it? (Drop it into the hub or name it.)",
        })
    elif not exhibits and events:
        gaps.append({
            "id": "gap_proof_any",
            "category": "Claim-to-Proof",
            "question": "Do you have a contract, receipt, invoice, text message, or photo supporting your facts? Drop it onto the Desk PC or describe it.",
        })

    # Tailored Texas Court Expectations & Governing Rules (based on actual tier, role, claimed total & claims)
    if tier == "jp":
        court_label = "Texas Justice Court (JP · Up to $20,000)"
        discovery_rule = "TRCP 500.9 — Pretrial discovery in JP Court requires judge's permission (leave of court) first."
        answer_rule = "TRCP 502.5 — Defendant's Answer is due 14 days after service."
    elif tier == "business":
        court_label = "Texas Business Court (Tex. Gov't Code Ch. 25A)"
        discovery_rule = (
            "TRCP 47(c)(4) & 190.4 — Level 3 Tailored Discovery Control Plan (complex commercial/governance docket; appeals to Fifteenth Court of Appeals under § 25A.007)."
        )
        answer_rule = "TRCP 99(b) — Defendant's Answer is due Monday at 10:00 a.m. after 20 days from service."
    elif tier == "district":
        court_label = "Texas District Court"
        discovery_rule = (
            "TRCP 47(c)(1) & 190.2 — Level 1 Expedited Action ($250,000 or less: 180-day discovery, 15 ROGs, 15 RFPs, 20h deps)."
            if claimed_total <= 250_000
            else (
                "TRCP 47(c)(4) & 190.3/190.4 — Over $1,000,000 (Level 2 default or Level 3 court-tailored scheduling order)."
                if claimed_total > 1_000_000
                else "TRCP 47(c)(3) & 190.3 — Level 2 Discovery Control Plan (9 months or 30 days before trial, 25 ROGs, 50h deps)."
            )
        )
        answer_rule = "TRCP 99(b) — Defendant's Answer is due Monday at 10:00 a.m. after 20 days from service."
    else:
        court_label = "Texas County Court at Law"
        discovery_rule = (
            "TRCP 47(c)(1) & 190.2 — Level 1 Expedited Action ($250,000 or less: 180-day discovery, 15 ROGs, 15 RFPs, 20h deps)."
            if claimed_total <= 250_000
            else "TRCP 190.3 — Level 2 Discovery Control Plan (9 months or 30 days before trial, 25 ROGs, 50h deps)."
        )
        answer_rule = "TRCP 99(b) — Defendant's Answer is due Monday at 10:00 a.m. after 20 days from service."

    expectations = (
        [
            f"File Original Answer (#5) + Certificate of Service (#13 · TRCP 21a) before deadline ({answer_rule}).",
            "Check Due-Order of Pleading before filing: Special Appearance (TRCP 120a) & Transfer Venue (TRCP 86) are waived if filed after an Answer.",
            "Standalone Original Answer has $0 filing fee (fee or TRCP 145 #4 applies only to Counterclaims or Jury Demand).",
            "Required Initial Disclosures are due 30 days after the first Answer is filed (TRCP 194.2).",
        ]
        if is_def
        else [
            f"Initial eFileTexas envelope: Original Petition (#1) + {'Citation Request (#3)' if tier == 'jp' else 'Civil Case Info Sheet (#2 · TRCP 78a) + Citation Request (#3)'} + Fee Payment or TRCP 145 Waiver (#4).",
            f"Formal service of citation by constable, sheriff, or private server (TRCP 99/107) — Plaintiff cannot serve personally. {answer_rule}",
            "Settlement offers are automatically excluded from pleadings under TRE 408.",
            "Required Initial Disclosures are due 30 days after Defendant files an Answer (TRCP 194.2).",
        ]
    )

    tailored_rules = [
        {"cite": "TRCP 21 / 21c / 21d", "summary": "Every filing must be signed (TRCP 57), redacted of SSN/DL/bank numbers, and submitted as a searchable 8.5×11 Letter PDF."},
        {"cite": "Discovery", "summary": discovery_rule},
        {"cite": "TRE 901 / 902", "summary": "Authenticate receipts, contracts, photos, and videos before trial (or use a Business Records / Personal Knowledge Affidavit)."},
    ]
    for c in claims:
        if c.decision == "not_applicable":
            continue
        meta = clocks.CLAIM_FAMILIES.get(c.family)
        if meta:
            tailored_rules.append({
                "cite": meta.get("cite", c.family),
                "summary": f"{meta['label']}: {meta['years']}-year Texas limitations window (confirm accrual date on Wall Clock S03).",
            })

    fallback = {
        "court_label": court_label,
        "track": role,
        "claimed_total": claimed_total,
        "gaps": gaps,
        "court_expectations": expectations,
        "tailored_rules": tailored_rules,
    }
    result = rear_assessor.run_rear_assessment(db, case, parties, facts, exhibits, claims, fallback)
    db.commit()
    return result


@router.post("/stations/S02/story")
def post_story(case_id: str, body: StoryIn, db: Session = Depends(get_db)):
    case = _case(db, case_id, "S02")
    if len(body.text.strip()) < 10:
        raise HTTPException(422, "Tell a little more of the story (at least a sentence).")
    run = intake.ingest_story(db, case, body.text[:100_000], source="voice")
    db.commit()
    return _s02_out(db, case, run)


@router.post("/stations/S02/tenant-intake/story-preview")
def post_tenant_story_preview(case_id: str, body: StoryIn, db: Session = Depends(get_db)):
    case = _case(db, case_id)
    if (case.track or "").lower() != "eviction" or (case.jurisdiction or "TX").upper() != "TX":
        raise HTTPException(409, "The tenant story-first preview is limited to Texas eviction cases.")
    if len(body.text.strip()) < 10:
        raise HTTPException(422, "Tell a little more of the story (at least a sentence).")
    return _tenant_intake_preview(body.text[:100_000])


@router.post("/stations/S02/tenant-intake/document-preview")
async def post_tenant_document_preview(case_id: str, file: UploadFile = File(...), db: Session = Depends(get_db)):
    case = _case(db, case_id)
    if (case.track or "").lower() != "eviction" or (case.jurisdiction or "TX").upper() != "TX":
        raise HTTPException(409, "The tenant story-first preview is limited to Texas eviction cases.")
    data = await file.read()
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "File is larger than 25 MB.")

    name = (file.filename or "").lower()
    if name.endswith(".pdf"):
        import fitz

        with fitz.open(stream=data, filetype="pdf") as pdf:
            pages = [page.get_text() for page in pdf]
    elif name.endswith(".txt"):
        pages = [data.decode("utf-8", errors="ignore")]
    else:
        raise HTTPException(415, "This pilot accepts PDF and TXT documents.")

    text = "\n\n".join(f"[PAGE {number}]\n{page}" for number, page in enumerate(pages, start=1))
    if len(text.strip()) < 10:
        raise HTTPException(422, "No readable text was found. Use the existing intake to review this document.")
    return _tenant_intake_preview(
        text[:100_000],
        pages=pages,
        document_id=uuid.uuid4().hex,
        filename=file.filename or "document",
    )


@router.post("/stations/S02/document")
async def post_document(case_id: str, file: UploadFile = File(...), db: Session = Depends(get_db)):
    case = _case(db, case_id, "S02")
    data = await file.read()
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "File is larger than 25 MB.")
    from cf2 import vault_storage

    name = re.sub(r"[^A-Za-z0-9._ -]", "_", file.filename or "document")[:120]
    key = f"{uuid.uuid4().hex[:10]}_{name}"
    vault_storage.put_bytes(f"{case.id}/{key}", data, content_type=file.content_type or "application/octet-stream")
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

    ocr_status = ""
    ocr_text = ""
    pii_masked = 0
    needs_ocr = is_img or (lower.endswith(".pdf") and len(text.strip()) < 20)
    if needs_ocr:
        from app.services.vision_ocr import run_vision_ocr_sync
        from cf2 import ai_brain

        norm_mime = (mime or "").split(";", 1)[0].strip().lower()
        if not norm_mime or norm_mime == "application/octet-stream":
            if lower.endswith(".png"):
                norm_mime = "image/png"
            elif lower.endswith((".jpg", ".jpeg")):
                norm_mime = "image/jpeg"
            elif lower.endswith(".webp"):
                norm_mime = "image/webp"
            elif lower.endswith(".pdf"):
                norm_mime = "application/pdf"
        raw_ocr, ocr_status = run_vision_ocr_sync(data, norm_mime)
        if ocr_status == "ok" and raw_ocr:
            ocr_text, pii_masked = ai_brain.mask_pii(raw_ocr)
            text = ocr_text

    run = {"status": "stored", "provider": "none", "added": 0}
    if len(text.strip()) >= 10:
        run = intake.ingest_story(db, case, text, source="doc")
    if ocr_status:
        run["ocr_status"] = ocr_status
        run["ocr_text"] = ocr_text
        run["pii_masked"] = pii_masked
    run["vault_locker"] = count + 1
    db.commit()
    return _s02_out(db, case, run)


@router.patch("/facts/{fact_id}")
def confirm_fact(case_id: str, fact_id: str, body: ConfirmIn, db: Session = Depends(get_db)):
    case = _case(db, case_id)
    f = db.get(Fact, fact_id)
    if not f or f.case_id != case.id:
        raise HTTPException(404, "Card not found")
    old_text = f.text
    if body.text is not None and body.text.strip():
        f.text = intake._clip(body.text, 240)
        f.source = "manual"
    if body.money_role is not None and body.money_role in (
        "damages", "quote", "paid", "offer", "total", "plaintiff_claim", "counterclaim_damages",
        "demand", "expense", "payment_credit",
    ):
        f.money_role = body.money_role
    f.confirmed = body.confirmed
    if f.kind == "money" and f.amount is not None:
        for mi in db.scalars(
            select(MoneyItem).where(MoneyItem.case_id == case.id, MoneyItem.amount == float(f.amount))
        ).all():
            if mi.description == old_text or mi.description == f.text or mi.source_fact_id == f.id:
                mi.confirmed = body.confirmed
                mi.description = f.text
                if f.money_role:
                    mi.money_type = f.money_role
    db.commit()
    return _s02_out(db, case)


@router.delete("/facts/{fact_id}")
def reject_fact(case_id: str, fact_id: str, db: Session = Depends(get_db)):
    case = _case(db, case_id)
    f = db.get(Fact, fact_id)
    if f and f.case_id == case.id:
        if f.kind == "money" and f.amount is not None:
            db.execute(
                delete(MoneyItem).where(
                    MoneyItem.case_id == case.id,
                    MoneyItem.amount == float(f.amount),
                    MoneyItem.description == f.text,
                )
            )
        db.delete(f)
    db.commit()
    return _s02_out(db, case)


@router.get("/stations/S02/next-question")
def get_s02_next_question(case_id: str, db: Session = Depends(get_db)):
    """Smart Gap-Filling Follow-Up ('Teach It You'): returns the single next missing clerical gate fact."""
    from cf2 import ai_brain

    case = _case(db, case_id)
    return ai_brain.next_clerical_intake_question(db, case)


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
    if body.confirmed and not (p.name or "").strip():
        raise HTTPException(422, "Tap ✎ Edit to add the legal name before accepting this party card.")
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
class ClaimDecisionIn(BaseModel):
    id: str
    decision: str  # applies | not_applicable | undecided
    trigger_date: date | None = None


class NoticeDecisionIn(BaseModel):
    id: str
    decision: str  # applies | not_applicable | undecided
    status: str | None = None  # sent | not_yet
    trigger_date: date | None = None


class S03In(BaseModel):
    served_on: date | None = None
    incident_on: date | None = None
    claim_family: str | None = None
    dtpa_notice: str | None = None
    dtpa_notice_on: date | None = None
    claim_decision: ClaimDecisionIn | None = None
    notice_decision: NoticeDecisionIn | None = None


def _get_s03_state(case: Case) -> dict:
    raw = (case.m6_state or {}).get("s03_options")
    if isinstance(raw, dict):
        return {
            "provider": raw.get("provider", "none"),
            "triaged_domains": list(raw.get("triaged_domains") or []),
            "story_runs_analyzed": int(raw.get("story_runs_analyzed", -1)),
            "claims": dict(raw.get("claims") or {}),
            "notices": dict(raw.get("notices") or {}),
        }
    return {"provider": "none", "triaged_domains": [], "story_runs_analyzed": -1, "claims": {}, "notices": {}}


def _save_s03_state(case: Case, state: dict) -> None:
    case.m6_state = {**(case.m6_state or {}), "s03_options": state}


def _merge_analyzed_options(case: Case, db: Session, force: bool = False) -> dict:
    state = _get_s03_state(case)
    has_facts = db.scalars(select(Fact.id).where(Fact.case_id == case.id)).first() is not None
    if not has_facts:
        return state
    if not force and state["story_runs_analyzed"] == (case.story_runs or 0) and (state["claims"] or state["notices"]):
        return state

    analyzed = s03_analyzer.analyze_s03_options(db, case)
    claims = dict(state["claims"])
    notices = dict(state["notices"])

    for item in analyzed.get("claim_options") or []:
        cid = item["id"]
        existing = dict(claims.get(cid) or {})
        claims[cid] = {
            "id": cid,
            "reason": item["reason"],
            "suggested_date": item.get("suggested_date") or existing.get("suggested_date"),
            "decision": existing.get("decision", "undecided"),
            "trigger_date": existing.get("trigger_date"),
            "source": item.get("source", "llm"),
            "domain": item.get("domain", ""),
            "elements_cite": item.get("elements_cite", ""),
            "elements": item.get("elements") or [],
            "elements_matched": int(item.get("elements_matched") or 0),
            "elements_total": int(item.get("elements_total") or 0),
            "matched_quotes": item.get("matched_quotes") or [],
            "missing_facts": item.get("missing_facts") or [],
            "missing_prompts": item.get("missing_prompts") or [],
        }
    for item in analyzed.get("notice_options") or []:
        nid = item["id"]
        existing = dict(notices.get(nid) or {})
        notices[nid] = {
            "id": nid,
            "reason": item["reason"],
            "suggested_date": item.get("suggested_date") or existing.get("suggested_date"),
            "decision": existing.get("decision", "undecided"),
            "status": existing.get("status", ""),
            "trigger_date": existing.get("trigger_date"),
            "source": item.get("source", "llm"),
        }

    if analyzed.get("served_on_suggested") and not case.served_on_suggested:
        try:
            case.served_on_suggested = date.fromisoformat(analyzed["served_on_suggested"])
        except ValueError:
            pass

    state = {
        "provider": analyzed.get("provider", "offline"),
        "triaged_domains": analyzed.get("triaged_domains") or [],
        "story_runs_analyzed": case.story_runs or 0,
        "claims": claims,
        "notices": notices,
    }
    _save_s03_state(case, state)
    return state


def _parse_iso(val: str | None) -> date | None:
    if not val:
        return None
    try:
        return date.fromisoformat(val)
    except ValueError:
        return None


def _claim_families_for(case: Case) -> dict[str, dict]:
    from cf2.cartridges import get_cartridge
    return get_cartridge(case.jurisdiction or "TX").claim_families


def compute_clocks(db: Session, case: Case) -> list[dict]:
    if (case.jurisdiction or "TX").upper() == "BC":
        from cf2 import deadlines as _deadlines
        bc_list = _deadlines.compute_all_deadlines(db, case)
        db.execute(delete(Clock).where(Clock.case_id == case.id, Clock.station_id == "S03"))
        for d in bc_list:
            db.add(Clock(
                case_id=case.id,
                station_id=d.get("station_id") or "S03",
                kind=d["kind"],
                label=d["label"],
                basis=d.get("basis", ""),
                roll_note=d.get("roll_note", ""),
                trigger_date=_parse_iso(d.get("trigger_date")),
                due_date=_parse_iso(d.get("due_date")),
                rule_cite=d.get("rule_cite", ""),
            ))
        db.flush()
        return bc_list

    results: list[clocks.ClockResult] = []
    state = _get_s03_state(case)
    claims_map = state.get("claims") or {}
    notices_map = state.get("notices") or {}

    if case.served_on:
        tier_for_clock = (case.court_tier or "jp").lower()
        results.append(clocks.answer_deadline(tier_for_clock, case.served_on, eviction=clocks.is_eviction_case(case)))

    # Multi-claim limitations clocks for every claim the user explicitly marked "applies"
    applied_claims = [c for c in claims_map.values() if c.get("decision") == "applies" and c.get("id") in clocks.CLAIM_FAMILIES]
    seen_claim_ids: set[str] = set()
    for item in applied_claims:
        cid = item["id"]
        trig = _parse_iso(item.get("trigger_date")) or case.incident_on
        if not trig:
            continue
        seen_claim_ids.add(cid)
        if case.role == "defendant":
            results.append(clocks.defendant_limitations_check(trig, cid))
        else:
            r = clocks.limitations_deadline(cid, trig)
            if len(applied_claims) > 1:
                r.kind = f"limitations:{cid}"
            results.append(r)

    # Legacy single-claim compatibility (when set directly without claim_decision)
    if case.role == "plaintiff" and case.claim_family in clocks.CLAIM_FAMILIES and case.incident_on and case.claim_family not in seen_claim_ids:
        results.append(clocks.limitations_deadline(case.claim_family, case.incident_on))
    if case.role == "defendant" and case.incident_on and not seen_claim_ids:
        results.append(clocks.defendant_limitations_check(case.incident_on))

    # Multi-notice clocks for every pre-suit notice the user explicitly marked "applies"
    seen_notices: set[str] = set()
    for nid, item in notices_map.items():
        if item.get("decision") != "applies" or nid not in clocks.PRE_SUIT_NOTICES:
            continue
        spec = clocks.PRE_SUIT_NOTICES[nid]
        if spec["mode"] == "wait_before_filing":
            if item.get("status") == "sent":
                trig = _parse_iso(item.get("trigger_date")) or (case.dtpa_notice_on if nid == "dtpa_60" else None)
                if trig:
                    seen_notices.add(nid)
                    results.append(clocks.notice_deadline(nid, trig))
        else:
            trig = _parse_iso(item.get("trigger_date")) or case.incident_on
            if trig:
                seen_notices.add(nid)
                results.append(clocks.notice_deadline(nid, trig))

    # Legacy DTPA notice compatibility
    if (
        case.role == "plaintiff"
        and case.claim_family == "dtpa"
        and case.dtpa_notice == "sent"
        and case.dtpa_notice_on
        and "dtpa_60" not in seen_notices
    ):
        results.append(clocks.dtpa_notice_clock(case.dtpa_notice_on))

    db.execute(delete(Clock).where(Clock.case_id == case.id, Clock.station_id == "S03"))
    for r in results:
        db.add(Clock(case_id=case.id, station_id="S03", kind=r.kind, label=r.label, basis=r.basis, roll_note=r.roll_note,
                     trigger_date=r.trigger_date, due_date=r.due_date, rule_cite=r.rule_cite))
    db.flush()
    as_of = clocks.today_tx()
    s06_filed = (
        db.scalars(select(Filing.id).where(Filing.case_id == case.id, Filing.station_id == "S06", Filing.status == "filed")).first()
        is not None
    )

    # Single source of truth: read ALL persisted Clock rows (S03 + S09 Answer + S11 Disclosures) + confirmed overrides
    # so Wall Calendar, Kiosk, Pipeline, and .ics export ALWAYS agree on count and exact due dates.
    all_rows = list(
        db.scalars(select(Clock).where(Clock.case_id == case.id).order_by(Clock.due_date.asc())).all()
    )
    out = []
    seen_keys: set[tuple[str, str]] = set()
    for row in all_rows:
        if not row.due_date:
            continue
        k = (row.kind or row.label, row.due_date.isoformat())
        if k in seen_keys:
            continue
        seen_keys.add(k)
        cr = clocks.ClockResult(
            kind=row.kind,
            label=row.label,
            trigger_date=row.trigger_date or row.due_date,
            due_date=row.due_date,
            rule_cite=row.rule_cite or "",
            basis=row.basis or "",
            roll_note=row.roll_note or "",
        )
        d = cr.as_dict(as_of)
        if row.station_id == "S03":
            if row.kind == "answer" and case.role == "defendant" and s06_filed:
                d["status"] = "satisfied"
                d["label"] = f"SATISFIED · {d['label']}"
            elif (row.kind == "limitations" or row.kind.startswith("limitations:")) and case.role == "plaintiff" and s06_filed:
                d["status"] = "satisfied"
                d["label"] = f"SATISFIED · Filed within {d['label']}"
            elif (row.kind == "dtpa_notice" or row.kind.startswith("notice:")) and not row.label.startswith("Deadline to send") and as_of >= row.due_date:
                d["status"] = "satisfied"
                d["label"] = f"SATISFIED · {d['label']} — clear to file"
        out.append(d)

    overrides = list(
        db.scalars(select(DeadlineOverride).where(DeadlineOverride.case_id == case.id).order_by(DeadlineOverride.due_date.asc())).all()
    )
    for ov in overrides:
        k = (ov.kind or ov.label, ov.due_date.isoformat())
        if k in seen_keys:
            continue
        seen_keys.add(k)
        cr = clocks.ClockResult(
            kind=ov.kind,
            label=ov.label or ov.kind,
            trigger_date=ov.due_date,
            due_date=ov.due_date,
            rule_cite=ov.rule_cite or "Court Scheduling Order",
            basis=ov.note or "Confirmed from Court Scheduling Order.",
            roll_note="",
        )
        out.append(cr.as_dict(as_of))

    out.sort(key=lambda item: item.get("due_date") or "9999-12-31")
    return out


def _s03_out(case: Case, clock_list: list[dict]) -> dict:
    track = (case.track or "civil").lower()
    is_non_civil = track in ("family", "criminal", "municipal", "eviction")
    state = _get_s03_state(case)
    fams = {} if is_non_civil else _claim_families_for(case)
    is_bc = (case.jurisdiction or "TX").upper() == "BC"
    today = clocks.today_tx()
    claim_options = []
    for cid, item in (state.get("claims") or {}).items():
        if cid not in fams:
            continue
        spec = fams[cid]
        trig = _parse_iso(item.get("trigger_date")) or _parse_iso(item.get("suggested_date")) or case.incident_on
        preview_deadline = None
        if trig:
            if is_bc:
                from cf2.cartridges.bc import roll_bc_non_court_day
                raw_due = clocks.add_years(trig, int(spec.get("years") or 2))
                due_d, roll_note = roll_bc_non_court_day(raw_due)
                preview_deadline = clocks.ClockResult(
                    kind=f"limitations:{cid}",
                    label=f"BC 2-Year Basic Limitation ({spec['label']})",
                    trigger_date=trig,
                    due_date=due_d,
                    rule_cite=spec.get("cite", "BC Limitation Act, s. 6"),
                    basis=f"2 years from discovery/incident ({trig.isoformat()}) under BC Limitation Act, s. 6.",
                    roll_note=roll_note,
                ).as_dict(today)
            elif cid in clocks.CLAIM_FAMILIES:
                preview_deadline = clocks.limitations_deadline(cid, trig).as_dict(today)
        missing_prompts = list(item.get("missing_prompts") or [])
        if not trig and not any("date" in p.lower() for p in missing_prompts):
            missing_prompts.insert(0, "No date for the alleged breach or incident in your facts yet.")
        claim_options.append({
            "id": cid,
            "domain": item.get("domain") or spec.get("domain", ""),
            "label": spec["label"],
            "years": spec["years"],
            "cite": spec["cite"],
            "elements_cite": item.get("elements_cite") or spec.get("elements_cite", ""),
            "elements": item.get("elements") or [],
            "elements_matched": int(item.get("elements_matched") or 0),
            "elements_total": int(item.get("elements_total") or len(spec.get("elements") or [])),
            "matched_quotes": item.get("matched_quotes") or [],
            "missing_facts": item.get("missing_facts") or [],
            "missing_prompts": missing_prompts,
            "preview_deadline": preview_deadline,
            "reason": item.get("reason", ""),
            "suggested_date": item.get("suggested_date"),
            "decision": item.get("decision", "undecided"),
            "trigger_date": item.get("trigger_date"),
            "source": item.get("source", "llm"),
        })

    # TRCP 48 alternative-pleading flags when both claims in an overlapping pair are surfaced/applied
    active_or_pending = {c["id"] for c in claim_options if c.get("decision") != "not_applicable"}
    alternative_flags = []
    if not is_bc:
        for rule in clocks.ALTERNATIVE_CLAIM_PAIRS:
            a, b = rule["pair"]
            if a in active_or_pending and b in active_or_pending:
                alternative_flags.append({
                    "pair": [a, b],
                    "labels": [fams[a]["label"], fams[b]["label"]],
                    "cite": rule["cite"],
                    "note": rule["note"],
                })

    notice_options = []
    if not is_non_civil:
        for nid, item in (state.get("notices") or {}).items():
            if nid not in clocks.PRE_SUIT_NOTICES:
                continue
            spec = clocks.PRE_SUIT_NOTICES[nid]
            notice_options.append({
                "id": nid,
                "label": spec["label"],
                "wait_days": spec["wait_days"],
                "mode": spec["mode"],
                "cite": spec["cite"],
                "date_prompt": spec["date_prompt"],
                "reason": item.get("reason", ""),
                "suggested_date": item.get("suggested_date"),
                "decision": item.get("decision", "undecided"),
                "status": item.get("status", ""),
                "trigger_date": item.get("trigger_date"),
                "source": item.get("source", "llm"),
            })

    from cf2.cartridges.bc import BC_DOMAIN_BUCKETS
    return {
        "served_on": case.served_on.isoformat() if case.served_on else None,
        "served_on_suggested": case.served_on_suggested.isoformat() if case.served_on_suggested else None,
        "incident_on": case.incident_on.isoformat() if case.incident_on else None,
        "claim_family": "" if is_non_civil else case.claim_family,
        "dtpa_notice": "" if is_non_civil else case.dtpa_notice,
        "dtpa_notice_on": None if is_non_civil else (case.dtpa_notice_on.isoformat() if case.dtpa_notice_on else None),
        "claim_families": [
            {"id": k, "domain": v.get("domain", ""), "label": v["label"], "years": v["years"], "cite": v["cite"]}
            for k, v in fams.items()
        ],
        "domain_buckets": [] if is_non_civil else (list(BC_DOMAIN_BUCKETS.values()) if is_bc else list(clocks.DOMAIN_BUCKETS.values())),
        "triaged_domains": [] if is_non_civil else list(state.get("triaged_domains") or []),
        "alternative_flags": [] if is_non_civil else alternative_flags,
        "all_notices": [] if (is_bc or is_non_civil) else [
            {"id": k, "label": v["label"], "wait_days": v["wait_days"], "mode": v["mode"], "cite": v["cite"], "date_prompt": v["date_prompt"], "basis": v["basis"]}
            for k, v in clocks.PRE_SUIT_NOTICES.items()
        ],
        "claim_options": [] if is_non_civil else claim_options,
        "notice_options": notice_options,
        "analyzer_provider": state.get("provider", "none"),
        "today": clocks.today_tx().isoformat(),
        "clocks": clock_list,
    }


@router.get("/stations/S03")
def get_s03(case_id: str, db: Session = Depends(get_db)):
    case = _case(db, case_id)
    if (case.track or "civil").lower() == "civil":
        _merge_analyzed_options(case, db, force=False)
    out = _s03_out(case, compute_clocks(db, case))
    db.commit()
    return out


@router.post("/stations/S03/analyze")
def analyze_s03(case_id: str, db: Session = Depends(get_db)):
    case = _case(db, case_id, "S03")
    if (case.track or "civil").lower() == "civil":
        try:
            _merge_analyzed_options(case, db, force=True)
        except Exception:  # LLM/network hiccup must never break the calendar — keep prior PENDING options
            db.rollback()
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

    state = _get_s03_state(case)
    claims_map = dict(state["claims"])
    notices_map = dict(state["notices"])

    fams = _claim_families_for(case)
    if body.claim_family is not None:
        if body.claim_family not in fams:
            raise HTTPException(422, "Unknown claim type")
        case.claim_family = body.claim_family
        existing = dict(claims_map.get(body.claim_family) or {"id": body.claim_family, "source": "manual"})
        existing["decision"] = "applies"
        if case.incident_on and not existing.get("trigger_date"):
            existing["trigger_date"] = case.incident_on.isoformat()
        claims_map[body.claim_family] = existing

    if body.dtpa_notice is not None:
        if body.dtpa_notice not in ("sent", "not_yet"):
            raise HTTPException(422, "Unknown notice answer")
        case.dtpa_notice = body.dtpa_notice
        existing_n = dict(notices_map.get("dtpa_60") or {"id": "dtpa_60", "source": "manual"})
        existing_n["decision"] = "applies"
        existing_n["status"] = body.dtpa_notice
        if case.dtpa_notice_on:
            existing_n["trigger_date"] = case.dtpa_notice_on.isoformat()
        notices_map["dtpa_60"] = existing_n

    if body.claim_decision is not None:
        cd = body.claim_decision
        if cd.id not in fams:
            raise HTTPException(422, "Unknown claim type")
        if cd.decision not in ("applies", "not_applicable", "undecided"):
            raise HTTPException(422, "Unknown decision")
        if cd.trigger_date is not None and cd.trigger_date > today:
            raise HTTPException(422, "That date is in the future. Tap a date on or before today.")
        existing = dict(claims_map.get(cd.id) or {
            "id": cd.id,
            "reason": f"General {fams[cd.id]['years']}-year limitations rule ({fams[cd.id]['cite']}).",
            "source": "manual",
        })
        existing["decision"] = cd.decision
        if cd.trigger_date is not None:
            existing["trigger_date"] = cd.trigger_date.isoformat()
            if not case.incident_on:
                case.incident_on = cd.trigger_date
        claims_map[cd.id] = existing

        # Sync primary legacy claim_family with the first applied claim
        applied_ids = [k for k, v in claims_map.items() if v.get("decision") == "applies"]
        if applied_ids:
            if case.claim_family not in applied_ids:
                case.claim_family = applied_ids[0]
        elif case.claim_family == cd.id and cd.decision != "applies":
            case.claim_family = ""

    if body.notice_decision is not None:
        nd = body.notice_decision
        if nd.id not in clocks.PRE_SUIT_NOTICES:
            raise HTTPException(422, "Unknown pre-suit notice type")
        if nd.decision not in ("applies", "not_applicable", "undecided"):
            raise HTTPException(422, "Unknown decision")
        if nd.status is not None and nd.status not in ("", "sent", "not_yet"):
            raise HTTPException(422, "Unknown notice status")
        if nd.trigger_date is not None and nd.trigger_date > today:
            raise HTTPException(422, "That date is in the future. Tap a date on or before today.")
        existing_n = dict(notices_map.get(nd.id) or {
            "id": nd.id,
            "reason": clocks.PRE_SUIT_NOTICES[nd.id]["basis"],
            "source": "manual",
        })
        existing_n["decision"] = nd.decision
        if nd.status is not None:
            existing_n["status"] = nd.status
        if nd.trigger_date is not None:
            existing_n["trigger_date"] = nd.trigger_date.isoformat()
        notices_map[nd.id] = existing_n

        # Sync legacy dtpa_notice fields if this is dtpa_60
        if nd.id == "dtpa_60":
            if nd.decision == "applies":
                if nd.status in ("sent", "not_yet"):
                    case.dtpa_notice = nd.status
                if nd.trigger_date is not None:
                    case.dtpa_notice_on = nd.trigger_date
            elif nd.decision == "not_applicable":
                case.dtpa_notice = "n/a"

    state["claims"] = claims_map
    state["notices"] = notices_map
    _save_s03_state(case, state)

    # Sync first-class CaseClaim rows (so /truth and on-read deadlines read directly from `claims`)
    for cid, citem in claims_map.items():
        if cid not in fams:
            continue
        row = db.scalars(select(CaseClaim).where(CaseClaim.case_id == case.id, CaseClaim.family == cid)).first()
        accrual = _parse_iso(citem.get("trigger_date")) or (case.incident_on if citem.get("decision") == "applies" else None)
        sugg = _parse_iso(citem.get("suggested_date"))
        if row:
            row.decision = citem.get("decision", "undecided")
            row.accrual_date = accrual
            row.suggested_date = sugg
            row.reason = str(citem.get("reason") or "")
        else:
            db.add(CaseClaim(
                case_id=case.id,
                family=cid,
                decision=citem.get("decision", "undecided"),
                accrual_date=accrual,
                suggested_date=sugg,
                reason=str(citem.get("reason") or ""),
                source=str(citem.get("source") or "llm"),
            ))

    out = _s03_out(case, compute_clocks(db, case))
    db.commit()
    return out
