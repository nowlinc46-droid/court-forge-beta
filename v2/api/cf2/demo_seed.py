"""Read-only live demo case seeder (Tamara Ellis v. Lone Star Movers LLC).

Creates a single shared, deterministic demo case (`demo-tamara-ellis`) on first read.
All mutating HTTP methods targeting `/cases/demo-tamara-ellis` are blocked with 403
in `main.py` so visitors can walk the real 3D Courthouse and inspect every room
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
