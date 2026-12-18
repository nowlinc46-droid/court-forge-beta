"""Texas Housing & Evictions Cartridge Engine (Dedicated Wing — SB 38 / Tex. Prop. Code Ch. 24 & 92; TRCP 510 eff. Jan 1, 2026).

Strictly Non-UPL (Tex. Gov't Code § 81.101(c)):
- Deterministic statutory deadline clocks with Tex. Prop. Code § 24.0042 / TRCP 4 weekend & holiday rollovers.
- Covers BOTH Landlords and Tenants across 5 dedicated sub-tracks:
  1. landlord_eviction — Eviction / Forcible Detainer (Tex. Prop. Code Ch. 24; TRCP 510 eff. Jan 1, 2026)
  2. tenant_defense    — Tenant Eviction Defense & Strict 5-Day Appeal (TRCP 510 eff. Jan 1, 2026; Prop. Code § 92.331)
  3. squatter          — Squatter / Unauthorized Occupant Summary Disposition (SB 38 / TRCP 510 eff. Jan 1, 2026)
  4. repair_remedy     — Tenant Repair & Remedy (Tex. Prop. Code § 92.056; TRCP 509)
  5. lockout_deposit   — Unlawful Lockout (Writ of Reentry § 92.009) & Security Deposit (§§ 92.103–92.109)
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from cf2 import clocks
from cf2.models import Case

SB38_EFFECTIVE_DATE = date(2026, 1, 1)

TX_EVICTION_SUBTRACKS: dict[str, dict[str, str]] = {
    "landlord_eviction": {
        "code": "landlord_eviction",
        "label": "Landlord Eviction (Forcible Detainer)",
        "side": "landlord",
        "cite": "Tex. Prop. Code Ch. 24 (§§ 24.002, 24.0042, 24.005); TRCP 510 (eff. Jan 1, 2026)",
        "summary": "Notice to Pay or Vacate / Vacate (3-day, lease, or 30-day CARES) -> Sworn JP Petition -> Citation (>= 4 days) -> Trial (10–21 days) -> Writ (Day 6).",
    },
    "tenant_defense": {
        "code": "tenant_defense",
        "label": "Tenant Eviction Defense & 5-Day Appeal",
        "side": "tenant",
        "cite": "TRCP 510 (eff. Jan 1, 2026); Tex. Prop. Code §§ 24.004, 24.005, 92.331",
        "summary": "Check Notice & >= 4-day Citation defects, file Eviction Answer (no JP counterclaims), and calendar strict 5-day sworn appeal + residential rent registry.",
    },
    "squatter": {
        "code": "squatter",
        "label": "Squatter / Unauthorized Occupant (Summary Disposition)",
        "side": "landlord",
        "cite": "Tex. Prop. Code Ch. 24 (SB 38); TRCP 510 (eff. Jan 1, 2026)",
        "summary": "Fast-track Sworn Motion for Summary Disposition (4-day occupant response) — ONLY for unauthorized occupants with no lease, subtenancy, family relation, or lawful entry.",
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
    """Compute deterministic Texas SB 38 / TRCP 510 (eff. Jan 1, 2026) / Prop. Code Ch. 24 & 92 clocks."""
    today = clocks.today_tx()
    out: list[dict[str, Any]] = []

    subtrack = str(meta.get("subtrack") or "landlord_eviction").strip().lower()
    ground = str(meta.get("ground") or ("squatter" if subtrack == "squatter" else "nonpayment")).strip().lower()
    covered_property = bool(meta.get("covered_property"))
    raw_notice_days = int(meta.get("notice_days") or 3)
    if raw_notice_days < 1:
        raw_notice_days = 3
    notice_days = max(raw_notice_days, 30) if covered_property else raw_notice_days

    notice_type = str(meta.get("notice_type") or "").strip().lower()  # "pay_or_vacate" | "notice_to_vacate"
    prior_late = meta.get("prior_late")  # True | False | None
    delivery_method = str(meta.get("delivery_method") or "").strip().lower()
    lease_allows_electronic = bool(meta.get("lease_allows_electronic"))
    had_lawful_entry = bool(meta.get("had_lawful_entry"))

    notice_date = _parse_iso(meta.get("notice_to_vacate_date"))
    petition_date = _parse_iso(meta.get("petition_filed_date"))
    citation_served_date = _parse_iso(meta.get("citation_served_date"))
    trial_date = _parse_iso(meta.get("trial_date"))
    judgment_date = _parse_iso(meta.get("judgment_date"))
    repair_notice_date = _parse_iso(meta.get("repair_notice_date"))
    surrender_date = _parse_iso(meta.get("surrender_date"))
    monthly_rent = float(meta.get("monthly_rent") or 0.0)

    # 0. Pre-2026 Filing Notice (SB 38 & rewritten TRCP 510 apply to petitions filed on/after Jan 1, 2026)
    if petition_date and petition_date < SB38_EFFECTIVE_DATE:
        out.append({
            "kind": "tx_evict_pre_2026_notice",
            "label": "Pre-2026 Filing Notice — Prior Eviction Rules Apply",
            "trigger_date": petition_date.isoformat(),
            "due_date": SB38_EFFECTIVE_DATE.isoformat(),
            "due_display": "Filed before Jan 1, 2026",
            "days_left": 0,
            "status": "open",
            "severity": "warning",
            "rule_cite": "SB 38 (89th Leg.); TRCP 510 (eff. Jan 1, 2026)",
            "basis": (
                f"Petition filed {petition_date.isoformat()} is BEFORE Jan 1, 2026. "
                "CourtForge TX tracks the 2026 SB 38 / rewritten TRCP 510 rules for petitions filed on or after Jan 1, 2026; "
                "cases filed earlier are governed by prior Texas eviction rules."
            ),
            "roll_note": "",
        })

    # 0b. Squatter / Unauthorized Occupant Eligibility Guard
    if (subtrack == "squatter" or ground == "squatter") and had_lawful_entry:
        out.append({
            "kind": "tx_evict_squatter_ineligible_defect",
            "label": "SUMMARY DISPOSITION BARRED — Occupant Had Lease / Lawful Entry",
            "trigger_date": (petition_date or today).isoformat(),
            "due_date": (petition_date or today).isoformat(),
            "due_display": "Use Standard Eviction",
            "days_left": 0,
            "status": "overdue",
            "severity": "defect",
            "rule_cite": "Tex. Prop. Code Ch. 24 (SB 38); TRCP 510 (eff. Jan 1, 2026)",
            "basis": (
                "Squatter / Unauthorized Occupant Summary Disposition is NOT available against tenants, subtenants, "
                "family members, or anyone who originally entered lawfully. Switch to the Landlord Eviction track."
            ),
            "roll_note": "",
        })

    # 1. Notice to Pay Rent or Vacate / Notice to Vacate (Tex. Prop. Code §§ 24.0042, 24.005; CARES Act 15 U.S.C. § 9058(c))
    if covered_property and raw_notice_days < 30:
        out.append({
            "kind": "tx_evict_cares_30day_required",
            "label": "CARES Act Covered Property — 30-Day Minimum Notice Required",
            "trigger_date": (notice_date or today).isoformat(),
            "due_date": ((notice_date + timedelta(days=30)) if notice_date else today).isoformat(),
            "due_display": "30-Day Minimum",
            "days_left": 0,
            "status": "overdue" if notice_date else "open",
            "severity": "defect" if notice_date else "warning",
            "rule_cite": "CARES Act § 4024(c) (15 U.S.C. § 9058(c)); Tex. Prop. Code § 24.005",
            "basis": (
                f"Property has a federal subsidy (e.g., Section 8) or federally backed mortgage. "
                f"Federal statute requires at least 30 days' notice to vacate — a {raw_notice_days}-day notice is insufficient."
            ),
            "roll_note": "",
        })

    if ground == "nonpayment" and prior_late is False and notice_type == "notice_to_vacate":
        out.append({
            "kind": "tx_evict_first_time_late_defect",
            "label": "NOTICE DEFECT — First-Time Late Tenant Requires Notice to Pay or Vacate",
            "trigger_date": (notice_date or today).isoformat(),
            "due_date": (notice_date or today).isoformat(),
            "due_display": "Pay-or-Vacate Required",
            "days_left": 0,
            "status": "overdue",
            "severity": "defect",
            "rule_cite": "Tex. Prop. Code § 24.005 (SB 38, eff. Jan 1, 2026)",
            "basis": (
                "For nonpayment of rent against a tenant who has never been late in a prior month, Texas law requires "
                "a Notice to Pay Rent or Vacate (giving an opportunity to pay), not a plain Notice to Vacate."
            ),
            "roll_note": "",
        })

    if delivery_method == "electronic" and not lease_allows_electronic:
        out.append({
            "kind": "tx_evict_electronic_delivery_defect",
            "label": "DELIVERY DEFECT — Electronic Notice Not Authorized in Written Lease",
            "trigger_date": (notice_date or today).isoformat(),
            "due_date": (notice_date or today).isoformat(),
            "due_display": "Invalid Delivery",
            "days_left": 0,
            "status": "overdue",
            "severity": "defect",
            "rule_cite": "Tex. Prop. Code § 24.005 (SB 38, eff. Jan 1, 2026)",
            "basis": (
                "Electronic delivery (email or tenant portal) of an eviction notice is valid ONLY if the written lease "
                "expressly authorizes electronic notice delivery."
            ),
            "roll_note": "",
        })

    if notice_date:
        earliest_file = notice_date + timedelta(days=notice_days)
        due_d, roll_note = _roll(earliest_file)
        days_left = (due_d - today).days
        notice_label = "Notice to Pay or Vacate" if notice_type == "pay_or_vacate" else "Notice to Vacate"
        cares_tag = " (CARES 30-Day)" if covered_property else ""
        out.append({
            "kind": "tx_evict_notice_to_vacate",
            "label": f"{notice_days}-Day {notice_label}{cares_tag} Expiration (Earliest Filing Date)",
            "trigger_date": notice_date.isoformat(),
            "due_date": due_d.isoformat(),
            "due_display": due_d.strftime("%b %d, %Y"),
            "days_left": days_left,
            "status": "satisfied" if days_left < 0 else ("today" if days_left == 0 else ("soon" if days_left <= 3 else "open")),
            "severity": "warning" if days_left >= 0 else "info",
            "rule_cite": "Tex. Prop. Code §§ 24.0042, 24.005" + ("; 15 U.S.C. § 9058(c)" if covered_property else ""),
            "basis": (
                f"Landlord must wait at least {notice_days} days after giving written {notice_label} ({notice_date.isoformat()}), "
                f"excluding the trigger day and rolling weekends/holidays to the next business day (§ 24.0042), BEFORE filing an Eviction Petition."
            ),
            "roll_note": roll_note,
        })

        # Fatal Filing Defect Check: Petition filed BEFORE § 24.0042 rolled notice expiration!
        if petition_date and petition_date < due_d:
            out.append({
                "kind": "tx_evict_premature_filing_defect",
                "label": "FATAL PROCEDURAL DEFECT — Petition Filed Before Notice Expired",
                "trigger_date": petition_date.isoformat(),
                "due_date": due_d.isoformat(),
                "due_display": due_d.strftime("%b %d, %Y"),
                "days_left": 0,
                "status": "overdue",
                "severity": "defect",
                "rule_cite": "Tex. Prop. Code §§ 24.0042, 24.005; TRCP 510 (eff. Jan 1, 2026)",
                "basis": (
                    f"Petition filed {petition_date.isoformat()} is BEFORE the {notice_days}-day {notice_label} expired "
                    f"on {due_d.isoformat()} (after § 24.0042 weekend/holiday rollover). Texas JP courts dismiss premature eviction filings."
                ),
                "roll_note": roll_note,
            })

    # 2. Eviction Trial Window (10 to 21 days from Petition) + Squatter 4-Day Summary Disposition Response
    if petition_date:
        if (subtrack == "squatter" or ground == "squatter") and not had_lawful_entry:
            resp_raw = petition_date + timedelta(days=4)
            resp_due, resp_roll = _roll(resp_raw)
            resp_days = (resp_due - today).days
            out.append({
                "kind": "tx_evict_squatter_4day_response",
                "label": "Squatter Summary Disposition — 4-Day Occupant Response Window",
                "trigger_date": petition_date.isoformat(),
                "due_date": resp_due.isoformat(),
                "due_display": resp_due.strftime("%b %d, %Y"),
                "days_left": resp_days,
                "status": "overdue" if resp_days < 0 else ("today" if resp_days == 0 else ("soon" if resp_days <= 4 else "open")),
                "severity": "urgent" if resp_days >= 0 else "info",
                "rule_cite": "Tex. Prop. Code Ch. 24 (SB 38); TRCP 510 (eff. Jan 1, 2026)",
                "basis": (
                    f"When a Sworn Motion for Summary Disposition is filed with the petition ({petition_date.isoformat()}), "
                    f"an unauthorized occupant has 4 days (rolled to {resp_due.isoformat()} per § 24.0042) to respond before summary disposition."
                ),
                "roll_note": resp_roll,
            })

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
            "rule_cite": "TRCP 510 (eff. Jan 1, 2026); Tex. Prop. Code § 24.0042",
            "basis": (
                f"Eviction trial must be set no earlier than 10 days ({trial_min.isoformat()}) and no later than 21 days ({trial_max.isoformat()}) "
                "after the petition is filed. Citation must be served at least 4 days before trial (another trained officer may serve if constable backlog exceeds 5 business days)."
            ),
            "roll_note": roll_max,
        })

    # 2b. Citation Service >= 4 Days Before Trial Check (TRCP 510, eff. Jan 1, 2026)
    if citation_served_date and trial_date:
        gap_days = (trial_date - citation_served_date).days
        if gap_days < 4:
            out.append({
                "kind": "tx_evict_citation_service_defect",
                "label": f"CITATION SERVICE DEFECT — Served Only {gap_days} Day(s) Before Trial (< 4 Days)",
                "trigger_date": citation_served_date.isoformat(),
                "due_date": trial_date.isoformat(),
                "due_display": f"{gap_days}d before trial",
                "days_left": 0,
                "status": "overdue",
                "severity": "defect",
                "rule_cite": "TRCP 510 (eff. Jan 1, 2026)",
                "basis": (
                    f"Citation was served on {citation_served_date.isoformat()}, only {gap_days} day(s) before the {trial_date.isoformat()} trial. "
                    "TRCP 510 (eff. Jan 1, 2026) requires citation service at least 4 days before trial."
                ),
                "roll_note": "",
            })
        else:
            out.append({
                "kind": "tx_evict_citation_service_ok",
                "label": f"Citation Service Timing Verified ({gap_days} Days Before Trial >= 4 Days)",
                "trigger_date": citation_served_date.isoformat(),
                "due_date": trial_date.isoformat(),
                "due_display": f"{gap_days}d before trial",
                "days_left": (trial_date - today).days,
                "status": "satisfied",
                "severity": "info",
                "rule_cite": "TRCP 510 (eff. Jan 1, 2026)",
                "basis": f"Citation served {citation_served_date.isoformat()} is {gap_days} days before trial ({trial_date.isoformat()}), satisfying the >= 4-day TRCP 510 rule.",
                "roll_note": "",
            })

    # 3. Strict 5-Calendar-Day Eviction Appeal + Universal Residential Rent Registry + Day-6 Writ (TRCP 510 eff. Jan 1, 2026)
    if judgment_date:
        appeal_raw = judgment_date + timedelta(days=5)
        appeal_due, appeal_roll = _roll(appeal_raw)
        appeal_days = (appeal_due - today).days
        rent_amt_str = f" (${monthly_rent:,.2f})" if monthly_rent > 0 else ""
        out.append({
            "kind": "tx_evict_5day_appeal",
            "label": "STRICT 5-DAY Eviction Appeal Deadline (Sworn Good-Faith Defense Required)",
            "trigger_date": judgment_date.isoformat(),
            "due_date": appeal_due.isoformat(),
            "due_display": appeal_due.strftime("%b %d, %Y"),
            "days_left": appeal_days,
            "status": "overdue" if appeal_days < 0 else ("today" if appeal_days == 0 else ("soon" if appeal_days <= 5 else "open")),
            "severity": "urgent",
            "rule_cite": "TRCP 510 (eff. Jan 1, 2026); Tex. Prop. Code § 24.0042",
            "basis": (
                f"Must file Appeal Bond, Cash Deposit, or Statement of Inability AND a sworn affirmation of a good-faith meritorious defense "
                f"(not filed for delay) within 5 days of JP judgment ({judgment_date.isoformat()})."
            ),
            "roll_note": appeal_roll,
        })

        out.append({
            "kind": "tx_evict_rent_registry_5day",
            "label": "ALL Residential Appeals — First Rent Registry Deposit Due (Day 5)",
            "trigger_date": judgment_date.isoformat(),
            "due_date": appeal_due.isoformat(),
            "due_display": appeal_due.strftime("%b %d, %Y"),
            "days_left": appeal_days,
            "status": "overdue" if appeal_days < 0 else ("today" if appeal_days == 0 else ("soon" if appeal_days <= 5 else "open")),
            "severity": "urgent",
            "rule_cite": "TRCP 510 (eff. Jan 1, 2026)",
            "basis": (
                f"Applies to ALL residential eviction appeals (not just nonpayment): deposit 1 rental period{rent_amt_str} into the court registry "
                "within 5 days of filing the appeal, then each rental period as due. Missing a registry payment allows immediate Writ of Possession without a hearing."
            ),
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
            "rule_cite": "TRCP 510 (eff. Jan 1, 2026); Tex. Prop. Code § 24.0061",
            "basis": (
                f"If no timely 5-day appeal is perfected (or immediately without a hearing if a rent registry payment is missed), "
                f"Landlord may request a Writ of Possession on or after {writ_due.isoformat()} (24-hour warning posted; another trained officer may execute if constable backlog exceeds 5 business days)."
            ),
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
    pet_date = _parse_iso(meta.get("petition_filed_date"))
    return {
        "track": "eviction",
        "subtrack": subtrack,
        "subtrack_info": TX_EVICTION_SUBTRACKS[subtrack],
        "subtracks": list(TX_EVICTION_SUBTRACKS.values()),
        "meta": meta,
        "clocks": clocks_list,
        "has_defect": len(defects) > 0,
        "squatter_blocked": bool(subtrack == "squatter" and meta.get("had_lawful_entry")),
        "pre_2026": bool(pet_date and pet_date < SB38_EFFECTIVE_DATE),
        "court_tier": "jp",
        "court_tier_note": (
            "Texas Evictions (Forcible Detainer), Squatter Summary Disposition, Repair & Remedy, and Writ of Reentry "
            "MUST be filed in Justice Court (JP) in the precinct where the property is located (Tex. Prop. Code §§ 24.004, 24.0041; TRCP 510 eff. Jan 1, 2026). "
            "No counterclaims or third-party claims may be joined in JP eviction suits."
        ),
        "portals": EVICTION_PORTAL_LINKS,
        "unlocked": bool(has_whop_entitlement or m6.get("eviction_suite_paid")),
        "non_upl_notice": "Clerical organization & statutory SB 38 / TRCP 510 (eff. Jan 1, 2026) deadline tracking only — not legal advice (Tex. Gov't Code § 81.101(c)).",
    }
