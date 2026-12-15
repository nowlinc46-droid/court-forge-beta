"""British Columbia (BC) Jurisdiction Cartridge.

Primary-source verified citations:
- Limitation Act, S.B.C. 2012, c. 13, s. 6 (2-year basic) & s. 21 (15-year ultimate)
- Supreme Court Civil Rules, B.C. Reg. 168/2009:
  - Rule 3-3(3)(a): Response to Civil Claim (21 days Canada / 35 US / 49 elsewhere)
  - Rule 7-1(1): Form 22 List of Documents (35 days after end of pleading period)
  - Rule 7-1(18): Third-party document production (e.g., BCFSA portal records)
  - Rule 7-2(2): Examination for Discovery (7-hour default duration)
  - Rule 8-1(7): Notice of Application (8 business days notice)
- Small Claims Act: Defamation excluded from Small Claims -> Supreme Court of BC required
- Legal Profession Act, S.B.C. 1998, c. 9, s. 15 (Non-UPL clerical organizer boundary)

Honesty Rule (Flag 2):
Every generated BC PDF is explicitly marked DRAFTING WORKSHEET (NOT an official prescribed
BCSC Form) with a direct link to official prescribed forms at gov.bc.ca, and the scanner
rejects worksheet PDFs if uploaded as a prescribed court filing.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from cf2.cartridges.base import JurisdictionCartridge, register_cartridge

BC_OFFICIAL_FORMS_URL = (
    "https://www2.gov.bc.ca/gov/content/justice/courthouse-services/"
    "documents-forms-records/court-forms/sup-civil-forms"
)
BC_LAWS_LIMITATION_URL = "https://www.bclaws.gov.bc.ca/civix/document/id/complete/statreg/12013_01"
BC_LAWS_RULES_URL = "https://www.bclaws.gov.bc.ca/civix/document/id/complete/statreg/168_2009_01"
BC_WORKSHEET_BANNER = (
    "DRAFTING WORKSHEET — NOT AN OFFICIAL PRESCRIBED BCSC FORM · "
    "Transfer into the official prescribed form from gov.bc.ca before filing in CSO."
)


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    d = date(year, month, 1)
    offset = (weekday - d.weekday()) % 7
    return d + timedelta(days=offset + 7 * (n - 1))


def _easter_sunday(year: int) -> date:
    a = year % 19
    b = year // 100
    c = year % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return date(year, month, day)


def bc_statutory_holidays(year: int) -> dict[date, str]:
    """British Columbia statutory holidays (BC Interpretation Act, s. 29)."""
    good_friday = _easter_sunday(year) - timedelta(days=2)
    # Victoria Day: Monday preceding May 25
    may24 = date(year, 5, 24)
    victoria_day = may24 - timedelta(days=may24.weekday())
    return {
        date(year, 1, 1): "New Year's Day",
        _nth_weekday(year, 2, 0, 3): "Family Day (BC)",
        good_friday: "Good Friday",
        victoria_day: "Victoria Day",
        date(year, 7, 1): "Canada Day",
        _nth_weekday(year, 8, 0, 1): "British Columbia Day",
        _nth_weekday(year, 9, 0, 1): "Labour Day",
        date(year, 9, 30): "National Day for Truth and Reconciliation",
        _nth_weekday(year, 10, 0, 2): "Thanksgiving Day (Canada)",
        date(year, 11, 11): "Remembrance Day",
        date(year, 12, 25): "Christmas Day",
        date(year, 12, 26): "Boxing Day",
    }


def roll_bc_non_court_day(d: date) -> tuple[date, str]:
    """Roll weekends & BC statutory holidays to the next business day (BC Interpretation Act, s. 25)."""
    cur = d
    reasons: list[str] = []
    while True:
        if cur.weekday() == 5:
            reasons.append("Saturday")
            cur += timedelta(days=1)
            continue
        if cur.weekday() == 6:
            reasons.append("Sunday")
            cur += timedelta(days=1)
            continue
        hol = bc_statutory_holidays(cur.year).get(cur)
        if hol:
            reasons.append(hol)
            cur += timedelta(days=1)
            continue
        break
    note = f"Rolled past {' / '.join(dict.fromkeys(reasons))} (BC Interpretation Act, s. 25)" if reasons else ""
    return cur, note


def compute_bc_answer_deadline(served_on: date, service_region: str = "canada") -> dict[str, Any]:
    """BC Supreme Court Civil Rules, Rule 3-3(3): 21 days Canada / 35 US / 49 elsewhere."""
    region = (service_region or "canada").strip().lower()
    days = 35 if region in ("us", "usa") else 49 if region == "international" else 21
    raw = served_on + timedelta(days=days)
    due, roll = roll_bc_non_court_day(raw)
    return {
        "kind": "response_to_civil_claim",
        "label": f"Response to Civil Claim Due ({days} Days — Form 2)",
        "trigger_date": served_on,
        "due_date": due,
        "roll_note": roll,
        "rule_cite": "BCSC Civil Rules, Rule 3-3(3)(a)",
        "citation_status": "verified_primary",
        "source_url": BC_LAWS_RULES_URL,
        "basis": f"Served {served_on.isoformat()} + {days} days to file and serve Form 2 Response to Civil Claim.",
    }


def compute_bc_discovery_clocks(pleading_end_on: date, _tier: str = "supreme") -> list[dict[str, Any]]:
    """BC Rule 7-1(1): Form 22 List of Documents due 35 days after end of pleading period."""
    raw = pleading_end_on + timedelta(days=35)
    due, roll = roll_bc_non_court_day(raw)
    return [
        {
            "kind": "bc_list_of_documents",
            "label": "Form 22 List of Documents Due (35 Days)",
            "trigger_date": pleading_end_on,
            "due_date": due,
            "roll_note": roll,
            "rule_cite": "BCSC Civil Rules, Rule 7-1(1)",
            "citation_status": "verified_primary",
            "source_url": BC_LAWS_RULES_URL,
            "basis": (
                f"End of pleading period ({pleading_end_on.isoformat()}) + 35 days to prepare and serve "
                "Form 22 List of Documents (must disclose all material documents before Examination for Discovery)."
            ),
        }
    ]


def compute_bc_appeal_deadline(judgment_on: date, _tier: str = "supreme") -> dict[str, Any]:
    raw = judgment_on + timedelta(days=30)
    due, roll = roll_bc_non_court_day(raw)
    return {
        "kind": "bc_notice_of_appeal",
        "label": "Notice of Appeal Deadline (30 Days — BC Court of Appeal)",
        "trigger_date": judgment_on,
        "due_date": due,
        "roll_note": roll,
        "rule_cite": "BC Court of Appeal Act, s. 14",
        "citation_status": "verified_primary",
        "source_url": "https://www.bclaws.gov.bc.ca/",
        "basis": f"Order/Judgment pronounced {judgment_on.isoformat()} + 30 days to file Notice of Appeal.",
    }


BC_COURT_TIERS: dict[str, dict[str, Any]] = {
    "crt": {
        "label": "Civil Resolution Tribunal (CRT)",
        "cap": "up to $5,000 CAD (excludes defamation)",
        "cite": "Civil Resolution Tribunal Act",
        "citation_status": "verified_primary",
    },
    "small_claims": {
        "label": "Provincial Court of BC — Small Claims",
        "cap": "$5,001 – $35,000 CAD (excludes defamation)",
        "cite": "Small Claims Act, s. 3 (defamation excluded)",
        "citation_status": "verified_primary",
    },
    "supreme": {
        "label": "Supreme Court of British Columbia (BCSC)",
        "cap": "Over $35,000 CAD or Defamation / Injunction",
        "cite": "Supreme Court Civil Rules (B.C. Reg. 168/2009)",
        "citation_status": "verified_primary",
        "source_url": BC_LAWS_RULES_URL,
    },
}


BC_DOMAIN_BUCKETS: dict[str, dict[str, str]] = {
    "reputation": {
        "id": "reputation",
        "label": "Reputation & Regulatory",
        "summary": "Defamation, libel, slander, and false regulatory filings (BCSC exclusive).",
    },
    "contract_employment": {
        "id": "contract_employment",
        "label": "Contract & Employment",
        "summary": "Breach of contract, unpaid debt/commissions, and wrongful dismissal.",
    },
    "fraud_business": {
        "id": "fraud_business",
        "label": "Fraud & Business Torts",
        "summary": "Fraudulent misrepresentation and unlawful interference with economic relations.",
    },
    "property_tenant": {
        "id": "property_tenant",
        "label": "Property Damage",
        "summary": "Physical damage to real or personal property.",
    },
    "injury_tort": {
        "id": "injury_tort",
        "label": "Injury & Negligence",
        "summary": "Personal injury and negligence.",
    },
}


BC_CLAIM_FAMILIES: dict[str, dict[str, Any]] = {
    "defamation": {
        "domain": "reputation",
        "label": "Defamation (Libel / Slander / Regulatory Filing)",
        "years": 2,
        "ultimate_years": 15,
        "required_tier": "supreme",
        "cite": "BC Limitation Act, S.B.C. 2012, c. 13, s. 6 (2 yrs basic) & s. 21 (15 yrs ultimate); Small Claims Act (BCSC required)",
        "elements_cite": "Grant v. Torstar Corp., 2009 SCC 61, para. 28; Small Claims Act, R.S.B.C. 1996, c. 430, s. 3(2)",
        "elements": [
            "Impugned words were defamatory (tended to lower Plaintiff's reputation in the eyes of a reasonable person)",
            "Words in fact referred to Plaintiff",
            "Words were published (communicated) to at least one third party",
        ],
        "citation_status": "verified_primary",
        "source_url": BC_LAWS_LIMITATION_URL,
        "note": "Defamation cannot be heard in BC Small Claims Court and must be filed in the Supreme Court of BC.",
    },
    "debt_contract": {
        "domain": "contract_employment",
        "label": "Breach of Contract / Unpaid Debt",
        "years": 2,
        "ultimate_years": 15,
        "cite": "BC Limitation Act, S.B.C. 2012, c. 13, s. 6 & s. 21",
        "elements_cite": "Sattva Capital Corp. v. Creston Moly Corp., 2014 SCC 53; BC Limitation Act, S.B.C. 2012, c. 13, s. 6",
        "elements": [
            "Valid and enforceable contract existed between the parties",
            "Plaintiff performed or was ready to perform its obligations",
            "Defendant breached a term of the contract",
            "Plaintiff suffered recoverable loss caused by the breach",
        ],
        "citation_status": "verified_primary",
        "source_url": BC_LAWS_LIMITATION_URL,
    },
    "wrongful_dismissal": {
        "domain": "contract_employment",
        "label": "Wrongful Dismissal / Contractor Termination Dispute",
        "years": 2,
        "ultimate_years": 15,
        "cite": "BC Limitation Act, S.B.C. 2012, c. 13, s. 6",
        "elements_cite": "Honda Canada Inc. v. Keays, 2008 SCC 39; Bardal v. Globe & Mail Ltd. (1960), 24 D.L.R. (2d) 140",
        "elements": [
            "Employment or dependent-contractor relationship existed",
            "Defendant terminated the relationship without just cause",
            "Defendant failed to provide reasonable notice or pay in lieu",
            "Resulting lost compensation or damages",
        ],
        "citation_status": "verified_primary",
        "source_url": BC_LAWS_LIMITATION_URL,
    },
    "personal_injury": {
        "domain": "injury_tort",
        "label": "Personal Injury / Negligence",
        "years": 2,
        "ultimate_years": 15,
        "cite": "BC Limitation Act, S.B.C. 2012, c. 13, s. 6",
        "elements_cite": "Mustapha v. Culligan of Canada Ltd., 2008 SCC 27, para. 3",
        "elements": [
            "Defendant owed Plaintiff a duty of care",
            "Defendant's conduct breached the standard of care",
            "Plaintiff sustained injury or damage",
            "Damage was caused in fact and in law (foreseeable) by the breach",
        ],
        "citation_status": "verified_primary",
        "source_url": BC_LAWS_LIMITATION_URL,
    },
    "property_damage": {
        "domain": "property_tenant",
        "label": "Property Damage",
        "years": 2,
        "ultimate_years": 15,
        "cite": "BC Limitation Act, S.B.C. 2012, c. 13, s. 6",
        "elements_cite": "Mustapha v. Culligan of Canada Ltd., 2008 SCC 27; BC Limitation Act, S.B.C. 2012, c. 13, s. 6",
        "elements": [
            "Plaintiff owned or held a lawful interest in the property",
            "Defendant's wrongful or negligent act caused physical damage",
            "Causation in fact and foreseeability",
            "Quantifiable repair cost or diminution in value",
        ],
        "citation_status": "verified_primary",
        "source_url": BC_LAWS_LIMITATION_URL,
    },
    "fraud_misrepresentation": {
        "domain": "fraud_business",
        "label": "Fraud / Misrepresentation",
        "years": 2,
        "ultimate_years": 15,
        "cite": "BC Limitation Act, S.B.C. 2012, c. 13, s. 6 & s. 8 (discoverability)",
        "elements_cite": "Bruno Appliance and Furniture, Inc. v. Hryniak, 2014 SCC 8, para. 21",
        "elements": [
            "False representation made by Defendant",
            "Some level of knowledge of the falsehood (knowing or reckless)",
            "False representation caused Plaintiff to act",
            "Plaintiff's actions resulted in a loss",
        ],
        "citation_status": "verified_primary",
        "source_url": BC_LAWS_LIMITATION_URL,
    },
    "tortious_interference": {
        "domain": "fraud_business",
        "label": "Tortious Interference with Economic Relations",
        "years": 2,
        "ultimate_years": 15,
        "cite": "BC Limitation Act, S.B.C. 2012, c. 13, s. 6",
        "elements_cite": "A.I. Enterprises Ltd. v. Bram Enterprises Ltd., 2014 SCC 12, para. 23",
        "elements": [
            "Defendant used unlawful means against a third party",
            "Intent to cause economic injury to Plaintiff",
            "Plaintiff suffered actual economic loss as a result",
        ],
        "citation_status": "verified_primary",
        "source_url": BC_LAWS_LIMITATION_URL,
    },
}


def _bc_form(
    num: int,
    fid: str,
    category: str,
    station: str,
    title: str,
    form_code: str,
    rule: str,
    party: str,
    sections: list[tuple[str, int]],
    checkboxes: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "num": num,
        "id": fid,
        "category": category,
        "station": station,
        "title": f"{form_code}: {title} (Drafting Worksheet)",
        "form_code": form_code,
        "rule": rule,
        "party": party,
        "heading": f"DRAFTING WORKSHEET — {form_code.upper()}: {title.upper()}",
        "intro": BC_WORKSHEET_BANNER,
        "sections": sections,
        "checkboxes": checkboxes or [],
        "is_official_prescribed": False,
        "official_form_url": BC_OFFICIAL_FORMS_URL,
        "jurisdiction": "BC",
        "cos": False,
        "verification": False,
        "conference": False,
    }


BC_FORMS_LIBRARY: list[dict[str, Any]] = [
    _bc_form(
        1, "bc_01_notice_of_civil_claim", "foundation", "S06",
        "Notice of Civil Claim", "Form 1", "BCSC Civil Rules, Rule 3-1", "Plaintiff",
        [
            ("PART 1: STATEMENT OF FACTS (Numbered, chronological, provable facts only)", 150),
            ("PART 2: RELIEF SOUGHT (General, aggravated, punitive, special damages & costs)", 110),
            ("PART 3: LEGAL BASIS (e.g., Defamation — falsity, publication to BCFSA, damages)", 120),
        ],
        ["Supreme Court of British Columbia", "Defamation (BCSC required)", "Registry Location Verified"],
    ),
    _bc_form(
        2, "bc_02_response_to_civil_claim", "foundation", "S06",
        "Response to Civil Claim", "Form 2", "BCSC Civil Rules, Rule 3-3", "Defendant",
        [
            ("PART 1: RESPONSE TO NOTICE OF CIVIL CLAIM FACTS (Admitted / Denied / Outside Knowledge)", 140),
            ("PART 2: RESPONSE TO RELIEF SOUGHT (Opposed / Consented)", 95),
            ("PART 3: LEGAL BASIS & DEFENCES (e.g., Truth / Justification, Qualified Privilege)", 130),
        ],
        ["Filed within 21 days of service in Canada (Rule 3-3(3)(a))"],
    ),
    _bc_form(
        3, "bc_03_counterclaim", "foundation", "S06",
        "Counterclaim", "Form 3", "BCSC Civil Rules, Rule 3-4", "Defendant",
        [
            ("PART 1: STATEMENT OF FACTS", 140),
            ("PART 2: RELIEF SOUGHT", 95),
            ("PART 3: LEGAL BASIS", 110),
        ],
    ),
    _bc_form(
        4, "bc_04_affidavit_personal_service", "foundation", "S09",
        "Affidavit of Personal Service", "Form 15", "BCSC Civil Rules, Rule 4-6", "Both",
        [
            ("1. DOCUMENT(S) SERVED & PERSON SERVED", 95),
            ("2. DATE, TIME & PHYSICAL LOCATION OF PERSONAL SERVICE", 95),
            ("3. HOW IDENTITY OF PERSON SERVED WAS CONFIRMED", 95),
        ],
    ),
    _bc_form(
        5, "bc_05_requisition_default", "foundation", "S10",
        "Requisition — Default Judgment", "Form 17", "BCSC Civil Rules, Rule 3-8", "Plaintiff",
        [
            ("1. PROOF OF SERVICE & EXPIRY OF 21-DAY RESPONSE PERIOD", 110),
            ("2. RELIEF / ASSESSMENT REQUESTED", 110),
        ],
    ),
    _bc_form(
        6, "bc_06_list_of_documents", "foundation", "S11",
        "List of Documents", "Form 22", "BCSC Civil Rules, Rule 7-1(1)", "Both",
        [
            ("PART 1: DOCUMENTS IN YOUR POSSESSION OR CONTROL (Material facts — disclose BEFORE discovery)", 140),
            ("PART 2: OTHER DOCUMENTS YOU INTEND TO REFER TO AT TRIAL", 100),
            ("PART 3: DOCUMENTS NO LONGER IN POSSESSION / THIRD-PARTY RECORDS (e.g., BCFSA Portal C11)", 110),
            ("PART 4: DOCUMENTS CLAIMED AS PRIVILEGED", 90),
        ],
        ["Due 35 days after end of pleading period (Rule 7-1(1))", "Clean note-free copies prepared"],
    ),
    _bc_form(
        7, "bc_07_appointment_discovery", "foundation", "S11",
        "Appointment to Examine for Discovery", "Form 23", "BCSC Civil Rules, Rule 7-2", "Both",
        [
            ("1. PERSON TO BE EXAMINED & CORPORATE REPRESENTATIVE DESIGNATION", 95),
            ("2. DATE, TIME, LOCATION & COURT REPORTER DETAILS (7-hour default limit, Rule 7-2(2))", 110),
        ],
    ),
    _bc_form(
        8, "bc_08_notice_of_application", "discovery_motions", "S11",
        "Notice of Application (Compel Discovery / Third-Party Records)", "Form 32", "BCSC Civil Rules, Rule 8-1 & Rule 7-1(18)", "Both",
        [
            ("PART 1: ORDER(S) SOUGHT (e.g., Compel answers to objected discovery questions / BCFSA C11 production)", 120),
            ("PART 2: FACTUAL BASIS (Exact Transcript Page:Line citations & open Requests)", 130),
            ("PART 3: LEGAL BASIS (Rule 7-2(18), Rule 7-1(18), relevance to pleaded defamation)", 110),
            ("PART 4: MATERIAL TO BE RELIED ON (Discovery Transcript & Affidavit Form 109)", 90),
        ],
        ["8 business days notice (Rule 8-1(7))", "Consent Order available (e.g., C11)"],
    ),
    _bc_form(
        9, "bc_09_application_response", "discovery_motions", "S11",
        "Application Response", "Form 33", "BCSC Civil Rules, Rule 8-1", "Both",
        [
            ("PART 1: ORDERS CONSENTED TO / OPPOSED", 100),
            ("PART 2: FACTUAL BASIS", 120),
            ("PART 3: LEGAL BASIS", 110),
        ],
    ),
    _bc_form(
        10, "bc_10_affidavit", "foundation", "S11",
        "Affidavit", "Form 109", "BCSC Civil Rules, Rule 22-2", "Both",
        [
            ("1. PERSONAL KNOWLEDGE & EXHIBITS ATTACHED (Marked Exhibit 'A', 'B', ...)", 180),
            ("2. SWORN / AFFIRMED JURAT BLOCK (Commissioner for Taking Affidavits in BC)", 100),
        ],
    ),
    _bc_form(
        11, "bc_11_trial_brief_exhibit_list", "trial_post_judgment", "S14",
        "Trial Brief & Exhibit / Read-In Index", "Form 41", "BCSC Civil Rules, Rule 12-2", "Both",
        [
            ("1. SUMMARY OF ISSUES & CHRONOLOGY", 110),
            ("2. WITNESS LIST & TIME ESTIMATES", 100),
            ("3. DISCOVERY TRANSCRIPT READ-INS (Exact Q# & Page:Line Citations)", 120),
            ("4. MASTER EXHIBIT INDEX (Reconciled Bates Tabs)", 110),
        ],
    ),
    _bc_form(
        12, "bc_12_notice_of_appeal", "trial_post_judgment", "S15",
        "Notice of Appeal", "Form 1 (Court of Appeal)", "BC Court of Appeal Act, s. 14", "Both",
        [
            ("1. ORDER / JUDGMENT APPEALED FROM & DATE PRONOUNCED", 100),
            ("2. GROUNDS OF APPEAL & RELIEF SOUGHT (Due 30 days from pronouncement)", 140),
        ],
    ),
]


BC_REGULATOR_CHECKLISTS: dict[str, list[dict[str, str]]] = {
    "bcfsa_defamation": [
        {
            "id": "bcfsa_portal_submission",
            "label": "Exact BCFSA Web Portal Termination Submission (e.g., Document C11)",
            "rule": "BCSC Rule 7-1(18) (Third-Party Production / Consent Order)",
            "why": "Proves the exact wording & box checked ('terminated with cause') submitted to the regulator.",
        },
        {
            "id": "bcfsa_portal_options",
            "label": "BCFSA Portal Dropdown Options Screenshot (disclosed on Form 22 before discovery)",
            "rule": "BCSC Rule 7-1(1) (Mandatory Pre-Discovery Disclosure)",
            "why": "Shows all available deregistration options (resigned, transferred, inactive, with cause) and must be disclosed on Form 22 to examine a witness on it.",
        },
        {
            "id": "bcfsa_trigger_complaint",
            "label": "Full Un-Cropped Text of Triggering Complaint (e.g., Document B1.1)",
            "rule": "BCSC Rule 7-1(1) & Rule 7-2 Undertakings/Requests",
            "why": "Ensures no missing/cut-off lines in the complaint relied on by the managing broker.",
        },
        {
            "id": "bcfsa_correspondence_timeline",
            "label": "Chronological Email Thread (Complaint -> Licensee Reply -> Termination Notice -> Regulator Letter)",
            "rule": "BCSC Rule 7-1(1)",
            "why": "Establishes what the designated individual knew and wrote before and after reporting 'with cause'.",
        },
        {
            "id": "bcfsa_reinstatement_damages",
            "label": "BCFSA Reinstatement Notice & Delay Damages Proof (lost commissions / brokerage applications)",
            "rule": "BCSC Rule 3-1 & Damages Proof",
            "why": "Connects the regulator's review delay directly to quantifiable financial and reputational impact.",
        },
    ]
}


def register_bc() -> None:
    register_cartridge(
        JurisdictionCartridge(
            code="BC",
            name="British Columbia Civil Courts",
            short_label="BC · British Columbia",
            currency="CAD",
            timezone="America/Vancouver",
            efiling_portal="Court Services Online (CSO)",
            efiling_url="https://justice.gov.bc.ca/cso/",
            official_forms_url=BC_OFFICIAL_FORMS_URL,
            redaction_rule="BCSC Civil Rules, Rule 22-3 / Practice Direction",
            non_upl_cite="BC Legal Profession Act, S.B.C. 1998, c. 9, s. 15",
            court_tiers=BC_COURT_TIERS,
            claim_families=BC_CLAIM_FAMILIES,
            forms_library=BC_FORMS_LIBRARY,
            regulator_checklists=BC_REGULATOR_CHECKLISTS,
            roll_day_fn=roll_bc_non_court_day,
            answer_deadline_fn=compute_bc_answer_deadline,
            discovery_clocks_fn=compute_bc_discovery_clocks,
            appeal_deadline_fn=compute_bc_appeal_deadline,
        )
    )
