"""Texas Housing & Evictions Cartridge Engine (Dedicated Wing — TRCP 510 & Tex. Prop. Code Ch. 24 / Ch. 92).

Strictly Non-UPL (Tex. Gov't Code § 81.101(c)):
- Deterministic statutory deadline clocks with TRCP 4 weekend/holiday rollovers.
- Covers BOTH Landlords and Tenants across 4 dedicated sub-tracks:
  1. landlord_eviction — Eviction / Forcible Detainer (Tex. Prop. Code Ch. 24; TRCP 510)
  2. tenant_defense    — Tenant Eviction Defense & Strict 5-Day Appeal (TRCP 510.4, 510.9; Prop. Code § 92.331)
  3. repair_remedy     — Tenant Repair & Remedy (Tex. Prop. Code § 92.056; TRCP 509)
  4. lockout_deposit   — Unlawful Lockout (Writ of Reentry § 92.009) & Security Deposit (§§ 92.103–92.109)
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from cf2 import clocks
from cf2.models import Case

TX_EVICTION_SUBTRACKS: dict[str, dict[str, str]] = {
    "landlord_eviction": {
        "code": "landlord_eviction",
        "label": "Landlord Eviction (Forcible Detainer)",
        "side": "landlord",
        "cite": "Tex. Prop. Code Ch. 24 (§§ 24.002, 24.005); TRCP 510",
        "summary": "3-Day Notice to Vacate -> JP Eviction Petition (TRCP 510.3) -> Trial (10–21 days) -> Writ of Possession (Day 6).",
    },
    "tenant_defense": {
        "code": "tenant_defense",
        "label": "Tenant Eviction Defense & 5-Day Appeal",
        "side": "tenant",
        "cite": "TRCP 510.4, 510.6, 510.9; Tex. Prop. Code § 92.331",
        "summary": "Check 3-Day Notice defects, file Eviction Answer, and calendar the strict 5-calendar-day appeal + rent registry deadline.",
    },
    "repair_remedy": {
        "code": "repair_remedy",
        "label": "Tenant Repair & Remedy (JP Court)",
        "side": "tenant",
        "cite": "Tex. Prop. Code § 92.056; TRCP 509",
        "summary": "Written repair notice (7-day statutory reasonable repair presumption) -> JP Repair & Remedy Petition (TRCP 509.2).",
    },
    "lockout_deposit": {
        "code": "lockout_deposit",
        "label": "Unlawful Lockout (Writ of Reentry) & Deposit",
        "side": "tenant",
        "cite": "Tex. Prop. Code §§ 92.0081, 92.009, 92.103–92.109",
        "summary": "Emergency ex parte JP Application for Writ of Reentry (§ 92.009) or 30-day Security Deposit return demand (§ 92.103).",
    },
}

EVICTION_PORTAL_LINKS: list[dict[str, str]] = [
    {
        "id": "tx_tjctc_eviction",
        "label": "Texas Justice Court Training Center (TJCTC) Eviction Resources",
        "url": "https://www.tjctc.org/SRL/evictions.html",
        "badge": "OFFICIAL TX JP",
        "note": "Official Texas Justice Court self-represented litigant guides for both Landlords and Tenants (TRCP 510).",
    },
    {
        "id": "tx_lawhelp_housing",
        "label": "TexasLawHelp — Evictions, Repairs & Lockouts",
        "url": "https://texaslawhelp.org/house-apartment",
        "badge": "OFFICIAL RESOURCE",
        "note": "Free Texas guides for Eviction Defense, 5-Day Appeals, Repair & Remedy (TRCP 509), and Writ of Reentry (§ 92.009).",
    },
    {
        "id": "tx_efile_jp",
        "label": "eFileTexas.gov (Justice Court Filing Portal)",
        "url": "https://www.efiletexas.gov/",
        "badge": "OFFICIAL PORTAL",
        "note": "File into participating Texas Justice Courts online, or file in person at the Precinct JP Clerk's window.",
    },
]


def _parse_iso(val: Any) -> date | None:
    if isinstance(val, date):
        return val
    if not val:
        return None
    try:
        return date.fromisoformat(str(val)[:10])
    except ValueError:
        return None


def _roll(d: date) -> tuple[date, str]:
    res = clocks.roll_non_court_day(d)
    return res[0], str(res[-1] or "")


def compute_eviction_clocks(meta: dict[str, Any]) -> list[dict[str, Any]]:
    """Compute deterministic Texas TRCP 510 / Prop. Code Ch. 24 & 92 clocks with TRCP 4 rollovers."""
    today = clocks.today_tx()
    out: list[dict[str, Any]] = []

    notice_days = int(meta.get("notice_days") or 3)
    if notice_days < 1:
        notice_days = 3
    notice_date = _parse_iso(meta.get("notice_to_vacate_date"))
    petition_date = _parse_iso(meta.get("petition_filed_date"))
    judgment_date = _parse_iso(meta.get("judgment_date"))
    repair_notice_date = _parse_iso(meta.get("repair_notice_date"))
    surrender_date = _parse_iso(meta.get("surrender_date"))
    monthly_rent = float(meta.get("monthly_rent") or 0.0)

    # 1. Statutory 3-Day Notice to Vacate (Tex. Prop. Code § 24.005)
    if notice_date:
        earliest_file = notice_date + timedelta(days=notice_days)
        due_d, roll_note = _roll(earliest_file)
        days_left = (due_d - today).days
        out.append({
            "kind": "tx_evict_notice_to_vacate",
            "label": f"{notice_days}-Day Notice to Vacate Expiration (Earliest Filing Date)",
            "trigger_date": notice_date.isoformat(),
            "due_date": due_d.isoformat(),
            "due_display": due_d.strftime("%b %d, %Y"),
            "days_left": days_left,
            "status": "satisfied" if days_left < 0 else ("today" if days_left == 0 else ("soon" if days_left <= 3 else "open")),
            "severity": "warning" if days_left >= 0 else "info",
            "rule_cite": "Tex. Prop. Code § 24.005",
            "basis": f"Landlord must give at least {notice_days} days' written Notice to Vacate ({notice_date.isoformat()}) BEFORE filing an Eviction Petition (unless lease specifies otherwise).",
            "roll_note": roll_note,
        })

        # Fatal Filing Defect Check: Petition filed BEFORE notice expired!
        if petition_date and petition_date < earliest_file:
            out.append({
                "kind": "tx_evict_premature_filing_defect",
                "label": "FATAL PROCEDURAL DEFECT — Petition Filed Before Notice to Vacate Expired",
                "trigger_date": petition_date.isoformat(),
                "due_date": earliest_file.isoformat(),
                "due_display": earliest_file.strftime("%b %d, %Y"),
                "days_left": 0,
                "status": "overdue",
                "severity": "defect",
                "rule_cite": "Tex. Prop. Code § 24.005(a); TRCP 510.3",
                "basis": f"Petition filed {petition_date.isoformat()} is BEFORE the {notice_days}-day Notice to Vacate expired ({earliest_file.isoformat()}). Texas JP courts routinely dismiss premature eviction filings.",
                "roll_note": "",
            })

    # 2. Eviction Trial Window (TRCP 510.4(a)(10): 10 to 21 days from Petition)
    if petition_date:
        trial_min = petition_date + timedelta(days=10)
        trial_max, roll_max = _roll(petition_date + timedelta(days=21))
        days_left = (trial_max - today).days
        out.append({
            "kind": "tx_evict_trial_window",
            "label": "JP Eviction Trial Setting Window (10–21 Days)",
            "trigger_date": petition_date.isoformat(),
            "due_date": trial_max.isoformat(),
            "due_display": f"{trial_min.strftime('%b %d')} – {trial_max.strftime('%b %d, %Y')}",
            "days_left": days_left,
            "status": "overdue" if days_left < 0 else ("soon" if days_left <= 7 else "open"),
            "severity": "info",
            "rule_cite": "TRCP 510.4(a)(10)",
            "basis": f"Eviction trial must be set no earlier than 10 days ({trial_min.isoformat()}) and no later than 21 days ({trial_max.isoformat()}) after the petition is filed.",
            "roll_note": roll_max,
        })

    # 3. Strict 5-Calendar-Day Eviction Appeal Clock (TRCP 510.9(a)) + 6-Day Writ of Possession (TRCP 510.8(d))
    if judgment_date:
        appeal_raw = judgment_date + timedelta(days=5)
        appeal_due, appeal_roll = _roll(appeal_raw)
        appeal_days = (appeal_due - today).days
        rent_note = (
            f" For nonpayment appeals via Statement of Inability, 1 month's rent (${monthly_rent:,.2f}) must also be paid into the JP court registry within 5 days (TRCP 510.9(c)(5))."
            if monthly_rent > 0
            else " For nonpayment appeals via Statement of Inability, 1 month's rent must also be paid into the JP court registry within 5 days (TRCP 510.9(c)(5))."
        )
        out.append({
            "kind": "tx_evict_5day_appeal",
            "label": "STRICT 5-DAY Eviction Appeal Deadline (Trial De Novo)",
            "trigger_date": judgment_date.isoformat(),
            "due_date": appeal_due.isoformat(),
            "due_display": appeal_due.strftime("%b %d, %Y"),
            "days_left": appeal_days,
            "status": "overdue" if appeal_days < 0 else ("today" if appeal_days == 0 else ("soon" if appeal_days <= 5 else "open")),
            "severity": "urgent",
            "rule_cite": "TRCP 510.9(a), 510.9(c)(5)",
            "basis": f"Must file Appeal Bond, Cash Deposit, or Statement of Inability within 5 calendar days of JP judgment ({judgment_date.isoformat()}).{rent_note}",
            "roll_note": appeal_roll,
        })

        writ_raw = judgment_date + timedelta(days=6)
        writ_due, writ_roll = _roll(writ_raw)
        writ_days = (writ_due - today).days
        out.append({
            "kind": "tx_evict_writ_of_possession",
            "label": "Earliest Writ of Possession Issuance (Day 6 Post-Judgment)",
            "trigger_date": judgment_date.isoformat(),
            "due_date": writ_due.isoformat(),
            "due_display": writ_due.strftime("%b %d, %Y"),
            "days_left": writ_days,
            "status": "overdue" if writ_days < 0 else ("today" if writ_days == 0 else ("soon" if writ_days <= 5 else "open")),
            "severity": "warning",
            "rule_cite": "TRCP 510.8(d); Tex. Prop. Code § 24.0061",
            "basis": f"If no timely 5-day appeal is perfected, Landlord may request a Writ of Possession on or after {writ_due.isoformat()} (Constable must post 24-hour written warning before execution).",
            "roll_note": writ_roll,
        })

    # 4. 7-Day Statutory Reasonable Repair Presumption (Tex. Prop. Code § 92.056(d))
    if repair_notice_date:
        rep_raw = repair_notice_date + timedelta(days=7)
        rep_due, rep_roll = _roll(rep_raw)
        rep_days = (rep_due - today).days
        out.append({
            "kind": "tx_evict_repair_7day",
            "label": "7-Day Statutory Reasonable Repair Window",
            "trigger_date": repair_notice_date.isoformat(),
            "due_date": rep_due.isoformat(),
            "due_display": rep_due.strftime("%b %d, %Y"),
            "days_left": rep_days,
            "status": "satisfied" if rep_days < 0 else ("today" if rep_days == 0 else "open"),
            "severity": "info",
            "rule_cite": "Tex. Prop. Code § 92.056(d); TRCP 509",
            "basis": f"7 days after written repair notice ({repair_notice_date.isoformat()}) is the rebuttable statutory presumption of a reasonable time to repair conditions affecting health/safety.",
            "roll_note": rep_roll,
        })

    # 5. 30-Day Security Deposit Return Window (Tex. Prop. Code § 92.103)
    if surrender_date:
        dep_raw = surrender_date + timedelta(days=30)
        dep_due, dep_roll = _roll(dep_raw)
        dep_days = (dep_due - today).days
        out.append({
            "kind": "tx_evict_deposit_30day",
            "label": "30-Day Security Deposit Return / Itemization Window",
            "trigger_date": surrender_date.isoformat(),
            "due_date": dep_due.isoformat(),
            "due_display": dep_due.strftime("%b %d, %Y"),
            "days_left": dep_days,
            "status": "overdue" if dep_days < 0 else ("soon" if dep_days <= 7 else "open"),
            "severity": "info",
            "rule_cite": "Tex. Prop. Code §§ 92.103, 92.109",
            "basis": f"Landlord must refund or provide an itemized deduction list within 30 days of surrender + written forwarding address ({surrender_date.isoformat()}).",
            "roll_note": dep_roll,
        })

    return out


def build_eviction_summary(case: Case, *, has_whop_entitlement: bool = False) -> dict[str, Any]:
    m6 = dict(case.m6_state or {})
    meta = dict(m6.get("eviction") or {})
    subtrack = str(meta.get("subtrack") or "landlord_eviction").strip().lower()
    if subtrack not in TX_EVICTION_SUBTRACKS:
        subtrack = "landlord_eviction"
    meta["subtrack"] = subtrack

    clocks_list = compute_eviction_clocks(meta)
    defects = [c for c in clocks_list if c.get("severity") == "defect"]
    return {
        "track": "eviction",
        "subtrack": subtrack,
        "subtrack_info": TX_EVICTION_SUBTRACKS[subtrack],
        "subtracks": list(TX_EVICTION_SUBTRACKS.values()),
        "meta": meta,
        "clocks": clocks_list,
        "has_defect": len(defects) > 0,
        "court_tier": "jp",
        "court_tier_note": "Texas Evictions (Forcible Detainer), Repair & Remedy, and Writ of Reentry MUST be filed in Justice Court (JP) in the precinct where the property is located (Tex. Prop. Code § 24.004; TRCP 510).",
        "portals": EVICTION_PORTAL_LINKS,
        "unlocked": bool(has_whop_entitlement or m6.get("eviction_suite_paid")),
        "non_upl_notice": "Clerical organization & statutory TRCP 510 / Prop. Code deadline tracking only — not legal advice (Tex. Gov't Code § 81.101(c)).",
    }
