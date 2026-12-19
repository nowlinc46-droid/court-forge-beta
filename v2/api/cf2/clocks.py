"""Deterministic Texas deadline math for Station 3 (and later 9, 10, 12, 13, 15).

Never LLM-computed. Weekend/holiday roll reuses the tested legacy calendar
(app.services.case_truth.roll_non_court_day) per TRCP 4 / CPRC 16.072.
"""
from __future__ import annotations

import calendar
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.services.case_truth import roll_non_court_day

try:
    TX_TZ = ZoneInfo("America/Chicago")
except ZoneInfoNotFoundError:  # Windows without tzdata: Central Time fallback (matches legacy behavior)
    TX_TZ = timezone(timedelta(hours=-6))

# 5 plain-English Pass 1 domain buckets (used by the 2-stage LLM router & S03 browse drawer).
DOMAIN_BUCKETS: dict[str, dict] = {
    "contract_money": {
        "id": "contract_money",
        "label": "Contract & Money",
        "summary": "Unpaid debts, broken written or oral agreements, unpaid services, reliance promises.",
    },
    "consumer_fraud": {
        "id": "consumer_fraud",
        "label": "Consumer, Fraud & Business",
        "summary": "Deceptive trade (DTPA), warranties, fraud, fiduciary breach, tortious interference.",
    },
    "property_tenant": {
        "id": "property_tenant",
        "label": "Property & Landlord–Tenant",
        "summary": "Security deposits, physical damage to property or vehicles, wrongful taking (conversion).",
    },
    "injury_tort": {
        "id": "injury_tort",
        "label": "Injury & Personal Harm",
        "summary": "Bodily injury, collisions, slip-and-fall, and ordinary negligence.",
    },
    "reputation": {
        "id": "reputation",
        "label": "Reputation & Speech",
        "summary": "False published statements harming reputation (libel or slander).",
    },
}

# Known Texas TRCP 48 alternative-pleading pairs (flagged side-by-side, never hard-blocked).
ALTERNATIVE_CLAIM_PAIRS: list[dict] = [
    {
        "pair": ("debt_contract", "quantum_meruit"),
        "cite": "Tex. R. Civ. P. 48; Fortune Prod. Co. v. Conoco, Inc., 52 S.W.3d 671, 684 (Tex. 2000)",
        "note": (
            "Alternative theories (TRCP 48): Texas allows pleading Breach of Contract and Quantum Meruit "
            "in the alternative, though recovery is generally limited to one if a valid express contract "
            "covers the same work."
        ),
    },
    {
        "pair": ("debt_contract", "unjust_enrichment"),
        "cite": "Tex. R. Civ. P. 48; Fortune Prod. Co. v. Conoco, Inc., 52 S.W.3d 671, 684 (Tex. 2000)",
        "note": (
            "Alternative theories (TRCP 48): Texas allows pleading Breach of Contract (4-year rule) and "
            "Unjust Enrichment (2-year rule) in the alternative, though you generally cannot recover on "
            "both for the same subject matter."
        ),
    },
    {
        "pair": ("debt_contract", "promissory_estoppel"),
        "cite": "Tex. R. Civ. P. 48; Subaru of Am., Inc. v. David McDavid Nissan, Inc., 84 S.W.3d 212, 226 (Tex. 2002)",
        "note": (
            "Alternative theories (TRCP 48): Promissory Estoppel is typically pleaded in the alternative "
            "when an enforceable express contract may not exist for the promise."
        ),
    },
    {
        "pair": ("fraud", "negligence"),
        "cite": "Tex. R. Civ. P. 48",
        "note": (
            "Alternative theories (TRCP 48): Fraud involves intentional or reckless conduct (4-year rule), "
            "while Negligence involves lack of ordinary care (2-year rule). Texas allows pleading both "
            "in the alternative."
        ),
    },
]

# Plaintiff claim families -> general limitations period + primary-source Texas elements.
# Exceptions such as the discovery rule, fraudulent concealment, and tolling exist.
CLAIM_FAMILIES: dict[str, dict] = {
    "debt_contract": {
        "domain": "contract_money",
        "label": "Unpaid debt / broken contract",
        "years": 4,
        "cite": "Tex. Civ. Prac. & Rem. Code § 16.004, § 16.051",
        "elements_cite": "Pathfinder Oil & Gas, Inc. v. Great W. Drilling, Ltd., 574 S.W.3d 882, 890 (Tex. 2019); Texas PJC 101.2",
        "elements": [
            "Valid contract or agreement",
            "Plaintiff performed or tendered performance",
            "Defendant breached the agreement",
            "Damages caused by the breach",
        ],
    },
    "dtpa": {
        "domain": "consumer_fraud",
        "label": "Deceptive trade practice (DTPA)",
        "years": 2,
        "cite": "Tex. Bus. & Com. Code § 17.565",
        "notice_days": 60,
        "notice_cite": "Tex. Bus. & Com. Code § 17.505",
        "elements_cite": "Tex. Bus. & Com. Code § 17.50(a); Doe v. Boys Clubs of Greater Dallas, Inc., 907 S.W.2d 472, 478 (Tex. 1995)",
        "elements": [
            "Plaintiff is a consumer who sought/acquired goods or services",
            "False, misleading, or deceptive act or breach of warranty",
            "Act was a producing cause of economic or mental-anguish damages",
            "Detrimental reliance (for laundry-list misrepresentations)",
        ],
    },
    "property_damage": {
        "domain": "property_tenant",
        "label": "Property damage",
        "years": 2,
        "cite": "Tex. Civ. Prac. & Rem. Code § 16.003",
        "elements_cite": "Tex. Civ. Prac. & Rem. Code § 16.003(a); Coinmach Corp. v. Aspenwood Apartment Corp., 417 S.W.3d 909 (Tex. 2013)",
        "elements": [
            "Plaintiff owned or had a lawful interest in the property",
            "Defendant's wrongful or negligent act caused physical damage",
            "Proximate causation",
            "Measurable repair cost or loss in market value",
        ],
    },
    "personal_injury": {
        "domain": "injury_tort",
        "label": "Personal injury",
        "years": 2,
        "cite": "Tex. Civ. Prac. & Rem. Code § 16.003",
        "elements_cite": "Tex. Civ. Prac. & Rem. Code § 16.003(a); Kroger Co. v. Elwood, 197 S.W.3d 793, 794 (Tex. 2006)",
        "elements": [
            "Legal duty owed by Defendant to Plaintiff",
            "Breach of that duty",
            "Proximate causation",
            "Bodily injury and resulting damages",
        ],
    },
    "fraud": {
        "domain": "consumer_fraud",
        "label": "Fraud",
        "years": 4,
        "cite": "Tex. Civ. Prac. & Rem. Code § 16.004(a)(4)",
        "elements_cite": "Ernst & Young, L.L.P. v. Pac. Mut. Life Ins. Co., 51 S.W.3d 573, 577 (Tex. 2001); Texas PJC 105.2",
        "elements": [
            "Material misrepresentation (or actionable nondisclosure)",
            "Defendant knew it was false or made it recklessly",
            "Intent that Plaintiff act on the representation",
            "Justifiable reliance causing injury",
        ],
    },
    "deposit": {
        "domain": "property_tenant",
        "label": "Security deposit not returned",
        "years": 4,
        "cite": "Tex. Civ. Prac. & Rem. Code § 16.004; Tex. Prop. Code § 92.109",
        "elements_cite": "Tex. Prop. Code §§ 92.103, 92.107, 92.109",
        "elements": [
            "Residential lease and security deposit paid",
            "Tenant surrendered the premises",
            "Tenant provided written forwarding address",
            "Landlord failed to refund or itemize within 30 days (bad faith for statutory remedies)",
        ],
    },
    "tortious_interference": {
        "domain": "consumer_fraud",
        "label": "Tortious interference with contract",
        "years": 2,
        "cite": "Tex. Civ. Prac. & Rem. Code § 16.003",
        "elements_cite": "Prudential Ins. Co. of Am. v. Fin. Review Servs., Inc., 29 S.W.3d 74, 77 (Tex. 2000); Texas PJC 106.1",
        "elements": [
            "Existing contract subject to interference",
            "Willful and intentional act of interference by third party",
            "Interference proximately caused injury",
            "Actual damage or loss occurred",
        ],
    },
    "conversion": {
        "domain": "property_tenant",
        "label": "Conversion / wrongful taking of property",
        "years": 2,
        "cite": "Tex. Civ. Prac. & Rem. Code § 16.003",
        "elements_cite": "Waisath v. Lack's Stores, Inc., 474 S.W.2d 444, 447 (Tex. 1971); Green Int'l, Inc. v. Solis, 951 S.W.2d 384, 391 (Tex. 1997)",
        "elements": [
            "Plaintiff owned, possessed, or had right to immediate possession of personal property",
            "Defendant unlawfully assumed and exercised dominion/control over it",
            "Plaintiff demanded return (where possession was initially lawful) and Defendant refused",
            "Resulting injury or fair market value loss",
        ],
    },
    "fiduciary_duty": {
        "domain": "consumer_fraud",
        "label": "Breach of fiduciary duty",
        "years": 4,
        "cite": "Tex. Civ. Prac. & Rem. Code § 16.004(a)(5)",
        "elements_cite": "First United Pentecostal Church of Beaumont v. Parker, 514 S.W.3d 214, 220 (Tex. 2017); Texas PJC 104.1",
        "elements": [
            "Fiduciary relationship existed between Plaintiff and Defendant",
            "Defendant breached its fiduciary duty",
            "Breach resulted in injury to Plaintiff or benefit to Defendant",
        ],
    },
    "quantum_meruit": {
        "domain": "contract_money",
        "label": "Quantum meruit (unpaid reasonable value of services)",
        "years": 4,
        "cite": "Tex. Civ. Prac. & Rem. Code § 16.004(a)(3)",
        "elements_cite": "Vortt Exploration Co. v. Chevron U.S.A., Inc., 787 S.W.2d 942, 944 (Tex. 1990); Texas PJC 101.42",
        "elements": [
            "Valuable services were rendered or materials furnished",
            "For the person sought to be charged",
            "Services/materials were accepted, used, and enjoyed by Defendant",
            "Reasonable notice that Plaintiff expected to be paid",
        ],
    },
    "unjust_enrichment": {
        "domain": "contract_money",
        "label": "Unjust enrichment",
        "years": 2,
        "cite": "Tex. Civ. Prac. & Rem. Code § 16.003(a)",
        "elements_cite": "Elledge v. Friberg-Cooper Water Supply Corp., 240 S.W.3d 869, 871 (Tex. 2007); Heldenfels Bros., Inc. v. City of Corpus Christi, 832 S.W.2d 39, 41 (Tex. 1992)",
        "elements": [
            "Defendant obtained a benefit from Plaintiff",
            "Benefit was obtained by fraud, duress, or taking of an undue advantage",
            "Retention of the benefit without payment is unjust",
        ],
    },
    "defamation_tx": {
        "domain": "reputation",
        "label": "Defamation (libel / slander)",
        "years": 1,
        "cite": "Tex. Civ. Prac. & Rem. Code § 16.002(a)",
        "elements_cite": "WFAA-TV, Inc. v. McLemore, 978 S.W.2d 568, 571 (Tex. 1998); Tex. Civ. Prac. & Rem. Code § 73.001",
        "elements": [
            "Publication of a false statement of fact to a third party",
            "Statement was defamatory concerning Plaintiff",
            "Requisite degree of fault (negligence or actual malice)",
            "Damages (unless defamatory per se)",
        ],
    },
    "negligence": {
        "domain": "injury_tort",
        "label": "Negligence",
        "years": 2,
        "cite": "Tex. Civ. Prac. & Rem. Code § 16.003(a)",
        "elements_cite": "Lee Lewis Constr., Inc. v. Harrison, 70 S.W.3d 778, 782 (Tex. 2001); Texas PJC 2.1",
        "elements": [
            "Legal duty owed by Defendant to Plaintiff",
            "Breach of the duty of ordinary care",
            "Proximate cause (cause in fact and foreseeability)",
            "Damages resulting from the breach",
        ],
    },
    "promissory_estoppel": {
        "domain": "contract_money",
        "label": "Promissory estoppel",
        "years": 4,
        "cite": "Tex. Civ. Prac. & Rem. Code § 16.051",
        "elements_cite": "English v. Fischer, 660 S.W.2d 521, 524 (Tex. 1983); Texas PJC 101.41",
        "elements": [
            "A promise made by Defendant",
            "Foreseeability of reliance thereon by the promisor",
            "Substantial reliance by Plaintiff to Plaintiff's detriment",
        ],
    },
}

# Texas statutory pre-suit notice rules (user decides whether each applies; Python computes exact dates).
PRE_SUIT_NOTICES: dict[str, dict] = {
    "dtpa_60": {
        "label": "DTPA 60-Day Pre-Suit Notice",
        "wait_days": 60,
        "mode": "wait_before_filing",
        "cite": "Tex. Bus. & Com. Code § 17.505(a)",
        "basis": "A written DTPA notice letter must be given at least 60 days before filing suit.",
        "date_prompt": "When was the DTPA notice letter sent?",
    },
    "ch38_30": {
        "label": "Chapter 38 Attorney's Fees Demand (30-Day Presentment)",
        "wait_days": 30,
        "mode": "wait_before_filing",
        "cite": "Tex. Civ. Prac. & Rem. Code § 38.002",
        "basis": "To seek attorney's fees on a contract or sworn-account claim, the claim must be presented and remain unpaid for 30 days.",
        "date_prompt": "When was the written demand presented?",
    },
    "insurance_60": {
        "label": "Texas Insurance Code 60-Day Pre-Suit Notice (Ch. 541)",
        "wait_days": 60,
        "mode": "wait_before_filing",
        "cite": "Tex. Ins. Code § 541.154",
        "basis": "Written notice of an unfair-settlement claim under Chapter 541 must be given at least 60 days before filing suit.",
        "date_prompt": "When was the Chapter 541 insurance notice letter sent?",
    },
    "insurance_542a_61": {
        "label": "Texas Insurance Code 61-Day Weather/Property Notice (Ch. 542A)",
        "wait_days": 61,
        "mode": "wait_before_filing",
        "cite": "Tex. Ins. Code § 542A.003",
        "basis": "For hail, windstorm, or other forces-of-nature property insurance claims, written notice must be given not later than the 61st day before filing suit.",
        "date_prompt": "When was the Chapter 542A weather/property notice letter sent?",
    },
    "rcla_60": {
        "label": "Residential Construction (RCLA) 60-Day Notice",
        "wait_days": 60,
        "mode": "wait_before_filing",
        "cite": "Tex. Prop. Code § 27.004",
        "basis": "Before suing a contractor over a residential construction defect, certified written notice must be sent at least 60 days before filing.",
        "date_prompt": "When was the RCLA certified notice sent?",
    },
    "healthcare_60": {
        "label": "Health Care Liability 60-Day Notice",
        "wait_days": 60,
        "mode": "wait_before_filing",
        "cite": "Tex. Civ. Prac. & Rem. Code § 74.051",
        "basis": "Written notice and medical authorization must be sent to each health care provider at least 60 days before filing suit.",
        "date_prompt": "When was the Chapter 74 notice sent?",
    },
    "ttca_180": {
        "label": "Texas Tort Claims Act (Gov't Unit) 6-Month Notice",
        "wait_days": 180,
        "wait_months": 6,
        "mode": "deadline_after_incident",
        "cite": "Tex. Civ. Prac. & Rem. Code § 101.101",
        "basis": "A governmental unit generally must receive notice of a claim not later than six (6) calendar months after the day the incident occurred (some city charters require shorter notice, e.g., 45–90 days).",
        "date_prompt": "When did the incident with the government unit happen?",
    },
    "deposit_30": {
        "label": "Security Deposit 30-Day Landlord Return Window",
        "wait_days": 30,
        "mode": "wait_before_filing",
        "cite": "Tex. Prop. Code § 92.103; § 92.109",
        "basis": "A landlord has 30 days after surrender and receipt of the tenant's written forwarding address to refund or itemize a security deposit.",
        "date_prompt": "When did you give your written forwarding address (and move out)?",
    },
}


def today_tx() -> date:
    return datetime.now(TX_TZ).date()


def add_years(d: date, years: int) -> date:
    try:
        return d.replace(year=d.year + years)
    except ValueError:  # Feb 29 -> Feb 28
        return d.replace(year=d.year + years, day=28)


def add_months(d: date, months: int) -> date:
    """Exact calendar-month addition with end-of-month clamping (e.g., Jan 31 + 6 mo -> Jul 31)."""
    total = (d.month - 1) + months
    y = d.year + (total // 12)
    m = (total % 12) + 1
    last_day = calendar.monthrange(y, m)[1]
    return date(y, m, min(d.day, last_day))


def return_on_file_10_day_ready(return_filed_on: date, today: date | None = None) -> dict[str, Any]:
    """TRCP 107(h): No default judgment in County/District Court unless Return of Service
    has been on file with the clerk for 10 days, exclusive of the day of filing and day of judgment.
    """
    ref = today or today_tx()
    earliest = return_filed_on + timedelta(days=11)
    days_elapsed = max(0, (ref - return_filed_on).days)
    full_days_between = max(0, days_elapsed - 1)
    ready = ref >= earliest
    return {
        "return_filed_on": return_filed_on.isoformat(),
        "earliest_default_date": earliest.isoformat(),
        "earliest_default_display": earliest.strftime("%a, %b %d, %Y"),
        "days_on_file": full_days_between,
        "days_remaining": max(0, (earliest - ref).days),
        "ready": ready,
        "rule_cite": "TRCP 107(h)",
    }


@dataclass
class ClockResult:
    kind: str
    label: str
    trigger_date: date
    due_date: date
    rule_cite: str
    basis: str
    roll_note: str = ""

    def as_dict(self, as_of: date | None = None) -> dict:
        as_of = as_of or today_tx()
        days = (self.due_date - as_of).days
        if days < 0:
            status = "overdue"
        elif days == 0:
            status = "today"
        elif days <= 7:
            status = "soon"
        else:
            status = "open"
        advisory = _texas_state_holiday_advisory(self.due_date)
        combined_note = " · ".join(p for p in (self.roll_note.strip(), advisory) if p)
        return {
            "kind": self.kind,
            "label": self.label,
            "trigger_date": self.trigger_date.isoformat(),
            "due_date": self.due_date.isoformat(),
            "due_display": self.due_date.strftime("%a, %b %d, %Y").replace(" 0", " "),
            "days_left": days,
            "status": status,
            "rule_cite": self.rule_cite,
            "basis": self.basis,
            "roll_note": combined_note,
        }


def _texas_state_holiday_advisory(d: date) -> str:
    """Advisory when a deadline lands on a Texas state holiday whose courthouse closure varies by county (Tex. Gov't Code § 662.003)."""
    fixed = {
        (12, 24): "Christmas Eve",
        (12, 26): "Day After Christmas",
    }
    name = fixed.get((d.month, d.day))
    if not name and d.month == 11 and d.weekday() == 4:
        # Friday after 4th Thursday in November (Day after Thanksgiving)
        first_nov = date(d.year, 11, 1)
        thu_offset = (3 - first_nov.weekday()) % 7
        fourth_thu = first_nov + timedelta(days=thu_offset + 21)
        if d == fourth_thu + timedelta(days=1):
            name = "Day After Thanksgiving"
    if not name:
        return ""
    return (
        f"Texas State Holiday advisory ({name} · Tex. Gov't Code § 662.003): "
        "some county courts close; verify local clerk hours and do not file late."
    )


_EVICTION_TEXT_RE = re.compile(
    r"forcible\s+detainer|forcible\s+entry|eviction\s+(?:petition|suit|case|citation|hearing|trial|lawsuit|defen[cs]e)"
    r"|petition\s+for\s+eviction|filed\s+(?:an\s+|for\s+)?eviction|sued\s+(?:me\s+)?(?:for|to)\s+evict|(?:jp|justice\s+court)\s+eviction",
    re.I,
)


def is_eviction_case(case: Any) -> bool:
    """TRCP 510 applies to JP eviction suits (Tex. Prop. Code § 24.004) — detect via track or confirmed/raw case facts."""
    if (getattr(case, "jurisdiction", None) or "TX").upper() != "TX":
        return False
    if (getattr(case, "track", None) or "").lower() == "eviction":
        return True
    if (getattr(case, "court_tier", None) or "jp").lower() != "jp":
        return False
    m6 = dict(getattr(case, "m6_state", None) or {})
    blob = " ".join(str(x) for x in (m6.get("raw_intake_log"), getattr(case, "court_name", "") or "") if x)
    return bool(_EVICTION_TEXT_RE.search(blob))


def eviction_trial_bound(served_on: date, petition_filed_on: date | None = None) -> ClockResult:
    """Eviction clock: trial is set 10–21 days after the petition is filed (TRCP 510 eff. Jan 1, 2026)."""
    anchor = petition_filed_on or served_on
    due, _, note = roll_non_court_day(anchor + timedelta(days=21))
    if petition_filed_on:
        basis = (
            f"JP eviction trials are set 10 to 21 days after the petition is filed ({petition_filed_on.isoformat()}), "
            "and citation must be served at least 4 days before trial. Check the exact trial date on your citation."
        )
    else:
        basis = (
            "JP eviction trials are set 10 to 21 days after the petition is filed, and citation must be served at least 4 days before trial. "
            "Petition filing date was not logged, so this upper bound uses the service date as a fallback. Check the exact trial date on your citation."
        )
    return ClockResult(
        "answer", "Eviction trial — appear on the trial date printed on your citation (latest possible date)", anchor, due,
        "TRCP 510 (eff. Jan 1, 2026); Tex. Prop. Code § 24.0042",
        basis,
        note.strip(),
    )


def eviction_post_judgment_clocks(judgment_on: date) -> list[ClockResult]:
    appeal_due, _, appeal_note = roll_non_court_day(judgment_on + timedelta(days=5))
    writ_due, _, writ_note = roll_non_court_day(judgment_on + timedelta(days=6))
    return [
        ClockResult(
            "appeal", "Door B · STRICT 5-Day Eviction Appeal to County Court (Trial De Novo)", judgment_on, appeal_due,
            "TRCP 510 (eff. Jan 1, 2026); Tex. Prop. Code § 24.0042",
            "Appeal bond, cash deposit, or Statement of Inability plus a sworn good-faith meritorious defense statement must be filed within 5 days after JP judgment. "
            "ALL residential appeals require paying rent into the court registry (first period due within 5 days; missed payment allows immediate writ without a hearing). No motion for new trial is permitted.",
            appeal_note.strip(),
        ),
        ClockResult(
            "enforcement", "Door C · Earliest Writ of Possession (Day 6)", judgment_on, writ_due,
            "TRCP 510 (eff. Jan 1, 2026); Tex. Prop. Code § 24.0061",
            "A writ of possession may not issue before the 6th day after judgment (or immediately without a hearing if a rent registry payment is missed). Another trained officer may execute if constable backlog exceeds 5 business days.",
            writ_note.strip(),
        ),
    ]


def answer_deadline(court_tier: str, served_on: date, eviction: bool = False, petition_filed_on: date | None = None) -> ClockResult:
    if eviction:
        return eviction_trial_bound(served_on, petition_filed_on=petition_filed_on)
    if court_tier == "jp":
        raw = served_on + timedelta(days=14)
        due, _, note = roll_non_court_day(raw)
        return ClockResult(
            "answer", "Answer due (Justice Court)", served_on, due,
            "TRCP 502.5(d); TRCP 4",
            "14 days after the day you were served. A last day on a weekend or court holiday moves to the next court day.",
            note.strip(),
        )
    expiry = served_on + timedelta(days=20)
    gap = (7 - expiry.weekday()) % 7 or 7  # strictly the Monday NEXT after the 20th day
    raw = expiry + timedelta(days=gap)
    due, _, note = roll_non_court_day(raw)
    return ClockResult(
        "answer", "Answer due by 10:00 a.m. (County / District Court)", served_on, due,
        "TRCP 99(b); TRCP 4",
        "10:00 a.m. on the Monday after 20 days have passed since service.",
        note.strip(),
    )


def limitations_deadline(family: str, incident_on: date) -> ClockResult:
    fam = CLAIM_FAMILIES[family]
    raw = add_years(incident_on, fam["years"])
    due, _, note = roll_non_court_day(raw)
    return ClockResult(
        "limitations", f"Last day to file: {fam['label']}", incident_on, due, fam["cite"] + "; CPRC § 16.072",
        f"General rule: {fam['years']} years from when it happened. Exceptions (discovery rule, tolling) can change this.",
        note.strip(),
    )


def dtpa_notice_clock(notice_on: date) -> ClockResult:
    return notice_deadline("dtpa_60", notice_on)


def notice_deadline(notice_id: str, trigger_on: date) -> ClockResult:
    spec = PRE_SUIT_NOTICES[notice_id]
    if spec.get("wait_months"):
        raw = add_months(trigger_on, int(spec["wait_months"]))
    else:
        raw = trigger_on + timedelta(days=int(spec["wait_days"]))
    due, _, note = roll_non_court_day(raw)
    if spec["mode"] == "deadline_after_incident":
        label = f"Deadline to send {spec['label']}"
    else:
        label = f"Earliest date after {spec['label']}"
    kind = "dtpa_notice" if notice_id == "dtpa_60" else f"notice:{notice_id}"
    return ClockResult(
        kind, label, trigger_on, due, spec["cite"], spec["basis"], note.strip(),
    )


def defendant_limitations_check(default_on: date, family: str = "debt_contract") -> ClockResult:
    """Informational for a Defendant: when the general limitations period for a claim family would have run."""
    fam = CLAIM_FAMILIES.get(family, CLAIM_FAMILIES["debt_contract"])
    years = int(fam["years"])
    raw = add_years(default_on, years)
    due, _, note = roll_non_court_day(raw)
    kind = "limitations_check" if family == "debt_contract" else f"limitations_check:{family}"
    return ClockResult(
        kind, f"Limitations defense check: {fam['label']} ({years} yrs)", default_on, due,
        f"{fam['cite']}; CPRC § 16.072",
        f"If this suit was filed after the general {years}-year period, statute of limitations may be an affirmative defense (TRCP 94) to raise in your answer.",
        note.strip(),
    )


# ---------- M5 Back-Wing Statutory Clocks (Stations 11, 12, 13, 15)
def initial_disclosures_clock(answer_on: date) -> ClockResult:
    due, _, note = roll_non_court_day(answer_on + timedelta(days=30))
    return ClockResult(
        "initial_disclosures", "Required Initial Disclosures due", answer_on, due,
        "TRCP 194.2(a); TRCP 4",
        "30 days after the filing of the first answer in County or District Court.",
        note.strip(),
    )


def discovery_response_clock(received_on: date) -> ClockResult:
    due, _, note = roll_non_court_day(received_on + timedelta(days=30))
    return ClockResult(
        "discovery_response", "Discovery / Admissions response due", received_on, due,
        "TRCP 196.2, 197.2, 198.2; TRCP 4",
        "30 days after service of the request. Unanswered Requests for Admission can be deemed admitted.",
        note.strip(),
    )


def msj_response_clock(filed_on: date) -> ClockResult:
    due, _, note = roll_non_court_day(filed_on + timedelta(days=21))
    return ClockResult(
        "msj_response", "Summary Judgment response due (21 days after filing)", filed_on, due,
        "TRCP 166a (eff. Mar. 1, 2026); TRCP 4",
        "Under amended TRCP 166a (eff. Mar. 1, 2026), written response and opposing evidence are due 21 days after the motion is filed (movant's reply due 7 days after the response).",
        note.strip(),
    )


def jury_demand_clock(court_tier: str, trial_on: date) -> ClockResult:
    days = 14 if court_tier == "jp" else 30
    cite = "TRCP 504.1 (Justice Court)" if court_tier == "jp" else "TRCP 216 (County / District Court)"
    return ClockResult(
        "jury_demand", f"Jury Demand & fee deadline ({days} days before trial)", trial_on, trial_on - timedelta(days=days),
        cite,
        f"Written jury demand and jury fee must be filed at least {days} days before the trial setting.",
    )


def post_judgment_clocks(court_tier: str, judgment_on: date, eviction: bool = False) -> list[ClockResult]:
    if eviction:
        return eviction_post_judgment_clocks(judgment_on)
    is_jp = court_tier == "jp"
    mnt_days = 14 if is_jp else 30
    mnt_due, _, mnt_note = roll_non_court_day(judgment_on + timedelta(days=mnt_days))
    mnt = ClockResult(
        "new_trial", f"Door A · Motion for New Trial ({mnt_days} days)", judgment_on, mnt_due,
        "TRCP 505.3 (JP)" if is_jp else "TRCP 329b (County / District)",
        f"{mnt_days} calendar days after the final judgment is signed.",
        mnt_note.strip(),
    )

    app_days = 21 if is_jp else 30
    app_due, _, app_note = roll_non_court_day(judgment_on + timedelta(days=app_days))
    appeal = ClockResult(
        "appeal",
        "Door B · Appeal to County Court (Trial De Novo)" if is_jp else "Door B · Notice of Appeal (Court of Appeals)",
        judgment_on, app_due,
        "TRCP 506.1 (JP — 21 days)" if is_jp else "TRAP 26.1 (30 days; 90 days if timely MNT)",
        "Brand-new trial in County Court if perfected within 21 days." if is_jp else "30 days after judgment signed (extends to 90 days if a timely Motion for New Trial is filed).",
        app_note.strip(),
    )

    enf_due, _, enf_note = roll_non_court_day(judgment_on + timedelta(days=30))
    enforce = ClockResult(
        "enforcement", "Door C · Earliest Writ of Execution", judgment_on, enf_due,
        "TRCP 627; Tex. Prop. Code § 52.001",
        "Abstract of Judgment may be recorded immediately; Writ of Execution generally issues 30 days after final judgment.",
        enf_note.strip(),
    )
    return [mnt, appeal, enforce]
