"""M5 routes: Back Wings (Stations 11-15) — spoken education + deterministic clocks (actions locked for v1)."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from cf2 import clocks
from cf2.db import get_db
from cf2.models import Case

router = APIRouter(prefix="/api/v2/cases/{case_id}/back-wings")

TRIAL_ORDER_STEPS: list[dict] = [
    {"n": 1, "title": "Voir Dire & Jury Swearing (Jury Trials Only)", "cite": "TRCP 221–236", "detail": "In a jury trial, the judge and parties question prospective jurors to pick an impartial jury."},
    {"n": 2, "title": "Opening Statements", "cite": "TRCP 265(a)", "detail": "Plaintiff speaks first, then Defendant. State what you expect the evidence will show — not argument."},
    {"n": 3, "title": "Plaintiff's Case-in-Chief", "cite": "TRCP 265(b)", "detail": "Plaintiff calls witnesses and offers Vault exhibits to prove each element of the claim; Defendant may cross-examine."},
    {"n": 4, "title": "Defendant's Motion for Directed Verdict", "cite": "TRCP 268", "detail": "After Plaintiff rests, Defendant may ask the judge to rule if Plaintiff offered no evidence on a required element."},
    {"n": 5, "title": "Defendant's Case-in-Chief", "cite": "TRCP 265(c)", "detail": "Defendant calls witnesses and offers exhibits to support defenses or counterclaims; Plaintiff may cross-examine."},
    {"n": 6, "title": "Rebuttal Evidence", "cite": "TRCP 265(f)", "detail": "Plaintiff may offer brief rebuttal evidence strictly answering new matters raised by Defendant."},
    {"n": 7, "title": "Jury Charge & Closing Arguments", "cite": "TRCP 269, 272", "detail": "Each side summarizes how the admitted evidence proves their case under the judge's instructions."},
    {"n": 8, "title": "Verdict & Final Judgment", "cite": "TRCP 290, 301", "detail": "The jury returns a verdict (or the judge announces a bench ruling), and the judge signs the Final Judgment."},
]


def _case(db: Session, case_id: str) -> Case:
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(404, "Case not found")
    return case


def _parse(iso: str | None) -> date | None:
    try:
        return date.fromisoformat(iso) if iso else None
    except ValueError:
        return None


def _out(case: Case) -> dict:
    d = dict(case.back_wing_dates or {})
    tier = case.court_tier or "jp"
    as_of = clocks.today_tx()

    s11_clocks: list[dict] = []
    ans_d = _parse(d.get("answer_filed_on"))
    if ans_d and tier in ("county", "district"):
        s11_clocks.append(clocks.initial_disclosures_clock(ans_d).as_dict(as_of))
    disc_d = _parse(d.get("discovery_received_on"))
    if disc_d:
        s11_clocks.append(clocks.discovery_response_clock(disc_d).as_dict(as_of))

    s12_clocks: list[dict] = []
    msj_d = _parse(d.get("msj_hearing_on"))
    if msj_d:
        s12_clocks.append(clocks.msj_response_clock(msj_d).as_dict(as_of))

    s13_clocks: list[dict] = []
    trial_d = _parse(d.get("trial_on"))
    if trial_d:
        s13_clocks.append(clocks.jury_demand_clock(tier, trial_d).as_dict(as_of))

    s15_clocks: list[dict] = []
    judg_d = _parse(d.get("judgment_on"))
    if judg_d:
        s15_clocks = [c.as_dict(as_of) for c in clocks.post_judgment_clocks(tier, judg_d, eviction=clocks.is_eviction_case(case))]

    return {
        "court_tier": tier,
        "today": as_of.isoformat(),
        "dates": {
            "answer_filed_on": d.get("answer_filed_on"),
            "discovery_received_on": d.get("discovery_received_on"),
            "msj_hearing_on": d.get("msj_hearing_on"),
            "trial_on": d.get("trial_on"),
            "judgment_on": d.get("judgment_on"),
        },
        "clocks": {
            "S11": s11_clocks,
            "S12": s12_clocks,
            "S13": s13_clocks,
            "S15": s15_clocks,
        },
        "trial_order": TRIAL_ORDER_STEPS,
    }


class BackWingDatesIn(BaseModel):
    answer_filed_on: date | None = None
    discovery_received_on: date | None = None
    msj_hearing_on: date | None = None
    trial_on: date | None = None
    judgment_on: date | None = None


@router.get("")
def get_back_wings(case_id: str, db: Session = Depends(get_db)):
    return _out(_case(db, case_id))


@router.put("")
def put_back_wings(case_id: str, body: BackWingDatesIn, db: Session = Depends(get_db)):
    """Educational clock calculators are open even on locked back-wing stations."""
    case = _case(db, case_id)
    d = dict(case.back_wing_dates or {})
    for k in ("answer_filed_on", "discovery_received_on", "msj_hearing_on", "trial_on", "judgment_on"):
        v = getattr(body, k)
        if v is not None:
            d[k] = v.isoformat()
    case.back_wing_dates = d
    db.commit()
    return _out(case)
