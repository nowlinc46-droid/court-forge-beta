"""Station-shaped tables. Each table is written by the station(s) noted."""
from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, reconstructor, validates

from cf2.db import Base


def _id() -> str:
    return uuid.uuid4().hex


def _is_placeholder_party_name(value: str | None) -> bool:
    low = (value or "").lower()
    return "tap ✎ edit" in low or "edit to add your legal name" in low


class Case(Base):  # S01, S08
    __tablename__ = "cases"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_id)
    user_id: Mapped[str] = mapped_column(String(32), default="", index=True)
    jurisdiction: Mapped[str] = mapped_column(String(8), default="TX")  # TX | BC
    track: Mapped[str] = mapped_column(String(16), default="civil")  # civil | family
    family_subtrack: Mapped[str] = mapped_column(String(24), default="")  # "" | divorce | sapcr | tro_po
    family_meta: Mapped[dict] = mapped_column(JSON, default=dict)
    role: Mapped[str] = mapped_column(String(16), default="")  # plaintiff | defendant
    court_tier: Mapped[str] = mapped_column(String(16), default="")  # jp | county | district
    county: Mapped[str] = mapped_column(String(64), default="")
    posture: Mapped[str] = mapped_column(String(24), default="")
    cause_number: Mapped[str] = mapped_column(String(64), default="")
    current_station: Mapped[str] = mapped_column(String(8), default="S01")
    unlocked: Mapped[list] = mapped_column(JSON, default=lambda: ["S01"])
    review_stations: Mapped[list] = mapped_column(JSON, default=list)  # skipped via posture jump
    # S02 parser suggestions + S03 clock inputs
    court_name: Mapped[str] = mapped_column(String(160), default="")
    served_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    served_on_suggested: Mapped[date | None] = mapped_column(Date, nullable=True)
    incident_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    claim_family: Mapped[str] = mapped_column(String(32), default="")
    dtpa_notice: Mapped[str] = mapped_column(String(12), default="")  # sent | not_yet | n/a
    dtpa_notice_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    story_runs: Mapped[int] = mapped_column(default=0)
    vault_deferred: Mapped[bool] = mapped_column(Boolean, default=False)
    # S05 & S07
    reviewed_rules: Mapped[list] = mapped_column(JSON, default=list)
    fee_path: Mapped[str] = mapped_column(String(24), default="")  # "" | pay_fee | fee_waiver
    fee_waiver_data: Mapped[dict] = mapped_column(JSON, default=dict)
    # S08 & S10
    efile_checklist: Mapped[dict] = mapped_column(JSON, default=dict)
    default_packet: Mapped[dict] = mapped_column(JSON, default=dict)
    # S11-S15 back-wing clock trigger dates & M6 state
    back_wing_dates: Mapped[dict] = mapped_column(JSON, default=dict)
    m6_state: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Party(Base):  # S01, S02 — mine & opposing, with service agent & address
    __tablename__ = "parties"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), index=True)
    side: Mapped[str] = mapped_column(String(16))  # plaintiff | defendant | opposing_counsel | witness
    name: Mapped[str] = mapped_column(String(200), default="")
    service_agent: Mapped[str] = mapped_column(String(200), default="")
    is_user: Mapped[bool] = mapped_column(Boolean, default=False)
    confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    source: Mapped[str] = mapped_column(String(16), default="voice")
    address: Mapped[str] = mapped_column(String(300), default="")
    phone: Mapped[str] = mapped_column(String(40), default="")
    email: Mapped[str] = mapped_column(String(200), default="")

    @validates("name")
    def _scrub_placeholder_name(self, _key: str, value: str) -> str:
        return "" if _is_placeholder_party_name(value) else (value or "")

    @reconstructor
    def _scrub_legacy_placeholder(self) -> None:
        # Legacy rows stored UI placeholder text as the name; never let it reach PDFs / binders / step cards.
        if _is_placeholder_party_name(self.__dict__.get("name")):
            self.__dict__["name"] = ""


class Fact(Base):  # S02 — dated events typed: fact | offer | notice | filing (keeps TRE 408 offers out of pleadings)
    __tablename__ = "facts"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), index=True)
    kind: Mapped[str] = mapped_column(String(16), default="event")  # event | money | evidence
    fact_type: Mapped[str] = mapped_column(String(16), default="fact")  # fact | offer | notice | filing
    text: Mapped[str] = mapped_column(Text)
    quote: Mapped[str] = mapped_column(Text, default="")  # the user's own words it came from
    occurred_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    money_role: Mapped[str] = mapped_column(String(24), default="")
    source: Mapped[str] = mapped_column(String(16), default="voice")  # voice | doc | manual
    confirmed: Mapped[bool] = mapped_column(Boolean, default=False)


class MoneyItem(Base):  # Typed money ledger (claimed | offer | alternative_to | treble) — total is ALWAYS a query
    __tablename__ = "money"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), index=True)
    money_type: Mapped[str] = mapped_column(String(24), default="claimed")  # claimed | offer | alternative_to | treble
    amount: Mapped[float] = mapped_column(Float, default=0.0)
    description: Mapped[str] = mapped_column(Text, default="")
    alternative_of_id: Mapped[str] = mapped_column(String(32), default="")
    occurred_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    source_fact_id: Mapped[str] = mapped_column(String(32), default="")
    confirmed: Mapped[bool] = mapped_column(Boolean, default=True)


class CaseClaim(Base):  # S03 — claim family, applies or not, accrual date (limitations computed on read)
    __tablename__ = "claims"
    __table_args__ = (UniqueConstraint("case_id", "family"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), index=True)
    family: Mapped[str] = mapped_column(String(48))
    decision: Mapped[str] = mapped_column(String(20), default="undecided")  # undecided | applies | not_applicable
    accrual_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    suggested_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    reason: Mapped[str] = mapped_column(Text, default="")
    source: Mapped[str] = mapped_column(String(16), default="llm")


class DeadlineOverride(Base):  # Optional judge-signed Scheduling Order / Docket Control date override
    __tablename__ = "deadline_overrides"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), index=True)
    kind: Mapped[str] = mapped_column(String(48))
    label: Mapped[str] = mapped_column(String(160), default="")
    due_date: Mapped[date] = mapped_column(Date)
    rule_cite: Mapped[str] = mapped_column(String(120), default="Court Scheduling Order")
    note: Mapped[str] = mapped_column(Text, default="")


class Clock(Base):  # S03, S09, S10, S12, S13, S15 (engine-computed only)
    __tablename__ = "clocks"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), index=True)
    station_id: Mapped[str] = mapped_column(String(8))
    kind: Mapped[str] = mapped_column(String(48))
    label: Mapped[str] = mapped_column(String(120), default="")
    basis: Mapped[str] = mapped_column(String(300), default="")
    roll_note: Mapped[str] = mapped_column(String(120), default="")
    trigger_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    rule_cite: Mapped[str] = mapped_column(String(80), default="")


class Exhibit(Base):  # S04 — exhibits (mine & opposing), linked to claims & facts, silent sha256 on upload
    __tablename__ = "exhibits"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), index=True)
    locker_no: Mapped[int] = mapped_column(default=0)
    owner: Mapped[str] = mapped_column(String(16), default="mine")  # mine | opposing
    label: Mapped[str] = mapped_column(String(200), default="")
    filename: Mapped[str] = mapped_column(String(260), default="")
    storage_key: Mapped[str] = mapped_column(String(300), default="")
    sha256: Mapped[str] = mapped_column(String(64), default="")  # backend integrity only — never displayed in UI
    mime: Mapped[str] = mapped_column(String(80), default="")
    size_bytes: Mapped[int] = mapped_column(default=0)
    is_image: Mapped[bool] = mapped_column(Boolean, default=False)
    linked_fact_ids: Mapped[list] = mapped_column(JSON, default=list)
    linked_claim_ids: Mapped[list] = mapped_column(JSON, default=list)
    proof_note: Mapped[str] = mapped_column(Text, default="")
    matched_evidence_fact_id: Mapped[str] = mapped_column(String(32), default="")
    affidavit: Mapped[bool] = mapped_column(Boolean, default=False)
    affidavit_type: Mapped[str] = mapped_column(String(32), default="")  # "" | business_records | personal_knowledge
    origin: Mapped[str] = mapped_column(String(16), default="upload")  # upload | served_papers


class ClaimDefense(Base):  # S06
    __tablename__ = "claims_defenses"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), index=True)
    kind: Mapped[str] = mapped_column(String(16))  # claim | defense | counterclaim
    code: Mapped[str] = mapped_column(String(64))
    label: Mapped[str] = mapped_column(String(200))
    rule_cite: Mapped[str] = mapped_column(String(80), default="")


class Filing(Base):  # S06-S15 — document, filed_by (mine/opposing), audit_score, envelope, file-stamp, receipt
    __tablename__ = "filings"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), index=True)
    station_id: Mapped[str] = mapped_column(String(8))
    filed_by: Mapped[str] = mapped_column(String(16), default="mine")  # mine | opposing
    doc_type: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16), default="draft")  # draft | final | filed
    audit_score: Mapped[str] = mapped_column(String(24), default="")
    envelope_id: Mapped[str] = mapped_column(String(64), default="")
    envelope_status: Mapped[str] = mapped_column(String(24), default="")
    clerk_status: Mapped[str] = mapped_column(String(24), default="")
    file_stamp_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    content: Mapped[dict] = mapped_column(JSON, default=dict)
    receipt_key: Mapped[str] = mapped_column(String(300), default="")
    amount: Mapped[float | None] = mapped_column(Float, nullable=True)


class ServiceEvent(Base):  # S09
    __tablename__ = "service_events"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), index=True)
    method: Mapped[str] = mapped_column(String(32))
    served_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    return_key: Mapped[str] = mapped_column(String(300), default="")


class DiscoveryItem(Base):  # S11
    __tablename__ = "discovery_items"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), index=True)
    direction: Mapped[str] = mapped_column(String(8))  # sent | received
    kind: Mapped[str] = mapped_column(String(32))
    served_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    due_on: Mapped[date | None] = mapped_column(Date, nullable=True)


class EduProgress(Base):  # every station
    __tablename__ = "edu_progress"
    __table_args__ = (UniqueConstraint("case_id", "station_id"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), index=True)
    station_id: Mapped[str] = mapped_column(String(8))
    heard_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class StationGate(Base):  # every station
    __tablename__ = "station_gates"
    __table_args__ = (UniqueConstraint("case_id", "station_id"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), index=True)
    station_id: Mapped[str] = mapped_column(String(8))
    passed: Mapped[bool] = mapped_column(Boolean, default=False)
    missing: Mapped[list] = mapped_column(JSON, default=list)


class SpineEvent(Base):  # Accepted S01-S15 transition audit trail (no raw fact text)
    __tablename__ = "spine_events"
    __table_args__ = (UniqueConstraint("case_id", "sequence"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), index=True)
    sequence: Mapped[int] = mapped_column(Integer)
    event_type: Mapped[str] = mapped_column(String(48), default="ADVANCE")
    from_station: Mapped[str] = mapped_column(String(8))
    to_station: Mapped[str] = mapped_column(String(8))
    blueprint_id: Mapped[str] = mapped_column(String(80), default="")
    source_type: Mapped[str] = mapped_column(String(32), default="transition")
    source_id: Mapped[str] = mapped_column(String(32), default="")
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class CaseStatement(Base):  # Bucket 3 (STMT-01...): Verbatim party/witness statements (TRE 801(e)(2)), user Accept/Cut
    __tablename__ = "case_statements"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), index=True)
    code: Mapped[str] = mapped_column(String(24), default="")  # STMT-01, STMT-02...
    speaker: Mapped[str] = mapped_column(String(160), default="")
    quote: Mapped[str] = mapped_column(Text, default="")
    occurred_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    source_type: Mapped[str] = mapped_column(String(32), default="text")  # sms | email | letter | doc | verbal
    exhibit_id: Mapped[str] = mapped_column(String(32), default="")
    confirmed: Mapped[bool] = mapped_column(Boolean, default=False)


class CaseConflict(Base):  # Bucket 4 (CONF-01...): Neutral side-by-side record conflicts (Record A vs. Record B), user Accept/Cut
    __tablename__ = "case_conflicts"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), index=True)
    code: Mapped[str] = mapped_column(String(24), default="")  # CONF-01, CONF-02...
    topic: Mapped[str] = mapped_column(String(200), default="")
    record_a: Mapped[str] = mapped_column(Text, default="")
    record_b: Mapped[str] = mapped_column(Text, default="")
    statement_id: Mapped[str] = mapped_column(String(32), default="")
    exhibit_id: Mapped[str] = mapped_column(String(32), default="")
    confirmed: Mapped[bool] = mapped_column(Boolean, default=False)


class ServiceOrder(Base):  # Integration Law audit log for all 12 services (pending -> completed)
    __tablename__ = "service_orders"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), index=True)
    service_kind: Mapped[str] = mapped_column(String(48))  # trial_setting_parse | binder_artifact | sos_lookup | scra | ...
    station_id: Mapped[str] = mapped_column(String(8), default="")
    status: Mapped[str] = mapped_column(String(24), default="pending")  # pending | completed | failed | cancelled
    provider: Mapped[str] = mapped_column(String(64), default="local")
    external_ref: Mapped[str] = mapped_column(String(120), default="")
    amount_cents: Mapped[int] = mapped_column(default=0)
    artifact_key: Mapped[str] = mapped_column(String(300), default="")
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class User(Base):  # Beta Account: Email+Password, Google Sign-In, or Magic Link (1 free beta case per account)
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_id)
    email: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), default="")
    google_sub: Mapped[str] = mapped_column(String(128), default="")
    invite_code_used: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class MagicToken(Base):  # 15-minute single-use passwordless login link + 6-digit code
    __tablename__ = "magic_tokens"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_id)
    email: Mapped[str] = mapped_column(String(200), index=True)
    code: Mapped[str] = mapped_column(String(12))
    token: Mapped[str] = mapped_column(String(96), unique=True, index=True)
    invite_code: Mapped[str] = mapped_column(String(64), default="")
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    used: Mapped[bool] = mapped_column(Boolean, default=False)


class TrafficEvent(Base):  # Anonymous, PII-free passerby funnel & locked-wing demand counter
    __tablename__ = "traffic_events"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_id)
    event_name: Mapped[str] = mapped_column(String(48), index=True)
    target: Mapped[str] = mapped_column(String(64), default="")
    jurisdiction: Mapped[str] = mapped_column(String(8), default="TX")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class WhopEntitlement(Base):  # Verified Whop checkout unlocks ($20 Traffic Kit / $100 Full Civil Suite)
    __tablename__ = "whop_entitlements"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_id)
    email: Mapped[str] = mapped_column(String(200), index=True)
    product_kind: Mapped[str] = mapped_column(String(32), index=True)  # municipal_kit | civil_suite
    whop_ref: Mapped[str] = mapped_column(String(120), default="")
    amount_cents: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
