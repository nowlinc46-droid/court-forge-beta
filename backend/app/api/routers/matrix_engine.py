"""Matrix Engine REST API: M11 Word-Group Cross-Ref, Auto-Fact Confirm, State .gov Rule Search, Template Unlock, Role 5 Audit."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import load_owned_case_or_404, serialize_case
from app.db.database import get_db
from app.db.models import (
    ClaimElement,
    DeadlineEntry,
    DeclaredEvidence,
    ExtractedFact,
    LedgerEntry,
    TimelineEvent,
    UnlockedTemplate,
    WitnessEntry,
)
from app.schemas import CaseDetailOut
from app.services.auth_service import get_current_user_id
from app.services.case_index_fts import query_word_group_counts
from app.services.llm_extractor import run_clerical_intake_debrief
from app.services.matrix_orchestrator import (
    build_case_matrix_summary,
    confirm_extracted_fact,
    dismiss_extracted_fact,
    score_declared_evidence_match,
)
from app.services.rule_packs import TEXAS_TRACK_PACKS, detect_case_track_pack, role4_search_state_rules

router = APIRouter(tags=["matrix-engine"])


class WordGroupQueryRequest(BaseModel):
    terms: list[str] = Field(..., min_length=1, max_length=12)
    match_mode: Literal["any", "all"] = "any"


class UnlockTemplateRequest(BaseModel):
    template_id: str = Field(..., min_length=2, max_length=64)
    title: str = Field(default="", max_length=200)
    rule_citation: str = Field(default="", max_length=200)
    source_url: str = Field(default="", max_length=320)


@router.get("/cases/{case_id}/matrix/summary")
def get_matrix_summary(
    case_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> dict:
    case = load_owned_case_or_404(db, case_id, user_id)
    return build_case_matrix_summary(db, case)


@router.post("/cases/{case_id}/matrix/word-groups/query")
def run_word_group_query(
    case_id: str,
    payload: WordGroupQueryRequest,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> dict:
    case = load_owned_case_or_404(db, case_id, user_id)
    fts_res = query_word_group_counts(db, case.id, payload.terms, match_mode=payload.match_mode)
    # Cross-reference those exact word-group terms against the State .gov SQLite Rule Pack!
    matched_rules = role4_search_state_rules(
        jurisdiction_id=case.jurisdiction_id,
        query_text=" ".join(fts_res["terms"]),
        proceeding_type=case.proceeding_type,
        top_k=4,
    )
    fts_res["matched_gov_rules"] = matched_rules
    return fts_res


@router.post("/cases/{case_id}/matrix/facts/{fact_id}/confirm", response_model=CaseDetailOut)
def confirm_fact_route(
    case_id: str,
    fact_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    case = load_owned_case_or_404(db, case_id, user_id)
    fact = confirm_extracted_fact(db, case, fact_id)
    if not fact:
        raise HTTPException(status_code=404, detail="Extracted fact not found.")
    db.expire_all()
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))


@router.post("/cases/{case_id}/matrix/facts/{fact_id}/dismiss", response_model=CaseDetailOut)
def dismiss_fact_route(
    case_id: str,
    fact_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    case = load_owned_case_or_404(db, case_id, user_id)
    if not dismiss_extracted_fact(db, case, fact_id):
        raise HTTPException(status_code=404, detail="Extracted fact not found.")
    db.expire_all()
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))


@router.get("/cases/{case_id}/matrix/rules/search")
def search_state_rule_pack(
    case_id: str,
    q: str = "",
    track_pack: str = "",
    limit: int = 6,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> dict:
    case = load_owned_case_or_404(db, case_id, user_id)
    effective_tp = (track_pack or "").strip()
    if not effective_tp:
        claims_blob = " ".join(
            f"{c.claim_title or ''} {c.element_text or ''}" for c in (getattr(case, "claim_elements", []) or [])
        )
        effective_tp = detect_case_track_pack(
            case_blob=f"{case.title or ''} {claims_blob}",
            court_name=case.court_name or "",
            proceeding_type=case.proceeding_type or "",
        )["id"]
    rules = role4_search_state_rules(
        jurisdiction_id=case.jurisdiction_id,
        query_text=q,
        proceeding_type=case.proceeding_type,
        top_k=max(1, min(limit, 12)),
        track_pack=effective_tp,
    )
    return {
        "jurisdiction_id": case.jurisdiction_id,
        "track_pack": effective_tp,
        "available_track_packs": TEXAS_TRACK_PACKS,
        "query": q,
        "count": len(rules),
        "rules": rules,
    }


TEMPLATE_HUMAN_TITLES: dict[str, str] = {
    "original_answer": "Original Answer / Written Defense (.docx)",
    "original_petition": "Original Petition / Complaint (.docx)",
    "fee_waiver": "Fee Waiver / Statement of Inability (.docx)",
    "notice_of_appeal": "Notice of Appeal (.docx)",
    "exhibit_list": "Courtroom Exhibit Matrix (.docx)",
    "family_response": "Family Law Response (.docx)",
    "criminal_discovery": "Criminal Discovery Request (.docx)",
}


@router.post("/cases/{case_id}/matrix/templates/unlock", response_model=CaseDetailOut, status_code=201)
def unlock_template_in_clerk(
    case_id: str,
    payload: UnlockTemplateRequest,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    """Explicit Law Library action: user reads the .gov rule & example, then unlocks template in Clerk's Office."""
    case = load_owned_case_or_404(db, case_id, user_id)
    existing = db.scalar(
        select(UnlockedTemplate).where(
            UnlockedTemplate.case_id == case.id,
            UnlockedTemplate.template_id == payload.template_id,
        )
    )
    clean_title = (payload.title or "").strip()
    if not clean_title or clean_title.lower().startswith("unlock from"):
        clean_title = TEMPLATE_HUMAN_TITLES.get(payload.template_id) or payload.template_id.replace("_", " ").title()
    if not existing:
        db.add(
            UnlockedTemplate(
                case_id=case.id,
                template_id=payload.template_id,
                title=clean_title,
                rule_citation=payload.rule_citation,
                source_url=payload.source_url,
            )
        )
        db.commit()
    db.expire_all()
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))


@router.post("/cases/{case_id}/matrix/apply-caption", response_model=CaseDetailOut)
def apply_extracted_caption_and_jurisdiction(
    case_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    """1-Click Apply: hydrate Case Caption, Date Served, and auto-located State .gov SQLite Pack."""
    case = load_owned_case_or_404(db, case_id, user_id)
    hints = db.scalars(
        select(ExtractedFact).where(
            ExtractedFact.case_id == case.id,
            ExtractedFact.fact_type == "caption_hint",
            ExtractedFact.status == "proposed",
        )
    ).all()
    if not hints:
        raise HTTPException(status_code=404, detail="No extracted caption hint found.")

    chosen: dict | None = None
    for h in hints:
        try:
            d = json.loads(h.context_snippet or "{}")
        except Exception:
            continue
        if chosen is None or (d.get("case_number") and not chosen.get("case_number")):
            chosen = d

    if chosen:
        if chosen.get("case_number"):
            case.case_number = str(chosen["case_number"])[:60]
        if chosen.get("court_name"):
            case.court_name = str(chosen["court_name"])[:140]
        if chosen.get("plaintiff_name"):
            case.plaintiff_name = str(chosen["plaintiff_name"])[:120]
        if chosen.get("defendant_name"):
            case.defendant_name = str(chosen["defendant_name"])[:120]
        if chosen.get("date_served_iso") and not case.served_date:
            try:
                case.served_date = datetime.fromisoformat(str(chosen["date_served_iso"])[:10]).replace(tzinfo=timezone.utc)
            except ValueError:
                pass
        if chosen.get("plaintiff_name") and chosen.get("defendant_name"):
            case.title = f"{chosen['plaintiff_name']} v. {chosen['defendant_name']}"[:160]
        pack = str(chosen.get("detected_rule_pack") or "").strip()
        if pack == "tx_trcp":
            case.jurisdiction_id = "tx_trcp"

    for h in hints:
        h.status = "confirmed"
    db.commit()
    db.expire_all()
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))


class DebriefParseRequest(BaseModel):
    debrief_text: str = Field(..., min_length=10, max_length=100_000)
    user_name: str | None = Field(default="", max_length=200)
    user_role_hint: str | None = Field(default="", max_length=64)


class DebriefTimelineApplyItem(BaseModel):
    date_iso: str = Field(..., min_length=8, max_length=16)
    title: str = Field(..., min_length=1, max_length=400)
    exact_quote: str = Field(default="", max_length=600)


class DebriefStatutoryDeadlineApplyItem(BaseModel):
    title: str = Field(..., min_length=1, max_length=400)
    due_date_iso: str = Field(..., min_length=8, max_length=16)
    rule_citation: str = Field(default="", max_length=300)
    anchor_date_iso: str = Field(default="", max_length=16)


class DebriefClaimApplyItem(BaseModel):
    claim_title: str = Field(..., min_length=1, max_length=300)
    element_text: str = Field(default="", max_length=600)
    exact_quote: str = Field(default="", max_length=600)


class DebriefWitnessApplyItem(BaseModel):
    name: str = Field(..., min_length=1, max_length=240)
    role: str = Field(default="Fact Witness", max_length=120)
    notes: str = Field(default="", max_length=600)


class DebriefMoneyApplyItem(BaseModel):
    amount_usd: float = Field(..., gt=0)
    description: str = Field(..., min_length=1, max_length=400)
    entry_type: str = Field(default="expense", max_length=48)
    exact_quote: str = Field(default="", max_length=600)


class DebriefApplyRequest(BaseModel):
    apply_rule_pack: bool = False
    detected_rule_pack: str = Field(default="", max_length=64)
    apply_language: bool = False
    language: Literal["en", "es"] = "en"
    apply_role_and_parties: bool = False
    user_role: str = Field(default="", max_length=32)
    user_name: str = Field(default="", max_length=200)
    other_party_name: str = Field(default="", max_length=300)
    apply_court_and_case: bool = False
    court_name: str = Field(default="", max_length=240)
    county_name: str = Field(default="", max_length=120)
    court_tier: str = Field(default="", max_length=32)
    case_number: str = Field(default="", max_length=100)
    apply_pre_suit: bool = False
    pre_suit: bool = False
    relief_band: str = Field(default="", max_length=200)
    apply_jury_demand: bool = False
    jury_demand: bool = False
    apply_served_date: bool = False
    date_served_iso: str = Field(default="", max_length=16)
    timeline_events: list[DebriefTimelineApplyItem] = Field(default_factory=list, max_length=30)
    statutory_deadlines: list[DebriefStatutoryDeadlineApplyItem] = Field(default_factory=list, max_length=12)
    claims: list[DebriefClaimApplyItem] = Field(default_factory=list, max_length=25)
    witnesses: list[DebriefWitnessApplyItem] = Field(default_factory=list, max_length=25)
    money_amounts: list[DebriefMoneyApplyItem] = Field(default_factory=list, max_length=25)
    evidence_mentions: list[str] = Field(default_factory=list, max_length=30)


@router.post("/cases/{case_id}/debrief/parse")
def parse_clerical_intake_debrief(
    case_id: str,
    payload: DebriefParseRequest,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> dict:
    """Strictly READ-ONLY non-UPL clerical intake debrief parser. Touches ZERO database rows."""
    load_owned_case_or_404(db, case_id, user_id)
    return run_clerical_intake_debrief(
        user_text=payload.debrief_text,
        user_name=payload.user_name or "",
        user_role_hint=payload.user_role_hint or "",
    )


@router.post("/cases/{case_id}/debrief/apply", response_model=CaseDetailOut)
def apply_clerical_intake_debrief(
    case_id: str,
    payload: DebriefApplyRequest,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    """Persist ONLY the specific debrief basics explicitly checked and confirmed by the user."""
    case = load_owned_case_or_404(db, case_id, user_id)

    if payload.apply_rule_pack and payload.detected_rule_pack == "tx_trcp":
        case.jurisdiction_id = "tx_trcp"

    if payload.apply_language and payload.language in ("en", "es"):
        case.language = payload.language

    if payload.apply_role_and_parties:
        role = payload.user_role.strip().lower()
        if role in ("plaintiff", "defendant"):
            case.party_role = role
            if role == "plaintiff" and case.proceeding_type == "civil_defense":
                case.proceeding_type = "civil_plaintiff"
            elif role == "defendant" and case.proceeding_type == "civil_plaintiff":
                case.proceeding_type = "civil_defense"
        u_name = payload.user_name.strip()[:120]
        if "[MISSING:" in u_name:
            u_name = ""
        o_name = payload.other_party_name.strip()[:160]
        if "[MISSING:" in o_name:
            o_name = ""
        effective_role = role if role in ("plaintiff", "defendant") else (case.party_role or "defendant")
        if effective_role == "defendant":
            if o_name:
                case.plaintiff_name = o_name
            if u_name:
                case.defendant_name = u_name
        else:
            if u_name:
                case.plaintiff_name = u_name
            if o_name:
                case.defendant_name = o_name
        if (
            case.plaintiff_name
            and case.defendant_name
            and "[MISSING:" not in case.plaintiff_name
            and "[MISSING:" not in case.defendant_name
        ):
            case.title = f"{case.plaintiff_name} v. {case.defendant_name}"[:160]

    if payload.apply_court_and_case:
        co = payload.county_name.strip()[:120]
        ct = payload.court_name.strip()[:140]
        if co:
            case.county_name = co
        if ct:
            # Preserve county inside court_name when user stated both (e.g. Harris County + small claims justice court)
            if co and co.lower() not in ct.lower():
                ct = f"{co} {ct}"[:180]
            case.court_name = ct
            ct_low = ct.lower()
            if "justice" in ct_low or "small claims" in ct_low or "jp" in ct_low:
                case.court_tier = "jp_small_claims"
            elif "county court" in ct_low or "county civil" in ct_low:
                case.court_tier = "county"
            elif "district court" in ct_low:
                case.court_tier = "district"
        if payload.court_tier.strip() in ("jp_small_claims", "county", "district"):
            case.court_tier = payload.court_tier.strip()
        if payload.case_number.strip():
            case.case_number = payload.case_number.strip()[:60]

    if payload.apply_pre_suit:
        case.pre_suit = bool(payload.pre_suit)
        if case.pre_suit:
            case.posture = "pre_suit"
            case.served_date = None
        else:
            case.posture = "filed"
    if (getattr(case, "pipeline_stage", "seat") or "seat") in ("seat", "intake", "confirm"):
        case.pipeline_stage = "vault"
    if payload.relief_band.strip():
        case.relief_band = payload.relief_band.strip()[:120]
    if payload.apply_jury_demand and payload.jury_demand:
        case.jury_demand_filed = True

    if payload.apply_served_date and payload.date_served_iso.strip() and not case.pre_suit:
        try:
            case.served_date = datetime.fromisoformat(payload.date_served_iso.strip()[:10]).replace(tzinfo=timezone.utc)
        except ValueError:
            pass

    # 1. Timeline events — strictly deduplicated by event_date against existing DB rows (zero duplicate dates!)
    existing_tl_rows = db.scalars(select(TimelineEvent).where(TimelineEvent.case_id == case.id)).all()
    existing_tl_dates = {(t.event_date or "").strip()[:10] for t in existing_tl_rows}
    for item in payload.timeline_events[:20]:
        dt = item.date_iso.strip()[:10]
        raw_title = item.title.strip()
        if not dt or not raw_title or dt in existing_tl_dates:
            continue
        existing_tl_dates.add(dt)
        tagged_title = (
            raw_title
            if raw_title.startswith("[User Debrief")
            else f"[User Debrief — Unverified] {raw_title}"
        )[:180]
        desc = (
            f'From user intake debrief (unverified until backed by a Vault exhibit): "{item.exact_quote.strip()}"'
            if item.exact_quote.strip()
            else "Entered from user intake debrief (unverified until backed by a Vault exhibit)."
        )
        db.add(
            TimelineEvent(
                case_id=case.id,
                event_date=dt,
                title=tagged_title,
                description=desc[:400],
                linked_bates="",
            )
        )

    # 2. Deterministic Texas Statutory Deadlines (e.g., DTPA 60-day notice clock) -> DeadlineEntry + Calendar!
    existing_dls = db.scalars(select(DeadlineEntry).where(DeadlineEntry.case_id == case.id)).all()
    existing_dl_keys = {
        (d.due_at.date().isoformat() if d.due_at else "", (d.title or "").lower().strip()[:40])
        for d in existing_dls
    }
    for dl in payload.statutory_deadlines[:8]:
        due_iso = dl.due_date_iso.strip()[:10]
        dl_title = dl.title.strip()[:180]
        if not due_iso or not dl_title:
            continue
        dk = (due_iso, dl_title.lower()[:40])
        if dk in existing_dl_keys:
            continue
        try:
            due_dt = datetime.fromisoformat(due_iso).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
        existing_dl_keys.add(dk)
        db.add(
            DeadlineEntry(
                case_id=case.id,
                title=dl_title,
                due_at=due_dt,
                rule_citation=(dl.rule_citation or "Texas Statutory Notice Clock")[:200],
                source_bates="",
                completed=False,
            )
        )

    # 3. User-Stated Claims -> Claim-to-Proof Checklist (deduplicated)
    existing_claims = {
        (c.claim_title or "").lower().strip()
        for c in db.scalars(select(ClaimElement).where(ClaimElement.case_id == case.id)).all()
    }
    for cl in payload.claims[:15]:
        ct = cl.claim_title.strip()[:160]
        if not ct or ct.lower() in existing_claims:
            continue
        existing_claims.add(ct.lower())
        el_txt = (cl.element_text or f"Stated in user intake: {ct}").strip()[:320]
        db.add(
            ClaimElement(
                case_id=case.id,
                claim_title=ct,
                element_text=el_txt,
                status="missing",
                linked_bates="",
                missing_note="From intake — link Vault exhibit once sealed",
            )
        )

    # 4. Mentioned Witnesses -> Witness Stand Directory (deduplicated)
    existing_wits = {
        (w.name or "").lower().strip()
        for w in db.scalars(select(WitnessEntry).where(WitnessEntry.case_id == case.id)).all()
    }
    for wt in payload.witnesses[:12]:
        wn = wt.name.strip()[:140]
        if not wn or wn.lower() in existing_wits:
            continue
        existing_wits.add(wn.lower())
        db.add(
            WitnessEntry(
                case_id=case.id,
                name=wn,
                role=(wt.role or "Fact Witness").strip()[:80],
                linked_bates="",
                subpoena_status="voluntary" if "spouse" in (wt.role or "").lower() or "wife" in wn.lower() or "husband" in wn.lower() else "not_issued",
                notes=(wt.notes or "Mentioned in intake debrief (unverified).").strip()[:260],
            )
        )

    # 5. Damages / Dollar Amounts -> Damages Ledger (deduplicated by amount_cents)
    existing_ledger = {
        l.amount_cents
        for l in db.scalars(select(LedgerEntry).where(LedgerEntry.case_id == case.id)).all()
    }
    for mi in payload.money_amounts[:12]:
        cents = int(round(float(mi.amount_usd) * 100))
        if cents <= 0 or cents in existing_ledger:
            continue
        existing_ledger.add(cents)
        etype = mi.entry_type.strip().lower()
        if etype not in ("expense", "payment_credit", "demand", "offer"):
            etype = "expense"
        db.add(
            LedgerEntry(
                case_id=case.id,
                entry_type=etype,
                entry_date="",
                description=mi.description.strip()[:220],
                amount_cents=cents,
                linked_bates="",
            )
        )

    # 6. Confirmed Declared Evidence Items -> Server DeclaredEvidence table (strict 1-to-1 auto-seal)
    existing_rows = db.scalars(select(DeclaredEvidence).where(DeclaredEvidence.case_id == case.id)).all()
    existing_decl = {(de.label or "").lower().strip() for de in existing_rows}
    claimed_bates = {de.matched_bates for de in existing_rows if (de.matched_bates or "").strip()}
    available_exhibits = [
        (ev.bates_number, ev.filename or "", ev.summary or "")
        for ev in (case.evidence_items or [])
        if ev.bates_number not in claimed_bates
    ]
    for raw_ev in payload.evidence_mentions[:25]:
        lbl = (raw_ev or "").strip()[:220]
        if len(lbl) < 3 or lbl.lower() in existing_decl:
            continue
        existing_decl.add(lbl.lower())
        matched_bates = ""
        best_score = 0
        for bates, fname, summ in available_exhibits:
            if bates in claimed_bates:
                continue
            sc = score_declared_evidence_match(lbl, fname, summ)
            if sc > best_score:
                best_score = sc
                matched_bates = bates
        if matched_bates:
            claimed_bates.add(matched_bates)
        db.add(
            DeclaredEvidence(
                case_id=case.id,
                label=lbl,
                status="sealed" if matched_bates else "pending",
                matched_bates=matched_bates,
            )
        )

    db.commit()
    db.expire_all()
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))


@router.delete("/cases/{case_id}/matrix/templates/{template_id}", response_model=CaseDetailOut)
def lock_template_in_clerk(
    case_id: str,
    template_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> CaseDetailOut:
    case = load_owned_case_or_404(db, case_id, user_id)
    row = db.scalar(
        select(UnlockedTemplate).where(
            UnlockedTemplate.case_id == case.id,
            UnlockedTemplate.template_id == template_id,
        )
    )
    if row:
        db.delete(row)
        db.commit()
    db.expire_all()
    return serialize_case(load_owned_case_or_404(db, case.id, user_id))
