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

# Tex. Fam. Code § 154.125(b) standard guideline percentages (1 to 5+ children, >= $1,000/mo net resources)
_SUPPORT_PCT_BY_CHILDREN: dict[int, float] = {
    1: 20.0,
    2: 25.0,
    3: 30.0,
    4: 35.0,
    5: 40.0,
}

# Tex. Fam. Code § 154.125(c) low-income guideline percentages (< $1,000/mo net resources)
_LOW_INCOME_PCT_BY_CHILDREN: dict[int, float] = {
    1: 15.0,
    2: 20.0,
    3: 25.0,
    4: 30.0,
    5: 35.0,
}

# Tex. Fam. Code § 154.129 multiple-family adjusted guideline table:
# (children_before_court, other_children_not_before_court) -> percentage
_MULTI_HOUSEHOLD_PCT: dict[tuple[int, int], float] = {
    (1, 1): 17.50, (1, 2): 16.00, (1, 3): 14.75, (1, 4): 13.60,
    (2, 1): 22.50, (2, 2): 20.63, (2, 3): 19.00, (2, 4): 17.50,
    (3, 1): 27.38, (3, 2): 25.20, (3, 3): 23.25, (3, 4): 21.50,
    (4, 1): 32.20, (4, 2): 29.75, (4, 3): 27.50, (4, 4): 25.43,
    (5, 1): 37.33, (5, 2): 34.50, (5, 3): 31.86, (5, 4): 29.50,
}

# Statutory net monthly resources cap under Tex. Fam. Code § 154.125(a-1) (OAG 6-year adjustment effective Sept 1, 2025)
STATUTORY_NET_RESOURCES_CAP = 11700.0
STATUTORY_NET_RESOURCES_CAP_EFFECTIVE = "2025-09-01"
LOW_INCOME_THRESHOLD = 1000.0

FAMILY_PORTAL_LINKS: list[dict[str, str]] = [
    {
        "id": "tx_oag_cs",
        "label": "Texas OAG Child Support Portal (Official)",
        "url": "https://www.texasattorneygeneral.gov/child-support",
        "badge": "OFFICIAL OAG",
        "note": "Official Texas Attorney General child support & Income Withholding Order (IWO) resources (Tex. Fam. Code § 158.001).",
    },
    {
        "id": "tx_dshs_vs165",
        "label": "Texas DSHS Form VS-165 (BVS Information on Suit Affecting Family)",
        "url": "https://www.dshs.texas.gov/vital-statistics",
        "badge": "OFFICIAL DSHS",
        "note": "Required by Texas District Clerks before finalizing a Divorce or SAPCR order (Tex. Fam. Code § 108.008).",
    },
    {
        "id": "tx_standing_orders",
        "label": "TexasLawHelp — County Standing Orders & Family Guides",
        "url": "https://texaslawhelp.org/family-divorce-children",
        "badge": "OFFICIAL RESOURCE",
        "note": "Check your county's mandatory Standing Orders (attach to every Divorce/SAPCR petition where required).",
    },
    {
        "id": "tx_state_bar_family",
        "label": "State Bar of Texas Lawyer Referral (QDRO / Contested Custody)",
        "url": "https://www.texasbar.com/AM/Template.cfm?Section=Lawyer_Referral_Service_LRIS_",
        "badge": "STATE BAR TX",
        "note": "Neutral referral to a licensed Texas family attorney for QDRO retirement splits, real-estate deeds, or contested custody.",
    },
]

FAMILY_SAFETY_HOTLINES: list[dict[str, str]] = [
    {"label": "Emergency", "phone": "911", "note": "Immediate danger"},
    {"label": "National Domestic Violence Hotline", "phone": "1-800-799-7233", "note": "24/7 confidential support (Text START to 88788)"},
    {"label": "Texas Advocacy Project (Free Legal Line)", "phone": "1-800-374-4673", "note": "Texas protective order & family-violence legal help"},
]

_INITIALS_RE = re.compile(r"^(?:[A-Z]\.){1,4}$")

_MINOR_CUE_RE = re.compile(
    r"\b(?:minor\s+child(?:ren)?|our\s+(?:daughter|son|child)|my\s+(?:daughter|son|child)|"
    r"the\s+child|daughter|son|baby)\s*(?:named\s+)?([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2})\b"
)

SPO_QUICK_REFERENCE: dict[str, Any] = {
    "rule_cite": "Tex. Fam. Code Ch. 153, Subch. F (§§ 153.312, 153.313, 153.3171)",
    "under_50_miles_espo": [
        "DEFAULT when parents live ≤ 50 miles apart (Tex. Fam. Code § 153.3171 — Expanded SPO)",
        "1st, 3rd, and 5th weekends: Fri school dismissal through Mon school drop-off",
        "Thursday overnights during the school term (Thu school dismissal through Fri school drop-off)",
        "Alternating major holidays (Thanksgiving, Winter Break, Spring Break) + 30 days summer",
    ],
    "under_100_miles": [
        "Parents living 51–100 miles apart (Tex. Fam. Code § 153.312 — Standard SPO)",
        "1st, 3rd, and 5th weekends of the month (Fri 6:00 p.m. – Sun 6:00 p.m.)",
        "Thursday evenings during the school term (6:00 p.m. – 8:00 p.m.)",
        "Alternating major holidays (Thanksgiving, Winter Break, Spring Break) + 30 days summer",
    ],
    "over_100_miles": [
        "Parents living > 100 miles apart (Tex. Fam. Code § 153.313)",
        "1st, 3rd, and 5th weekends OR one weekend per month of choice",
        "Every Spring Break + 42 days of extended summer possession",
    ],
    "disclaimer": "General Texas Standard & Expanded Possession Order reference only — not legal advice.",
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


def compute_guideline_support(
    net_monthly_resources: float,
    num_children: int,
    other_household_children: int = 0,
) -> dict[str, Any]:
    """Pure clerical math for Texas Family Code §§ 154.125, 154.129, 154.181–154.183 child, medical & dental support."""
    resources = max(0.0, float(net_monthly_resources or 0.0))
    kids = max(0, int(num_children or 0))
    other_kids = max(0, int(other_household_children or 0))
    med_cap = round(resources * 0.09, 2)
    dental_cap = round(resources * 0.015, 2)
    if kids == 0:
        return {
            "num_children": 0,
            "other_household_children": other_kids,
            "net_monthly_resources": round(resources, 2),
            "capped_resources": 0.0,
            "statutory_cap": STATUTORY_NET_RESOURCES_CAP,
            "cap_effective_date": STATUTORY_NET_RESOURCES_CAP_EFFECTIVE,
            "low_income_table_applied": False,
            "rate_pct": 0.0,
            "estimated_monthly_support": 0.0,
            "medical_reasonable_cost_cap": 0.0,
            "dental_reasonable_cost_cap": 0.0,
            "cap_applied": False,
            "rule_cite": "Tex. Fam. Code §§ 154.125, 154.181–154.183, 158.001",
            "disclaimer": "Clerical guideline math only (Tex. Fam. Code § 154.125) — not legal advice.",
        }
    kids_key = min(kids, 5)
    low_income = 0.0 < resources < LOW_INCOME_THRESHOLD
    if other_kids > 0 and not low_income:
        pct = _MULTI_HOUSEHOLD_PCT.get((kids_key, min(other_kids, 4)), _SUPPORT_PCT_BY_CHILDREN[kids_key])
        cite = "Tex. Fam. Code §§ 154.125, 154.129, 154.181–154.183"
    elif low_income:
        pct = _LOW_INCOME_PCT_BY_CHILDREN.get(kids_key, 35.0)
        cite = "Tex. Fam. Code § 154.125(c) (Low-Income Table); §§ 154.181–154.183"
    else:
        pct = _SUPPORT_PCT_BY_CHILDREN.get(kids_key, 40.0)
        cite = "Tex. Fam. Code § 154.125(a-1)–(b); §§ 154.181–154.183"
    capped = min(resources, STATUTORY_NET_RESOURCES_CAP)
    monthly = round(capped * (pct / 100.0), 2)
    return {
        "num_children": kids,
        "other_household_children": other_kids,
        "net_monthly_resources": round(resources, 2),
        "capped_resources": round(capped, 2),
        "statutory_cap": STATUTORY_NET_RESOURCES_CAP,
        "cap_effective_date": STATUTORY_NET_RESOURCES_CAP_EFFECTIVE,
        "low_income_table_applied": low_income,
        "rate_pct": pct,
        "estimated_monthly_support": monthly,
        "medical_reasonable_cost_cap": med_cap,
        "dental_reasonable_cost_cap": dental_cap,
        "iwo_required_note": "Texas orders generally include an Income Withholding Order (IWO) under Tex. Fam. Code § 158.001.",
        "cap_applied": resources > STATUTORY_NET_RESOURCES_CAP,
        "rule_cite": cite,
        "disclaimer": (
            f"Clerical guideline math only ({cite}; ${STATUTORY_NET_RESOURCES_CAP:,.0f}/mo cap eff. {STATUTORY_NET_RESOURCES_CAP_EFFECTIVE}) — "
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

    pet_date = (pet_filing.file_stamp_date if pet_filing and pet_filing.file_stamp_date else None) or _parse_iso_date(meta.get("petition_filed_date"))
    waiver_meta_date = _parse_iso_date(meta.get("waiver_signed_date"))

    # 1. 60-Day Divorce Waiting Period (Tex. Fam. Code § 6.702)
    if subtrack == "divorce" and pet_date:
        raw_due = pet_date + timedelta(days=60)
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
                "trigger_date": pet_date.isoformat(),
                "due_date": due.isoformat(),
                "roll_note": roll_note,
                "rule_cite": "Tex. Fam. Code § 6.702",
                "basis": basis,
                "waiver_eligible": fv_flag,
            }
        )

    # 2. Post-Filing Waiver of Service Trap Guard (Tex. Fam. Code § 6.4035)
    if waiver_filing or waiver_meta_date:
        waiver_date = (
            (_parse_iso_date((waiver_filing.content or {}).get("signed_date")) or waiver_filing.file_stamp_date)
            if waiver_filing
            else waiver_meta_date
        )
        if pet_date and waiver_date and waiver_date <= pet_date:
            out.append(
                {
                    "kind": "tx_family_waiver_defect",
                    "station_id": "S09",
                    "label": "INVALID WAIVER WARNING — Signed On/Before Petition Filing",
                    "trigger_date": waiver_date.isoformat(),
                    "due_date": pet_date.isoformat(),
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
