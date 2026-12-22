"""Single-Source-of-Truth Gate Ladder for the Courthouse Guide (Non-UPL, Document-Truth).

Every track and sub-track defines an ordered list of gates matching `v2/shared/guide_living_map.html`.
Each gate's `passed` state is derived strictly from persisted SQLite records ("No Document, No Green"):
  - Accepted parties & facts (`Party.confirmed`, `Fact.confirmed`)
  - Computed statutory clocks (`Clock.due_date` / `DeadlineOverride`)
  - Uploaded exhibits or explicit vault deferral (`Exhibit` / `Case.vault_deferred`)
  - Filed receipts (`Filing.status == 'filed'` + `receipt_key` / `file_stamp_date`)
  - Signed Return of Service or post-filing Waiver (`ServiceEvent.return_key`)
  - Municipal `m6_state['municipal_meta']` flags

Both `GET /guide/status` and `POST /assistant` read `evaluate_guide_gates(db, case)` so the
Courthouse Guide and the app's station locks never drift out of sync.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from cf2.models import Case, CaseStatement, Clock, DeadlineOverride, Exhibit, Fact, Filing, Party, ServiceEvent


@dataclass
class GuideGate:
    id: str
    station_id: str
    title: str
    guide_says: str
    hint: str
    passed: bool
    missing: str
    handoff_line: str
    deliverables: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _snapshot(db: Session, case: Case) -> dict[str, Any]:
    """Gather all persisted truth signals for `case` in one read pass."""
    parties = list(db.scalars(select(Party).where(Party.case_id == case.id)).all())
    facts = list(db.scalars(select(Fact).where(Fact.case_id == case.id)).all())
    exhibits = list(db.scalars(select(Exhibit).where(Exhibit.case_id == case.id)).all())
    stmts = list(db.scalars(select(CaseStatement).where(CaseStatement.case_id == case.id)).all())
    filings = list(db.scalars(select(Filing).where(Filing.case_id == case.id)).all())
    svc_events = list(db.scalars(select(ServiceEvent).where(ServiceEvent.case_id == case.id)).all())
    clocks_rows = list(db.scalars(select(Clock).where(Clock.case_id == case.id)).all())
    overrides = list(db.scalars(select(DeadlineOverride).where(DeadlineOverride.case_id == case.id)).all())

    confirmed_parties = [p for p in parties if p.confirmed and (p.name or "").strip()]
    accepted_facts = [f for f in facts if f.confirmed]
    pending_cards = sum(1 for p in parties if not p.confirmed) + sum(1 for f in facts if not f.confirmed)
    clocks_count = sum(1 for c in clocks_rows if c.due_date is not None) + len(overrides)

    has_answer_clock = any(
        any(k in (c.kind or "").lower() for k in ("answer", "response", "reply", "evict_trial", "evict_5day"))
        for c in clocks_rows
    )
    filed_lead = any(f.status == "filed" and (f.receipt_key or f.file_stamp_date) for f in filings)
    return_on_file = any(bool(ev.return_key) for ev in svc_events)
    s10_action_doc_types = {
        "answer",
        "original_answer",
        "opposing_original_answer",
        "bc_response_to_civil_claim",
        "default_judgment",
        "default_judgment_motion",
        "default_judgment_packet",
    }
    has_s10_action = any(
        f.station_id == "S10"
        and f.status == "filed"
        and bool(f.receipt_key or f.file_stamp_date)
        and (f.doc_type or "").strip().lower() in s10_action_doc_types
        for f in filings
    )
    disposition_doc_types = {
        "final_judgment",
        "signed_final_judgment",
        "final_decree",
        "signed_order",
        "order_of_expunction",
        "order_of_nondisclosure",
        "dismissal_order",
        "criminal_disposition",
        "settlement",
        "nonsuit",
    }
    has_s15_judgment = any(
        f.station_id == "S15"
        and f.status == "filed"
        and (f.receipt_key or f.file_stamp_date)
        and (f.doc_type or "").strip().lower() in disposition_doc_types
        for f in filings
    )
    vault_done = len(exhibits) > 0 or bool(getattr(case, "vault_deferred", False))
    indexed_ex_ids = {st.exhibit_id for st in stmts if st.exhibit_id}
    unindexed_media = sum(
        1 for ex in exhibits if (ex.is_image or (ex.filename or "").lower().endswith(".pdf")) and ex.id not in indexed_ex_ids
    )

    m6 = dict(case.m6_state or {})
    mun_meta = dict(m6.get("municipal_meta") or {})
    mun_pending_map = dict(mun_meta.get("pending_fields") or {})
    mun_has_data = bool(mun_pending_map or mun_meta.get("ticket_confirmed") or mun_meta.get("citation_number"))
    mun_confirmed = bool(mun_meta.get("ticket_confirmed"))
    mun_due_process = bool(mun_meta.get("due_process_done"))
    mun_resolution = bool(mun_meta.get("selected_door") or mun_meta.get("resolution_path") or mun_meta.get("kit_downloaded"))

    evict_meta = dict(m6.get("eviction") or {})
    evict_sub = str(
        evict_meta.get("subtrack") or ("tenant_defense" if (case.role or "").lower() == "defendant" else "landlord_eviction")
    ).strip().lower()

    fam_sub = (case.family_subtrack or "divorce").strip().lower()
    criminal_meta = dict(m6.get("criminal") or {})
    criminal_sub = str(criminal_meta.get("subtrack") or "expunction").strip().lower()

    return {
        "parties": parties,
        "confirmed_parties": confirmed_parties,
        "facts": facts,
        "accepted_facts": accepted_facts,
        "pending_cards": pending_cards,
        "exhibits": exhibits,
        "vault_done": vault_done,
        "unindexed_media": unindexed_media,
        "clocks_rows": clocks_rows,
        "clocks_count": clocks_count,
        "has_answer_clock": has_answer_clock,
        "filed_lead": filed_lead,
        "return_on_file": return_on_file,
        "has_s10_action": has_s10_action,
        "has_s15_judgment": has_s15_judgment,
        "mun_has_data": mun_has_data,
        "mun_confirmed": mun_confirmed,
        "mun_due_process": mun_due_process,
        "mun_resolution": mun_resolution,
        "evict_meta": evict_meta,
        "evict_sub": evict_sub,
        "family_meta": dict(case.family_meta or {}),
        "incident_on": case.incident_on,
        "fam_sub": fam_sub,
        "criminal_meta": criminal_meta,
        "criminal_sub": criminal_sub,
        "criminal_subtrack_selected": bool(criminal_meta.get("subtrack_selected")),
        "role": (case.role or "").strip().lower(),
        "tier": (case.court_tier or "").strip().lower(),
        "is_bc": (case.jurisdiction or "TX").upper() == "BC",
    }


def _municipal_ladder(s: dict[str, Any]) -> list[GuideGate]:
    return [
        GuideGate(
            id="mun_intake",
            station_id="S01",
            title="Ticket Intake & Scanner",
            guide_says=(
                "Welcome to Free City Ticket Intake! Drop a photo or PDF of your ticket (top & bottom halves if long) "
                "so I can pull every field into a PENDING card before your Due Process briefing."
            ),
            hint="Free Ticket Intake · Step 1 of 4",
            passed=s["mun_has_data"],
            missing="Upload a ticket photo/PDF or enter your citation details.",
            handoff_line="Ticket scanned! Walking you to Step 2 of 4 to review your PENDING cards.",
            deliverables=["TRCP 21c PII-masked scan", "PENDING extracted field cards"],
        ),
        GuideGate(
            id="mun_review",
            station_id="S02",
            title="Review Ticket PENDING Cards",
            guide_says=(
                "Review your extracted ticket card(s) — tap ✓ Accept, ✎ Edit, or ✕ Reject "
                "before we enter the Law Library Due Process Projection Screen."
            ),
            hint="Verify Ticket · Step 2 of 4",
            passed=s["mun_confirmed"],
            missing="Confirm your extracted ticket cards (tap ✓ Accept on your citation).",
            handoff_line="Ticket confirmed! Walking you to Step 3 of 4: Law Library Due Process.",
            deliverables=["Confirmed citation record", "Appearance deadline armed in calendar.ics"],
        ),
        GuideGate(
            id="mun_due_process",
            station_id="S05",
            title="Law Library Due Process Screen",
            guide_says=(
                "Your ticket record is confirmed! Step into the Law Library Due Process Projection Screen to review your "
                "4 Texas constitutional & statutory rights (Notice, Trial, Art. 39.14 Discovery & Ability-to-Pay)."
            ),
            hint="Law Library Briefing · Step 3 of 4",
            passed=s["mun_due_process"],
            missing="Acknowledge your 4 Texas Due Process rights in the Law Library.",
            handoff_line="Due Process complete! Unlocking Step 4 of 4: your 5 Free Resolution Doors.",
            deliverables=["Anti-trap CDL / Work-Zone / Under-25 warnings"],
        ),
        GuideGate(
            id="mun_resolution",
            station_id="S08",
            title="5 Resolution Doors & Court Kit",
            guide_says=(
                "You've completed your Texas Due Process briefing! Tap any free resolution door (Deferred Disposition, "
                "Driving Safety Course, Compliance, Ability-to-Pay, or Contest) for your exact step-by-step resolution."
            ),
            hint="100% Free End-to-End Resolution Kit ($0)",
            passed=s["mun_resolution"],
            missing="Select a resolution path (Deferred, DSC, Compliance, Ability-to-Pay, or Contest).",
            handoff_line="Resolution path ready! Download your §-caption kit and .ics reminders.",
            deliverables=["00_STEP_CARD", "§-Caption Motion PDF", "Safe-Harbor Warrant Recall (Art. 45A.104)", "90d/180d .ics"],
        ),
    ]


def _eviction_ladder(s: dict[str, Any]) -> list[GuideGate]:
    sub = s["evict_sub"]
    has_facts = len(s["accepted_facts"]) > 0
    has_clocks = s["clocks_count"] > 0
    if sub == "lockout_deposit":
        return [
            GuideGate(
                id="evict_lockout_intake",
                station_id="S02",
                title="Sworn Lockout Facts (§ 92.009)",
                guide_says=(
                    "Welcome to Texas Housing & Evictions (Emergency Lockout · Tex. Prop. Code § 92.009)! "
                    "Log the lockout date, premises address, and landlord details in Housing Intake (S02) so we can prepare your Sworn Application for Writ of Reentry."
                ),
                hint="Step 1 · Sworn Lockout Facts",
                passed=has_facts or bool(s["evict_meta"].get("lockout_date")),
                missing="Accept your lockout date, premises address, and landlord facts in Housing Intake (S02).",
                handoff_line="Lockout facts confirmed! Walking you to Filing Workbench (S08) for your Ex Parte Writ.",
                deliverables=["Confirmed lockout facts"],
            ),
            GuideGate(
                id="evict_lockout_filing",
                station_id="S08",
                title="Writ of Reentry & Proposed Order",
                guide_says=(
                    "Your lockout facts are ready! Open Filing Workbench (S08) to download your Sworn Application for Writ of Reentry "
                    "AND Proposed Ex Parte Writ of Reentry (§ 92.009(c)) for immediate JP judge signature and Constable execution."
                ),
                hint="Step 2 · Ex Parte Writ (§ 92.009)",
                passed=s["filed_lead"],
                missing="Download your Writ of Reentry packet and upload your filed receipt in S08.",
                handoff_line="Writ filed! Walking you to Wall Calendar (S03) to track the 7-day hearing window.",
                deliverables=["Sworn Application for Writ of Reentry", "Proposed Ex Parte Writ of Reentry (JUDGE PRESIDING)"],
            ),
            GuideGate(
                id="evict_lockout_clocks",
                station_id="S03",
                title="7-Day Lockout Hearing Window",
                guide_says=(
                    "Your Writ of Reentry is filed! Check Wall Calendar (S03) for the Landlord's 7-day window to request a hearing (§ 92.009(e))."
                ),
                hint="Step 3 · Tex. Prop. Code § 92.009(e)",
                passed=has_clocks,
                missing="Compute your 7-day lockout hearing clock on Wall Calendar (S03).",
                handoff_line="All Housing Lockout gates complete!",
                deliverables=["7-day hearing clock (.ics)"],
            ),
        ]
    if sub == "repair_remedy":
        return [
            GuideGate(
                id="evict_repair_intake",
                station_id="S02",
                title="Condition & Written Notice (§ 92.056)",
                guide_says=(
                    "Welcome to Texas Repair & Remedy (TRCP 509 · Tex. Prop. Code § 92.056)! "
                    "Start in Housing Intake (S02) to record the health/safety condition, confirm rent was current, and log your written notice date (7-day presumption)."
                ),
                hint="Step 1 · Written Notice & Condition",
                passed=has_facts,
                missing="Accept your condition and written notice facts in Housing Intake (S02).",
                handoff_line="Timeline confirmed! Walking you to Evidence Vault (S04) for dated photos.",
                deliverables=["Repair & Remedy timeline"],
            ),
            GuideGate(
                id="evict_repair_vault",
                station_id="S04",
                title="Dated Photos & Notice Proof",
                guide_says=(
                    "Your Repair & Remedy timeline is logged! Upload dated photos of the condition and your written notice proof in Evidence Vault (S04)."
                ),
                hint="Step 2 · Dated Proof Exhibits",
                passed=s["vault_done"],
                missing="Upload dated photos / written notice in Evidence Vault (S04) or tap 'No Exhibits Yet'.",
                handoff_line="Proof ready! Walking you to Filing Workbench (S08) for your TRCP 509 Packet.",
                deliverables=["TRCP 21c redacted Bates Exhibit Binder"],
            ),
            GuideGate(
                id="evict_repair_filing",
                station_id="S08",
                title="TRCP 509 Petition & Proposed Order",
                guide_says=(
                    "Open Filing Workbench (S08) to grab your Repair & Remedy Petition (TRCP 509.2), Request for Citation (TRCP 509.4), "
                    "and Proposed Order for Repair & Remedy (§ 92.0563)."
                ),
                hint="Step 3 · Petition, Citation & Order",
                passed=s["filed_lead"],
                missing="Download your Repair & Remedy packet and upload your JP Clerk receipt in S08.",
                handoff_line="Petition filed! Walking you to Service & Citations (S09).",
                deliverables=["TRCP 509.2 Petition", "TRCP 509.4 Citation Request", "Proposed Repair Order (§ 92.0563)"],
            ),
            GuideGate(
                id="evict_repair_service",
                station_id="S09",
                title="Constable Service (TRCP 509.4)",
                guide_says="Your Repair & Remedy Petition is on file! Track Constable service (S09) and your JP hearing date on the Wall Calendar (S03).",
                hint="Step 4 · TRCP 509.4 Service",
                passed=s["return_on_file"],
                missing="Upload your signed Return of Service in S09.",
                handoff_line="Service on file! Your Repair & Remedy case is ready for the JP hearing.",
                deliverables=["Return of Service proof"],
            ),
        ]
    if sub == "squatter":
        return [
            GuideGate(
                id="evict_squatter_intake",
                station_id="S02",
                title="Ownership & Unauthorized Entry Facts",
                guide_says=(
                    "Welcome to Texas Squatter / Unauthorized Occupant Summary Disposition (SB 38 · TRCP 510 eff. Jan 1, 2026)! "
                    "Start in Housing Intake (S02) to confirm ownership/control and verify the occupant NEVER had a lease, subtenancy, family relation, or lawful entry."
                ),
                hint="Step 1 · Ownership & No Lawful Entry",
                passed=has_facts,
                missing="Accept your ownership & unauthorized-occupant facts in Housing Intake (S02).",
                handoff_line="Facts confirmed! Walking you to Wall Calendar (S03) for the 4-day Summary Disposition response clock.",
                deliverables=["Confirmed ownership & unauthorized occupancy facts"],
            ),
            GuideGate(
                id="evict_squatter_clocks",
                station_id="S03",
                title="4-Day Summary Disposition & Eligibility Guard",
                guide_says=(
                    "Open Wall Calendar (S03) to confirm the occupant had NO lease/lawful entry and arm the 4-day Summary Disposition response window "
                    "(TRCP 510 eff. Jan 1, 2026; § 24.0042 rollover)."
                ),
                hint="Step 2 · 4-Day Occupant Response Clock",
                passed=has_clocks or bool(s["evict_meta"].get("petition_filed_date")) or s["filed_lead"] or s["return_on_file"],
                missing="Confirm eligibility and set your Petition date on Wall Calendar (S03).",
                handoff_line="Eligibility & 4-day clock armed! Walking you to Filing Workbench (S08) for your Squatter Summary Disposition Packet.",
                deliverables=["Non-tenant eligibility check", "4-day summary disposition clock + .ics"],
            ),
            GuideGate(
                id="evict_squatter_filing",
                station_id="S08",
                title="Squatter Summary Disposition Packet (.zip)",
                guide_says=(
                    "Open Filing Workbench (S08) for your Sworn Eviction Petition, Sworn Motion for Summary Disposition (SB 38), "
                    "Proposed Order Granting Summary Disposition, SCRA Affidavit, and Citation Request."
                ),
                hint="Step 3 · Petition + Sworn Motion + Order",
                passed=s["filed_lead"],
                missing="Download your Squatter Summary Disposition Packet and upload your filed receipt in S08.",
                handoff_line="Filed! Walking you to Constable Service (S09).",
                deliverables=["Sworn Petition", "Sworn Motion for Summary Disposition", "Proposed Summary Disposition Order", "SCRA Affidavit", "Citation Request"],
            ),
            GuideGate(
                id="evict_squatter_service",
                station_id="S09",
                title="Constable Service (≥4 Days Before Trial)",
                guide_says="Track service in S09 — citation must be served at least 4 days before trial (another trained officer may serve if constable backlog exceeds 5 business days).",
                hint="Step 4 · ≥4 Days Before Trial",
                passed=s["return_on_file"],
                missing="Upload your signed Return of Service in S09.",
                handoff_line="Service on file! Proceed to S15 for Judgment & Writ of Possession.",
                deliverables=["Return of Service proof", "Writ of Possession clock (§ 24.0061)"],
            ),
        ]
    if sub == "tenant_defense":
        return [
            GuideGate(
                id="evict_tenant_intake",
                station_id="S02",
                title="Trial Date & Statutory Defenses",
                guide_says=(
                    "Welcome to Texas Eviction Defense (Tenant · TRCP 510 eff. Jan 1, 2026)! Start in Housing Intake (S02) to log your notice date, "
                    "JP trial date, and factual defenses (missing first-time-late Pay-or-Vacate, CARES 30-day, <4-day citation service, payment/tender, or retaliation § 92.331 — no JP counterclaims)."
                ),
                hint="Step 1 · Trial Date & Defenses",
                passed=has_facts,
                missing="Accept your Tenant defense facts in Housing Intake (S02).",
                handoff_line="Defenses logged! Walking you to Wall Calendar (S03) for TRCP 510 Trial, Citation >= 4d & 5-Day Appeal clocks.",
                deliverables=["Tenant defense timeline"],
            ),
            GuideGate(
                id="evict_tenant_clocks",
                station_id="S03",
                title="TRCP 510 Trial, 4-Day Service & 5-Day Appeal Clocks",
                guide_says=(
                    "Open Wall Calendar (S03) to verify citation service (>= 4 days before trial), JP trial window (10–21 days), "
                    "strict 5-day sworn appeal deadline, and ALL-residential rent registry deposit (TRCP 510 eff. Jan 1, 2026)."
                ),
                hint="Step 2 · 4-Day Service & 5-Day Sworn Appeal",
                passed=has_clocks,
                missing="Compute your TRCP 510 trial & 5-day appeal deadline on Wall Calendar (S03).",
                handoff_line="TRCP 510 clocks armed! Walking you to Filing Workbench (S08) for your Answer & 5-Day Sworn Appeal Packet.",
                deliverables=["5-day sworn appeal clock (TRCP 510)", "All-residential rent registry reminder (.ics)"],
            ),
            GuideGate(
                id="evict_tenant_filing",
                station_id="S08",
                title="Tenant Defense & Sworn Appeal Packet (.zip)",
                guide_says=(
                    "Open Filing Workbench (S08) for your Tenant's Eviction Answer (TRCP 510), 5-Day Sworn Appeal (good-faith defense + rent registry), "
                    "Certificate of Service (TRCP 21a), and TRCP 145 Pauper's Appeal Waiver."
                ),
                hint="Step 3 · Answer, Sworn Appeal & TRCP 145",
                passed=s["filed_lead"],
                missing="Download your Tenant Defense packet and upload your filed receipt in S08.",
                handoff_line="Answer filed! Walking you to Post-Judgment / 5-Day Appeal Door (S15).",
                deliverables=["Tenant Eviction Answer (TRCP 510)", "5-Day Sworn Appeal (TRCP 510)", "Certificate of Service (TRCP 21a)", "TRCP 145 Waiver"],
            ),
            GuideGate(
                id="evict_tenant_appeal",
                station_id="S15",
                title="5-Day Sworn Appeal & Rent Registry",
                guide_says=(
                    "Keep your strict 5-day Sworn Appeal (good-faith meritorious defense) and ALL-residential rent registry deposit ready in S15 "
                    "(TRCP 510 eff. Jan 1, 2026 — missed registry payment allows immediate Writ without a hearing)."
                ),
                hint="Step 4 · 5-Day Sworn Appeal + Registry",
                passed=s["has_s15_judgment"],
                missing="Log JP Judgment or Appeal perfection in S15 if judgment is entered.",
                handoff_line="Tenant Eviction Defense workflow complete!",
                deliverables=["TRCP 510 Trial De Novo Sworn Appeal Packet"],
            ),
        ]
    # landlord_eviction
    return [
        GuideGate(
            id="evict_ll_intake",
            station_id="S02",
            title="Lease, Rent & Notice Facts (§ 24.005)",
            guide_says=(
                "Welcome to Texas Housing & Evictions (Landlord · SB 38 / TRCP 510 eff. Jan 1, 2026)! Start in Housing Intake (S02) to log the premises, "
                "all adult lease-obligated tenants, unpaid rent, CARES 30-day status, and Notice to Pay or Vacate / Notice to Vacate date (§ 24.005)."
            ),
            hint="Step 1 · Notice & Lease Facts",
            passed=has_facts,
            missing="Accept your Landlord lease, rent, and Notice facts in Housing Intake (S02).",
            handoff_line="Lease & notice facts confirmed! Walking you to Wall Calendar (S03) Premature-Filing & Pay-or-Vacate Guard.",
            deliverables=["Confirmed Landlord/Tenant parties", "Notice delivery timeline"],
        ),
        GuideGate(
            id="evict_ll_clocks",
            station_id="S03",
            title="Notice Guard (§ 24.0042) & TRCP 510 Clocks",
            guide_says=(
                "Open Wall Calendar (S03) to verify your Notice expiration with § 24.0042 rollover (3d / lease / 30d CARES), "
                "first-time-late Pay-or-Vacate compliance (§ 24.005), 10–21 day trial window, and Day-6 Writ clock."
            ),
            hint="Step 2 · Premature-Filing & CARES Guard",
            passed=has_clocks or bool(s["evict_meta"].get("notice_to_vacate_date")) or bool(s["evict_meta"].get("petition_filed_date")) or bool(s["evict_meta"].get("notice_delivered_on")) or bool(s["evict_meta"].get("filed_on")) or s["filed_lead"] or s["return_on_file"],
            missing="Compute your Notice & TRCP 510 clocks on Wall Calendar (S03).",
            handoff_line="Notice clock verified! Walking you to Filing Workbench (S08) for your 5-PDF Landlord Packet.",
            deliverables=["Premature-filing & Pay-or-Vacate check", "TRCP 510 clocks + .ics"],
        ),
        GuideGate(
            id="evict_ll_filing",
            station_id="S08",
            title="Landlord Eviction Packet (.zip)",
            guide_says=(
                "Open Filing Workbench (S08) to download your complete Landlord Eviction Packet (.zip): Notice to Pay or Vacate / Vacate, "
                "Sworn TRCP 510 Petition, standalone SCRA Affidavit (50 U.S.C. § 3931), Citation Request, and Proposed Eviction Judgment."
            ),
            hint="Step 3 · Petition + SCRA + Citation + Judgment",
            passed=s["filed_lead"],
            missing="Download your Landlord Eviction Packet and upload your filed Petition receipt in S08.",
            handoff_line="Eviction Petition filed! Walking you to Constable Service (S09).",
            deliverables=["Notice to Pay or Vacate / Vacate", "Sworn TRCP 510 Petition", "Standalone SCRA Affidavit", "Citation Request", "Proposed Eviction Judgment"],
        ),
        GuideGate(
            id="evict_ll_service",
            station_id="S09",
            title="Constable Service (≥4 Days Before Trial)",
            guide_says=(
                "Your Eviction Petition is filed! Track Constable service in S09 — citation must be served at least 4 days before trial "
                "(TRCP 510 eff. Jan 1, 2026; another trained officer may serve if constable backlog exceeds 5 business days)."
            ),
            hint="Step 4 · ≥4 Days Before Trial",
            passed=s["return_on_file"],
            missing="Upload your signed Return of Service from the Constable in S09.",
            handoff_line="Service on file! Walking you to Evidence Vault (S04) & Writ of Possession (S15).",
            deliverables=["Return of Service proof", "Day-6 Writ of Possession clock (TRCP 510)"],
        ),
        GuideGate(
            id="evict_ll_post",
            station_id="S15",
            title="Judgment & Day-6 Writ of Possession",
            guide_says=(
                "Service is complete! After trial & judgment, a Writ of Possession may issue on Day 6 following the 5-day appeal window "
                "(or immediately without a hearing if Tenant misses a rent registry payment — TRCP 510 eff. Jan 1, 2026)."
            ),
            hint="Step 5 · Day-6 Writ / Registry Enforcement",
            passed=s["has_s15_judgment"],
            missing="Log your JP Eviction Judgment in S15 once signed.",
            handoff_line="Landlord Eviction workflow complete!",
            deliverables=["Writ of Possession clock (Tex. Prop. Code § 24.0061)"],
        ),
    ]


def _family_ladder(s: dict[str, Any]) -> list[GuideGate]:
    sub = s["fam_sub"]
    has_facts = len(s["accepted_facts"]) > 0
    has_clocks = s["clocks_count"] > 0
    if s["role"] == "defendant":
        return [
            GuideGate(
                id="fam_resp_intake",
                station_id="S02",
                title="Family Intake (Respondent · TRCP 21c)",
                guide_says=(
                    "Welcome to Texas Family & Custody (Respondent)! Start in Family Intake (S02) to log the petition you received "
                    "(minor children's names auto-redact to TRCP 21c initials)."
                ),
                hint="Step 1 · TRCP 21c Minor Shield Active",
                passed=has_facts,
                missing="Accept your Respondent facts and party cards in Family Intake (S02).",
                handoff_line="Record confirmed! Walking you to Family Clocks & 30-Day Disclosures (S03).",
                deliverables=["TRCP 21c minor-redacted record"],
            ),
            GuideGate(
                id="fam_resp_clocks",
                station_id="S03",
                title="Answer Deadline & 30d Disclosures",
                guide_says=(
                    "Open Family Wall Calendar (S03) to calculate your Monday-after-20-days Answer deadline (TRCP 99(b)), "
                    "30-day Financial Disclosures clock (TRCP 194.2(c)), and § 154.125 Support Estimator."
                ),
                hint="Step 2 · Answer & TRCP 194.2(c) Clocks",
                passed=has_clocks or s["has_answer_clock"],
                missing="Enter your service date on Wall Calendar (S03) to compute your Answer & 30d Disclosure clocks.",
                handoff_line="Answer deadline armed! Walking you to Family Filing Workbench (S08).",
                deliverables=["TRCP 99(b) Answer clock", "TRCP 194.2(c) 30d Disclosure clock", "§ 154.125 Support Summary"],
            ),
            GuideGate(
                id="fam_resp_filing",
                station_id="S08",
                title="Respondent Answer + Financial Statement (.zip)",
                guide_says=(
                    "Open Family Filing Workbench (S08) to download your Respondent's Original Answer (TRCP 92), "
                    "Financial Information Statement (TRCP 194.2(c)), and Certificate of Service (TRCP 21a)."
                ),
                hint="Step 3 · Answer + Financial Statement + COS",
                passed=s["filed_lead"],
                missing="Download your Respondent packet and upload your file-stamped Answer receipt in S08.",
                handoff_line="Answer filed! Walking you to Family Mediation & Final Orders (S11–S12).",
                deliverables=["Respondent's Original Answer", "Financial Information Statement (TRCP 194.2(c))", "Certificate of Service (TRCP 21a)"],
            ),
            GuideGate(
                id="fam_resp_mediation",
                station_id="S11",
                title="Disclosures, Mediation & Final Orders",
                guide_says="Your Respondent's Answer is on file! Serve your 30-day Financial Disclosures (TRCP 194.2(c)) and prepare for Mediation or Final Orders (S11–S12).",
                hint="Step 4 · Disclosures & Mediation",
                passed=s["has_s15_judgment"],
                missing="Complete disclosures, mediation, or log Final Decree in S15.",
                handoff_line="Family Respondent workflow complete!",
                deliverables=["Family Case Binder (.pdf)", "Mediation Worksheet"],
            ),
        ]
    if sub == "tro_po":
        return [
            GuideGate(
                id="fam_tro_intake",
                station_id="S02",
                title="Immediate & Irreparable Harm Facts",
                guide_says=(
                    "Welcome to Texas Emergency TRO & Temporary Orders (TRCP 680 · Fam. Code §§ 6.501, 105.001)! "
                    "Start in Family Intake (S02) to document immediate, irreparable harm facts (minor children auto-redact to initials)."
                ),
                hint="Step 1 · Immediate Harm Facts",
                passed=has_facts,
                missing="Accept your verified immediate-harm facts in Family Intake (S02).",
                handoff_line="Emergency facts confirmed! Walking you straight to S08 for TRO Application + Proposed TRO Order.",
                deliverables=["Sworn TRO facts (Notary/RON ready)"],
            ),
            GuideGate(
                id="fam_tro_filing",
                station_id="S08",
                title="TRO Application + Proposed TRO Order (TRCP 680)",
                guide_says=(
                    "Open Family Filing Workbench (S08) to download your verified Application for TRO AND Proposed Ex Parte TRO & Order Setting Hearing "
                    "(TRCP 680 — 14-day expiration, bond waiver under § 6.503 / § 105.001(d))."
                ),
                hint="Step 2 · TRCP 680 TRO + Proposed Order",
                passed=s["filed_lead"],
                missing="Download your TRO packet and upload your filed TRO receipt in S08.",
                handoff_line="TRO filed! Walking you to Wall Calendar (S03) for the strict 14-Day TRO Clock.",
                deliverables=["Verified TRO Application", "Proposed Ex Parte TRO & Order Setting Hearing (TRCP 680)"],
            ),
            GuideGate(
                id="fam_tro_clock",
                station_id="S03",
                title="14-Day TRO Expiration & Hearing Setting",
                guide_says="Your TRO packet is filed! Track the strict 14-day TRO expiration and Temporary Orders hearing date on Wall Calendar (S03).",
                hint="Step 3 · 14-Day Expiration Clock",
                passed=has_clocks,
                missing="Compute your 14-day TRO expiration clock on Wall Calendar (S03).",
                handoff_line="14-day TRO clock active — ready for your Temporary Orders hearing!",
                deliverables=["14-day TRCP 680 expiration reminder (.ics)"],
            ),
        ]
    fam_label = "SAPCR Custody & Support" if sub == "sapcr" else "Texas Divorce"
    return [
        GuideGate(
            id="fam_pet_intake",
            station_id="S02",
            title=f"Family Intake ({fam_label} · TRCP 21c)",
            guide_says=(
                f"Welcome to {fam_label} (Petitioner)! Start in Family Intake (S02) to log marriage/residency or children's info "
                "(minor children auto-redact to TRCP 21c initials)."
            ),
            hint="Step 1 · TRCP 21c Minor Shield Active",
            passed=has_facts,
            missing="Accept your Family facts and party cards in Family Intake (S02).",
            handoff_line="Family facts confirmed! Walking you to Family Clocks & Support Estimator (S03).",
            deliverables=["TRCP 21c minor-redacted record"],
        ),
        GuideGate(
            id="fam_pet_clocks",
            station_id="S03",
            title="60-Day Wait, § 154.125 Support & ESPO",
            guide_says=(
                "Your Family facts are on file! Next, open Family Wall Calendar (S03) to check your "
                + ("60-day Divorce wait (§ 6.702), " if sub == "divorce" else "")
                + "2025 § 154.125 ($11,700 cap) Support Estimator, and Expanded SPO (≤50 mi, § 153.3171)."
            ),
            hint="Step 2 · Clocks, Support & ESPO",
            passed=has_clocks or bool(s["family_meta"].get("petition_filed_on")) or bool(s["family_meta"].get("filing_date")) or bool(s["incident_on"]) or s["filed_lead"] or s["return_on_file"],
            missing="Compute your Family clocks & Support summary on Wall Calendar (S03).",
            handoff_line="Family clocks ready! Walking you to Evidence Vault (S04).",
            deliverables=["60-day wait clock", "§ 154.125 Guideline Support Summary", "Expanded SPO worksheet"],
        ),
        GuideGate(
            id="fam_pet_vault",
            station_id="S04",
            title="Family Evidence Vault (or Defer)",
            guide_says="Upload supporting financial/parenting exhibits in Evidence Vault (S04), or tap 'No Exhibits Yet' to proceed to filing.",
            hint="Step 3 · Exhibits or Defer",
            passed=s["vault_done"] or s["filed_lead"] or s["return_on_file"],
            missing="Upload exhibits in Evidence Vault (S04) or tap 'No Exhibits Yet'.",
            handoff_line="Evidence step complete! Walking you to Family Filing Workbench (S08).",
            deliverables=["Family Case Binder (.pdf)"],
        ),
        GuideGate(
            id="fam_pet_filing",
            station_id="S08",
            title=f"{fam_label} Departure Packet (.zip)",
            guide_says=(
                f"Open Family Filing Workbench (S08) to download your {fam_label} Departure Packet (.zip): Original Petition, "
                "TRCP 78a CIS, Citation Request, BVS VS-165 & Standing Orders Checklist, Post-Filing Waiver, Prove-Up Script, and Proposed Final Decree."
            ),
            hint="Step 4 · Petition + CIS + Decree",
            passed=s["filed_lead"],
            missing="Download your Family Departure Packet and upload your filed Petition receipt in S08.",
            handoff_line="Petition filed! Walking you to Service / Post-Filing Waiver (S09).",
            deliverables=["Original Petition", "TRCP 78a CIS", "BVS VS-165", "Post-Filing Waiver", "Prove-Up Script", "Proposed Final Decree"],
        ),
        GuideGate(
            id="fam_pet_service",
            station_id="S09",
            title="Post-Filing Waiver (§ 6.4035) or Service",
            guide_says=(
                "Your Petition is on file! Next, obtain either a Post-Filing Waiver of Service (signed ONLY AFTER filing — § 6.4035) "
                "or a signed Return of Service in S09."
            ),
            hint="Step 5 · § 6.4035 Waiver or Return",
            passed=s["return_on_file"],
            missing="Upload a Post-Filing Waiver (§ 6.4035) or signed Return of Service in S09.",
            handoff_line="Service/Waiver complete! Walking you to Prove-Up & Final Decree (S11–S12).",
            deliverables=["Valid post-filing service proof"],
        ),
        GuideGate(
            id="fam_pet_proveup",
            station_id="S11",
            title="Uncontested Prove-Up & Final Decree",
            guide_says=(
                "Service/Waiver is complete! "
                + ("Once the 60-day wait (§ 6.702) passes, use " if sub == "divorce" else "Use ")
                + "your Uncontested Prove-Up Script, Proposed Final Decree, and Family Case Binder in S11–S12."
            ),
            hint="Step 6 · Prove-Up & Final Decree",
            passed=s["has_s15_judgment"],
            missing="Log your signed Final Decree in S15 after prove-up.",
            handoff_line="Family workflow complete!",
            deliverables=["10-Point Prove-Up Script", "Proposed Final Decree", "Family Case Binder (.pdf)"],
        ),
    ]


def _civil_ladder(s: dict[str, Any]) -> list[GuideGate]:
    has_facts = len(s["accepted_facts"]) > 0
    has_clocks = s["clocks_count"] > 0
    is_bc = s["is_bc"]
    portal_name = "Court Services Online (CSO) / BC Registry" if is_bc else "eFileTexas"

    if s["role"] == "defendant":
        return [
            GuideGate(
                id="civ_def_intake",
                station_id="S02",
                title="Civil Intake (Served Papers)",
                guide_says=(
                    "Great — you're on the Defendant track. Speak, type, or drop the served Petition & Citation in Civil Intake (S02) "
                    "so we capture the parties, cause number, and service date."
                ),
                hint="Step 1 · Confirm Served Papers",
                passed=has_facts or len(s["exhibits"]) > 0,
                missing="Accept your Defendant party and served-paper facts in Civil Intake (S02).",
                handoff_line="Service facts confirmed! Walking you to Statutory Clocks (S03) for your Answer Deadline.",
                deliverables=["Confirmed Defendant record"],
            ),
            GuideGate(
                id="civ_def_clocks",
                station_id="S03",
                title="Answer Deadline Clock",
                guide_says=(
                    "You're on the Defendant track and your Answer Deadline clock isn't set yet. "
                    "Open Clocks (S03) and enter the date you were served so you know your exact due date."
                ),
                hint="Step 2 · Protects Against Default Judgment",
                passed=s["has_answer_clock"] or has_clocks,
                missing="Enter the date you were served on Wall Calendar (S03) to compute your Answer Deadline.",
                handoff_line="Answer deadline armed! Walking you to Clerk's Window (S08) for your Original Answer Packet.",
                deliverables=["TRCP 502.5 / TRCP 99(b) Answer clock + .ics"],
            ),
            GuideGate(
                id="civ_def_vault",
                station_id="S04",
                title="Evidence Vault (or Defer)",
                guide_says="Upload your defense exhibits in Evidence Vault (S04), or tap 'No Exhibits Yet' to move straight to your Answer Packet.",
                hint="Step 3 · Upload Proof or Defer",
                passed=s["vault_done"],
                missing="Upload exhibits in Evidence Vault (S04) or tap 'No Exhibits Yet'.",
                handoff_line="Evidence ready! Walking you to Clerk's Window (S08) for your Answer Packet.",
                deliverables=["TRCP 21c redacted Bates Case Binder"],
            ),
            GuideGate(
                id="civ_def_filing",
                station_id="S08",
                title="Original Answer Packet (.zip)",
                guide_says=(
                    f"Open Filing Workbench (S08) to download your §-caption Original Answer (General Denial TRCP 92, Affirmative Defenses TRCP 94) "
                    f"+ Certificate of Service (TRCP 21a) and upload your {portal_name} receipt."
                ),
                hint="Step 4 · Answer + Certificate of Service",
                passed=s["filed_lead"],
                missing="Download your Answer Packet and upload your filed Answer receipt in S08.",
                handoff_line="Answer filed — default risk cleared! Walking you to Discovery & Civil Mediation (S11–S12).",
                deliverables=["Original Answer", "Certificate of Service (TRCP 21a)", "Optional TRCP 145 Waiver"],
            ),
            GuideGate(
                id="civ_def_courtroom",
                station_id="S11",
                title="Discovery, Mediation & Exit Doors",
                guide_says="Your Answer is on file! Review Discovery, Civil Mediation (S12), or compile your updated Case Binder (.pdf) anytime.",
                hint="Step 5 · Discovery, Mediation & Trial",
                passed=s["has_s15_judgment"],
                missing="Proceed through Discovery, Mediation (S12), or log Final Judgment (S15).",
                handoff_line="Civil Defendant workflow complete!",
                deliverables=["Mediation Worksheet", "Motion Companion Bundles (.zip)", "Bates Case Binder (.pdf)"],
            ),
        ]

    # Plaintiff
    return [
        GuideGate(
            id="civ_plt_intake",
            station_id="S02",
            title="Civil Intake (Story, Parties & Ledger)",
            guide_says=(
                "Great — you're on the Plaintiff track. Speak, type, or drop your case papers in Texas Civil Intake (S02) "
                "so I can organize your timeline and damages ledger (every party card has ✎ Edit)."
            ),
            hint="Step 1 · Nothing Saves Until You Tap Accept",
            passed=has_facts,
            missing="Accept your confirmed party cards and factual timeline in Civil Intake (S02).",
            handoff_line="Timeline confirmed! Walking you to Statutory Clocks (S03).",
            deliverables=["TRCP 21c redacted timeline", "5-type damages ledger"],
        ),
        GuideGate(
            id="civ_plt_clocks",
            station_id="S03",
            title="Limitations & Pre-Suit Clocks (TRCP 4)",
            guide_says=(
                "Your facts are accepted! Open Statutory Clocks (S03) to lock in your Texas limitations and pre-suit notice deadlines "
                "before preparing your filing."
            ),
            hint="Step 2 · Limitations & Pre-Suit Clocks",
            passed=has_clocks or bool(s["family_meta"].get("petition_filed_on")) or bool(s["family_meta"].get("filing_date")) or bool(s["incident_on"]) or s["filed_lead"] or s["return_on_file"],
            missing="Compute your limitations / pre-suit notice clock on Wall Calendar (S03).",
            handoff_line="Clocks locked! Walking you to Evidence Vault (S04).",
            deliverables=["Deterministic TRCP 4 clocks + .ics"],
        ),
        GuideGate(
            id="civ_plt_vault",
            station_id="S04",
            title="Evidence Vault & Bates Binder",
            guide_says=(
                "Your timeline and clocks are ready! Step into Evidence Vault (S04) to upload your proof "
                "(or tap 'No Exhibits Yet' to move straight to your Attorney Handoff / Brief)."
            ),
            hint="Step 3 · Upload Proof or Defer",
            passed=s["vault_done"] or s["filed_lead"] or s["return_on_file"],
            missing="Upload exhibits in Evidence Vault (S04) or tap 'No Exhibits Yet'.",
            handoff_line="Evidence ready! Walking you to Clerk's Window (S08) & 6-Gate Scanner.",
            deliverables=["TRCP 21c black-box redacted Bates Case Binder (.pdf)"],
        ),
        GuideGate(
            id="civ_plt_filing",
            station_id="S08",
            title="6-Gate Scanner & Petition Packet (.zip)",
            guide_says=(
                f"Run the 6-Gate PyMuPDF Pre-Flight Scanner, download your §-caption Petition Packet (.zip) + Motion Companion Bundles, "
                f"and upload your {portal_name} receipt in S08."
            ),
            hint="Step 4 · Ordered PDFs + Printable Step Card",
            passed=s["filed_lead"],
            missing=f"Download your Petition Packet and upload your {portal_name} receipt in S08.",
            handoff_line="Petition filed! Walking you to Service of Process (S09).",
            deliverables=["Original Petition", "TRCP 78a CIS (County/District)", "Citation Request", "43 Forms + Motion Companion Bundles"],
        ),
        GuideGate(
            id="civ_plt_service",
            station_id="S09",
            title="Return of Service (TRCP 107 / 501.3)",
            guide_says="Your claim is on file! Serve the opposing party and drop your signed Return of Service in S09 so the Answer clock starts.",
            hint="Step 5 · Arms Defendant's Answer Clock",
            passed=s["return_on_file"],
            missing="Upload your signed Return of Service in S09.",
            handoff_line="Return of Service on file! Walking you to Answer & Default Fork (S10).",
            deliverables=["Signed Return of Service record"],
        ),
        GuideGate(
            id="civ_plt_fork",
            station_id="S10",
            title="Answer vs. Default Fork (S10)",
            guide_says="Service is on file! Check Clerk Window Bay 3 (S10) to log either the opposing Answer (unlocks Discovery) or a Default Judgment packet.",
            hint="Step 6 · Fork A: Answer · Fork B: Default",
            passed=s["has_s10_action"],
            missing="Log the opposing Answer (Fork A) or Default Judgment / SCRA check (Fork B) in S10.",
            handoff_line="Post-service fork resolved! Walking you to Courtroom & Civil Mediation (S11–S12).",
            deliverables=["Default Judgment 4-Doc Bundle OR Answer Fork"],
        ),
        GuideGate(
            id="civ_plt_courtroom",
            station_id="S11",
            title="Discovery, Mediation & Trial Prep",
            guide_says="Your case is moving forward cleanly! Review Discovery, Civil Mediation (S12), or compile your Trial-Ready Case Binder (.pdf).",
            hint="Step 7 · Discovery, Mediation & Trial",
            passed=s["has_s15_judgment"],
            missing="Complete Mediation (S12) or Trial (S14).",
            handoff_line="Final Judgment on file! Walking you to Post-Judgment Exit Doors (S15).",
            deliverables=["Mediation Worksheet", "Trial-Ready Case Binder (.pdf)"],
        ),
        GuideGate(
            id="civ_plt_post",
            station_id="S15",
            title="Post-Judgment Exit Doors (S15)",
            guide_says="A signed Final Judgment is on file! Open Post-Judgment Exit Doors (S15) for Appeal deadlines, New Trial, or Enforcement.",
            hint="Step 8 · Door A: Settlement · B: Appeal · C: Enforcement",
            passed=False,
            missing="Review Appeal deadlines, Settlement, or Enforcement in S15.",
            handoff_line="Civil Plaintiff workflow complete!",
            deliverables=["Post-Judgment Enforcement / Appeal (S15)"],
        ),
    ]


def _criminal_ladder(s: dict[str, Any]) -> list[GuideGate]:
    from cf2.cartridges.tx_criminal import CRIMINAL_SUBTRACKS, build_criminal_summary

    sub = s["criminal_sub"]
    if sub not in CRIMINAL_SUBTRACKS:
        sub = "expunction"
    meta = s["criminal_meta"]
    gates = [
        GuideGate(
            id="criminal_subtrack",
            station_id="S01",
            title="Select Criminal Subtrack",
            guide_says=(
                "Choose the criminal or record-clearing path that matches your paperwork. "
                "The Fifth- and Sixth-Amendment notices remain visible; do not enter self-incriminating details."
            ),
            hint="Step 1 · Choose a Criminal Subtrack",
            passed=s["criminal_subtrack_selected"],
            missing="Select a criminal subtrack in Criminal & Record-Clearing Intake.",
            handoff_line="Subtrack selected. Continue with the dates and records for that path.",
            deliverables=["Selected criminal subtrack"],
        )
    ]

    if sub == "code_cure":
        gates.append(
            GuideGate(
                id="criminal_record",
                station_id="S02",
                title="Confirm Code-Cure Facts",
                guide_says="Confirm the neutral ticket and compliance facts you want organized in this case.",
                hint="Step 2 · Accept the Relevant Record",
                passed=bool(s["accepted_facts"]),
                missing="Review and accept the relevant code-cure facts in Intake.",
                handoff_line="Facts accepted. Continue to the Evidence Vault.",
                deliverables=["User-accepted code-cure facts"],
            )
        )
    else:
        clocks = build_criminal_summary(meta, subtrack=sub).get("clocks") or []
        gates.append(
            GuideGate(
                id="criminal_clocks",
                station_id="S03",
                title="Review Criminal Timeline",
                guide_says="Enter the relevant dates to display deterministic, source-cited criminal clocks.",
                hint="Step 2 · Dates & Source-Cited Clocks",
                passed=bool(clocks),
                missing="Add the date needed for the selected path to compute its cited clock.",
                handoff_line="A cited clock is on record. Continue to the Evidence Vault.",
                deliverables=sorted({str(clock.get("rule_cite") or "") for clock in clocks if clock.get("rule_cite")}),
            )
        )

    gates.extend(
        [
            GuideGate(
                id="criminal_evidence",
                station_id="S04",
                title="Criminal Records & Evidence",
                guide_says="Upload relevant records to the Evidence Vault, or explicitly defer if you have none to add now.",
                hint="Next · Evidence Vault",
                passed=s["vault_done"],
                missing="Upload relevant records or tap 'No Exhibits Yet' in the Evidence Vault.",
                handoff_line="Evidence step recorded. Continue to the filing or counsel handoff records.",
                deliverables=["Uploaded records or explicit deferral"],
            ),
            GuideGate(
                id="criminal_filing",
                station_id="S08",
                title="Filing or Counsel Handoff Record",
                guide_says="Use the Criminal Workbench for the selected path and upload the filed receipt or resulting record.",
                hint="Next · Filing Workbench",
                passed=s["filed_lead"],
                missing="Upload a file-stamped or receipt-backed filing record in S08.",
                handoff_line="A filing record is on file. Continue to the signed outcome record.",
                deliverables=["File-stamped filing or portal receipt"],
            ),
            GuideGate(
                id="criminal_outcome",
                station_id="S15",
                title="Signed Order or Disposition Record",
                guide_says="Drop the signed order or disposition record in S15 when one is issued.",
                hint="Final Gate · Signed Court or Agency Record",
                passed=s["has_s15_judgment"],
                missing="Upload the signed order or disposition record in S15.",
                handoff_line="The signed outcome record is on file.",
                deliverables=["Signed order or disposition record"],
            ),
        ]
    )
    return gates


def evaluate_guide_gates(db: Session, case: Case) -> dict[str, Any]:
    """Evaluate the deterministic gate ladder for `case` and identify the active & next gates."""
    track = (case.track or "civil").strip().lower()
    s = _snapshot(db, case)

    if track not in ("municipal", "criminal") and not s["role"]:
        side_prompt = (
            ("Choose Landlord or Tenant (S01)", "Welcome to Texas Housing & Evictions (TRCP 510)! Tap whether you're the Landlord or Tenant to begin.")
            if track == "eviction"
            else ("Choose Petitioner or Respondent (S01)", "Welcome to Texas Family & Custody! Tap whether you're the Petitioner or Respondent to begin.")
            if track == "family"
            else ("Choose Plaintiff or Defendant (S01)", "Welcome to Texas Civil & Small Claims! Tap whether you're the Plaintiff or Defendant to begin.")
        )
        side_gate = GuideGate(
            id="choose_side_s01",
            station_id="S01",
            title=side_prompt[0],
            guide_says=side_prompt[1],
            hint="Step 1 · Select Your Side",
            passed=False,
            missing="Select your side in Station 1 Check-In to unlock your timeline.",
            handoff_line="Side selected! Walking you to your timeline.",
            deliverables=["Role & Court Tier locked"],
        )
        return {
            "track": track,
            "cold_start": False,
            "current_gate": side_gate.to_dict(),
            "next_gate": None,
            "current_gate_passed": False,
            "missing_for_gate": side_gate.missing,
            "step_index": 1,
            "step_total": 1,
            "ladder": [side_gate.to_dict()],
            "snapshot": s,
        }

    if track == "municipal":
        ladder = _municipal_ladder(s)
    elif track == "eviction":
        ladder = _eviction_ladder(s)
    elif track == "family":
        ladder = _family_ladder(s)
    elif track == "criminal":
        ladder = _criminal_ladder(s)
    else:
        ladder = _civil_ladder(s)

    first_open_idx = next((i for i, g in enumerate(ladder) if not g.passed), len(ladder) - 1)
    current_gate = ladder[first_open_idx]
    next_gate = ladder[first_open_idx + 1] if first_open_idx + 1 < len(ladder) else None
    all_passed = all(g.passed for g in ladder)

    return {
        "track": track,
        "cold_start": False,
        "current_gate": current_gate.to_dict(),
        "next_gate": next_gate.to_dict() if next_gate else None,
        "current_gate_passed": all_passed or current_gate.passed,
        "missing_for_gate": "" if all_passed else current_gate.missing,
        "step_index": first_open_idx + 1,
        "step_total": len(ladder),
        "ladder": [g.to_dict() for g in ladder],
        "snapshot": s,
    }
