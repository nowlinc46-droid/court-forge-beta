"""Texas Municipal / JP Traffic Ticket Resolution Cartridge (track='municipal').

Strictly Non-UPL (Tex. Gov't Code § 81.101(c)):
- FREE ($0) Tier: Deterministic Anti-Trap Warning, Appearance Date countdown,
  factual statutory eligibility check (CCP Ch. 45A, Arts. 45A.301–45A.359), and plain-English
  text-only roadmaps for Deferred Disposition, Driving Safety Course (DSC),
  20-Day Compliance Dismissal, Ability-to-Pay Plan, and Contested Trial.
- $20 One-Time Full Resolution Kit (CF2_MUNICIPAL_PRICE_CENTS=2000): Unlocks
  pre-filled printable motions & affidavits (.zip), 90d/180d completion tracking,
  .ics / email / SMS alerts, and Michael Morton Act (Art. 39.14) discovery.
"""
from __future__ import annotations

import os
from datetime import date, timedelta
from typing import Any

from cf2 import clocks

MUNICIPAL_SUBTRACKS: dict[str, dict[str, str]] = {
    "moving": {
        "id": "moving",
        "label": "Speeding / Moving Violation",
        "desc": "Speeding, stop sign, red light, lane change — protect your driving record & insurance.",
    },
    "paperwork": {
        "id": "paperwork",
        "label": "Expired Reg / DL / Paperwork",
        "desc": "Expired registration, expired DL, or fail to display DL — 20-working-day Compliance Dismissal.",
    },
    "cdl_high_speed": {
        "id": "cdl_high_speed",
        "label": "CDL / 25+ Over / Work Zone",
        "desc": "Commercial license, 25+ mph over limit, 95+ mph, or active work zone — special statutory limits.",
    },
}

DEFAULT_MUNICIPAL_META: dict[str, Any] = {
    "subtrack": "moving",
    "citation_number": "",
    "court_name": "",
    "court_city": "",
    "court_address": "",
    "court_phone": "",
    "court_website": "",
    "violation_desc": "",
    "warnings_desc": "",
    "dl_state": "",
    "dl_class": "",
    "posted_speed": "",
    "alleged_speed": "",
    "fine_amount": "",
    "officer_name": "",
    "citation_date": "",
    "appearance_date": "",
    "appearance_window_days": None,
    "chosen_door": "deferred",  # deferred | dsc | compliance | ability | contest
    "has_cdl": False,
    "over_25_or_95": False,
    "work_zone_workers": False,
    "school_zone": False,
    "dsc_last_12m": False,
    "pending_fields": {},
    "ticket_confirmed": False,
    "due_process_done": False,
}


def municipal_price_cents() -> int:
    if (os.getenv("CF2_MUNICIPAL_FREE_E2E") or "on").strip().lower() in ("on", "1", "true", "yes"):
        return 0
    try:
        return max(0, int(os.getenv("CF2_MUNICIPAL_PRICE_CENTS") or "2000"))
    except ValueError:
        return 2000


WHOP_MUNICIPAL_KIT_URL = "https://whop.com/courtforge-pro-se-courthouse/products/traffic-ticket-full-resolution-kit/"
WHOP_CIVIL_SUITE_URL = "https://whop.com/courtforge-pro-se-courthouse/products/full-civil-courthouse-suite-tx-bc/"


def is_municipal_kit_unlocked(case_m6_state: dict[str, Any] | None, has_whop_entitlement: bool = False) -> bool:
    """Return True when Traffic Ticket Resolution Kit is unlocked (100% Free E2E by default; set CF2_MUNICIPAL_FREE_E2E=off to re-enable paywall)."""
    if (os.getenv("CF2_MUNICIPAL_FREE_E2E") or "on").strip().lower() in ("on", "1", "true", "yes"):
        return True
    mode = (os.getenv("CF2_PAYWALL_MODE") or "off").strip().lower()
    if mode in ("off", "0", "false", "disabled", "beta_earned"):
        return True
    if has_whop_entitlement:
        return True
    st = case_m6_state or {}
    return bool(st.get("municipal_kit_paid") or st.get("binder_paid"))


def _add_working_days(start: date, working_days: int) -> date:
    cur = start
    added = 0
    while added < working_days:
        cur += timedelta(days=1)
        if cur.weekday() < 5:
            added += 1
    return cur


def _parse_iso(raw: str | None) -> date | None:
    if not raw:
        return None
    try:
        return date.fromisoformat(str(raw).strip()[:10])
    except ValueError:
        return None


def evaluate_municipal_summary(
    meta_raw: dict[str, Any] | None,
    case_m6_state: dict[str, Any] | None = None,
    has_whop_entitlement: bool = False,
) -> dict[str, Any]:
    """Build the complete Free Text-Only Roadmap + factual eligibility + $20 kit status."""
    meta = {**DEFAULT_MUNICIPAL_META, **(meta_raw or {})}
    subtrack = str(meta.get("subtrack") or "moving").lower()
    if subtrack not in MUNICIPAL_SUBTRACKS:
        subtrack = "moving"

    has_cdl = bool(meta.get("has_cdl")) or subtrack == "cdl_high_speed"
    over_25 = bool(meta.get("over_25_or_95"))
    work_zone = bool(meta.get("work_zone_workers"))
    dsc_12m = bool(meta.get("dsc_last_12m"))
    facts_confirmed = bool(meta.get("ticket_confirmed"))
    has_citation_fact = bool(
        str(meta.get("violation_desc") or "").strip()
        or str(meta.get("citation_number") or "").strip()
        or str(meta.get("citation_date") or "").strip()
    )
    missing_facts: list[str] = []
    if not facts_confirmed or not has_citation_fact:
        missing_facts.append(
            "Confirm your citation details (citation/offense, CDL status, speed ≥25 over / ≥95 mph, and work-zone status) before confirming statutory eligibility."
        )

    cit_date = _parse_iso(meta.get("citation_date"))
    app_date = _parse_iso(meta.get("appearance_date"))
    if not app_date and cit_date:
        try:
            win_days = int(meta.get("appearance_window_days") or 20)
        except (TypeError, ValueError):
            win_days = 20
        rolled, _, _ = clocks.roll_non_court_day(cit_date + timedelta(days=max(1, win_days)))
        app_date = rolled

    has_date_fact = bool(cit_date or app_date)
    if not has_date_fact and not missing_facts:
        missing_facts.append(
            "Confirm your citation date or appearance date and statutory eligibility details (CDL, speed ≥25 over / ≥95 mph, work zone, prior DSC) before confirming eligibility."
        )

    today = clocks.today_tx()
    days_to_appearance = (app_date - today).days if app_date else None

    # Statutory DSC disqualifiers (Tex. Code Crim. Proc. Ch. 45A, Arts. 45A.351–45A.359, eff. Jan 1, 2025)
    dsc_disqualifiers: list[str] = []
    if missing_facts:
        dsc_disqualifiers.extend(missing_facts)
    if subtrack == "paperwork":
        dsc_disqualifiers.append("Driving Safety Course (CCP Art. 45A.351) applies to moving violations — for expired registration or DL paperwork, use 20-Working-Day Compliance Dismissal instead.")
    if has_cdl:
        dsc_disqualifiers.append("Commercial Driver's License (CDL) holders are statutorily ineligible for DSC (CCP Art. 45A.351(c)).")
    if over_25:
        dsc_disqualifiers.append("Speeding ≥25 mph over the posted limit or ≥95 mph total is ineligible for DSC (CCP Art. 45A.351(b)).")
    if work_zone:
        dsc_disqualifiers.append("Moving violations in a construction/maintenance zone with workers present are ineligible (Transp. Code § 542.404).")
    if dsc_12m:
        dsc_disqualifiers.append("Only one Driving Safety Course dismissal is allowed per 12-month period (CCP Art. 45A.352(b)).")

    deferred_disqualifiers: list[str] = []
    if missing_facts:
        deferred_disqualifiers.extend(missing_facts)
    if has_cdl:
        deferred_disqualifiers.append("CDL holders are generally ineligible for Deferred Disposition on moving violations (CCP Art. 45A.301).")
    if work_zone:
        deferred_disqualifiers.append("Construction zone offenses with workers present are generally ineligible for Deferred Disposition (CCP Art. 45A.301).")

    compliance_disqualifiers: list[str] = []
    if missing_facts:
        compliance_disqualifiers.extend(missing_facts)
    if subtrack != "paperwork":
        compliance_disqualifiers.append("20-Working-Day Compliance Dismissal applies to fixable paperwork defects (expired registration, expired DL, or fail to display DL) — not speeding/moving violations.")

    doors = [
        {
            "id": "deferred",
            "title": "Deferred Disposition — Off Your Driving Record",
            "rule": "Tex. Code Crim. Proc. Arts. 45A.301–45A.307",
            "plea": "Statutory Option: Guilty or No Contest Plea (CCP Art. 45A.302)",
            "eligible": len(deferred_disqualifiers) == 0,
            "needs_confirmation": bool(missing_facts),
            "disqualifiers": deferred_disqualifiers,
            "badge": "STATUTORY DEFERRAL · ART. 45A.302",
            "summary": "Under CCP Art. 45A.302, a court may grant a 90–180 day deferral period. Upon verified compliance with the court's order, the complaint is dismissed under Art. 45A.305.",
            "free_roadmap_steps": [
                "1. Note: Paying a fine online without a deferral order typically enters a guilty plea/conviction (Tex. Code Crim. Proc. Art. 27.14(c)). Requests for Deferred Disposition are submitted to the Municipal/JP Clerk on or before the Appearance Date (CCP Art. 45A.302).",
                "2. Under CCP Art. 45A.302, a Deferred Disposition request is paired with a plea of Guilty or No Contest (Nolo Contendere) and the court's Special Expense Fee.",
                "3. Courts typically set a 90–180 day deferral period with conditions stated in the court's written order (drivers under age 25 are required by Art. 45A.304 to complete a driving safety course).",
                "4. After the deferral period ends, submitting any required compliance affidavit allows the court to enter a dismissal order under Art. 45A.305.",
            ],
            "pdf_ids": ["tx_mun_01_deferred_disposition"],
        },
        {
            "id": "dsc",
            "title": "Driving Safety Course (Defensive Driving)",
            "rule": "Tex. Code Crim. Proc. Arts. 45A.351–45A.359",
            "plea": "Statutory Option: Guilty or No Contest Plea (CCP Art. 45A.352)",
            "eligible": len(dsc_disqualifiers) == 0 and subtrack != "paperwork",
            "needs_confirmation": bool(missing_facts),
            "disqualifiers": dsc_disqualifiers,
            "badge": "STATUTORY COURSE · ART. 45A.351",
            "summary": "Under CCP Arts. 45A.351–45A.359, eligible drivers may request a 90-day period to complete a TDLR-approved 6-hour course and submit a TX DPS Type 3A driving record for statutory dismissal.",
            "free_roadmap_steps": [
                "1. Under CCP Art. 45A.352, a DSC request submitted on or before the Appearance Date includes a Guilty or No Contest plea, Sworn DSC Affidavit, proof of TX liability insurance, TX Driver's License, and statutory court costs.",
                "2. Confirm the court's written approval order before enrolling (local court procedures vary on course start timing).",
                "3. Within the 90-day period set by the court's order (Art. 45A.355), complete a TDLR-approved 6-hour Driving Safety Course and obtain a Certified Type 3A Driving Record from TX DPS.",
                "4. File both the signed course certificate and Type 3A driving record by the court's deadline (Art. 45A.356) for statutory dismissal.",
            ],
            "pdf_ids": ["tx_mun_02_dsc_request_affidavit"],
        },
        {
            "id": "compliance",
            "title": "20-Working-Day Compliance Dismissal",
            "rule": "Transp. Code §§ 502.407, 521.025, 521.026",
            "plea": "Administrative Proof of Remedy ($10–$20 fee)",
            "eligible": len(compliance_disqualifiers) == 0,
            "needs_confirmation": bool(missing_facts),
            "disqualifiers": compliance_disqualifiers,
            "badge": "FIX & DISMISS · $10–$20 FEE",
            "summary": "For expired registration, expired driver's license, or fail to display DL: fix the issue within 20 working days, show proof + pay a $10–$20 clerk fee → dismissed outright.",
            "free_roadmap_steps": [
                "1. Renew your registration (paying any late penalty to the County Tax Assessor) or renew your Driver's License within 20 working days of the citation date.",
                "2. Gather your dated renewal receipt and a clear photo of the new sticker / license.",
                "3. Present proof to the Municipal/JP Clerk ON OR BEFORE your Appearance Date with the statutory $10–$20 administrative dismissal fee.",
                "4. Request a written Dismissal Receipt for your records — zero conviction.",
            ],
            "pdf_ids": ["tx_mun_03_compliance_dismissal"],
        },
        {
            "id": "ability",
            "title": "Payment Plan / Community Service / Indigency",
            "rule": "Tex. Code Crim. Proc. Arts. 45A.251, 45A.254, 45A.257 & Art. 1.053",
            "plea": "Ability-to-Pay Hearing Request",
            "eligible": True,
            "disqualifiers": [],
            "badge": "CUSTOM AFFORDABLE PLAN",
            "summary": "Texas judges MUST evaluate your present ability to pay (Art. 1.053) before issuing a warrant. Request monthly installments, community service credit (Art. 45A.254), or partial/full indigency waiver (Art. 45A.257).",
            "free_roadmap_steps": [
                "1. Appear on or before your Appearance Date and ask the Clerk to schedule an Ability-to-Pay / Indigency docket with the Judge (CCP Art. 45A.251 & Art. 1.053).",
                "2. Bring simple proof of income, benefits, or monthly household expenses (pay stubs, SNAP/SSI letter, rent/utility bills).",
                "3. Ask for a manageable monthly payment plan, Community Service hours (Art. 45A.254), or a partial/full indigency waiver (Art. 45A.257).",
                "4. Get the signed payment/community-service schedule in writing so no warrant issues.",
            ],
            "pdf_ids": ["tx_mun_04_ability_to_pay"],
        },
        {
            "id": "contest",
            "title": "Contest Ticket — Not Guilty Plea & Discovery",
            "rule": "Tex. Code Crim. Proc. Arts. 45A.151, 45A.154 & Art. 39.14",
            "plea": "Statutory Option: Not Guilty Plea (Bench or Jury Trial · Art. 45A.151)",
            "eligible": True,
            "disqualifiers": [],
            "badge": "CONTEST / TRIAL · ART. 39.14",
            "summary": "A Not Guilty plea (CCP Art. 45A.151) preserves the right to a bench or jury trial where the State bears the burden of proof, and enables Michael Morton Act discovery (CCP Art. 39.14).",
            "free_roadmap_steps": [
                "1. Under CCP Arts. 45A.151 / 45A.154, a written Not Guilty plea filed on or before the Appearance Date requests a Bench Trial (Judge) or Jury Trial.",
                "2. Under the Michael Morton Act (CCP Art. 39.14), a written discovery request to the City Prosecutor requests dashcam/bodycam video, officer notes, and radar/lidar calibration logs.",
                "3. Organize any photos, GPS logs, or witness statements before the scheduled Pre-Trial or Trial date.",
                "4. Appear at all scheduled settings (failure to appear can trigger an FTA warrant under Art. 45A.104).",
            ],
            "pdf_ids": ["tx_mun_05_not_guilty_morton"],
        },
    ]

    # Compute deterministic tracking clocks (for $20 kit + Appearance Date alarm)
    clocks_list: list[dict[str, Any]] = []
    if app_date:
        clocks_list.append({
            "id": "appearance_date",
            "label": "Appearance Date (Warrant Shield)",
            "due_date": app_date.isoformat(),
            "days_remaining": days_to_appearance,
            "rule": "CCP Art. 45A.104 / Transp. Code Ch. 706",
            "tier": "free",
        })
    if cit_date:
        comp_due = _add_working_days(cit_date, 20)
        clocks_list.append({
            "id": "compliance_20wd",
            "label": "20-Working-Day Compliance Dismissal Window",
            "due_date": comp_due.isoformat(),
            "days_remaining": (comp_due - today).days,
            "rule": "Transp. Code §§ 502.407 / 521.026",
            "tier": "kit",
        })
    if app_date:
        dsc_due, _, _ = clocks.roll_non_court_day(app_date + timedelta(days=90))
        def_due, _, _ = clocks.roll_non_court_day(app_date + timedelta(days=180))
        clocks_list.append({
            "id": "dsc_90d",
            "label": "Est. 90-Day DSC Certificate + Type 3A Deadline",
            "due_date": dsc_due.isoformat(),
            "days_remaining": (dsc_due - today).days,
            "rule": "CCP Arts. 45A.355–45A.356",
            "tier": "kit",
        })
        clocks_list.append({
            "id": "deferred_180d",
            "label": "Est. Max 180-Day Deferred Probation End",
            "due_date": def_due.isoformat(),
            "days_remaining": (def_due - today).days,
            "rule": "CCP Art. 45A.302",
            "tier": "kit",
        })

    price_cents = municipal_price_cents()
    unlocked = is_municipal_kit_unlocked(case_m6_state, has_whop_entitlement=has_whop_entitlement)
    docs_map = dict((case_m6_state or {}).get("municipal_docs") or {})

    dsc_env = (os.getenv("CF2_PARTNER_DSC_URL") or "").strip()
    ins_env = (os.getenv("CF2_PARTNER_INSURANCE_URL") or "").strip()
    partner_services: list[dict[str, Any]] = [
        {
            "id": "tdlr_dsc",
            "door_ids": ["dsc", "deferred"],
            "icon": "🚗",
            "label": "TDLR-Approved Online Driving Safety Course (6-Hr)",
            "hint": "Required for Art. 45A.351 DSC dismissal; drop your completion certificate back into Vault.",
            "url": dsc_env or "https://www.tdlr.texas.gov/driver/safety/students/taking-a-course.html",
            "badge": "PARTNER" if dsc_env else "OFFICIAL TDLR",
            "is_affiliate": bool(dsc_env),
        },
        {
            "id": "dps_type_3a",
            "door_ids": ["dsc"],
            "icon": "📄",
            "label": "Official TX DPS Type 3A Certified Driving Record",
            "hint": "Required alongside your DSC certificate (order online from Texas.gov DPS within 90 days).",
            "url": (os.getenv("CF2_PARTNER_DPS_3A_URL") or "https://txapps.texas.gov/tolapp/txldrcdr/TXDPSLicenseeManager").strip(),
            "badge": "OFFICIAL DPS",
            "is_affiliate": False,
        },
        {
            "id": "txdmv_registration",
            "door_ids": ["compliance"],
            "icon": "🪪",
            "label": "TxDMV Online Vehicle Registration Renewal",
            "hint": "Renew within 20 working days and drop your receipt for Compliance Dismissal.",
            "url": (os.getenv("CF2_PARTNER_REG_URL") or "https://renew.txdmv.gov/Renew/RegistrationRenewalServlet").strip(),
            "badge": "OFFICIAL TxDMV",
            "is_affiliate": False,
        },
        {
            "id": "texasbar_lris",
            "door_ids": ["contest", "deferred", "dsc"],
            "icon": "⚖️",
            "label": "State Bar of Texas Lawyer Referral (CDL / 25+ Over / Warrants)",
            "hint": "Neutral referral to a licensed Texas traffic attorney when statutory bars apply.",
            "url": (os.getenv("CF2_PARTNER_LAWYER_URL") or "https://www.texasbar.com/AM/Template.cfm?Section=Lawyer_Referral_Service_LRIS_").strip(),
            "badge": "STATE BAR TX",
            "is_affiliate": False,
        },
    ]
    if ins_env:
        partner_services.insert(
            2,
            {
                "id": "auto_insurance_discount",
                "door_ids": ["dsc", "deferred", "compliance"],
                "icon": "🛡️",
                "label": "Compare TX Auto Insurance & 10% DSC Discount",
                "hint": "Optional rate check after completing a Texas Driving Safety Course.",
                "url": ins_env,
                "badge": "PARTNER",
                "is_affiliate": True,
            },
        )

    return {
        "track": "municipal",
        "tagline": "HOME OF THE FREE CITY TICKET RESOLUTION",
        "meta": meta,
        "subtracks": list(MUNICIPAL_SUBTRACKS.values()),
        "anti_trap_warning": (
            "STOP BEFORE PAYING ONLINE: Paying a Texas moving violation online without requesting Deferred Disposition or "
            "Driving Safety Course enters an automatic GUILTY conviction on your TX DPS driving record and can raise auto "
            "insurance for ~3 years. Missing your Appearance Date triggers a Failure to Appear (FTA) warrant + OmniBase DL hold."
        ),
        "appearance_date": app_date.isoformat() if app_date else None,
        "days_to_appearance": days_to_appearance,
        "doors": doors,
        "clocks": clocks_list,
        "partner_services": partner_services,
        "kit_unlocked": unlocked,
        "kit_price_cents": price_cents,
        "kit_price_display": f"${price_cents / 100:.2f}",
        "kit_benefits": [
            "Pre-filled printable Motions & Sworn Affidavits (.zip / .pdf)",
            "Document-gated T08–T10 tracker (Clerk Receipt → Completion Proof → Signed Dismissal Vault)",
            ".ics Phone Calendar, Certified Mail RRR & Remote Online Notary (RON) tools",
            "Michael Morton Act (Art. 39.14) Discovery Request & Proof Vault",
        ],
        "docs": {
            "t08_filing_receipt": docs_map.get("t08_filing_receipt"),
            "t09_completion_proof": docs_map.get("t09_completion_proof"),
            "t10_dismissal_order": docs_map.get("t10_dismissal_order"),
        },
    }
