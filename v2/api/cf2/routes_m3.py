"""M3 routes: Law Library & Drafting Room (Stations 5, 6, and 7)."""
from __future__ import annotations

import os
import re
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.services.motion_drawer_pdfs import TEXAS_DRAWER_MOTIONS, generate_blank_motion_pdf
from cf2 import case_research, docx_builder, library_42, workshop
from cf2.db import API_ROOT, get_db
from cf2.models import Case, CaseClaim, ClaimDefense, Exhibit, Fact, Filing, Party

router = APIRouter(prefix="/api/v2")

# ---------- Station 5: Illuminated Rule Shelves (filtered by role + court tier)
RULE_BOOKS: list[dict] = [
    {
        "id": "trcp_21", "cite": "TRCP 21", "title": "Filing Papers & Motions",
        "roles": ["plaintiff", "defendant"], "tiers": ["jp", "county", "district"],
        "summary": "Every pleading or motion filed with the clerk must be in writing and served on every other party at the same time.",
    },
    {
        "id": "trcp_21a", "cite": "TRCP 21a", "title": "Sending Copies (Certificate of Service)",
        "roles": ["plaintiff", "defendant"], "tiers": ["jp", "county", "district"],
        "summary": "You must send a copy of everything you file to the other side (or their lawyer) via eFileTexas, mail, or email, and attach a signed Certificate of Service.",
    },
    {
        "id": "trcp_21c", "cite": "TRCP 21c", "title": "Hiding Private Numbers (Redaction)",
        "roles": ["plaintiff", "defendant"], "tiers": ["jp", "county", "district"],
        "summary": "Before filing, remove Social Security numbers, bank or credit-card account numbers, driver's license numbers, and minor children's names.",
    },
    {
        "id": "trcp_57", "cite": "TRCP 57", "title": "Your Signature & Contact Block",
        "roles": ["plaintiff", "defendant"], "tiers": ["jp", "county", "district"],
        "summary": "A self-represented party must sign every filing and include their legal name, mailing address, phone number, and email address.",
    },
    {
        "id": "trcp_502_2", "cite": "TRCP 502.2", "title": "Justice Court Petition",
        "roles": ["plaintiff"], "tiers": ["jp"],
        "summary": "In Justice Court (claims up to $20,000), a petition states the parties, the basis of the claim in plain English, and the dollar amount requested.",
    },
    {
        "id": "trcp_47", "cite": "TRCP 47 & 190", "title": "County / District Relief Band & Discovery Level",
        "roles": ["plaintiff"], "tiers": ["county", "district"],
        "summary": "In County or District Court, your petition must state the monetary relief range under TRCP 47 and the Discovery Control Plan level under TRCP 190.",
    },
    {
        "id": "trcp_92_94", "cite": "TRCP 92, 93 & 94", "title": "General Denial, Verified Denials & Affirmative Defenses",
        "roles": ["defendant"], "tiers": ["jp", "county", "district"],
        "summary": "A General Denial (TRCP 92) puts the Plaintiff to proof. Special denials (TRCP 93/185) and Affirmative Defenses like limitations or payment (TRCP 94) must be listed in your Answer or they can be waived.",
    },
    {
        "id": "trcp_502_5", "cite": "TRCP 502.5", "title": "Justice Court Answer Deadline (14 Days)",
        "roles": ["defendant"], "tiers": ["jp"],
        "summary": "In Justice Court, your written Answer is due by the end of the 14th calendar day after service (rolling to the next court day on weekends/holidays).",
    },
    {
        "id": "trcp_99b", "cite": "TRCP 99(b)", "title": "County / District Answer Deadline (Monday After 20 Days)",
        "roles": ["defendant"], "tiers": ["county", "district"],
        "summary": "In County or District Court, your Answer is due by 10:00 a.m. on the Monday next after 20 days from the date you were served.",
    },
]

# ---------- Station 6: Role-Aware Claims & Defenses Catalog (Non-UPL procedural options)
PLAINTIFF_CLAIMS: list[dict] = [
    {"code": "breach_of_contract", "kind": "claim", "label": "Breach of Contract", "rule_cite": "Tex. Civ. Prac. & Rem. Code § 16.004 / Common Law"},
    {"code": "unpaid_debt", "kind": "claim", "label": "Unpaid Debt / Sworn Account", "rule_cite": "TRCP 185 / TRCP 508"},
    {"code": "dtpa", "kind": "claim", "label": "Deceptive Trade Practices (DTPA)", "rule_cite": "Tex. Bus. & Com. Code § 17.46"},
    {"code": "security_deposit", "kind": "claim", "label": "Wrongful Withholding of Security Deposit", "rule_cite": "Tex. Prop. Code § 92.109"},
    {"code": "property_damage", "kind": "claim", "label": "Property Damage / Negligence", "rule_cite": "Tex. Civ. Prac. & Rem. Code § 16.003"},
    {"code": "fraud", "kind": "claim", "label": "Fraud / Misrepresentation", "rule_cite": "Tex. Civ. Prac. & Rem. Code § 16.004(a)(4)"},
    {"code": "tortious_interference", "kind": "claim", "label": "Tortious Interference with Contract", "rule_cite": "Tex. Civ. Prac. & Rem. Code § 16.003 / Common Law"},
    {"code": "conversion", "kind": "claim", "label": "Conversion / Wrongful Taking of Property", "rule_cite": "Tex. Civ. Prac. & Rem. Code § 16.003"},
]

DEFENDANT_DEFENSES: list[dict] = [
    {"code": "general_denial", "kind": "defense", "label": "General Denial", "rule_cite": "TRCP 92"},
    {"code": "limitations", "kind": "defense", "label": "Statute of Limitations (Time-Barred Claim)", "rule_cite": "TRCP 94; Tex. Civ. Prac. & Rem. Code § 16.004"},
    {"code": "lack_of_standing", "kind": "defense", "label": "Lack of Standing / No Proof of Assignment", "rule_cite": "TRCP 93"},
    {"code": "verified_denial", "kind": "defense", "label": "Verified Denial of Sworn Account / Debt", "rule_cite": "TRCP 93 & TRCP 185"},
    {"code": "payment_accord", "kind": "defense", "label": "Payment / Accord and Satisfaction", "rule_cite": "TRCP 94"},
    {"code": "unauthorized_fees", "kind": "defense", "label": "Unauthorized Fees / Improper Charges", "rule_cite": "TRCP 94; Tex. Fin. Code Ch. 392"},
    {"code": "counterclaim_tdca", "kind": "counterclaim", "label": "Counterclaim (Optional — Debt Collection / Offset)", "rule_cite": "TRCP 97"},
]

DRAWER_META: list[dict] = [
    {"id": "early_threshold", "cabinet": 1, "drawer": 1, "label": "Stage 1 · Early & Threshold Motions"},
    {"id": "discovery", "cabinet": 1, "drawer": 2, "label": "Stage 2 · Discovery Motions"},
    {"id": "dispositive", "cabinet": 1, "drawer": 3, "label": "Stage 3 · Dispositive & Summary Judgment"},
    {"id": "trial_prep", "cabinet": 1, "drawer": 4, "label": "Stage 4 · Trial & Pretrial Motions"},
    {"id": "post_judgment", "cabinet": 2, "drawer": 1, "label": "Stage 5 · Post-Judgment & Appeal"},
    {"id": "companions", "cabinet": 2, "drawer": 2, "label": "Companion Orders & Affidavits"},
]


def _case(db: Session, case_id: str, require_station: str | None = None) -> Case:
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(404, "Case not found")
    if require_station and require_station not in (case.unlocked or []):
        raise HTTPException(409, f"{require_station} is locked. Its lesson is open, but actions unlock in order.")
    return case


def _books_for(case: Case) -> list[dict]:
    role = case.role or "plaintiff"
    tier = case.court_tier or "jp"
    return [b for b in RULE_BOOKS if role in b["roles"] and tier in b["tiers"]]


def _s05_out(case: Case) -> dict:
    books = _books_for(case)
    reviewed = list(case.reviewed_rules or [])
    return {
        "books": [{**b, "reviewed": b["id"] in reviewed} for b in books],
        "reviewed_count": sum(1 for b in books if b["id"] in reviewed),
        "required_count": min(2, len(books)),
    }


@router.get("/cases/{case_id}/stations/S05")
def get_s05(case_id: str, db: Session = Depends(get_db)):
    return _s05_out(_case(db, case_id))


@router.get("/cases/{case_id}/stations/S05/research")
def get_s05_primary_research(case_id: str, live: bool = True, q: str = "", db: Session = Depends(get_db)):
    """Free primary-source appellate opinion reader (CourtListener TX / CanLII BC, Non-UPL)."""
    case = _case(db, case_id)
    claims = list(db.scalars(select(CaseClaim).where(CaseClaim.case_id == case.id, CaseClaim.decision != "cut")).all())
    fams = [c.family for c in claims]
    if case.claim_family and case.claim_family not in fams:
        fams.insert(0, case.claim_family)
    return case_research.search_primary_cases(
        case.jurisdiction or "TX",
        fams,
        live_lookup=live,
        track=case.track or "civil",
        query=q,
    )


@router.get("/public/tx-courts/lookup")
def public_tx_court_lookup(q: str = "", live: bool = True):
    """Deterministic + optional CourtListener Texas court name & tier normalizer (Non-UPL)."""
    return case_research.lookup_tx_court(q, live_lookup=live)


@router.post("/cases/{case_id}/stations/S05/rules/{rule_id}")
def review_rule(case_id: str, rule_id: str, db: Session = Depends(get_db)):
    case = _case(db, case_id, require_station="S05")
    valid = {b["id"] for b in _books_for(case)}
    if rule_id not in valid:
        raise HTTPException(404, "Rule book not found for this case")
    cur = list(case.reviewed_rules or [])
    if rule_id not in cur:
        case.reviewed_rules = [*cur, rule_id]
        db.commit()
    return _s05_out(case)


# ---------- Station 6: Drafting Table (Draft/Final Notebooks) + Motion Cabinets
def _get_or_create_s06_filing(db: Session, case: Case) -> Filing:
    doc_type = "answer" if case.role == "defendant" else "petition"
    row = db.scalars(select(Filing).where(Filing.case_id == case.id, Filing.station_id == "S06")).first()
    if not row:
        row = Filing(case_id=case.id, station_id="S06", doc_type=doc_type, status="draft")
        db.add(row)
        db.flush()
    return row


def evaluate_gate_b(case: Case, parties: list[Party], facts: list[Fact], claims: list[ClaimDefense]) -> list[dict]:
    """Strict server-side Gate B preflight checks (fixes legacy TRCP 57 contact-info gap)."""
    has_p = any(p.side == "plaintiff" and p.name.strip() for p in parties)
    has_d = any(p.side == "defendant" and p.name.strip() for p in parties)
    me = next((p for p in parties if p.is_user and p.side == case.role), None)
    trcp57_ok = bool(me and me.name.strip() and me.address.strip() and me.phone.strip() and me.email.strip())
    has_basis = len(claims) > 0
    has_facts = any(f.confirmed and f.kind == "event" for f in facts) or (
        case.role == "defendant" and any(c.code == "general_denial" for c in claims)
    )
    return [
        {"id": "parties", "label": "Plaintiff & Defendant names confirmed", "ok": has_p and has_d},
        {"id": "trcp57", "label": "TRCP 57 Signature & Contact Info (name, address, phone, email)", "ok": trcp57_ok},
        {
            "id": "basis",
            "label": "At least one Defense selected (TRCP 92/93/94)" if case.role == "defendant" else "At least one Claim selected",
            "ok": has_basis,
        },
        {"id": "facts", "label": "Factual basis ready for the pleading", "ok": has_facts},
    ]


def _s06_out(db: Session, case: Case, notice: str = "") -> dict:
    parties = db.scalars(select(Party).where(Party.case_id == case.id)).all()
    facts = db.scalars(select(Fact).where(Fact.case_id == case.id, Fact.confirmed.is_(True)).order_by(Fact.occurred_on)).all()
    claims = db.scalars(select(ClaimDefense).where(ClaimDefense.case_id == case.id)).all()
    exhibits = db.scalars(select(Exhibit).where(Exhibit.case_id == case.id).order_by(Exhibit.locker_no)).all()
    filing = _get_or_create_s06_filing(db, case)
    checks = evaluate_gate_b(case, parties, facts, claims)

    catalog = DEFENDANT_DEFENSES if case.role == "defendant" else PLAINTIFF_CLAIMS
    selected_codes = {c.code for c in claims}
    me = next((p for p in parties if p.is_user and p.side == case.role), None)

    drawers = library_42.list_library_42_grouped(case.jurisdiction or "TX")

    pleading_facts = [
        {"id": f.id, "kind": f.kind, "text": f.text, "occurred_on": f.occurred_on.isoformat() if f.occurred_on else None, "amount": f.amount}
        for f in facts
        if f.kind == "event" or (f.kind == "money" and (f.money_role or "") != "offer")
    ]
    money_confirmed = [f for f in facts if f.kind == "money" and f.amount is not None]
    claimed_total = sum(float(f.amount or 0) for f in money_confirmed if (f.money_role or "") != "offer")
    offers_total = sum(float(f.amount or 0) for f in money_confirmed if (f.money_role or "") == "offer")

    return {
        "notice": notice,
        "doc_type": filing.doc_type,
        "doc_title": "Defendant's Original Answer" if case.role == "defendant" else "Plaintiff's Original Petition",
        "status": filing.status,  # draft | final | filed
        "docx_url": f"/api/v2/cases/{case.id}/stations/S06/docx",
        "catalog": [{**item, "selected": item["code"] in selected_codes} for item in catalog],
        "facts": pleading_facts,
        "damages_summary": {"claimed_total": round(claimed_total, 2), "offers_total": round(offers_total, 2)},
        "verified_example": workshop.verified_example_for(case.role or "plaintiff", case.court_tier or "jp"),
        "build_map": workshop.compile_build_map(case, parties, facts, claims, exhibits),
        "pdf_compare": (filing.content or {}).get("pdf_compare"),
        "user_pdf_uploaded": bool((filing.content or {}).get("user_pdf_key")),
        "exhibits": [{"id": ex.id, "code": f"EX-{ex.locker_no:02d}", "label": ex.label or ex.filename, "affidavit": bool(ex.affidavit)} for ex in exhibits],
        "contact": {
            "name": me.name if me else "",
            "address": me.address if me else "",
            "phone": me.phone if me else "",
            "email": me.email if me else "",
        },
        "checks": checks,
        "gate_b_ready": all(c["ok"] for c in checks),
        "drawers": drawers,
    }


class ToggleClaimIn(BaseModel):
    code: str


class AddFactIn(BaseModel):
    text: str


@router.get("/cases/{case_id}/stations/S06")
def get_s06(case_id: str, db: Session = Depends(get_db)):
    case = _case(db, case_id)
    out = _s06_out(db, case)
    db.commit()
    return out


@router.post("/cases/{case_id}/stations/S06/claims")
def toggle_claim(case_id: str, body: ToggleClaimIn, db: Session = Depends(get_db)):
    case = _case(db, case_id, require_station="S06")
    catalog = DEFENDANT_DEFENSES if case.role == "defendant" else PLAINTIFF_CLAIMS
    spec = next((c for c in catalog if c["code"] == body.code), None)
    if not spec:
        raise HTTPException(422, "Unknown claim or defense option for your role")

    existing = db.scalars(select(ClaimDefense).where(ClaimDefense.case_id == case.id, ClaimDefense.code == body.code)).first()
    if existing:
        db.delete(existing)
    else:
        db.add(ClaimDefense(case_id=case.id, kind=spec["kind"], code=spec["code"], label=spec["label"], rule_cite=spec["rule_cite"]))

    # Editing claims resets FINAL back to DRAFT so Gate B must re-verify
    filing = _get_or_create_s06_filing(db, case)
    if filing.status == "final":
        filing.status = "draft"
    db.commit()
    return _s06_out(db, case)


@router.post("/cases/{case_id}/stations/S06/facts")
def add_draft_fact(case_id: str, body: AddFactIn, db: Session = Depends(get_db)):
    case = _case(db, case_id, require_station="S06")
    text = re.sub(r"\s+", " ", (body.text or "").strip())
    if len(text) < 4:
        raise HTTPException(422, "Say a little more for that fact.")
    db.add(Fact(case_id=case.id, kind="event", text=text[:240], source="voice", confirmed=True))
    filing = _get_or_create_s06_filing(db, case)
    if filing.status == "final":
        filing.status = "draft"
    db.commit()
    return _s06_out(db, case, notice="Added fact to your DRAFT notebook.")


@router.post("/cases/{case_id}/stations/S06/promote")
def promote_draft_to_final(case_id: str, db: Session = Depends(get_db)):
    case = _case(db, case_id, require_station="S06")
    parties = db.scalars(select(Party).where(Party.case_id == case.id)).all()
    facts = db.scalars(select(Fact).where(Fact.case_id == case.id, Fact.confirmed.is_(True))).all()
    claims = db.scalars(select(ClaimDefense).where(ClaimDefense.case_id == case.id)).all()
    checks = evaluate_gate_b(case, parties, facts, claims)
    missing = [c["label"] for c in checks if not c["ok"]]
    if missing:
        raise HTTPException(422, {"code": "GATE_B_INCOMPLETE", "detail": "Finish the checklist before moving to FINAL.", "missing": missing})
    filing = _get_or_create_s06_filing(db, case)
    filing.status = "final"
    db.commit()
    return _s06_out(db, case, notice="Moved to FINAL notebook — ready to download and eFile.")


@router.post("/cases/{case_id}/stations/S06/compare-pdf")
async def compare_user_built_pdf(case_id: str, file: UploadFile = File(...), db: Session = Depends(get_db)):
    """Step 3 of the Drafting Workshop: compare the user's own built PDF for eFile readiness."""
    case = _case(db, case_id, require_station="S06")
    raw = await file.read()
    if not raw:
        raise HTTPException(422, "That file is empty.")
    parties = db.scalars(select(Party).where(Party.case_id == case.id)).all()
    report = workshop.compare_user_pdf(raw, case, parties)

    from cf2 import vault_storage

    safe_name = re.sub(r"[^A-Za-z0-9._ -]", "_", file.filename or "my_filing.pdf")[:100]
    key = f"user_pleading_{uuid.uuid4().hex[:8]}_{safe_name}"
    vault_storage.put_bytes(f"{case.id}/{key}", raw, content_type=file.content_type or "application/pdf")

    filing = _get_or_create_s06_filing(db, case)
    content = dict(filing.content or {})
    content["pdf_compare"] = report
    content["user_pdf_key"] = f"{case.id}/{key}"
    filing.content = content
    if report["ready"]:
        filing.status = "final"
    db.commit()

    notice = (
        f"PDF Readiness Check Passed ({report['score']}) — moved to FINAL and ready for Clerk Window 1!"
        if report["ready"]
        else f"PDF Readiness Check: {report['score']} — review the items marked ✕ below and re-drop your updated PDF."
    )
    return _s06_out(db, case, notice=notice)


@router.get("/cases/{case_id}/stations/S06/docx")
def download_s06_docx(case_id: str, db: Session = Depends(get_db)):
    case = _case(db, case_id)
    parties = db.scalars(select(Party).where(Party.case_id == case.id)).all()
    facts = db.scalars(select(Fact).where(Fact.case_id == case.id, Fact.confirmed.is_(True)).order_by(Fact.occurred_on)).all()
    claims = db.scalars(select(ClaimDefense).where(ClaimDefense.case_id == case.id)).all()
    exhibits = db.scalars(select(Exhibit).where(Exhibit.case_id == case.id).order_by(Exhibit.locker_no)).all()
    blob, filename = docx_builder.build_pleading_docx(case, parties, facts, claims, exhibits)
    return Response(
        content=blob,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/motion-templates/{motion_id}/pdf")
def download_motion_template_pdf(motion_id: str):
    try:
        path = generate_blank_motion_pdf(motion_id)
    except KeyError:
        raise HTTPException(404, "Motion template not found")
    return FileResponse(path, media_type="application/pdf", filename=path.name)


@router.get("/library42")
def list_library_42(station: str | None = None, role: str | None = None, jurisdiction: str = "TX"):
    """List blank fillable AcroForm PDFs for the active jurisdiction (TX default, BC Drafting Worksheets)."""
    groups = library_42.list_library_42_grouped(jurisdiction)
    if station or role:
        role_l = (role or "").lower()
        filtered = []
        for g in groups:
            items = [
                t for t in g["templates"]
                if (not station or t["station"] == station)
                and (not role_l or t["party_tag"].lower() in ("both", role_l))
            ]
            if items:
                filtered.append({**g, "templates": items})
        return {"total": sum(len(g["templates"]) for g in filtered), "drawers": filtered}
    return {"total": sum(len(g["templates"]) for g in groups), "drawers": groups}


@router.get("/library42/{doc_id}/pdf")
def download_library_42_pdf(doc_id: str):
    """Stream a blank, interactive, court-formatted AcroForm PDF (user fills in Acrobat/browser)."""
    try:
        blob, filename = library_42.generate_library_42_pdf(doc_id)
    except KeyError:
        raise HTTPException(404, "Library form not found")
    return Response(
        content=blob,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )


@router.get("/library42/{doc_id}/bundle.zip")
def download_library_42_motion_bundle(doc_id: str):
    """Download a motion + all required Texas judicial companion documents in one eFile-ready .zip."""
    import io
    import zipfile

    spec = library_42.get_library_42_spec(doc_id)
    if not spec:
        raise HTTPException(404, "Library form not found")

    companion_ids = library_42.companions_for_motion(doc_id)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        lead_bytes, lead_name = library_42.generate_library_42_pdf(doc_id)
        zf.writestr(f"01_LEAD_{lead_name}", lead_bytes)
        for idx, cid in enumerate(companion_ids, start=2):
            c_bytes, c_name = library_42.generate_library_42_pdf(cid)
            zf.writestr(f"{idx:02d}_COMPANION_{c_name}", c_bytes)

    zip_name = f"CourtForge_TX_Motion_Bundle_{doc_id}.zip"
    return Response(
        content=buf.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{zip_name}"'},
    )


# ---------- Station 7: Court Costs Balance Scale (TRCP 145)
class S07In(BaseModel):
    fee_path: str | None = None  # pay_fee | fee_waiver
    public_benefits: bool | None = None
    legal_aid: bool | None = None
    unable_to_afford: bool | None = None
    household_size: str | None = None


def _s07_out(case: Case) -> dict:
    w = dict(case.fee_waiver_data or {})
    eligible = bool(w.get("public_benefits") or w.get("legal_aid") or w.get("unable_to_afford"))
    est = "$54 (typical Texas Justice Court filing fee)" if case.court_tier == "jp" else "$300–$400 (typical Texas County/District filing fee)"
    if case.role == "defendant":
        est = "$0 in most Texas courts for an Original Answer (counterclaims or jury demands carry fees)"
    return {
        "fee_path": case.fee_path or "",
        "estimated_fee": est,
        "waiver": {
            "public_benefits": bool(w.get("public_benefits")),
            "legal_aid": bool(w.get("legal_aid")),
            "unable_to_afford": bool(w.get("unable_to_afford")),
            "household_size": w.get("household_size", "1"),
        },
        "waiver_eligible": eligible,
        "docx_url": f"/api/v2/cases/{case.id}/stations/S07/docx",
    }


@router.get("/cases/{case_id}/stations/S07")
def get_s07(case_id: str, db: Session = Depends(get_db)):
    return _s07_out(_case(db, case_id))


@router.put("/cases/{case_id}/stations/S07")
def put_s07(case_id: str, body: S07In, db: Session = Depends(get_db)):
    case = _case(db, case_id, require_station="S07")
    if body.fee_path is not None:
        if body.fee_path not in ("pay_fee", "fee_waiver"):
            raise HTTPException(422, "Invalid fee option")
        case.fee_path = body.fee_path
    w = dict(case.fee_waiver_data or {})
    for k in ("public_benefits", "legal_aid", "unable_to_afford", "household_size"):
        v = getattr(body, k)
        if v is not None:
            w[k] = v
    case.fee_waiver_data = w
    db.commit()
    return _s07_out(case)


@router.get("/cases/{case_id}/stations/S07/docx")
def download_s07_docx(case_id: str, db: Session = Depends(get_db)):
    case = _case(db, case_id)
    if case.fee_path != "fee_waiver":
        raise HTTPException(422, "Select the TRCP 145 fee waiver option first.")
    parties = db.scalars(select(Party).where(Party.case_id == case.id)).all()
    blob, filename = docx_builder.build_trcp145_docx(case, parties)
    return Response(
        content=blob,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
