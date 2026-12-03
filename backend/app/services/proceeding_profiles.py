"""Universal Judicial Proceeding Profiles (6 Tracks: Civil, Business, Family, Criminal, Admin).

Every judicial proceeding shares the same courthouse spine (6 real rooms, SHA-256 Vault,
Clickable Bates Binder, Timeline, Conflict Matrix, Deadlines, Consistency Gate) while
adapting captions, burden of proof, constitutional/privacy guardrails, Ripeness Gates,
and .docx templates cleanly from ONE data-driven profile.
"""
from __future__ import annotations

from typing import Any


SUPPORTED_PROCEEDINGS = (
    "civil_defense",
    "civil_plaintiff",
    "business_litigation",
    "family",
    "criminal_defense",
    "administrative",
)

PROCEEDING_PROFILES: dict[str, dict[str, Any]] = {
    "civil_defense": {
        "id": "civil_defense",
        "name": "Civil Litigation (Defense)",
        "short": "Civil Defense",
        "party_a_label": "Plaintiff",
        "party_b_label": "Defendant",
        "user_role_label": "Defendant (Pro Se)",
        "burden_of_proof": "Preponderance of the Evidence (Plaintiff bears burden on claims; Defendant on affirmative defenses)",
        "jury_note": "Civil jury trial requires a timely written Jury Demand + fee (or sworn Fee Waiver).",
        "jury_fee_applies": True,
        "safety_banner": "",
        "strict_minor_privacy": False,
        "primary_action_id": "original_answer",
        "primary_action_title": "File Written Answer / Responsive Pleading",
        "primary_template": "original_answer",
        "milestone_primary_label": "Written Answer Filed",
        "milestone_discovery_label": "Civil Discovery Window Open",
        "milestone_judgment_label": "Final Judgment Entered",
        "exhibit_example": "[uploaded sealed record]",
    },
    "civil_plaintiff": {
        "id": "civil_plaintiff",
        "name": "Civil Litigation (Plaintiff / Claimant)",
        "short": "Civil Plaintiff",
        "party_a_label": "Plaintiff",
        "party_b_label": "Defendant",
        "user_role_label": "Plaintiff (Pro Se)",
        "burden_of_proof": "Preponderance of the Evidence (Plaintiff must prove each element of every claim)",
        "jury_note": "Civil jury trial requires a timely written Jury Demand + fee (or sworn Fee Waiver).",
        "jury_fee_applies": True,
        "safety_banner": "",
        "strict_minor_privacy": False,
        "primary_action_id": "original_answer",
        "primary_action_title": "File Original Petition / Complaint & Complete Service of Process",
        "primary_template": "original_petition",
        "milestone_primary_label": "Original Petition Filed & Served",
        "milestone_discovery_label": "Civil Discovery Window Open",
        "milestone_judgment_label": "Final Judgment Entered",
        "exhibit_example": "[uploaded sealed record]",
    },
    "business_litigation": {
        "id": "business_litigation",
        "name": "Business & Commercial Litigation",
        "short": "Business / Commercial",
        "party_a_label": "Plaintiff / Claimant",
        "party_b_label": "Defendant / Counter-Plaintiff",
        "user_role_label": "Pro Se Party (Note: Most courts require licensed counsel for LLCs/Corporations)",
        "burden_of_proof": "Preponderance of the Evidence (Verify applicable commercial/contract statute)",
        "jury_note": "Check contract for jury-waiver or mandatory arbitration clauses before filing a Jury Demand.",
        "jury_fee_applies": True,
        "safety_banner": (
            "Entity Representation Notice: In most U.S. state and federal courts, an individual may appear Pro Se, "
            "but an LLC, Corporation, or Partnership generally MUST be represented by a licensed attorney (except narrow small-claims exceptions)."
        ),
        "strict_minor_privacy": False,
        "primary_action_id": "original_answer",
        "primary_action_title": "File Commercial Pleading / Answer",
        "primary_template": "original_answer",
        "milestone_primary_label": "Commercial Pleading / Answer Filed",
        "milestone_discovery_label": "Commercial Discovery & Disclosures Open",
        "milestone_judgment_label": "Final Commercial Judgment Entered",
        "exhibit_example": "[uploaded sealed record]",
    },
    "family": {
        "id": "family",
        "name": "Family Law (Divorce / Custody / Support)",
        "short": "Family Law",
        "party_a_label": "Petitioner",
        "party_b_label": "Respondent",
        "user_role_label": "Pro Se Party (Petitioner / Respondent)",
        "burden_of_proof": "Preponderance of the Evidence & Best Interest of the Child (Verify state family code)",
        "jury_note": "Most family hearings are bench trials before a Judge; verify state-specific jury rights.",
        "jury_fee_applies": True,
        "safety_banner": (
            "Family Privacy Shield Active: NEVER include full names or birthdates of minor children in public filings — "
            "use initials only (e.g., 'A.B.') and redact account numbers under TRCP 21c / FRCP 5.2 / CRC 1.201."
        ),
        "strict_minor_privacy": True,
        "primary_action_id": "original_answer",
        "primary_action_title": "File Family Petition / Response & Required Disclosures",
        "primary_template": "family_response",
        "milestone_primary_label": "Family Petition / Response Filed",
        "milestone_discovery_label": "Financial Disclosures & Discovery Open",
        "milestone_judgment_label": "Final Decree / Order Signed",
        "exhibit_example": "[uploaded sealed record]",
    },
    "criminal_defense": {
        "id": "criminal_defense",
        "name": "Criminal Defense",
        "short": "Criminal Defense",
        "party_a_label": "State / People / United States",
        "party_b_label": "Defendant",
        "user_role_label": "Defendant (Organizing Discovery for Counsel or Pro Se Prep)",
        "burden_of_proof": "Beyond a Reasonable Doubt (Prosecution bears 100% of the burden; Defendant is presumed innocent)",
        "jury_note": "Sixth Amendment Constitutional Right to Jury Trial (for non-petty offenses) — NO civil jury fee applies.",
        "jury_fee_applies": False,
        "safety_banner": (
            "Constitutional Rights Notice (5th & 6th Amendments): If your charge carries potential jail or prison time, "
            "you have a constitutional right to a licensed defense attorney (including a free Public Defender if indigent). "
            "Never waive counsel lightly and NEVER write or file factual admissions that waive your 5th Amendment right to remain silent."
        ),
        "strict_minor_privacy": False,
        "primary_action_id": "original_answer",
        "primary_action_title": "File Discovery & Brady Exculpatory Evidence Request",
        "primary_template": "criminal_discovery",
        "milestone_primary_label": "Arraignment / Discovery & Brady Request Filed",
        "milestone_discovery_label": "Prosecution Discovery Production Open",
        "milestone_judgment_label": "Verdict / Sentencing Judgment Entered",
        "exhibit_example": "[uploaded sealed record]",
    },
    "administrative": {
        "id": "administrative",
        "name": "Administrative / Agency / Other Proceeding",
        "short": "Administrative / Other",
        "party_a_label": "Claimant / Appellant",
        "party_b_label": "Agency / Respondent",
        "user_role_label": "Claimant / Pro Se Party",
        "burden_of_proof": "Substantial Evidence / Preponderance (Verify exact standard on your Agency Hearing Notice)",
        "jury_note": "Administrative hearings are heard by an Administrative Law Judge / Hearing Officer (no jury).",
        "jury_fee_applies": False,
        "safety_banner": (
            "Agency Rules Notice: Administrative deadlines are strictly governed by the written Notice of Determination "
            "or Agency Order you received. Always verify the exact appeal/hearing deadline printed on that notice."
        ),
        "strict_minor_privacy": False,
        "primary_action_id": "original_answer",
        "primary_action_title": "File Written Hearing / Appeal Request & Administrative Record Index",
        "primary_template": "exhibit_list",
        "milestone_primary_label": "Written Agency Hearing / Appeal Request Filed",
        "milestone_discovery_label": "Agency Record & File Exchange Open",
        "milestone_judgment_label": "Final Agency Decision / Order Issued",
        "exhibit_example": "[uploaded sealed record]",
    },
}


def validate_template_for_proceeding(proceeding_type: str, template_id: str) -> str | None:
    """Return a clear blocking reason if `template_id` is procedurally invalid for `proceeding_type`, else None."""
    proc = get_proceeding_profile(proceeding_type)
    pid = proc["id"]
    if template_id == "jury_demand" and not proc["jury_fee_applies"]:
        return (
            f"Civil Jury Demand (.docx) is blocked on the {proc['name']} track: {proc['jury_note']}"
        )
    if template_id == "criminal_discovery" and pid != "criminal_defense":
        return (
            f"Criminal Discovery / Brady Motion (.docx) is only valid on the Criminal Defense track (current track: {proc['name']})."
        )
    if template_id == "family_response" and pid != "family":
        return (
            f"Family Law Response (.docx) is only valid on the Family Law track (current track: {proc['name']})."
        )
    if template_id == "original_answer" and pid in ("civil_plaintiff", "criminal_defense", "administrative"):
        return (
            f"Defendant's Civil Original Answer (.docx) is blocked on the {proc['name']} track."
        )
    if template_id == "original_petition" and pid in ("criminal_defense", "administrative"):
        return (
            f"Civil Original Petition / Complaint (.docx) is blocked on the {proc['name']} track."
        )
    return None


def get_proceeding_profile(proceeding_type: str) -> dict[str, Any]:
    key = proceeding_type if proceeding_type in PROCEEDING_PROFILES else "civil_defense"
    return PROCEEDING_PROFILES[key]


def list_proceeding_profiles() -> list[dict[str, Any]]:
    return [PROCEEDING_PROFILES[k] for k in SUPPORTED_PROCEEDINGS]
