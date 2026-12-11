"""Pydantic v2 API schemas for CourtForge Online."""
from __future__ import annotations

from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


JurisdictionId = Literal["tx_trcp"]
ProceedingType = Literal[
    "civil_defense",
    "civil_plaintiff",
    "business_litigation",
    "family",
    "criminal_defense",
    "administrative",
]
LanguageCode = Literal["en", "es"]
JurorStatus = Literal["neutral", "kept", "struck"]
StrikeType = Literal["none", "for_cause", "peremptory"]
ByobBotChoice = Literal["none", "chatgpt", "claude", "gemini", "ollama", "other"]


class CaseCreateRequest(BaseModel):
    case_number: str = Field(..., min_length=2, max_length=80)
    title: str = Field(..., min_length=2, max_length=240)
    plaintiff_name: str = "[MISSING: PLAINTIFF_NAME]"
    defendant_name: str = "[MISSING: DEFENDANT_NAME]"
    party_role: Literal["plaintiff", "defendant"] = "defendant"
    proceeding_type: ProceedingType = "civil_defense"
    jurisdiction_id: JurisdictionId = "tx_trcp"
    court_name: str = "[MISSING: COURT_NAME]"
    judge_name: str = "[MISSING: ASSIGNED_JUDGE_NAME]"
    courtroom_info: str = "[MISSING: COURTROOM_OR_ZOOM]"
    language: LanguageCode = "en"


class CaseUpdateRequest(BaseModel):
    case_number: str | None = None
    title: str | None = None
    plaintiff_name: str | None = None
    defendant_name: str | None = None
    party_role: Literal["plaintiff", "defendant"] | None = None
    proceeding_type: ProceedingType | None = None
    jurisdiction_id: JurisdictionId | None = None
    court_name: str | None = None
    county_name: str | None = None
    court_tier: str | None = None
    judge_name: str | None = None
    courtroom_info: str | None = None
    language: LanguageCode | None = None
    pre_suit: bool | None = None
    posture: str | None = None
    pipeline_stage: str | None = None
    filer_address: str | None = None
    filer_phone: str | None = None
    filer_email: str | None = None
    relief_band: str | None = None
    served_date_iso: str | None = None
    answer_filed: bool | None = None
    fee_waiver_filed: bool | None = None
    discovery_open: bool | None = None
    jury_demand_filed: bool | None = None
    judgment_entered: bool | None = None
    judgment_date_iso: str | None = None
    intake_completed: bool | None = None


class ByobReleaseRequest(BaseModel):
    bot_choice: ByobBotChoice = "none"
    accepted: bool = False
    release_version: str = "BYOB-RELEASE-v1.0"


class EvidenceItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    bates_seq: int
    bates_number: str
    filename: str
    mime_type: str
    size_bytes: int
    sha256_server: str
    sha256_client: str | None
    hash_verified: bool
    binder_tab: str
    event_date: str
    summary: str
    doc_status: str = "unclassified"
    linked_transcript_bates: str = ""
    media_timestamps_json: str = "[]"
    trial_exhibit_label: str = ""
    page_count: int = 1
    source_origin: str = "my_proof"
    foundation_basis: str = ""
    admission_status: str = "pending"
    pii_flag_count: int = 0
    created_at: datetime


class MediaTimestampItem(BaseModel):
    time: str = Field(..., min_length=1, max_length=24)
    note: str = Field(..., min_length=1, max_length=240)


class EvidenceUpdateRequest(BaseModel):
    doc_status: Literal["unclassified", "draft", "executed", "certified_copy"] | None = None
    linked_transcript_bates: str | None = None
    event_date: str | None = None
    media_timestamps: list[MediaTimestampItem] | None = None
    trial_exhibit_label: str | None = None
    source_origin: Literal["my_proof", "opposing_side", "court_clerk"] | None = None
    foundation_basis: str | None = None
    admission_status: Literal["pending", "stipulated", "marked_id", "offered", "admitted", "excluded"] | None = None


class AttachTranscriptRequest(BaseModel):
    transcript_text: str = Field(..., min_length=2, max_length=250_000)
    source_kind: Literal["audio_video", "image_ocr"] = "audio_video"
    model_label: str = Field(default="In-Browser Local Engine", max_length=120)
    timestamps: list[MediaTimestampItem] = Field(default_factory=list)


class UpdateTranscriptTextRequest(BaseModel):
    text: str = Field(..., min_length=2, max_length=250_000)
    mark_reviewed: bool = False


class TimelineEventCreate(BaseModel):
    event_date: str = Field(..., min_length=4, max_length=32)
    title: str = Field(..., min_length=2, max_length=200)
    description: str = ""
    linked_bates: str = ""


class TimelineEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    event_date: str
    title: str
    description: str
    linked_bates: str


class ConflictEntryCreate(BaseModel):
    category: str = Field(..., min_length=2, max_length=80)
    opposing_claim: str = Field(..., min_length=3)
    evidence_rebuttal: str = Field(..., min_length=3)
    linked_bates: str = ""


class ConflictEntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    category: str
    opposing_claim: str
    evidence_rebuttal: str
    linked_bates: str
    status: str = "accepted"
    reason_text: str = ""


class DiscoveryItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    direction: str
    item_title: str
    category: str
    reason_text: str
    status: str
    linked_bates: str
    source_bates: str
    served_date_iso: str = ""
    response_due_iso: str = ""


class DiscoveryServeRequest(BaseModel):
    served_date_iso: str = Field(..., min_length=8, max_length=16)


class CustomDeadlineCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    due_date_iso: str = Field(..., min_length=8, max_length=16)
    source_bates: str = ""
    rule_citation: str = ""


class ClaimElementCreate(BaseModel):
    claim_title: str = Field(..., min_length=2, max_length=160)
    element_text: str = Field(..., min_length=2)
    status: Literal["proven", "partial", "missing"] = "missing"
    linked_bates: str = ""
    missing_note: str = ""


class ClaimElementUpdate(BaseModel):
    status: Literal["proven", "partial", "missing"] | None = None
    linked_bates: str | None = None
    missing_note: str | None = None


class WitnessCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    role: str = "Fact Witness"
    linked_bates: str = ""
    subpoena_status: Literal["not_issued", "issued", "served", "voluntary", "testified"] = "not_issued"
    notes: str = ""


class WitnessOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    role: str
    linked_bates: str
    subpoena_status: str
    notes: str


class WitnessUpdate(BaseModel):
    subpoena_status: Literal["not_issued", "issued", "served", "voluntary", "testified"] | None = None
    linked_bates: str | None = None
    notes: str | None = None


class ServiceProofCreate(BaseModel):
    recipient: str = Field(..., min_length=2, max_length=160)
    method: str = "USPS Certified Mail"
    tracking_number: str = ""
    date_mailed: str = ""
    date_served: str = ""
    linked_bates: str = ""
    notes: str = ""


class ServiceProofUpdate(BaseModel):
    date_served: str | None = None
    tracking_number: str | None = None
    linked_bates: str | None = None


class ServiceProofOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    recipient: str
    method: str
    tracking_number: str
    date_mailed: str
    date_served: str
    linked_bates: str
    notes: str


class ObjectionLogCreate(BaseModel):
    hearing_date: str = ""
    motion_or_objection: str = Field(..., min_length=2, max_length=220)
    ruling: Literal["sustained", "overruled", "granted", "denied", "pending"] = "pending"
    linked_bates: str = ""
    notes: str = ""


class ObjectionLogUpdate(BaseModel):
    ruling: Literal["sustained", "overruled", "granted", "denied", "pending"] | None = None
    notes: str | None = None


class ObjectionLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    hearing_date: str
    motion_or_objection: str
    ruling: str
    linked_bates: str
    notes: str


class LedgerEntryCreate(BaseModel):
    entry_type: Literal["expense", "payment_credit", "demand", "offer"] = "expense"
    entry_date: str = ""
    description: str = Field(..., min_length=2, max_length=220)
    amount_dollars: float = Field(..., ge=0)
    linked_bates: str = ""


class LedgerEntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    entry_type: str
    entry_date: str
    description: str
    amount_cents: int
    linked_bates: str


class DecisionRequest(BaseModel):
    decision: Literal["accept", "reject"]


class MediaReceiptCreate(BaseModel):
    filename: str = Field(..., min_length=1, max_length=260)
    mime_type: str = "video/mp4"
    size_bytes: int = Field(..., ge=0)
    sha256_client: str = Field(..., min_length=64, max_length=64)
    event_date: str = ""


class ClaimElementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    claim_title: str
    element_text: str
    status: str
    linked_bates: str
    missing_note: str


class JurorSeatUpdate(BaseModel):
    label: str | None = None
    notes: str | None = None
    status: JurorStatus | None = None
    strike_type: StrikeType | None = None


class JurorSeatOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    seat_number: int
    label: str
    notes: str
    status: str
    strike_type: str


class DeadlineOut(BaseModel):
    id: str
    title: str
    jurisdiction_id: str
    rule_citation: str
    basis_label: str
    served_date_iso: str | None
    due_date_iso: str | None
    due_date_display: str
    days_remaining: int | None
    adjusted_for_weekend: bool = False
    completed: bool
    is_overdue: bool
    status: str
    display_label: str


class RipenessActionOut(BaseModel):
    id: str
    title: str
    status: Literal["REQUIRED", "ONLY OPTION", "AVAILABLE", "BLOCKED", "UNRESOLVED"]
    reason: str
    rule_citation: str
    draft_template: str | None = None


class ReadinessOut(BaseModel):
    score: int  # Strictly capped 40–90 display-only
    min_bound: int = 40
    max_bound: int = 90
    disclaimer: str
    evidence_count: int
    proven_elements: int
    total_elements: int
    free_binders_remaining: int


class DeclaredEvidenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    label: str
    status: str
    matched_bates: str
    created_at: datetime


class DraftFilingOut(BaseModel):
    id: str
    option_id: str
    backend_template_id: str = ""
    title: str
    rule_citation: str = ""
    status: Literal["draft", "final", "filed"] = "draft"
    fact_bullets: list[str] = Field(default_factory=list)
    selected_exhibit_bates: list[str] = Field(default_factory=list)
    include_certificate_of_service: bool = True
    include_unsworn_declaration: bool = False
    confirmed_separate_pdf_rule: bool = False
    reviewed_at: datetime
    promoted_at: datetime | None = None


class DraftFilingCreateRequest(BaseModel):
    option_id: str = Field(..., min_length=2, max_length=64)
    backend_template_id: str = Field(default="", max_length=64)
    title: str = Field(..., min_length=2, max_length=200)
    rule_citation: str = Field(default="", max_length=200)
    fact_bullets: list[str] | None = None
    selected_exhibit_bates: list[str] | None = None
    include_certificate_of_service: bool = True
    include_unsworn_declaration: bool = False


class DraftFilingUpdateRequest(BaseModel):
    fact_bullets: list[str] | None = None
    selected_exhibit_bates: list[str] | None = None
    include_certificate_of_service: bool | None = None
    include_unsworn_declaration: bool | None = None
    confirmed_separate_pdf_rule: bool | None = None


class CaseDetailOut(BaseModel):
    id: str
    case_number: str
    title: str
    plaintiff_name: str
    defendant_name: str
    party_role: str
    proceeding_type: str = "civil_defense"
    proceeding_profile: dict = Field(default_factory=dict)
    jurisdiction_id: str
    court_name: str
    county_name: str = ""
    court_tier: str = ""
    judge_name: str
    courtroom_info: str
    language: str
    pre_suit: bool = False
    posture: str = "pre_suit"
    pipeline_stage: str = "seat"
    filer_address: str = ""
    filer_phone: str = ""
    filer_email: str = ""
    relief_band: str = ""
    answer_filed: bool
    fee_waiver_filed: bool
    discovery_open: bool
    jury_demand_filed: bool
    judgment_entered: bool
    judgment_date_iso: str | None = None
    binders_compiled_this_month: int
    intake_completed: bool = False
    byob_enabled: bool = False
    byob_bot_choice: str = ""
    byob_release_accepted: bool = False
    byob_release_accepted_at: datetime | None = None
    byob_release_version: str = ""
    readiness: ReadinessOut
    cartridge: dict
    ripeness_actions: list[RipenessActionOut]
    evidence_items: list[EvidenceItemOut]
    timeline_events: list[TimelineEventOut]
    conflicts: list[ConflictEntryOut]
    claim_elements: list[ClaimElementOut]
    jurors: list[JurorSeatOut]
    deadlines: list[DeadlineOut]
    filing_receipts: list[FilingReceiptOut] = []
    discovery_items: list[DiscoveryItemOut] = []
    witnesses: list[WitnessOut] = []
    service_proofs: list[ServiceProofOut] = []
    objection_logs: list[ObjectionLogOut] = []
    ledger_entries: list[LedgerEntryOut] = []
    declared_evidence: list[DeclaredEvidenceOut] = []
    draft_filings: list[DraftFilingOut] = []
    matrix_summary: dict = Field(default_factory=dict)
    truth: dict = Field(default_factory=dict)


class DraftRequest(BaseModel):
    template_id: Literal[
        "original_answer",
        "original_petition",
        "family_response",
        "criminal_discovery",
        "fee_waiver",
        "jury_demand",
        "exhibit_list",
        "notice_of_appeal",
    ] = "original_answer"
    include_spanish_summary: bool = True
    draft_filing_id: str | None = None


class FilingReceiptCreate(BaseModel):
    filing_title: str = Field(..., min_length=2, max_length=200)
    portal_name: str = Field(..., min_length=2, max_length=120)
    envelope_number: str = Field(..., min_length=2, max_length=120)
    milestone_flag: Literal["", "answer_filed", "fee_waiver_filed", "jury_demand_filed"] = ""
    notes: str = ""
    filed_outside_app: bool = False
    assigned_cause_number: str = Field(default="", max_length=80)


class FilingReceiptOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    filing_title: str
    portal_name: str
    envelope_number: str
    milestone_flag: str
    notes: str
    filed_at: datetime


class AuthRegisterRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=200)
    password: str = Field(..., min_length=8, max_length=128)
    display_name: str = Field(default="", max_length=120)


class AuthLoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=200)
    password: str = Field(..., min_length=1, max_length=128)


class AuthUserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    display_name: str


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: AuthUserOut


class AuthStatusOut(BaseModel):
    auth_enforced: bool
    authenticated: bool
    user_id: str
    email: str = ""
    display_name: str = ""
