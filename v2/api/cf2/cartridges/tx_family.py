"""Texas Family & Custody Cartridge Engine (Phase 1).

Covers:
  - Sub-tracks: Divorce (Title 1), SAPCR Custody / Support (Title 5), TRO / Protective Order (Title 4 / TRCP 680)
  - TRCP 21c minor-child initials privacy shield
  - Deterministic statutory clocks (§ 6.702 60d wait, TRCP 194.2(c) 30d financial disclosures, TRCP 680 14d TRO, § 6.4035 waiver guard)
  - Clerical guideline child-support calculator (Tex. Fam. Code § 154.125 — strictly Non-UPL math)
"""
from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any

from cf2 import clocks
from cf2.models import Case, Filing, ServiceEvent

TX_FAMILY_SUBTRACKS: dict[str, dict[str, str]] = {
    "divorce": {
        "code": "divorce",
        "label": "Divorce (With or Without Children)",
        "cite": "Tex. Fam. Code Title 1 (§§ 6.301, 6.402, 6.702)",
        "residency_rule": "6 months in Texas and 90 days in the filing county (Tex. Fam. Code § 6.301).",
    },
    "sapcr": {
        "code": "sapcr",
        "label": "Custody / Support (SAPCR)",
        "cite": "Tex. Fam. Code Title 5 (§§ 102.008, 103.001, 152.201)",
        "residency_rule": "Child resided in Texas for at least 6 months — UCCJEA home state (Tex. Fam. Code § 152.201).",
    },
    "tro_po": {
        "code": "tro_po",
        "label": "TRO / Protective Order",
        "cite": "TRCP 680; Tex. Fam. Code Title 4 (§ 82.002)",
        "residency_rule": "County where applicant, respondent, or child resides or where family violence occurred (Tex. Fam. Code § 82.003).",
    },
}

# Tex. Fam. Code § 154.125 guideline percentages (1 to 5+ children)
_SUPPORT_PCT_BY_CHILDREN: dict[int, float] = {
    1: 20.0,
    2: 25.0,
    3: 30.0,
    4: 35.0,
    5: 40.0,
}

# Statutory net monthly resources cap under Tex. Fam. Code § 154.125(a-1) (verify current OAG cap)
STATUTORY_NET_RESOURCES_CAP = 9200.0

_INITIALS_RE = re.compile(r"^(?:[A-Z]\.){1,4}$")

_MINOR_CUE_RE = re.compile(
    r"\b(?:minor\s+child(?:ren)?|our\s+(?:daughter|son|child)|my\s+(?:daughter|son|child)|"
    r"the\s+child|daughter|son|baby)\s*(?:named\s+)?([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2})\b"
)

SPO_QUICK_REFERENCE: dict[str, Any] = {
    "rule_cite": "Tex. Fam. Code Ch. 153, Subch. F (§§ 153.312–153.313)",
    "under_100_miles": [
        "1st, 3rd, and 5th weekends of the month (Fri 6:00 p.m. – Sun 6:00 p.m.)",
        "Thursday evenings during the school term (6:00 p.m. – 8:00 p.m.)",
        "Alternating major holidays (Thanksgiving, Winter Break, Spring Break)",
        "30 days of extended summer possession",
    ],
    "over_100_miles": [
        "1st, 3rd, and 5th weekends OR one weekend per month of choice",
        "Every Spring Break + 42 days of extended summer possession",
    ],
    "disclaimer": "General Texas Standard Possession Order (SPO) reference only — not legal advice.",
}


def extract_minor_name_candidates(raw_text: str) -> tuple[list[str], list[str]]:
    """Deterministically detect minor child full names mentioned with family cues.
    Returns (raw_full_names_for_redaction, trcp_21c_initials).
    """
    if not raw_text:
        return [], []
    raw_names: list[str] = []
    seen_low: set[str] = set()
    for m in _MINOR_CUE_RE.finditer(raw_text):
        cand = " ".join(m.group(1).strip().split())
        if len(cand.split()) < 2:
            continue
        low = cand.lower()
        if low not in seen_low:
            seen_low.add(low)
            raw_names.append(cand)
    initials: list[str] = []
    for n in raw_names:
        init = minor_initials(n)
        if init and init not in initials:
            initials.append(init)
    return raw_names, initials


def minor_initials(full_name: str) -> str:
    """Convert a minor child's full name into TRCP 21c initials (e.g., 'Alice Baker' -> 'A.B.')."""
    clean = " ".join((full_name or "").strip().split())
    if not clean:
        return ""
    if _INITIALS_RE.match(clean):
        return clean
    parts = [re.sub(r"[^A-Za-z]", "", p) for p in clean.split()]
    letters = [p[0].upper() for p in parts if p]
    if not letters:
        return ""
    return ".".join(letters[:4]) + "."


def redact_minor_names(text: str, minor_names: list[str] | None) -> tuple[str, int]:
    """Deterministically replace full minor names with TRCP 21c initials (e.g., 'Alice Baker' -> 'A.B.')."""
    if not text or not minor_names:
        return text or "", 0
    out = text
    total = 0
    # Longest names first so multi-word names match before shorter substrings
    cleaned = sorted({(n or "").strip() for n in minor_names if (n or "").strip()}, key=len, reverse=True)
    for raw_name in cleaned:
        if _INITIALS_RE.match(raw_name):
            continue
        init = minor_initials(raw_name)
        if not init:
            continue
        pattern = re.compile(rf"(?<!\w){re.escape(raw_name)}(?!\w)", re.IGNORECASE)
        out, n_subs = pattern.subn(init, out)
        total += n_subs
    return out, total


def compute_guideline_support(net_monthly_resources: float, num_children: int) -> dict[str, Any]:
    """Pure clerical math for Texas Family Code § 154.125 child-support guidelines (Non-UPL)."""
    resources = max(0.0, float(net_monthly_resources or 0.0))
    kids = max(0, int(num_children or 0))
    if kids == 0:
        return {
            "num_children": 0,
            "net_monthly_resources": round(resources, 2),
            "capped_resources": 0.0,
            "rate_pct": 0.0,
            "estimated_monthly_support": 0.0,
            "cap_applied": False,
            "rule_cite": "Tex. Fam. Code § 154.125",
            "disclaimer": "Clerical guideline math only (Tex. Fam. Code § 154.125) — not legal advice.",
        }
    pct = _SUPPORT_PCT_BY_CHILDREN.get(kids, 40.0)
    capped = min(resources, STATUTORY_NET_RESOURCES_CAP)
    monthly = round(capped * (pct / 100.0), 2)
    return {
        "num_children": kids,
        "net_monthly_resources": round(resources, 2),
        "capped_resources": round(capped, 2),
        "rate_pct": pct,
        "estimated_monthly_support": monthly,
        "cap_applied": resources > STATUTORY_NET_RESOURCES_CAP,
        "rule_cite": "Tex. Fam. Code § 154.125",
        "disclaimer": (
            "Clerical guideline math only (Tex. Fam. Code § 154.125; statutory cap check required) — "
            "not legal advice or a prediction of court orders."
        ),
    }


def _parse_iso_date(val: Any) -> date | None:
    if isinstance(val, date):
        return val
    if not val:
        return None
    try:
        return date.fromisoformat(str(val)[:10])
    except ValueError:
        return None


def compute_family_clocks(
    case: Case,
    filings: list[Filing],
    service_events: list[ServiceEvent],
) -> list[dict[str, Any]]:
    """Compute Texas Family Code statutory clocks on read from file-stamp & service dates."""
    if (case.track or "civil").lower() != "family":
        return []
    subtrack = (case.family_subtrack or "divorce").strip().lower()
    meta = dict(case.family_meta or {})
    fv_flag = bool(meta.get("family_violence_flag"))

    out: list[dict[str, Any]] = []

    # Locate key filed dates
    pet_filing = next(
        (
            f
            for f in filings
            if f.file_stamp_date
            and (
                "petition" in (f.doc_type or "").lower()
                or f.doc_type in ("tx_fam_01_original_petition_divorce", "tx_fam_02_original_petition_sapcr")
            )
        ),
        None,
    )
    ans_filing = next(
        (
            f
            for f in filings
            if f.file_stamp_date
            and ("answer" in (f.doc_type or "").lower() or f.doc_type == "tx_fam_04_respondents_original_answer_family")
        ),
        None,
    )
    waiver_filing = next(
        (
            f
            for f in filings
            if "waiver" in (f.doc_type or "").lower() or f.doc_type == "tx_fam_03_waiver_of_service"
        ),
        None,
    )
    tro_filing = next(
        (
            f
            for f in filings
            if f.file_stamp_date and ("tro" in (f.doc_type or "").lower() or "restraining" in (f.doc_type or "").lower())
        ),
        None,
    )

    # 1. 60-Day Divorce Waiting Period (Tex. Fam. Code § 6.702)
    if subtrack == "divorce" and pet_filing and pet_filing.file_stamp_date:
        raw_due = pet_filing.file_stamp_date + timedelta(days=60)
        due, _, roll_note = clocks.roll_non_court_day(raw_due)
        roll_note = roll_note.strip()
        basis = (
            "60-day Divorce waiting period from Petition file-stamp; family-violence flag set — "
            "statutory waiver under Tex. Fam. Code § 6.702(c) may apply."
            if fv_flag
            else "Texas prohibits granting a Divorce before the 60th day after the Original Petition is filed."
        )
        out.append(
            {
                "kind": "tx_family_60d_wait",
                "station_id": "S08",
                "label": "60-Day Divorce Waiting Period (Earliest Prove-Up)",
                "trigger_date": pet_filing.file_stamp_date.isoformat(),
                "due_date": due.isoformat(),
                "roll_note": roll_note,
                "rule_cite": "Tex. Fam. Code § 6.702",
                "basis": basis,
                "waiver_eligible": fv_flag,
            }
        )

    # 2. Post-Filing Waiver of Service Trap Guard (Tex. Fam. Code § 6.4035)
    if waiver_filing:
        waiver_date = _parse_iso_date((waiver_filing.content or {}).get("signed_date")) or waiver_filing.file_stamp_date
        if pet_filing and pet_filing.file_stamp_date and waiver_date and waiver_date <= pet_filing.file_stamp_date:
            out.append(
                {
                    "kind": "tx_family_waiver_defect",
                    "station_id": "S09",
                    "label": "INVALID WAIVER WARNING — Signed On/Before Petition Filing",
                    "trigger_date": waiver_date.isoformat(),
                    "due_date": pet_filing.file_stamp_date.isoformat(),
                    "roll_note": "",
                    "rule_cite": "Tex. Fam. Code § 6.4035(a)",
                    "basis": (
                        "A Texas Waiver of Service MUST be signed AFTER the Original Petition is filed "
                        "and after the Respondent receives a copy of the filed petition."
                    ),
                    "severity": "defect",
                }
            )

    # 3. Mandatory Family Financial Disclosures (TRCP 194.2(c)) — 30 days after first Answer
    if ans_filing and ans_filing.file_stamp_date:
        raw_disc = ans_filing.file_stamp_date + timedelta(days=30)
        due_disc, _, roll_disc = clocks.roll_non_court_day(raw_disc)
        roll_disc = roll_disc.strip()
        out.append(
            {
                "kind": "tx_family_initial_disclosures",
                "station_id": "S11",
                "label": "Mandatory Family Initial Disclosures Due (30 Days)",
                "trigger_date": ans_filing.file_stamp_date.isoformat(),
                "due_date": due_disc.isoformat(),
                "roll_note": roll_disc,
                "rule_cite": "TRCP 194.2(c)",
                "basis": "Required financial & property disclosures due within 30 days after the first Answer is filed.",
            }
        )

    # 4. TRO 14-Day Expiration (TRCP 680)
    if (subtrack == "tro_po" or tro_filing) and tro_filing and tro_filing.file_stamp_date:
        raw_tro = tro_filing.file_stamp_date + timedelta(days=14)
        due_tro, _, roll_tro = clocks.roll_non_court_day(raw_tro)
        roll_tro = roll_tro.strip()
        out.append(
            {
                "kind": "tx_family_tro_14d",
                "station_id": "S03",
                "label": "Temporary Restraining Order (TRO) Expiration (14 Days)",
                "trigger_date": tro_filing.file_stamp_date.isoformat(),
                "due_date": due_tro.isoformat(),
                "roll_note": roll_tro,
                "rule_cite": "TRCP 680",
                "basis": "A TRO expires no later than 14 days after issuance unless extended or replaced by Temporary Orders.",
            }
        )

    return out
