"""Deterministic Texas deadline math for Station 3 (and later 9, 10, 12, 13, 15).

Never LLM-computed. Weekend/holiday roll reuses the tested legacy calendar
(app.services.case_truth.roll_non_court_day) per TRCP 4 / CPRC 16.072.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.services.case_truth import roll_non_court_day

try:
    TX_TZ = ZoneInfo("America/Chicago")
except ZoneInfoNotFoundError:  # Windows without tzdata: Central Time fallback (matches legacy behavior)
    TX_TZ = timezone(timedelta(hours=-6))

# Plaintiff claim families -> general limitations period (exceptions such as the discovery rule and tolling exist).
CLAIM_FAMILIES: dict[str, dict] = {
    "debt_contract": {"label": "Unpaid debt / broken contract", "years": 4, "cite": "Tex. Civ. Prac. & Rem. Code § 16.004, § 16.051"},
    "dtpa": {"label": "Deceptive trade practice (DTPA)", "years": 2, "cite": "Tex. Bus. & Com. Code § 17.565", "notice_days": 60, "notice_cite": "Tex. Bus. & Com. Code § 17.505"},
    "property_damage": {"label": "Property damage", "years": 2, "cite": "Tex. Civ. Prac. & Rem. Code § 16.003"},
    "personal_injury": {"label": "Personal injury", "years": 2, "cite": "Tex. Civ. Prac. & Rem. Code § 16.003"},
    "fraud": {"label": "Fraud", "years": 4, "cite": "Tex. Civ. Prac. & Rem. Code § 16.004(a)(4)"},
    "deposit": {"label": "Security deposit not returned", "years": 4, "cite": "Tex. Civ. Prac. & Rem. Code § 16.004; Tex. Prop. Code § 92.109"},
    "tortious_interference": {"label": "Tortious interference with contract", "years": 2, "cite": "Tex. Civ. Prac. & Rem. Code § 16.003"},
    "conversion": {"label": "Conversion / wrongful taking of property", "years": 2, "cite": "Tex. Civ. Prac. & Rem. Code § 16.003"},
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
        "label": "Texas Insurance Code 60-Day Pre-Suit Notice",
        "wait_days": 60,
        "mode": "wait_before_filing",
        "cite": "Tex. Ins. Code § 541.154; § 542A.003",
        "basis": "Written notice of an unfair-settlement or weather-claim dispute must be given at least 60 days before filing suit.",
        "date_prompt": "When was the insurance notice letter sent?",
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
        "mode": "deadline_after_incident",
        "cite": "Tex. Civ. Prac. & Rem. Code § 101.101",
        "basis": "A governmental unit generally must receive notice of a claim within 6 months (180 days) after the incident (some city charters are shorter).",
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


def answer_deadline(court_tier: str, served_on: date) -> ClockResult:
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


def msj_response_clock(hearing_on: date) -> ClockResult:
    due = hearing_on - timedelta(days=7)
    return ClockResult(
        "msj_response", "Summary Judgment response due", hearing_on, due,
        "TRCP 166a(c)",
        "Opposing affidavits or written response must be filed and served not later than 7 days before the hearing.",
    )


def jury_demand_clock(court_tier: str, trial_on: date) -> ClockResult:
    days = 14 if court_tier == "jp" else 30
    cite = "TRCP 504.1 (Justice Court)" if court_tier == "jp" else "TRCP 216 (County / District Court)"
    return ClockResult(
        "jury_demand", f"Jury Demand & fee deadline ({days} days before trial)", trial_on, trial_on - timedelta(days=days),
        cite,
        f"Written jury demand and jury fee must be filed at least {days} days before the trial setting.",
    )


def post_judgment_clocks(court_tier: str, judgment_on: date) -> list[ClockResult]:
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
