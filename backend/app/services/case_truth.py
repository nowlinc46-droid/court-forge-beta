"""Single Canonical Case Truth Record & Runtime Consistency Gate.

Guarantees that every room (3D Rotunda, Clerk's Office, Judge's Chambers, Jury Chambers,
Courtroom, Law Library, Evidence & Appeals, The Binder, 2D Workbench) and every export
(.docx, Clickable Bates PDF, E-File Preflight) reads ONE authoritative record:

1. One source for every date & statutory deadline (derived from case.served_date + active cartridge).
2. Explicit calendar date (e.g. 'Mon, Dec 7, 2026' / '2026-12-07') shown beside EVERY computed day count.
3. Calendar-date subtraction `(due_date - as_of_date).days` (never off-by-one second truncation).
4. Automatic milestone-to-deadline parity (filing Answer marks Answer deadline SATISFIED everywhere).
5. One canonical Counts block + 6-point runtime consistency invariant check making
   contradictions like "No conflicts" vs "2 conflicts" structurally impossible.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import hashlib
import json
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel

from app.config import settings
from app.db.models import CaseRecord
from app.schemas import ReadinessOut, RipenessActionOut
from app.services.cartridge_loader import get_rule
from app.services.proceeding_profiles import get_proceeding_profile


JURISDICTION_TIMEZONES: dict[str, tuple[str, int]] = {
    "tx_trcp": ("America/Chicago", -6),
    "ca_ccp": ("America/Los_Angeles", -8),
    "fed_frcp": ("America/Chicago", -6),
    "us_univ": ("America/Chicago", -6),
}


def _local_today_for_jurisdiction(jurisdiction_id: str) -> tuple[date, str]:
    tz_name, fallback_offset = JURISDICTION_TIMEZONES.get(jurisdiction_id, ("America/Chicago", -6))
    try:
        tz = ZoneInfo(tz_name)
        return datetime.now(tz).date(), tz_name
    except ZoneInfoNotFoundError:
        tz = timezone(timedelta(hours=fallback_offset))
        return datetime.now(tz).date(), f"{tz_name} (UTC{fallback_offset:+d})"


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    first = date(year, month, 1)
    delta = (weekday - first.weekday()) % 7
    return first + timedelta(days=delta + (n - 1) * 7)


def _last_weekday(year: int, month: int, weekday: int) -> date:
    nxt = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
    last = nxt - timedelta(days=1)
    delta = (last.weekday() - weekday) % 7
    return last - timedelta(days=delta)


def _observed_fixed(year: int, month: int, day: int) -> date:
    d = date(year, month, day)
    if d.weekday() == 5:  # Saturday -> Friday
        return d - timedelta(days=1)
    if d.weekday() == 6:  # Sunday -> Monday
        return d + timedelta(days=1)
    return d


def us_court_holidays(year: int) -> dict[date, str]:
    """Standard U.S. Federal & State Court Holidays for any calendar year."""
    return {
        _observed_fixed(year, 1, 1): "New Year's Day",
        _nth_weekday(year, 1, 0, 3): "Martin Luther King Jr. Day",
        _nth_weekday(year, 2, 0, 3): "Presidents' Day",
        _last_weekday(year, 5, 0): "Memorial Day",
        _observed_fixed(year, 6, 19): "Juneteenth",
        _observed_fixed(year, 7, 4): "Independence Day",
        _nth_weekday(year, 9, 0, 1): "Labor Day",
        _observed_fixed(year, 11, 11): "Veterans Day",
        _nth_weekday(year, 11, 3, 4): "Thanksgiving Day",
        _observed_fixed(year, 12, 25): "Christmas Day",
    }


def roll_non_court_day(d: date) -> tuple[date, bool, str]:
    """Roll Saturday, Sunday, and U.S. court holidays forward to the next open court day."""
    cur = d
    rolled = False
    reasons: list[str] = []
    holidays_cache: dict[int, dict[date, str]] = {}
    for _ in range(10):
        hols = holidays_cache.setdefault(cur.year, us_court_holidays(cur.year))
        if cur.weekday() in (5, 6):
            rolled = True
            if "weekend" not in reasons:
                reasons.append("weekend")
            cur += timedelta(days=1)
        elif cur in hols:
            rolled = True
            reasons.append(hols[cur])
            cur += timedelta(days=1)
        else:
            break
    note = f" ({'/'.join(reasons)}→next court day)" if rolled else ""
    return cur, rolled, note


class CaseConsistencyError(RuntimeError):
    """Raised if any internal invariant fails across dates, counts, milestones, or citations."""


class CanonicalDeadline(BaseModel):
    id: str
    title: str
    jurisdiction_id: str
    rule_citation: str
    basis_label: str
    served_date_iso: str | None
    due_date_iso: str | None  # YYYY-MM-DD (None only when [NOT SOURCED] or served_date missing)
    due_date_display: str  # e.g. "Mon, Dec 7, 2026" or "[NOT SOURCED]"
    days_remaining: int | None  # Exact calendar-day delta (due_date - as_of_date).days
    adjusted_for_weekend: bool = False
    completed: bool
    is_overdue: bool
    status: Literal["SATISFIED", "OVERDUE", "DUE_SOON", "UPCOMING", "UNVERIFIED"]
    display_label: str  # Always shows calendar date right beside computed day count!


class CanonicalCounts(BaseModel):
    evidence_sealed: int
    timeline_events: int
    conflicts_logged: int
    conflicts_pending: int = 0
    conflicts_summary_line: str
    discovery_accepted: int = 0
    discovery_pending: int = 0
    claim_elements_proven: int
    claim_elements_total: int
    claim_elements_missing: int
    jurors_total: int
    jurors_kept: int
    jurors_struck: int
    jurors_neutral: int
    deadlines_open: int
    deadlines_overdue: int
    deadlines_satisfied: int
    filing_receipts_logged: int
    readiness_score: int
    free_binders_remaining: int


class ConsistencyReport(BaseModel):
    passed: bool
    checks_run: int
    as_of_date_iso: str
    as_of_date_display: str
    truth_hash: str
    invariants: list[str]


class CaseTruthRecord(BaseModel):
    case_id: str
    case_number: str
    jurisdiction_id: str
    proceeding_type: str
    as_of_date_iso: str
    as_of_date_display: str
    served_date_iso: str | None
    served_date_display: str
    judgment_date_iso: str | None = None
    judgment_date_display: str = "[NOT ENTERED]"
    counts: CanonicalCounts
    deadlines: list[CanonicalDeadline]
    primary_deadline: CanonicalDeadline | None
    ripeness_actions: list[RipenessActionOut]
    readiness: ReadinessOut
    consistency: ConsistencyReport


def _fmt_calendar_date(d: date) -> str:
    return d.strftime("%a, %b %d, %Y").replace(" 0", " ")


def _roll_weekend_to_monday(d: date) -> tuple[date, bool]:
    # weekday(): 5=Saturday, 6=Sunday
    if d.weekday() == 5:
        return d + timedelta(days=2), True
    if d.weekday() == 6:
        return d + timedelta(days=1), True
    return d, False


def _build_statutory_deadline(
    *,
    deadline_id: str,
    title: str,
    jurisdiction_id: str,
    rule_citation: str,
    basis_label: str,
    served_d: date | None,
    as_of_d: date,
    offset_days: int | None,
    completed: bool,
) -> CanonicalDeadline:
    if served_d is None or offset_days is None:
        is_unsourced = "[NOT SOURCED" in (rule_citation or "").upper()
        if offset_days is None and not is_unsourced:
            due_disp = "Rule-Triggered (see rule below)"
        elif offset_days is None:
            due_disp = "[NOT SOURCED — verify Court / Agency Notice]"
        else:
            due_disp = "[MISSING: DATE_SERVED]"
        if completed:
            label = "SATISFIED (Recorded on file)"
            status: Literal["SATISFIED", "OVERDUE", "DUE_SOON", "UPCOMING", "UNVERIFIED"] = "SATISFIED"
        else:
            label = due_disp if (offset_days is None and not is_unsourced) else f"Unverified — {due_disp}"
            status = "UNVERIFIED"
        return CanonicalDeadline(
            id=deadline_id,
            title=title,
            jurisdiction_id=jurisdiction_id,
            rule_citation=rule_citation,
            basis_label=basis_label,
            served_date_iso=served_d.isoformat() if served_d else None,
            due_date_iso=None,
            due_date_display=due_disp,
            days_remaining=None,
            adjusted_for_weekend=False,
            completed=completed,
            is_overdue=False,
            status=status,
            display_label=label,
        )

    raw_due = served_d + timedelta(days=offset_days)
    due_d, rolled, roll_note = roll_non_court_day(raw_due)
    due_disp = _fmt_calendar_date(due_d)
    delta = (due_d - as_of_d).days
    weekend_note = roll_note

    if completed:
        status = "SATISFIED"
        is_overdue = False
        label = f"SATISFIED · was due {due_disp}{weekend_note}"
    elif delta < 0:
        status = "OVERDUE"
        is_overdue = True
        abs_d = abs(delta)
        unit = "day" if abs_d == 1 else "days"
        label = f"OVERDUE by {abs_d} {unit} · was due {due_disp}{weekend_note}"
    elif delta == 0:
        status = "DUE_SOON"
        is_overdue = False
        label = f"DUE TODAY · {due_disp} (0 days left){weekend_note}"
    elif delta <= 7:
        status = "DUE_SOON"
        is_overdue = False
        unit = "day" if delta == 1 else "days"
        label = f"Due {due_disp} ({delta} {unit} left){weekend_note}"
    else:
        status = "UPCOMING"
        is_overdue = False
        label = f"Due {due_disp} ({delta} days left){weekend_note}"

    return CanonicalDeadline(
        id=deadline_id,
        title=title,
        jurisdiction_id=jurisdiction_id,
        rule_citation=rule_citation,
        basis_label=basis_label,
        served_date_iso=served_d.isoformat(),
        due_date_iso=due_d.isoformat(),
        due_date_display=due_disp,
        days_remaining=delta,
        adjusted_for_weekend=rolled,
        completed=completed,
        is_overdue=is_overdue,
        status=status,
        display_label=label,
    )


def build_case_truth(
    case: CaseRecord,
    cartridge: dict,
    as_of_date: date | None = None,
) -> CaseTruthRecord:
    """Compute the single canonical CaseTruthRecord and enforce all 7 consistency invariants."""
    if as_of_date is not None:
        as_of_d = as_of_date
    else:
        as_of_d, _tz = _local_today_for_jurisdiction(case.jurisdiction_id)
    as_of_disp = _fmt_calendar_date(as_of_d)

    served_d: date | None = None
    if case.served_date is not None:
        served_d = case.served_date.date() if isinstance(case.served_date, datetime) else case.served_date
    served_disp = _fmt_calendar_date(served_d) if served_d else "[MISSING: DATE_SERVED]"

    judgment_d: date | None = None
    if getattr(case, "judgment_date", None) is not None:
        judgment_d = case.judgment_date.date() if isinstance(case.judgment_date, datetime) else case.judgment_date
    judgment_disp = _fmt_calendar_date(judgment_d) if judgment_d else (
        "[MISSING: JUDGMENT_DATE]" if case.judgment_entered else "[NOT ENTERED]"
    )

    dr = cartridge.get("deadline_rules", {})
    proc = get_proceeding_profile(getattr(case, "proceeding_type", "civil_defense") or "civil_defense")
    ans_rule = get_rule(cartridge, "answer_deadline")
    jury_rule = get_rule(cartridge, "jury_demand")
    fw_rule = get_rule(cartridge, "fee_waiver")
    sj_rule = get_rule(cartridge, "summary_judgment")
    appeal_rule = get_rule(cartridge, "appeal_deadline")

    # Strict Provenance: ONLY Civil Defense & Business Defense (defendant role) compute a defendant Answer clock from Date Served.
    # Plaintiff, Business Plaintiff, Family, Criminal, Administrative, & Universal stay strictly [NOT SOURCED].
    party_role = getattr(case, "party_role", "defendant") or "defendant"
    uses_civil_answer_clock = proc["id"] == "civil_defense" or (
        proc["id"] == "business_litigation" and party_role != "plaintiff"
    )
    is_civil_track = proc["id"] not in ("criminal_defense", "administrative")
    court_lower = (case.court_name or "").lower()
    case_blob_lower = f"{court_lower} {(case.title or '').lower()} {(case.case_number or '').lower()}"
    is_tx_eviction = case.jurisdiction_id == "tx_trcp" and (
        any(k in case_blob_lower for k in ("eviction", "forcible detainer", "trcp 510"))
        or ("justice" in court_lower and (case.case_number or "").upper().startswith("EV"))
    )
    is_ca_small_claims = case.jurisdiction_id == "ca_ccp" and "small claims" in court_lower
    effective_jury_fee_applies = bool(proc["jury_fee_applies"]) and not is_ca_small_claims
    effective_primary_tpl = (
        "original_petition"
        if (proc["id"] == "business_litigation" and party_role == "plaintiff")
        else proc["primary_template"]
    )
    effective_primary_title = (
        "File Commercial Complaint / Petition & Complete Service"
        if (proc["id"] == "business_litigation" and party_role == "plaintiff")
        else proc["primary_action_title"]
    )

    ans_offset = dr.get("answer_days_from_service") if uses_civil_answer_clock else None
    ans_cite = ans_rule["citation"] if uses_civil_answer_clock else "[NOT SOURCED — verify Court / Agency Notice]"
    ans_basis = (
        dr.get("answer_basis_label", ans_rule["text"])
        if uses_civil_answer_clock
        else f"{proc['name']} — verify exact deadline printed on your official Court Order / Summons / Notice"
    )
    # Texas Eviction (TRCP 510) vs District/County (TRCP 99(b)) vs Justice Court (TRCP 502.5)
    if uses_civil_answer_clock and is_tx_eviction:
        ans_offset = None
        ans_cite = "Tex. R. Civ. P. 510.4 (Texas Eviction Citation — Trial Date on Summons)"
        ans_basis = "Texas evictions follow TRCP 510: check the exact trial date printed on your eviction citation (10–21 days after filing) and log it as a Document-Sourced Deadline."
    elif (
        uses_civil_answer_clock
        and case.jurisdiction_id == "tx_trcp"
        and ("district" in court_lower or "county" in court_lower)
        and "justice" not in court_lower
        and "small claims" not in court_lower
    ):
        ans_cite = "Tex. R. Civ. P. 99(b) (District / County Court)"
        ans_basis = "10:00 a.m. on the Monday next after the expiration of 20 days after service (TRCP 99(b))"
        if served_d is not None:
            exp_d = served_d + timedelta(days=20)
            days_until_mon = (7 - exp_d.weekday()) % 7
            if days_until_mon == 0:
                days_until_mon = 7  # Strictly the Monday NEXT after expiration of 20 days
            ans_offset = 20 + days_until_mon
    elif (
        uses_civil_answer_clock
        and case.jurisdiction_id == "tx_trcp"
        and ("justice" in court_lower or "small claims" in court_lower)
    ):
        ans_cite = "Tex. R. Civ. P. 502.5 (Texas Justice Court)"
        ans_basis = "14 calendar days after service (Texas Justice Court TRCP 502.5)"

    jury_offset = dr.get("jury_days_from_service") if effective_jury_fee_applies else None

    # 1. Canonical Statutory Deadlines (derived strictly from ONE served_date + active cartridge + proceeding track)
    answer_dl = _build_statutory_deadline(
        deadline_id="original_answer",
        title=effective_primary_title,
        jurisdiction_id=case.jurisdiction_id,
        rule_citation=ans_cite,
        basis_label=ans_basis,
        served_d=served_d,
        as_of_d=as_of_d,
        offset_days=ans_offset,
        completed=bool(case.answer_filed or case.judgment_entered),
    )
    if case.judgment_entered and not case.answer_filed:
        answer_dl.display_label = "CLOSED · POST-JUDGMENT"
        answer_dl.days_remaining = None
        answer_dl.is_overdue = False

    deadlines: list[CanonicalDeadline] = [answer_dl]
    jury_dl: CanonicalDeadline | None = None
    if effective_jury_fee_applies:
        jury_dl = _build_statutory_deadline(
            deadline_id="jury_demand",
            title="Jury Trial Election / Demand Window",
            jurisdiction_id=case.jurisdiction_id,
            rule_citation=jury_rule["citation"],
            basis_label=dr.get("jury_basis_label", proc["jury_note"]),
            served_d=served_d,
            as_of_d=as_of_d,
            offset_days=jury_offset,
            completed=bool(case.jury_demand_filed or case.judgment_entered),
        )
        if case.judgment_entered and not case.jury_demand_filed:
            jury_dl.display_label = "CLOSED · POST-JUDGMENT"
            jury_dl.days_remaining = None
            jury_dl.is_overdue = False
        deadlines.append(jury_dl)

    # Track-aware Appeal Citation (never leak civil eviction/FRAP 4(a) onto Criminal or Administrative!)
    crim_appeal_map = {
        "tx_trcp": ("Tex. R. App. P. 26.2 (Criminal Appeal)", "30 days after sentence imposed or suspended in open court (90 days if timely motion for new trial — verify with criminal defense counsel)."),
        "fed_frcp": ("Fed. R. App. P. 4(b)(1)(A) (Federal Criminal Appeal)", "14 days after entry of judgment or order in federal criminal cases (verify immediately with defense counsel)."),
        "ca_ccp": ("Cal. R. Ct. 8.308 / 8.853 (California Criminal Appeal)", "60 days felony (CRC 8.308) or 30 days misdemeanor (CRC 8.853) — verify with defense counsel."),
    }
    if proc["id"] == "criminal_defense":
        track_appeal_cite, track_appeal_text = crim_appeal_map.get(
            case.jurisdiction_id,
            ("[NOT SOURCED — verify State Criminal Appeal Rule]", "Criminal appeal deadlines are strictly jurisdictional — verify immediately with criminal defense counsel."),
        )
    elif proc["id"] == "administrative":
        track_appeal_cite = "[NOT SOURCED — verify Agency Order / Statutory Appeal Window]"
        track_appeal_text = "Administrative agency appeal deadlines (e.g., SSA Appeals Council 60d under 20 C.F.R. § 404.968, District Court 60d under 42 U.S.C. § 405(g) / FRAP 4(a)(1)(B)) are printed on your official Notice of Decision."
    else:
        track_appeal_cite = appeal_rule["citation"]
        track_appeal_text = appeal_rule["text"]

    # 3rd Canonical Statutory Deadline: Notice of Appeal when Judgment is Entered (strictly court-tier verified — never overstated!)
    if case.judgment_entered:
        appeal_offset: int | None = None
        appeal_cite = track_appeal_cite
        appeal_basis = (
            dr.get("appeal_basis_label", track_appeal_text)
            if is_civil_track
            else track_appeal_text
        )
        if proc["id"] == "criminal_defense":
            if case.jurisdiction_id == "tx_trcp":
                appeal_offset = 30
                appeal_cite = "Tex. R. App. P. 26.2(a)(1) (Texas Criminal Appeal)"
                appeal_basis = "30 calendar days after sentence imposed or suspended in open court (90d if timely motion for new trial — confirm with counsel)."
            elif case.jurisdiction_id == "fed_frcp":
                appeal_offset = 14
                appeal_cite = "Fed. R. App. P. 4(b)(1)(A) (Federal Criminal Appeal)"
                appeal_basis = "14 calendar days after entry of criminal judgment or order (strict jurisdictional clock — confirm immediately with counsel)."
            elif case.jurisdiction_id == "ca_ccp":
                if any(k in court_lower for k in ("misdemeanor", "infraction")):
                    appeal_offset = 30
                    appeal_cite = "Cal. R. Ct. 8.853 (California Misdemeanor Appeal)"
                    appeal_basis = "30 calendar days after criminal judgment/order in misdemeanor cases (Cal. R. Ct. 8.853)."
                elif "felony" in court_lower:
                    appeal_offset = 60
                    appeal_cite = "Cal. R. Ct. 8.308 (California Felony Appeal)"
                    appeal_basis = "60 calendar days after criminal judgment/order in felony cases (Cal. R. Ct. 8.308)."
                else:
                    appeal_offset = 30
                    appeal_cite = "Cal. R. Ct. 8.853 (30d Misdemeanor) / 8.308 (60d Felony)"
                    appeal_basis = "Conservative 30-day misdemeanor deadline shown (60 days if felony under Cal. R. Ct. 8.308 — specify Misdemeanor vs. Felony in Judge's Chambers)."
            track_appeal_cite = appeal_cite
            track_appeal_text = appeal_basis
        elif is_civil_track:
            if case.jurisdiction_id == "tx_trcp":
                if is_tx_eviction:
                    appeal_offset = 5
                    appeal_cite = "Tex. R. Civ. P. 510.9 (Texas Eviction Appeal — 5 Days!)"
                    appeal_basis = "URGENT: 5 calendar days after eviction judgment is signed in Texas Justice Court (TRCP 510.9 — includes appeal bond / Statement of Inability + rent deposit check)."
                elif "justice" in court_lower:
                    appeal_offset = 21
                    appeal_cite = "Tex. R. Civ. P. 506.1 (Justice Court; 5 days if eviction under TRCP 510.9)"
                    appeal_basis = "21 calendar days after judgment in Texas Justice Court (TRCP 506.1; NOTE: only 5 days if eviction under TRCP 510.9)"
                elif "district" in court_lower or "county" in court_lower:
                    appeal_offset = 30
                    appeal_cite = "Tex. R. App. P. 26.1 (District / County Court)"
                    appeal_basis = "30 calendar days after judgment in Texas District/County Court (TRAP 26.1; 90 days if timely post-judgment motion filed)"
                else:
                    appeal_offset = None
                    appeal_cite = "Tex. R. Civ. P. 506.1 (21d Justice / 5d Eviction) or Tex. R. App. P. 26.1 (30d District/County)"
                    appeal_basis = "Pick your Texas Court Tier in Judge's Chambers — Eviction is 5 days, Justice Court is 21 days, District/County is 30 days."
            elif case.jurisdiction_id == "ca_ccp":
                # IMPORTANT: Check 'small claims' and 'unlimited' BEFORE 'limited' because 'limited' is a substring of 'unlimited'!
                if is_ca_small_claims:
                    appeal_offset = 30
                    appeal_cite = "Cal. Civ. Proc. Code § 116.750 & § 116.710 (California Small Claims)"
                    appeal_basis = "30 calendar days after Clerk mails Notice of Entry of Judgment (Defendant only — under CCP § 116.710 a Small Claims plaintiff cannot appeal their own claim)."
                elif "unlimited" in court_lower or proc["id"] == "family":
                    appeal_offset = 60
                    appeal_cite = "Cal. R. Ct. 8.104 (Unlimited Civil / Family)"
                    appeal_basis = "60 calendar days after Notice of Entry of Judgment (CRC 8.104; 180 days if no notice of entry)"
                elif "limited" in court_lower:
                    appeal_offset = 30
                    appeal_cite = "Cal. R. Ct. 8.822 (Limited Civil)"
                    appeal_basis = "30 calendar days after Notice of Entry of Judgment (Limited Civil CRC 8.822; 90 days if no notice of entry)"
                else:
                    appeal_offset = None
                    appeal_cite = "Cal. R. Ct. 8.822 (30d Limited) or Cal. R. Ct. 8.104 (60d Unlimited)"
                    appeal_basis = "Pick Limited Civil vs. Unlimited Civil in Judge's Chambers — Limited Civil is 30 days, Unlimited Civil is 60 days from Notice of Entry."
            else:
                appeal_offset = dr.get("appeal_days_from_judgment")
                if is_civil_track and case.jurisdiction_id == "fed_frcp":
                    appeal_cite = "Fed. R. App. P. 4(a)(1)(A)"
            # Keep ripeness action citation synchronized with exact tier-resolved appeal citation!
            track_appeal_cite = appeal_cite
            track_appeal_text = appeal_basis

        appeal_dl = _build_statutory_deadline(
            deadline_id="notice_of_appeal",
            title="File Notice of Appeal",
            jurisdiction_id=case.jurisdiction_id,
            rule_citation=appeal_cite,
            basis_label=appeal_basis,
            served_d=judgment_d,
            as_of_d=as_of_d,
            offset_days=appeal_offset,
            completed=False,
        )
        if judgment_d is None and appeal_offset is not None:
            appeal_dl.due_date_display = "[MISSING: JUDGMENT_DATE]"
            appeal_dl.display_label = "Unverified — [MISSING: JUDGMENT_DATE]"
        deadlines.append(appeal_dl)

    # 4. Document-Sourced Custom Deadlines (dates printed on uploaded Agency Notices / Court Orders -> [SOURCE: EX-###])
    for custom_dl in (getattr(case, "deadlines", []) or []):
        due_d = custom_dl.due_at.date() if isinstance(custom_dl.due_at, datetime) else custom_dl.due_at
        due_disp = _fmt_calendar_date(due_d)
        delta = (due_d - as_of_d).days
        src_ref = (getattr(custom_dl, "source_bates", "") or "").strip()
        cite = custom_dl.rule_citation or (f"[SOURCE: {src_ref}]" if src_ref else "[USER-ENTERED COURT ORDER DATE]")
        if custom_dl.completed:
            c_status: Literal["SATISFIED", "OVERDUE", "DUE_SOON", "UPCOMING", "UNVERIFIED"] = "SATISFIED"
            c_over = False
            c_lbl = f"SATISFIED · was due {due_disp}"
        elif delta < 0:
            c_status = "OVERDUE"
            c_over = True
            abs_d = abs(delta)
            c_lbl = f"OVERDUE by {abs_d} {'day' if abs_d == 1 else 'days'} · was due {due_disp}"
        elif delta == 0:
            c_status = "DUE_SOON"
            c_over = False
            c_lbl = f"DUE TODAY · {due_disp} (0 days left)"
        elif delta <= 7:
            c_status = "DUE_SOON"
            c_over = False
            c_lbl = f"Due {due_disp} ({delta} {'day' if delta == 1 else 'days'} left)"
        else:
            c_status = "UPCOMING"
            c_over = False
            c_lbl = f"Due {due_disp} ({delta} days left)"
        basis_txt = (
            "Document-Sourced Notice Date"
            if (src_ref and src_ref in cite)
            else (f"Document-Sourced Notice Date ({src_ref})" if src_ref else "User-Entered Court / Agency Date")
        )
        deadlines.append(
            CanonicalDeadline(
                id=f"custom:{custom_dl.id}",
                title=custom_dl.title,
                jurisdiction_id=case.jurisdiction_id,
                rule_citation=cite,
                basis_label=basis_txt,
                served_date_iso=None,
                due_date_iso=due_d.isoformat(),
                due_date_display=due_disp,
                days_remaining=delta,
                adjusted_for_weekend=False,
                completed=bool(custom_dl.completed),
                is_overdue=c_over,
                status=c_status,
                display_label=c_lbl,
            )
        )

    # 5. Mechanical Discovery Response Clocks (strictly from user's Date Served + active cartridge discovery_response_days)
    disc_days = dr.get("discovery_response_days")
    disc_cite = dr.get("discovery_response_citation", "[NOT SOURCED]")
    for di in (getattr(case, "discovery_items", []) or []):
        if di.status not in ("accepted", "received"):
            continue
        served_str = (getattr(di, "served_date_iso", "") or "").strip()
        if not served_str:
            continue
        try:
            d_served = date.fromisoformat(served_str)
        except ValueError:
            continue
        deadlines.append(
            _build_statutory_deadline(
                deadline_id=f"discovery:{di.id}",
                title=f"Discovery Response Due: {di.item_title}",
                jurisdiction_id=case.jurisdiction_id,
                rule_citation=disc_cite if is_civil_track else "[NOT SOURCED — verify Criminal/Agency Discovery Rule]",
                basis_label=f"Served {served_str} ({di.source_bates or 'Vault'})",
                served_d=d_served,
                as_of_d=as_of_d,
                offset_days=disc_days if is_civil_track else None,
                completed=(di.status == "received"),
            )
        )

    # Sort deadlines chronologically: open DATED deadlines first (most urgent first),
    # then open undated in logical procedural priority (Answer/Primary -> Appeal -> Jury -> others), then SATISFIED
    _UNDATED_PRIORITY = {"original_answer": 0, "notice_of_appeal": 1, "jury_demand": 2}

    def _dl_sort_key(d: CanonicalDeadline) -> tuple[int, str, int, str]:
        if d.completed:
            return (2, d.due_date_iso or "9999-99-99", _UNDATED_PRIORITY.get(d.id, 9), d.id)
        if d.due_date_iso:
            return (0, d.due_date_iso, _UNDATED_PRIORITY.get(d.id, 9), d.id)
        return (1, "9999-99-99", _UNDATED_PRIORITY.get(d.id, 9), d.id)

    deadlines.sort(key=_dl_sort_key)

    # Pick the single authoritative next open deadline (always prefers most urgent open DATED deadline over undated rows!)
    open_deadlines = [d for d in deadlines if not d.completed]
    primary_deadline = open_deadlines[0] if open_deadlines else None

    # 2. Canonical Ripeness Gate (strictly track-gated, post-judgment locked, & provenance-backed!)
    has_case_basis = (served_d is not None) or (len(case.evidence_items) > 0)
    disc_rule = get_rule(cartridge, "discovery")
    crim_disc_rules = {
        "tx_trcp": ("Tex. Code Crim. Proc. Art. 39.14 & Brady v. Maryland", "Prosecution must disclose police reports, recordings, and exculpatory evidence under the Michael Morton Act & Brady."),
        "fed_frcp": ("Fed. R. Crim. P. 16 & Brady v. Maryland", "Federal prosecutors must disclose required defense records and any exculpatory/impeachment evidence."),
        "ca_ccp": ("Cal. Penal Code § 1054.1 & Brady v. Maryland", "Prosecution must disclose witness statements, reports, and exculpatory evidence."),
    }
    if proc["id"] == "criminal_defense":
        disc_cite_full = " — ".join(crim_disc_rules.get(case.jurisdiction_id, ("Brady v. Maryland ([NOT SOURCED FOR THIS STATE])", "Verify state criminal discovery statute.")))
    elif proc["id"] == "administrative":
        disc_cite_full = "[NOT SOURCED — verify Agency Hearing Rules] — Administrative record exchange is governed by your agency's procedural notice."
    elif is_ca_small_claims:
        disc_cite_full = "Cal. Civ. Proc. Code § 116.310(b) — Formal pretrial discovery is NOT permitted in California Small Claims Court."
    else:
        disc_cite_full = f"{disc_rule['citation']} — {disc_rule['text']}"

    primary_rule_cite = (
        disc_cite_full
        if proc["id"] == "criminal_defense"
        else f"{answer_dl.rule_citation} — {answer_dl.basis_label}"
    )

    ripeness_actions: list[RipenessActionOut] = []
    if case.judgment_entered:
        ripeness_actions.append(
            RipenessActionOut(
                id="original_answer",
                title=f"{effective_primary_title} (Closed · Post-Judgment)",
                status="BLOCKED",
                reason="CLOSED · POST-JUDGMENT — Final judgment has been entered. Pre-trial pleadings are closed; proceed to Appeals or Post-Judgment remedies.",
                rule_citation=answer_dl.rule_citation,
                draft_template=None,
            )
        )
    elif not case.answer_filed:
        primary_status: Literal["REQUIRED", "ONLY OPTION", "AVAILABLE", "BLOCKED", "UNRESOLVED"] = (
            "REQUIRED" if has_case_basis else "UNRESOLVED"
        )
        ripeness_actions.append(
            RipenessActionOut(
                id="original_answer",
                title=effective_primary_title,
                status=primary_status,
                reason=(
                    f"{answer_dl.display_label}. Primary opening step for {proc['name']} — verify exact date against your official court papers."
                    if has_case_basis
                    else f"{answer_dl.display_label}. Upload your court notice/citation or enter your key date so CourtForge can verify what applies."
                ),
                rule_citation=primary_rule_cite,
                draft_template=effective_primary_tpl,
            )
        )
    else:
        ripeness_actions.append(
            RipenessActionOut(
                id="original_answer",
                title=f"{proc['milestone_primary_label']} ({proc['short']})",
                status="AVAILABLE",
                reason=f"{answer_dl.display_label}. You may prepare an amended or supplemental filing if new facts emerge.",
                rule_citation=primary_rule_cite,
                draft_template=effective_primary_tpl,
            )
        )

    if case.judgment_entered:
        ripeness_actions.append(
            RipenessActionOut(
                id="discovery_window",
                title=f"{proc['milestone_discovery_label']} (Closed · Post-Judgment)",
                status="BLOCKED",
                reason="CLOSED · POST-JUDGMENT — Pre-trial discovery is closed once final judgment is entered.",
                rule_citation=disc_cite_full,
                draft_template=None,
            )
        )
    elif is_ca_small_claims:
        ripeness_actions.append(
            RipenessActionOut(
                id="discovery_window",
                title="California Small Claims (No Formal Discovery)",
                status="BLOCKED",
                reason="Formal pretrial discovery is barred in California Small Claims Court (Cal. Civ. Proc. Code § 116.310(b)). Bring organized exhibits directly to your hearing.",
                rule_citation=disc_cite_full,
                draft_template=None,
            )
        )
    elif not case.discovery_open:
        ripeness_actions.append(
            RipenessActionOut(
                id="discovery_window",
                title=proc["milestone_discovery_label"],
                status="BLOCKED",
                reason=(
                    f"Gated until opening filing/conference prerequisite is satisfied ({proc['milestone_primary_label']}). "
                    "You may still organize proposals in Discovery & Conflicts, then mark Discovery Open once eligible."
                ),
                rule_citation=disc_cite_full,
                draft_template=None,
            )
        )
    else:
        ripeness_actions.append(
            RipenessActionOut(
                id="discovery_window",
                title=proc["milestone_discovery_label"],
                status="AVAILABLE",
                reason="Discovery window is open. Track Date Served and statutory response clocks inside Discovery & Conflicts.",
                rule_citation=disc_cite_full,
                draft_template=None,
            )
        )

    crim_fw_map = {
        "tx_trcp": ("Tex. Code Crim. Proc. Art. 26.04 & 1.051", "Indigent criminal defendants have a right to court-appointed counsel and fee waivers."),
        "fed_frcp": ("18 U.S.C. § 3006A (Criminal Justice Act) & 28 U.S.C. § 1915", "Indigent federal defendants may request court-appointed CJA counsel and IFP appellate cost waivers."),
        "ca_ccp": ("Cal. Penal Code § 987 & Cal. Gov. Code § 68630", "Indigent criminal defendants may request a public defender / appointed counsel."),
    }
    if proc["id"] == "criminal_defense":
        fw_cite_full = " — ".join(crim_fw_map.get(case.jurisdiction_id, ("U.S. Const. Amend. VI (Right to Counsel)", "Request court-appointed counsel if indigent.")))
    else:
        fw_cite_full = f"{fw_rule['citation']} — {fw_rule['text']}"

    ripeness_actions.append(
        RipenessActionOut(
            id="fee_waiver",
            title=(
                "Indigent Defense / Fee Waiver Request"
                if proc["id"] == "criminal_defense"
                else "Fee Waiver / Statement of Inability to Pay"
            ),
            status="AVAILABLE",
            reason=(
                "Available if court costs or appellate record fees cause financial hardship (or to request court-appointed counsel in criminal cases)."
                if not case.fee_waiver_filed
                else "Fee waiver recorded on file. Keep your file-stamped copy in Tab 1."
            ),
            rule_citation=fw_cite_full,
            draft_template="fee_waiver",
        )
    )

    # Civil Jury Fee Demand ONLY applies to civil/business/family tracks (NEVER Criminal, Administrative, or CA Small Claims!)
    if effective_jury_fee_applies and jury_dl is not None:
        if case.judgment_entered:
            ripeness_actions.append(
                RipenessActionOut(
                    id="jury_demand",
                    title="Written Jury Demand & Fee (Closed · Post-Judgment)",
                    status="BLOCKED",
                    reason="CLOSED · POST-JUDGMENT — Trial has concluded and judgment is entered.",
                    rule_citation=f"{jury_rule['citation']} — {jury_rule['text']}",
                    draft_template=None,
                )
            )
        else:
            ripeness_actions.append(
                RipenessActionOut(
                    id="jury_demand",
                    title="Written Jury Demand & Fee / Waiver",
                    status="AVAILABLE",
                    reason=(
                        f"{jury_dl.display_label}. Civil cases default to bench trial unless a timely written Jury Demand is filed."
                        if not case.jury_demand_filed
                        else f"{jury_dl.display_label}. Jury Chambers 6-seat Voir Dire tracker is unlocked."
                    ),
                    rule_citation=f"{jury_rule['citation']} — {jury_rule['text']}",
                    draft_template="jury_demand",
                )
            )

    # Civil Summary Judgment ONLY applies to non-Small-Claims civil/business/family tracks (NEVER Criminal or Administrative!)
    if is_civil_track and not is_ca_small_claims:
        if case.judgment_entered:
            ripeness_actions.append(
                RipenessActionOut(
                    id="summary_judgment",
                    title="Motion for Summary Judgment (Closed · Post-Judgment)",
                    status="BLOCKED",
                    reason="CLOSED · POST-JUDGMENT — Final judgment has already been entered.",
                    rule_citation=f"{sj_rule['citation']} — {sj_rule['text']}",
                    draft_template=None,
                )
            )
        elif not case.answer_filed or not case.discovery_open:
            ripeness_actions.append(
                RipenessActionOut(
                    id="summary_judgment",
                    title="Motion for Summary Judgment",
                    status="BLOCKED",
                    reason=f"Blocked until {proc['milestone_primary_label']} AND {proc['milestone_discovery_label']} are complete. Prevents premature defective motions.",
                    rule_citation=f"{sj_rule['citation']} — {sj_rule['text']}",
                    draft_template=None,
                )
            )
        else:
            ripeness_actions.append(
                RipenessActionOut(
                    id="summary_judgment",
                    title="Motion for Summary Judgment",
                    status="AVAILABLE",
                    reason="Pleadings and discovery prerequisites satisfied. Cite a Bates exhibit for every factual assertion.",
                    rule_citation=f"{sj_rule['citation']} — {sj_rule['text']}",
                    draft_template=None,
                )
            )

    if not case.judgment_entered:
        ripeness_actions.append(
            RipenessActionOut(
                id="notice_of_appeal",
                title="Notice of Appeal & Appellate Record",
                status="BLOCKED",
                reason="Blocked until a final appealable judgment or order is entered. Preserve all objections on the hearing record.",
                rule_citation=f"{track_appeal_cite} — {track_appeal_text}",
                draft_template=None,
            )
        )
    else:
        ripeness_actions.append(
            RipenessActionOut(
                id="notice_of_appeal",
                title="Notice of Appeal & Record Request",
                status="ONLY OPTION",
                reason="Final judgment recorded. Post-judgment appeal deadlines are strictly jurisdictional — verify exact day count immediately.",
                rule_citation=f"{track_appeal_cite} — {track_appeal_text}",
                draft_template="notice_of_appeal",
            )
        )

    # 3. Single Canonical Counts Block (ONLY accepted conflicts enter official counts!)
    ev_count = len(case.evidence_items)
    tl_count = len(case.timeline_events)
    accepted_conflicts = [c for c in case.conflicts if (getattr(c, "status", "accepted") or "accepted") == "accepted"]
    pending_conflicts = [c for c in case.conflicts if getattr(c, "status", "accepted") == "proposed"]
    cf_count = len(accepted_conflicts)
    cf_pending = len(pending_conflicts)
    disc_items = getattr(case, "discovery_items", []) or []
    disc_accepted = sum(1 for d in disc_items if d.status in ("accepted", "received"))
    disc_pending = sum(1 for d in disc_items if d.status == "proposed")
    el_total = len(case.claim_elements)
    el_proven = sum(1 for el in case.claim_elements if el.status == "proven")
    el_missing = el_total - el_proven
    j_total = len(case.jurors)
    j_kept = sum(1 for j in case.jurors if j.status == "kept")
    j_struck = sum(1 for j in case.jurors if j.status == "struck")
    j_neutral = sum(1 for j in case.jurors if j.status == "neutral")
    rc_count = len(case.filing_receipts)

    dl_open = sum(1 for d in deadlines if not d.completed)
    dl_overdue = sum(1 for d in deadlines if d.is_overdue)
    dl_satisfied = sum(1 for d in deadlines if d.completed)

    cf_summary = (
        f"{cf_count} {'conflict' if cf_count == 1 else 'conflicts'} logged"
        if cf_count > 0
        else "0 conflicts logged"
    )

    # Strictly bounded [40, 90] display-only readiness score
    raw_score = 42 + min(ev_count * 4, 20) + min(el_proven * 4, 12) + min(tl_count * 2, 8) + min(cf_count * 2, 4)
    if case.answer_filed:
        raw_score += 4
    bounded_score = max(40, min(90, raw_score))
    free_left = max(0, settings.free_binders_per_month - case.binders_compiled_this_month)

    counts = CanonicalCounts(
        evidence_sealed=ev_count,
        timeline_events=tl_count,
        conflicts_logged=cf_count,
        conflicts_pending=cf_pending,
        conflicts_summary_line=cf_summary,
        discovery_accepted=disc_accepted,
        discovery_pending=disc_pending,
        claim_elements_proven=el_proven,
        claim_elements_total=el_total,
        claim_elements_missing=el_missing,
        jurors_total=j_total,
        jurors_kept=j_kept,
        jurors_struck=j_struck,
        jurors_neutral=j_neutral,
        deadlines_open=dl_open,
        deadlines_overdue=dl_overdue,
        deadlines_satisfied=dl_satisfied,
        filing_receipts_logged=rc_count,
        readiness_score=bounded_score,
        free_binders_remaining=free_left,
    )

    readiness = ReadinessOut(
        score=bounded_score,
        min_bound=40,
        max_bound=90,
        disclaimer="Display-only documentation readiness (40–90). Measures file organization only — never predicts legal outcome.",
        evidence_count=ev_count,
        proven_elements=el_proven,
        total_elements=el_total,
        free_binders_remaining=free_left,
    )

    # 4. Run 6-Point Consistency Gate (Raises CaseConsistencyError on ANY fracture)
    invariants = _verify_consistency_invariants(
        case=case,
        cartridge=cartridge,
        counts=counts,
        deadlines=deadlines,
        ripeness_actions=ripeness_actions,
        readiness=readiness,
    )

    hash_payload = json.dumps(
        {
            "case_id": case.id,
            "jurisdiction_id": case.jurisdiction_id,
            "as_of": as_of_d.isoformat(),
            "served": served_d.isoformat() if served_d else None,
            "counts": counts.model_dump(),
            "deadlines": [(d.id, d.due_date_iso, d.days_remaining, d.status) for d in deadlines],
        },
        sort_keys=True,
    )
    truth_hash = hashlib.sha256(hash_payload.encode("utf-8")).hexdigest()[:16]

    consistency = ConsistencyReport(
        passed=True,
        checks_run=len(invariants),
        as_of_date_iso=as_of_d.isoformat(),
        as_of_date_display=as_of_disp,
        truth_hash=truth_hash,
        invariants=invariants,
    )

    return CaseTruthRecord(
        case_id=case.id,
        case_number=case.case_number,
        jurisdiction_id=case.jurisdiction_id,
        proceeding_type=proc["id"],
        as_of_date_iso=as_of_d.isoformat(),
        as_of_date_display=as_of_disp,
        served_date_iso=served_d.isoformat() if served_d else None,
        served_date_display=served_disp,
        judgment_date_iso=judgment_d.isoformat() if judgment_d else None,
        judgment_date_display=judgment_disp,
        counts=counts,
        deadlines=deadlines,
        primary_deadline=primary_deadline,
        ripeness_actions=ripeness_actions,
        readiness=readiness,
        consistency=consistency,
    )


def _verify_consistency_invariants(
    *,
    case: CaseRecord,
    cartridge: dict,
    counts: CanonicalCounts,
    deadlines: list[CanonicalDeadline],
    ripeness_actions: list[RipenessActionOut],
    readiness: ReadinessOut,
) -> list[str]:
    checks: list[str] = []

    # Invariant 1: Exact relational count parity (ONLY accepted conflicts enter official count!)
    accepted_cf_count = sum(1 for c in case.conflicts if (getattr(c, "status", "accepted") or "accepted") == "accepted")
    if counts.conflicts_logged != accepted_cf_count:
        raise CaseConsistencyError("Conflict count mismatch between truth record and accepted case.conflicts.")
    if counts.conflicts_logged == 0 and not counts.conflicts_summary_line.startswith("0 "):
        raise CaseConsistencyError("Zero-conflict label contradicts zero count.")
    if counts.conflicts_logged > 0 and counts.conflicts_summary_line.startswith("0 "):
        raise CaseConsistencyError("Positive conflict count contradicts zero-conflict label.")
    if counts.evidence_sealed != len(case.evidence_items):
        raise CaseConsistencyError("Evidence count mismatch.")
    if counts.timeline_events != len(case.timeline_events):
        raise CaseConsistencyError("Timeline count mismatch.")
    if counts.jurors_kept + counts.jurors_struck + counts.jurors_neutral != counts.jurors_total:
        raise CaseConsistencyError("Juror status partition mismatch.")
    checks.append("Exact count parity across exhibits, conflicts, claims, timeline, and jurors")

    # Invariant 2: Active cartridge parity on every deadline
    if cartridge.get("id") != case.jurisdiction_id:
        raise CaseConsistencyError("Cartridge ID mismatch against case.jurisdiction_id.")
    for dl in deadlines:
        if dl.jurisdiction_id != case.jurisdiction_id:
            raise CaseConsistencyError(f"Deadline {dl.id} jurisdiction '{dl.jurisdiction_id}' != '{case.jurisdiction_id}'.")
    checks.append(f"All deadlines synced to active cartridge ({case.jurisdiction_id})")

    # Invariant 3: Calendar date ALWAYS present beside every computed day count
    for dl in deadlines:
        if dl.days_remaining is not None:
            if not dl.due_date_iso or dl.due_date_display not in dl.display_label:
                raise CaseConsistencyError(
                    f"Deadline {dl.id} has computed days ({dl.days_remaining}) without calendar date in display_label."
                )
    checks.append("Explicit calendar date shown beside every computed day count")

    # Invariant 4: Milestone-to-Deadline & Ripeness parity (including Post-Judgment Lockdown)
    dl_map = {d.id: d for d in deadlines}
    rp_map = {a.id: a for a in ripeness_actions}
    if case.judgment_entered:
        if rp_map["original_answer"].status != "BLOCKED" or rp_map["notice_of_appeal"].status != "ONLY OPTION":
            raise CaseConsistencyError("Post-judgment state must close pre-trial pleadings and mark Appeal ONLY OPTION.")
    elif case.answer_filed:
        if not dl_map["original_answer"].completed or rp_map["original_answer"].status in ("REQUIRED", "UNRESOLVED"):
            raise CaseConsistencyError("Answer filed milestone contradicts open/REQUIRED Answer deadline.")
    else:
        if dl_map["original_answer"].completed or rp_map["original_answer"].status not in ("REQUIRED", "UNRESOLVED"):
            raise CaseConsistencyError("Unfiled Answer contradicts satisfied Answer deadline.")
    if "jury_demand" in dl_map and not case.judgment_entered and case.jury_demand_filed != dl_map["jury_demand"].completed:
        raise CaseConsistencyError("Jury demand milestone contradicts jury deadline completion.")
    checks.append("Docket milestones, deadlines, and Ripeness Gate strictly synchronized")

    # Invariant 5: Readiness score strictly bounded [40, 90] and matches counts
    if not (40 <= readiness.score <= 90) or readiness.score != counts.readiness_score:
        raise CaseConsistencyError("Readiness score out of [40, 90] bounds or out of sync.")
    checks.append("Display-only Evidence Readiness verified within [40, 90]")

    # Invariant 6: Deadline partition parity
    if counts.deadlines_open + counts.deadlines_satisfied != len(deadlines):
        raise CaseConsistencyError("Open + satisfied deadline counts do not equal total deadlines.")
    checks.append("Deadline status totals verified (0 stale rows)")

    # Invariant 7: Referential Integrity (no dangling exhibit links on Conflicts, Timeline, or Discovery)
    valid_bates = {ev.bates_number for ev in case.evidence_items}
    for cf in case.conflicts:
        if (getattr(cf, "status", "accepted") or "accepted") == "rejected":
            continue
        ref = (cf.linked_bates or "").strip()
        if ref and ref not in valid_bates:
            raise CaseConsistencyError(f"Conflict '{cf.category}' references nonexistent exhibit '{ref}'.")
    for tl in case.timeline_events:
        ref = (tl.linked_bates or "").strip()
        if ref and ref not in valid_bates:
            raise CaseConsistencyError(f"Timeline event '{tl.title}' references nonexistent exhibit '{ref}'.")
    for di in getattr(case, "discovery_items", []) or []:
        if di.status == "rejected":
            continue
        for ref in ((di.linked_bates or "").strip(), (di.source_bates or "").strip()):
            if ref and ref not in valid_bates:
                raise CaseConsistencyError(f"Discovery item '{di.item_title}' references nonexistent exhibit '{ref}'.")
    for ev in case.evidence_items:
        tr_ref = (getattr(ev, "linked_transcript_bates", "") or "").strip()
        if tr_ref and tr_ref not in valid_bates:
            raise CaseConsistencyError(f"Exhibit '{ev.bates_number}' links nonexistent transcript '{tr_ref}'.")
    for rel_list_name in ("witnesses", "service_proofs", "objection_logs", "ledger_entries", "claim_elements"):
        for row in (getattr(case, rel_list_name, []) or []):
            ref = (getattr(row, "linked_bates", "") or "").strip()
            if ref and ref not in valid_bates:
                raise CaseConsistencyError(f"Record in {rel_list_name} references nonexistent exhibit '{ref}'.")
    for cdl in (getattr(case, "deadlines", []) or []):
        sref = (getattr(cdl, "source_bates", "") or "").strip()
        if sref and sref not in valid_bates:
            raise CaseConsistencyError(f"Custom deadline '{cdl.title}' references nonexistent exhibit '{sref}'.")
    checks.append("Referential integrity verified (0 dangling exhibit links)")

    # Invariant 8: Strict Source Provenance (zero fabricated deadlines or civil actions leaking onto criminal/admin tracks)
    proc_id = getattr(case, "proceeding_type", "civil_defense") or "civil_defense"
    if proc_id in ("criminal_defense", "administrative"):
        for act in ripeness_actions:
            if act.id in ("summary_judgment", "jury_demand"):
                raise CaseConsistencyError(f"Civil-only action '{act.id}' leaked onto '{proc_id}' track.")
    if proc_id not in ("civil_defense", "business_litigation") or case.served_date is None:
        if dl_map["original_answer"].due_date_iso is not None:
            raise CaseConsistencyError("Computed civil answer due date without sourced civil defense rule + served_date.")
    checks.append("Strict source provenance enforced (uploaded user data + verified state rules only)")

    return checks
