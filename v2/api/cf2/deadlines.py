"""Pure on-read Texas deadline & typed money-ledger query engine.

- Deadlines are NEVER stale stored answers: computed live from anchor dates across
  Case, CaseClaim, Filing (mine & opposing), ServiceEvent, DiscoveryItem, and DeadlineOverride.
- Money ledger totals are ALWAYS a query over typed MoneyItem rows
  (claimed | offer | alternative_to | treble) — never a stored number.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from cf2 import clocks
from cf2.models import Case, CaseClaim, DeadlineOverride, DiscoveryItem, Fact, Filing, MoneyItem, ServiceEvent


_SUMMARY_DESC_RE = re.compile(
    r"\b(?:total(?:ing|s|ed)?|in\s+total|grand\s+total|combined\s+total|combined|altogether|sum\s+of|all\s+told|overall\s+total)\b",
    re.I,
)


def _is_summary_total(mtype: str, desc: str) -> bool:
    if (mtype or "").lower() in {"summary_total", "total", "grand_total", "subtotal", "derived_total"}:
        return True
    return bool(_SUMMARY_DESC_RE.search(desc or ""))


_QUOTE_DESC_RE = re.compile(
    r"\b(?:quote(?:d)?|estimat(?:e|ed)|bid|contract\s+price|original\s+price|initial\s+price|apprais(?:al|ed))\b",
    re.I,
)
_PAID_DESC_RE = re.compile(
    r"\b(?:already\s+paid|paid\s+(?:him|her|them|the|a)?|payment\s+made|partial\s+refund|refunded|credited|reimbursed)\b",
    re.I,
)
_RECOVERY_DESC_RE = re.compile(
    r"\b(?:unrefunded|never\s+returned|kept\s+my|overcharg|seeking|owes?\s+me|damages?|out[- ]of[- ]pocket|loss|cost\s+to\s+fix|repair\s+cost|replacement)\b",
    re.I,
)


def _normalize_money_type(mtype: str, desc: str, case_role: str = "plaintiff") -> str:
    mt = (mtype or "").strip().lower()
    if mt == "offer":
        return "offer"
    if mt == "alternative_to":
        return "alternative_to"
    if mt == "treble":
        return "treble"
    if mt == "counterclaim_damages":
        return "counterclaim_damages"
    if mt == "plaintiff_claim":
        return "plaintiff_claim"
    if mt in {"total", "summary_total", "grand_total", "subtotal", "derived_total"} or _SUMMARY_DESC_RE.search(desc or ""):
        return "total"
    if mt == "quote" or (_QUOTE_DESC_RE.search(desc or "") and not _RECOVERY_DESC_RE.search(desc or "")):
        return "quote"
    if mt in {"paid", "payment_credit"} or (_PAID_DESC_RE.search(desc or "") and not _RECOVERY_DESC_RE.search(desc or "")):
        return "paid"
    if case_role == "defendant":
        return "plaintiff_claim"
    return "damages"


def _mark_derived_totals(items: list[dict[str, Any]], case_role: str = "plaintiff") -> None:
    """Normalize into canonical types and detect derived totals."""
    for it in items:
        it["money_type"] = _normalize_money_type(it.get("money_type", ""), it.get("description", ""), case_role=case_role)

    damages = [it for it in items if it["money_type"] == "damages" and it["amount"] > 0]
    if len(damages) >= 3:
        # If the largest damages row equals the exact sum of the remaining damages rows, it is a stated total.
        largest = max(damages, key=lambda x: x["amount"])
        others_sum = round(sum(x["amount"] for x in damages if x is not largest), 2)
        if abs(largest["amount"] - others_sum) < 0.02:
            largest["money_type"] = "total"


def compute_money_ledger(db: Session, case_id: str) -> dict[str, Any]:
    """Query-computed typed money ledger.
    - Plaintiff: sums ONLY `damages` (plus `treble` base); `quote`, `paid`, `offer`, `total` never summed; `total` cross-checks.
    - Defendant: flips — `plaintiff_claim` is context, `paid`/`quote` context, `offer` excluded; sums ONLY `counterclaim_damages`.
    """
    case = db.get(Case, case_id)
    case_role = (case.role or "plaintiff").lower() if case else "plaintiff"
    rows = db.scalars(select(MoneyItem).where(MoneyItem.case_id == case_id, MoneyItem.confirmed.is_(True))).all()

    items: list[dict[str, Any]] = []
    if rows:
        for r in rows:
            items.append({
                "id": r.id,
                "money_type": r.money_type,
                "amount": round(float(r.amount or 0.0), 2),
                "description": r.description,
                "alternative_of_id": r.alternative_of_id,
                "occurred_on": r.occurred_on.isoformat() if r.occurred_on else None,
            })
    else:
        # Seamless read fallback for cases whose money cards only exist in Fact(kind='money')
        facts = db.scalars(
            select(Fact).where(Fact.case_id == case_id, Fact.confirmed.is_(True), Fact.kind == "money")
        ).all()
        for f in facts:
            if f.amount is None:
                continue
            role = (f.money_role or "").lower()
            mtype = "offer" if (role == "offer" or (f.fact_type or "").lower() == "offer") else role
            items.append({
                "id": f.id,
                "money_type": mtype,
                "amount": round(float(f.amount), 2),
                "description": f.text,
                "alternative_of_id": "",
                "occurred_on": f.occurred_on.isoformat() if f.occurred_on else None,
            })

    _mark_derived_totals(items, case_role=case_role)

    damages_items = [i for i in items if i["money_type"] == "damages"]
    counterclaim_items = [i for i in items if i["money_type"] == "counterclaim_damages"]
    plaintiff_claim_items = [i for i in items if i["money_type"] == "plaintiff_claim"]
    total_items = [i for i in items if i["money_type"] == "total"]
    quote_items = [i for i in items if i["money_type"] == "quote"]
    paid_items = [i for i in items if i["money_type"] == "paid"]

    stated_total = round(max((i["amount"] for i in total_items), default=0.0), 2) if total_items else None
    damages_sum = round(sum(i["amount"] for i in damages_items), 2)

    if case_role == "defendant":
        claimed_total = round(sum(i["amount"] for i in counterclaim_items), 2)
    elif damages_items:
        claimed_total = damages_sum
    elif stated_total is not None:
        claimed_total = stated_total
    else:
        claimed_total = 0.0

    total_mismatch = bool(
        case_role != "defendant" and damages_items and stated_total is not None and abs(damages_sum - stated_total) >= 0.02
    )
    mismatch_detail = (
        f"Damages items sum to ${damages_sum:,.2f} vs stated total ${stated_total:,.2f} — verify which items are damages vs context."
        if total_mismatch and stated_total is not None
        else ""
    )

    offer_total = round(sum(i["amount"] for i in items if i["money_type"] == "offer"), 2)
    quote_total = round(sum(i["amount"] for i in quote_items), 2)
    paid_total = round(sum(i["amount"] for i in paid_items), 2)
    plaintiff_claim_context = round(sum(i["amount"] for i in plaintiff_claim_items), 2)
    alternative_total = round(sum(i["amount"] for i in items if i["money_type"] == "alternative_to"), 2)
    treble_base = round(sum(i["amount"] for i in items if i["money_type"] == "treble"), 2)

    return {
        "role": case_role,
        "claimed_total": claimed_total,
        "plaintiff_claim_context": plaintiff_claim_context,
        "stated_total": stated_total,
        "total_mismatch": total_mismatch,
        "mismatch_detail": mismatch_detail,
        "offer_total_excluded": offer_total,
        "quote_total_context": quote_total,
        "paid_total_context": paid_total,
        "alternative_total_excluded": alternative_total,
        "treble_exposure": round(treble_base * 3.0, 2) if treble_base else 0.0,
        "pleading_items": (
            counterclaim_items
            if case_role == "defendant"
            else [i for i in items if i["money_type"] in ("damages", "treble")]
        ),
        "all_items": items,
    }


def compute_all_deadlines(db: Session, case: Case, as_of: date | None = None) -> list[dict[str, Any]]:
    """Compute every active & satisfied Texas deadline on read from anchor dates in the record."""
    today = as_of or clocks.today_tx()
    filings = db.scalars(select(Filing).where(Filing.case_id == case.id)).all()
    claims = db.scalars(select(CaseClaim).where(CaseClaim.case_id == case.id)).all()
    services = db.scalars(select(ServiceEvent).where(ServiceEvent.case_id == case.id)).all()
    disc_items = db.scalars(select(DiscoveryItem).where(DiscoveryItem.case_id == case.id)).all()
    overrides = db.scalars(select(DeadlineOverride).where(DeadlineOverride.case_id == case.id)).all()

    my_opening_filed = any(
        f.filed_by == "mine" and f.station_id == "S06" and f.status == "filed" for f in filings
    )
    opposing_answer = next(
        (f for f in filings if f.filed_by == "opposing" and "answer" in (f.doc_type or "").lower()),
        None,
    )

    out: list[dict[str, Any]] = []
    override_by_kind = {o.kind: o for o in overrides}

    def emit(res: clocks.ClockResult, station_id: str, satisfied_label: str | None = None) -> None:
        if res.kind in override_by_kind:
            ov = override_by_kind[res.kind]
            res = clocks.ClockResult(
                res.kind,
                ov.label or res.label,
                res.trigger_date,
                ov.due_date,
                ov.rule_cite or "Court Scheduling Order",
                ov.note or "Judge-ordered date overrides default TRCP deadline.",
            )
        d = res.as_dict(today)
        d["station_id"] = station_id
        if satisfied_label:
            d["status"] = "satisfied"
            d["label"] = satisfied_label
        out.append(d)

    jur = (case.jurisdiction or "TX").upper()
    if jur == "BC":
        from cf2.cartridges.bc import (
            BC_CLAIM_FAMILIES,
            compute_bc_answer_deadline,
            compute_bc_appeal_deadline,
            compute_bc_discovery_clocks,
            roll_bc_non_court_day,
        )
        served_anchor = case.served_on or next((s.served_on for s in services if s.served_on), None)
        if served_anchor:
            ans_d = compute_bc_answer_deadline(served_anchor)
            sat = "SATISFIED · Response to Civil Claim filed" if opposing_answer is not None else None
            emit(
                clocks.ClockResult(
                    ans_d["kind"], ans_d["label"], ans_d["trigger_date"], ans_d["due_date"],
                    ans_d["rule_cite"], ans_d["basis"], ans_d["roll_note"],
                ),
                "S03" if case.role == "defendant" else "S09",
                sat,
            )
            # Form 22 List of Documents: 35 days after end of pleading period (Rule 7-1(1))
            pleading_end = (opposing_answer.file_stamp_date if opposing_answer and opposing_answer.file_stamp_date else ans_d["due_date"])
            for dc in compute_bc_discovery_clocks(pleading_end):
                emit(
                    clocks.ClockResult(
                        dc["kind"], dc["label"], dc["trigger_date"], dc["due_date"],
                        dc["rule_cite"], dc["basis"], dc["roll_note"],
                    ),
                    "S11",
                )
        # BC Limitation Act s. 6 (2-year basic)
        bc_claims = [c for c in claims if c.decision == "applies" and c.family in BC_CLAIM_FAMILIES]
        if not bc_claims and case.claim_family in BC_CLAIM_FAMILIES and case.incident_on:
            bc_claims = [CaseClaim(case_id=case.id, family=case.claim_family, decision="applies", accrual_date=case.incident_on)]
        for cl in bc_claims:
            accrual = cl.accrual_date or case.incident_on
            if not accrual:
                continue
            fam = BC_CLAIM_FAMILIES[cl.family]
            try:
                raw_due = accrual.replace(year=accrual.year + fam["years"])
            except ValueError:
                raw_due = accrual.replace(month=2, day=28, year=accrual.year + fam["years"])
            due, roll = roll_bc_non_court_day(raw_due)
            emit(
                clocks.ClockResult(
                    f"limitations:{cl.family}",
                    f"{fam['label']} — {fam['years']}-Year Basic Limitation (BC)",
                    accrual,
                    due,
                    fam["cite"],
                    f"Accrual {accrual.isoformat()} + {fam['years']} years (BC Limitation Act, s. 6; 15-year ultimate limit s. 21).",
                    roll,
                ),
                "S03",
                f"SATISFIED · Notice of Civil Claim filed" if my_opening_filed else None,
            )
        # BC Appeal deadline if judgment date recorded
        jud_date_raw = (case.back_wing_dates or {}).get("judgment_on")
        if jud_date_raw:
            try:
                jdate = date.fromisoformat(str(jud_date_raw)[:10])
                ap = compute_bc_appeal_deadline(jdate)
                emit(
                    clocks.ClockResult(
                        ap["kind"], ap["label"], ap["trigger_date"], ap["due_date"],
                        ap["rule_cite"], ap["basis"], ap["roll_note"],
                    ),
                    "S15",
                )
            except ValueError:
                pass
        return out

    # 1. Answer deadline from Service anchor (S03 / S09)
    served_anchor = case.served_on or next((s.served_on for s in services if s.served_on), None)
    if served_anchor and case.court_tier:
        ans = clocks.answer_deadline(case.court_tier, served_anchor, eviction=clocks.is_eviction_case(case))
        sat = None
        if case.role == "defendant" and my_opening_filed:
            sat = f"SATISFIED · {ans.label}"
        elif case.role == "plaintiff" and opposing_answer is not None:
            sat = "SATISFIED · Opposing Answer filed"
        emit(ans, "S03" if case.role == "defendant" else "S09", sat)

    # 2. Limitations computed on read from CaseClaim rows (or legacy case.claim_family)
    applied_claims = [c for c in claims if c.decision == "applies" and c.family in clocks.CLAIM_FAMILIES]
    seen_fams: set[str] = set()
    for cl in applied_claims:
        accrual = cl.accrual_date or case.incident_on
        if not accrual:
            continue
        seen_fams.add(cl.family)
        if case.role == "defendant":
            emit(clocks.defendant_limitations_check(accrual, cl.family), "S03")
        else:
            r = clocks.limitations_deadline(cl.family, accrual)
            r.kind = f"limitations:{cl.family}"
            sat = f"SATISFIED · Filed within {r.label}" if my_opening_filed else None
            emit(r, "S03", sat)

    if case.role == "plaintiff" and case.claim_family in clocks.CLAIM_FAMILIES and case.incident_on and case.claim_family not in seen_fams:
        r = clocks.limitations_deadline(case.claim_family, case.incident_on)
        emit(r, "S03", f"SATISFIED · Filed within {r.label}" if my_opening_filed else None)

    # 3. Pre-suit notice deadlines (from m6_state.s03_options.notices or legacy dtpa_notice_on)
    s03_notices = ((case.m6_state or {}).get("s03_options") or {}).get("notices") or {}
    seen_notices: set[str] = set()
    for nid, nitem in s03_notices.items():
        if nitem.get("decision") != "applies" or nid not in clocks.PRE_SUIT_NOTICES:
            continue
        spec = clocks.PRE_SUIT_NOTICES[nid]
        trig_raw = nitem.get("trigger_date")
        trig = date.fromisoformat(trig_raw) if isinstance(trig_raw, str) and len(trig_raw) >= 10 else None
        if spec["mode"] == "wait_before_filing" and nitem.get("status") != "sent":
            continue
        trig = trig or (case.incident_on if spec["mode"] == "deadline_after_incident" else None)
        if not trig:
            continue
        seen_notices.add(nid)
        r = clocks.notice_deadline(nid, trig)
        sat = f"SATISFIED · {r.label} — clear to file" if (spec["mode"] == "wait_before_filing" and today >= r.due_date) else None
        emit(r, "S03", sat)

    if case.dtpa_notice == "sent" and case.dtpa_notice_on and "dtpa_60" not in seen_notices:
        r = clocks.dtpa_notice_clock(case.dtpa_notice_on)
        sat = f"SATISFIED · {r.label} — clear to file" if today >= r.due_date else None
        emit(r, "S03", sat)

    # 4. Back-wing statutory deadlines from anchor dates (Opposing Answer date, MSJ hearing, Trial, Judgment)
    bw = case.back_wing_dates or {}
    answer_anchor_str = bw.get("answer_on")
    answer_anchor = (
        opposing_answer.file_stamp_date
        if opposing_answer and opposing_answer.file_stamp_date
        else (date.fromisoformat(answer_anchor_str) if isinstance(answer_anchor_str, str) and len(answer_anchor_str) >= 10 else None)
    )
    if answer_anchor and case.court_tier in ("county", "district"):
        emit(clocks.initial_disclosures_clock(answer_anchor), "S11")

    for di in disc_items:
        if di.served_on:
            r = clocks.discovery_response_clock(di.served_on)
            r.kind = f"discovery:{di.id}"
            r.label = f"{di.kind.title()} response due ({di.direction})"
            emit(r, "S11")

    for key, fn, st_id in (
        ("msj_hearing_on", clocks.msj_response_clock, "S12"),
    ):
        raw = bw.get(key)
        if isinstance(raw, str) and len(raw) >= 10:
            emit(fn(date.fromisoformat(raw)), st_id)

    trial_raw = bw.get("trial_on")
    if isinstance(trial_raw, str) and len(trial_raw) >= 10 and case.court_tier:
        emit(clocks.jury_demand_clock(case.court_tier, date.fromisoformat(trial_raw)), "S13")

    judg_raw = bw.get("judgment_on")
    if isinstance(judg_raw, str) and len(judg_raw) >= 10 and case.court_tier:
        for pj in clocks.post_judgment_clocks(case.court_tier, date.fromisoformat(judg_raw), eviction=clocks.is_eviction_case(case)):
            emit(pj, "S15")

    # 4b. Texas Family & Custody statutory clocks (§ 6.702 60d wait, TRCP 194.2(c) 30d disclosures, TRCP 680 14d TRO, § 6.4035 waiver guard)
    if (case.track or "civil").lower() == "family":
        from cf2.cartridges.tx_family import compute_family_clocks
        for fc in compute_family_clocks(case, filings, services):
            due_str = fc.get("due_date")
            trig_str = fc.get("trigger_date")
            if due_str and trig_str:
                try:
                    r = clocks.ClockResult(
                        fc["kind"],
                        fc["label"],
                        date.fromisoformat(trig_str),
                        date.fromisoformat(due_str),
                        fc.get("rule_cite", "Tex. Fam. Code"),
                        fc.get("basis", ""),
                        fc.get("roll_note", ""),
                    )
                    d = r.as_dict(today)
                    d["station_id"] = fc.get("station_id", "S08")
                    if fc.get("severity"):
                        d["severity"] = fc["severity"]
                    if "waiver_eligible" in fc:
                        d["waiver_eligible"] = fc["waiver_eligible"]
                    out.append(d)
                except ValueError:
                    pass

    # 5. Any standalone judge-ordered Scheduling Order overrides not matched to an existing kind
    emitted_kinds = {c["kind"] for c in out}
    for ov in overrides:
        if ov.kind not in emitted_kinds:
            r = clocks.ClockResult(
                ov.kind, ov.label or ov.kind, today, ov.due_date, ov.rule_cite or "Court Scheduling Order", ov.note or "Judge-ordered deadline."
            )
            d = r.as_dict(today)
            d["station_id"] = "S11"
            out.append(d)

    return out
