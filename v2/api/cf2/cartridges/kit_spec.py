"""Cartridge-owned KitSpec definitions (Texas — Housing, Family, Civil, Municipal).

Architecture rules:
- Document-Truth stays authoritative ("No Document, No Green"): KitSpec defines
  *requirements* (intake questions, calendar actions, packet docs, filing hints),
  never case progress.
- Deterministic statutory math & defect checks remain in tested Python modules
  (clocks.py, tx_eviction.py, tx_family.py, tx_municipal.py).
- Pricing & Whop checkout remain per Track (4 products), not per Kit.
"""
from __future__ import annotations

from typing import Any

from cf2 import departure_packet
from cf2.models import Case


def _eviction_kit_spec(case: Case) -> dict[str, Any]:
    ev_meta = dict((case.m6_state or {}).get("eviction") or {})
    role = (case.role or "").lower()
    sub = str(ev_meta.get("subtrack") or ("tenant_defense" if role == "defendant" else "landlord_eviction")).strip().lower()
    if sub not in ("landlord_eviction", "tenant_defense", "squatter", "repair_remedy", "lockout_deposit"):
        sub = "landlord_eviction"

    sub_labels = {
        "landlord_eviction": "Landlord Eviction (SB 38 / TRCP 510)",
        "squatter": "Squatter / Unauthorized Occupant (4d Summary)",
        "tenant_defense": "Tenant Eviction Defense & 5-Day Sworn Appeal",
        "repair_remedy": "Tenant Repair & Remedy (7-Day Rule)",
        "lockout_deposit": "Unlawful Lockout / Security Deposit",
    }

    # Step 1: Side
    step1 = {
        "step": 1,
        "title": "1. Who are you in this Texas housing matter?",
        "mode": "pick_advance",
        "choices": [
            {
                "id": "landlord",
                "icon": "🏠",
                "label": "I am the Landlord / Owner",
                "sublabel": "Eviction Notice, JP Petition, or Squatter Summary",
                "active": role == "plaintiff",
                "s01_patch": {"role": "plaintiff", "court_tier": "jp", "unlock_prep": True},
                "eviction_patch": {"subtrack": "landlord_eviction"},
                "next_step": 2,
            },
            {
                "id": "tenant",
                "icon": "🛡️",
                "label": "I am the Tenant",
                "sublabel": "Eviction Defense, 5-Day Appeal, Repair, or Lockout",
                "active": role == "defendant",
                "s01_patch": {"role": "defendant", "court_tier": "jp", "unlock_prep": True},
                "eviction_patch": {"subtrack": "tenant_defense"},
                "next_step": 2,
            },
        ],
    }

    # Step 2: Branches by side
    if role == "defendant":
        step2 = {
            "step": 2,
            "title": "2. What happened? (Pick the one that fits best)",
            "mode": "pick_advance",
            "choices": [
                {
                    "id": "tenant_defense",
                    "icon": "📄",
                    "label": "Facing Eviction / Citation",
                    "sublabel": "Answer, defect check & 5-day sworn appeal",
                    "active": sub == "tenant_defense",
                    "eviction_patch": {"subtrack": "tenant_defense"},
                    "next_step": 3,
                },
                {
                    "id": "repair_remedy",
                    "icon": "🔧",
                    "label": "Health / Safety Repair Issue",
                    "sublabel": "7-day notice & TRCP 509 Repair Petition",
                    "active": sub == "repair_remedy",
                    "eviction_patch": {"subtrack": "repair_remedy"},
                    "next_step": 3,
                },
                {
                    "id": "lockout_deposit",
                    "icon": "🔑",
                    "label": "Locked Out / Deposit Held",
                    "sublabel": "Ex Parte Writ of Reentry or 30-day deposit",
                    "active": sub == "lockout_deposit",
                    "eviction_patch": {"subtrack": "lockout_deposit"},
                    "next_step": 3,
                },
            ],
        }
    else:
        step2 = {
            "step": 2,
            "title": "2. Do you have a written Lease?",
            "mode": "pick_advance",
            "choices": [
                {
                    "id": "written_lease",
                    "icon": "📄",
                    "label": "Yes — Written Lease",
                    "sublabel": "Drop your lease next to auto-extract rent, deposit & notice days (TRCP 510)",
                    "active": sub == "landlord_eviction" and ev_meta.get("has_written_lease") is True,
                    "eviction_patch": {"subtrack": "landlord_eviction", "ground": "nonpayment", "had_lawful_entry": True, "has_written_lease": True},
                    "next_step": 3,
                },
                {
                    "id": "oral_lease",
                    "icon": "🤝",
                    "label": "No — Verbal / Month-to-Month Tenant",
                    "sublabel": "Tenant had permission without a written lease (standard 3-Day Notice § 24.005)",
                    "active": sub == "landlord_eviction" and ev_meta.get("has_written_lease") is False,
                    "eviction_patch": {"subtrack": "landlord_eviction", "ground": "nonpayment", "had_lawful_entry": True, "has_written_lease": False},
                    "next_step": 3,
                },
                {
                    "id": "squatter",
                    "icon": "🚪",
                    "label": "No — Squatter / Never Had Permission",
                    "sublabel": "Unauthorized occupant -> 4-Day Summary Disposition (SB 38)",
                    "active": sub == "squatter",
                    "eviction_patch": {"subtrack": "squatter", "ground": "squatter", "had_lawful_entry": False, "has_written_lease": False},
                    "next_step": 3,
                },
            ],
        }

    # Step 3: Subtrack-specific statutory compliance gates (All 8 Texas Housing & Evictions Branches)
    has_written_lease = ev_meta.get("has_written_lease")
    no_lease_reason = str(ev_meta.get("no_lease_reason") or "").strip().lower()  # "unpaid_rent" | "end_m2m"

    if sub == "landlord_eviction" and has_written_lease is False:
        # Branches 2A (No Lease — Unpaid Rent) & 2B (No Lease — Ending Month-to-Month § 91.001)
        groups_2 = [
            {
                "label": "Why are you ending this verbal / month-to-month tenancy?",
                "choices": [
                    {
                        "id": "no_lease_unpaid",
                        "label": "Unpaid Rent (Default -> 3-Day Notice § 24.005)",
                        "active": no_lease_reason == "unpaid_rent",
                        "eviction_patch": {"no_lease_reason": "unpaid_rent", "ground": "nonpayment"},
                    },
                    {
                        "id": "no_lease_end_m2m",
                        "label": "No Default — Ending Month-to-Month (1-Month Notice § 91.001)",
                        "active": no_lease_reason == "end_m2m",
                        "eviction_patch": {"no_lease_reason": "end_m2m", "ground": "holdover", "notice_type": "notice_to_vacate"},
                    },
                ],
            },
        ]
        if no_lease_reason != "end_m2m":
            groups_2.append({
                "label": "First time late? (2026 SB 38)",
                "choices": [
                    {
                        "id": "first_late",
                        "label": "Never Late Before (Pay-or-Vacate Required)",
                        "active": ev_meta.get("prior_late") is False,
                        "eviction_patch": {"prior_late": False, "notice_type": "pay_or_vacate"},
                    },
                    {
                        "id": "repeat_late",
                        "label": "Late in a Prior Month (Notice to Vacate OK)",
                        "active": ev_meta.get("prior_late") is True,
                        "eviction_patch": {"prior_late": True, "notice_type": "notice_to_vacate"},
                    },
                ],
            })
        groups_2.append({
            "label": "Federal subsidy / federally backed mortgage?",
            "choices": [
                {
                    "id": "cares_yes",
                    "label": "Yes (30-Day CARES Notice)",
                    "active": ev_meta.get("covered_property") is True,
                    "eviction_patch": {"covered_property": True, "notice_days": 30},
                },
                {
                    "id": "cares_no",
                    "label": "No (3-Day Statutory Floor — No Email Delivery)",
                    "active": ev_meta.get("covered_property") is False,
                    "eviction_patch": {"covered_property": False, "notice_days": 3},
                },
            ],
        })
        step3 = {
            "step": 3,
            "title": "3. No-Lease Statutory Gates (Tex. Prop. Code §§ 91.001 & 24.005)",
            "mode": "toggles_then_next",
            "groups": groups_2,
            "next_label": "Upload Proof of Verbal Tenancy →",
        }
    elif sub == "landlord_eviction":
        # Branch 1: Landlord — Written Lease
        step3 = {
            "step": 3,
            "title": "3. Quick 2026 Texas Notice Check (§ 24.005 & CARES Act)",
            "mode": "toggles_then_next",
            "groups": [
                {
                    "label": "First time late?",
                    "choices": [
                        {
                            "id": "first_late",
                            "label": "Never Late Before (Pay-or-Vacate Required)",
                            "active": ev_meta.get("prior_late") is False,
                            "eviction_patch": {"prior_late": False, "notice_type": "pay_or_vacate"},
                        },
                        {
                            "id": "repeat_late",
                            "label": "Late in a Prior Month (Notice to Vacate OK)",
                            "active": ev_meta.get("prior_late") is True,
                            "eviction_patch": {"prior_late": True, "notice_type": "notice_to_vacate"},
                        },
                    ],
                },
                {
                    "label": "Federal subsidy / federally backed mortgage?",
                    "choices": [
                        {
                            "id": "cares_yes",
                            "label": "Yes (30-Day CARES Notice)",
                            "active": ev_meta.get("covered_property") is True,
                            "eviction_patch": {"covered_property": True, "notice_days": 30},
                        },
                        {
                            "id": "cares_no",
                            "label": "No (3-Day / Lease Notice)",
                            "active": ev_meta.get("covered_property") is False,
                            "eviction_patch": {"covered_property": False, "notice_days": 3},
                        },
                    ],
                },
            ],
            "next_label": "Upload Written Lease →",
        }
    elif sub == "squatter":
        # Branch 3: Landlord — Squatter / Unauthorized Occupant (SB 38)
        step3 = {
            "step": 3,
            "title": "3. Confirm Squatter Summary Disposition Gate (SB 38)",
            "mode": "toggles_then_next",
            "groups": [
                {
                    "label": "Confirm occupant NEVER had a lease, sublease, or permission:",
                    "choices": [
                        {
                            "id": "squatter_ok",
                            "label": "Confirmed — Unauthorized Occupant (4-Day Summary Disposition)",
                            "active": ev_meta.get("squatter_confirmed") is True,
                            "eviction_patch": {"subtrack": "squatter", "had_lawful_entry": False, "squatter_confirmed": True},
                        },
                        {
                            "id": "squatter_switch",
                            "label": "Actually Had Permission -> Switch to Standard Eviction",
                            "active": False,
                            "eviction_patch": {"subtrack": "landlord_eviction", "had_lawful_entry": True, "has_written_lease": False},
                            "next_step": 3,
                        },
                    ],
                },
            ],
            "next_label": "Upload Proof of Ownership (Deed / Closing Doc) →",
        }
    elif sub == "tenant_defense":
        # Branch 4: Tenant — Eviction Defense & 5-Day Appeal
        step3 = {
            "step": 3,
            "title": "3. Where does your eviction stand right now?",
            "mode": "toggles_then_next",
            "groups": [
                {
                    "label": "Current stage:",
                    "choices": [
                        {
                            "id": "notice_only",
                            "label": "Notice on Door Only (Defect Check)",
                            "active": case.posture == "pre_suit",
                            "s01_patch": {"posture": "pre_suit"},
                            "eviction_patch": {"subtrack": "tenant_defense"},
                        },
                        {
                            "id": "served_citation",
                            "label": "Served JP Citation (Answer & >=4d Service Check)",
                            "active": case.posture == "served",
                            "s01_patch": {"posture": "served"},
                            "eviction_patch": {"subtrack": "tenant_defense"},
                        },
                        {
                            "id": "judgment_entered",
                            "label": "JP Judgment Entered (Strict 5-Day Sworn Appeal)",
                            "active": case.posture == "judgment",
                            "s01_patch": {"posture": "judgment"},
                            "eviction_patch": {"subtrack": "tenant_defense"},
                        },
                    ],
                },
            ],
            "next_label": "Upload Notice on Door / JP Citation →",
        }
    elif sub == "repair_remedy":
        # Branch 5: Tenant — Repair & Remedy (TRCP 509)
        step3 = {
            "step": 3,
            "title": "3. Repair & Remedy Statutory Gates (Tex. Prop. Code § 92.056)",
            "mode": "toggles_then_next",
            "groups": [
                {
                    "label": "Is your rent current right now? (§ 92.056(b)(2))",
                    "choices": [
                        {
                            "id": "rent_current_yes",
                            "label": "Yes — Rent Is Current",
                            "active": ev_meta.get("rent_current") is True,
                            "eviction_patch": {"subtrack": "repair_remedy", "rent_current": True},
                        },
                        {
                            "id": "rent_current_no",
                            "label": "No — Rent Behind (Must Cure Before Notice)",
                            "active": ev_meta.get("rent_current") is False,
                            "eviction_patch": {"subtrack": "repair_remedy", "rent_current": False},
                        },
                    ],
                },
                {
                    "label": "Written repair notice already sent?",
                    "choices": [
                        {
                            "id": "repair_sent_yes",
                            "label": "Yes — Written Notice Sent (7-Day Clock)",
                            "active": ev_meta.get("repair_notice_sent") is True,
                            "eviction_patch": {"subtrack": "repair_remedy", "repair_notice_sent": True},
                        },
                        {
                            "id": "repair_sent_no",
                            "label": "Not Yet — Need Written Repair Notice (§ 92.056)",
                            "active": ev_meta.get("repair_notice_sent") is False,
                            "eviction_patch": {"subtrack": "repair_remedy", "repair_notice_sent": False},
                        },
                    ],
                },
            ],
            "next_label": "Upload Lease & Dated Photos of Condition →",
        }
    else:
        # Branches 6A (Unlawful Lockout) & 6B (Security Deposit 30-Day Rule)
        lockout_kind = str(ev_meta.get("lockout_kind") or "").strip().lower()
        groups_6 = [
            {
                "label": "Which housing emergency is this?",
                "choices": [
                    {
                        "id": "lockout_emergency",
                        "label": "Locked Out / Utilities Shut Off (Ex Parte Writ of Reentry § 92.009)",
                        "active": lockout_kind == "lockout",
                        "eviction_patch": {"subtrack": "lockout_deposit", "lockout_kind": "lockout"},
                    },
                    {
                        "id": "deposit_held",
                        "label": "Security Deposit Withheld (30-Day Rule § 92.103)",
                        "active": lockout_kind == "deposit",
                        "eviction_patch": {"subtrack": "lockout_deposit", "lockout_kind": "deposit"},
                    },
                ],
            },
        ]
        if lockout_kind == "deposit":
            groups_6.append({
                "label": "Did you send your written forwarding address? (§ 92.107)",
                "choices": [
                    {
                        "id": "fwd_yes",
                        "label": "Yes — Forwarding Address Sent (Starts 30-Day Clock)",
                        "active": ev_meta.get("forwarding_sent") is True,
                        "eviction_patch": {"forwarding_sent": True},
                    },
                    {
                        "id": "fwd_no",
                        "label": "Not Yet — Need Forwarding Address & Deposit Demand",
                        "active": ev_meta.get("forwarding_sent") is False,
                        "eviction_patch": {"forwarding_sent": False},
                    },
                ],
            })
        step3 = {
            "step": 3,
            "title": "3. Lockout / Security Deposit Statutory Gates (Tex. Prop. Code Ch. 92)",
            "mode": "toggles_then_next",
            "groups": groups_6,
            "next_label": "Upload Lease & Proof →",
        }

    # Step 4 tailored prompt
    if sub == "repair_remedy" and ev_meta.get("repair_notice_sent") is False:
        step4_prompt = "Describe the health/safety condition and upload dated photos below — we'll organize your facts so you can send written certified notice (§ 92.056) and start the 7-day clock."
    elif sub == "lockout_deposit" and ev_meta.get("lockout_kind") == "deposit":
        step4_prompt = "Drop your lease and proof of your written forwarding address — or say your move-out date and deposit amount below to start the 30-day clock (§ 92.103)."
    else:
        step4_prompt = {
            "landlord_eviction": "Drop your lease or notice — or say the property address, tenant name(s), monthly rent, and notice date in one sentence below.",
            "squatter": "Drop proof of ownership (deed/closing doc) — or say the property address, occupant name (if known), and when they entered without permission.",
            "tenant_defense": "Drop your Notice or JP Citation — or say the notice date, trial date on your citation, and your factual defenses below.",
            "repair_remedy": "Drop photos of the health/safety issue and your written repair notice — or describe the issue and notice date below.",
            "lockout_deposit": "Drop your lease or lockout proof — or tell me the exact date/time of the lockout and landlord contact below for an Ex Parte Writ of Reentry.",
        }.get(sub, "")

    summary_pills = [sub_labels[sub]]
    if ev_meta.get("covered_property"):
        summary_pills.append("30-Day CARES")
    if ev_meta.get("prior_late") is False:
        summary_pills.append("First-Time Late (Pay-or-Vacate)")
    if sub == "repair_remedy" and ev_meta.get("repair_notice_sent") is False:
        summary_pills.append("Pre-Notice Prep")
    if sub == "lockout_deposit" and ev_meta.get("lockout_kind") == "deposit":
        summary_pills.append("30-Day Deposit Track")

    calendar_actions_map = {
        "repair_remedy": [
            {"key": "repair", "label": "🔧 Set Written Repair Notice", "field": "repair_notice_date"},
            {"key": "pet", "label": "📌 Set Petition Filed", "field": "petition_filed_date"},
        ],
        "lockout_deposit": [
            {"key": "surrender", "label": "🔑 Set Move-Out / Forwarding Addr", "field": "surrender_date"},
            {"key": "pet", "label": "📌 Set Writ / Claim Filed", "field": "petition_filed_date"},
        ],
        "squatter": [
            {"key": "pet", "label": "📌 Set Petition Filed — 4d Response", "field": "petition_filed_date"},
            {"key": "cit", "label": "📌 Set Citation Served", "field": "citation_served_date"},
            {"key": "trial", "label": "⚖️ Set Trial Date", "field": "trial_date"},
        ],
        "tenant_defense": [
            {"key": "notice", "label": "📌 Notice Received", "field": "notice_to_vacate_date"},
            {"key": "cit", "label": "📌 Citation Served", "field": "citation_served_date"},
            {"key": "trial", "label": "📌 Trial Date", "field": "trial_date"},
            {"key": "judg", "label": "⚖️ JP Judgment — 5d Appeal", "field": "judgment_date"},
        ],
        "landlord_eviction": [
            {"key": "notice", "label": "📌 Notice Sent", "field": "notice_to_vacate_date"},
            {"key": "pet", "label": "📌 Petition Filed", "field": "petition_filed_date"},
            {"key": "cit", "label": "📌 Citation Served", "field": "citation_served_date"},
            {"key": "trial", "label": "📌 Trial Date", "field": "trial_date"},
            {"key": "judg", "label": "⚖️ JP Judgment", "field": "judgment_date"},
        ],
    }

    packet_docs = departure_packet.resolve_ordered_packet_specs(
        "TX",
        role or ("defendant" if sub == "tenant_defense" else "plaintiff"),
        "jp",
        case.fee_path or "pay_fee",
        track="eviction",
        family_subtrack=("security_deposit" if sub == "lockout_deposit" and ev_meta.get("lockout_kind") == "deposit" else sub),
    )

    initial_step = 1
    if role in ("plaintiff", "defendant"):
        initial_step = 4 if len(ev_meta) > 1 else 2

    drop_zone_map = {
        "landlord_eviction": (
            "📂 Drop Your Written Lease Agreement (.pdf / photo), Notice to Pay or Vacate, or Rent Ledger"
            if ev_meta.get("has_written_lease") is not False
            else "📂 Drop Your Notice to Pay or Vacate, Rent Receipts, or Texts"
        ),
        "squatter": "📂 Drop Proof of Ownership (Deed / Closing Doc) or Photos",
        "tenant_defense": (
            "📂 Drop Your Signed JP Eviction Judgment (.pdf / photo) — Arms Strict 5-Day Appeal Clock"
            if case.posture == "judgment"
            else (
                "📂 Drop Your Served JP Eviction Citation & Petition (.pdf / photo)"
                if case.posture == "served"
                else "📂 Drop the Notice Posted on Your Door (+ Lease / Rent Receipts)"
            )
        ),
        "repair_remedy": "📂 Drop Dated Photos of Condition & Written Repair Notice Proof",
        "lockout_deposit": (
            "📂 Drop your Lease, Move-Out Proof & Written Forwarding Address"
            if ev_meta.get("lockout_kind") == "deposit"
            else "📂 Drop your Lease, Lockout Photos/Texts, or Utility Shutoff Notice"
        ),
    }
    if sub == "lockout_deposit" and ev_meta.get("lockout_kind") != "deposit":
        next_station = "S08"
        next_cta_label = "Continue to Emergency Writ of Reentry Kit (S08) →"
    elif sub == "lockout_deposit":
        next_station = "S03"
        next_cta_label = "Continue to 30-Day Deposit Clock (S03) →"
    elif sub == "repair_remedy":
        next_station = "S03"
        next_cta_label = "Continue to 7-Day Repair Window (S03) →"
    elif sub == "squatter":
        next_station = "S03"
        next_cta_label = "Continue to 4-Day Summary Clock (S03) →"
    elif sub == "tenant_defense":
        next_station = "S03"
        next_cta_label = "Continue to Defect Check & 5-Day Appeal Clock (S03) →"
    else:
        next_station = "S03"
        next_cta_label = "Continue to Notice Guard & Deadlines (S03) →"

    # 8-Branch Exact Next-Document Chain (drives Wall Calendar & Filing Gates)
    is_cares = bool(ev_meta.get("covered_property"))
    is_first_late = ev_meta.get("prior_late") is False
    ntv_title = (
        "30-Day CARES Notice to Vacate (15 U.S.C. § 9058(c))"
        if is_cares
        else ("3-Day Notice to Pay or Vacate (§ 24.005)" if is_first_late else "3-Day Notice to Vacate (§ 24.005)")
    )
    if sub == "landlord_eviction" and has_written_lease is False and no_lease_reason == "end_m2m":
        doc_chain = {
            "branch_code": "2B",
            "branch_label": "Landlord — No Lease (Ending Month-to-Month § 91.001)",
            "presuit_question": "1. Have you delivered the 1-Month Written Notice of Termination (§ 91.001)?",
            "presuit_doc": {"id": "tx_evict_10_termination_notice_91_001", "title": "1-Month Written Notice of Termination (§ 91.001)", "date_field": "notice_to_vacate_date"},
            "presuit_doc_2": {"id": "tx_evict_01_notice_to_vacate_3day", "title": ntv_title, "date_field": "notice_to_vacate_date"},
            "lead_question": "2. After termination + 3-Day Notice expired, have you filed the Eviction Petition?",
            "lead_doc": {"id": "tx_evict_02_eviction_petition_510", "title": "Sworn Original Petition for Eviction (TRCP 510)", "date_field": "petition_filed_date"},
            "companion_docs": [{"id": "tx_10_military_status_affidavit", "title": "SCRA Military Status Affidavit"}],
        }
    elif sub == "landlord_eviction" and has_written_lease is False:
        doc_chain = {
            "branch_code": "2A",
            "branch_label": "Landlord — No Lease (Verbal / Month-to-Month, Unpaid Rent)",
            "presuit_question": f"1. Have you posted / delivered the {ntv_title} (min 3d, no email)?",
            "presuit_doc": {"id": "tx_evict_01_notice_to_vacate_3day", "title": ntv_title, "date_field": "notice_to_vacate_date"},
            "lead_question": "2. Have you filed the Sworn Eviction Petition yet?",
            "lead_doc": {"id": "tx_evict_02_eviction_petition_510", "title": "Sworn Original Petition for Eviction (TRCP 510)", "date_field": "petition_filed_date"},
            "companion_docs": [{"id": "tx_10_military_status_affidavit", "title": "SCRA Military Status Affidavit"}],
        }
    elif sub == "landlord_eviction":
        doc_chain = {
            "branch_code": "1",
            "branch_label": "Landlord — Written Lease (Unpaid Rent / Breach)",
            "presuit_question": f"1. Have you posted / delivered the {ntv_title}?",
            "presuit_doc": {"id": "tx_evict_01_notice_to_vacate_3day", "title": ntv_title, "date_field": "notice_to_vacate_date"},
            "lead_question": "2. Have you filed the Sworn Eviction Petition yet?",
            "lead_doc": {"id": "tx_evict_02_eviction_petition_510", "title": "Sworn Original Petition for Eviction (TRCP 510)", "date_field": "petition_filed_date"},
            "companion_docs": [{"id": "tx_10_military_status_affidavit", "title": "SCRA Military Status Affidavit"}],
        }
    elif sub == "squatter":
        doc_chain = {
            "branch_code": "3",
            "branch_label": "Landlord — Squatter / Unauthorized Occupant (SB 38)",
            "presuit_question": "",
            "presuit_doc": None,
            "lead_question": "1. Have you filed your Sworn Eviction Petition + 4-Day Summary Disposition Motion?",
            "lead_doc": {"id": "tx_evict_08_squatter_summary_disposition", "title": "Sworn Motion for Summary Disposition (4-Day SB 38)", "date_field": "petition_filed_date"},
            "companion_docs": [
                {"id": "tx_evict_02_eviction_petition_510", "title": "Sworn Original Petition for Eviction (TRCP 510)"},
                {"id": "tx_evict_09_proposed_summary_disposition_order", "title": "Proposed Order Granting Summary Disposition"},
            ],
        }
    elif sub == "tenant_defense" and case.posture == "judgment":
        doc_chain = {
            "branch_code": "4C",
            "branch_label": "Tenant — JP Judgment Entered (STRICT 5-Day Sworn Appeal)",
            "presuit_question": "",
            "presuit_doc": None,
            "lead_question": "1. Have you filed your 5-Day Sworn Eviction Appeal & Rent Registry deposit yet?",
            "lead_doc": {"id": "tx_evict_04_eviction_appeal_5day", "title": "5-Day Sworn Eviction Appeal & Residential Rent Registry (TRCP 510)", "date_field": "judgment_date"},
            "companion_docs": [
                {"id": "tx_04_statement_of_inability", "title": "Statement of Inability to Afford Court Costs (TRCP 145)"},
                {"id": "tx_13_certificate_of_service", "title": "Certificate of Service on Landlord (TRCP 21a)"},
            ],
        }
    elif sub == "tenant_defense" and case.posture == "served":
        doc_chain = {
            "branch_code": "4B",
            "branch_label": "Tenant — Served JP Citation (Answer & >=4d Service Check)",
            "presuit_question": "1. Have you logged the JP Citation service date to check the >= 4-day service rule?",
            "presuit_doc": {"id": "tx_evict_03_tenant_eviction_answer", "title": "Served JP Citation & Trial Date Check (>= 4 Days Before Trial)", "date_field": "citation_served_date"},
            "lead_question": "2. Have you filed your Tenant's Eviction Answer & Statutory Defenses?",
            "lead_doc": {"id": "tx_evict_03_tenant_eviction_answer", "title": "Tenant's Eviction Answer & Statutory Defenses (TRCP 510)", "date_field": "trial_date"},
            "companion_docs": [
                {"id": "tx_13_certificate_of_service", "title": "Certificate of Service on Landlord (TRCP 21a)"},
                {"id": "tx_evict_04_eviction_appeal_5day", "title": "5-Day Sworn Eviction Appeal (Backup If Judgment Entered)"},
            ],
        }
    elif sub == "tenant_defense":
        doc_chain = {
            "branch_code": "4A",
            "branch_label": "Tenant — Notice on Door Only (Pre-Suit Defect Check)",
            "presuit_question": "1. Have you uploaded the Notice on Door to check § 24.005 / SB 38 / CARES defects?",
            "presuit_doc": {"id": "tx_evict_03_tenant_eviction_answer", "title": "Notice on Door (Defect Check — No Lawsuit Filed Yet)", "date_field": "notice_to_vacate_date"},
            "lead_question": "2. If a JP Citation arrives later, prepare your Tenant's Eviction Answer:",
            "lead_doc": {"id": "tx_evict_03_tenant_eviction_answer", "title": "Tenant's Eviction Answer & Statutory Defenses (TRCP 510)", "date_field": "citation_served_date"},
            "companion_docs": [
                {"id": "tx_13_certificate_of_service", "title": "Certificate of Service on Landlord (TRCP 21a)"},
            ],
        }
    elif sub == "repair_remedy":
        doc_chain = {
            "branch_code": "5",
            "branch_label": "Tenant — Repair & Remedy (TRCP 509)",
            "presuit_question": "1. Have you sent your Written Health/Safety Repair Notice (§ 92.056 — 7-Day Window)?",
            "presuit_doc": {"id": "tx_evict_11_repair_notice_92_056", "title": "Written Repair Notice (§ 92.056 — 7-Day Window)", "date_field": "repair_notice_date"},
            "lead_question": "2. After the 7-day window, have you filed your Repair & Remedy Petition (TRCP 509)?",
            "lead_doc": {"id": "tx_evict_05_repair_remedy_petition", "title": "Tenant's Petition for Repair & Remedy (TRCP 509)", "date_field": "petition_filed_date"},
            "companion_docs": [{"id": "tx_03_request_for_citation", "title": "Request for Issuance of Citation (TRCP 501.1)"}],
        }
    elif ev_meta.get("lockout_kind") == "deposit":
        doc_chain = {
            "branch_code": "6B",
            "branch_label": "Tenant — Security Deposit Withheld (30-Day Rule § 92.103)",
            "presuit_question": "1. Have you sent your Written Forwarding Address & 30-Day Deposit Demand (§§ 92.103, 92.107)?",
            "presuit_doc": {"id": "tx_evict_12_security_deposit_demand_92_103", "title": "30-Day Security Deposit Demand & Forwarding Address (§ 92.103)", "date_field": "surrender_date"},
            "lead_question": "2. After 30 days elapsed, have you filed your JP Small Claims Original Petition?",
            "lead_doc": {"id": "tx_01_original_petition", "title": "JP Small Claims Original Petition (TRCP 502.2)", "date_field": "petition_filed_date"},
            "companion_docs": [{"id": "tx_03_request_for_citation", "title": "Request for Issuance of Citation (TRCP 501.1)"}],
        }
    else:
        doc_chain = {
            "branch_code": "6A",
            "branch_label": "Tenant — Unlawful Lockout / Utility Shutoff (Ex Parte § 92.009)",
            "presuit_question": "",
            "presuit_doc": None,
            "lead_question": "1. Have you filed your Emergency Sworn Application for Writ of Reentry (§ 92.009)?",
            "lead_doc": {"id": "tx_evict_06_writ_of_reentry_lockout", "title": "Sworn Application for Writ of Reentry (§ 92.009)", "date_field": "petition_filed_date"},
            "companion_docs": [{"id": "tx_evict_07_proposed_writ_of_reentry", "title": "Proposed Ex Parte Writ of Reentry (§ 92.009(c))"}],
        }

    return {
        "kit_id": f"tx_eviction_{sub}",
        "track": "eviction",
        "subtrack": sub,
        "wing_badge": "Housing & Evictions Wing (JP · TRCP 510)",
        "header_label": "🧭 GUIDED HOUSING CHECK-IN",
        "label": sub_labels[sub],
        "initial_step": initial_step,
        "steps": [step1, step2, step3],
        "step4_prompt": step4_prompt,
        "drop_zone_label": drop_zone_map[sub],
        "next_station": next_station,
        "next_cta_label": next_cta_label,
        "summary_pills": summary_pills,
        "calendar_actions": calendar_actions_map[sub],
        "packet_docs": packet_docs,
        "doc_chain": doc_chain,
    }


def _family_kit_spec(case: Case) -> dict[str, Any]:
    role = (case.role or "").lower()
    sub = (case.family_subtrack or "divorce").strip().lower()
    if sub not in ("divorce", "sapcr", "tro_po"):
        sub = "divorce"
    fmeta = dict(case.family_meta or {})

    sub_labels = {
        "divorce": "Texas Divorce (Title 1)",
        "sapcr": "Custody & Child Support — SAPCR (Title 5)",
        "tro_po": "TRO / Temporary Orders (TRCP 680)",
    }

    step1 = {
        "step": 1,
        "title": "1. Who are you in this Texas family matter?",
        "mode": "pick_advance",
        "choices": [
            {
                "id": "petitioner",
                "icon": "👨‍👩‍👧",
                "label": "I am filing (Petitioner)",
                "sublabel": "Divorce, Custody (SAPCR), or Emergency TRO · District Court",
                "active": role == "plaintiff",
                "s01_patch": {"role": "plaintiff", "court_tier": "district", "unlock_prep": True},
                "next_step": 2,
            },
            {
                "id": "respondent",
                "icon": "🛡️",
                "label": "I was served (Respondent)",
                "sublabel": "Original Answer · 30-Day Financial Disclosures (TRCP 194.2(c))",
                "active": role == "defendant",
                "s01_patch": {"role": "defendant", "court_tier": "district", "posture": "served", "unlock_prep": True},
                "next_step": 2,
            },
        ],
    }

    step2 = {
        "step": 2,
        "title": "2. Which Texas family case type fits best?",
        "mode": "pick_advance",
        "choices": [
            {
                "id": "divorce",
                "icon": "💍",
                "label": "Divorce (Title 1)",
                "sublabel": "60-day wait (§ 6.702), property & optional children",
                "active": sub == "divorce",
                "family_patch": {"family_subtrack": "divorce"},
                "next_step": 3,
            },
            {
                "id": "sapcr",
                "icon": "🧒",
                "label": "Custody / Support — SAPCR (Title 5)",
                "sublabel": "Conservatorship, Expanded SPO & Guideline Support",
                "active": sub == "sapcr",
                "family_patch": {"family_subtrack": "sapcr", "has_children": True},
                "next_step": 3,
            },
            {
                "id": "tro_po",
                "icon": "🛡️",
                "label": "TRO / Temporary Orders (TRCP 680)",
                "sublabel": "Emergency 14-day Ex Parte TRO & hearing order",
                "active": sub == "tro_po",
                "family_patch": {"family_subtrack": "tro_po"},
                "next_step": 3,
            },
        ],
    }

    # Step 3: Explicit Yes/No Hard Statutory Gates per Family Branch (F1-F4)
    if role == "defendant":
        # Branch F4: Respondent
        r_stage = str(fmeta.get("respondent_stage") or "").strip().lower()
        step3 = {
            "step": 3,
            "title": "3. Respondent Statutory Gate (Answer / Waiver § 6.4035 / Default)",
            "mode": "toggles_then_next",
            "groups": [
                {
                    "label": "Where does this family case stand right now?",
                    "choices": [
                        {
                            "id": "resp_served",
                            "label": "Served Petition (Answer Due Monday After 20d — TRCP 99(b))",
                            "active": r_stage == "served",
                            "s01_patch": {"posture": "served"},
                            "family_patch": {"respondent_stage": "served"},
                        },
                        {
                            "id": "resp_waiver",
                            "label": "Asked to Sign Waiver (Sign ONLY After Filing — § 6.4035)",
                            "active": r_stage == "waiver",
                            "s01_patch": {"posture": "served"},
                            "family_patch": {"respondent_stage": "waiver", "agreed_mode": True},
                        },
                        {
                            "id": "resp_default",
                            "label": "Default Entered (30-Day Craddock Set-Aside — TRCP 329b)",
                            "active": r_stage == "default",
                            "s01_patch": {"posture": "judgment"},
                            "family_patch": {"respondent_stage": "default"},
                        },
                    ],
                }
            ],
            "next_label": "Upload Served Petition & Citation →",
        }
    elif sub == "sapcr":
        # Branch F2: Petitioner SAPCR
        step3 = {
            "step": 3,
            "title": "3. SAPCR Statutory Gates (UCCJEA § 152.201 & Path)",
            "mode": "toggles_then_next",
            "groups": [
                {
                    "label": "Has the child lived in Texas for at least 6 months? (UCCJEA § 152.201)",
                    "choices": [
                        {
                            "id": "uccjea_yes",
                            "label": "Yes — Texas Home State (§ 152.201)",
                            "active": fmeta.get("uccjea_home_state") is True,
                            "family_patch": {"uccjea_home_state": True, "has_children": True},
                        },
                        {
                            "id": "uccjea_no",
                            "label": "No — Less Than 6 Months (Check UCCJEA / Emergency)",
                            "active": fmeta.get("uccjea_home_state") is False,
                            "family_patch": {"uccjea_home_state": False, "has_children": True},
                        },
                    ],
                },
                {
                    "label": "Is the other parent agreeing to sign? (Agreed vs. Contested)",
                    "choices": [
                        {
                            "id": "sapcr_agreed",
                            "label": "Yes — Agreed / Uncontested (Post-Filing Waiver)",
                            "active": fmeta.get("agreed_mode") is True,
                            "family_patch": {"agreed_mode": True, "has_children": True},
                        },
                        {
                            "id": "sapcr_contested",
                            "label": "No — Contested (Constable Service)",
                            "active": fmeta.get("agreed_mode") is False,
                            "family_patch": {"agreed_mode": False, "has_children": True},
                        },
                    ],
                },
            ],
            "next_label": "Upload Prior Orders or Pay Stubs →",
        }
    elif sub == "tro_po":
        # Branch F3: Petitioner Emergency TRO / Protective Order
        tk = str(fmeta.get("tro_kind") or "").strip().lower()
        step3 = {
            "step": 3,
            "title": "3. Emergency Relief & Privacy Gates (TRCP 680 & TRCP 21c)",
            "mode": "toggles_then_next",
            "groups": [
                {
                    "label": "Which emergency order do you need?",
                    "choices": [
                        {
                            "id": "tro_ex_parte",
                            "label": "Ex Parte TRO — Immediate Harm (14-Day Clock — TRCP 680)",
                            "active": tk == "tro",
                            "family_patch": {"tro_kind": "tro"},
                        },
                        {
                            "id": "tro_fv_po",
                            "label": "Family Violence Protective Order (§ 82.002 / § 6.702(c))",
                            "active": tk == "po",
                            "family_patch": {"tro_kind": "po", "family_violence_flag": True},
                        },
                    ],
                },
                {
                    "label": "Are minor children involved? (TRCP 21c Initials Only)",
                    "choices": [
                        {
                            "id": "tro_minors_yes",
                            "label": "Yes — Minor Children (Auto-Redacted to Initials)",
                            "active": fmeta.get("has_children") is True,
                            "family_patch": {"has_children": True},
                        },
                        {
                            "id": "tro_minors_no",
                            "label": "No — Adults / Property Only",
                            "active": fmeta.get("has_children") is False,
                            "family_patch": {"has_children": False},
                        },
                    ],
                },
            ],
            "next_label": "Upload Safety Texts, Photos, or Police Reports →",
        }
    else:
        # Branch F1: Petitioner Divorce (Title 1)
        step3 = {
            "step": 3,
            "title": "3. Texas Divorce Statutory Gates (§ 6.301, TRCP 21c & § 6.702)",
            "mode": "toggles_then_next",
            "groups": [
                {
                    "label": "TX 6-month & County 90-day residency met? (§ 6.301)",
                    "choices": [
                        {
                            "id": "res_yes",
                            "label": "Yes — Residency Met (§ 6.301)",
                            "active": fmeta.get("residency_confirmed") is True,
                            "family_patch": {"residency_confirmed": True},
                        },
                        {
                            "id": "res_no",
                            "label": "No — Not Yet Met (Cannot File Divorce in This County)",
                            "active": fmeta.get("residency_confirmed") is False,
                            "family_patch": {"residency_confirmed": False},
                        },
                    ],
                },
                {
                    "label": "Are there minor children of the marriage? (TRCP 21c)",
                    "choices": [
                        {
                            "id": "div_minors_yes",
                            "label": "Yes — Minor Children (Initials Only + Support/SPO)",
                            "active": fmeta.get("has_children") is True,
                            "family_patch": {"has_children": True},
                        },
                        {
                            "id": "div_minors_no",
                            "label": "No Minor Children",
                            "active": fmeta.get("has_children") is False,
                            "family_patch": {"has_children": False},
                        },
                    ],
                },
                {
                    "label": "Agreed, Contested, or Safety Waiver (§ 6.702(c))?",
                    "choices": [
                        {
                            "id": "div_agreed",
                            "label": "Agreed / Uncontested (Post-Filing Waiver § 6.4035)",
                            "active": fmeta.get("agreed_mode") is True and not bool(fmeta.get("family_violence_flag")),
                            "family_patch": {"agreed_mode": True, "family_violence_flag": False},
                        },
                        {
                            "id": "div_contested",
                            "label": "Contested (Constable Service)",
                            "active": fmeta.get("agreed_mode") is False and not bool(fmeta.get("family_violence_flag")),
                            "family_patch": {"agreed_mode": False, "family_violence_flag": False},
                        },
                        {
                            "id": "div_safety",
                            "label": "⚠️ Family Violence Flag (60-Day Wait Waiver § 6.702(c))",
                            "active": bool(fmeta.get("family_violence_flag")),
                            "family_patch": {"family_violence_flag": True, "agreed_mode": False},
                        },
                    ],
                },
            ],
            "next_label": "Upload Marriage Cert, Orders, or Pay Stubs →",
        }

    if role == "defendant":
        step4_prompt = "Drop the Petition you were served with — or tell me the date you were served, county, and key facts below so we arm your Answer & 30-day Financial Disclosure clocks."
    elif sub == "tro_po":
        step4_prompt = "Describe the immediate safety/property facts and dates below (or drop supporting photos/messages) — we'll redact minor children's names to initials automatically (TRCP 21c)."
    else:
        step4_prompt = "Speak or type your family facts (county, marriage/separation dates, children's initials if any) or drop existing orders below — nothing is saved until you tap ✓ Accept."

    summary_pills = [
        "Respondent" if role == "defendant" else "Petitioner",
        sub_labels[sub],
    ]
    if fmeta.get("has_children"):
        summary_pills.append("TRCP 21c Minors")
    if fmeta.get("agreed_mode"):
        summary_pills.append("Agreed / Uncontested")
    if fmeta.get("family_violence_flag"):
        summary_pills.append("Safety Flag")

    packet_docs = departure_packet.resolve_ordered_packet_specs(
        "TX",
        role or "plaintiff",
        "district",
        case.fee_path or "pay_fee",
        track="family",
        family_subtrack=sub,
    )

    initial_step = 1
    if role in ("plaintiff", "defendant"):
        initial_step = 4 if fmeta else 2

    if role == "defendant":
        fam_drop = "📂 Drop the Original Petition & Citation You Were Served With"
        fam_next_station = "S03"
        fam_next_cta = "Continue to Answer & 30-Day Disclosure Clocks (S03) →"
    elif sub == "tro_po":
        fam_drop = "📂 Drop Safety Texts, Photos, Police Reports, or Prior Orders"
        fam_next_station = "S08"
        fam_next_cta = "Continue to Emergency TRO Filing Kit (S08) →"
    else:
        fam_drop = "📂 Drop Marriage Certificate, Prior Orders, or Recent Pay Stubs / W-2"
        fam_next_station = "S08"
        fam_next_cta = "Continue to Family Petition Filing Kit (S08) →"

    # 4-Branch Exact Texas Family Next-Document Chain (F1-F4)
    if role == "defendant":
        fam_doc_chain = {
            "branch_code": "F4",
            "branch_label": "Respondent — Family Answer & 30d Financial Disclosures",
            "lead_question": "1. Have you filed your Respondent's Original Answer (Family)?",
            "lead_doc": {"id": "tx_fam_04_respondents_original_answer_family", "title": "Respondent's Original Answer — Family (TRCP 92)", "date_field": "petition_filed_date"},
            "companion_docs": [
                {"id": "tx_fam_05_financial_info_statement", "title": "Financial Information Statement (30-Day Disclosures — TRCP 194.2(c))"},
                {"id": "tx_13_certificate_of_service", "title": "Certificate of Service (TRCP 21a)"},
            ],
        }
    elif sub == "tro_po":
        fam_doc_chain = {
            "branch_code": "F3",
            "branch_label": "Petitioner — Emergency TRO / Temporary Orders (14-Day TRCP 680)",
            "lead_question": "1. Have you filed your Sworn Application for TRO & Proposed Ex Parte Order?",
            "lead_doc": {"id": "tx_fam_07_tro_application_affidavit", "title": "Application for TRO & Temporary Orders (TRCP 680)", "date_field": "petition_filed_date"},
            "companion_docs": [
                {"id": "tx_fam_12_proposed_tro_order", "title": "Proposed Ex Parte TRO & Order Setting Hearing (14d)"},
                {"id": "tx_02_civil_case_info_sheet", "title": "Civil Case Information Sheet (TRCP 78a)"},
            ],
        }
    elif sub == "sapcr":
        fam_doc_chain = {
            "branch_code": "F2",
            "branch_label": "Petitioner — Custody & Support SAPCR (Title 5)",
            "lead_question": "1. Have you filed your Original Petition in SAPCR (District Court)?",
            "lead_doc": {"id": "tx_fam_02_original_petition_sapcr", "title": "Original Petition in SAPCR (Title 5)", "date_field": "petition_filed_date"},
            "companion_docs": [
                {"id": "tx_02_civil_case_info_sheet", "title": "Civil Case Information Sheet (TRCP 78a)"},
                {"id": "tx_fam_11_support_and_espo_summary", "title": "Guideline Child Support & Expanded SPO Summary"},
                {"id": "tx_fam_09_spo_parenting_plan_worksheet", "title": "SPO / Expanded SPO Parenting Plan Worksheet"},
                {"id": "tx_fam_06_final_decree_proveup_checklist", "title": "Agreed Final Order & Prove-Up Worksheet"},
            ],
        }
    else:
        fam_doc_chain = {
            "branch_code": "F1",
            "branch_label": "Petitioner — Texas Divorce (Title 1 · 60-Day Wait § 6.702)",
            "lead_question": "1. Have you filed your Original Petition for Divorce (starts 60-day clock)?",
            "lead_doc": {"id": "tx_fam_01_original_petition_divorce", "title": "Original Petition for Divorce (Tex. Fam. Code § 6.301)", "date_field": "petition_filed_date"},
            "waiver_doc": {"id": "tx_fam_03_waiver_of_service", "title": "Waiver of Service ONLY (Sign AFTER Filing — § 6.4035)", "date_field": "waiver_signed_date"},
            "companion_docs": [
                {"id": "tx_02_civil_case_info_sheet", "title": "Civil Case Information Sheet (TRCP 78a)"},
                {"id": "tx_fam_08_bvs_vs165_checklist", "title": "BVS Form VS-165, Standing Orders & IWO Checklist"},
                {"id": "tx_fam_06_final_decree_proveup_checklist", "title": "Agreed Final Decree & Prove-Up Worksheet (Day 61+)"},
                {"id": "tx_fam_10_uncontested_proveup_script", "title": "Uncontested Texas Prove-Up Hearing Script"},
            ],
        }

    return {
        "kit_id": f"tx_family_{'respondent' if role == 'defendant' else sub}",
        "track": "family",
        "subtrack": sub,
        "wing_badge": "Family & Custody Wing (District · Fam. Code)",
        "header_label": "🧭 GUIDED FAMILY CHECK-IN",
        "label": "Family Respondent Answer" if role == "defendant" else sub_labels[sub],
        "initial_step": initial_step,
        "steps": [step1, step2, step3],
        "step4_prompt": step4_prompt,
        "drop_zone_label": fam_drop,
        "next_station": fam_next_station,
        "next_cta_label": fam_next_cta,
        "summary_pills": summary_pills,
        "calendar_actions": [],
        "packet_docs": packet_docs,
        "doc_chain": fam_doc_chain,
        "show_safety_hotline": bool(sub == "tro_po" or fmeta.get("family_violence_flag")),
    }


def _civil_kit_spec(case: Case) -> dict[str, Any]:
    role = (case.role or "").lower()
    tier = (case.court_tier or "jp").lower()
    posture = (case.posture or "pre_suit").lower()

    tier_labels = {
        "jp": "Justice Court / Small Claims (<= $20,000)",
        "county": "County Court at Law ($20k–$250k)",
        "district": "District Court (Over $250k)",
    }

    step1 = {
        "step": 1,
        "title": "1. Which side are you on in this Texas civil lawsuit?",
        "mode": "pick_advance",
        "choices": [
            {
                "id": "plaintiff",
                "icon": "⚖️",
                "label": "I am suing (Plaintiff)",
                "sublabel": "Original Petition · Limitations & Damages Ledger",
                "active": role == "plaintiff",
                "s01_patch": {"role": "plaintiff", "unlock_prep": True},
                "next_step": 2,
            },
            {
                "id": "defendant",
                "icon": "🛡️",
                "label": "I was served (Defendant)",
                "sublabel": "Original Answer · Answer Deadline & Default Guard",
                "active": role == "defendant",
                "s01_patch": {"role": "defendant", "posture": "served", "unlock_prep": True},
                "next_step": 2,
            },
        ],
    }

    step2 = {
        "step": 2,
        "title": "2. Which Texas court tier matches your claim amount (or citation)?",
        "mode": "pick_advance",
        "choices": [
            {
                "id": "jp",
                "icon": "🏛️",
                "label": "Justice Court (Small Claims · Up to $20,000)",
                "sublabel": "Simpler TRCP 500–507 rules · 14-day Answer",
                "active": tier == "jp",
                "s01_patch": {"court_tier": "jp", "unlock_prep": True},
                "next_step": 3,
            },
            {
                "id": "county",
                "icon": "⚖️",
                "label": "County Court at Law ($20,001 – $250,000)",
                "sublabel": "TRCP 78a CCIS · Monday-after-20-days Answer",
                "active": tier == "county",
                "s01_patch": {"court_tier": "county", "unlock_prep": True},
                "next_step": 3,
            },
            {
                "id": "district",
                "icon": "📜",
                "label": "District Court (Over $250,000 / Injunctive)",
                "sublabel": "Full TRCP discovery & pretrial rules",
                "active": tier == "district",
                "s01_patch": {"court_tier": "district", "unlock_prep": True},
                "next_step": 3,
            },
        ],
    }

    step3 = {
        "step": 3,
        "title": "3. Where does your case stand today?",
        "mode": "pick_advance",
        "choices": [
            {
                "id": "pre_suit",
                "icon": "📝",
                "label": "Pre-Filing (Not Filed Yet)",
                "sublabel": "Check limitations, pre-suit notices & build Petition",
                "active": posture == "pre_suit",
                "s01_patch": {"posture": "pre_suit", "unlock_prep": True},
                "next_step": 4,
            },
            {
                "id": "served",
                "icon": "📬",
                "label": "Served / Answered",
                "sublabel": "Arm Answer deadline, disclosures & response packet",
                "active": posture == "served",
                "s01_patch": {"posture": "served", "unlock_prep": True},
                "next_step": 4,
            },
            {
                "id": "discovery",
                "icon": "🎙️",
                "label": "Already in Discovery",
                "sublabel": "Unlock Station 11–15 discovery, motions & trial prep",
                "active": posture == "discovery",
                "s01_patch": {"posture": "discovery", "unlock_prep": True},
                "next_step": 4,
            },
        ],
    }

    step4_prompt = (
        "Drop the Petition/Citation you were served with — or tell me who sued you, the date you were served, and your side of the facts below."
        if role == "defendant"
        else "Drop contracts, invoices, or texts — or tell me who owes you, what happened, key dates, and the dollar amount below."
    )

    summary_pills = [
        "Defendant" if role == "defendant" else "Plaintiff",
        tier_labels.get(tier, tier.upper()),
        {"pre_suit": "Pre-Filing", "served": "Served / Answered", "discovery": "In Discovery"}.get(posture, posture),
    ]

    packet_docs = departure_packet.resolve_ordered_packet_specs(
        (case.jurisdiction or "TX").upper(),
        role or "plaintiff",
        tier,
        case.fee_path or "pay_fee",
        track="civil",
    )

    initial_step = 1
    if role in ("plaintiff", "defendant"):
        initial_step = 4 if case.court_tier else 2

    civ_drop = (
        "📂 Drop the Petition & Citation You Were Served With"
        if role == "defendant"
        else "📂 Drop Contracts, Invoices, Receipts, Demand Letters, or Texts"
    )
    civ_next_cta = (
        "Continue to Answer Deadline & Default Guard (S03) →"
        if role == "defendant"
        else "Continue to Limitations & Pre-Suit Deadlines (S03) →"
    )

    # 6-Branch Exact Civil Next-Document Chain (JP / County / District × Plaintiff / Defendant)
    if role == "defendant":
        civil_doc_chain = {
            "branch_code": f"CIV_DEF_{tier.upper()}",
            "branch_label": f"Civil Defendant — {tier_labels.get(tier, tier.upper())}",
            "presuit_question": "",
            "presuit_doc": None,
            "lead_question": "Have you filed your Original Answer & served Plaintiff (TRCP 21a)?",
            "lead_doc": {
                "id": "tx_05_original_answer",
                "title": "Defendant's Original Answer (TRCP 92–94)",
                "date_field": "served_on",
            },
            "companion_docs": [
                {"id": "tx_13_certificate_of_service", "title": "Certificate of Service (TRCP 21a)"},
                {"id": "tx_06_counterclaim_crossclaim", "title": "Counterclaim / Cross-Claim (TRCP 97 — Optional)"},
                {"id": "tx_04_statement_of_inability", "title": "Statement of Inability to Afford Costs (TRCP 145)"},
            ],
        }
    else:
        civil_doc_chain = {
            "branch_code": f"CIV_PLT_{tier.upper()}",
            "branch_label": f"Civil Plaintiff — {tier_labels.get(tier, tier.upper())}",
            "presuit_question": "Does your claim require a Texas pre-suit notice (DTPA 60d / Ins. § 542A 61d / RCLA 60d / TTCA 6mo)?",
            "presuit_doc": None,
            "lead_question": "Have you filed your Original Petition & Citation Request?",
            "lead_doc": {
                "id": "tx_01_original_petition",
                "title": "Small Claims Original Petition (TRCP 502.2)" if tier == "jp" else "Plaintiff's Original Petition (TRCP 47 & 79)",
                "date_field": "filed_on",
            },
            "companion_docs": [
                *(
                    [{"id": "tx_02_civil_case_info_sheet", "title": "Civil Case Information Sheet (TRCP 78a — Required)"}]
                    if tier in ("county", "district")
                    else []
                ),
                {"id": "tx_03_request_for_citation", "title": "Request for Issuance of Citation (TRCP 501.1)" if tier == "jp" else "Request for Issuance of Citation (TRCP 99)"},
                {"id": "tx_10_military_status_affidavit", "title": "SCRA Military Status Affidavit (50 U.S.C. § 3931)"},
                {"id": "tx_09_cert_last_known_address", "title": "Certificate of Last Known Mailing Address (TRCP 239a)"},
            ],
        }

    return {
        "kit_id": f"tx_civil_{role or 'plaintiff'}_{'jp' if tier == 'jp' else 'county_district'}",
        "track": "civil",
        "subtrack": tier,
        "wing_badge": "Civil Courthouse Wing (TRCP)",
        "header_label": "🧭 GUIDED CIVIL CHECK-IN",
        "label": f"Civil {'Defendant' if role == 'defendant' else 'Plaintiff'} — {tier_labels.get(tier, tier.upper())}",
        "initial_step": initial_step,
        "steps": [step1, step2, step3],
        "step4_prompt": step4_prompt,
        "drop_zone_label": civ_drop,
        "next_station": "S03",
        "next_cta_label": civ_next_cta,
        "summary_pills": summary_pills,
        "calendar_actions": [],
        "packet_docs": packet_docs,
        "doc_chain": civil_doc_chain,
    }


def resolve_case_kit_spec(case: Case) -> dict[str, Any]:
    """Return the active cartridge-owned KitSpec for any Texas case."""
    trk = (case.track or "civil").strip().lower()
    if trk == "eviction":
        return _eviction_kit_spec(case)
    if trk == "family":
        return _family_kit_spec(case)
    if trk == "municipal":
        from cf2.cartridges import tx_municipal

        m6 = dict(case.m6_state or {})
        muni = dict(m6.get("municipal_meta") or {})
        summary = tx_municipal.evaluate_municipal_summary(muni, case_m6_state=m6)
        doors = list(summary.get("doors") or [])
        eligible_doors = [d for d in doors if d.get("eligible", True)]
        ineligible_doors = [d for d in doors if not d.get("eligible", True)]

        requested_door = str(muni.get("chosen_door") or "deferred").strip().lower()
        selected_door = next((d for d in eligible_doors if d["id"] == requested_door), None)
        if selected_door is None:
            selected_door = eligible_doors[0] if eligible_doors else (doors[0] if doors else {"id": "contest", "title": "Contest Ticket", "rule": "CCP Art. 45A.151", "pdf_ids": ["tx_mun_05_not_guilty_morton"]})
        door = str(selected_door.get("id") or "deferred")

        branch_codes = {
            "deferred": "T1",
            "dsc": "T2",
            "compliance": "T3",
            "ability": "T4",
            "contest": "T5",
        }
        door_companions = {
            "deferred": [
                {"slot": "t08_filing_receipt", "label": "Clerk Filing / Special Expense Fee Receipt", "rule": "CCP Art. 45A.302"},
                {"slot": "t10_dismissal_order", "label": "Signed Deferral Dismissal Order (Day 90-180)", "rule": "CCP Art. 45A.305"},
            ],
            "dsc": [
                {"slot": "t08_filing_receipt", "label": "Court DSC Approval Order + Court Costs Receipt", "rule": "CCP Art. 45A.352"},
                {"slot": "t09_completion_proof", "label": "TDLR 6-Hr DSC Certificate + TX DPS Type 3A Record (90d)", "rule": "CCP Arts. 45A.355-45A.356"},
                {"slot": "t10_dismissal_order", "label": "Signed DSC Dismissal Order", "rule": "CCP Art. 45A.357"},
            ],
            "compliance": [
                {"slot": "t09_completion_proof", "label": "Dated Renewal / Remedy Proof (Within 20 Working Days)", "rule": "Transp. Code §§ 502.407 / 521.026"},
                {"slot": "t10_dismissal_order", "label": "Clerk Administrative Dismissal Receipt ($10-$20 fee)", "rule": "Transp. Code § 502.407"},
            ],
            "ability": [
                {"slot": "t08_filing_receipt", "label": "Ability-to-Pay / Indigency Docket Receipt", "rule": "CCP Art. 45A.251 & Art. 1.053"},
                {"slot": "t10_dismissal_order", "label": "Signed Payment Plan / Community Service / Waiver Order", "rule": "CCP Arts. 45A.254 / 45A.257"},
            ],
            "contest": [
                {"slot": "t08_filing_receipt", "label": "Filed Not Guilty Plea + Art. 39.14 Discovery Request Receipt", "rule": "CCP Arts. 45A.151 & 39.14"},
                {"slot": "t09_completion_proof", "label": "Prosecutor Discovery Production (Dashcam / Radar Logs)", "rule": "CCP Art. 39.14"},
                {"slot": "t10_dismissal_order", "label": "Dismissal or Trial Disposition Order", "rule": "CCP Ch. 45A"},
            ],
        }
        lead_pdf = (selected_door.get("pdf_ids") or ["tx_mun_01_deferred_disposition"])[0]
        packet_docs = [
            {
                "code": "PKT-01",
                "pdf_id": lead_pdf,
                "label": str(selected_door.get("title") or "Traffic Resolution Motion"),
                "rule": str(selected_door.get("rule") or "CCP Ch. 45A"),
                "required": True,
            }
        ]
        muni_doc_chain = {
            "branch_code": branch_codes.get(door, "T1"),
            "branch_label": f"Texas Traffic Ticket — {selected_door.get('title', door.title())}",
            "starting_proof": "Citation / Ticket Photo or PDF (TRCP 21c Redacted)",
            "pre_suit_doc": None,
            "lead_doc": {
                "pdf_id": lead_pdf,
                "label": str(selected_door.get("title") or door.title()),
                "rule": str(selected_door.get("rule") or "CCP Ch. 45A"),
            },
            "companion_docs": door_companions.get(door, []),
            "eligible_doors": [d["id"] for d in eligible_doors],
            "ineligible_doors": [
                {"id": d["id"], "title": d["title"], "disqualifiers": list(d.get("disqualifiers") or [])}
                for d in ineligible_doors
            ],
        }
        return {
            "kit_id": f"tx_municipal_{door}",
            "track": "municipal",
            "subtrack": door,
            "wing_badge": "Traffic Ticket Resolution (CCP Ch. 45A)",
            "header_label": "🚦 TRAFFIC TICKET RESOLUTION",
            "label": f"Texas Traffic Ticket — {selected_door.get('title', door.title())}",
            "initial_step": 1,
            "steps": [],
            "step4_prompt": "",
            "summary_pills": [str(selected_door.get("title") or door.title()).split(" — ")[0]],
            "calendar_actions": [],
            "packet_docs": packet_docs,
            "doc_chain": muni_doc_chain,
        }
    return _civil_kit_spec(case)
