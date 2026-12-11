"""Blank Fillable AcroForm PDF catalog & generator for all 6 Law Library Filing Cabinet Drawers.

Maps the 23 Texas civil motions & companion templates across the 6 filing cabinet drawers
(4 drawers on Left Cabinet: Stages 1-4; top 2 drawers on Right Cabinet: Stage 5 + Companions).
Every generated PDF is a clean, BLANK interactive AcroForm PDF ready to fill & save in Adobe Acrobat.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import fitz  # PyMuPDF

from app.services.pdf_templates_service import (
    _add_checkbox_widget,
    _add_text_widget,
    _build_tx_business_records_affidavit_pdf,
    _build_tx_proposed_order_pdf,
    _build_tx_unsworn_declaration_pdf,
    _draw_tx_caption_block,
    _working_dir,
)


TEXAS_DRAWER_MOTIONS: list[dict[str, Any]] = [
    # ── LEFT CABINET · DRAWER 1 (STAGE 1: Early & Threshold Motions) ──
    {
        "id": "tx_transfer_venue",
        "drawer_id": "early_threshold",
        "title": "Motion to Transfer Venue",
        "rule_citation": "TRCP 86",
        "party_tag": "Defendant",
        "requires_verification": False,
        "requires_conference": False,
        "requires_separate_order": True,
        "heading": "MOTION TO TRANSFER VENUE",
        "section1_label": "1. SPECIFIC DENIAL OF PLAINTIFF'S VENUE FACTS & PROPER TEXAS COUNTY (TRCP 86(3)):",
        "section2_label": "2. COUNTY REQUESTED FOR TRANSFER & LEGAL BASIS (Mandatory / Permissive Venue):",
        "filename": "TX_Motion_to_Transfer_Venue_TRCP86_Blank.pdf",
    },
    {
        "id": "tx_special_exceptions",
        "drawer_id": "early_threshold",
        "title": "Special Exceptions",
        "rule_citation": "TRCP 90 & 91",
        "party_tag": "Both",
        "requires_verification": False,
        "requires_conference": True,
        "requires_separate_order": True,
        "heading": "SPECIAL EXCEPTIONS TO OPPOSING PLEADING",
        "section1_label": "1. EXACT PARAGRAPHS / DEFECTS CHALLENGED IN OPPOSING PLEADING (TRCP 91):",
        "section2_label": "2. REQUESTED COURT ORDER TO REPLEAD WITH SPECIFICITY OR STRIKE:",
        "filename": "TX_Special_Exceptions_TRCP90_91_Blank.pdf",
    },
    {
        "id": "tx_rule_91a_dismiss",
        "drawer_id": "early_threshold",
        "title": "Rule 91a Motion to Dismiss Baseless Cause of Action",
        "rule_citation": "TRCP 91a",
        "party_tag": "Defendant",
        "requires_verification": False,
        "requires_conference": False,
        "requires_separate_order": True,
        "heading": "RULE 91a MOTION TO DISMISS BASELESS CAUSE OF ACTION",
        "section1_label": "1. EACH CAUSE OF ACTION CHALLENGED & WHY IT HAS NO BASIS IN LAW OR FACT (TRCP 91a.2):",
        "section2_label": "2. REQUESTED DISMISSAL RELIEF (Note: Check TRCP 91a.7 Fee-Shifting Notice):",
        "filename": "TX_Rule_91a_Motion_to_Dismiss_Blank.pdf",
    },
    {
        "id": "tx_substituted_service",
        "drawer_id": "early_threshold",
        "title": "Motion for Substituted Service",
        "rule_citation": "TRCP 106(b)",
        "party_tag": "Plaintiff",
        "requires_verification": True,
        "requires_conference": False,
        "requires_separate_order": True,
        "heading": "MOTION FOR SUBSTITUTED SERVICE (TRCP 106(b))",
        "section1_label": "1. PRIOR PERSONAL SERVICE ATTEMPTS & CONFIRMED LOCATION OF DEFENDANT:",
        "section2_label": "2. PROPOSED ALTERNATIVE SERVICE METHOD (Door Posting / Email / Social Media):",
        "filename": "TX_Motion_Substituted_Service_TRCP106b_Blank.pdf",
    },
    {
        "id": "tx_default_judgment",
        "drawer_id": "early_threshold",
        "title": "Motion for Default Judgment",
        "rule_citation": "TRCP 239 & 503.1 (JP)",
        "party_tag": "Plaintiff",
        "requires_verification": True,
        "requires_conference": False,
        "requires_separate_order": True,
        "heading": "MOTION FOR DEFAULT JUDGMENT",
        "section1_label": "1. SERVICE DATE, RETURN OF CITATION ON FILE (10+ DAYS), & FAILURE TO ANSWER:",
        "section2_label": "2. DAMAGES / LIQUIDATED AMOUNT & SCRA NON-MILITARY / LAST KNOWN ADDRESS NOTES:",
        "filename": "TX_Motion_for_Default_Judgment_TRCP239_Blank.pdf",
    },
    # ── LEFT CABINET · DRAWER 2 (STAGE 2: Deadlines & Case Management) ──
    {
        "id": "tx_continuance",
        "drawer_id": "scheduling_case",
        "title": "Motion for Continuance",
        "rule_citation": "TRCP 251 & 252",
        "party_tag": "Both",
        "requires_verification": True,
        "requires_conference": True,
        "requires_separate_order": True,
        "heading": "VERIFIED MOTION FOR CONTINUANCE",
        "section1_label": "1. CURRENT HEARING/TRIAL DATE & SPECIFIC SUFFICIENT CAUSE FOR RESET (TRCP 251/252):",
        "section2_label": "2. CONFIRMATION NOT SOUGHT FOR DELAY ONLY & REQUESTED NEW DATE WINDOW:",
        "filename": "TX_Motion_for_Continuance_TRCP251_252_Blank.pdf",
    },
    {
        "id": "tx_extension_time",
        "drawer_id": "scheduling_case",
        "title": "Motion for Extension of Time / Leave to File Late",
        "rule_citation": "TRCP 5",
        "party_tag": "Both",
        "requires_verification": False,
        "requires_conference": True,
        "requires_separate_order": True,
        "heading": "MOTION FOR EXTENSION OF TIME / LEAVE TO FILE",
        "section1_label": "1. DEADLINE AT ISSUE & GOOD CAUSE FOR EXTENSION (TRCP 5):",
        "section2_label": "2. REQUESTED NEW DEADLINE DATE & LACK OF PREJUDICE TO OPPOSING PARTY:",
        "filename": "TX_Motion_Extension_of_Time_TRCP5_Blank.pdf",
    },
    {
        "id": "tx_remote_appearance",
        "drawer_id": "scheduling_case",
        "title": "Motion to Appear Remotely (Zoom / Phone)",
        "rule_citation": "TRCP 21d",
        "party_tag": "Both",
        "requires_verification": False,
        "requires_conference": True,
        "requires_separate_order": True,
        "heading": "MOTION TO APPEAR ELECTRONICALLY / REMOTELY (TRCP 21d)",
        "section1_label": "1. SCHEDULED HEARING DATE/TIME & REASON FOR REMOTE APPEARANCE (Distance / Cost / Health):",
        "section2_label": "2. VIDEO/TELEPHONE ACCESS CONFIRMATION & EMAIL/PHONE FOR COURT LINK:",
        "filename": "TX_Motion_Remote_Appearance_TRCP21d_Blank.pdf",
    },
    {
        "id": "tx_leave_amend",
        "drawer_id": "scheduling_case",
        "title": "Motion for Leave to Amend Pleadings",
        "rule_citation": "TRCP 63",
        "party_tag": "Both",
        "requires_verification": False,
        "requires_conference": True,
        "requires_separate_order": True,
        "heading": "MOTION FOR LEAVE TO FILE AMENDED PLEADING (TRCP 63)",
        "section1_label": "1. PLEADING TO BE AMENDED & SUMMARY OF NEW FACTS OR CLAIMS/DEFENSES:",
        "section2_label": "2. WHY AMENDMENT WILL NOT OPERATE AS SURPRISE OR PREJUDICE:",
        "filename": "TX_Motion_Leave_to_Amend_TRCP63_Blank.pdf",
    },
    {
        "id": "tx_consolidate_sever",
        "drawer_id": "scheduling_case",
        "title": "Motion to Consolidate / Sever",
        "rule_citation": "TRCP 41 & 174",
        "party_tag": "Both",
        "requires_verification": False,
        "requires_conference": True,
        "requires_separate_order": True,
        "heading": "MOTION TO CONSOLIDATE OR SEVER CLAIMS/ACTIONS",
        "section1_label": "1. RELATED CAUSE NUMBERS OR CLAIMS/PARTIES AT ISSUE (TRCP 41 / 174):",
        "section2_label": "2. JUDICIAL EFFICIENCY & AVOIDANCE OF PREJUDICE:",
        "filename": "TX_Motion_Consolidate_Sever_TRCP41_174_Blank.pdf",
    },
    # ── LEFT CABINET · DRAWER 3 (STAGE 3: Discovery & Evidence Motions) ──
    {
        "id": "tx_compel_discovery",
        "drawer_id": "discovery_evidence",
        "title": "Motion to Compel Disclosures / Discovery",
        "rule_citation": "TRCP 194, 196, 197 & 215.1",
        "party_tag": "Both",
        "requires_verification": False,
        "requires_conference": True,
        "requires_separate_order": True,
        "heading": "MOTION TO COMPEL DISCLOSURES / DISCOVERY RESPONSES",
        "section1_label": "1. OVERDUE TRCP 194 DISCLOSURES OR SERVED DISCOVERY REQUESTS & DUE DATES:",
        "section2_label": "2. SPECIFIC ORDER REQUESTED UNDER TRCP 215.1 (Production Deadline / Overruling Objections):",
        "filename": "TX_Motion_to_Compel_Discovery_TRCP215_Blank.pdf",
    },
    {
        "id": "tx_protective_order",
        "drawer_id": "discovery_evidence",
        "title": "Motion for Protective Order",
        "rule_citation": "TRCP 192.6",
        "party_tag": "Both",
        "requires_verification": False,
        "requires_conference": True,
        "requires_separate_order": True,
        "heading": "MOTION FOR PROTECTIVE ORDER (TRCP 192.6)",
        "section1_label": "1. SPECIFIC DISCOVERY REQUESTS CHALLENGED (Undue Burden / Harassment / Privacy):",
        "section2_label": "2. SPECIFIC PROTECTION OR LIMITATION REQUESTED FROM THE COURT:",
        "filename": "TX_Motion_Protective_Order_TRCP192_6_Blank.pdf",
    },
    {
        "id": "tx_quash_subpoena",
        "drawer_id": "discovery_evidence",
        "title": "Motion to Quash Subpoena / Deposition Notice",
        "rule_citation": "TRCP 176.6 & 199.4",
        "party_tag": "Both",
        "requires_verification": False,
        "requires_conference": True,
        "requires_separate_order": True,
        "heading": "MOTION TO QUASH SUBPOENA OR DEPOSITION NOTICE",
        "section1_label": "1. SUBPOENA / DEPOSITION DATE SERVED & OBJECTION TO TIME, PLACE, OR SCOPE (3-Day Stay TRCP 199.4):",
        "section2_label": "2. REQUESTED RELIEF (Quash / Reschedule / Narrow Subpoena):",
        "filename": "TX_Motion_to_Quash_TRCP176_199_Blank.pdf",
    },
    {
        "id": "tx_withdraw_admissions",
        "drawer_id": "discovery_evidence",
        "title": "Motion to Withdraw or Amend Deemed Admissions",
        "rule_citation": "TRCP 198.3",
        "party_tag": "Both",
        "requires_verification": True,
        "requires_conference": True,
        "requires_separate_order": True,
        "heading": "MOTION TO WITHDRAW OR AMEND DEEMED ADMISSIONS (TRCP 198.3)",
        "section1_label": "1. GOOD CAUSE SHOWING (Accident or Mistake, Not Conscious Indifference — TRCP 198.3(a)):",
        "section2_label": "2. NO UNDUE PREJUDICE & MERITS PRESENTATION SERVED (TRCP 198.3(b)):",
        "filename": "TX_Motion_Withdraw_Deemed_Admissions_TRCP198_3_Blank.pdf",
    },
    # ── LEFT CABINET · DRAWER 4 (STAGE 4: Dispositive & Trial Motions) ──
    {
        "id": "tx_summary_judgment",
        "drawer_id": "dispositive_trial",
        "title": "Traditional / No-Evidence Summary Judgment (or Response)",
        "rule_citation": "TRCP 166a(c) & 166a(i)",
        "party_tag": "Both",
        "requires_verification": False,
        "requires_conference": False,
        "requires_separate_order": True,
        "heading": "MOTION FOR SUMMARY JUDGMENT / WRITTEN RESPONSE (TRCP 166a)",
        "section1_label": "1. CLAIMS/DEFENSES AT ISSUE & SPECIFIC GROUNDS (21-Day Hearing Notice / 7-Day Response Cutoff):",
        "section2_label": "2. SUMMARY JUDGMENT EVIDENCE INDEX (Attach Authenticated Exhibits + Sworn Declaration TRCP 166a(f)):",
        "filename": "TX_Summary_Judgment_TRCP166a_Blank.pdf",
    },
    {
        "id": "tx_motion_in_limine",
        "drawer_id": "dispositive_trial",
        "title": "Motion in Limine",
        "rule_citation": "TRE 103(d)",
        "party_tag": "Both",
        "requires_verification": False,
        "requires_conference": True,
        "requires_separate_order": True,
        "heading": "MOTION IN LIMINE (PRETRIAL JURY EXCLUSION)",
        "section1_label": "1. NUMBERED MATTERS OPPOSING PARTY MUST NOT MENTION WITHOUT APPROACHING BENCH:",
        "section2_label": "2. EVIDENTIARY BASIS (Relevance TRE 401/402 · Unfair Prejudice TRE 403 · Hearsay TRE 802):",
        "filename": "TX_Motion_in_Limine_TRE103d_Blank.pdf",
    },
    {
        "id": "tx_exclude_untimely",
        "drawer_id": "dispositive_trial",
        "title": "Motion to Exclude / Strike Untimely Witness or Exhibit",
        "rule_citation": "TRCP 193.6",
        "party_tag": "Both",
        "requires_verification": False,
        "requires_conference": True,
        "requires_separate_order": True,
        "heading": "MOTION TO EXCLUDE UNTIMELY WITNESS OR EVIDENCE (TRCP 193.6)",
        "section1_label": "1. UNDISCLOSED WITNESSES OR EXHIBITS & DISCOVERY DEADLINE MISSED:",
        "section2_label": "2. UNFAIR SURPRISE / PREJUDICE & MANDATORY EXCLUSION UNDER TRCP 193.6:",
        "filename": "TX_Motion_Exclude_Evidence_TRCP193_6_Blank.pdf",
    },
    # ── RIGHT CABINET · DRAWER 1 (STAGE 5: Post-Judgment & Relief Motions) ──
    {
        "id": "tx_new_trial_craddock",
        "drawer_id": "post_judgment",
        "title": "Motion for New Trial / Set Aside Default (Craddock)",
        "rule_citation": "TRCP 320, 329b & 505.3 (JP)",
        "party_tag": "Both",
        "requires_verification": True,
        "requires_conference": False,
        "requires_separate_order": True,
        "heading": "MOTION FOR NEW TRIAL / TO SET ASIDE DEFAULT JUDGMENT",
        "section1_label": "1. DATE JUDGMENT SIGNED (30-Day Cutoff TRCP 329b / 14-Day JP TRCP 505.3) & GROUNDS:",
        "section2_label": "2. CRADDOCK ELEMENTS (Accident/Mistake · Meritorious Defense · No Delay/Injury) & SWORN PROOF:",
        "filename": "TX_Motion_New_Trial_Set_Aside_Default_TRCP329b_Blank.pdf",
    },
    {
        "id": "tx_modify_judgment",
        "drawer_id": "post_judgment",
        "title": "Motion to Modify, Correct, or Reform Judgment",
        "rule_citation": "TRCP 329b(g)",
        "party_tag": "Both",
        "requires_verification": False,
        "requires_conference": True,
        "requires_separate_order": True,
        "heading": "MOTION TO MODIFY, CORRECT, OR REFORM JUDGMENT (TRCP 329b(g))",
        "section1_label": "1. DATE JUDGMENT SIGNED & EXACT ERRORS TO CORRECT (Calculation / Names / Interest / Costs):",
        "section2_label": "2. EXACT CORRECTED JUDGMENT LANGUAGE REQUESTED:",
        "filename": "TX_Motion_Modify_Judgment_TRCP329bg_Blank.pdf",
    },
    {
        "id": "tx_reinstate_dwop",
        "drawer_id": "post_judgment",
        "title": "Verified Motion to Reinstate (After DWOP Dismissal)",
        "rule_citation": "TRCP 165a(3)",
        "party_tag": "Plaintiff",
        "requires_verification": True,
        "requires_conference": False,
        "requires_separate_order": True,
        "heading": "VERIFIED MOTION TO REINSTATE CASE (TRCP 165a(3))",
        "section1_label": "1. DATE OF DISMISSAL ORDER (Strict 30-Day Cutoff) & REASON FOR MISSED DOCKET/APPEARANCE:",
        "section2_label": "2. SHOWING FAILURE WAS ACCIDENT OR MISTAKE (NOT INTENTIONAL OR CONSCIOUS INDIFFERENCE):",
        "filename": "TX_Verified_Motion_to_Reinstate_TRCP165a_Blank.pdf",
    },
    # ── RIGHT CABINET · DRAWER 2 (COMPANIONS: Sworn & Order Templates) ──
    {
        "id": "tx_companion_proposed_order",
        "drawer_id": "companions",
        "title": "Proposed Order (Separate PDF for Judge Signature)",
        "rule_citation": "eFileTexas Separate-PDF Standard",
        "party_tag": "Both",
        "requires_verification": False,
        "requires_conference": False,
        "requires_separate_order": False,
        "special_builder": "proposed_order",
        "filename": "TX_Proposed_Order_Blank_Fillable.pdf",
    },
    {
        "id": "tx_companion_unsworn_decl",
        "drawer_id": "companions",
        "title": "Texas Unsworn Declaration (No-Notary Sworn Statement)",
        "rule_citation": "Tex. Civ. Prac. & Rem. Code § 132.001",
        "party_tag": "Both",
        "requires_verification": True,
        "requires_conference": False,
        "requires_separate_order": False,
        "special_builder": "unsworn_decl",
        "filename": "TX_Unsworn_Declaration_CPRC_132_001_Blank.pdf",
    },
    {
        "id": "tx_companion_business_records",
        "drawer_id": "companions",
        "title": "Business Records Affidavit (Self-Authentication)",
        "rule_citation": "Tex. R. Evid. 902(10) & 803(6)",
        "party_tag": "Both",
        "requires_verification": True,
        "requires_conference": False,
        "requires_separate_order": False,
        "special_builder": "business_records",
        "filename": "TX_Business_Records_Affidavit_TRE_902_10_Blank.pdf",
    },
]


def get_motion_spec(motion_id: str) -> dict[str, Any] | None:
    for m in TEXAS_DRAWER_MOTIONS:
        if m["id"] == motion_id:
            return m
    return None


def generate_blank_motion_pdf(motion_id: str) -> Path:
    """Build a fresh, BLANK interactive AcroForm PDF for a specific Texas motion."""
    spec = get_motion_spec(motion_id)
    if not spec:
        raise KeyError(f"Unknown Texas motion template '{motion_id}'.")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_path = _working_dir() / f"BLANK_{stamp}_{spec['filename']}"

    special = spec.get("special_builder")
    if special == "proposed_order":
        _build_tx_proposed_order_pdf(out_path)
        return out_path
    if special == "unsworn_decl":
        _build_tx_unsworn_declaration_pdf(out_path)
        return out_path
    if special == "business_records":
        _build_tx_business_records_affidavit_pdf(out_path)
        return out_path

    # Standard 1- or 2-page blank fillable Texas Motion PDF
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)  # US Letter 8.5 x 11
    order_note = " · File Proposed Order as a Separate PDF" if spec.get("requires_separate_order") else ""
    y = _draw_tx_caption_block(
        page,
        spec["heading"],
        f"Blank Fillable AcroForm PDF · {spec['rule_citation']}{order_note}",
    )

    _add_text_widget(
        page,
        fitz.Rect(54, y + 14, 558, y + 168),
        "section_1_grounds",
        spec["section1_label"],
        multiline=True,
    )
    _add_text_widget(
        page,
        fitz.Rect(54, y + 190, 558, y + 296),
        "section_2_relief",
        spec["section2_label"],
        multiline=True,
    )

    next_y = y + 318
    if spec.get("requires_conference"):
        _add_text_widget(
            page,
            fitz.Rect(54, next_y, 558, next_y + 44),
            "certificate_of_conference",
            "CERTIFICATE OF CONFERENCE (TRCP 191.2 / Local Rules — Date, Method & Opposing Party Position):",
            multiline=True,
        )
        next_y += 62

    # TRCP 57 Signature Block
    page.insert_text(fitz.Point(54, next_y), "RESPECTFULLY SUBMITTED (TRCP 57 Pro Se Signature Block):", fontsize=9.5, fontname="hebo")
    _add_text_widget(page, fitz.Rect(54, next_y + 18, 295, next_y + 36), "signer_name", "Printed Name & Signature (/s/):")
    _add_text_widget(page, fitz.Rect(315, next_y + 18, 558, next_y + 36), "signer_email", "Required e-Service Email (TRCP 57):")
    _add_text_widget(page, fitz.Rect(54, next_y + 52, 295, next_y + 70), "signer_address", "Mailing Address:")
    _add_text_widget(page, fitz.Rect(315, next_y + 52, 558, next_y + 70), "signer_phone", "Telephone Number:")

    # TRCP 21a Certificate of Service
    cy = next_y + 92
    page.insert_text(fitz.Point(54, cy), "CERTIFICATE OF SERVICE (TRCP 21a):", fontsize=9.5, fontname="hebo")
    _add_checkbox_widget(page, fitz.Rect(54, cy + 10, 68, cy + 24), "served_efile", "Served via eFileTexas Electronic Service Manager")
    _add_checkbox_widget(page, fitz.Rect(320, cy + 10, 334, cy + 24), "served_other", "Served via Mail / Email / Hand Delivery")
    _add_text_widget(page, fitz.Rect(54, cy + 40, 220, cy + 58), "service_date", "Date Served:")
    _add_text_widget(page, fitz.Rect(240, cy + 40, 558, cy + 58), "served_party", "Opposing Party / Counsel Served:")

    # Page 2: Statutory Verification / Unsworn Declaration when required by Texas rule
    if spec.get("requires_verification"):
        p2 = doc.new_page(width=612, height=792)
        p2.insert_textbox(
            fitz.Rect(54, 48, 558, 76),
            "VERIFICATION BY UNSWORN DECLARATION (NO NOTARY REQUIRED)",
            fontsize=12.5,
            fontname="hebo",
            align=fitz.TEXT_ALIGN_CENTER,
        )
        p2.insert_textbox(
            fitz.Rect(54, 74, 558, 94),
            f"Tex. Civ. Prac. & Rem. Code § 132.001 · Required Verification for {spec['title']} ({spec['rule_citation']})",
            fontsize=8.5,
            fontname="helv",
            color=(0.35, 0.38, 0.44),
            align=fitz.TEXT_ALIGN_CENTER,
        )
        _add_text_widget(p2, fitz.Rect(54, 122, 320, 142), "verif_full_name", "My full name is:")
        _add_text_widget(p2, fitz.Rect(340, 122, 558, 142), "verif_dob", "Date of Birth (check TRCP 21c):")
        _add_text_widget(p2, fitz.Rect(54, 164, 558, 184), "verif_address", "My address (Street, City, State, Zip, Country):")
        p2.insert_textbox(
            fitz.Rect(54, 200, 558, 248),
            "I am the movant in the foregoing motion. I have read the motion, and every factual statement "
            "contained therein is within my personal knowledge and is true and correct. "
            "I declare under penalty of perjury that the foregoing is true and correct.",
            fontsize=10,
            fontname="helv",
        )
        _add_text_widget(p2, fitz.Rect(54, 272, 290, 292), "verif_county", "Executed in County, State of Texas:")
        _add_text_widget(p2, fitz.Rect(310, 272, 430, 292), "verif_date", "Date Signed:")
        _add_text_widget(p2, fitz.Rect(445, 272, 558, 292), "verif_signature", "Declarant Signature (/s/):")

    doc.save(str(out_path))
    doc.close()
    return out_path
