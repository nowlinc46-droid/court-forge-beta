"""Foundational Gate-Document Registry for Petition Packet (S06-S08), Service Chain (S09), and Answer Packet / Fork A (S10).

Design laws:
- An example, blank, filled draft, or scanner pass is NEVER a filing.
- A node turns green ONLY from its named proof document.
- Parsed fields stay PENDING until the user explicitly confirms them.
- Texas rules/names NEVER leak into BC (BC has its own BC-primary-source registry).
- Status taxonomy: OPERATED | CLAIMED | DEFECT | UNTESTED | PLAN | STALE.
- Citations not yet verified against current tier-specific primary sources are tagged UNVERIFIED.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from cf2.models import Case, Clock, Filing, ServiceEvent

VALID_GATE_STATUSES = ("OPERATED", "CLAIMED", "DEFECT", "UNTESTED", "PLAN", "STALE")


def _tx_gates(case: Case, *, is_jp: bool, is_def: bool) -> list[dict[str, Any]]:
    fee_path = (case.fee_path or "").strip()
    return [
        # ---------------- PETITION PACKET (S06-S08) ----------------
        {
            "id": "original_petition",
            "packet": "petition",
            "title": "Original Petition",
            "requiredness": "required",
            "direction": "opposing_party" if is_def else "user_filed",
            "map_node": "S06-S08",
            "user_action": "confirm" if is_def else "fill_sign_and_drop_receipt",
            "proof": "File-stamped copy or eFileTexas portal receipt tied to Original Petition",
            "does_not_prove": "Service on the defendant",
            "clock_or_fork": "Opens S09 Citation Request",
            "upload_treatment": "Lead document (separate from administrative sheets & exhibits)",
            "rule_cite": "TRCP 502.2 (JP)" if is_jp else "TRCP 47, 79, 190 (County/District)",
            "citation_status": "verified_primary",
        },
        {
            "id": "civil_case_info_sheet",
            "packet": "petition",
            "title": "Civil Case Information Sheet",
            "requiredness": "not_applicable" if is_jp else "required_companion",
            "direction": "user_filed",
            "map_node": "S06-S08",
            "user_action": "not_needed_in_jp" if is_jp else "fill_and_upload_separately",
            "proof": "Accepted separate upload / receipt entry for Civil Case Information Sheet",
            "does_not_prove": "Filing of the Original Petition (cannot green S06-S08 alone)",
            "clock_or_fork": "None (administrative categorization only)",
            "upload_treatment": "Separate administrative upload — NOT the lead document",
            "rule_cite": "Not required in Justice Court (TRCP Part V)" if is_jp else "TRCP 78a",
            "citation_status": "verified_primary",
        },
        {
            "id": "fee_or_inability",
            "packet": "petition",
            "title": (
                "Statement of Inability to Afford Payment of Court Costs"
                if fee_path == "fee_waiver"
                else "Filing-Fee Payment OR Statement of Inability to Afford Payment of Court Costs"
            ),
            "requiredness": "one_path_required",
            "direction": "user_filed",
            "map_node": "S06-S08",
            "user_action": "sign_and_drop_inability_statement" if fee_path == "fee_waiver" else "pay_fee_or_select_inability",
            "proof": (
                "Filed sworn Statement of Inability signed by user"
                if fee_path == "fee_waiver"
                else "Payment receipt OR filed sworn Statement of Inability (one path required)"
            ),
            "does_not_prove": "Filing of the Original Petition by itself",
            "clock_or_fork": "Satisfies court cost prerequisite",
            "upload_treatment": "Payment account or separate Statement of Inability filing",
            "rule_cite": "TRCP 502.3 (JP — verify current form)" if is_jp else "TRCP 145 (County/District — verify current form)",
            "citation_status": "UNVERIFIED",
        },
        {
            "id": "petition_exhibits",
            "packet": "petition",
            "title": "Petition Exhibits",
            "requiredness": "optional",
            "direction": "user_filed",
            "map_node": "S06-S08",
            "user_action": "drop_redacted_attachments_if_referenced",
            "proof": "Separate uploaded exhibit file(s) tied to Petition (distinct from S04 Vault & S14 Trial)",
            "does_not_prove": "Filing of Petition or trial admission",
            "clock_or_fork": "None",
            "upload_treatment": "Separate uploads / filing codes where portal requires; TRCP 21c redacted",
            "rule_cite": "TRCP 59; TRCP 21c redaction",
            "citation_status": "verified_primary",
        },
        # ---------------- SERVICE CHAIN (S09 — 3 DISTINCT STATES) ----------------
        {
            "id": "citation_request",
            "packet": "service",
            "title": "Citation Request",
            "requiredness": "required",
            "direction": "user_filed",
            "map_node": "S09",
            "user_action": "request",
            "proof": "User-logged citation issuance request (creates waiting state only)",
            "does_not_prove": "Service on defendant, Answer clock start, or Default eligibility",
            "clock_or_fork": "Waiting state for court-issued citation",
            "upload_treatment": "Optional service request in portal envelope or clerk counter request",
            "rule_cite": "TRCP 501.1 (JP)" if is_jp else "TRCP 99 (County/District)",
            "citation_status": "verified_primary",
        },
        {
            "id": "issued_citation",
            "packet": "service",
            "title": "Issued Citation + Service Copy of Petition",
            "requiredness": "required",
            "direction": "incoming_served" if is_def else "court_issued",
            "map_node": "S09",
            "user_action": "drop_and_confirm_pending" if is_def else "receive_and_dispatch_for_service",
            "proof": "Court-issued Citation + Petition copy uploaded (Defendant confirms caption/cause/date PENDING)",
            "does_not_prove": "That delivery/service actually happened (Plaintiff side)",
            "clock_or_fork": "Defendant confirms service date PENDING; Plaintiff dispatches to constable/server",
            "upload_treatment": "Court-issued PDF + Petition copy",
            "rule_cite": "TRCP 501.1 (JP)" if is_jp else "TRCP 99",
            "citation_status": "verified_primary",
        },
        {
            "id": "return_of_service",
            "packet": "service",
            "title": "Return of Service",
            "requiredness": "required",
            "direction": "court_issued",
            "map_node": "S09",
            "user_action": "drop_proof",
            "proof": "Signed Return of Service by authorized server/constable/clerk",
            "does_not_prove": "Answer filed",
            "clock_or_fork": "Greens S09; arms Answer clock & later Default-fork eligibility",
            "upload_treatment": "Separate proof filing in court record (never substitute mail or portal receipt)",
            "rule_cite": "TRCP 501.3 (JP)" if is_jp else "TRCP 107",
            "citation_status": "verified_primary",
        },
        # ---------------- ANSWER PACKET / FORK A (S10) ----------------
        {
            "id": "original_answer",
            "packet": "answer",
            "title": "Original Answer",
            "requiredness": "required",
            "direction": "user_filed" if is_def else "opposing_party",
            "map_node": "S10",
            "user_action": "fill_sign_and_drop_receipt" if is_def else "drop_and_confirm_pending",
            "proof": (
                "File-stamped copy or portal receipt for Original Answer"
                if is_def
                else "Dropped opposing Original Answer, parsed PENDING and user-confirmed"
            ),
            "does_not_prove": "Judgment or settlement",
            "clock_or_fork": "Greens Fork A, clears/moots Default risk, unlocks S11-S15",
            "upload_treatment": "Lead responsive pleading",
            "rule_cite": "TRCP 502.5 (JP)" if is_jp else "TRCP 92, 93, 94",
            "citation_status": "verified_primary",
        },
        {
            "id": "counterclaim",
            "packet": "answer",
            "title": "Counterclaim / Cross-Claim",
            "requiredness": "conditional",
            "direction": "user_filed" if is_def else "opposing_party",
            "map_node": "S10",
            "user_action": "mark_contained_or_upload_separate",
            "proof": "Confirmed counterclaim (contained_in_answer OR separate filed pleading); isolated ledger",
            "does_not_prove": "Plaintiff damages (must never merge into plaintiff ledger)",
            "clock_or_fork": "Creates opposing claim branch & response obligation (clock rule UNVERIFIED)",
            "upload_treatment": "Contained inside Answer OR separate upload",
            "rule_cite": "TRCP 97 (verify tier-specific response deadline)",
            "citation_status": "UNVERIFIED",
        },
        {
            "id": "jury_demand",
            "packet": "answer",
            "title": "Jury Demand / Request",
            "requiredness": "conditional",
            "direction": "user_filed" if is_def else "opposing_party",
            "map_node": "S10",
            "user_action": "file_written_request_and_fee",
            "proof": "Written jury request + fee payment or inability arrangement (mentioning 'jury' in intake never counts)",
            "does_not_prove": "Trial date set",
            "clock_or_fork": "Sets trial mode to Jury; tracks 14d JP / 30d Cty-Dist deadline",
            "upload_treatment": "In pleading OR separate written request",
            "rule_cite": "TRCP 504.1 (JP)" if is_jp else "TRCP 216 (County/District)",
            "citation_status": "verified_primary",
        },
        {
            "id": "certificate_of_service",
            "packet": "answer",
            "title": "Certificate of Service",
            "requiredness": "conditional",
            "direction": "user_filed" if is_def else "opposing_party",
            "map_node": "S10",
            "user_action": "include_in_pleading_or_upload",
            "proof": "Certificate recording who was served, date, and TRCP 21a method (distinct from Return of Service)",
            "does_not_prove": "Initial citation service",
            "clock_or_fork": "Companion proof on served pleading",
            "upload_treatment": "Contained inside Answer/Counterclaim OR separate proof document",
            "rule_cite": "TRCP 21a(e)",
            "citation_status": "verified_primary",
        },
        {
            "id": "initial_disclosures_clock",
            "packet": "answer",
            "title": "Initial Disclosures Clock (Spawned -> S11)",
            "requiredness": "triggered",
            "direction": "court_rule_clock",
            "map_node": "S11",
            "user_action": "wait_and_exchange_by_deadline",
            "proof": "Triggered automatically by confirmed Fork A Answer (NOT an Answer attachment)",
            "does_not_prove": "Fork A completion (the Answer does that)",
            "clock_or_fork": (
                "JP: No automatic disclosures; TRCP 500.9 judge-leave governs"
                if is_jp
                else "Spawns 30-day Initial Disclosures clock feeding S11 Discovery (check exemptions)"
            ),
            "upload_treatment": "Exchanged between parties (not filed with Answer)",
            "rule_cite": "TRCP 500.9 (JP)" if is_jp else "TRCP 194.2 (verify current exemptions)",
            "citation_status": "UNVERIFIED" if not is_jp else "verified_primary",
        },
    ]


def _bc_gates(case: Case, *, is_def: bool) -> list[dict[str, Any]]:
    """British Columbia foundational gate-document rows from BC primary sources (zero Texas leakage)."""
    return [
        {
            "id": "bc_notice_of_civil_claim",
            "packet": "petition",
            "title": "Notice of Civil Claim (Form 1)",
            "requiredness": "required",
            "direction": "opposing_party" if is_def else "user_filed",
            "map_node": "S06-S08",
            "user_action": "confirm" if is_def else "transfer_to_official_form_and_drop_cso_receipt",
            "proof": "Filed official BCSC Form 1 / CSO filing receipt (Drafting Worksheet never qualifies)",
            "does_not_prove": "Personal service on Defendant",
            "clock_or_fork": "Opens S09 Personal Service",
            "upload_treatment": "Lead official prescribed BCSC Form 1 in CSO",
            "rule_cite": "BCSC Civil Rules, Rule 3-1",
            "citation_status": "verified_primary",
        },
        {
            "id": "bc_fee_or_indigent",
            "packet": "petition",
            "title": "CSO Filing Fee OR Indigent Status Order (Form 79 / Rule 20-5)",
            "requiredness": "one_path_required",
            "direction": "user_filed",
            "map_node": "S06-S08",
            "user_action": "pay_cso_fee_or_obtain_indigent_order",
            "proof": "CSO payment receipt OR entered Indigent Status Order",
            "does_not_prove": "Filing of Form 1 by itself",
            "clock_or_fork": "Satisfies BCSC registry fee requirement",
            "upload_treatment": "CSO payment or separate Rule 20-5 application",
            "rule_cite": "BCSC Civil Rules, Rule 20-5 (verify current form)",
            "citation_status": "UNVERIFIED",
        },
        {
            "id": "bc_service_packet",
            "packet": "service",
            "title": "Filed Notice of Civil Claim (Service Copy)",
            "requiredness": "required",
            "direction": "incoming_served" if is_def else "court_issued",
            "map_node": "S09",
            "user_action": "drop_and_confirm_pending" if is_def else "arrange_personal_service",
            "proof": "Registry-stamped Form 1 copy ready for personal service",
            "does_not_prove": "Personal service completed",
            "clock_or_fork": "Dispatched for personal service under Rule 4-3",
            "upload_treatment": "Stamped Form 1 copy",
            "rule_cite": "BCSC Civil Rules, Rule 4-3",
            "citation_status": "verified_primary",
        },
        {
            "id": "bc_affidavit_of_service",
            "packet": "service",
            "title": "Affidavit of Personal Service (Form 15)",
            "requiredness": "required",
            "direction": "court_issued",
            "map_node": "S09",
            "user_action": "drop_proof",
            "proof": "Sworn Form 15 Affidavit of Personal Service",
            "does_not_prove": "Response filed",
            "clock_or_fork": "Greens S09; arms 21d/35d/49d Response clock under Rule 3-3(3)(a)",
            "upload_treatment": "Separate sworn proof document",
            "rule_cite": "BCSC Civil Rules, Rule 4-6; Rule 3-3(3)(a)",
            "citation_status": "verified_primary",
        },
        {
            "id": "bc_response_to_civil_claim",
            "packet": "answer",
            "title": "Response to Civil Claim (Form 2)",
            "requiredness": "required",
            "direction": "user_filed" if is_def else "opposing_party",
            "map_node": "S10",
            "user_action": "transfer_and_drop_cso_receipt" if is_def else "drop_and_confirm_pending",
            "proof": "Filed official Form 2 / CSO receipt (or confirmed opposing Form 2)",
            "does_not_prove": "Judgment",
            "clock_or_fork": "Greens Fork A, clears Rule 3-8 default risk, unlocks S11-S15",
            "upload_treatment": "Lead responsive pleading in CSO",
            "rule_cite": "BCSC Civil Rules, Rule 3-3",
            "citation_status": "verified_primary",
        },
        {
            "id": "bc_counterclaim",
            "packet": "answer",
            "title": "Counterclaim (Form 3)",
            "requiredness": "conditional",
            "direction": "user_filed" if is_def else "opposing_party",
            "map_node": "S10",
            "user_action": "mark_contained_or_upload_separate",
            "proof": "Filed Form 3 Counterclaim (isolated from Plaintiff damages ledger)",
            "does_not_prove": "Plaintiff damages",
            "clock_or_fork": "Creates Counterclaim response obligation (Rule 3-4)",
            "upload_treatment": "Separate prescribed Form 3 filing",
            "rule_cite": "BCSC Civil Rules, Rule 3-4",
            "citation_status": "verified_primary",
        },
        {
            "id": "bc_jury_notice",
            "packet": "answer",
            "title": "Notice Requiring Trial by Jury (Form 47)",
            "requiredness": "conditional",
            "direction": "user_filed" if is_def else "opposing_party",
            "map_node": "S10",
            "user_action": "file_form_47_if_elected",
            "proof": "Filed Form 47 Notice Requiring Trial by Jury",
            "does_not_prove": "Trial date set",
            "clock_or_fork": "Elects jury trial under Rule 12-6",
            "upload_treatment": "Separate filing (not required with Form 2)",
            "rule_cite": "BCSC Civil Rules, Rule 12-6 (verify deadlines)",
            "citation_status": "UNVERIFIED",
        },
        {
            "id": "bc_form22_disclosures_clock",
            "packet": "answer",
            "title": "Form 22 List of Documents Clock (35d -> S11)",
            "requiredness": "triggered",
            "direction": "court_rule_clock",
            "map_node": "S11",
            "user_action": "wait_and_serve_form_22",
            "proof": "Triggered automatically after pleading period ends (NOT a Form 2 attachment)",
            "does_not_prove": "Fork A completion",
            "clock_or_fork": "Spawns 35-day Form 22 List of Documents clock feeding S11 Discovery",
            "upload_treatment": "Served on opposing parties under Rule 7-1(1) (not filed with Form 2)",
            "rule_cite": "BCSC Civil Rules, Rule 7-1(1)",
            "citation_status": "verified_primary",
        },
    ]


def _tx_family_gates(case: Case, *, is_def: bool) -> list[dict[str, Any]]:
    subtrack = (case.family_subtrack or "divorce").strip().lower()
    fee_path = (case.fee_path or "").strip()
    pet_title = (
        "Original Petition in SAPCR (Custody / Support)"
        if subtrack == "sapcr"
        else ("Application for TRO / Protective Order" if subtrack == "tro_po" else "Original Petition for Divorce")
    )
    return [
        {
            "id": "original_petition",
            "packet": "petition",
            "title": pet_title,
            "requiredness": "required",
            "direction": "opposing_party" if is_def else "user_filed",
            "map_node": "S06-S08",
            "user_action": "confirm" if is_def else "fill_sign_and_drop_receipt",
            "proof": "File-stamped copy or eFileTexas portal receipt tied to Original Petition (minor initials only — TRCP 21c)",
            "does_not_prove": "Service on Respondent or satisfaction of 60-day Divorce wait",
            "clock_or_fork": "Starts 60-day Divorce waiting period (§ 6.702) & opens S09 Service / Waiver",
            "upload_treatment": "Lead document (separate from CIS & Standing Orders)",
            "rule_cite": "Tex. Fam. Code § 6.402 / § 102.008; TRCP 21c",
            "citation_status": "verified_primary",
        },
        {
            "id": "civil_case_info_sheet",
            "packet": "petition",
            "title": "Civil Case Information Sheet (Family)",
            "requiredness": "required_companion",
            "direction": "user_filed",
            "map_node": "S06-S08",
            "user_action": "fill_and_upload_separately",
            "proof": "Accepted separate upload / receipt entry for Civil Case Information Sheet",
            "does_not_prove": "Filing of the Original Petition",
            "clock_or_fork": "Administrative categorization (District / County Family Clerk)",
            "upload_treatment": "Separate administrative upload — NOT the lead document",
            "rule_cite": "TRCP 78a",
            "citation_status": "verified_primary",
        },
        {
            "id": "county_standing_orders",
            "packet": "petition",
            "title": "County Standing Orders (Mandatory Attachment)",
            "requiredness": "required_companion",
            "direction": "court_issued",
            "map_node": "S06-S08",
            "user_action": "attach_county_standing_order",
            "proof": "County Standing Orders attached to Petition & served with Citation",
            "does_not_prove": "Service on Respondent",
            "clock_or_fork": "Preserves marital property & children's status quo automatically",
            "upload_treatment": "Attach to Petition per local District Clerk rules",
            "rule_cite": "Local Texas Family District Court Standing Orders",
            "citation_status": "verified_primary",
        },
        {
            "id": "fee_or_inability",
            "packet": "petition",
            "title": (
                "Statement of Inability to Afford Payment of Court Costs"
                if fee_path == "fee_waiver"
                else "Filing-Fee Payment OR Statement of Inability (TRCP 145)"
            ),
            "requiredness": "one_path_required",
            "direction": "user_filed",
            "map_node": "S06-S08",
            "user_action": "sign_and_drop_inability_statement" if fee_path == "fee_waiver" else "pay_fee_or_select_inability",
            "proof": "Payment receipt OR filed sworn Statement of Inability",
            "does_not_prove": "Filing of the Original Petition",
            "clock_or_fork": "Satisfies District Clerk cost prerequisite",
            "upload_treatment": "Payment account or separate Statement of Inability filing",
            "rule_cite": "TRCP 145",
            "citation_status": "verified_primary",
        },
        {
            "id": "return_of_service",
            "packet": "service",
            "title": "Return of Service OR Post-Filing Waiver of Service (§ 6.4035)",
            "requiredness": "required",
            "direction": "court_issued",
            "map_node": "S09",
            "user_action": "drop_proof",
            "proof": "Signed Return of Service (TRCP 107) OR sworn Waiver signed AFTER Petition filing (§ 6.4035)",
            "does_not_prove": "Answer filed or 60-day Divorce wait complete",
            "clock_or_fork": "Greens S09; arms Respondent Answer clock (TRCP 99(b)) or Fork B Agreed path",
            "upload_treatment": "Separate proof filing (pre-filing Waivers are legally void)",
            "rule_cite": "TRCP 107; Tex. Fam. Code § 6.4035",
            "citation_status": "verified_primary",
        },
        {
            "id": "original_answer",
            "packet": "answer",
            "title": "Respondent's Original Answer (Family)",
            "requiredness": "required",
            "direction": "user_filed" if is_def else "opposing_party",
            "map_node": "S10",
            "user_action": "fill_sign_and_drop_receipt" if is_def else "drop_and_confirm_pending",
            "proof": "File-stamped Respondent's Original Answer on record",
            "does_not_prove": "Temporary Orders or Final Decree",
            "clock_or_fork": "Moots Default; spawns 30-day TRCP 194.2(c) Mandatory Financial Disclosures",
            "upload_treatment": "Lead Answer filing in existing cause number",
            "rule_cite": "TRCP 92; TRCP 194.2(c)",
            "citation_status": "verified_primary",
        },
        {
            "id": "initial_disclosures_clock",
            "packet": "answer",
            "title": "Mandatory Family Financial Disclosures (30d -> S11)",
            "requiredness": "triggered",
            "direction": "court_rule_clock",
            "map_node": "S11",
            "user_action": "wait_and_exchange_financial_disclosures",
            "proof": "Triggered automatically 30 days after first Answer (TRCP 194.2(c))",
            "does_not_prove": "Fork A completion",
            "clock_or_fork": "Spawns 30-day Family Financial Disclosure clock (2 yrs tax returns, pay stubs, property)",
            "upload_treatment": "Served on opposing party (not filed as lead pleading)",
            "rule_cite": "TRCP 194.2(c)",
            "citation_status": "verified_primary",
        },
    ]


def evaluate_packet_gates(db: Session, case: Case) -> list[dict[str, Any]]:
    """Return every foundational gate-document row with live proof state & status taxonomy."""
    jur = (case.jurisdiction or "TX").upper()
    is_bc = jur == "BC"
    is_family = (case.track or "civil").lower() == "family"
    is_jp = (case.court_tier or "county").lower() == "jp"
    is_def = (case.role or "plaintiff").lower() == "defendant"

    if is_bc:
        rows = _bc_gates(case, is_def=is_def)
    elif is_family:
        rows = _tx_family_gates(case, is_def=is_def)
    else:
        rows = _tx_gates(case, is_jp=is_jp, is_def=is_def)

    filings = list(db.scalars(select(Filing).where(Filing.case_id == case.id)).all())
    service_events = list(db.scalars(select(ServiceEvent).where(ServiceEvent.case_id == case.id)).all())
    clocks_rows = list(db.scalars(select(Clock).where(Clock.case_id == case.id)).all())

    m6 = case.m6_state or {}
    pkt_docs = m6.get("packet_docs") or {}
    svc_chain = m6.get("service_chain") or {}
    ans_pkt = m6.get("answer_packet") or {}

    petition_filed = any(
        f.status == "filed"
        and (f.doc_type or "").lower() in {"petition", "original_petition", "bc_notice_of_civil_claim"}
        and (bool(f.receipt_key) or bool(f.file_stamp_date))
        for f in filings
    )
    answer_filed = any(
        f.status == "filed"
        and (f.doc_type or "").lower() in {"answer", "original_answer", "opposing_original_answer", "bc_response_to_civil_claim"}
        and (bool(f.receipt_key) or bool(f.file_stamp_date))
        for f in filings
    )
    return_on_file = any(bool(ev.return_key) for ev in service_events)
    disclosures_clock = any(
        c.station_id == "S11" and c.kind in ("disclosures", "bc_list_of_documents")
        for c in clocks_rows
    )

    out: list[dict[str, Any]] = []
    for spec in rows:
        gid = spec["id"]
        satisfied = False
        state_detail = "Not yet provided"
        status = "UNTESTED"

        if gid in ("original_petition", "bc_notice_of_civil_claim"):
            satisfied = petition_filed
            status = "OPERATED" if satisfied else "UNTESTED"
            state_detail = "File-stamped / receipt on record" if satisfied else "Waiting for petition filing receipt or file-stamped copy"
        elif gid == "civil_case_info_sheet":
            if is_jp:
                satisfied = True
                status = "OPERATED"
                state_detail = "Not required in Texas Justice Court"
            else:
                doc = pkt_docs.get("civil_case_info_sheet")
                satisfied = bool(doc)
                status = "OPERATED" if satisfied else "UNTESTED"
                state_detail = f"Uploaded ({doc.get('filename')})" if doc else "Upload Civil Case Information Sheet separately (cannot green Petition alone)"
        elif gid in ("fee_or_inability", "bc_fee_or_indigent"):
            fee_doc = pkt_docs.get("fee_receipt") or pkt_docs.get("inability_statement")
            if fee_doc:
                satisfied = True
                status = "OPERATED"
                state_detail = f"Proof on file ({fee_doc.get('filename')})"
            elif case.fee_path in ("pay_fee", "fee_waiver"):
                satisfied = False
                status = "CLAIMED"
                state_detail = (
                    "Selected Statement of Inability — drop signed/filed copy to record proof"
                    if case.fee_path == "fee_waiver"
                    else "Selected Pay Filing Fee — drop payment receipt to record proof"
                )
            else:
                status = "UNTESTED"
                state_detail = "Choose filing fee payment OR Statement of Inability"
        elif gid in ("petition_exhibits", "bc_claim_attachments"):
            ex_list = pkt_docs.get("petition_exhibits") or []
            satisfied = bool(ex_list)
            status = "OPERATED" if satisfied else "UNTESTED"
            state_detail = (
                f"{len(ex_list)} petition exhibit attachment(s) on file (separate from S04 Vault & S14 Trial)"
                if ex_list
                else "Optional — attach only if expressly referenced in Petition"
            )
        elif gid == "citation_request":
            req_on = svc_chain.get("citation_requested_on")
            satisfied = bool(req_on)
            status = "OPERATED" if satisfied else "UNTESTED"
            state_detail = f"Requested on {req_on} (waiting for court-issued citation; does NOT arm Answer clock)" if req_on else "Request citation issuance from clerk after filing"
        elif gid in ("issued_citation", "bc_service_packet"):
            iss = svc_chain.get("issued_citation")
            if iss:
                confirmed = bool(iss.get("confirmed", True))
                satisfied = confirmed
                status = "OPERATED" if confirmed else "CLAIMED"
                state_detail = (
                    f"Issued copy on record ({iss.get('filename')})"
                    if confirmed
                    else f"PENDING confirmation ({iss.get('filename')}) — confirm caption/cause/date"
                )
            else:
                status = "UNTESTED"
                state_detail = "Drop court-issued Citation + Petition copy (does NOT prove service)"
        elif gid in ("return_of_service", "bc_affidavit_of_service"):
            satisfied = return_on_file
            status = "OPERATED" if satisfied else "UNTESTED"
            state_detail = "Signed Return / Affidavit of Service on file — Answer clock armed" if satisfied else "Waiting for signed Return of Service (only proof that greens S09)"
        elif gid in ("original_answer", "bc_response_to_civil_claim"):
            pending_ans = ans_pkt.get("pending_answer")
            if answer_filed:
                satisfied = True
                status = "OPERATED"
                state_detail = "Confirmed filed Answer on record — Default mooted, S11-S15 unlocked"
            elif pending_ans:
                satisfied = False
                status = "CLAIMED"
                state_detail = f"PENDING confirmation ({pending_ans.get('filename')}) — confirm to green Fork A"
            else:
                status = "UNTESTED"
                state_detail = "Waiting for filed & confirmed Original Answer"
        elif gid in ("counterclaim", "bc_counterclaim"):
            mode = ans_pkt.get("counterclaim_mode", "none")
            if mode in ("contained_in_answer", "separate_upload"):
                satisfied = True
                status = "OPERATED"
                amt = ans_pkt.get("counterclaim_amount")
                amt_txt = f" · ${float(amt):,.2f} (isolated from plaintiff ledger)" if amt is not None else ""
                state_detail = f"Active ({mode}){amt_txt}"
            else:
                status = "UNTESTED"
                state_detail = "Conditional — not asserted"
        elif gid in ("jury_demand", "bc_jury_notice"):
            j_mode = ans_pkt.get("jury_demand_mode", "none")
            if j_mode in ("in_pleading", "separate_upload"):
                satisfied = True
                status = "OPERATED"
                state_detail = f"Written jury demand logged ({j_mode})"
            else:
                status = "UNTESTED"
                state_detail = "Conditional — no written jury demand filed"
        elif gid == "certificate_of_service":
            c_mode = ans_pkt.get("certificate_of_service_mode", "none")
            if c_mode in ("included_in_pleading", "separate_upload"):
                satisfied = True
                status = "OPERATED"
                state_detail = f"Certificate of Service recorded ({c_mode}; distinct from Return of Service)"
            else:
                status = "UNTESTED"
                state_detail = "Companion proof required when serving pleadings on opposing party"
        elif gid in ("initial_disclosures_clock", "bc_form22_disclosures_clock"):
            if disclosures_clock:
                satisfied = True
                status = "OPERATED"
                state_detail = "Clock armed on S11 Discovery calendar (spawned by Fork A)"
            elif not is_bc and is_jp:
                satisfied = True
                status = "OPERATED"
                state_detail = "Justice Court: no automatic disclosures (TRCP 500.9 judge-leave governs)"
            else:
                status = "UNTESTED"
                state_detail = "Spawns automatically when Fork A Answer is confirmed (not an Answer attachment)"

        out.append({
            **spec,
            "satisfied": satisfied,
            "status": status,
            "state_detail": state_detail,
        })
    return out
