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
            "title": "2. Did this person ever have a lease or permission to live there?",
            "mode": "pick_advance",
            "choices": [
                {
                    "id": "landlord_eviction",
                    "icon": "📝",
                    "label": "Yes — Tenant (Lease / Oral Permission)",
                    "sublabel": "Unpaid rent, lease breach, or holdover (TRCP 510)",
                    "active": sub == "landlord_eviction",
                    "eviction_patch": {"subtrack": "landlord_eviction", "ground": "nonpayment", "had_lawful_entry": True},
                    "next_step": 3,
                },
                {
                    "id": "squatter",
                    "icon": "🚪",
                    "label": "No — Squatter / Unauthorized Occupant",
                    "sublabel": "Never had lease/permission -> 4-day Summary Disposition",
                    "active": sub == "squatter",
                    "eviction_patch": {"subtrack": "squatter", "ground": "squatter", "had_lawful_entry": False},
                    "next_step": 3,
                },
            ],
        }

    # Step 3: Subtrack-specific statutory compliance check
    if sub == "landlord_eviction":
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
            "next_label": "Next: Drop Papers or Tell Your Story →",
        }
    elif sub == "squatter":
        step3 = {
            "step": 3,
            "title": "3. Confirm Squatter Summary Disposition Eligibility (SB 38)",
            "note": "Summary Disposition (4-day occupant response) is ONLY allowed if the occupant is NOT a current/former tenant, subtenant, or family member and never entered lawfully.",
            "mode": "pick_advance",
            "choices": [
                {
                    "id": "squatter_ok",
                    "icon": "✓",
                    "label": "Confirmed — Never Had Permission",
                    "sublabel": "Proceed to 4-day Summary Disposition kit",
                    "active": ev_meta.get("had_lawful_entry") is False,
                    "eviction_patch": {"subtrack": "squatter", "had_lawful_entry": False},
                    "next_step": 4,
                },
                {
                    "id": "squatter_switch",
                    "icon": "↩️",
                    "label": "Actually Had Permission -> Switch to Standard Eviction",
                    "sublabel": "Move to standard Landlord Eviction (TRCP 510)",
                    "active": False,
                    "eviction_patch": {"subtrack": "landlord_eviction", "had_lawful_entry": True},
                    "next_step": 3,
                },
            ],
        }
    elif sub == "tenant_defense":
        step3 = {
            "step": 3,
            "title": "3. Where does your eviction stand right now?",
            "mode": "pick_advance",
            "choices": [
                {
                    "id": "notice_only",
                    "icon": "📝",
                    "label": "Notice on Door Only",
                    "sublabel": "Check for premature or missing Pay-or-Vacate defects",
                    "active": case.posture == "pre_suit",
                    "s01_patch": {"posture": "pre_suit"},
                    "eviction_patch": {"subtrack": "tenant_defense"},
                    "next_step": 4,
                },
                {
                    "id": "served_citation",
                    "icon": "📬",
                    "label": "Served JP Citation (Trial Date Set)",
                    "sublabel": "Check >= 4-day service rule & prep Eviction Answer",
                    "active": case.posture == "served",
                    "s01_patch": {"posture": "served"},
                    "eviction_patch": {"subtrack": "tenant_defense"},
                    "next_step": 4,
                },
                {
                    "id": "judgment_entered",
                    "icon": "⚖️",
                    "label": "JP Judgment Entered (5-Day Sworn Appeal)",
                    "sublabel": "Strict 5-day sworn appeal + residential rent registry",
                    "active": case.posture == "judgment",
                    "s01_patch": {"posture": "judgment"},
                    "eviction_patch": {"subtrack": "tenant_defense"},
                    "next_step": 4,
                },
            ],
        }
    elif sub == "repair_remedy":
        step3 = {
            "step": 3,
            "title": "3. Have you already sent a written repair notice (with rent current)?",
            "mode": "pick_advance",
            "choices": [
                {
                    "id": "repair_sent_yes",
                    "icon": "✓",
                    "label": "Yes — Written Notice Already Sent",
                    "sublabel": "Log your notice date (7-day window) & upload photos",
                    "active": ev_meta.get("repair_notice_sent") is True,
                    "eviction_patch": {"subtrack": "repair_remedy", "repair_notice_sent": True},
                    "next_step": 4,
                },
                {
                    "id": "repair_sent_no",
                    "icon": "📝",
                    "label": "Not Yet — Need Written Notice First",
                    "sublabel": "Document the health/safety issue & prep certified notice (§ 92.056)",
                    "active": ev_meta.get("repair_notice_sent") is False,
                    "eviction_patch": {"subtrack": "repair_remedy", "repair_notice_sent": False},
                    "next_step": 4,
                },
            ],
        }
    else:
        step3 = {
            "step": 3,
            "title": "3. Which emergency housing issue is this?",
            "mode": "pick_advance",
            "choices": [
                {
                    "id": "lockout_emergency",
                    "icon": "🚨",
                    "label": "Locked Out / Utilities Shut Off",
                    "sublabel": "Emergency Ex Parte Writ of Reentry (§ 92.009)",
                    "active": ev_meta.get("lockout_kind") == "lockout",
                    "eviction_patch": {"subtrack": "lockout_deposit", "lockout_kind": "lockout"},
                    "next_step": 4,
                },
                {
                    "id": "deposit_held",
                    "icon": "💰",
                    "label": "Security Deposit Not Returned",
                    "sublabel": "30-day statutory return/itemization rule (§ 92.103)",
                    "active": ev_meta.get("lockout_kind") == "deposit",
                    "eviction_patch": {"subtrack": "lockout_deposit", "lockout_kind": "deposit"},
                    "next_step": 4,
                },
            ],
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
        family_subtrack=sub,
    )

    initial_step = 1
    if role in ("plaintiff", "defendant"):
        initial_step = 4 if len(ev_meta) > 1 else 2

    drop_zone_map = {
        "landlord_eviction": "📂 Drop your Lease, Notice to Pay or Vacate, or Rent Ledger",
        "squatter": "📂 Drop Proof of Ownership (Deed / Closing Doc) or Photos",
        "tenant_defense": "📂 Drop your Notice on Door, JP Citation, Rent Receipts, or Repair Notice",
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

    step3 = {
        "step": 3,
        "title": "3. Quick Texas Family Guardrails (TRCP 21c & Statutory Checks)",
        "mode": "toggles_then_next",
        "groups": [
            {
                "label": "Tap any that apply:",
                "choices": [
                    {
                        "id": "has_children",
                        "label": "🧒 Minor Children (Auto-Redacted to Initials)",
                        "active": bool(fmeta.get("has_children")),
                        "family_patch": {"has_children": not bool(fmeta.get("has_children"))},
                    },
                    {
                        "id": "agreed_mode",
                        "label": "🤝 Agreed / Uncontested",
                        "active": bool(fmeta.get("agreed_mode")),
                        "family_patch": {"agreed_mode": not bool(fmeta.get("agreed_mode"))},
                    },
                    {
                        "id": "residency_confirmed",
                        "label": "📍 TX 6mo / County 90d Residency Met",
                        "active": bool(fmeta.get("residency_confirmed")),
                        "family_patch": {"residency_confirmed": not bool(fmeta.get("residency_confirmed"))},
                    },
                    {
                        "id": "family_violence_flag",
                        "label": "⚠️ Safety / Family Violence (§ 6.702(c))",
                        "active": bool(fmeta.get("family_violence_flag")),
                        "family_patch": {"family_violence_flag": not bool(fmeta.get("family_violence_flag"))},
                    },
                ],
            }
        ],
        "next_label": "Next: Drop Papers or Tell Your Story →",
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
    }


def resolve_case_kit_spec(case: Case) -> dict[str, Any]:
    """Return the active cartridge-owned KitSpec for any Texas case."""
    trk = (case.track or "civil").strip().lower()
    if trk == "eviction":
        return _eviction_kit_spec(case)
    if trk == "family":
        return _family_kit_spec(case)
    if trk == "municipal":
        muni = dict((case.m6_state or {}).get("municipal_meta") or {})
        door = str(muni.get("chosen_door") or "deferred").strip().lower()
        return {
            "kit_id": f"tx_municipal_{door}",
            "track": "municipal",
            "subtrack": door,
            "wing_badge": "Traffic Ticket Resolution (CCP Ch. 45A)",
            "header_label": "🚦 TRAFFIC TICKET RESOLUTION",
            "label": f"Texas Traffic Ticket — {door.title()}",
            "initial_step": 1,
            "steps": [],
            "step4_prompt": "",
            "summary_pills": [door.title()],
            "calendar_actions": [],
            "packet_docs": [],
        }
    return _civil_kit_spec(case)
