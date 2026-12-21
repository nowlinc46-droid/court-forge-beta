"""Departure Packet (.zip) + Printable Portal Step Card PDF Builder.

Goal: Educate and send the self-represented litigant to eFileTexas.gov (TX) or
Court Services Online / CSO (BC) with ONE clean .zip containing:
  - 00_STEP_CARD_<TX_eFileTexas|BC_CSO>.pdf  (portal screens, filing codes, fee, receipt to bring back)
  - 01_...pdf, 02_...pdf, ...                (named PDFs in exact portal upload order)

Strictly Non-UPL:
  - Texas: Tex. Gov't Code § 81.101(c)
  - British Columbia: Legal Profession Act, S.B.C. 1998, c. 9, s. 15
  - BC Honesty Rule (Flag 2): BC generated PDFs are labeled Drafting Worksheets
    and the Step Card directs transfer into official prescribed BCSC forms at gov.bc.ca.
"""
from __future__ import annotations

import io
import re
import zipfile
from datetime import datetime, timezone
from typing import Any

import fitz
from sqlalchemy import select
from sqlalchemy.orm import Session

from cf2 import deadlines, library_42
from cf2.models import Case, CaseClaim, Fact, Party

PAGE_W = 612.0
PAGE_H = 792.0
MARGIN_X = 44.0
CONTENT_W = PAGE_W - 2 * MARGIN_X

NAVY = (0.11, 0.21, 0.36)
GOLD = (0.76, 0.56, 0.14)
SLATE = (0.32, 0.38, 0.47)
TEXT_DARK = (0.10, 0.13, 0.18)
MUTED = (0.44, 0.48, 0.54)
LIGHT_BG = (0.96, 0.97, 0.99)
WARN_BG = (1.0, 0.95, 0.89)
WARN_BORDER = (0.78, 0.32, 0.10)
BORDER = (0.78, 0.82, 0.88)
WHITE = (1.0, 1.0, 1.0)


def _clip(s: str, n: int = 120) -> str:
    txt = " ".join(str(s or "").split())
    return txt if len(txt) <= n else txt[: n - 1].rstrip() + "…"


def _slug(s: str) -> str:
    clean = re.sub(r"[^A-Za-z0-9]+", "_", (s or "").strip()).strip("_")
    return clean[:40] or "Case"


def tier_violation_for_case(db: Session, case: Case, target_tier: str | None = None) -> str | None:
    """Return a clear statutory violation message if target_tier (or case.court_tier) is missing or illegal for the ledger/claims."""
    jur = (case.jurisdiction or "TX").upper()
    trk = (case.track or "civil").lower()
    is_family = trk == "family"
    is_criminal = trk == "criminal"
    tier = (target_tier if target_tier is not None else (case.court_tier or "")).strip().lower()
    if not tier:
        return (
            "Select a valid court tier (BC Supreme Court, Small Claims, or CRT) before downloading your Attorney Handoff / Brief."
            if jur == "BC"
            else (
                "Select District Court or County Court at Law before downloading your Texas Family Attorney Handoff / Brief."
                if is_family
                else "Select a valid court tier (JP, County Court, or District Court) before downloading your Attorney Handoff / Brief."
            )
        )
    if jur == "TX" and is_family and tier in ("jp", "business"):
        return (
            "Texas Justice Courts and the Texas Business Court do not have Divorce, Custody (SAPCR), or Family Protective Order jurisdiction "
            "(Tex. Gov't Code §§ 27.031(b), 25A.004(g)) — select District Court or County Court at Law."
        )
    if jur == "TX" and is_criminal:
        crim = (case.m6_state or {}).get("criminal") or {}
        sub = str(crim.get("subtrack") or "expunction").lower()
        lvl = str(crim.get("offense_level") or "class_a_b").lower()
        if sub == "expunction" and tier != "district":
            return (
                "Texas Expunction petitions under Tex. Code Crim. Proc. Ch. 55A (Art. 55A.251) must be filed in "
                "Texas District Court — select District Court."
            )
        if sub == "defense_prep" and lvl != "class_c" and tier in ("jp", "business"):
            return (
                "Class A/B Misdemeanors and Felonies cannot be heard in Justice Court or Texas Business Court "
                "(Tex. Code Crim. Proc. Art. 4.05, 4.07) — select County Court or District Court."
            )
    ledger = deadlines.compute_money_ledger(db, case.id)
    claimed_total = float(ledger.get("claimed_total") or 0.0)
    if jur == "TX" and tier == "jp" and claimed_total > 20000.0:
        return (
            f"Texas Justice Court jurisdiction is capped at $20,000 (Tex. Gov't Code § 27.031). "
            f"Your ledger total is ${claimed_total:,.2f} — select County Court or District Court."
        )
    if jur == "BC":
        if tier == "crt" and claimed_total > 5000.0:
            return (
                f"BC Civil Resolution Tribunal (CRT) small claims cap is $5,000 CAD. "
                f"Your ledger total is ${claimed_total:,.2f} CAD — select Small Claims or BC Supreme Court."
            )
        if tier == "small_claims" and claimed_total > 35000.0:
            return (
                f"BC Provincial Small Claims Court is capped at $35,000 CAD (Small Claims Act). "
                f"Your ledger total is ${claimed_total:,.2f} CAD — select BC Supreme Court."
            )
        if tier in ("crt", "small_claims"):
            has_defam = bool(
                db.scalars(
                    select(CaseClaim).where(
                        CaseClaim.case_id == case.id,
                        CaseClaim.family == "defamation",
                        CaseClaim.decision != "cut",
                    )
                ).first()
            )
            if has_defam:
                return "Defamation claims are excluded from BC Small Claims and CRT (Small Claims Act) — Supreme Court of BC (BCSC) is required."
    return None


def _tier_label(jurisdiction: str, court_tier: str) -> str:
    jur = (jurisdiction or "TX").upper()
    t = (court_tier or ("supreme" if jur == "BC" else "county")).lower()
    if jur == "BC":
        return {
            "crt": "BC Civil Resolution Tribunal (CRT ≤ $5,000 CAD)",
            "small_claims": "Provincial Court of BC — Small Claims (≤ $35,000 CAD)",
            "supreme": "Supreme Court of British Columbia (BCSC)",
        }.get(t, "Supreme Court of British Columbia (BCSC)")
    return {
        "jp": "Texas Justice Court (JP · ≤ $20,000)",
        "county": "Texas County Court at Law",
        "district": "Texas District Court",
        "business": "Texas Business Court (Tex. Gov't Code Ch. 25A)",
    }.get(t, "Texas County Court at Law")


def _default_filing_code(jurisdiction: str, role: str, court_tier: str, track: str = "civil", family_subtrack: str = "") -> str:
    jur = (jurisdiction or "TX").upper()
    is_def = (role or "plaintiff").lower() == "defendant"
    t = (court_tier or "").lower()
    if jur == "BC":
        return "Response to Civil Claim (Form 2 — Rule 3-3)" if is_def else "Notice of Civil Claim (Form 1 — Rule 3-1)"
    if (track or "civil").lower() == "family":
        if is_def:
            return "Respondent's Original Answer — Family"
        sub = (family_subtrack or "divorce").lower()
        if sub == "sapcr":
            return "Original Petition — SAPCR (Parent-Child Relationship)"
        if sub == "tro_po":
            return "Application for TRO / Protective Order (Family)"
        return "Original Petition for Divorce (Family — New Case)"
    if is_def:
        return "Answer / Original Answer"
    if t == "jp":
        return "Small Claims Petition (Justice Court)"
    return "Original Petition — Civil (New Case)"


def resolve_ordered_packet_specs(
    jurisdiction: str,
    role: str,
    court_tier: str,
    fee_mode: str,
    track: str = "civil",
    family_subtrack: str = "",
) -> list[dict[str, Any]]:
    """Return ordered list of PDFs to pack into the Departure Packet .zip."""
    jur = (jurisdiction or "TX").upper()
    is_def = (role or "plaintiff").lower() == "defendant"
    is_jp = (court_tier or "county").lower() == "jp"
    waiver = (fee_mode or "pay_fee") == "fee_waiver"
    trk = (track or "civil").lower()
    is_family = trk == "family"
    is_criminal = trk == "criminal"
    is_eviction = trk == "eviction"

    if jur == "TX" and is_eviction:
        sub = (family_subtrack or "landlord_eviction").strip().lower()
        if sub == "tenant_defense":
            edocs = [
                {
                    "zip_name": "01_Tenants_Eviction_Answer_TRCP510_LEAD.pdf",
                    "doc_id": "tx_evict_03_tenant_eviction_answer",
                    "role_tag": "LEAD",
                    "portal_code": "Tenant's Eviction Answer & Statutory Defenses (JP Court)",
                    "rule": "TRCP 510 (eff. Jan 1, 2026); Tex. Prop. Code §§ 24.004, 24.005, 92.331",
                },
                {
                    "zip_name": "02_5_Day_Sworn_Eviction_Appeal_TRCP510.pdf",
                    "doc_id": "tx_evict_04_eviction_appeal_5day",
                    "role_tag": "5-DAY CLOCK",
                    "portal_code": "5-Day Sworn Eviction Appeal & Residential Rent Registry",
                    "rule": "TRCP 510 (eff. Jan 1, 2026 — Strict 5 Days + Sworn Defense)",
                },
                {
                    "zip_name": "03_Certificate_of_Service_TRCP21a.pdf",
                    "doc_id": "tx_13_certificate_of_service",
                    "role_tag": "COMPANION",
                    "portal_code": "Certificate of Service on Landlord (eService / Mail)",
                    "rule": "TRCP 21a",
                },
                {
                    "zip_name": "04_Statement_of_Inability_Paupers_Appeal_TRCP145.pdf",
                    "doc_id": "tx_04_statement_of_inability",
                    "role_tag": "PAUPER APPEAL",
                    "portal_code": "Statement of Inability to Afford Costs (Pauper's Appeal Bond Waiver)",
                    "rule": "TRCP 145 & TRCP 510 (eff. Jan 1, 2026)",
                },
            ]
        elif sub == "squatter":
            edocs = [
                {
                    "zip_name": "01_Sworn_Eviction_Petition_Squatter_TRCP510_LEAD.pdf",
                    "doc_id": "tx_evict_02_eviction_petition_510",
                    "role_tag": "LEAD",
                    "portal_code": "Sworn Original Petition for Eviction (Unauthorized Occupant)",
                    "rule": "TRCP 510 (eff. Jan 1, 2026); Tex. Prop. Code Ch. 24 (SB 38)",
                },
                {
                    "zip_name": "02_Sworn_Motion_Summary_Disposition_Squatter_SB38.pdf",
                    "doc_id": "tx_evict_08_squatter_summary_disposition",
                    "role_tag": "SUMMARY DISP",
                    "portal_code": "Sworn Motion for Summary Disposition (4-Day Occupant Response)",
                    "rule": "Tex. Prop. Code Ch. 24 (SB 38); TRCP 510 (eff. Jan 1, 2026)",
                },
                {
                    "zip_name": "03_Proposed_Order_Summary_Disposition_Possession.pdf",
                    "doc_id": "tx_evict_09_proposed_summary_disposition_order",
                    "role_tag": "PROPOSED ORDER",
                    "portal_code": "Proposed Order Granting Summary Disposition & Possession",
                    "rule": "TRCP 510 (eff. Jan 1, 2026)",
                },
                {
                    "zip_name": "04_SCRA_Military_Status_Affidavit_50USC3931.pdf",
                    "doc_id": "tx_10_military_status_affidavit",
                    "role_tag": "REQUIRED",
                    "portal_code": "Servicemembers Civil Relief Act (SCRA) Military Status Affidavit",
                    "rule": "50 U.S.C. § 3931 (Required Before Default)",
                },
                {
                    "zip_name": "05_Certificate_of_Last_Known_Address_TRCP239a.pdf",
                    "doc_id": "tx_09_cert_last_known_address",
                    "role_tag": "REQUIRED",
                    "portal_code": "Certificate of Last Known Mailing Address (Required Before Default)",
                    "rule": "TRCP 239a & TRCP 503.1(d)",
                },
                {
                    "zip_name": "06_Request_for_Citation_TRCP510.pdf",
                    "doc_id": "tx_03_request_for_citation",
                    "role_tag": "SERVICE",
                    "portal_code": "Request for Issuance of Citation (>= 4 Days Before Trial)",
                    "rule": "TRCP 510 (eff. Jan 1, 2026)",
                },
            ]
        elif sub == "repair_remedy":
            edocs = [
                {
                    "zip_name": "01_Repair_and_Remedy_Petition_TRCP509_LEAD.pdf",
                    "doc_id": "tx_evict_05_repair_remedy_petition",
                    "role_tag": "LEAD",
                    "portal_code": "Tenant's Petition for Repair and Remedy (JP Court)",
                    "rule": "Tex. Prop. Code § 92.056; TRCP 509.2",
                },
                {
                    "zip_name": "02_Request_for_Citation_TRCP509_4.pdf",
                    "doc_id": "tx_03_request_for_citation",
                    "role_tag": "SERVICE",
                    "portal_code": "Request for Issuance of Repair & Remedy Citation",
                    "rule": "TRCP 509.4",
                },
                {
                    "zip_name": "03_Proposed_Order_Repair_and_Remedy.pdf",
                    "doc_id": "tx_16_proposed_order",
                    "role_tag": "PROPOSED ORDER",
                    "portal_code": "Proposed Order for Repair & Remedy",
                    "rule": "Tex. Prop. Code § 92.0563",
                },
            ]
        elif sub == "security_deposit":
            edocs = [
                {
                    "zip_name": "01_30_Day_Security_Deposit_Demand_92_103.pdf",
                    "doc_id": "tx_evict_12_security_deposit_demand_92_103",
                    "role_tag": "PRE-SUIT",
                    "portal_code": "Written Forwarding Address & 30-Day Security Deposit Demand",
                    "rule": "Tex. Prop. Code §§ 92.103, 92.107, 92.109",
                },
                {
                    "zip_name": "02_JP_Small_Claims_Original_Petition_TRCP502_LEAD.pdf",
                    "doc_id": "tx_01_original_petition",
                    "role_tag": "LEAD",
                    "portal_code": "Small Claims Petition (Security Deposit Recovery — JP Court)",
                    "rule": "TRCP 502.2; Tex. Prop. Code § 92.109",
                },
                {
                    "zip_name": "03_Request_for_Citation_TRCP501_1.pdf",
                    "doc_id": "tx_03_request_for_citation",
                    "role_tag": "SERVICE",
                    "portal_code": "Request for Issuance of Citation (Constable Service)",
                    "rule": "TRCP 501.1",
                },
            ]
        elif sub == "lockout_deposit":
            edocs = [
                {
                    "zip_name": "01_Application_for_Writ_of_Reentry_Lockout_LEAD.pdf",
                    "doc_id": "tx_evict_06_writ_of_reentry_lockout",
                    "role_tag": "EMERGENCY",
                    "portal_code": "Sworn Application for Writ of Reentry (Unlawful Lockout)",
                    "rule": "Tex. Prop. Code §§ 92.0081, 92.009",
                },
                {
                    "zip_name": "02_Proposed_Ex_Parte_Writ_of_Reentry_92_009.pdf",
                    "doc_id": "tx_evict_07_proposed_writ_of_reentry",
                    "role_tag": "PROPOSED WRIT",
                    "portal_code": "Proposed Ex Parte Writ of Reentry (For Judge Signature)",
                    "rule": "Tex. Prop. Code § 92.009(c)-(e)",
                },
            ]
        else:
            edocs = [
                {
                    "zip_name": "01_Statutory_Notice_Pay_or_Vacate_24_005.pdf",
                    "doc_id": "tx_evict_01_notice_to_vacate_3day",
                    "role_tag": "ATTACHMENT",
                    "portal_code": "Exhibit / Attachment to Petition (Serve BEFORE Filing)",
                    "rule": "Tex. Prop. Code 24.005",
                },
                {
                    "zip_name": "02_Sworn_Original_Petition_Eviction_TRCP510_LEAD.pdf",
                    "doc_id": "tx_evict_02_eviction_petition_510",
                    "role_tag": "LEAD DOC",
                    "portal_code": "Original Petition - Eviction (Forcible Detainer)",
                    "rule": "TRCP 510 (2026)",
                },
                {
                    "zip_name": "03_SCRA_Military_Status_Affidavit_50USC3931.pdf",
                    "doc_id": "tx_10_military_status_affidavit",
                    "role_tag": "ATTACHMENT",
                    "portal_code": "Affidavit - Military Status (SCRA)",
                    "rule": "50 U.S.C. 3931",
                },
                {
                    "zip_name": "04_Certificate_of_Last_Known_Address_TRCP239a.pdf",
                    "doc_id": "tx_09_cert_last_known_address",
                    "role_tag": "ATTACHMENT",
                    "portal_code": "Certificate of Last Known Mailing Address",
                    "rule": "TRCP 239a / 503.1(d)",
                },
                {
                    "zip_name": "05_Request_for_Citation_TRCP510.pdf",
                    "doc_id": "tx_03_request_for_citation",
                    "role_tag": "SERVICE",
                    "portal_code": "Request for Citation (+ Optional Svc: Constable)",
                    "rule": "TRCP 510.4(d)(1)",
                },
                {
                    "zip_name": "06_Proposed_Eviction_Judgment_TRCP510.pdf",
                    "doc_id": "tx_17_proposed_judgment",
                    "role_tag": "HEARING",
                    "portal_code": "Proposed Order / Judgment (or Bring to Hearing)",
                    "rule": "TRCP 510.8",
                },
            ]
        if waiver and not any(d["doc_id"] == "tx_04_statement_of_inability" for d in edocs):
            edocs.append({
                "zip_name": f"{len(edocs) + 1:02d}_Statement_of_Inability_TRCP145.pdf",
                "doc_id": "tx_04_statement_of_inability",
                "role_tag": "FEE WAIVER",
                "portal_code": "Statement of Inability to Afford Payment of Court Costs",
                "rule": "TRCP 145",
            })
        return edocs

    if jur == "TX" and is_criminal:
        sub = (family_subtrack or "expunction").strip().lower()
        if sub == "nondisclosure":
            cdocs = [
                {
                    "zip_name": "01_Petition_for_Nondisclosure_LEAD.pdf",
                    "doc_id": "tx_crim_03_petition_for_nondisclosure",
                    "role_tag": "LEAD",
                    "portal_code": "Petition for Order of Nondisclosure (Gov't Code Ch. 411, Subch. E-1)",
                    "rule": "Tex. Gov't Code §§ 411.072–411.074",
                },
                {
                    "zip_name": "02_Proposed_Order_of_Nondisclosure.pdf",
                    "doc_id": "tx_crim_04_order_of_nondisclosure",
                    "role_tag": "PROPOSED ORDER",
                    "portal_code": "Proposed Order of Nondisclosure",
                    "rule": "Tex. Gov't Code § 411.075",
                },
                {
                    "zip_name": "03_Notice_of_Hearing_GovCode_411_0745.pdf",
                    "doc_id": "tx_15_notice_of_hearing",
                    "role_tag": "HEARING NOTICE",
                    "portal_code": "Notice of Hearing on Petition for Nondisclosure",
                    "rule": "Tex. Gov't Code § 411.0745(e)",
                },
            ]
        elif sub == "defense_prep":
            cdocs = [
                {
                    "zip_name": "01_Affidavit_of_Indigency_Appointed_Counsel_LEAD.pdf",
                    "doc_id": "tx_crim_05_affidavit_of_indigency_counsel",
                    "role_tag": "6TH AMEND",
                    "portal_code": "Affidavit of Indigency & Request for Court-Appointed Counsel",
                    "rule": "U.S. Const. Amend. VI; CCP Art. 26.04",
                },
                {
                    "zip_name": "02_DWI_15_Day_ALR_Hearing_Request.pdf",
                    "doc_id": "tx_crim_06_alr_hearing_request",
                    "role_tag": "15-DAY CLOCK",
                    "portal_code": "DPS Administrative License Revocation (ALR) Hearing Request",
                    "rule": "Tex. Transp. Code §§ 724.041, 524.031",
                },
                {
                    "zip_name": "03_Michael_Morton_Discovery_Request_3914.pdf",
                    "doc_id": "tx_crim_07_discovery_request_3914",
                    "role_tag": "DISCOVERY",
                    "portal_code": "Request for Discovery & Preservation (Michael Morton Act)",
                    "rule": "Tex. Code Crim. Proc. Art. 39.14",
                },
            ]
        elif sub == "code_cure":
            cdocs = [
                {
                    "zip_name": "01_Municipal_Code_Compliance_Dismissal_LEAD.pdf",
                    "doc_id": "tx_crim_08_code_compliance_dismissal",
                    "role_tag": "LEAD",
                    "portal_code": "Notice of Code Compliance Cure & Dismissal Request",
                    "rule": "Tex. Code Crim. Proc. Ch. 45A",
                },
            ]
        else:
            cdocs = [
                {
                    "zip_name": "01_Petition_for_Expunction_Ch55A_LEAD.pdf",
                    "doc_id": "tx_crim_01_petition_for_expunction",
                    "role_tag": "LEAD",
                    "portal_code": "Petition for Expunction of Criminal Records (District Court)",
                    "rule": "Tex. Code Crim. Proc. Ch. 55A (Art. 55A.251)",
                },
                {
                    "zip_name": "02_Proposed_Order_of_Expunction.pdf",
                    "doc_id": "tx_crim_02_order_of_expunction",
                    "role_tag": "PROPOSED ORDER",
                    "portal_code": "Proposed Order of Expunction",
                    "rule": "Tex. Code Crim. Proc. Art. 55A.254",
                },
                {
                    "zip_name": "03_Civil_Case_Information_Sheet_TRCP78a.pdf",
                    "doc_id": "tx_02_civil_case_info_sheet",
                    "role_tag": "REQUIRED",
                    "portal_code": "Civil Case Information Sheet (District Court)",
                    "rule": "TRCP 78a",
                },
                {
                    "zip_name": "04_Expunction_Notice_of_Hearing_and_Agency_List_55A253.pdf",
                    "doc_id": "tx_crim_09_expunction_notice_agency_list",
                    "role_tag": "SERVICE LIST (30d)",
                    "portal_code": "Notice of Hearing & Respondent Agency Service List (30-Day Notice)",
                    "rule": "Tex. Code Crim. Proc. Art. 55A.253",
                },
            ]
        if waiver:
            cdocs.append({
                "zip_name": f"{len(cdocs) + 1:02d}_Statement_of_Inability_TRCP145.pdf",
                "doc_id": "tx_04_statement_of_inability",
                "role_tag": "FEE WAIVER",
                "portal_code": "Statement of Inability to Afford Payment of Court Costs",
                "rule": "TRCP 145",
            })
        return cdocs

    if jur == "TX" and is_family:
        sub = (family_subtrack or "divorce").strip().lower()
        if is_def:
            fdocs: list[dict[str, Any]] = [
                {
                    "zip_name": "01_Respondents_Original_Answer_Family_LEAD.pdf",
                    "doc_id": "tx_fam_04_respondents_original_answer_family",
                    "role_tag": "LEAD",
                    "portal_code": "Respondent's Original Answer — Family",
                    "rule": "TRCP 92; TRCP 194.2(c)",
                },
                {
                    "zip_name": "02_Financial_Info_Statement_TRCP194_2c.pdf",
                    "doc_id": "tx_fam_05_financial_info_statement",
                    "role_tag": "DISCLOSURES (30d)",
                    "portal_code": "Financial Information Statement (Serve within 30 days)",
                    "rule": "TRCP 194.2(c)",
                },
                {
                    "zip_name": "03_Certificate_of_Service_TRCP21a.pdf",
                    "doc_id": "tx_13_certificate_of_service",
                    "role_tag": "COMPANION",
                    "portal_code": "Certificate of Service (eService / Mail)",
                    "rule": "TRCP 21a",
                },
            ]
            if waiver:
                fdocs.append({
                    "zip_name": "04_Statement_of_Inability_TRCP145.pdf",
                    "doc_id": "tx_04_statement_of_inability",
                    "role_tag": "FEE WAIVER",
                    "portal_code": "Statement of Inability to Afford Payment of Court Costs",
                    "rule": "TRCP 145",
                })
            return fdocs

        is_sapcr = sub == "sapcr"
        is_tro = sub == "tro_po"
        lead_doc = (
            {
                "zip_name": "01_Application_for_TRO_Temporary_Orders_LEAD.pdf",
                "doc_id": "tx_fam_07_tro_application_affidavit",
                "role_tag": "LEAD (14d TRO)",
                "portal_code": "Application for Temporary Restraining Order & Temporary Orders",
                "rule": "TRCP 680; Tex. Fam. Code §§ 6.501, 105.001",
            }
            if is_tro
            else {
                "zip_name": "01_Original_Petition_SAPCR_LEAD.pdf" if is_sapcr else "01_Original_Petition_Divorce_LEAD.pdf",
                "doc_id": "tx_fam_02_original_petition_sapcr" if is_sapcr else "tx_fam_01_original_petition_divorce",
                "role_tag": "LEAD",
                "portal_code": "Original Petition — SAPCR" if is_sapcr else "Original Petition for Divorce",
                "rule": "Tex. Fam. Code § 102.008" if is_sapcr else "Tex. Fam. Code §§ 6.301, 6.402",
            }
        )
        fdocs = [
            lead_doc,
            {
                "zip_name": "02_Civil_Case_Information_Sheet_TRCP78a.pdf",
                "doc_id": "tx_02_civil_case_info_sheet",
                "role_tag": "REQUIRED",
                "portal_code": "Civil Case Information Sheet (Family)",
                "rule": "TRCP 78a",
            },
            {
                "zip_name": "03_Request_for_Citation_TRCP99.pdf",
                "doc_id": "tx_03_request_for_citation",
                "role_tag": "SERVICE",
                "portal_code": "Request for Issuance of Citation (Attach County Standing Orders)",
                "rule": "TRCP 99",
            },
            {
                "zip_name": "04_BVS_VS165_Standing_Orders_Checklist.pdf",
                "doc_id": "tx_fam_08_bvs_vs165_checklist",
                "role_tag": "CHECKLIST",
                "portal_code": "BVS Form VS-165, County Standing Orders & IWO Checklist",
                "rule": "Tex. Fam. Code §§ 108.008, 158.001",
            },
            {
                "zip_name": "05_Waiver_of_Service_POST_FILING_ONLY_6_4035.pdf",
                "doc_id": "tx_fam_03_waiver_of_service",
                "role_tag": "AGREED ONLY",
                "portal_code": "Waiver of Service (Sign ONLY AFTER Petition is Filed)",
                "rule": "Tex. Fam. Code § 6.4035",
            },
            {
                "zip_name": "06_Uncontested_ProveUp_Hearing_Script.pdf",
                "doc_id": "tx_fam_10_uncontested_proveup_script",
                "role_tag": "HEARING SCRIPT",
                "portal_code": "Uncontested Texas Prove-Up Hearing Script (10-Point Bench Checklist)",
                "rule": "Tex. Fam. Code §§ 6.301, 6.702, 153.002",
            },
            {
                "zip_name": "07_Guideline_Child_Support_and_ESPO_Summary.pdf",
                "doc_id": "tx_fam_11_support_and_espo_summary",
                "role_tag": "WORKSHEET",
                "portal_code": "Texas Guideline Child Support & Expanded SPO Summary Sheet",
                "rule": "Tex. Fam. Code §§ 154.125, 154.129, 154.181, 153.3171",
            },
        ]
        if is_tro:
            fdocs.insert(1, {
                "zip_name": "02_Proposed_TRO_and_Order_Setting_Hearing_TRCP680.pdf",
                "doc_id": "tx_fam_12_proposed_tro_order",
                "role_tag": "PROPOSED ORDER",
                "portal_code": "Proposed Ex Parte TRO & Order Setting Temporary Orders Hearing",
                "rule": "TRCP 680; Tex. Fam. Code §§ 6.501, 6.503, 105.001",
            })
            # Renumber 01_..08_ cleanly so no two files share the 02_ prefix
            for idx, fd in enumerate(fdocs, start=1):
                base = fd["zip_name"].split("_", 1)[1] if "_" in fd["zip_name"] else fd["zip_name"]
                fd["zip_name"] = f"{idx:02d}_{base}"
        else:
            fdocs.append({
                "zip_name": "08_Proposed_Final_Decree_and_ProveUp_Order.pdf",
                "doc_id": "tx_fam_06_final_decree_proveup_checklist",
                "role_tag": "PROPOSED ORDER",
                "portal_code": "Proposed Final Decree / Order & Prove-Up Summary",
                "rule": "Tex. Fam. Code §§ 6.702, 154.125",
            })
        if waiver:
            fdocs.append({
                "zip_name": f"{len(fdocs) + 1:02d}_Statement_of_Inability_TRCP145.pdf",
                "doc_id": "tx_04_statement_of_inability",
                "role_tag": "FEE WAIVER",
                "portal_code": "Statement of Inability to Afford Payment of Court Costs",
                "rule": "TRCP 145",
            })
        return fdocs

    if jur == "BC":
        if is_def:
            return [
                {
                    "zip_name": "01_Form_2_Response_to_Civil_Claim_WORKSHEET.pdf",
                    "doc_id": "bc_02_response_to_civil_claim",
                    "role_tag": "LEAD",
                    "portal_code": "Response to Civil Claim (Form 2 — Rule 3-3)",
                    "rule": "BCSC Rule 3-3 (21 days)",
                },
                {
                    "zip_name": "02_Form_3_Counterclaim_OPTIONAL_WORKSHEET.pdf",
                    "doc_id": "bc_03_counterclaim",
                    "role_tag": "OPTIONAL",
                    "portal_code": "Counterclaim (Form 3 — Rule 3-4)",
                    "rule": "BCSC Rule 3-4 (only if asserting counterclaim)",
                },
            ]
        return [
            {
                "zip_name": "01_Form_1_Notice_of_Civil_Claim_WORKSHEET.pdf",
                "doc_id": "bc_01_notice_of_civil_claim",
                "role_tag": "LEAD",
                "portal_code": "Notice of Civil Claim (Form 1 — Rule 3-1)",
                "rule": "BCSC Rule 3-1",
            },
            {
                "zip_name": "02_Form_15_Affidavit_of_Personal_Service_WORKSHEET.pdf",
                "doc_id": "bc_04_affidavit_personal_service",
                "role_tag": "AFTER SERVICE",
                "portal_code": "Affidavit of Personal Service (Form 15 — Rule 4-6)",
                "rule": "BCSC Rule 4-3 & Rule 4-6 (file after serving)",
            },
        ]

    # Texas (TX)
    if is_def:
        docs: list[dict[str, Any]] = [
            {
                "zip_name": "01_Original_Answer_LEAD.pdf",
                "doc_id": "tx_05_original_answer",
                "role_tag": "LEAD",
                "portal_code": "Answer / Original Answer",
                "rule": "TRCP 92–94",
            },
            {
                "zip_name": "02_Certificate_of_Service_TRCP21a.pdf",
                "doc_id": "tx_13_certificate_of_service",
                "role_tag": "COMPANION",
                "portal_code": "Certificate of Service (eService / Mail)",
                "rule": "TRCP 21a",
            },
        ]
        if waiver:
            docs.append({
                "zip_name": "03_Statement_of_Inability_TRCP145.pdf",
                "doc_id": "tx_04_statement_of_inability",
                "role_tag": "FEE WAIVER",
                "portal_code": "Statement of Inability to Afford Payment of Court Costs",
                "rule": "TRCP 145",
            })
        return docs

    docs = [
        {
            "zip_name": "01_Original_Petition_LEAD.pdf",
            "doc_id": "tx_01_original_petition",
            "role_tag": "LEAD",
            "portal_code": "Small Claims Petition (Justice Court)" if is_jp else "Original Petition — Civil (New Case)",
            "rule": "TRCP 502.2" if is_jp else "TRCP 47 & 79",
        }
    ]
    idx = 2
    if not is_jp:
        docs.append({
            "zip_name": f"{idx:02d}_Civil_Case_Information_Sheet_TRCP78a.pdf",
            "doc_id": "tx_02_civil_case_info_sheet",
            "role_tag": "REQUIRED",
            "portal_code": "Civil Case Information Sheet (CIS)",
            "rule": "TRCP 78a",
        })
        idx += 1
    docs.append({
        "zip_name": f"{idx:02d}_Request_for_Citation_TRCP{'501' if is_jp else '99'}.pdf",
        "doc_id": "tx_03_request_for_citation",
        "role_tag": "SERVICE",
        "portal_code": "Request for Issuance of Citation",
        "rule": "TRCP 501.1" if is_jp else "TRCP 99",
    })
    idx += 1
    if waiver:
        docs.append({
            "zip_name": f"{idx:02d}_Statement_of_Inability_TRCP145.pdf",
            "doc_id": "tx_04_statement_of_inability",
            "role_tag": "FEE WAIVER",
            "portal_code": "Statement of Inability to Afford Payment of Court Costs",
            "rule": "TRCP 145",
        })
    return docs


def build_step_card_pdf(
    case: Case,
    parties: list[Party],
    ledger_total: float,
    filing_code: str,
    fee_mode: str,
    service_method: str,
    ordered_specs: list[dict[str, Any]],
) -> bytes:
    """Render a crisp 1-page (auto-flowing to 2 if needed) printable Portal Step Card PDF."""
    jur = (case.jurisdiction or "TX").upper()
    is_bc = jur == "BC"
    track = (case.track or "civil").lower()
    is_family = track == "family"
    is_eviction = track == "eviction"
    is_def = (case.role or "plaintiff").lower() == "defendant"
    tier = (case.court_tier or ("supreme" if is_bc else ("jp" if is_eviction else ("district" if is_family else "county")))).lower()
    is_jp = tier == "jp"
    waiver = (fee_mode or "pay_fee") == "fee_waiver"

    plts = [p.name for p in parties if p.side == "plaintiff" and p.name]
    defs = [p.name for p in parties if p.side == "defendant" and p.name]
    constable_qty = max(1, len(defs))
    if is_family:
        caption = f"In re {plts[0] if plts else 'Petitioner (TBD)'} & {', '.join(defs[:2]) if defs else 'Respondent (TBD)'}"
    else:
        caption = f"{plts[0] if plts else 'Plaintiff (TBD)'} v. {', '.join(defs[:2]) if defs else 'Defendant (TBD)'}"

    pdf = fitz.open()
    page = pdf.new_page(width=PAGE_W, height=PAGE_H)

    # Top header band
    hdr = fitz.Rect(MARGIN_X, 34, PAGE_W - MARGIN_X, 92)
    page.draw_rect(hdr, color=NAVY, fill=NAVY)
    portal_title = (
        "BC COURT SERVICES ONLINE (CSO) — PORTAL FILING STEP CARD"
        if is_bc
        else (
            "eFILETEXAS.GOV — TEXAS FAMILY & CUSTODY FILING STEP CARD"
            if is_family
            else "eFILETEXAS.GOV — PORTAL FILING STEP CARD"
        )
    )
    page.insert_text((MARGIN_X + 12, 54), portal_title, fontsize=12.5, fontname="hebo", color=WHITE)
    page.insert_text(
        (MARGIN_X + 12, 70),
        _clip(f"Case: {caption}   |   Court: {_tier_label(jur, tier)}", 95),
        fontsize=8.8,
        fontname="helv",
        color=(0.90, 0.94, 0.99),
    )
    ledger_str = (
        "Unliquidated / General Damages"
        if (ledger_total <= 0 and is_bc)
        else ("Family / Custody Matter" if is_family else f"${ledger_total:,.2f} {'CAD' if is_bc else 'USD'}")
    )
    role_lbl = ("Respondent" if is_def else "Petitioner") if is_family else ("Defendant" if is_def else "Plaintiff")
    page.insert_text(
        (MARGIN_X + 12, 83),
        _clip(
            f"Role: {role_lbl}   |   "
            f"{'Registry/City' if is_bc else 'County'}: {case.county or 'Confirm at Portal'}   |   "
            f"Ledger: {ledger_str}   |   Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d')}",
            102,
        ),
        fontsize=8.2,
        fontname="helv",
        color=(0.82, 0.89, 0.97),
    )

    y = 104.0

    # Family Guardrail Callout
    if is_family and not is_bc:
        warn = fitz.Rect(MARGIN_X, y, PAGE_W - MARGIN_X, y + 38)
        page.draw_rect(warn, color=WARN_BORDER, fill=WARN_BG, width=1.0)
        page.insert_textbox(
            fitz.Rect(MARGIN_X + 8, y + 5, PAGE_W - MARGIN_X - 8, y + 35),
            "TEXAS FAMILY CHECKLIST: (1) Minor children MUST be listed by INITIALS ONLY (TRCP 21c). "
            "(2) Attach your County's Standing Orders to the Petition. (3) Divorce requires a 60-day wait (Tex. Fam. Code § 6.702) "
            "and BVS Form VS-165 before final prove-up. Never sign a Waiver of Service before the Petition is filed (§ 6.4035).",
            fontsize=7.8,
            fontname="hebo",
            color=(0.55, 0.18, 0.05),
        )
        y += 45.0

    # BC Flag 2 Honesty Callout
    if is_bc:
        warn = fitz.Rect(MARGIN_X, y, PAGE_W - MARGIN_X, y + 36)
        page.draw_rect(warn, color=WARN_BORDER, fill=WARN_BG, width=1.0)
        page.insert_textbox(
            fitz.Rect(MARGIN_X + 8, y + 5, PAGE_W - MARGIN_X - 8, y + 33),
            "IMPORTANT — OFFICIAL PRESCRIBED BCSC FORMS REQUIRED: The PDFs in this packet are Drafting Worksheets. "
            "Download the official prescribed BCSC Forms from gov.bc.ca (sup-civil-forms), transfer your entries, and upload the official forms to CSO.",
            fontsize=8.2,
            fontname="hebo",
            color=(0.55, 0.18, 0.05),
        )
        y += 44.0

    def _section_bar(num: str, title: str, cur_y: float) -> float:
        r = fitz.Rect(MARGIN_X, cur_y, PAGE_W - MARGIN_X, cur_y + 18)
        page.draw_rect(r, color=NAVY, fill=LIGHT_BG, width=0.6)
        page.insert_text((MARGIN_X + 8, cur_y + 12.5), f"{num}  {title}", fontsize=9.5, fontname="hebo", color=NAVY)
        return cur_y + 24.0

    # ── SECTION 1: PORTAL SCREENS ──
    y = _section_bar("1.", "EXACT PORTAL SCREEN SEQUENCE (DYNAMIC FOR YOUR CASE)", y)
    if is_bc:
        screens = [
            "Screen 1 - Official Forms: Open www2.gov.bc.ca (Supreme Court Civil Forms) and transfer your Drafting Worksheet into the official prescribed Form.",
            "Screen 2 - Sign In to CSO: Open https://justice.gov.bc.ca/cso/ -> Sign in with BCeID -> Select 'eFile' -> 'Supreme Court Civil'.",
            f"Screen 3 - Registry & Parties: Choose your BC Supreme Court Registry ({case.county or 'e.g., Vancouver / Victoria'}), confirm Plaintiff & Defendant names.",
            "Screen 4 - Upload Documents: Upload each official prescribed PDF in the exact order shown in Section 2 below.",
            "Screen 5 - Fee & Submit: Pay the CSO Registry Fee or attach your Rule 20-5 Indigent Status Order, then click Submit.",
        ]
    else:
        county_lbl = f"{case.county} County" if case.county else "Your Texas County"
        if is_eviction and not is_def:
            loc_str = f"{county_lbl} - Justice of the Peace (Precinct where property is located; Tex. Prop. Code 24.004)"
            cat_str = "Civil - Landlord/Tenant (or Eviction)  |  Case Type: Eviction / Forcible Detainer"
        elif is_family:
            fam_sub = (case.family_subtrack or "divorce").lower()
            loc_str = f"{county_lbl} - District Court"
            cat_str = (
                "Family - Parent-Child Relationship (SAPCR)"
                if fam_sub == "sapcr"
                else ("Family - Protective Order / TRO" if fam_sub == "tro_po" else "Family - Marriage Relationship (Divorce)")
            )
        else:
            loc_str = f"{county_lbl} - {_tier_label(jur, tier)}"
            cat_str = "Civil - Small Claims / Debt Claim" if is_jp else "Civil - Contract / Injury / Other Civil"
        filing_type_str = "EFileAndServe (eServe opposing party)" if is_def else "EFile (eFileOnly - DO NOT pick EFileAndServe)"
        plt_str = ", ".join(plts) if plts else "Plaintiff (from your caption)"
        def_str = ", ".join(defs) if defs else "Defendant (from your caption)"
        screens = [
            "Screen 1 - Sign In: Open https://www.efiletexas.gov/ -> Sign in (or register free Self-Represented account).",
            f"Screen 2 - Case Setup: Click '{'File Into Existing Case' if (is_def or case.cause_number) else 'Start a New Case'}' -> Location: {loc_str} -> Category: {cat_str}.",
            f"Screen 3 - Parties (Copy Verbatim): Plaintiff/Petitioner: {plt_str}  |  Defendant/Respondent: {def_str}.",
            f"Screen 4 - Filings Tab: Set Filing Type = {filing_type_str}. Upload each PDF from Section 2 using the exact Filing Code & Lead/Attachment role shown.",
            f"Screen 5 - Optional Services, Payment & Submit: {'Select Service Contacts for eService.' if is_def else f'Add Optional Services -> Constable Service x {constable_qty} (Skip Service Contacts).'} Choose Payment Account ({'Waiver + attach TRCP 145 PDF' if waiver else 'Credit Card / eCheck'}) -> Submit.",
        ]
    for s in screens:
        h = 24.0 if len(s) > 96 else 14.5
        page.insert_textbox(fitz.Rect(MARGIN_X + 6, y, PAGE_W - MARGIN_X - 4, y + h), f"- {s}", fontsize=8.1, fontname="helv", color=TEXT_DARK)
        y += h + 1.5
    y += 4.0

    # ── SECTION 2: UPLOAD ORDER & FILING CODES ──
    y = _section_bar("2.", "EXACT UPLOAD ORDER, ROLE & eFILETEXAS FILING CODES", y)
    col_x = [MARGIN_X, MARGIN_X + 214, MARGIN_X + 286, PAGE_W - MARGIN_X]
    # Table header
    page.draw_rect(fitz.Rect(MARGIN_X, y, PAGE_W - MARGIN_X, y + 17), color=BORDER, fill=NAVY, width=0.5)
    page.insert_text((col_x[0] + 6, y + 12), "FILE IN THIS .ZIP (UPLOAD ORDER)", fontsize=7.8, fontname="hebo", color=WHITE)
    page.insert_text((col_x[1] + 5, y + 12), "UPLOAD AS", fontsize=7.8, fontname="hebo", color=WHITE)
    page.insert_text((col_x[2] + 5, y + 12), "EXACT eFILETEXAS FILING CODE / RULE", fontsize=7.8, fontname="hebo", color=WHITE)
    y += 17.0

    for idx, sp in enumerate(ordered_specs):
        row_h = 20.0
        bg = WHITE if idx % 2 == 0 else LIGHT_BG
        page.draw_rect(fitz.Rect(MARGIN_X, y, PAGE_W - MARGIN_X, y + row_h), color=BORDER, fill=bg, width=0.45)
        is_lead_row = sp["role_tag"] in ("LEAD", "LEAD DOC")
        code_txt = filing_code if is_lead_row and filing_code else sp["portal_code"]
        page.insert_text((col_x[0] + 6, y + 13), _clip(sp["zip_name"], 38), fontsize=7.7, fontname="hebo", color=TEXT_DARK)
        page.insert_text((col_x[1] + 5, y + 13), _clip(sp["role_tag"], 12), fontsize=7.4, fontname="hebo", color=NAVY)
        page.insert_text((col_x[2] + 5, y + 13), _clip(f"{code_txt} ({sp['rule']})", 48), fontsize=7.6, fontname="helv", color=TEXT_DARK)
        y += row_h
    y += 8.0

    # ── SECTION 3: FEE & SERVICE METHOD ──
    y = _section_bar("3.", "PAYMENT ACCOUNT & SERVICE RULES", y)
    if is_bc:
        fee_txt = (
            "Rule 20-5 Indigent Status Order (attach signed order / application to waive BCSC registry fees)."
            if waiver
            else ("BC CSO Response Filing Fee." if is_def else "BC CSO Notice of Civil Claim Registry Fee.")
        )
        svc_txt = {
            "constable": "Personal Service (BCSC Rule 4-3) - complete Form 15 Affidavit of Personal Service after serving.",
            "process_server": "BC Process Server (BCSC Rule 4-3) - obtain signed Form 15 Affidavit of Personal Service.",
            "eservice": "Ordinary Service (BCSC Rule 4-2) - for post-appearance documents / Response.",
        }.get(service_method, "Personal Service (BCSC Rule 4-3)")
    else:
        fee_txt = (
            "Payment Account: WAIVER - Attach Statement_of_Inability_TRCP145.pdf as a separate Lead Document (Filing Code: Statement of Inability to Afford Costs)."
            if waiver
            else (
                "Standard Answer Filing (0 extra forms; no payment account required)."
                if is_def
                else "Payment Account: Credit Card / eCheck (0 extra forms; paid at eFileTexas checkout)."
            )
        )
        if is_def:
            svc_txt = "eService (TRCP 21a) - Choose EFileAndServe and select opposing party's Service Contact."
        elif is_eviction:
            svc_txt = (
                f"Constable / Sheriff ONLY (TRCP 510.4(d)(1)) - Choose EFile (eFileOnly) -> Optional Services -> Constable Service x {constable_qty}. "
                "Paid upfront by Plaintiff (or waived under TRCP 145); losing party pays costs & service fees in final judgment (TRCP 131 & 510.8(b))."
            )
        else:
            svc_txt = (
                f"{'JBCC-Certified Process Server (Issue Citation)' if service_method == 'process_server' else f'Constable / Sheriff (Optional Services -> Constable Service x {constable_qty})'} "
                "(TRCP 103) - Choose EFile (eFileOnly). Paid upfront by Plaintiff (Constable waived under TRCP 145); losing party pays costs in final judgment (TRCP 131)."
            )

    box3 = fitz.Rect(MARGIN_X, y, PAGE_W - MARGIN_X, y + 72)
    page.draw_rect(box3, color=BORDER, fill=LIGHT_BG, width=0.6)
    page.insert_textbox(
        fitz.Rect(MARGIN_X + 8, y + 6, PAGE_W - MARGIN_X - 8, y + 34),
        f"PAYMENT ACCOUNT: {fee_txt}",
        fontsize=8.0,
        fontname="helv",
        color=TEXT_DARK,
    )
    page.insert_textbox(
        fitz.Rect(MARGIN_X + 8, y + 35, PAGE_W - MARGIN_X - 8, y + 70),
        f"SERVICE METHOD: {svc_txt}",
        fontsize=8.0,
        fontname="helv",
        color=TEXT_DARK,
    )
    y += 78.0

    # ── SECTION 4: WHAT RECEIPT TO BRING BACK TO COURTFORGE ──
    y = _section_bar("4.", "WHAT RECEIPT TO BRING BACK TO COURTFORGE (UNLOCKS SERVICE)", y)
    bring_back = (
        "1. Wait for BC CSO confirmation email showing your filing is ACCEPTED and assigned a Supreme Court Registry File Number.\n"
        "2. Download the File-Stamped Notice of Civil Claim (or Response) AND the CSO Filing Receipt PDF.\n"
        "3. Return to CourtForge -> Station 8 (eFile Workbench) -> Step 6 ('Drop File-Stamped Copy / BC CSO Filing Receipt').\n"
        "   Dropping that receipt records your Registry File Number, turns Stage 4 green, and unlocks Station 9 (Service / Form 15)."
        if is_bc
        else
        "1. Wait for the eFileTexas 'Filing Accepted' email from the Court Clerk (showing your assigned Cause Number).\n"
        "2. Download the File-Stamped Lead Document PDF (with the clerk's stamp in the top-right corner) AND the eFileTexas Envelope Receipt.\n"
        "3. Return to CourtForge -> Station 8 (eFile Workbench) -> Step 6 ('Drop File-Stamped Copy / eFileTexas Receipt').\n"
        "   Dropping that receipt auto-captures your Cause Number, turns Stage 4 green, and unlocks Station 9 (Citation & Service)."
    )
    box4 = fitz.Rect(MARGIN_X, y, PAGE_W - MARGIN_X, y + 76)
    page.draw_rect(box4, color=GOLD, fill=(0.99, 0.98, 0.94), width=1.0)
    page.insert_textbox(
        fitz.Rect(MARGIN_X + 9, y + 7, PAGE_W - MARGIN_X - 9, y + 72),
        bring_back,
        fontsize=8.4,
        fontname="helv",
        color=TEXT_DARK,
    )
    y += 82.0

    # ── FAMILY ONLY: OFFICIAL TEXAS SUPREME COURT DECREE & DSHS FORM VS-165 LINKS ──
    if (case.track or "").lower() == "family" and not is_bc and y + 54 < PAGE_H - 42:
        fam_links = [
            ("Texas Supreme Court Approved Divorce Forms (Set 1)", "https://www.txcourts.gov/programs-services/self-help/self-represented-litigants/"),
            ("TexasLawHelp Official Final Decree Sets (No Kids / With Kids / SAPCR)", "https://texaslawhelp.org/family-divorce-children/divorce"),
            ("Official Texas DSHS Form VS-165 (Required by Clerk at Final Hearing)", "https://www.dshs.texas.gov/vital-statistics/vital-statistics-forms"),
        ]
        fbox = fitz.Rect(MARGIN_X, y, PAGE_W - MARGIN_X, y + 52)
        page.draw_rect(fbox, color=NAVY, fill=LIGHT_BG, width=0.8)
        page.insert_text((MARGIN_X + 8, y + 11), "OFFICIAL TEXAS SUPREME COURT FINAL DECREE & VS-165 FORMS (CLICKABLE):", fontsize=7.6, fontname="hebo", color=NAVY)
        ly = y + 22
        for lbl, url in fam_links:
            link_rect = fitz.Rect(MARGIN_X + 8, ly - 8, PAGE_W - MARGIN_X - 8, ly + 2)
            page.insert_text((MARGIN_X + 8, ly), f"• {lbl}  ->  {url}", fontsize=7.0, fontname="helv", color=(0.07, 0.28, 0.56))
            page.insert_link({"kind": fitz.LINK_URI, "from": link_rect, "uri": url})
            ly += 11

    # Non-UPL Footer
    fy = PAGE_H - 36
    page.draw_line((MARGIN_X, fy - 6), (PAGE_W - MARGIN_X, fy - 6), color=BORDER, width=0.6)
    footer_txt = (
        "COURTFORGE BC · SELF-REPRESENTED CLERICAL STEP CARD · NON-UPL (BC LEGAL PROFESSION ACT, S. 15)"
        if is_bc
        else "COURTFORGE TX · SELF-REPRESENTED CLERICAL STEP CARD · NON-UPL (TEX. GOV'T CODE § 81.101(c))"
    )
    page.insert_text((MARGIN_X, fy + 6), footer_txt, fontsize=7.2, fontname="helv", color=MUTED)

    return pdf.tobytes()


def _build_user_accepted_prefill(
    db: Session,
    case: Case,
    parties: list[Party],
    claimed_total: float,
    doc_id: str,
) -> dict[str, Any]:
    """Assemble strictly user-accepted clerical data for editable AcroForm pre-fill (Non-UPL).

    Never pre-fills TRCP 21c sensitive fields (DOB/SSN/account numbers) and never auto-checks
    legal defenses the user did not select.
    """
    jur = (case.jurisdiction or "TX").upper()
    is_bc = jur == "BC"
    tier = (case.court_tier or ("supreme" if is_bc else "county")).lower()
    accepted_parties = [p for p in parties if p.confirmed and p.name] or [p for p in parties if p.name]
    plts = [p.name for p in accepted_parties if p.side == "plaintiff"]
    defs = [p.name for p in accepted_parties if p.side == "defendant"]
    me = next((p for p in accepted_parties if p.is_user), None)
    opp = next((p for p in accepted_parties if not p.is_user and p.side != (case.role or "plaintiff")), None)

    facts = list(
        db.scalars(
            select(Fact).where(Fact.case_id == case.id, Fact.confirmed.is_(True), Fact.kind == "event").order_by(Fact.occurred_on)
        ).all()
    )
    claims = list(
        db.scalars(
            select(CaseClaim).where(CaseClaim.case_id == case.id, CaseClaim.decision == "applies")
        ).all()
    )

    court_name = (case.court_name or "").strip() or (
        "SUPREME COURT OF BRITISH COLUMBIA"
        if is_bc
        else {"jp": "JUSTICE COURT", "county": "COUNTY COURT AT LAW", "district": "DISTRICT COURT"}.get(tier, "COUNTY COURT AT LAW")
    )
    facts_block = "\n".join(
        f"- {f.occurred_on.isoformat() + ': ' if f.occurred_on else ''}{_clip(f.text, 140)}" for f in facts[:6]
    )
    claims_block = ", ".join(c.family.replace("_", " ").title() for c in claims)
    ledger_line = (
        "Unliquidated / General Damages"
        if (is_bc and claimed_total <= 0)
        else f"Claimed damages ledger total: ${claimed_total:,.2f} {'CAD' if is_bc else 'USD'}"
    )
    contact_parts = [x for x in (me.address if me else "", me.phone if me else "", me.email if me else "") if x]

    pf: dict[str, Any] = {
        "court_name": court_name,
        "county_name": (case.county or "").strip(),
        "cause_number": (case.cause_number or "").strip(),
        "plaintiff_name": ", ".join(plts[:3]),
        "defendant_name": ", ".join(defs[:3]),
        "sig_name": f"/s/ {me.name}" if (me and me.name) else "",
        "sig_address": " | ".join(contact_parts),
    }

    if doc_id == "tx_01_original_petition":
        pf["opt_1"] = tier == "jp"
        pf["opt_2"] = tier == "county"
        pf["opt_3"] = tier == "district"
        pf["section_1"] = f"Monetary relief sought per user-accepted ledger: ${claimed_total:,.2f}."
        pf["section_2"] = f"Plaintiff: {pf['plaintiff_name']}. Defendant(s): {pf['defendant_name']}. Venue: {pf['county_name'] or 'Texas'} County."
        polished = str((case.m6_state or {}).get("polished_statement_of_facts") or "").strip()
        pf["section_3"] = polished or facts_block
        pf["section_4"] = f"{claims_block + '. ' if claims_block else ''}{ledger_line}"
        pf["section_5"] = f"Plaintiff requests judgment for accepted damages (${claimed_total:,.2f}), court costs, and further relief to which Plaintiff is entitled."
    elif doc_id == "tx_02_civil_case_info_sheet":
        pf["section_1"] = f"{me.name if me else ''} — {' | '.join(contact_parts)}"
        pf["section_2"] = f"Plaintiff(s): {pf['plaintiff_name']}\nDefendant(s): {pf['defendant_name']}"
        pf["section_3"] = claims_block or "Civil"
        pf["section_4"] = ledger_line
        pf["opt_1"] = 0 < claimed_total < 250000
        pf["opt_3"] = 250000 <= claimed_total <= 1000000
        pf["opt_4"] = claimed_total > 1000000
    elif doc_id == "tx_03_request_for_citation":
        pf["section_1"] = f"{pf['defendant_name']}{(' (Registered/Service Agent: ' + opp.service_agent + ')') if (opp and opp.service_agent) else ''}"
        pf["section_2"] = (opp.address if opp else "") or ""
        pf["section_3"] = "Plaintiff's Original Petition"
    elif doc_id == "bc_01_notice_of_civil_claim":
        pf["section_1"] = facts_block
        pf["section_2"] = f"{claims_block + '. ' if claims_block else ''}{ledger_line}"
        pf["section_3"] = claims_block or "See user-accepted claims in CourtForge Case Binder."
    elif doc_id in ("tx_fam_01_original_petition_divorce", "tx_fam_02_original_petition_sapcr"):
        fmeta = dict(case.family_meta or {})
        minors = fmeta.get("minor_initials") or []
        minors_str = ", ".join(str(m) for m in minors) if minors else ("None" if not fmeta.get("has_children") else "List minor initials only (TRCP 21c)")
        pf["section_1"] = f"County: {case.county or 'TBD'}, Texas. Residency / UCCJEA confirmed: {'Yes' if fmeta.get('residency_confirmed') else 'Confirm before filing'}."
        pf["section_2"] = facts_block if doc_id == "tx_fam_01_original_petition_divorce" else f"Minor child(ren) (initials only, TRCP 21c): {minors_str}"
        pf["section_3"] = f"Minor child(ren) (initials only, TRCP 21c): {minors_str}" if doc_id == "tx_fam_01_original_petition_divorce" else facts_block
        pf["opt_2"] = bool(fmeta.get("has_children"))
        pf["opt_4"] = bool(fmeta.get("family_violence_flag"))
    elif doc_id == "tx_fam_10_uncontested_proveup_script":
        fmeta = dict(case.family_meta or {})
        minors = fmeta.get("minor_initials") or []
        minors_str = ", ".join(str(m) for m in minors) if minors else ("No minor children" if not fmeta.get("has_children") else "Minor child(ren) initials per TRCP 21c")
        pf["section_1"] = (
            f"Petitioner: {pf['plaintiff_name'] or 'Petitioner'}. County: {case.county or 'TBD'}, Texas. "
            f"Residency confirmed (6 mos TX / 90 days County — § 6.301): {'Yes' if fmeta.get('residency_confirmed') else 'Confirm at hearing'}."
        )
        pf["section_2"] = (
            "Grounds: Marriage has become insupportable because of discord or conflict of personalities (§ 6.001). "
            "Confirm Petition was filed at least 60 days prior (§ 6.702) and Respondent signed Waiver of Service AFTER filing (§ 6.4035) or filed an Answer."
        )
        pf["section_3"] = (
            f"Minor child(ren) (initials only, TRCP 21c): {minors_str}. "
            "Confirm parenting plan, child support, medical/dental support, and property/debt division are fair, equitable, and in the child(ren)'s best interest (§ 153.002)."
        )
        pf["opt_4"] = True
    elif doc_id == "tx_fam_11_support_and_espo_summary":
        from cf2.cartridges import tx_family
        fmeta = dict(case.family_meta or {})
        net_res = float(fmeta.get("net_monthly_resources") or fmeta.get("obligor_net_monthly") or 0.0)
        child_cnt = int(
            fmeta.get("num_children")
            or fmeta.get("children_count")
            or (len(fmeta.get("minor_initials") or []) or (1 if fmeta.get("has_children") else 0))
        )
        other_cnt = int(fmeta.get("other_household_children") or 0)
        calc = tx_family.compute_guideline_support(net_res, child_cnt, other_cnt)
        pf["section_1"] = (
            f"Obligor Net Monthly Resources: ${calc['net_monthly_resources']:,.2f} "
            f"(Capped at ${calc['statutory_cap']:,.0f}/mo eff. {calc['cap_effective_date']}). "
            f"Children Before Court: {calc['num_children']} (Other Household: {calc['other_household_children']}). "
            f"Guideline Rate: {calc['rate_pct']:.2f}% -> Estimated Monthly Support: ${calc['estimated_monthly_support']:,.2f}/mo ({calc['rule_cite']})."
        )
        pf["section_2"] = (
            f"Medical Support Reasonable-Cost Cap (9% — § 154.181(e)): ${calc['medical_reasonable_cost_cap']:,.2f}/mo. "
            f"Dental Support Reasonable-Cost Cap (1.5% — § 154.1825): ${calc['dental_reasonable_cost_cap']:,.2f}/mo. "
            "Income Withholding Order (IWO) generally required under Tex. Fam. Code § 158.001."
        )
        pf["section_3"] = (
            "Expanded SPO Default (<= 50 Miles — Tex. Fam. Code § 153.3171): 1st, 3rd, and 5th weekends from Friday school dismissal "
            "through Monday school drop-off; Thursday overnight during school term; alternating holidays & 30-day extended summer possession."
        )
        pf["opt_1"] = bool(calc["cap_applied"])
        pf["opt_2"] = True
        pf["opt_3"] = True
        pf["opt_4"] = True
    elif doc_id.startswith("tx_mun_"):
        mmeta = dict((case.m6_state or {}).get("municipal_meta") or {})
        cite_no = str(mmeta.get("citation_number") or case.cause_number or "").strip()
        court_lbl = str(mmeta.get("court_name") or mmeta.get("court_city") or case.county or "Texas Municipal / JP Court").strip()
        viol = str(mmeta.get("violation_desc") or "Class C Traffic Citation").strip()
        app_dt = str(mmeta.get("appearance_date") or "See Printed Ticket").strip()
        fine_amt = str(mmeta.get("fine_amount") or "").strip()
        if court_lbl:
            pf["court_name"] = court_lbl
        if cite_no:
            pf["cause_number"] = cite_no
        # Never put "Austin Municipal Court" into COUNTY OF _____, TEXAS
        if any(tok in (pf.get("county_name") or "").lower() for tok in ("municipal", "court", "city of", "precinct")):
            pf["county_name"] = ""
        if doc_id == "tx_mun_01_deferred_disposition":
            pf["section_1"] = f"Citation #: {cite_no or 'See Ticket'} | Court: {court_lbl} | Offense: {viol} | Appearance Date: {app_dt}"
            pf["section_2"] = (
                f"Defendant enters a Plea of No Contest, waives jury trial, and affirms eligibility under CCP Art. 45A.301 "
                f"(Non-CDL: {'Yes' if not mmeta.get('has_cdl') else 'No'}; Active Work Zone w/ Workers: {'Yes' if mmeta.get('work_zone_workers') else 'No'})."
            )
            pf["section_3"] = "Defendant requests 90–180 day Deferred Disposition and dismissal off driving record upon completion (CCP Art. 45A.305)."
            pf["opt_1"] = True
            pf["opt_2"] = not bool(mmeta.get("has_cdl"))
            pf["opt_3"] = True
        elif doc_id == "tx_mun_02_dsc_request_affidavit":
            pf["section_1"] = f"Citation #: {cite_no or 'See Ticket'} | Court: {court_lbl} | Offense: {viol} | Appearance Date: {app_dt}"
            pf["section_2"] = "I swear/affirm I have not taken a Driving Safety Course for ticket dismissal within the past 12 months, hold a valid Texas Driver's License (non-CDL), and carry valid liability insurance (CCP Art. 45A.352)."
            pf["section_3"] = "I commit to completing a TDLR-approved 6-hour Driving Safety Course and submitting my completion certificate + Texas DPS Type 3A driving record within 90 days (CCP Arts. 45A.355–45A.356)."
            pf["opt_1"] = True
            pf["opt_2"] = True
            pf["opt_3"] = True
            pf["opt_4"] = not bool(mmeta.get("has_cdl"))
        elif doc_id == "tx_mun_03_compliance_dismissal":
            pf["section_1"] = f"Citation #: {cite_no or 'See Ticket'} | Court: {court_lbl} | Cited Defect: {viol}"
            pf["section_2"] = f"Defect remedied within 20 working days of citation ({mmeta.get('citation_date') or 'See Ticket'}). Dated renewal/compliance proof attached; statutory $10–$20 admin fee tendered."
            pf["opt_1"] = True
            pf["opt_2"] = True
            pf["opt_3"] = True
        elif doc_id == "tx_mun_04_ability_to_pay":
            pf["section_1"] = f"Citation #: {cite_no or 'See Ticket'} | Court: {court_lbl} | Assessed Fine/Costs: {('$' + fine_amt) if fine_amt else 'See Court Notice'}"
            pf["section_2"] = "Pursuant to CCP Arts. 45A.251, 45A.254, 45A.257 & Art. 1.053, Defendant requests an Ability-to-Pay hearing for a manageable monthly payment plan, community service credit, or partial/full indigency waiver."
            pf["opt_1"] = True
            pf["opt_2"] = True
        elif doc_id == "tx_mun_05_not_guilty_morton":
            pf["section_1"] = f"Citation #: {cite_no or 'See Ticket'} | Court: {court_lbl} | Offense: {viol} | Appearance Date: {app_dt}"
            pf["section_2"] = "Pursuant to CCP Art. 39.14 (Michael Morton Act), Defendant requests inspection/production of offense report, officer notes, dashcam & bodycam video, and radar/lidar calibration logs."
            pf["opt_1"] = True
            pf["opt_2"] = True
            pf["opt_3"] = True
    return pf


def build_departure_packet_zip(
    db: Session,
    case: Case,
    filing_code: str = "",
    fee_mode: str = "",
    service_method: str = "",
    blank: bool = False,
) -> tuple[bytes, str]:
    """Assemble the complete Departure Packet .zip: 00_STEP_CARD + ordered fillable PDFs."""
    jur = (case.jurisdiction or "TX").upper()
    track = (case.track or "civil").lower()
    is_family = track == "family"
    is_criminal = track == "criminal"
    is_eviction = track == "eviction"
    ev_meta = (case.m6_state or {}).get("eviction") or {}
    ev_sub_raw = str(ev_meta.get("subtrack") or "landlord_eviction").lower()
    if ev_sub_raw == "lockout_deposit" and str(ev_meta.get("lockout_kind") or "").lower() == "deposit":
        ev_sub_raw = "security_deposit"
    subtrack = (
        str(((case.m6_state or {}).get("criminal") or {}).get("subtrack") or "expunction").lower()
        if is_criminal
        else (
            ev_sub_raw
            if is_eviction
            else (case.family_subtrack or "").lower()
        )
    )
    role = (case.role or "plaintiff").lower()
    tier = (case.court_tier or ("supreme" if jur == "BC" else ("jp" if is_eviction else ("district" if is_family else "county")))).lower()
    eff_fee = fee_mode or case.fee_path or "pay_fee"
    eff_code = filing_code or _default_filing_code(jur, role, tier, track=track, family_subtrack=subtrack)
    eff_svc = service_method or ("eservice" if role == "defendant" else "constable")

    parties = list(db.scalars(select(Party).where(Party.case_id == case.id)).all())
    ledger = deadlines.compute_money_ledger(db, case.id)
    claimed_total = float(ledger.get("claimed_total") or 0.0)

    ordered_specs = resolve_ordered_packet_specs(jur, role, tier, eff_fee, track=track, family_subtrack=subtrack)
    step_card_bytes = build_step_card_pdf(
        case=case,
        parties=parties,
        ledger_total=claimed_total,
        filing_code=eff_code,
        fee_mode=eff_fee,
        service_method=eff_svc,
        ordered_specs=ordered_specs,
    )
    step_card_name = (
        "00_STEP_CARD_BC_CSO.pdf"
        if jur == "BC"
        else (
            "00_STEP_CARD_TX_Family_eFileTexas.pdf"
            if is_family
            else (
                "00_STEP_CARD_TX_Criminal_eFileTexas.pdf"
                if is_criminal
                else ("00_STEP_CARD_TX_Eviction_JP.pdf" if is_eviction else "00_STEP_CARD_TX_eFileTexas.pdf")
            )
        )
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(step_card_name, step_card_bytes)
        for sp in ordered_specs:
            prefill = None if blank else _build_user_accepted_prefill(db, case, parties, claimed_total, sp["doc_id"])
            pdf_bytes, _ = library_42.generate_library_42_pdf(sp["doc_id"], prefill=prefill)
            zf.writestr(sp["zip_name"], pdf_bytes)

    prefix = (
        f"CourtForge_{jur}_Family"
        if is_family
        else (f"CourtForge_{jur}_Eviction" if is_eviction else f"CourtForge_{jur}")
    )
    blank_tag = "_Blank_Fillable" if blank else ""
    zip_filename = f"{prefix}{blank_tag}_eFile_Kit_{_slug(case.county or tier)}.zip"
    return buf.getvalue(), zip_filename
