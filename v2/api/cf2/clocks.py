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
            "roll_note": self.roll_note,
        }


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
    return ClockResult(
        "dtpa_notice", "Earliest day to file a DTPA suit", notice_on, notice_on + timedelta(days=60),
        "Tex. Bus. & Com. Code § 17.505(a)",
        "A written notice letter must be given at least 60 days before filing a DTPA suit.",
    )


def defendant_limitations_check(default_on: date) -> ClockResult:
    """Informational for a Defendant sued on a debt: when the general 4-year period would have run."""
    raw = add_years(default_on, 4)
    due, _, note = roll_non_court_day(raw)
    return ClockResult(
        "limitations_check", "Debt limitations date (for your review)", default_on, due,
        "Tex. Civ. Prac. & Rem. Code § 16.004(a)(3)",
        "If a debt suit is filed after the general 4-year period, limitations may be a defense you can raise in your answer.",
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
