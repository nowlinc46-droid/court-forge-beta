"""Texas Criminal Defense Prep & Record-Clearing Cartridge (TX · Non-UPL).

Strict Constitutional & Statutory Guardrails:
- Non-UPL (Tex. Gov't Code § 81.101(c)): Clerical preparation, deterministic Texas statutory
  clock math, and procedural education only — never legal advice or trial-strategy verdicts.
- Sixth Amendment / Faretta Warning (U.S. Const. Amend. VI; Tex. Code Crim. Proc. Art. 1.051, 26.04):
  For any Class A/B Misdemeanor or Felony carrying jail/prison risk, CourtForge NEVER encourages
  waiving counsel; it prioritizes Affidavit of Indigency / Court-Appointed Counsel requests and
  turnkey Attorney Handoff / Briefs.
- Fifth Amendment Silence Shield (U.S. Const. Amend. V): Flags first-person admission phrasing
  and warns users not to type confessions into public-facing drafts.
- Up-to-date 2025–2026 Texas Statutes:
  - Expunction: Tex. Code Crim. Proc. Ch. 55A (eff. Jan 1, 2025, H.B. 4504 — replaces repealed Ch. 55)
  - Nondisclosure: Tex. Gov't Code Ch. 411, Subch. E-1 (§§ 411.072–411.074)
  - DWI ALR 15-Day Clock: Tex. Transp. Code §§ 724.041, 524.031
  - Jail Release / State-Not-Ready Clocks: Tex. Code Crim. Proc. Art. 17.151
  - Discovery (Michael Morton Act): Tex. Code Crim. Proc. Art. 39.14
  - Municipal Code / Class C: Tex. Code Crim. Proc. Ch. 45A (eff. Jan 1, 2025)
"""
from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any

CRIMINAL_SUBTRACKS = ("expunction", "nondisclosure", "defense_prep", "code_cure")

CRIMINAL_SUBTRACK_META: dict[str, dict[str, str]] = {
    "expunction": {
        "label": "Expunction (Record Destruction · CCP Ch. 55A)",
        "court_requirement": "Texas District Court (Tex. Code Crim. Proc. Art. 55A.251)",
        "cite": "Tex. Code Crim. Proc. Ch. 55A (Arts. 55A.051–55A.253, eff. Jan 1, 2025)",
        "summary": "Destroys arrest and court records after dismissal, acquittal, no-bill, or Class C deferred disposition.",
    },
    "nondisclosure": {
        "label": "Order of Nondisclosure (Record Sealing · Gov't Code Ch. 411)",
        "court_requirement": "Original Sentencing Court (Tex. Gov't Code §§ 411.072–411.0736)",
        "cite": "Tex. Gov't Code Ch. 411, Subch. E-1 (§§ 411.072–411.074)",
        "summary": "Seals eligible deferred adjudication or first-time misdemeanor/DWI records from public background checks.",
    },
    "defense_prep": {
        "label": "Active Charge Defense Prep & Attorney Handoff",
        "court_requirement": "County Criminal Court / District Court (Art. 1.051 & Art. 26.04)",
        "cite": "U.S. Const. Amends. V & VI; CCP Arts. 15.17, 17.151, 26.04, 39.14; Transp. Code § 724.041",
        "summary": "15-day DWI ALR clock, Affidavit of Indigency for Court-Appointed Counsel, Michael Morton Act discovery log, and turnkey Defense Attorney Handoff.",
    },
    "code_cure": {
        "label": "Municipal Code & Ordinance Cure (CCP Ch. 45A)",
        "court_requirement": "Texas Municipal Court / Justice Court (CCP Ch. 45A)",
        "cite": "Tex. Code Crim. Proc. Ch. 45A (eff. Jan 1, 2025)",
        "summary": "Organizes before/after compliance cure proof photos and dismissal requests for non-traffic city code citations.",
    },
}

# Neutral statutory disqualifying offense categories for Nondisclosure (Tex. Gov't Code § 411.074)
NONDISCLOSURE_DISQUALIFIERS: list[dict[str, str]] = [
    {"id": "murder_capital", "label": "Murder or Capital Murder (Penal Code §§ 19.02, 19.03)", "cite": "Tex. Gov't Code § 411.074(b)(1)(B)"},
    {"id": "trafficking", "label": "Trafficking of Persons / Compelling Prostitution", "cite": "Tex. Gov't Code § 411.074(b)(1)(C)"},
    {"id": "family_violence", "label": "Affirmative Finding of Family Violence (CCP Art. 42.013)", "cite": "Tex. Gov't Code § 411.074(b)(1)(D)"},
    {"id": "sex_offender", "label": "Offense Requiring Sex Offender Registration (CCP Ch. 62)", "cite": "Tex. Gov't Code § 411.074(b)(1)(A)"},
    {"id": "injury_child_elderly", "label": "Injury to a Child, Elderly, or Disabled Individual (§ 22.04)", "cite": "Tex. Gov't Code § 411.074(b)(1)(C)"},
    {"id": "stalking_po", "label": "Stalking (§ 42.072) or Violation of Protective Order (§ 25.07)", "cite": "Tex. Gov't Code § 411.074(b)(1)(C)"},
]

_ADMISSION_PATTERNS = (
    re.compile(r"\bi\s+(?:did\s+it|stole|hit|punched|drove\s+drunk|was\s+drunk|had\s+(?:cocaine|meth|weed|marijuana|a\s+gun))\b", re.I),
    re.compile(r"\bi\s+(?:admit|confess|am\s+guilty|broke\s+into|assaulted)\b", re.I),
)


def detect_fifth_amendment_warning(text: str) -> str | None:
    """Return a neutral Fifth Amendment caution if text contains self-incriminating admission phrasing."""
    if not text:
        return None
    for pat in _ADMISSION_PATTERNS:
        if pat.search(text):
            return (
                "Fifth Amendment Caution (U.S. Const. Amend. V): Avoid typing self-incriminating admissions "
                "into public court drafts. Share sensitive factual details strictly in private with a licensed "
                "Texas criminal defense attorney or court-appointed counsel (CCP Art. 26.04)."
            )
    return None


def _parse_iso(raw: str | None) -> date | None:
    if not raw:
        return None
    try:
        return date.fromisoformat(str(raw).strip()[:10])
    except ValueError:
        return None


def compute_alr_15_day_clock(notice_date_iso: str | None) -> dict[str, Any] | None:
    """15 calendar days from DWI arrest/refusal notice to request DPS ALR hearing (Tex. Transp. Code § 724.041)."""
    d = _parse_iso(notice_date_iso)
    if not d:
        return None
    due = d + timedelta(days=15)
    today = date.today()
    days_left = (due - today).days
    return {
        "kind": "alr_15_day",
        "label": "DWI 15-Day ALR License Hearing Request Deadline",
        "start_date": d.isoformat(),
        "due_date": due.isoformat(),
        "due_display": due.strftime("%a, %b %d, %Y"),
        "days_left": days_left,
        "expired": days_left < 0,
        "rule_cite": "Tex. Transp. Code §§ 724.041, 524.031",
        "basis": "15 calendar days from receipt of Notice of Suspension to request an Administrative License Revocation (ALR) hearing before DPS suspension takes effect on day 40.",
    }


def compute_expunction_wait_clock(
    arrest_date_iso: str | None,
    offense_level: str = "class_a_b",
    disposition: str = "dismissed_no_charges",
) -> dict[str, Any] | None:
    """Deterministic Expunction waiting period under Tex. Code Crim. Proc. Ch. 55A (eff. Jan 1, 2025)."""
    d = _parse_iso(arrest_date_iso)
    if not d:
        return None
    disp = (disposition or "").strip().lower()
    lvl = (offense_level or "class_a_b").strip().lower()

    if disp in ("acquitted", "pardoned", "class_c_deferred_completed", "limitations_expired"):
        return {
            "kind": "expunction_wait",
            "label": "Expunction Eligibility (Immediate — No Waiting Period)",
            "start_date": d.isoformat(),
            "due_date": d.isoformat(),
            "due_display": "Eligible Immediately",
            "eligible_now": True,
            "rule_cite": "Tex. Code Crim. Proc. Art. 55A.051 (eff. Jan 1, 2025)",
            "basis": "Acquittal, pardon, completed Class C deferred disposition, or expired statute of limitations requires no Art. 55A.052 waiting period.",
        }

    if lvl == "class_c":
        due = d + timedelta(days=180)
        wait_txt = "180 days (Class C misdemeanor)"
    elif lvl == "felony":
        due = date(d.year + 3, d.month, min(d.day, 28))
        wait_txt = "3 years (Felony)"
    else:
        due = date(d.year + 1, d.month, min(d.day, 28))
        wait_txt = "1 year (Class A or B misdemeanor)"

    today = date.today()
    return {
        "kind": "expunction_wait",
        "label": f"Expunction Waiting Period ({wait_txt})",
        "start_date": d.isoformat(),
        "due_date": due.isoformat(),
        "due_display": due.strftime("%a, %b %d, %Y"),
        "eligible_now": today >= due,
        "rule_cite": "Tex. Code Crim. Proc. Art. 55A.052 (eff. Jan 1, 2025)",
        "basis": f"Statutory waiting period from arrest date ({wait_txt}) before petitioning if the statute of limitations has not yet expired.",
    }


def compute_nondisclosure_wait_clock(
    discharge_date_iso: str | None,
    category: str = "misdemeanor_deferred_non_enum",
) -> dict[str, Any] | None:
    """Deterministic Order of Nondisclosure waiting period (Tex. Gov't Code Ch. 411, Subch. E-1)."""
    d = _parse_iso(discharge_date_iso)
    if not d:
        return None
    cat = (category or "misdemeanor_deferred_non_enum").strip().lower()

    if cat in ("automatic_411_072", "misdemeanor_deferred_non_enum", "misdemeanor_conviction_other"):
        due = d
        wait_txt = "Immediate (upon discharge/dismissal)"
        cite = "Tex. Gov't Code §§ 411.072, 411.0725"
    elif cat in ("misdemeanor_enumerated_2yr", "dwi_interlock_2yr"):
        due = date(d.year + 2, d.month, min(d.day, 28))
        wait_txt = "2 years after discharge/completion"
        cite = "Tex. Gov't Code §§ 411.0725(e)(1), 411.0731(d)(1)"
    else:
        due = date(d.year + 5, d.month, min(d.day, 28))
        wait_txt = "5 years after discharge/completion"
        cite = "Tex. Gov't Code §§ 411.0725(e)(2), 411.0731(d)(2)"

    today = date.today()
    return {
        "kind": "nondisclosure_wait",
        "label": f"Nondisclosure Eligibility ({wait_txt})",
        "start_date": d.isoformat(),
        "due_date": due.isoformat(),
        "due_display": "Eligible Now" if today >= due else due.strftime("%a, %b %d, %Y"),
        "eligible_now": today >= due,
        "rule_cite": cite,
        "basis": f"Statutory waiting period ({wait_txt}) assuming no § 411.074 disqualifying offenses and no new convictions during the wait.",
    }


def compute_art_17_151_release_clock(arrest_date_iso: str | None, offense_level: str = "class_a_b") -> dict[str, Any] | None:
    """Art. 17.151 mandatory PR bond / bail reduction clock if State is not ready for trial."""
    d = _parse_iso(arrest_date_iso)
    if not d:
        return None
    lvl = (offense_level or "class_a_b").strip().lower()
    days_map = {"felony": 90, "class_a": 30, "class_a_b": 30, "class_b": 15, "class_c": 5}
    days = days_map.get(lvl, 30)
    due = d + timedelta(days=days)
    return {
        "kind": "art_17_151",
        "label": f"Art. 17.151 Release / PR Bond Clock ({days}d)",
        "start_date": d.isoformat(),
        "due_date": due.isoformat(),
        "due_display": due.strftime("%a, %b %d, %Y"),
        "rule_cite": "Tex. Code Crim. Proc. Art. 17.151",
        "basis": f"If detained continuously for {days} days without the State being ready for trial, Defendant may seek personal bond or bail reduction through counsel.",
    }


def build_criminal_summary(meta: dict[str, Any] | None, subtrack: str = "expunction") -> dict[str, Any]:
    """Assemble deterministic clocks, eligibility checks, and 5th/6th Amendment guardrails for the Criminal Wing."""
    m = dict(meta or {})
    sub = (subtrack or m.get("subtrack") or "expunction").strip().lower()
    if sub not in CRIMINAL_SUBTRACKS:
        sub = "expunction"
    offense_level = str(m.get("offense_level") or ("class_c" if sub == "code_cure" else "class_a_b")).lower()
    disposition = str(m.get("disposition") or "dismissed_no_charges").lower()
    nondisc_cat = str(m.get("nondisclosure_category") or "misdemeanor_deferred_non_enum").lower()
    disqualifiers_flagged = [str(x) for x in (m.get("disqualifiers") or [])]

    clocks_list: list[dict[str, Any]] = []
    alr = compute_alr_15_day_clock(m.get("alr_notice_date") or (m.get("arrest_date") if m.get("is_dwi") else None))
    if alr:
        clocks_list.append(alr)
    if sub == "expunction":
        exp_ck = compute_expunction_wait_clock(m.get("arrest_date"), offense_level, disposition)
        if exp_ck:
            clocks_list.append(exp_ck)
    elif sub == "nondisclosure":
        nd_ck = compute_nondisclosure_wait_clock(m.get("discharge_date") or m.get("arrest_date"), nondisc_cat)
        if nd_ck:
            clocks_list.append(nd_ck)
    elif sub == "defense_prep":
        rel_ck = compute_art_17_151_release_clock(m.get("arrest_date"), offense_level)
        if rel_ck:
            clocks_list.append(rel_ck)

    carries_jail_risk = sub == "defense_prep" and offense_level != "class_c"
    return {
        "subtrack": sub,
        "subtrack_info": CRIMINAL_SUBTRACK_META[sub],
        "offense_level": offense_level,
        "disposition": disposition,
        "carries_jail_risk": carries_jail_risk,
        "sixth_amendment_notice": (
            "Sixth Amendment Right to Counsel (U.S. Const. Amend. VI; CCP Art. 1.051 & Art. 26.04): "
            "Because this charge carries potential jail or prison time, do NOT waive your right to an attorney. "
            "Use CourtForge to prepare your Affidavit of Indigency (Art. 26.04), protect your 15-day ALR deadline, "
            "and hand your defense counsel a turnkey Bates Evidence Binder."
            if carries_jail_risk
            else ""
        ),
        "fifth_amendment_notice": (
            "Fifth Amendment Silence Shield (U.S. Const. Amend. V): Never type self-incriminating admissions "
            "into court worksheets or speak with investigators without counsel present."
        ),
        "clocks": clocks_list,
        "nondisclosure_disqualifiers_flagged": disqualifiers_flagged,
        "nondisclosure_disqualifiers_catalog": NONDISCLOSURE_DISQUALIFIERS,
        "meta": m,
    }
