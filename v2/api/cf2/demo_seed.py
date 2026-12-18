"""Read-only live demo case seeders for all 3 live Texas tracks (Civil, Family & Custody, Municipal Ticket).

Creates three shared, deterministic demo cases on first read:
  - Civil:     `demo-tamara-ellis` (Tamara Ellis v. Lone Star Movers LLC)
  - Family:    `demo-tx-family-0001` (In the Matter of the Marriage of Jordan Baker and Taylor Baker)
  - Municipal: `demo-tx-ticket-0001` (Cedar Hill Municipal Court Citation #2058785)

All mutating HTTP methods targeting `/cases/<demo_id>` are blocked with 403
in `main.py` so visitors can freely roam the 3D Courthouse and inspect every track
with zero DB writes per visitor and zero Gemini AI cost.
"""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy.orm import Session

from cf2.models import (
    Case,
    CaseClaim,
    Clock,
    Exhibit,
    Fact,
    Filing,
    MoneyItem,
    Party,
    ServiceEvent,
    ServiceOrder,
)

DEMO_CASE_ID = "demo-tamara-ellis"
DEMO_FAMILY_CASE_ID = "demo-tx-family-0001"
DEMO_MUNICIPAL_CASE_ID = "demo-tx-ticket-0001"
DEMO_EVICTION_CASE_ID = "demo-tx-eviction-0001"
DEMO_CASE_IDS: frozenset[str] = frozenset(
    {DEMO_CASE_ID, DEMO_FAMILY_CASE_ID, DEMO_MUNICIPAL_CASE_ID, DEMO_EVICTION_CASE_ID}
)


def ensure_demo_case(db: Session) -> Case:
    existing = db.get(Case, DEMO_CASE_ID)
    if existing:
        return existing

    case = Case(
        id=DEMO_CASE_ID,
        user_id="__demo__",
        role="plaintiff",
        court_tier="jp",
        county="Travis",
        court_name="Justice Court, Precinct 2, Travis County, Texas",
        posture="before",
        cause_number="J2-CV-26-004340",
        current_station="S11",
        unlocked=[
            "S01", "S02", "S03", "S04", "S05", "S06", "S07",
            "S08", "S09", "S10", "S11", "S12", "S13", "S14", "S15",
        ],
        incident_on=date(2026, 3, 7),
        claim_family="dtpa",
        dtpa_notice="sent",
        dtpa_notice_on=date(2026, 4, 15),
        story_runs=1,
        fee_path="pay_fee",
        efile_checklist={"preflight_passed": True, "signature_verified": True, "redaction_clean": True},
        m6_state={
            "answer_filed_on": "2026-07-02",
            "answer_outcome": "answered",
            "s11_jp_leave_decided": True,
        },
    )
    db.add(case)
    db.flush()

    db.add_all(
        [
            Party(
                case_id=DEMO_CASE_ID,
                side="plaintiff",
                name="Tamara Ellis",
                is_user=True,
                confirmed=True,
                source="voice",
                address="4102 Shoal Creek Blvd, Austin, TX 78756",
                phone="512-555-0148",
                email="tamara.ellis@example.com",
            ),
            Party(
                case_id=DEMO_CASE_ID,
                side="defendant",
                name="Lone Star Movers LLC",
                service_agent="CT Corporation System, 1999 Bryan St., Suite 900, Dallas, TX 75201",
                is_user=False,
                confirmed=True,
                source="voice",
                address="8800 Burnet Rd, Suite 210, Austin, TX 78757",
            ),
        ]
    )

    f_contract = Fact(
        case_id=DEMO_CASE_ID,
        kind="money",
        fact_type="fact",
        text="Signed flat-rate moving contract and paid $2,400.00 in full for Austin residential move.",
        quote="I signed their contract and paid $2,400 upfront for the move.",
        occurred_on=date(2026, 3, 7),
        amount=2400.0,
        money_role="paid",
        source="voice",
        confirmed=True,
    )
    f_table = Fact(
        case_id=DEMO_CASE_ID,
        kind="money",
        fact_type="fact",
        text="Movers dropped and shattered antique oak dining table; written repair/replacement estimate $3,140.00.",
        quote="They dropped my dining table off the ramp — the shop quoted $3,140 to replace it.",
        occurred_on=date(2026, 3, 8),
        amount=3140.0,
        money_role="damages",
        source="voice",
        confirmed=True,
    )
    f_console = Fact(
        case_id=DEMO_CASE_ID,
        kind="money",
        fact_type="fact",
        text="Crushed solid-walnut media console and lost wardrobe box; documented loss $1,200.00.",
        quote="My walnut console was crushed and a wardrobe box vanished, totaling $1,200.",
        occurred_on=date(2026, 3, 8),
        amount=1200.0,
        money_role="damages",
        source="voice",
        confirmed=True,
    )
    f_offer = Fact(
        case_id=DEMO_CASE_ID,
        kind="money",
        fact_type="offer",
        text="Lone Star Movers offered $800.00 to settle (quarantined under TRE 408 — excluded from pleadings & ledger total).",
        quote="Their manager emailed offering $800 if I signed a release.",
        occurred_on=date(2026, 4, 2),
        amount=800.0,
        money_role="offer",
        source="voice",
        confirmed=True,
    )
    f_dtpa = Fact(
        case_id=DEMO_CASE_ID,
        kind="event",
        fact_type="notice",
        text="Sent 60-day written DTPA notice letter via certified mail demanding $4,340.00.",
        quote="I mailed the 60-day DTPA demand letter on April 15.",
        occurred_on=date(2026, 4, 15),
        source="voice",
        confirmed=True,
    )
    db.add_all([f_contract, f_table, f_console, f_offer, f_dtpa])
    db.flush()

    db.add_all(
        [
            MoneyItem(
                case_id=DEMO_CASE_ID,
                money_type="paid",
                amount=2400.0,
                description="Moving contract paid upfront (context only)",
                occurred_on=date(2026, 3, 7),
                source_fact_id=f_contract.id,
                confirmed=True,
            ),
            MoneyItem(
                case_id=DEMO_CASE_ID,
                money_type="damages",
                amount=3140.0,
                description="Damaged antique oak dining table",
                occurred_on=date(2026, 3, 8),
                source_fact_id=f_table.id,
                confirmed=True,
            ),
            MoneyItem(
                case_id=DEMO_CASE_ID,
                money_type="damages",
                amount=1200.0,
                description="Crushed walnut console & missing wardrobe box",
                occurred_on=date(2026, 3, 8),
                source_fact_id=f_console.id,
                confirmed=True,
            ),
            MoneyItem(
                case_id=DEMO_CASE_ID,
                money_type="offer",
                amount=800.0,
                description="Defendant settlement offer (TRE 408 quarantined)",
                occurred_on=date(2026, 4, 2),
                source_fact_id=f_offer.id,
                confirmed=True,
            ),
        ]
    )

    db.add_all(
        [
            CaseClaim(
                case_id=DEMO_CASE_ID,
                family="dtpa",
                decision="applies",
                accrual_date=date(2026, 3, 8),
                suggested_date=date(2026, 3, 8),
                reason="Consumer moving services & deceptive damage handling (Tex. Bus. & Com. Code Ch. 17).",
                source="demo",
            ),
            CaseClaim(
                case_id=DEMO_CASE_ID,
                family="contract",
                decision="applies",
                accrual_date=date(2026, 3, 8),
                suggested_date=date(2026, 3, 8),
                reason="Written flat-rate moving agreement breached during delivery.",
                source="demo",
            ),
        ]
    )

    db.add_all(
        [
            Clock(
                case_id=DEMO_CASE_ID,
                station_id="S03",
                kind="dtpa_notice",
                label="60-Day DTPA Pre-Suit Notice Gate",
                basis="April 15, 2026 + 60 days = Sun Jun 14 -> rolled to Mon Jun 15 under TRCP 4.",
                roll_note="Rolled from Sunday to Monday (TRCP 4)",
                trigger_date=date(2026, 4, 15),
                due_date=date(2026, 6, 15),
                rule_cite="Tex. Bus. & Com. Code § 17.505",
            ),
            Clock(
                case_id=DEMO_CASE_ID,
                station_id="S03",
                kind="limitations_dtpa",
                label="DTPA Statute of Limitations (2 Years)",
                basis="2 years from March 8, 2026 moving damage.",
                trigger_date=date(2026, 3, 8),
                due_date=date(2028, 3, 8),
                rule_cite="Tex. Bus. & Com. Code § 17.565",
            ),
            Clock(
                case_id=DEMO_CASE_ID,
                station_id="S03",
                kind="limitations_contract",
                label="Written Contract Limitations (4 Years)",
                basis="4 years from March 8, 2026 breach.",
                trigger_date=date(2026, 3, 8),
                due_date=date(2030, 3, 8),
                rule_cite="Tex. Civ. Prac. & Rem. Code § 16.004",
            ),
            Clock(
                case_id=DEMO_CASE_ID,
                station_id="S09",
                kind="answer_due",
                label="Defendant Answer Deadline (Justice Court — 14 Days)",
                basis="Served June 22, 2026 + 14 days (TRCP 502.5(d)).",
                trigger_date=date(2026, 6, 22),
                due_date=date(2026, 7, 6),
                rule_cite="TRCP 502.5(d)",
            ),
        ]
    )

    db.add_all(
        [
            Exhibit(
                case_id=DEMO_CASE_ID,
                locker_no=1,
                owner="mine",
                label="Signed Moving Contract & $2,400 Receipt",
                filename="EX-01_moving_contract.pdf",
                mime="application/pdf",
                size_bytes=142800,
                linked_fact_ids=[f_contract.id],
                proof_note="Establishes written contract and full payment.",
            ),
            Exhibit(
                case_id=DEMO_CASE_ID,
                locker_no=2,
                owner="mine",
                label="Damage Photos & Repair Estimates ($4,340 Total)",
                filename="EX-02_damage_estimates.pdf",
                mime="application/pdf",
                size_bytes=318400,
                linked_fact_ids=[f_table.id, f_console.id],
                proof_note="Proves $3,140 table + $1,200 console/wardrobe damages = $4,340.00.",
            ),
        ]
    )

    db.add_all(
        [
            Filing(
                case_id=DEMO_CASE_ID,
                station_id="S08",
                filed_by="mine",
                doc_type="tx_01_jp_petition",
                status="filed",
                audit_score="6/6",
                envelope_id="EFTX-94827103",
                envelope_status="accepted",
                clerk_status="accepted",
                file_stamp_date=date(2026, 6, 18),
                amount=4340.0,
                content={
                    "title": "Original Petition — Justice Court (Small Claims)",
                    "cause_number": "J2-CV-26-004340",
                },
            ),
            Filing(
                case_id=DEMO_CASE_ID,
                station_id="S10",
                filed_by="opposing",
                doc_type="defendant_answer",
                status="filed",
                file_stamp_date=date(2026, 7, 2),
                content={"title": "Defendant's Original Answer (General Denial)"},
            ),
        ]
    )

    db.add(
        ServiceEvent(
            case_id=DEMO_CASE_ID,
            method="constable",
            served_on=date(2026, 6, 22),
            return_key="demo/return_of_service.pdf",
        )
    )

    db.add(
        ServiceOrder(
            case_id=DEMO_CASE_ID,
            service_kind="preflight_scan",
            station_id="S08",
            status="completed",
            provider="local_pymupdf",
            completed_at=datetime(2026, 6, 18, 14, 30, 0),
            payload={
                "passed": True,
                "score": "6/6",
                "ledger_total": 4340.0,
                "doc_type": "tx_01_jp_petition",
                "checks": [
                    {"id": "caption", "label": "Caption matches record", "passed": True},
                    {"id": "signature", "label": "Pro se signature block present", "passed": True},
                    {"id": "redaction", "label": "TRCP 21c redaction clean", "passed": True},
                    {"id": "money", "label": "Damages recompute to $4,340.00 ledger total", "passed": True},
                    {"id": "pdf", "label": "Unencrypted readable PDF", "passed": True},
                    {"id": "filing_code", "label": "Justice Court filing code matches tier", "passed": True},
                ],
            },
        )
    )

    db.commit()
    db.refresh(case)
    return case


def ensure_demo_family_case(db: Session) -> Case:
    """Seed deterministic read-only Texas Family & Custody demo case (Jordan Baker & Taylor Baker)."""
    existing = db.get(Case, DEMO_FAMILY_CASE_ID)
    if existing:
        return existing

    case = Case(
        id=DEMO_FAMILY_CASE_ID,
        user_id="__demo__",
        track="family",
        family_subtrack="divorce",
        role="plaintiff",
        court_tier="district",
        county="Travis",
        court_name="250th District Court, Travis County, Texas",
        posture="after",
        cause_number="D-1-FM-26-001842",
        current_station="S08",
        unlocked=[
            "S01", "S02", "S03", "S04", "S05", "S06", "S07",
            "S08", "S09", "S10", "S11", "S12", "S13", "S14", "S15",
        ],
        incident_on=date(2026, 2, 14),
        claim_family="family_divorce",
        story_runs=1,
        fee_path="pay_fee",
        family_meta={
            "has_children": True,
            "minor_initials": ["A.B.", "S.B."],
            "family_violence_flag": False,
            "residency_confirmed": True,
            "agreed_mode": False,
            "missing_spouse": False,
            "qdro_or_real_estate": False,
            "net_monthly_resources": 6000.0,
            "num_children": 2,
            "other_household_children": 0,
        },
        efile_checklist={"preflight_passed": True, "signature_verified": True, "redaction_clean": True},
        m6_state={},
    )
    db.add(case)
    db.flush()

    db.add_all(
        [
            Party(
                case_id=DEMO_FAMILY_CASE_ID,
                side="plaintiff",
                name="Jordan Baker",
                is_user=True,
                confirmed=True,
                source="voice",
                address="2408 South Congress Ave, Austin, TX 78704",
                phone="512-555-0162",
                email="jordan.baker@example.com",
            ),
            Party(
                case_id=DEMO_FAMILY_CASE_ID,
                side="defendant",
                name="Taylor Baker",
                is_user=False,
                confirmed=True,
                source="voice",
                address="1912 Barton Springs Rd, Austin, TX 78704",
            ),
        ]
    )

    f_residency = Fact(
        case_id=DEMO_FAMILY_CASE_ID,
        kind="event",
        fact_type="fact",
        text="Petitioner Jordan Baker has lived continuously in Texas for over 6 months and in Travis County for over 90 days (Tex. Fam. Code § 6.301).",
        quote="I have lived in Travis County, Texas for four years.",
        occurred_on=date(2026, 4, 1),
        source="voice",
        confirmed=True,
    )
    f_children = Fact(
        case_id=DEMO_FAMILY_CASE_ID,
        kind="event",
        fact_type="fact",
        text="Two minor children of the marriage identified by TRCP 21c initials only: A.B. and S.B. (full names redacted from court filings).",
        quote="We have two minor children, A.B. and S.B., who live in Austin.",
        occurred_on=date(2026, 4, 1),
        source="voice",
        confirmed=True,
    )
    f_income = Fact(
        case_id=DEMO_FAMILY_CASE_ID,
        kind="money",
        fact_type="fact",
        text="Documented net monthly resources of $6,000.00 (below $11,700 statutory cap under Tex. Fam. Code § 154.125(a-1)); 25% two-child guideline equals $1,500.00/mo.",
        quote="Monthly net resources are $6,000 for the two-child guideline calculation.",
        occurred_on=date(2026, 4, 1),
        amount=6000.0,
        money_role="context",
        source="voice",
        confirmed=True,
    )
    f_espo = Fact(
        case_id=DEMO_FAMILY_CASE_ID,
        kind="event",
        fact_type="fact",
        text="Both parents reside within 50 miles in Austin, TX — Expanded Standard Possession Order (Expanded SPO, Tex. Fam. Code § 153.3171) applies by default.",
        quote="We live three miles apart in South Austin, so the Expanded SPO schedule applies.",
        occurred_on=date(2026, 4, 1),
        source="voice",
        confirmed=True,
    )
    db.add_all([f_residency, f_children, f_income, f_espo])
    db.flush()

    db.add_all(
        [
            Clock(
                case_id=DEMO_FAMILY_CASE_ID,
                station_id="S08",
                kind="tx_family_60d_wait",
                label="60-Day Divorce Waiting Period (Earliest Prove-Up)",
                basis="Filed April 1, 2026 + 60 days = Sun May 31 -> rolled to Mon Jun 1, 2026 under TRCP 4.",
                roll_note="Rolled from Sunday to Monday (TRCP 4)",
                trigger_date=date(2026, 4, 1),
                due_date=date(2026, 6, 1),
                rule_cite="Tex. Fam. Code § 6.702",
            ),
            Clock(
                case_id=DEMO_FAMILY_CASE_ID,
                station_id="S11",
                kind="tx_family_194_disclosures",
                label="Required Initial Financial Disclosures (30 Days)",
                basis="30 days after Respondent's Original Answer in a Texas Family Suit.",
                trigger_date=date(2026, 4, 20),
                due_date=date(2026, 5, 20),
                rule_cite="TRCP 194.2(c)",
            ),
        ]
    )

    db.add_all(
        [
            Exhibit(
                case_id=DEMO_FAMILY_CASE_ID,
                locker_no=1,
                owner="mine",
                label="Travis County Marriage Certificate (Redacted)",
                filename="EX-01_marriage_certificate.pdf",
                mime="application/pdf",
                size_bytes=98400,
                linked_fact_ids=[f_residency.id],
                proof_note="Confirms date of marriage and Travis County jurisdiction.",
            ),
            Exhibit(
                case_id=DEMO_FAMILY_CASE_ID,
                locker_no=2,
                owner="mine",
                label="Pay Stubs & W-2 Summary ($6,000/mo Net Resources)",
                filename="EX-02_net_resources_summary.pdf",
                mime="application/pdf",
                size_bytes=164200,
                linked_fact_ids=[f_income.id, f_children.id],
                proof_note="Supports clerical Tex. Fam. Code § 154.125 guideline calculation for A.B. and S.B.",
            ),
        ]
    )

    db.add(
        Filing(
            case_id=DEMO_FAMILY_CASE_ID,
            station_id="S08",
            filed_by="mine",
            doc_type="tx_fam_01_original_petition_divorce",
            status="filed",
            audit_score="6/6",
            envelope_id="EFTX-FM-20260401",
            envelope_status="accepted",
            clerk_status="accepted",
            file_stamp_date=date(2026, 4, 1),
            content={
                "title": "Original Petition for Divorce (With Minor Children A.B. & S.B.)",
                "cause_number": "D-1-FM-26-001842",
            },
        )
    )

    db.commit()
    db.refresh(case)
    return case


def ensure_demo_municipal_case(db: Session) -> Case:
    """Seed deterministic read-only Texas Free City Ticket demo case (Cedar Hill Citation #2058785)."""
    existing = db.get(Case, DEMO_MUNICIPAL_CASE_ID)
    if existing:
        return existing

    case = Case(
        id=DEMO_MUNICIPAL_CASE_ID,
        user_id="__demo__",
        track="municipal",
        role="defendant",
        court_tier="jp",
        county="Cedar Hill",
        court_name="Cedar Hill Municipal Court",
        posture="after",
        cause_number="2058785",
        current_station="S01",
        unlocked=[
            "S01", "S02", "S03", "S04", "S05", "S06", "S07",
            "S08", "S09", "S10", "S11", "S12", "S13", "S14", "S15",
        ],
        incident_on=date(2026, 5, 1),
        claim_family="municipal_ticket",
        story_runs=1,
        m6_state={
            "municipal_meta": {
                "subtrack": "paperwork",
                "citation_number": "2058785",
                "court_name": "Cedar Hill Municipal Court",
                "court_city": "Cedar Hill, TX",
                "court_address": "285 Uptown Blvd #100, Cedar Hill, TX 75104",
                "court_phone": "469-272-2930",
                "court_website": "https://www.cedarhilltx.com/municipalcourt",
                "violation_desc": "DWLI (Driving While License Invalid) — Tex. Transp. Code § 521.457",
                "warnings_desc": "Warning only: Expired Motor Vehicle Registration (no plea required)",
                "dl_state": "TX",
                "dl_class": "C",
                "fine_amount": "$296.00",
                "officer_name": "Ofc. R. Morales #412",
                "citation_date": "2026-05-01",
                "appearance_date": "2026-06-01",
                "appearance_window_days": 30,
                "chosen_door": "deferred",
                "has_cdl": False,
                "over_25_or_95": False,
                "work_zone_workers": False,
                "school_zone": False,
                "dsc_last_12m": False,
                "pending_fields": {},
                "ticket_confirmed": True,
                "due_process_done": True,
            }
        },
    )
    db.add(case)
    db.flush()

    db.add_all(
        [
            Party(
                case_id=DEMO_MUNICIPAL_CASE_ID,
                side="plaintiff",
                name="City of Cedar Hill",
                is_user=False,
                confirmed=True,
                source="ocr",
                address="285 Uptown Blvd #100, Cedar Hill, TX 75104",
            ),
            Party(
                case_id=DEMO_MUNICIPAL_CASE_ID,
                side="defendant",
                name="Alex Rivera",
                is_user=True,
                confirmed=True,
                source="ocr",
                address="714 Belt Line Rd, Cedar Hill, TX 75104",
            ),
        ]
    )

    db.add_all(
        [
            Fact(
                case_id=DEMO_MUNICIPAL_CASE_ID,
                kind="event",
                fact_type="fact",
                text="Cedar Hill Municipal Court Citation #2058785 issued May 1, 2026 for DWLI with written warning for expired registration (accepted from scanned ticket).",
                quote="Citation #2058785 — Cedar Hill Municipal Court — DWLI + Expired Registration Warning.",
                occurred_on=date(2026, 5, 1),
                source="ocr",
                confirmed=True,
            ),
            Fact(
                case_id=DEMO_MUNICIPAL_CASE_ID,
                kind="event",
                fact_type="fact",
                text="30-day appearance window ends June 1, 2026 — Deferred Disposition (Tex. Code Crim. Proc. Art. 45A.302) and Compliance Dismissal options reviewed.",
                quote="Appearance due within 30 days; Deferred Disposition & Compliance Dismissal options open.",
                occurred_on=date(2026, 5, 1),
                source="ocr",
                confirmed=True,
            ),
        ]
    )

    db.add_all(
        [
            Clock(
                case_id=DEMO_MUNICIPAL_CASE_ID,
                station_id="S03",
                kind="municipal_appearance",
                label="30-Day Municipal Court Appearance Window",
                basis="Issued May 1, 2026 + 30 days = Sun May 31 -> rolled to Mon Jun 1, 2026 (TRCP 4).",
                roll_note="Rolled from Sunday to Monday (TRCP 4)",
                trigger_date=date(2026, 5, 1),
                due_date=date(2026, 6, 1),
                rule_cite="Tex. Code Crim. Proc. Ch. 45A",
            ),
            Clock(
                case_id=DEMO_MUNICIPAL_CASE_ID,
                station_id="S03",
                kind="municipal_compliance_20wd",
                label="20-Working-Day Compliance Dismissal Window",
                basis="Cure expired registration/license within 20 working days of citation date.",
                trigger_date=date(2026, 5, 1),
                due_date=date(2026, 5, 29),
                rule_cite="Tex. Transp. Code §§ 502.407, 521.026",
            ),
        ]
    )

    db.commit()
    db.refresh(case)
    return case


def ensure_demo_eviction_case(db: Session) -> Case:
    """Deterministic read-only Texas Housing & Evictions (TRCP 510) demo case."""
    existing = db.get(Case, DEMO_EVICTION_CASE_ID)
    if existing:
        return existing

    case = Case(
        id=DEMO_EVICTION_CASE_ID,
        jurisdiction="TX",
        track="eviction",
        role="plaintiff",
        court_tier="jp",
        posture="pre_filing",
        claim_family="eviction_trcp_510",
        county="Travis",
        cause_number="JP2-2026-EV-01942",
        current_station="S08",
        unlocked=["S01", "S02", "S03", "S04", "S05", "S06", "S07", "S08", "S09", "S10", "S15"],
        fee_path="pay_fee",
        m6_state={
            "eviction": {
                "subtrack": "landlord_eviction",
                "premises_address": "412 Barton Creek Dr, Apt 2B, Austin, TX 78704",
                "monthly_rent": 1650.0,
                "unpaid_rent": 3300.0,
                "ground": "nonpayment",
                "prior_late": False,
                "notice_type": "pay_or_vacate",
                "delivery_method": "in_person",
                "covered_property": False,
                "notice_to_vacate_date": "2026-05-01",
                "notice_days": 3,
                "petition_filed_date": "2026-05-06",
            }
        },
        created_at=datetime(2026, 5, 6, 10, 0, 0),
    )
    db.add(case)
    db.flush()

    db.add_all(
        [
            Party(
                case_id=DEMO_EVICTION_CASE_ID,
                side="plaintiff",
                name="Oakridge Residential LLC",
                address="100 Congress Ave, Suite 400, Austin, TX 78701",
                phone="512-555-0182",
                email="demo.landlord@example.com",
                is_user=True,
                confirmed=True,
            ),
            Party(
                case_id=DEMO_EVICTION_CASE_ID,
                side="defendant",
                name="Jordan Patel",
                address="412 Barton Creek Dr, Apt 2B, Austin, TX 78704",
                is_user=False,
                confirmed=True,
            ),
        ]
    )
    db.add_all(
        [
            Fact(
                case_id=DEMO_EVICTION_CASE_ID,
                kind="event",
                text="Written 3-Day Notice to Vacate delivered in person on May 1, 2026 (Tex. Prop. Code § 24.005); 3-day waiting period expired May 4, 2026 prior to filing.",
                occurred_on=date(2026, 5, 1),
                source="demo",
                confirmed=True,
            ),
            Fact(
                case_id=DEMO_EVICTION_CASE_ID,
                kind="money",
                text="Unpaid rent balance for April and May 2026 ($1,650.00/mo × 2).",
                amount=3300.0,
                money_role="claim",
                occurred_on=date(2026, 5, 1),
                source="demo",
                confirmed=True,
            ),
        ]
    )
    db.add_all(
        [
            Clock(
                case_id=DEMO_EVICTION_CASE_ID,
                station_id="S03",
                kind="tx_evict_notice_to_vacate",
                label="3-Day Notice to Pay or Vacate Expiration (§§ 24.0042, 24.005)",
                basis="Notice delivered May 1, 2026 + 3 days (rolled per § 24.0042) = May 4, 2026 (expired BEFORE filing).",
                trigger_date=date(2026, 5, 1),
                due_date=date(2026, 5, 4),
                rule_cite="Tex. Prop. Code §§ 24.0042, 24.005",
            ),
            Clock(
                case_id=DEMO_EVICTION_CASE_ID,
                station_id="S03",
                kind="tx_evict_trial_window",
                label="JP Eviction Trial Window (10–21 Days from Filing)",
                basis="TRCP 510 (eff. Jan 1, 2026): JP eviction trial set 10 to 21 days after Petition filed; citation served >= 4 days before trial.",
                trigger_date=date(2026, 5, 6),
                due_date=date(2026, 5, 27),
                rule_cite="TRCP 510 (eff. Jan 1, 2026)",
            ),
            Clock(
                case_id=DEMO_EVICTION_CASE_ID,
                station_id="S15",
                kind="tx_evict_5day_appeal",
                label="Strict 5-Day Sworn Eviction Appeal & Residential Rent Registry",
                basis="TRCP 510 (eff. Jan 1, 2026): Appeal Bond / Cash / TRCP 145 + sworn good-faith defense + ALL-residential rent registry deposit due within 5 days of judgment.",
                trigger_date=date(2026, 5, 27),
                due_date=date(2026, 6, 1),
                rule_cite="TRCP 510 (eff. Jan 1, 2026)",
            ),
        ]
    )
    db.commit()
    db.refresh(case)
    return case


def ensure_demo_case_for_track(db: Session, track: str = "civil") -> Case:
    """Return the deterministic read-only demo case for the requested live track."""
    t = (track or "civil").strip().lower()
    if t == "family":
        return ensure_demo_family_case(db)
    if t == "municipal":
        return ensure_demo_municipal_case(db)
    if t == "eviction":
        return ensure_demo_eviction_case(db)
    return ensure_demo_case(db)


def ensure_demo_case_by_id(db: Session, case_id: str) -> Case:
    """Return the deterministic read-only demo case matching a known DEMO_CASE_IDS entry."""
    if case_id == DEMO_FAMILY_CASE_ID:
        return ensure_demo_family_case(db)
    if case_id == DEMO_MUNICIPAL_CASE_ID:
        return ensure_demo_municipal_case(db)
    if case_id == DEMO_EVICTION_CASE_ID:
        return ensure_demo_eviction_case(db)
    return ensure_demo_case(db)
