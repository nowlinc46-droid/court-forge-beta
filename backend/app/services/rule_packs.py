"""Phase 4: Read-Only Texas .gov SQLite FTS5 Rule Pack (tx_trcp) — Core + 4 Modular Track Packs.

100% public-domain Texas government law (17 U.S.C. § 105; Georgia v. Public.Resource.Org) organized into:
  - tx_core_civil       (Always-on universal Texas civil rules: TRCP 21a, 21c, 47, 57, 92, 99(b), 145, 166a, TRE 902(10), CPRC § 132.001)
  - tx_civil_consumer   (General Civil, Contract, Consumer/DTPA, Conversion, Bailment & Property)
  - tx_small_claims_jp  (Justice Court Small Claims up to $20,000: TRCP 500–507)
  - tx_debt_collection  (Debt Claims & Sworn Account Defense: TRCP 508, TRCP 185)
  - tx_eviction_housing (Strictly isolated Eviction & Landlord-Tenant: TRCP 510, Tex. Prop. Code Ch. 92)
  - tx_family_law       (Strictly isolated Family Law: Tex. Fam. Code)

Track-pack gating prevents eviction/housing rules from ever bleeding into non-eviction civil cases,
while still allowing explicit user search or automatic activation on genuine housing cases.
"""
from __future__ import annotations

from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3
from typing import Any

from app.services.encoder_engine import cosine_sim, embed_text

PACK_DIR = Path(__file__).resolve().parent.parent / "data" / "rule_packs"
PACK_VERSION = "2026.09-tx-trackpacks"

TEXAS_TRACK_PACKS: list[dict[str, str]] = [
    {
        "id": "tx_civil_consumer",
        "label": "TX Civil, Contract, Consumer & Property",
        "short": "Civil & Consumer",
        "summary": "Breach of contract, DTPA (60-day notice), conversion, bailment, repair disputes, fraud & property claims.",
    },
    {
        "id": "tx_small_claims_jp",
        "label": "TX Justice Court Small Claims (Up to $20,000)",
        "short": "Small Claims (JP)",
        "summary": "TRCP 500–507: relaxed evidence rules, 14-day Answer, Judge's leave for discovery & 21-day de novo appeal.",
    },
    {
        "id": "tx_debt_collection",
        "label": "TX Debt Claims & Sworn Account Defense",
        "short": "Debt & Accounts",
        "summary": "TRCP 508 debt-claim itemization, TRCP 185 Sworn Account verified-denial rule & 4-year limitations.",
    },
    {
        "id": "tx_eviction_housing",
        "label": "TX Eviction & Landlord-Tenant",
        "short": "Eviction & Housing",
        "summary": "TRCP 510 (5-day appeal + rent registry deposit) & Tex. Prop. Code Ch. 92 (repairs & security deposits).",
    },
]

TRACK_PACK_LABELS: dict[str, str] = {
    "tx_core_civil": "TX Core Civil (Always Active)",
    **{p["id"]: p["label"] for p in TEXAS_TRACK_PACKS},
    "tx_family_law": "TX Family Law",
}

_EVICTION_SIGNAL_RE = re.compile(
    r"\b(evict(?:ion|ed)?|forcible\s+detainer|trcp\s*510|510\.\d+|notice\s+to\s+vacate|landlord|tenant|"
    r"security\s+deposit|unpaid\s+rent|writ\s+of\s+possession|ceiling\s+leak|habitability|lease\s+termination)\b",
    re.IGNORECASE,
)
_DEBT_SIGNAL_RE = re.compile(
    r"\b(debt\s+collect(?:or|ion)|credit\s+card|sworn\s+account|trcp\s*508|508\.\d+|trcp\s*185|"
    r"collection\s+agency|midland\s+(?:credit|funding)|portfolio\s+recovery|lvnv|charge[\s-]*off|debt\s+claim)\b",
    re.IGNORECASE,
)
_JP_SIGNAL_RE = re.compile(
    r"\b(justice\s+court|small\s+claims|justice\s+of\s+the\s+peace|trcp\s*50[0-7]|jp\s+court|precinct\s+\d)\b",
    re.IGNORECASE,
)
_FAMILY_SIGNAL_RE = re.compile(
    r"\b(divorce|custody|sapcr|conservatorship|child\s+support|visitation|parenting\s+plan)\b",
    re.IGNORECASE,
)


def detect_case_track_pack(
    case_blob: str = "",
    court_name: str = "",
    proceeding_type: str = "",
) -> dict[str, str]:
    """Deterministically detect the active modular Texas Track Pack from case signals (never defaults to eviction)."""
    combined = f"{court_name} {case_blob}".strip()
    if proceeding_type == "family" or _FAMILY_SIGNAL_RE.search(combined):
        return {"id": "tx_family_law", "label": TRACK_PACK_LABELS["tx_family_law"], "short": "Family Law"}
    if _EVICTION_SIGNAL_RE.search(combined):
        return next(p for p in TEXAS_TRACK_PACKS if p["id"] == "tx_eviction_housing")
    if _DEBT_SIGNAL_RE.search(combined):
        return next(p for p in TEXAS_TRACK_PACKS if p["id"] == "tx_debt_collection")
    if _JP_SIGNAL_RE.search(combined):
        return next(p for p in TEXAS_TRACK_PACKS if p["id"] == "tx_small_claims_jp")
    return next(p for p in TEXAS_TRACK_PACKS if p["id"] == "tx_civil_consumer")


# Curated 100% Public-Domain Texas .gov Rules, Forms & Structural Examples (Core + 4 Modular Track Packs)
STATE_RULE_PACK_DATA: dict[str, list[dict[str, Any]]] = {
    "tx_trcp": [
        # ── TX CORE CIVIL (ALWAYS ACTIVE) ──
        {
            "id": "tx_trcp_47",
            "title": "Texas Claims for Relief & Fair Notice Pleading",
            "citation": "Tex. R. Civ. P. 47",
            "arena": "general_civil",
            "track_pack": "tx_core_civil",
            "tracks": "civil_plaintiff,civil_defense,business_litigation",
            "verbatim_text": (
                "An original pleading which sets forth a claim for relief shall contain: (a) a short statement of the "
                "cause of action sufficient to give fair notice of the claim involved; (b) a statement that the damages "
                "sought are within the jurisdictional limits of the court; (c) a statement of the monetary relief range "
                "sought (e.g., $250,000 or less, excluding interest, statutory or punitive damages and penalties, and "
                "attorney's fees and costs); and (d) a demand for judgment for all the other relief to which the party deems himself entitled."
            ),
            "source_url": "https://www.txcourts.gov/media/1463426/texas-rules-of-civil-procedure.pdf",
            "source_location": "Texas Rules of Civil Procedure (2026 Official PDF), Part II, Rule 47",
            "guardrail_note": "Required in District and County Court Original Petitions — omitting the TRCP 47 monetary relief band can trigger a special exception.",
            "example_structure": "1) Court & Parties Caption -> 2) TRCP 47 Relief Band -> 3) Numbered Plain Facts -> 4) Causes of Action -> 5) TRCP 57 Signature Block.",
            "unlock_template_id": "original_petition",
            "form_id": "TX Original Petition (TRCP 47 / 79)",
            "keywords": "petition relief band damages 250000 fair notice pleading plaintiff district county court trcp 47",
        },
        {
            "id": "tx_trcp_92",
            "title": "Texas General Denial & Written Answer Deadlines",
            "citation": "Tex. R. Civ. P. 92 & 99(b)",
            "arena": "general_civil",
            "track_pack": "tx_core_civil",
            "tracks": "civil_defense,business_litigation",
            "verbatim_text": (
                "A general denial of matters pleaded by the adverse party which are not required to be denied under oath, "
                "shall be sufficient to put the same in issue. In District and County Court, the defendant's written answer "
                "is due by 10:00 a.m. on the Monday next after the expiration of twenty days after the date of service."
            ),
            "source_url": "https://www.txcourts.gov/media/1463426/texas-rules-of-civil-procedure.pdf",
            "source_location": "Texas Rules of Civil Procedure (2026 Official PDF), Part II, Rules 92 & 99(b)",
            "guardrail_note": "Filing a timely written Answer stops default judgment — verify whether any TRCP 93 verified denial or TRCP 94 affirmative defense applies.",
            "example_structure": "1) Exact Cause # & Caption -> 2) General Denial (TRCP 92) -> 3) TRCP 57 Signature + e-Service Email -> 4) TRCP 21a Certificate of Service.",
            "unlock_template_id": "original_answer",
            "form_id": "TX Original Answer / General Denial (TRCP 92)",
            "keywords": "answer general denial deadline monday 20 days default judgment defendant trcp 92 99b",
        },
        {
            "id": "tx_trcp_21c",
            "title": "Texas Sensitive-Data Privacy & Redaction Shield",
            "citation": "Tex. R. Civ. P. 21c",
            "arena": "general_civil",
            "track_pack": "tx_core_civil",
            "tracks": "civil_defense,civil_plaintiff,family,business_litigation",
            "verbatim_text": (
                "Unless required by statute or court order, a document containing sensitive data (driver's license, passport, "
                "Social Security, tax ID, bank or credit card account numbers, or a minor's birth date, home address, and name) "
                "may not be filed with a court unless the sensitive data is redacted using 'X' in place of each omitted digit or character."
            ),
            "source_url": "https://www.txcourts.gov/media/1463426/texas-rules-of-civil-procedure.pdf",
            "source_location": "Texas Rules of Civil Procedure (2026 Official PDF), Part II, Rule 21c",
            "guardrail_note": "One of the top causes of eFileTexas clerk rejections — always keep untouched originals in your Safe and upload redacted copies to eFileTexas.",
            "example_structure": "1) Mask SSN/DL/Account Numbers -> 2) Replace minor full names with initials -> 3) Retain unredacted original safely in Wall Safe.",
            "unlock_template_id": "exhibit_list",
            "form_id": "TX TRCP 21c Redaction & Exhibit Index",
            "keywords": "redaction privacy sensitive data ssn social security account number minor initials efile rejection trcp 21c",
        },
        {
            "id": "tx_trcp_145",
            "title": "Texas Statement of Inability to Afford Payment of Court Costs",
            "citation": "Tex. R. Civ. P. 145(a)-(b)",
            "arena": "general_civil",
            "track_pack": "tx_core_civil",
            "tracks": "civil_defense,civil_plaintiff,family,business_litigation",
            "verbatim_text": (
                "A party who files a Statement of Inability to Afford Payment of Court Costs cannot be required to pay "
                "costs except by order of the court as provided by this rule. The clerk must make the Supreme Court-approved "
                "form available for free without requiring a request."
            ),
            "source_url": "https://www.txcourts.gov/media/1463426/texas-rules-of-civil-procedure.pdf",
            "source_location": "Texas Rules of Civil Procedure (2026 Official PDF), Part II, Rule 145(a)-(b)",
            "guardrail_note": "Always upload the TRCP 145 Statement of Inability as its OWN separate PDF in eFileTexas — never merge it inside your Petition or Answer.",
            "example_structure": "1) Check public benefits OR list monthly household income & expenses -> 2) Sign under penalty of perjury -> 3) File as separate Lead Document.",
            "unlock_template_id": "fee_waiver",
            "form_id": "TX Supreme Court TRCP 145 Bilingual Statement of Inability",
            "keywords": "fee waiver indigent poverty inability to pay court costs appeal bond snap medicaid ssi trcp 145",
        },
        {
            "id": "tx_trcp_166a_2026",
            "title": "2026 Texas Summary Judgment Response (21 Days After Motion Filed)",
            "citation": "Tex. R. Civ. P. 166a(d)(1) (2026 Rewrite)",
            "arena": "general_civil",
            "track_pack": "tx_core_civil",
            "tracks": "civil_defense,civil_plaintiff,family,business_litigation",
            "verbatim_text": (
                "(d) Response. (1) Time to File. Except on leave of court or agreement of the parties, the nonmovant "
                "must file a response within 21 days after the motion is filed. (2) Contents. The nonmovant must "
                "produce any evidence in support of the response."
            ),
            "source_url": "https://www.txcourts.gov/media/1463426/texas-rules-of-civil-procedure.pdf",
            "source_location": "Texas Rules of Civil Procedure (2026 Official PDF), Part II, Rule 166a(d)(1), p. 89",
            "guardrail_note": "2026 REWRITE ALERT: Summary judgment responses are strictly due within 21 days AFTER the opposing motion is filed — live testimony is not allowed.",
            "example_structure": "1) Sworn Declaration disputing material facts -> 2) Attach authenticated contradicting exhibits -> 3) Serve & file within 21 days.",
            "unlock_template_id": "original_answer",
            "form_id": "TX TRCP 166a(d)(1) Written Summary Judgment Response",
            "keywords": "summary judgment msj response opposition 21 days disputed fact affidavit declaration contradiction trcp 166a",
        },
        {
            "id": "tx_cprc_132_001",
            "title": "Texas Unsworn Declaration Under Penalty of Perjury (No Notary Needed)",
            "citation": "Tex. Civ. Prac. & Rem. Code § 132.001",
            "arena": "general_civil",
            "track_pack": "tx_core_civil",
            "tracks": "civil_defense,civil_plaintiff,family,business_litigation",
            "verbatim_text": (
                "Except as provided by Subsection (b), an unsworn declaration may be used in lieu of a written sworn "
                "declaration, verification, certification, oath, or affidavit required by statute or required by a rule, "
                "order, or requirement adopted as provided by law. It must be in writing and subscribed by the person making "
                "the declaration as true under penalty of perjury."
            ),
            "source_url": "https://statutes.capitol.texas.gov/Docs/CP/htm/CP.132.htm#132.001",
            "source_location": "Texas Civil Practice & Remedies Code, Ch. 132, § 132.001",
            "guardrail_note": "Must include statutory jurat (full name, date of birth, address, county, state, date, and penalty-of-perjury line). Useful for motions — not a substitute for live testimony at a contested trial.",
            "example_structure": "1) Personal-Knowledge Facts -> 2) Attach true/correct exhibit copies -> 3) Statutory § 132.001 Jurat & Signature.",
            "unlock_template_id": "exhibit_list",
            "form_id": "TX Unsworn Declaration (CPRC § 132.001)",
            "keywords": "unsworn declaration affidavit notary perjury sworn statement verification cprc 132.001",
        },
        {
            "id": "tx_tre_902_10",
            "title": "Texas Business Records Affidavit (14-Day Pre-Trial Self-Authentication)",
            "citation": "Tex. R. Evid. 902(10) & 803(6)",
            "arena": "general_civil",
            "track_pack": "tx_core_civil",
            "tracks": "civil_defense,civil_plaintiff,business_litigation",
            "verbatim_text": (
                "The original or a copy of a record that meets the requirements of Rule 803(6) or (7) is self-authenticating "
                "if the record is accompanied by an affidavit that complies with subparagraph (B) and the record and affidavit "
                "are served on each other party at least 14 days before trial."
            ),
            "source_url": "https://www.txcourts.gov/media/1442383/texas-rules-of-evidence-updated-with-amendments-effective-1-1-2018-f.pdf",
            "source_location": "Texas Rules of Evidence, Article IX, Rule 902(10)(A)",
            "guardrail_note": "Serve the Business Records Affidavit and exact numbered pages on the opposing party at least 14 days before trial to avoid needing a live records custodian.",
            "example_structure": "1) Numbered Business Records (invoices/receipts/ledgers) -> 2) Custodian Affidavit stating page count & regular course of business -> 3) Serve 14+ days pre-trial.",
            "unlock_template_id": "exhibit_list",
            "form_id": "TX Business Records Affidavit (TRE 902(10))",
            "keywords": "business records affidavit invoice receipt billing statement self authenticating 14 days hearsay tre 902 803",
        },

        # ── TRACK PACK 1: TX CIVIL, CONTRACT, CONSUMER & PROPERTY ──
        {
            "id": "tx_dtpa_17_505",
            "title": "Texas DTPA 60-Day Pre-Suit Written Notice Requirement",
            "citation": "Tex. Bus. & Com. Code § 17.505(a)",
            "arena": "civil_consumer",
            "track_pack": "tx_civil_consumer",
            "tracks": "civil_plaintiff,civil_defense,business_litigation",
            "verbatim_text": (
                "As a prerequisite to filing a suit seeking damages under Subdivision (1) of Subsection (b) of Section 17.50 "
                "against any person, a consumer shall give written notice to the person at least 60 days before filing the suit "
                "advising the person in reasonable detail of the consumer's specific complaint and the amount of economic damages, "
                "damages for mental anguish, and expenses, including attorneys' fees, if any, reasonably incurred."
            ),
            "source_url": "https://statutes.capitol.texas.gov/Docs/BC/htm/BC.17.htm#17.505",
            "source_location": "Texas Business & Commerce Code, Ch. 17, Subch. E, § 17.505(a)",
            "guardrail_note": "Keep a sealed copy of your dated written DTPA notice AND certified mail / delivery receipt so you can prove the 60-day waiting period ran cleanly.",
            "example_structure": "1) Specific factual complaint -> 2) Itemized economic damages & expenses -> 3) Certified Mail Return Receipt -> 4) Count 60 full calendar days.",
            "unlock_template_id": "original_petition",
            "form_id": "TX DTPA Consumer Petition (Tex. Bus. & Com. Code Ch. 17)",
            "keywords": "dtpa deceptive trade practices 60 day pre-suit written notice demand letter consumer damages warranty repair",
        },
        {
            "id": "tx_cprc_16_003_conversion",
            "title": "Texas 2-Year Limitations — Conversion, Property Damage & Personal Tort",
            "citation": "Tex. Civ. Prac. & Rem. Code § 16.003(a)",
            "arena": "civil_consumer",
            "track_pack": "tx_civil_consumer",
            "tracks": "civil_plaintiff,civil_defense,business_litigation",
            "verbatim_text": (
                "Except as provided by Sections 16.010, 16.0031, and 16.0045, a person must bring suit for trespass for injury "
                "to the estate or to the property of another, conversion of personal property, taking or detaining the personal "
                "property of another, personal injury, forcible entry and detainer, and forcible detainer not later than two years "
                "after the day the cause of action accrues."
            ),
            "source_url": "https://statutes.capitol.texas.gov/Docs/CP/htm/CP.16.htm#16.003",
            "source_location": "Texas Civil Practice & Remedies Code, Ch. 16, § 16.003(a)",
            "guardrail_note": "Verify the exact accrual date on your Timeline — Texas enforces a strict 2-year statute of limitations for conversion, bailment/property detention, and negligence.",
            "example_structure": "1) Proof of Ownership & Value -> 2) Drop-off / Bailment or Taking Date -> 3) Written Demand for Return & Refusal -> 4) File before 2-year cutoff.",
            "unlock_template_id": "original_petition",
            "form_id": "TX Civil Original Petition (Conversion / Property / Bailment)",
            "keywords": "conversion personal property bailment detaining property damage negligence tort 2 year statute of limitations vehicle repair",
        },
        {
            "id": "tx_cprc_16_004_contract",
            "title": "Texas 4-Year Limitations — Breach of Contract & Fraud",
            "citation": "Tex. Civ. Prac. & Rem. Code §§ 16.004(a), 16.051",
            "arena": "civil_consumer",
            "track_pack": "tx_civil_consumer",
            "tracks": "civil_plaintiff,civil_defense,business_litigation",
            "verbatim_text": (
                "A person must bring suit on the following actions not later than four years after the day the cause of action "
                "accrues: specific performance of a contract for the conveyance of real property, debt, fraud, or breach of "
                "fiduciary duty. Every action for which there is no express limitations period (including breach of contract) "
                "must be brought not later than four years after the day the cause of action accrues."
            ),
            "source_url": "https://statutes.capitol.texas.gov/Docs/CP/htm/CP.16.htm#16.004",
            "source_location": "Texas Civil Practice & Remedies Code, Ch. 16, §§ 16.004 & 16.051",
            "guardrail_note": "Keep the signed contract, estimate, or message chain showing agreed terms plus dated payment receipts and proof of non-performance.",
            "example_structure": "1) Signed Contract / Written Estimate -> 2) Proof of Your Payment -> 3) Proof of Breach / Incomplete Work -> 4) Itemized Replacement Cost.",
            "unlock_template_id": "original_petition",
            "form_id": "TX Breach of Contract / Fraud Petition",
            "keywords": "breach of contract fraud misrepresentation written agreement estimate contractor refund 4 year limitations",
        },

        # ── TRACK PACK 2: TX JUSTICE COURT SMALL CLAIMS (UP TO $20,000) ──
        {
            "id": "tx_trcp_500_3e",
            "title": "Texas Justice Court Small Claims Scope & Relaxed Evidence Rules",
            "citation": "Tex. R. Civ. P. 500.3(a) & 500.3(e)",
            "arena": "small_claims",
            "track_pack": "tx_small_claims_jp",
            "tracks": "civil_plaintiff,civil_defense",
            "verbatim_text": (
                "A small claims case is a lawsuit brought for the recovery of money damages, civil penalties, personal property, "
                "or other relief allowed by law where the claim is not for more than $20,000, excluding statutory interest and court "
                "costs. The Texas Rules of Evidence do not apply in Justice Court except when the judge hearing the case determines "
                "that a particular rule must be followed to ensure that the proceedings are fair to all parties."
            ),
            "source_url": "https://www.txcourts.gov/media/1463426/texas-rules-of-civil-procedure.pdf",
            "source_location": "Texas Rules of Civil Procedure (2026 Official PDF), Part V, Rule 500.3(a) & (e)",
            "guardrail_note": "Justice Court claims are capped at $20,000 (excluding court costs and statutory interest). Even with relaxed evidence rules, organized sealed exhibits carry far more weight.",
            "example_structure": "1) Verify claim <= $20,000 -> 2) Confirm proper Justice Court Precinct -> 3) Organize numbered receipts, photos & timeline.",
            "unlock_template_id": "original_petition",
            "form_id": "TX Justice Court Small Claims Petition (TRCP 502.2)",
            "keywords": "justice court small claims 20000 jp relaxed evidence trcp 500.3 502.2 precinct",
        },
        {
            "id": "tx_trcp_500_9",
            "title": "Texas Justice Court Pretrial Discovery Requires Judge's Leave",
            "citation": "Tex. R. Civ. P. 500.9(a)",
            "arena": "small_claims",
            "track_pack": "tx_small_claims_jp",
            "tracks": "civil_defense,civil_plaintiff,business_litigation",
            "verbatim_text": (
                "Pretrial discovery in Justice Court is limited to that which the judge considers reasonable and necessary. "
                "Any requests for pretrial discovery must be presented to the court for approval by written motion; "
                "discovery may not be served on the opposing party unless the judge signs an order granting leave."
            ),
            "source_url": "https://www.txcourts.gov/media/1463426/texas-rules-of-civil-procedure.pdf",
            "source_location": "Texas Rules of Civil Procedure (2026 Official PDF), Part V, Rule 500.9(a), p. 255",
            "guardrail_note": "Do NOT mail discovery requests directly to the other side in Texas Justice Court without first getting the Judge's signed order approving them.",
            "example_structure": "1) Written Motion for Leave for Pretrial Discovery -> 2) Attach short, specific list of requested records -> 3) Proposed Order for JP Judge.",
            "unlock_template_id": "exhibit_list",
            "form_id": "TX TRCP 500.9 Motion for Leave to Conduct Discovery",
            "keywords": "justice court discovery leave motion judge approval interrogatories production small claims trcp 500.9",
        },
        {
            "id": "tx_trcp_506_1",
            "title": "Texas Justice Court Civil Appeal (21-Day De Novo Clock)",
            "citation": "Tex. R. Civ. P. 506.1(a)",
            "arena": "small_claims",
            "track_pack": "tx_small_claims_jp",
            "tracks": "civil_defense,civil_plaintiff",
            "verbatim_text": (
                "A party may appeal a judgment by filing a bond, making a cash deposit, or filing a Statement of Inability "
                "to Afford Payment of Court Costs with the justice court within 21 days after the judgment is signed or the "
                "motion to reinstate, motion to set aside, or motion for new trial, if any, is denied."
            ),
            "source_url": "https://www.txcourts.gov/media/1463426/texas-rules-of-civil-procedure.pdf",
            "source_location": "Texas Rules of Civil Procedure (2026 Official PDF), Part V, Rule 506.1(a)",
            "guardrail_note": "Non-eviction Justice Court appeals have a strict 21-day window and are tried 'de novo' (fresh start) in County Court at Law.",
            "example_structure": "1) Exact Judgment Signed Date -> 2) Appeal Bond or TRCP 145 Statement within 21 days -> 3) Serve copy under TRCP 21a.",
            "unlock_template_id": "notice_of_appeal",
            "form_id": "TX Justice Court Appeal Bond / TRCP 506.1 Notice",
            "keywords": "justice court appeal 21 days de novo county court small claims trcp 506.1",
        },

        # ── TRACK PACK 3: TX DEBT CLAIMS & SWORN ACCOUNT DEFENSE ──
        {
            "id": "tx_trcp_508_2",
            "title": "Texas Justice Court Debt Claim Mandatory Petition Contents",
            "citation": "Tex. R. Civ. P. 508.2(a)",
            "arena": "debt_defense",
            "track_pack": "tx_debt_collection",
            "tracks": "civil_defense,civil_plaintiff",
            "verbatim_text": (
                "In a debt claim case, the petition must state: (1) for credit card or revolving accounts, the account name, "
                "account number (masked), date of issue/origination, date of charge-off or breach, amount owed as of a date "
                "certain, and whether the plaintiff seeks ongoing interest; and (2) if the debt was assigned, the date of "
                "assignment, the name of the original creditor, and the names of any prior holders of the debt."
            ),
            "source_url": "https://www.txcourts.gov/media/1463426/texas-rules-of-civil-procedure.pdf",
            "source_location": "Texas Rules of Civil Procedure (2026 Official PDF), Part V, Rule 508.2(a)",
            "guardrail_note": "Debt buyers suing in Texas Justice Court must plead the original creditor, charge-off date, and chain of assignment under TRCP 508.2.",
            "example_structure": "1) Check Petition for original creditor & assignment dates -> 2) Verify 4-year limitations (CPRC § 16.004) -> 3) File timely Answer (TRCP 502.5).",
            "unlock_template_id": "original_answer",
            "form_id": "TX Debt Claim Answer (TRCP 508 / 502.5)",
            "keywords": "debt claim credit card collector portfolio midland lvnv charge off assignment chain of title trcp 508",
        },
        {
            "id": "tx_trcp_185",
            "title": "Texas Suit on Sworn Account — Mandatory Verified Denial Rule",
            "citation": "Tex. R. Civ. P. 185 & 93(10)",
            "arena": "debt_defense",
            "track_pack": "tx_debt_collection",
            "tracks": "civil_defense,business_litigation",
            "verbatim_text": (
                "When any action or defense is founded upon an open account supported by an affidavit stating the claim is "
                "within the knowledge of affiant just and true, it shall be taken as prima facie evidence thereof, unless the "
                "party resisting such claim shall file a written denial, under oath (TRCP 93(10))."
            ),
            "source_url": "https://www.txcourts.gov/media/1463426/texas-rules-of-civil-procedure.pdf",
            "source_location": "Texas Rules of Civil Procedure (2026 Official PDF), Part II, Rules 185 & 93(10)",
            "guardrail_note": "CRITICAL TRAP: A plain unsworn General Denial is NOT enough to contest a properly pleaded TRCP 185 Sworn Account — a verified denial under oath / CPRC § 132.001 declaration is required.",
            "example_structure": "1) Check if opposing Petition attaches a TRCP 185 Sworn Account Affidavit -> 2) Include Verified Denial under TRCP 93(10) -> 3) Attach CPRC § 132.001 Declaration.",
            "unlock_template_id": "original_answer",
            "form_id": "TX Verified Denial / Sworn Account Answer (TRCP 185 & 93)",
            "keywords": "sworn account verified denial oath trcp 185 trcp 93 open account invoice debt defense",
        },

        # ── TRACK PACK 4: TX EVICTION & LANDLORD-TENANT (STRICTLY ISOLATED) ──
        {
            "id": "tx_prop_92_056",
            "title": "Landlord Duty to Repair After Written Notice",
            "citation": "Tex. Prop. Code §§ 92.052, 92.056",
            "arena": "eviction_housing",
            "track_pack": "tx_eviction_housing",
            "tracks": "civil_defense,civil_plaintiff",
            "verbatim_text": (
                "A landlord shall make a diligent effort to repair or remedy a condition if the tenant specifies "
                "the condition in a written notice to the person to whom or to the place where rent is normally paid, "
                "the tenant is not delinquent in payment of rent at the time notice is given, and the condition materially "
                "affects the physical health or safety of an ordinary tenant (presumed reasonable time: 7 days)."
            ),
            "source_url": "https://statutes.capitol.texas.gov/Docs/PR/htm/PR.92.htm#92.056",
            "source_location": "Texas Property Code, Title 8, Ch. 92, Subch. B, §§ 92.052 & 92.056",
            "guardrail_note": "Keep proof that rent was current when written repair notice was sent (attach bank/Zelle receipt + dated emails/photos).",
            "example_structure": "1) Signed Lease -> 2) Proof Rent Paid on Time -> 3) Dated Written Leak/Repair Notices -> 4) Dated Photos & Supporting Records.",
            "unlock_template_id": "original_answer",
            "form_id": "TX TRCP 92 / 502.5 Written Answer & Habitability Counterclaim",
            "keywords": "leak ceiling roof repair water mold habitability written notice landlord tenant 7 days diligent effort",
        },
        {
            "id": "tx_prop_92_104",
            "title": "Security Deposit 30-Day Refund & Itemized Accounting",
            "citation": "Tex. Prop. Code §§ 92.103, 92.104, 92.109",
            "arena": "eviction_housing",
            "track_pack": "tx_eviction_housing",
            "tracks": "civil_defense,civil_plaintiff",
            "verbatim_text": (
                "The landlord shall refund a security deposit to the tenant on or before the 30th day after the date "
                "the tenant surrenders the premises and provides a written forwarding address. A landlord may not retain "
                "any portion of a security deposit to cover normal wear and tear, and bears the burden of proving the "
                "retention of any portion of the security deposit was reasonable."
            ),
            "source_url": "https://statutes.capitol.texas.gov/Docs/PR/htm/PR.92.htm#92.104",
            "source_location": "Texas Property Code, Title 8, Ch. 92, Subch. C, §§ 92.103, 92.104 & 92.109",
            "guardrail_note": "Bad-faith retention can trigger statutory liability of $100 + 3x the wrongfully withheld portion + reasonable fees (Tex. Prop. Code § 92.109).",
            "example_structure": "1) Signed Lease & Security Deposit Receipt -> 2) Move-out Photos -> 3) Written Forwarding Address Proof -> 4) 30-Day Calendar Count.",
            "unlock_template_id": "original_petition",
            "form_id": "TX Justice Court Small Claims Petition (TRCP 502.2)",
            "keywords": "security deposit refund 30 days itemized accounting deduction normal wear tear withheld bad faith landlord tenant",
        },
        {
            "id": "tx_trcp_510_9",
            "title": "Texas Eviction Appeal (5-Day Clock + Mandatory 1-Rent-Period Registry Deposit)",
            "citation": "Tex. R. Civ. P. 510.9(a) & 510.9(c)(5)(B)",
            "arena": "eviction_housing",
            "track_pack": "tx_eviction_housing",
            "tracks": "civil_defense",
            "verbatim_text": (
                "A party may appeal a judgment in an eviction case by filing a bond, making a cash deposit, or filing "
                "a Statement of Inability to Afford Payment of Court Costs with the justice court within 5 days after "
                "the judgment is signed. In a nonpayment of rent eviction appealed via Statement of Inability, the tenant "
                "MUST pay one rental period into the justice court registry within 5 days."
            ),
            "source_url": "https://www.txcourts.gov/media/1463426/texas-rules-of-civil-procedure.pdf",
            "source_location": "Texas Rules of Civil Procedure (2026 Official PDF), Part V, Rule 510.9(a) & (c)(5)(B)",
            "guardrail_note": "CRITICAL: Even with a TRCP 145 Fee Waiver / Statement of Inability, failing to deposit 1 rent period within 5 days allows an immediate Writ of Possession.",
            "example_structure": "1) Signed Eviction Judgment Date -> 2) File TRCP 145 Statement within 5 days -> 3) Pay 1 month rent into Justice Court registry within 5 days (keep cashier's check receipt!).",
            "unlock_template_id": "notice_of_appeal",
            "form_id": "TX TRCP 510.9 Eviction Appeal + TRCP 145 Statement of Inability",
            "keywords": "eviction appeal 5 days writ of possession rent registry deposit nonpayment statement of inability fee waiver trcp 510",
        },

        # ── ISOLATED FAMILY LAW PACK (PHASE 2 READY) ──
        {
            "id": "tx_fam_6_703",
            "title": "Texas Family Law Jury Right & Minor Privacy Shield",
            "citation": "Tex. Fam. Code §§ 6.703, 105.002 & Tex. R. Civ. P. 21c",
            "arena": "family",
            "track_pack": "tx_family_law",
            "tracks": "family",
            "verbatim_text": (
                "In a suit for dissolution of a marriage or a suit affecting the parent-child relationship, either party "
                "may demand a jury trial on designated issues (such as primary conservatorship or property characterization), "
                "while minor children's full names and birthdates must be protected as sensitive data under TRCP 21c."
            ),
            "source_url": "https://statutes.capitol.texas.gov/Docs/FA/htm/FA.105.htm#105.002",
            "source_location": "Texas Family Code §§ 6.703 & 105.002; Tex. R. Civ. P. 21c (Sensitive Data Redaction)",
            "guardrail_note": "Texas is one of the rare states allowing Family Law jury trials — always redact SSNs, account numbers, and minor children's full names/DOBs before filing.",
            "example_structure": "1) Use child initials only (e.g. 'A.V.') -> 2) Parenting exchange log & text cluster counts -> 3) Financial/support ledger.",
            "unlock_template_id": "family_response",
            "form_id": "TX Family Law Response & Parenting / Financial Disclosures",
            "keywords": "family divorce custody visitation child support conservatorship minor privacy initials jury",
        },
    ],
}


def _pack_path(jurisdiction_id: str) -> Path:
    return PACK_DIR / "tx_trcp.sqlite"


def ensure_state_rule_pack(jurisdiction_id: str = "tx_trcp") -> Path:
    """Compile the read-only Texas .gov SQLite FTS5 + Embedding Rule Pack if absent or outdated."""
    PACK_DIR.mkdir(parents=True, exist_ok=True)
    jid = "tx_trcp"
    path = _pack_path(jid)

    needs_build = not path.exists()
    if not needs_build:
        try:
            with closing(sqlite3.connect(str(path))) as conn:
                ver = conn.execute("SELECT value FROM pack_meta WHERE key='version'").fetchone()
                if not ver or ver[0] != PACK_VERSION:
                    needs_build = True
        except Exception:
            needs_build = True

    if not needs_build:
        return path

    if path.exists():
        path.unlink(missing_ok=True)

    with closing(sqlite3.connect(str(path))) as conn:
        conn.execute("CREATE TABLE pack_meta (key TEXT PRIMARY KEY, value TEXT)")
        conn.execute("INSERT INTO pack_meta VALUES ('version', ?)", (PACK_VERSION,))
        conn.execute("INSERT INTO pack_meta VALUES ('jurisdiction_id', ?)", (jid,))
        conn.execute(
            """
            CREATE TABLE rules (
                id TEXT PRIMARY KEY,
                title TEXT,
                citation TEXT,
                arena TEXT,
                track_pack TEXT,
                tracks TEXT,
                verbatim_text TEXT,
                source_url TEXT,
                source_location TEXT,
                guardrail_note TEXT,
                example_structure TEXT,
                unlock_template_id TEXT,
                form_id TEXT,
                keywords TEXT,
                embedding_json TEXT
            )
            """
        )
        conn.execute(
            "CREATE VIRTUAL TABLE rules_fts USING fts5("
            "rule_id UNINDEXED, title, citation, verbatim_text, keywords, tokenize='porter unicode61')"
        )

        for r in STATE_RULE_PACK_DATA[jid]:
            embed_blob = f"{r['title']} {r['citation']} {r['verbatim_text']} {r['keywords']}"
            vec_json = json.dumps(embed_text(embed_blob))
            conn.execute(
                """
                INSERT INTO rules VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    r["id"],
                    r["title"],
                    r["citation"],
                    r["arena"],
                    r.get("track_pack", "tx_core_civil"),
                    r["tracks"],
                    r["verbatim_text"],
                    r["source_url"],
                    r["source_location"],
                    r["guardrail_note"],
                    r["example_structure"],
                    r["unlock_template_id"],
                    r["form_id"],
                    r["keywords"],
                    vec_json,
                ),
            )
            conn.execute(
                "INSERT INTO rules_fts (rule_id, title, citation, verbatim_text, keywords) VALUES (?, ?, ?, ?, ?)",
                (r["id"], r["title"], r["citation"], r["verbatim_text"], r["keywords"]),
            )
        conn.commit()
    return path


def ensure_all_state_rule_packs() -> list[str]:
    return [str(ensure_state_rule_pack(jid)) for jid in STATE_RULE_PACK_DATA]


def role4_search_state_rules(
    jurisdiction_id: str,
    query_text: str = "",
    proceeding_type: str = "",
    top_k: int = 6,
    track_pack: str = "",
) -> list[dict[str, Any]]:
    """Role 4: Hybrid Search (SQLite FTS5 BM25 + Cosine RRF) scoped cleanly to Core + Active Texas Track Pack."""
    path = ensure_state_rule_pack(jurisdiction_id)
    with closing(sqlite3.connect(str(path))) as conn:
        conn.row_factory = sqlite3.Row
        all_rows = [dict(r) for r in conn.execute("SELECT * FROM rules").fetchall()]

        fts_ranks: dict[str, int] = {}
        clean_q = (query_text or "").strip()
        if clean_q:
            q_tokens = [re.sub(r"[^\w]", "", tok) for tok in clean_q.split() if len(re.sub(r"[^\w]", "", tok)) >= 2]
            if q_tokens:
                fts_expr = " OR ".join(f'"{t}"' for t in q_tokens[:10])
                try:
                    fts_rows = conn.execute(
                        "SELECT rule_id, bm25(rules_fts) AS rank_score FROM rules_fts "
                        "WHERE rules_fts MATCH ? ORDER BY rank_score LIMIT 20",
                        (fts_expr,),
                    ).fetchall()
                    for idx, fr in enumerate(fts_rows, start=1):
                        fts_ranks[str(fr[0])] = idx
                except Exception:
                    fts_ranks = {}

    # Determine allowed Track Packs:
    # - Always include tx_core_civil + requested track_pack
    # - If user explicitly searched housing/debt/jp/family keywords, allow that pack too so explicit searches always work!
    allowed_packs: set[str] | None = None
    tp_clean = (track_pack or "").strip()
    if tp_clean and tp_clean != "all":
        allowed_packs = {"tx_core_civil", tp_clean}
        if clean_q:
            if _EVICTION_SIGNAL_RE.search(clean_q):
                allowed_packs.add("tx_eviction_housing")
            if _DEBT_SIGNAL_RE.search(clean_q):
                allowed_packs.add("tx_debt_collection")
            if _JP_SIGNAL_RE.search(clean_q):
                allowed_packs.add("tx_small_claims_jp")
            if _FAMILY_SIGNAL_RE.search(clean_q):
                allowed_packs.add("tx_family_law")

    q_vec = embed_text(clean_q) if clean_q else []
    scored: list[tuple[float, dict[str, Any]]] = []

    for row in all_rows:
        row_tp = str(row.get("track_pack") or "tx_core_civil")
        if allowed_packs is not None and row_tp not in allowed_packs:
            continue

        vec_score = 0.0
        if q_vec:
            try:
                r_vec = json.loads(row.get("embedding_json") or "[]")
                vec_score = cosine_sim(q_vec, r_vec)
            except Exception:
                vec_score = 0.0

        # Reciprocal Rank Fusion (BM25 + Semantic Cosine) + subtle preference for active specialized pack
        rrf_fts = (1.0 / (12.0 + fts_ranks[row["id"]])) if row["id"] in fts_ranks else 0.0
        track_bonus = 0.05 if (proceeding_type and proceeding_type in (row.get("tracks") or "")) else 0.0
        pack_bonus = 0.08 if (tp_clean and row_tp == tp_clean) else 0.0
        total_score = (
            (vec_score * 0.65) + (rrf_fts * 6.0) + track_bonus + pack_bonus
            if clean_q
            else (0.5 + track_bonus + pack_bonus)
        )

        out = {
            "id": row["id"],
            "title": row["title"],
            "citation": row["citation"],
            "arena": row["arena"],
            "track_pack": row_tp,
            "track_pack_label": TRACK_PACK_LABELS.get(row_tp, row_tp),
            "verbatim_text": row["verbatim_text"],
            "source_url": row["source_url"],
            "source_location": row["source_location"],
            "guardrail_note": row["guardrail_note"],
            "example_structure": row["example_structure"],
            "unlock_template_id": row["unlock_template_id"],
            "form_id": row["form_id"],
            "match_score": round(min(0.99, max(0.0, total_score)), 3),
            "fts_matched": row["id"] in fts_ranks,
        }
        scored.append((total_score, out))

    scored.sort(key=lambda pair: -pair[0])
    return [item for _, item in scored[:top_k]]
