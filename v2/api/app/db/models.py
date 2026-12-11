"""Unified normalized relational schema for CourtForge Online (Pro Se Edition v1)."""
from __future__ import annotations

from datetime import datetime, timezone
import uuid
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return uuid.uuid4().hex


class UserAccount(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    display_name: Mapped[str] = mapped_column(String(120), default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class CaseRecord(Base):
    __tablename__ = "cases"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    owner_user_id: Mapped[str] = mapped_column(String(64), default="local-dev", index=True)
    case_number: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(240))
    plaintiff_name: Mapped[str] = mapped_column(String(160), default="[MISSING: PLAINTIFF_NAME]")
    defendant_name: Mapped[str] = mapped_column(String(160), default="[MISSING: DEFENDANT_NAME]")
    party_role: Mapped[str] = mapped_column(String(32), default="defendant")  # plaintiff | defendant
    proceeding_type: Mapped[str] = mapped_column(String(40), default="civil_defense")
    jurisdiction_id: Mapped[str] = mapped_column(String(32), default="tx_trcp")
    court_name: Mapped[str] = mapped_column(String(200), default="[MISSING: COURT_NAME]")
    county_name: Mapped[str] = mapped_column(String(120), default="")
    court_tier: Mapped[str] = mapped_column(String(32), default="")  # jp_small_claims | county | district | ""
    judge_name: Mapped[str] = mapped_column(String(160), default="[MISSING: ASSIGNED_JUDGE_NAME]")
    courtroom_info: Mapped[str] = mapped_column(String(160), default="[MISSING: COURTROOM_OR_ZOOM]")
    language: Mapped[str] = mapped_column(String(8), default="en")

    # Canonical pipeline spine & TRCP 57 filer signature contact fields
    posture: Mapped[str] = mapped_column(String(24), default="pre_suit")  # pre_suit | filed | served | answered | judgment
    pipeline_stage: Mapped[str] = mapped_column(String(24), default="seat")  # seat | intake | confirm | vault | library | final | clerk | free_roam
    filer_address: Mapped[str] = mapped_column(String(240), default="")
    filer_phone: Mapped[str] = mapped_column(String(64), default="")
    filer_email: Mapped[str] = mapped_column(String(160), default="")

    # Procedural milestones driving the Anti-Rocket-Lawyer Ripeness Gate
    pre_suit: Mapped[bool] = mapped_column(Boolean, default=False)
    relief_band: Mapped[str] = mapped_column(String(120), default="")
    served_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    answer_filed: Mapped[bool] = mapped_column(Boolean, default=False)
    fee_waiver_filed: Mapped[bool] = mapped_column(Boolean, default=False)
    discovery_open: Mapped[bool] = mapped_column(Boolean, default=False)
    jury_demand_filed: Mapped[bool] = mapped_column(Boolean, default=False)
    judgment_entered: Mapped[bool] = mapped_column(Boolean, default=False)
    judgment_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Freemium binder quota counter (Block 064)
    binders_compiled_this_month: Mapped[int] = mapped_column(Integer, default=0)

    # Post-Purchase Intake & One-Way BYOB Liability Release Firewall
    intake_completed: Mapped[bool] = mapped_column(Boolean, default=False)
    byob_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    byob_bot_choice: Mapped[str] = mapped_column(String(40), default="")
    byob_release_accepted: Mapped[bool] = mapped_column(Boolean, default=False)
    byob_release_accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    byob_release_version: Mapped[str] = mapped_column(String(40), default="")

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    evidence_items: Mapped[list["EvidenceItem"]] = relationship(
        back_populates="case", cascade="all, delete-orphan", order_by="EvidenceItem.bates_seq"
    )
    timeline_events: Mapped[list["TimelineEvent"]] = relationship(
        back_populates="case", cascade="all, delete-orphan", order_by="TimelineEvent.event_date"
    )
    conflicts: Mapped[list["ConflictEntry"]] = relationship(
        back_populates="case", cascade="all, delete-orphan"
    )
    claim_elements: Mapped[list["ClaimElement"]] = relationship(
        back_populates="case", cascade="all, delete-orphan"
    )
    jurors: Mapped[list["JurorSeat"]] = relationship(
        back_populates="case", cascade="all, delete-orphan", order_by="JurorSeat.seat_number"
    )
    deadlines: Mapped[list["DeadlineEntry"]] = relationship(
        back_populates="case", cascade="all, delete-orphan", order_by="DeadlineEntry.due_at"
    )
    audit_events: Mapped[list["AuditEvent"]] = relationship(
        back_populates="case", cascade="all, delete-orphan", order_by="AuditEvent.created_at"
    )
    filing_receipts: Mapped[list["FilingReceipt"]] = relationship(
        back_populates="case", cascade="all, delete-orphan", order_by="FilingReceipt.filed_at"
    )
    discovery_items: Mapped[list["DiscoveryItem"]] = relationship(
        back_populates="case", cascade="all, delete-orphan", order_by="DiscoveryItem.created_at"
    )
    witnesses: Mapped[list["WitnessEntry"]] = relationship(
        back_populates="case", cascade="all, delete-orphan", order_by="WitnessEntry.created_at"
    )
    service_proofs: Mapped[list["ServiceProofEntry"]] = relationship(
        back_populates="case", cascade="all, delete-orphan", order_by="ServiceProofEntry.created_at"
    )
    objection_logs: Mapped[list["ObjectionLogEntry"]] = relationship(
        back_populates="case", cascade="all, delete-orphan", order_by="ObjectionLogEntry.created_at"
    )
    ledger_entries: Mapped[list["LedgerEntry"]] = relationship(
        back_populates="case", cascade="all, delete-orphan", order_by="LedgerEntry.created_at"
    )
    extracted_facts: Mapped[list["ExtractedFact"]] = relationship(
        back_populates="case", cascade="all, delete-orphan", order_by="ExtractedFact.created_at"
    )
    unlocked_templates: Mapped[list["UnlockedTemplate"]] = relationship(
        back_populates="case", cascade="all, delete-orphan", order_by="UnlockedTemplate.unlocked_at"
    )
    declared_evidence: Mapped[list["DeclaredEvidence"]] = relationship(
        back_populates="case", cascade="all, delete-orphan", order_by="DeclaredEvidence.created_at"
    )
    draft_filings: Mapped[list["DraftFiling"]] = relationship(
        back_populates="case", cascade="all, delete-orphan", order_by="DraftFiling.reviewed_at"
    )


class EvidenceItem(Base):
    __tablename__ = "evidence_items"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    bates_seq: Mapped[int] = mapped_column(Integer)
    bates_number: Mapped[str] = mapped_column(String(32), index=True)
    filename: Mapped[str] = mapped_column(String(260))
    mime_type: Mapped[str] = mapped_column(String(120), default="application/octet-stream")
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    sha256_server: Mapped[str] = mapped_column(String(64), index=True)
    sha256_client: Mapped[str | None] = mapped_column(String(64), nullable=True)
    hash_verified: Mapped[bool] = mapped_column(Boolean, default=True)
    binder_tab: Mapped[str] = mapped_column(String(80), default="Tab 3 · Evidence Index")
    event_date: Mapped[str] = mapped_column(String(32), default="")
    summary: Mapped[str] = mapped_column(Text, default="")
    storage_key: Mapped[str] = mapped_column(String(300), default="")
    doc_status: Mapped[str] = mapped_column(String(32), default="unclassified")  # unclassified | draft | executed | certified_copy
    linked_transcript_bates: Mapped[str] = mapped_column(String(64), default="")
    media_timestamps_json: Mapped[str] = mapped_column(Text, default="[]")
    # Phase 1 M1 Courtroom & Core Engine Fields
    trial_exhibit_label: Mapped[str] = mapped_column(String(24), default="")  # e.g. D-1, P-1
    page_count: Mapped[int] = mapped_column(Integer, default=1)
    source_origin: Mapped[str] = mapped_column(String(24), default="my_proof")  # my_proof | opposing_side | court_clerk
    foundation_basis: Mapped[str] = mapped_column(String(160), default="")
    admission_status: Mapped[str] = mapped_column(String(24), default="pending")  # pending | stipulated | marked_id | offered | admitted | excluded
    pii_flag_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    case: Mapped[CaseRecord] = relationship(back_populates="evidence_items")


class TimelineEvent(Base):
    __tablename__ = "timeline_events"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    event_date: Mapped[str] = mapped_column(String(32))
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    linked_bates: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    case: Mapped[CaseRecord] = relationship(back_populates="timeline_events")


class ConflictEntry(Base):
    __tablename__ = "conflicts"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    category: Mapped[str] = mapped_column(String(80))
    opposing_claim: Mapped[str] = mapped_column(Text)
    evidence_rebuttal: Mapped[str] = mapped_column(Text)
    linked_bates: Mapped[str] = mapped_column(String(64), default="")
    status: Mapped[str] = mapped_column(String(24), default="accepted")  # proposed | accepted | rejected
    reason_text: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    case: Mapped[CaseRecord] = relationship(back_populates="conflicts")


class DiscoveryItem(Base):
    __tablename__ = "discovery_items"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    direction: Mapped[str] = mapped_column(String(24), default="outgoing")  # outgoing | incoming
    item_title: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(80), default="Document Request")
    reason_text: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(24), default="proposed")  # proposed | accepted | received | rejected
    linked_bates: Mapped[str] = mapped_column(String(64), default="")
    source_bates: Mapped[str] = mapped_column(String(64), default="")
    served_date_iso: Mapped[str] = mapped_column(String(32), default="")
    response_due_iso: Mapped[str] = mapped_column(String(32), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    case: Mapped[CaseRecord] = relationship(back_populates="discovery_items")


class ClaimElement(Base):
    __tablename__ = "claim_elements"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    claim_title: Mapped[str] = mapped_column(String(160))
    element_text: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(32), default="missing")  # proven | partial | missing
    linked_bates: Mapped[str] = mapped_column(String(64), default="")
    missing_note: Mapped[str] = mapped_column(String(240), default="")

    case: Mapped[CaseRecord] = relationship(back_populates="claim_elements")


class JurorSeat(Base):
    __tablename__ = "juror_seats"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    seat_number: Mapped[int] = mapped_column(Integer)
    label: Mapped[str] = mapped_column(String(120))
    notes: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(24), default="neutral")  # neutral | kept | struck
    strike_type: Mapped[str] = mapped_column(String(24), default="none")  # none | for_cause | peremptory

    case: Mapped[CaseRecord] = relationship(back_populates="jurors")


class DeadlineEntry(Base):
    __tablename__ = "deadlines"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    rule_citation: Mapped[str] = mapped_column(String(200), default="[NOT SOURCED]")
    source_bates: Mapped[str] = mapped_column(String(64), default="")
    completed: Mapped[bool] = mapped_column(Boolean, default=False)

    case: Mapped[CaseRecord] = relationship(back_populates="deadlines")


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    action: Mapped[str] = mapped_column(String(80))
    detail: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    case: Mapped[CaseRecord] = relationship(back_populates="audit_events")


class FilingReceipt(Base):
    __tablename__ = "filing_receipts"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    filing_title: Mapped[str] = mapped_column(String(200))
    portal_name: Mapped[str] = mapped_column(String(120))
    envelope_number: Mapped[str] = mapped_column(String(120))
    milestone_flag: Mapped[str] = mapped_column(String(40), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    filed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    case: Mapped[CaseRecord] = relationship(back_populates="filing_receipts")


class WitnessEntry(Base):
    __tablename__ = "witnesses"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(160))
    role: Mapped[str] = mapped_column(String(80), default="Fact Witness")
    linked_bates: Mapped[str] = mapped_column(String(64), default="")
    subpoena_status: Mapped[str] = mapped_column(String(32), default="not_issued")  # not_issued | issued | served | voluntary
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    case: Mapped[CaseRecord] = relationship(back_populates="witnesses")


class ServiceProofEntry(Base):
    __tablename__ = "service_proofs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    recipient: Mapped[str] = mapped_column(String(160))
    method: Mapped[str] = mapped_column(String(80), default="USPS Certified Mail")
    tracking_number: Mapped[str] = mapped_column(String(120), default="")
    date_mailed: Mapped[str] = mapped_column(String(32), default="")
    date_served: Mapped[str] = mapped_column(String(32), default="")
    linked_bates: Mapped[str] = mapped_column(String(64), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    case: Mapped[CaseRecord] = relationship(back_populates="service_proofs")


class ObjectionLogEntry(Base):
    __tablename__ = "objection_logs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    hearing_date: Mapped[str] = mapped_column(String(32), default="")
    motion_or_objection: Mapped[str] = mapped_column(String(220))
    ruling: Mapped[str] = mapped_column(String(64), default="pending")  # sustained | overruled | granted | denied | pending
    linked_bates: Mapped[str] = mapped_column(String(64), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    case: Mapped[CaseRecord] = relationship(back_populates="objection_logs")


class LedgerEntry(Base):
    __tablename__ = "ledger_entries"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    entry_type: Mapped[str] = mapped_column(String(32), default="expense")  # expense | payment_credit | demand | offer
    entry_date: Mapped[str] = mapped_column(String(32), default="")
    description: Mapped[str] = mapped_column(String(220))
    amount_cents: Mapped[int] = mapped_column(Integer, default=0)
    linked_bates: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    case: Mapped[CaseRecord] = relationship(back_populates="ledger_entries")


class ExtractedFact(Base):
    """Persisted deterministic & local-Encoder facts extracted once from M1 exhibits (no re-typing)."""
    __tablename__ = "extracted_facts"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    evidence_id: Mapped[str] = mapped_column(ForeignKey("evidence_items.id", ondelete="CASCADE"), index=True)
    bates_number: Mapped[str] = mapped_column(String(32), index=True)
    fact_type: Mapped[str] = mapped_column(String(24), index=True)  # date | amount | keyphrase | statement
    value_text: Mapped[str] = mapped_column(Text, default="")
    context_snippet: Mapped[str] = mapped_column(Text, default="")
    numeric_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)
    page_number: Mapped[int] = mapped_column(Integer, default=1)
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    status: Mapped[str] = mapped_column(String(24), default="proposed")  # proposed | confirmed | dismissed
    embedding_json: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    case: Mapped[CaseRecord] = relationship(back_populates="extracted_facts")


class UnlockedTemplate(Base):
    """Filing templates explicitly read and unlocked by the user in Law Library for Clerk's Office."""
    __tablename__ = "unlocked_templates"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    template_id: Mapped[str] = mapped_column(String(64), index=True)
    title: Mapped[str] = mapped_column(String(200), default="")
    rule_citation: Mapped[str] = mapped_column(String(200), default="")
    source_url: Mapped[str] = mapped_column(String(320), default="")
    unlocked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    case: Mapped[CaseRecord] = relationship(back_populates="unlocked_templates")


class DeclaredEvidence(Base):
    """Evidence items declared during Intake Gate A (server-persisted; auto-sealed when uploaded to Vault)."""
    __tablename__ = "declared_evidence"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    label: Mapped[str] = mapped_column(String(220))
    status: Mapped[str] = mapped_column(String(24), default="pending")  # pending | sealed | rejected
    matched_bates: Mapped[str] = mapped_column(String(32), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    case: Mapped[CaseRecord] = relationship(back_populates="declared_evidence")


class DraftFiling(Base):
    """Unified server-persisted DRAFT / FINAL filing (replaces browser-only Law Library notebooks)."""
    __tablename__ = "draft_filings"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    option_id: Mapped[str] = mapped_column(String(64), index=True)
    backend_template_id: Mapped[str] = mapped_column(String(64), default="")
    title: Mapped[str] = mapped_column(String(200), default="")
    rule_citation: Mapped[str] = mapped_column(String(200), default="")
    status: Mapped[str] = mapped_column(String(24), default="draft")  # draft | final | filed
    fact_bullets_json: Mapped[str] = mapped_column(Text, default="[]")
    selected_exhibit_bates_json: Mapped[str] = mapped_column(Text, default="[]")
    include_certificate_of_service: Mapped[bool] = mapped_column(Boolean, default=True)
    include_unsworn_declaration: Mapped[bool] = mapped_column(Boolean, default=False)
    confirmed_separate_pdf_rule: Mapped[bool] = mapped_column(Boolean, default=False)
    reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    promoted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    case: Mapped[CaseRecord] = relationship(back_populates="draft_filings")
