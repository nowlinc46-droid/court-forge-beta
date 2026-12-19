"""Professional, court-formatted, blank interactive AcroForm PDF library (42 Texas Civil Documents).

18 Foundation Documents + 24 Motions across 5 drawers — every document:
- Standard 8.5 x 11 inch (612 x 792 pt) Letter size, text-searchable (TRCP 21(f) compliant)
- Formal Texas court typography (Times-Roman / Times-Bold), clean Texas caption block
- Real interactive AcroForm text & checkbox widgets ready to fill & save in Adobe Acrobat
- Neutral, formal Texas court language (Tex. Gov't Code § 81.101(c) non-UPL)
- Zero SHA/hash strings or unfilled [MISSING] tokens
"""
from __future__ import annotations

from typing import Any

import fitz  # PyMuPDF

DRAWER_CATEGORIES: list[dict[str, Any]] = [
    {"id": "foundation", "cabinet": 1, "drawer": 1, "label": "Foundation Documents (1–18)"},
    {"id": "pleading_motions", "cabinet": 1, "drawer": 2, "label": "Pleading-Stage Motions (19–25)"},
    {"id": "discovery_motions", "cabinet": 1, "drawer": 3, "label": "Discovery Motions (26–28)"},
    {"id": "dispositive_pretrial", "cabinet": 2, "drawer": 1, "label": "Dispositive & Pretrial Motions (29–34)"},
    {"id": "trial_post_judgment", "cabinet": 2, "drawer": 2, "label": "Trial & Post-Judgment Motions (35–42)"},
]

LIBRARY_42: list[dict[str, Any]] = [
    # ── FOUNDATION DOCUMENTS (1–18) ──
    {
        "num": 1, "id": "tx_01_original_petition", "category": "foundation", "station": "S06",
        "title": "Original Petition", "rule": "TRCP 47, 79 & 502.2", "party": "Plaintiff",
        "heading": "PLAINTIFF'S ORIGINAL PETITION",
        "intro": "TO THE HONORABLE JUDGE OF SAID COURT: Plaintiff, appearing pro se, files this Original Petition and respectfully shows the Court as follows:",
        "sections": [
            ("I. DISCOVERY CONTROL PLAN & MONETARY RELIEF (TRCP 190 & TRCP 47 / TRCP 502.2)", 75),
            ("II. PARTIES, JURISDICTION & VENUE", 85),
            ("III. STATEMENT OF FACTS (Chronological — Provable Facts Only)", 155),
            ("IV. CAUSES OF ACTION & DAMAGES REQUESTED", 120),
            ("V. PRAYER FOR RELIEF", 75),
        ],
        "checkboxes": ["Justice Court (up to $20,000 - TRCP Part V)", "County Court at Law", "District Court", "Jury Trial Demanded"],
        "cos": False, "verification": False, "conference": False,
    },
    {
        "num": 2, "id": "tx_02_civil_case_info_sheet", "category": "foundation", "station": "S08",
        "title": "Civil Case Information Sheet", "rule": "TRCP 78a (Texas Supreme Court Form)", "party": "Plaintiff",
        "heading": "CIVIL CASE INFORMATION SHEET",
        "intro": "Required with an Original Petition in Texas County and District Courts (not required in Justice Court).",
        "sections": [
            ("1. CONTACT INFORMATION FOR PERSON COMPLETING CASE INFORMATION SHEET", 75),
            ("2. NAMES OF ALL PARTIES IN CASE (Plaintiffs & Defendants)", 95),
            ("3. CASE TYPE & SUBCATEGORY (Contract, Debt/Consumer, Tort, Real Property, Other)", 85),
            ("4. DAMAGES / RELIEF SOUGHT & PROCEDURES / REMEDIES REQUESTED", 95),
        ],
        "checkboxes": ["Less than $250,000 (excluding interest/fees)", "$250,000 or less including damages/fees", "Over $250,000 but not more than $1,000,000", "Over $1,000,000", "Non-monetary relief"],
        "cos": False, "verification": False, "conference": False, "no_caption": False,
    },
    {
        "num": 3, "id": "tx_03_request_for_citation", "category": "foundation", "station": "S09",
        "title": "Request for Citation / Service Instructions", "rule": "TRCP 99, 103 & 501.1", "party": "Plaintiff",
        "heading": "REQUEST FOR ISSUANCE OF CITATION AND SERVICE INSTRUCTIONS",
        "intro": "TO THE CLERK OF SAID COURT: Plaintiff respectfully requests issuance of Citation for service upon the following Defendant(s):",
        "sections": [
            ("1. DEFENDANT FULL LEGAL NAME & REGISTERED AGENT (IF BUSINESS ENTITY)", 85),
            ("2. PHYSICAL STREET ADDRESS FOR PERSONAL SERVICE (No P.O. Boxes)", 85),
            ("3. DOCUMENT(S) TO BE SERVED WITH CITATION", 75),
            ("4. SPECIAL SERVICE INSTRUCTIONS / BEST HOURS FOR SERVICE", 85),
        ],
        "checkboxes": ["Serve via County Constable", "Serve via County Sheriff", "Return Citation to Plaintiff for Certified Process Server", "Serve via Clerk Certified Mail (TRCP 106(a)(2))"],
        "cos": False, "verification": False, "conference": False,
    },
    {
        "num": 4, "id": "tx_04_statement_of_inability", "category": "foundation", "station": "S07",
        "title": "Statement of Inability to Afford Court Costs", "rule": "TRCP 145 & TRCP 502.3", "party": "Both",
        "heading": "STATEMENT OF INABILITY TO AFFORD PAYMENT OF COURT COSTS",
        "intro": "Pursuant to Rule 145 of the Texas Rules of Civil Procedure, Declarant states under penalty of perjury that Declarant cannot afford to pay court costs:",
        "sections": [
            ("1. HOUSEHOLD SIZE & DEPENDENTS", 65),
            ("2. MONTHLY NET INCOME & PUBLIC BENEFITS RECEIVED", 95),
            ("3. MONTHLY NECESSARY LIVING EXPENSES (Housing, Food, Utilities, Medical)", 95),
            ("4. NON-EXEMPT ASSETS / BANK BALANCES & EXPLANATION OF INABILITY TO PAY", 95),
        ],
        "checkboxes": ["Receive public benefits (SNAP, Medicaid, SSI, TANF, WIC, Housing)", "Represented by Legal Aid / Pro Bono", "Household income below poverty threshold / cannot pay without skipping necessities"],
        "cos": False, "verification": True, "conference": False,
    },
    {
        "num": 5, "id": "tx_05_original_answer", "category": "foundation", "station": "S06",
        "title": "Original Answer (General Denial, TRCP 93 & 94)", "rule": "TRCP 92, 93, 94 & 185", "party": "Defendant",
        "heading": "DEFENDANT'S ORIGINAL ANSWER",
        "intro": "TO THE HONORABLE JUDGE OF SAID COURT: Defendant, appearing pro se, files this Original Answer to Plaintiff's Original Petition:",
        "sections": [
            ("I. GENERAL DENIAL (TRCP 92 — Denies all allegations and demands strict proof)", 75),
            ("II. VERIFIED / SPECIFIC DENIALS (TRCP 93 / Sworn Account TRCP 185 — Attach Declaration below)", 105),
            ("III. AFFIRMATIVE DEFENSES (TRCP 94 — Limitations, Payment, Standing, Fraud, Estoppel, etc.)", 115),
            ("IV. PRAYER FOR RELIEF", 70),
        ],
        "checkboxes": ["General Denial (TRCP 92)", "Statute of Limitations (TRCP 94)", "Payment / Accord & Satisfaction (TRCP 94)", "Lack of Standing / Assignment (TRCP 93)", "Verified Denial of Sworn Account (TRCP 185)"],
        "cos": True, "verification": True, "conference": False,
    },
    {
        "num": 6, "id": "tx_06_counterclaim_crossclaim", "category": "foundation", "station": "S06",
        "title": "Counterclaim / Cross-Claim", "rule": "TRCP 97", "party": "Defendant",
        "heading": "DEFENDANT'S ORIGINAL COUNTERCLAIM / CROSS-CLAIM",
        "intro": "Pursuant to Rule 97 of the Texas Rules of Civil Procedure, Counter-Plaintiff asserts the following affirmative claim(s):",
        "sections": [
            ("I. PARTIES & NATURE OF COUNTERCLAIM / CROSS-CLAIM", 80),
            ("II. FACTUAL BASIS", 130),
            ("III. CAUSES OF ACTION & DAMAGES SOUGHT", 110),
            ("IV. PRAYER FOR RELIEF", 70),
        ],
        "checkboxes": ["Compulsory Counterclaim (TRCP 97(a))", "Permissive Counterclaim (TRCP 97(b))", "Cross-Claim Against Co-Party (TRCP 97(e))"],
        "cos": True, "verification": False, "conference": False,
    },
    {
        "num": 7, "id": "tx_07_special_appearance", "category": "foundation", "station": "S06",
        "title": "Special Appearance", "rule": "TRCP 120a", "party": "Defendant",
        "heading": "DEFENDANT'S SPECIAL APPEARANCE (TRCP 120a)",
        "intro": "MUST BE FILED BEFORE ANY OTHER PLEADING OR MOTION. Defendant enters this Special Appearance solely to object to personal jurisdiction:",
        "sections": [
            ("I. OBJECTION TO PERSONAL JURISDICTION OVER DEFENDANT IN TEXAS", 110),
            ("II. LACK OF MINIMUM CONTACTS / NON-RESIDENT FACTS", 130),
            ("III. PRAYER FOR DISMISSAL FOR LACK OF PERSONAL JURISDICTION", 75),
        ],
        "checkboxes": ["Entire Proceeding Challenged", "Severable Claim Challenged"],
        "cos": True, "verification": True, "conference": False,
    },
    {
        "num": 8, "id": "tx_08_return_of_service", "category": "foundation", "station": "S09",
        "title": "Affidavit / Return of Service", "rule": "TRCP 107 & TRCP 501.3", "party": "Plaintiff",
        "heading": "RETURN OF SERVICE (TRCP 107)",
        "intro": "To be completed and signed ONLY by the Constable, Sheriff, or Certified Process Server (never by a party to the lawsuit, TRCP 103):",
        "sections": [
            ("1. DATE, TIME & EXACT ADDRESS OF DELIVERY", 80),
            ("2. PERSON SERVED & MANNER OF DELIVERY (Personal, Certified Mail, Substituted Order)", 95),
            ("3. DOCUMENTS DELIVERED WITH CITATION", 75),
            ("4. PROCESS SERVER NAME, JBCC CERTIFICATION NUMBER & EXPIRATION DATE", 85),
        ],
        "checkboxes": ["Personal Delivery (TRCP 106(a)(1))", "Certified Mail Return Receipt Attached (TRCP 106(a)(2))", "Substituted Service per Court Order (TRCP 106(b))"],
        "cos": False, "verification": True, "conference": False,
    },
    {
        "num": 9, "id": "tx_09_cert_last_known_address", "category": "foundation", "station": "S10",
        "title": "Certificate of Last Known Address", "rule": "TRCP 239a", "party": "Plaintiff",
        "heading": "CERTIFICATE OF LAST KNOWN MAILING ADDRESS (TRCP 239a)",
        "intro": "Required for Clerk notice whenever requesting a Default Judgment under Texas Rule of Civil Procedure 239a:",
        "sections": [
            ("1. DEFENDANT FULL LEGAL NAME", 65),
            ("2. DEFENDANT'S LAST KNOWN MAILING ADDRESS (Street, City, State, ZIP)", 95),
            ("3. BASIS / SOURCE OF LAST KNOWN ADDRESS", 85),
        ],
        "checkboxes": [],
        "cos": False, "verification": False, "conference": False,
    },
    {
        "num": 10, "id": "tx_10_military_status_affidavit", "category": "foundation", "station": "S10",
        "title": "Military Status Affidavit", "rule": "SCRA, 50 U.S.C. § 3931", "party": "Plaintiff",
        "heading": "SERVICEMEMBERS CIVIL RELIEF ACT (SCRA) MILITARY STATUS AFFIDAVIT",
        "intro": "Required by federal law (50 U.S.C. § 3931) before entry of any Default Judgment against an individual Defendant:",
        "sections": [
            ("1. DEFENDANT FULL NAME & VERIFICATION DETAILS (DMDC Status Report Attached)", 95),
            ("2. FACTS SUPPORTING MILITARY STATUS DETERMINATION", 110),
        ],
        "checkboxes": ["Defendant is NOT in military service (DMDC report attached)", "Defendant IS in military service", "Unable to determine military status after diligent search"],
        "cos": False, "verification": True, "conference": False,
    },
    {
        "num": 11, "id": "tx_11_verification", "category": "foundation", "station": "S06",
        "title": "Verification (Where Required)", "rule": "TRCP 93, 185 & CPRC § 132.001", "party": "Both",
        "heading": "VERIFICATION",
        "intro": "Attach to any pleading or motion requiring sworn verification (such as TRCP 93 verified denials, TRCP 185 sworn accounts, or TRCP 251 continuances):",
        "sections": [
            ("1. TITLE OF PLEADING / MOTION BEING VERIFIED", 75),
            ("2. STATEMENT OF PERSONAL KNOWLEDGE & TRUTH OF FACTS", 120),
        ],
        "checkboxes": ["Executed by Unsworn Declaration (CPRC § 132.001)", "Executed before Notary Public"],
        "cos": False, "verification": True, "conference": False,
    },
    {
        "num": 12, "id": "tx_12_unsworn_declaration", "category": "foundation", "station": "S04",
        "title": "Affidavit / Unsworn Declaration", "rule": "Tex. Civ. Prac. & Rem. Code § 132.001", "party": "Both",
        "heading": "UNSWORN DECLARATION UNDER PENALTY OF PERJURY (CPRC § 132.001)",
        "intro": "Under Tex. Civ. Prac. & Rem. Code § 132.001, an unsworn declaration may be used in place of a notarized affidavit in most Texas civil filings:",
        "sections": [
            ("1. DECLARANT'S PERSONAL KNOWLEDGE & STATEMENT OF FACTS", 190),
            ("2. EXHIBITS AUTHENTICATED / ATTACHED (e.g., EX-01, EX-02)", 95),
        ],
        "checkboxes": [],
        "cos": False, "verification": True, "conference": False,
    },
    {
        "num": 13, "id": "tx_13_certificate_of_service", "category": "foundation", "station": "S09",
        "title": "Certificate of Service", "rule": "TRCP 21a", "party": "Both",
        "heading": "CERTIFICATE OF SERVICE (TRCP 21a)",
        "intro": "Certifies that a true and correct copy of a filed document was delivered to all other parties or their counsel of record:",
        "sections": [
            ("1. EXACT TITLE OF DOCUMENT SERVED & DATE OF SERVICE", 80),
            ("2. RECIPIENT NAME(S), ADDRESS(ES) & EMAIL(S) SERVED", 110),
        ],
        "checkboxes": ["eFileTexas Electronic Service", "Certified Mail, Return Receipt Requested", "Email Service", "Commercial Delivery / Hand Delivery"],
        "cos": False, "verification": False, "conference": False,
    },
    {
        "num": 14, "id": "tx_14_certificate_of_conference", "category": "foundation", "station": "S11",
        "title": "Certificate of Conference", "rule": "TRCP 191.2 & Local Rules", "party": "Both",
        "heading": "CERTIFICATE OF CONFERENCE (TRCP 191.2)",
        "intro": "Certifies that the filing party made a reasonable effort to resolve the motion with the opposing party before asking the Court to intervene:",
        "sections": [
            ("1. TITLE OF MOTION & DATE(S) OF ATTEMPTED CONFERENCE", 85),
            ("2. SUMMARY OF CONFERENCE / OPPOSING PARTY'S POSITION", 120),
        ],
        "checkboxes": ["Opposed", "Unopposed", "No response received after reasonable attempts"],
        "cos": False, "verification": False, "conference": False,
    },
    {
        "num": 15, "id": "tx_15_notice_of_hearing", "category": "foundation", "station": "S12",
        "title": "Notice of Hearing", "rule": "TRCP 21(b) (3-Day Minimum Notice)", "party": "Both",
        "heading": "NOTICE OF HEARING",
        "intro": "PLEASE TAKE NOTICE that the following motion has been set for hearing before the Court:",
        "sections": [
            ("1. EXACT TITLE OF MOTION SET FOR HEARING", 75),
            ("2. HEARING DATE, TIME, COURTROOM / ZOOM LINK & ESTIMATED DURATION", 105),
        ],
        "checkboxes": ["In-Person Hearing", "Remote / Zoom Hearing (TRCP 21d)", "Submission Docket (No Oral Argument)"],
        "cos": True, "verification": False, "conference": False,
    },
    {
        "num": 16, "id": "tx_16_proposed_order", "category": "foundation", "station": "S06",
        "title": "Proposed Order", "rule": "Texas Local Rules (Companion to Motions)", "party": "Both",
        "heading": "ORDER",
        "intro": "On this day, the Court considered the motion described below, the response (if any), and the evidence on file, and is of the opinion that the motion should be ruled upon as follows:",
        "sections": [
            ("1. EXACT TITLE OF MOTION CONSIDERED", 70),
            ("2. SPECIFIC RELIEF ORDERED BY THE COURT", 145),
        ],
        "checkboxes": ["GRANTED", "GRANTED IN PART", "DENIED"],
        "cos": False, "verification": False, "conference": False, "judge_sig": True,
    },
    {
        "num": 17, "id": "tx_17_proposed_judgment", "category": "foundation", "station": "S15",
        "title": "Proposed Final Judgment", "rule": "TRCP 301 & TRCP 505.1", "party": "Both",
        "heading": "FINAL JUDGMENT",
        "intro": "On this day came on to be heard the above-styled and numbered cause. The Court, having considered the pleadings, evidence, and arguments, enters this Final Judgment:",
        "sections": [
            ("1. PREVAILING PARTY & PRINCIPAL DAMAGES AWARDED (OR TAKE-NOTHING RULING)", 110),
            ("2. COURT COSTS, PRE-/POST-JUDGMENT INTEREST RATE & OTHER RELIEF", 110),
            ("3. FINALITY LANGUAGE (Disposes of all parties and claims and is appealable)", 70),
        ],
        "checkboxes": ["Judgment for Plaintiff", "Take-Nothing Judgment for Defendant", "Agreed Judgment", "Default Judgment"],
        "cos": False, "verification": False, "conference": False, "judge_sig": True,
    },
    {
        "num": 43, "id": "tx_17_exhibit_witness_list", "category": "trial_post_judgment", "station": "S14",
        "title": "Trial Exhibit & Witness List", "rule": "TRCP 194.4 (Pretrial Disclosures)", "party": "Both",
        "heading": "PRETRIAL EXHIBIT AND WITNESS LIST (TRCP 194.4)",
        "intro": "Pursuant to TRCP 194.4 and the Court's pretrial scheduling order, Party submits the following list of witnesses and exhibits expected to be offered at trial:",
        "sections": [
            ("I. TRIAL WITNESSES (Name, Address, Phone & Subject of Testimony)", 125),
            ("II. TRIAL EXHIBITS (Exhibit Code EX-01..., Description & Authentication Basis)", 155),
        ],
        "checkboxes": ["Plaintiff's List", "Defendant's List", "Bench Trial", "Jury Trial"],
        "cos": True, "verification": False, "conference": False,
    },
    {
        "num": 18, "id": "tx_18_abstract_of_judgment", "category": "foundation", "station": "S15",
        "title": "Abstract of Judgment (Request)", "rule": "Tex. Prop. Code § 52.001–52.003", "party": "Both",
        "heading": "REQUEST FOR ISSUANCE OF ABSTRACT OF JUDGMENT",
        "intro": "TO THE CLERK OF SAID COURT: Judgment Creditor requests issuance of an Abstract of Judgment pursuant to Tex. Prop. Code § 52.003:",
        "sections": [
            ("1. JUDGMENT DEBTOR NAME, LAST KNOWN ADDRESS & LAST 3 DIGITS OF DL / SSN (IF KNOWN)", 95),
            ("2. DATE OF JUDGMENT, PRINCIPAL AMOUNT, INTEREST RATE & CREDITS PAID", 105),
            ("3. COUNTY(IES) WHERE ABSTRACT WILL BE RECORDED", 75),
        ],
        "checkboxes": [],
        "cos": False, "verification": False, "conference": False,
    },

    # ── PLEADING-STAGE MOTIONS (19–25) ──
    {
        "num": 19, "id": "tx_19_special_exceptions", "category": "pleading_motions", "station": "S06",
        "title": "Special Exceptions", "rule": "TRCP 90 & TRCP 91", "party": "Both",
        "heading": "SPECIAL EXCEPTIONS (TRCP 91)",
        "intro": "Movant specially excepts to the opposing party's pleading for failing to give fair notice of the claims or defenses asserted:",
        "sections": [
            ("I. SPECIFIC PARAGRAPH(S) EXCEPTED TO & DEFECT / OMISSION IDENTIFIED", 130),
            ("II. RELIEF REQUESTED (Order to Replead Within Specified Days or Strike)", 95),
        ],
        "checkboxes": [], "cos": True, "verification": False, "conference": True,
    },
    {
        "num": 20, "id": "tx_20_rule_91a_dismiss", "category": "pleading_motions", "station": "S06",
        "title": "Motion to Dismiss Baseless Claims", "rule": "TRCP 91a (Within 60 Days of First Pleading)", "party": "Defendant",
        "heading": "RULE 91a MOTION TO DISMISS BASELESS CAUSE OF ACTION",
        "intro": "Pursuant to TRCP 91a (County/District Court only), Movant moves to dismiss the following cause(s) of action having no basis in law or fact:",
        "sections": [
            ("I. SPECIFIC CAUSE(S) OF ACTION CHALLENGED", 90),
            ("II. REASONS EACH CAUSE OF ACTION HAS NO BASIS IN LAW OR FACT", 145),
        ],
        "checkboxes": ["No basis in law", "No basis in fact"], "cos": True, "verification": False, "conference": False,
    },
    {
        "num": 21, "id": "tx_21_plea_to_jurisdiction", "category": "pleading_motions", "station": "S06",
        "title": "Plea to the Jurisdiction", "rule": "TRCP 85 & Subject-Matter Jurisdiction", "party": "Defendant",
        "heading": "DEFENDANT'S PLEA TO THE JURISDICTION",
        "intro": "Defendant challenges the Court's subject-matter jurisdiction to hear the claims asserted in this cause:",
        "sections": [
            ("I. JURISDICTIONAL DEFECT (Amount in Controversy, Standing, Immunity, or Statutory Bar)", 130),
            ("II. SUPPORTING FACTS & EXHIBITS", 105),
        ],
        "checkboxes": ["Exceeds Justice Court $20,000 cap", "Lack of standing / ripeness", "Governmental immunity / statutory bar"], "cos": True, "verification": False, "conference": False,
    },
    {
        "num": 22, "id": "tx_22_transfer_venue", "category": "pleading_motions", "station": "S06",
        "title": "Motion to Transfer Venue", "rule": "TRCP 86–87 & TRCP 502.4", "party": "Defendant",
        "heading": "MOTION TO TRANSFER VENUE (TRCP 86)",
        "intro": "MUST BE FILED PRIOR TO OR CONCURRENTLY WITH ORIGINAL ANSWER. Defendant objects to venue in this county/precinct:",
        "sections": [
            ("I. SPECIFIC DENIAL OF PLAINTIFF'S VENUE FACTS", 110),
            ("II. PROPER TEXAS COUNTY / PRECINCT & MANDATORY OR PERMISSIVE VENUE BASIS", 120),
        ],
        "checkboxes": ["Mandatory Venue", "Permissive Venue (Defendant's residence / where events occurred)"], "cos": True, "verification": False, "conference": True,
    },
    {
        "num": 23, "id": "tx_23_substituted_service", "category": "pleading_motions", "station": "S09",
        "title": "Motion for Substituted Service", "rule": "TRCP 106(b) & TRCP 501.2(e)", "party": "Plaintiff",
        "heading": "MOTION FOR SUBSTITUTED SERVICE (TRCP 106(b))",
        "intro": "Plaintiff requests Court authorization for substituted service after diligent personal service attempts failed (attach server's sworn statement):",
        "sections": [
            ("I. SUMMARY OF PRIOR SERVICE ATTEMPTS (Dates, Times & Address Verified)", 115),
            ("II. REQUESTED ALTERNATIVE SERVICE METHOD REASONABLY EFFECTIVE TO GIVE NOTICE", 110),
        ],
        "checkboxes": ["Leave with anyone over 16 at residence/business", "Affix securely to front door", "Electronic service (email / social media)"], "cos": False, "verification": True, "conference": False,
    },
    {
        "num": 24, "id": "tx_24_default_judgment", "category": "pleading_motions", "station": "S10",
        "title": "Motion for Default Judgment", "rule": "TRCP 239–243 & TRCP 503.1", "party": "Plaintiff",
        "heading": "PLAINTIFF'S MOTION FOR DEFAULT JUDGMENT",
        "intro": "Defendant was duly served with Citation, the Return of Service is on file, and Defendant failed to file an Answer by the statutory deadline:",
        "sections": [
            ("I. PROOF OF SERVICE, RETURN DATE & EXPIRATION OF ANSWER DEADLINE", 105),
            ("II. PROOF OF DAMAGES (Liquidated Written Instrument — TRCP 241, or Hearing — TRCP 243)", 120),
        ],
        "checkboxes": ["Return of Service on file", "SCRA Military Affidavit attached", "TRCP 239a Last Known Address attached", "Liquidated Damages", "Unliquidated (Hearing Requested)"], "cos": False, "verification": True, "conference": False,
    },
    {
        "num": 25, "id": "tx_25_set_aside_craddock", "category": "pleading_motions", "station": "S10",
        "title": "Motion to Set Aside Default (Craddock)", "rule": "TRCP 329b & Craddock v. Sunshine Bus Lines", "party": "Defendant",
        "heading": "DEFENDANT'S MOTION TO SET ASIDE DEFAULT JUDGMENT AND FOR NEW TRIAL",
        "intro": "Defendant moves to set aside the Default Judgment and grant a new trial under the three-part Texas Craddock standard:",
        "sections": [
            ("I. FAILURE TO ANSWER WAS ACCIDENT OR MISTAKE (Not Intentional / Conscious Indifference)", 95),
            ("II. MERITORIOUS DEFENSE SUPPORTED BY FACTS / EXHIBITS", 105),
            ("III. NO UNDUE DELAY OR INJURY TO PLAINTIFF", 75),
        ],
        "checkboxes": ["Filed within 30 days (County/District TRCP 329b)", "Filed within 14 days (Justice Court TRCP 505.3)"], "cos": True, "verification": True, "conference": True,
    },

    # ── DISCOVERY MOTIONS (26–28) ──
    {
        "num": 26, "id": "tx_26_motion_to_compel", "category": "discovery_motions", "station": "S11",
        "title": "Motion to Compel Discovery", "rule": "TRCP 215.1", "party": "Both",
        "heading": "MOTION TO COMPEL DISCOVERY RESPONSES (TRCP 215.1)",
        "intro": "Movant served timely discovery requests and conferred under TRCP 191.2, but the opposing party failed to respond or asserted improper objections:",
        "sections": [
            ("I. DISCOVERY REQUESTS SERVED, DUE DATE & DEFICIENT / MISSING RESPONSES", 120),
            ("II. SPECIFIC ORDER REQUESTED FROM THE COURT", 100),
        ],
        "checkboxes": ["Initial Disclosures (TRCP 194)", "Production (TRCP 196)", "Interrogatories (TRCP 197)", "Admissions (TRCP 198)"], "cos": True, "verification": False, "conference": True,
    },
    {
        "num": 27, "id": "tx_27_protective_order", "category": "discovery_motions", "station": "S11",
        "title": "Motion for Protective Order", "rule": "TRCP 192.6", "party": "Both",
        "heading": "MOTION FOR PROTECTIVE ORDER (TRCP 192.6)",
        "intro": "Movant requests protection from discovery that is unduly burdensome, harassing, overbroad, or seeks privileged/confidential information:",
        "sections": [
            ("I. SPECIFIC DISCOVERY REQUESTS AT ISSUE", 100),
            ("II. FACTS SHOWING UNDUE BURDEN, HARASSMENT, OR PRIVILEGE", 125),
        ],
        "checkboxes": ["Undue burden / expense", "Harassment / invasion of privacy", "Confidential / trade secret information"], "cos": True, "verification": False, "conference": True,
    },
    {
        "num": 28, "id": "tx_28_motion_for_sanctions", "category": "discovery_motions", "station": "S11",
        "title": "Motion for Sanctions", "rule": "TRCP 215 / TRCP 13 / CPRC Ch. 10", "party": "Both",
        "heading": "MOTION FOR SANCTIONS",
        "intro": "Movant requests appropriate Court sanctions for discovery abuse or groundless/bad-faith filings:",
        "sections": [
            ("I. SPECIFIC CONDUCT OR COURT ORDER VIOLATED", 120),
            ("II. PROPORTIONATE SANCTION REQUESTED", 105),
        ],
        "checkboxes": ["Discovery abuse (TRCP 215)", "Groundless / bad-faith pleading (TRCP 13 / CPRC Ch. 10)"], "cos": True, "verification": False, "conference": True,
    },

    # ── DISPOSITIVE & PRETRIAL MOTIONS (29–34) ──
    {
        "num": 29, "id": "tx_29_traditional_msj", "category": "dispositive_pretrial", "station": "S12",
        "title": "Traditional Motion for Summary Judgment", "rule": "TRCP 166a(c) (21 Days Notice)", "party": "Both",
        "heading": "TRADITIONAL MOTION FOR SUMMARY JUDGMENT (TRCP 166a(c))",
        "intro": "Movant shows that there is no genuine issue as to any material fact and Movant is entitled to judgment as a matter of law:",
        "sections": [
            ("I. SUMMARY JUDGMENT EVIDENCE ATTACHED (Exhibits, Affidavits, Admissions)", 100),
            ("II. UNDISPUTED MATERIAL FACTS & LEGAL GROUNDS", 145),
        ],
        "checkboxes": ["Full Summary Judgment", "Partial Summary Judgment"], "cos": True, "verification": False, "conference": False,
    },
    {
        "num": 30, "id": "tx_30_no_evidence_msj", "category": "dispositive_pretrial", "station": "S12",
        "title": "No-Evidence Motion for Summary Judgment", "rule": "TRCP 166a(i) (After Adequate Discovery)", "party": "Both",
        "heading": "NO-EVIDENCE MOTION FOR SUMMARY JUDGMENT (TRCP 166a(i))",
        "intro": "After an adequate time for discovery, Movant states that the opposing party has no evidence of one or more essential elements of their claim or defense:",
        "sections": [
            ("I. ADEQUATE TIME FOR DISCOVERY HAS PASSED", 80),
            ("II. SPECIFIC ESSENTIAL ELEMENT(S) FOR WHICH THERE IS NO EVIDENCE", 155),
        ],
        "checkboxes": [], "cos": True, "verification": False, "conference": False,
    },
    {
        "num": 31, "id": "tx_31_jp_summary_disposition", "category": "dispositive_pretrial", "station": "S12",
        "title": "Justice Court Motion for Summary Disposition", "rule": "TRCP 503.2 (14 Days Notice in JP)", "party": "Both",
        "heading": "MOTION FOR SUMMARY DISPOSITION (JUSTICE COURT — TRCP 503.2)",
        "intro": "Pursuant to TRCP 503.2, Movant requests summary disposition because there are no genuinely disputed facts that would prevent a judgment:",
        "sections": [
            ("I. SPECIFIC CLAIMS / DEFENSES & UNDISPUTED FACTS", 125),
            ("II. ATTACHED SUPPORTING DOCUMENTS / SWORN STATEMENTS", 105),
        ],
        "checkboxes": [], "cos": True, "verification": False, "conference": False,
    },
    {
        "num": 32, "id": "tx_32_motion_in_limine", "category": "dispositive_pretrial", "station": "S13",
        "title": "Motion in Limine", "rule": "TRE 103, 403 & 408", "party": "Both",
        "heading": "MOTION IN LIMINE",
        "intro": "Movant requests an order instructing the opposing party and witnesses not to mention the following prejudicial or inadmissible topics before the jury without first approaching the bench:",
        "sections": [
            ("I. SPECIFIC TOPICS TO EXCLUDE BEFORE BENCH RULING (e.g., Settlement Offers — TRE 408, Insurance — TRE 411)", 175),
        ],
        "checkboxes": ["Settlement offers / negotiations (TRE 408)", "Liability insurance (TRE 411)", "Undisclosed witnesses or exhibits (TRCP 193.6)"], "cos": True, "verification": False, "conference": True,
    },
    {
        "num": 33, "id": "tx_33_exclude_expert", "category": "dispositive_pretrial", "station": "S13",
        "title": "Motion to Strike / Exclude Expert", "rule": "Tex. R. Evid. 702 (Robinson / Daubert)", "party": "Both",
        "heading": "MOTION TO STRIKE OR EXCLUDE EXPERT TESTIMONY (TRE 702)",
        "intro": "Movant moves to exclude the opposing party's proffered expert testimony as unqualified, unreliable, irrelevant, or untimely disclosed:",
        "sections": [
            ("I. EXPERT IDENTIFIED & CHALLENGED OPINIONS", 100),
            ("II. REASONS TESTIMONY FAILS TRE 702 / UNTIMELY DISCLOSURE (TRCP 193.6)", 135),
        ],
        "checkboxes": ["Lack of qualification", "Unreliable methodology", "Untimely disclosure (TRCP 193.6)"], "cos": True, "verification": False, "conference": True,
    },
    {
        "num": 34, "id": "tx_34_continuance", "category": "dispositive_pretrial", "station": "S13",
        "title": "Motion for Continuance", "rule": "TRCP 251–254 & TRCP 503.3(b)", "party": "Both",
        "heading": "VERIFIED MOTION FOR CONTINUANCE (TRCP 251)",
        "intro": "Movant requests a continuance of the scheduled hearing or trial for good cause and not for delay only (verification required under TRCP 251):",
        "sections": [
            ("I. CURRENT HEARING / TRIAL DATE & REQUESTED RESET WINDOW", 85),
            ("II. SPECIFIC GOOD CAUSE (Missing Witness, Medical Emergency, Pending Discovery)", 135),
        ],
        "checkboxes": ["Agreed Continuance", "Opposed Continuance", "First Request for Continuance"], "cos": True, "verification": True, "conference": True,
    },

    # ── TRIAL & POST-JUDGMENT MOTIONS (35–42) ──
    {
        "num": 35, "id": "tx_35_directed_verdict_jnov", "category": "trial_post_judgment", "station": "S14",
        "title": "Motion for Directed Verdict / JNOV", "rule": "TRCP 268 & TRCP 301", "party": "Both",
        "heading": "MOTION FOR DIRECTED VERDICT / JUDGMENT NOTWITHSTANDING THE VERDICT (JNOV)",
        "intro": "Movant requests judgment as a matter of law because no legally sufficient evidence supports an essential element of the opposing party's claim or defense:",
        "sections": [
            ("I. SPECIFIC ELEMENT(S) LACKING LEGALLY SUFFICIENT EVIDENCE", 130),
            ("II. RELIEF REQUESTED UNDER TRCP 268 / TRCP 301", 95),
        ],
        "checkboxes": ["Motion for Directed Verdict (TRCP 268 — at Trial)", "Motion for JNOV (TRCP 301 — Post-Verdict)"], "cos": True, "verification": False, "conference": False,
    },
    {
        "num": 36, "id": "tx_36_new_trial", "category": "trial_post_judgment", "station": "S15",
        "title": "Motion for New Trial", "rule": "TRCP 320–329b & TRCP 505.3", "party": "Both",
        "heading": "MOTION FOR NEW TRIAL",
        "intro": "Movant timely requests that the Court set aside the Final Judgment and grant a new trial in the interest of justice:",
        "sections": [
            ("I. DATE FINAL JUDGMENT SIGNED & TIMELINESS (14 Days JP / 30 Days County-District)", 80),
            ("II. GROUNDS FOR NEW TRIAL (Legal/Factual Insufficiency, Newly Discovered Evidence, Error)", 145),
        ],
        "checkboxes": ["Justice Court (14 days — TRCP 505.3)", "County / District Court (30 days — TRCP 329b)"], "cos": True, "verification": True, "conference": False,
    },
    {
        "num": 37, "id": "tx_37_findings_of_fact", "category": "trial_post_judgment", "station": "S15",
        "title": "Request for Findings of Fact & Conclusions of Law", "rule": "TRCP 296–299 (Within 20 Days of Bench Judgment)", "party": "Both",
        "heading": "REQUEST FOR FINDINGS OF FACT AND CONCLUSIONS OF LAW (TRCP 296)",
        "intro": "Following a bench trial in County or District Court, Movant timely requests written Findings of Fact and Conclusions of Law within 20 days after judgment:",
        "sections": [
            ("1. DATE OF BENCH TRIAL & DATE FINAL JUDGMENT SIGNED", 95),
            ("2. ISSUES / CLAIMS ON WHICH FINDINGS ARE REQUESTED", 120),
        ],
        "checkboxes": [], "cos": True, "verification": False, "conference": False,
    },
    {
        "num": 38, "id": "tx_38_modify_judgment", "category": "trial_post_judgment", "station": "S15",
        "title": "Motion to Modify, Correct, or Reform Judgment", "rule": "TRCP 329b(g) (Within 30 Days)", "party": "Both",
        "heading": "MOTION TO MODIFY, CORRECT, OR REFORM JUDGMENT (TRCP 329b)",
        "intro": "Movant requests modification or correction of the Final Judgment signed in this cause:",
        "sections": [
            ("I. SPECIFIC ERROR / OMISSION IN JUDGMENT (Calculation, Clerical Error, Interest, Costs)", 125),
            ("II. EXACT MODIFIED LANGUAGE REQUESTED", 105),
        ],
        "checkboxes": [], "cos": True, "verification": False, "conference": False,
    },
    {
        "num": 39, "id": "tx_39_set_aside_jp_default", "category": "trial_post_judgment", "station": "S10",
        "title": "Motion to Set Aside JP Default Judgment", "rule": "TRCP 505.3(b) (Within 14 Days in Justice Court)", "party": "Defendant",
        "heading": "MOTION TO SET ASIDE DEFAULT JUDGMENT (JUSTICE COURT — TRCP 505.3)",
        "intro": "Pursuant to TRCP 505.3(b), Defendant moves within 14 days after the Justice Court Default Judgment was signed to set it aside for good cause:",
        "sections": [
            ("I. DATE DEFAULT JUDGMENT SIGNED & GOOD CAUSE FOR MISSING DEADLINE / HEARING", 115),
            ("II. MERITORIOUS DEFENSE TO PLAINTIFF'S CLAIM", 115),
        ],
        "checkboxes": [], "cos": True, "verification": True, "conference": True,
    },
    {
        "num": 40, "id": "tx_40_jp_appeal_bond", "category": "trial_post_judgment", "station": "S15",
        "title": "JP Appeal Bond / Statement of Inability (Trial De Novo)", "rule": "TRCP 506.1–506.3 (21 Days Non-Eviction JP; Evictions Use TRCP 510)", "party": "Both",
        "heading": "NOTICE OF APPEAL & APPEAL BOND / STATEMENT OF INABILITY (TRCP 506.1)",
        "intro": "Appellant gives notice of appeal from the Justice Court Final Judgment (non-eviction civil) to the County Court at Law for a Trial De Novo (for evictions, use tx_evict_04 under TRCP 510):",
        "sections": [
            ("1. DATE OF JUSTICE COURT JUDGMENT & AMOUNT OF JUDGMENT", 85),
            ("2. METHOD OF PERFECTING APPEAL (Bond, Cash Deposit, or TRCP 145 Statement of Inability)", 110),
        ],
        "checkboxes": ["Appeal Bond Posted", "Cash Deposit in Lieu of Bond", "Statement of Inability to Afford Costs (TRCP 145 / 506.1(d))"], "cos": True, "verification": False, "conference": False,
    },
    {
        "num": 41, "id": "tx_41_turnover_enforcement", "category": "trial_post_judgment", "station": "S15",
        "title": "Application for Turnover Order / Post-Judgment Enforcement", "rule": "Tex. Civ. Prac. & Rem. Code § 31.002", "party": "Both",
        "heading": "APPLICATION FOR TURNOVER ORDER (CPRC § 31.002)",
        "intro": "Judgment Creditor applies for Court assistance under Tex. Civ. Prac. & Rem. Code § 31.002 to reach non-exempt property that cannot readily be attached by ordinary execution:",
        "sections": [
            ("I. UNSATISFIED FINAL JUDGMENT DETAILS (Date, Principal, Credits, Balance Due)", 100),
            ("II. DESCRIPTION OF NON-EXEMPT PROPERTY & REQUESTED TURNOVER RELIEF", 130),
        ],
        "checkboxes": [], "cos": True, "verification": False, "conference": True,
    },
    {
        "num": 42, "id": "tx_42_writ_execution_garnishment", "category": "trial_post_judgment", "station": "S15",
        "title": "Request for Writ of Execution / Garnishment", "rule": "TRCP 621, 627 & TRCP 657–658", "party": "Both",
        "heading": "REQUEST FOR ISSUANCE OF WRIT OF EXECUTION / POST-JUDGMENT GARNISHMENT",
        "intro": "TO THE CLERK OF SAID COURT: More than 30 days have elapsed since the Final Judgment was signed (TRCP 627), and Judgment Creditor requests enforcement writ:",
        "sections": [
            ("1. JUDGMENT DEBTOR NAME, ADDRESS & UNPAID JUDGMENT BALANCE", 95),
            ("2. WRIT REQUESTED & KNOWN NON-EXEMPT PROPERTY / GARNISHEE BANK DETAILS", 125),
        ],
        "checkboxes": ["Writ of Execution (TRCP 621 — Constable/Sheriff Levy)", "Application for Post-Judgment Writ of Garnishment (TRCP 658 — Sworn Affidavit Below)"], "cos": False, "verification": True, "conference": False,
    },
]


def get_library_42_spec(doc_id: str) -> dict[str, Any] | None:
    return next((d for d in LIBRARY_42 if d["id"] == doc_id), None)


JP_ONLY_IDS = {"tx_31_jp_summary_disposition", "tx_39_set_aside_jp_default", "tx_40_jp_appeal_bond"}
CD_ONLY_IDS = {"tx_02_civil_case_info_sheet", "tx_20_rule_91a_dismiss", "tx_37_findings_of_fact"}


def tiers_for(doc_id: str) -> list[str]:
    if doc_id in JP_ONLY_IDS:
        return ["jp"]
    if doc_id in CD_ONLY_IDS:
        return ["county", "district"]
    return ["jp", "county", "district"]


FAMILY_TX_LIBRARY: list[dict[str, Any]] = [
    {
        "num": 1, "id": "tx_fam_01_original_petition_divorce", "track": "family", "category": "foundation", "station": "S06",
        "title": "Original Petition for Divorce", "rule": "Tex. Fam. Code §§ 6.301, 6.402", "party": "Petitioner",
        "heading": "ORIGINAL PETITION FOR DIVORCE",
        "intro": "Petitioner files this Original Petition for Divorce under Texas Family Code Title 1. Minor children MUST be identified by initials only (TRCP 21c):",
        "sections": [
            ("1. RESIDENCY & JURISDICTION (6 Months TX / 90 Days County — § 6.301)", 75),
            ("2. MARRIAGE, SEPARATION & GROUNDS (Insupportability § 6.001)", 85),
            ("3. MINOR CHILDREN (INITIALS ONLY, e.g. A.B. — TRCP 21c) & UCCJEA", 85),
            ("4. PROPERTY, DEBTS & REQUESTED RELIEF (Subject to 60-Day Wait § 6.702)", 85),
        ],
        "checkboxes": ["No Minor Children", "Minor Children Involved (Initials Only)", "County Standing Orders Attached", "Protective Order / Family Violence Flag (§ 6.702(c))"],
        "cos": False, "verification": False, "conference": False,
    },
    {
        "num": 2, "id": "tx_fam_02_original_petition_sapcr", "track": "family", "category": "foundation", "station": "S06",
        "title": "Original Petition in SAPCR (Custody / Support)", "rule": "Tex. Fam. Code §§ 102.008, 152.201", "party": "Petitioner",
        "heading": "ORIGINAL PETITION IN SUIT AFFECTING THE PARENT-CHILD RELATIONSHIP",
        "intro": "Petitioner brings this Suit Affecting the Parent-Child Relationship (SAPCR) under Texas Family Code Title 5. Minor children MUST be identified by initials only (TRCP 21c):",
        "sections": [
            ("1. STANDING, VENUE & UCCJEA HOME STATE (6 Months in TX — § 152.201)", 80),
            ("2. MINOR CHILDREN (INITIALS ONLY, e.g. A.B. — TRCP 21c)", 80),
            ("3. CONSERVATORSHIP & POSSESSION SCHEDULE REQUESTED", 85),
            ("4. CHILD SUPPORT & MEDICAL/DENTAL SUPPORT (Tex. Fam. Code Ch. 154)", 85),
        ],
        "checkboxes": ["Joint Managing Conservatorship", "Sole Managing Conservatorship", "Standard Possession Order (SPO)", "County Standing Orders Attached"],
        "cos": False, "verification": False, "conference": False,
    },
    {
        "num": 3, "id": "tx_fam_03_waiver_of_service", "track": "family", "category": "foundation", "station": "S09",
        "title": "Waiver of Service Only (Post-Filing § 6.4035)", "rule": "Tex. Fam. Code § 6.4035", "party": "Respondent",
        "heading": "RESPONDENT'S WAIVER OF SERVICE ONLY (TEX. FAM. CODE § 6.4035)",
        "intro": "STATUTORY WARNING: Under Tex. Fam. Code § 6.4035, this Waiver MUST be signed AFTER the Original Petition is filed and after Respondent receives a file-stamped copy. Signing earlier makes the Waiver legally void.",
        "sections": [
            ("1. ACKNOWLEDGMENT OF RECEIPT OF FILED ORIGINAL PETITION (Date Received)", 80),
            ("2. WAIVER OF ISSUANCE & SERVICE OF CITATION (Notice of Hearings Retained)", 85),
        ],
        "checkboxes": ["I received a file-stamped copy of the Original Petition BEFORE signing", "I request notice of all hearings and proposed orders"],
        "cos": False, "verification": True, "conference": False,
    },
    {
        "num": 4, "id": "tx_fam_04_respondents_original_answer_family", "track": "family", "category": "foundation", "station": "S10",
        "title": "Respondent's Original Answer (Family)", "rule": "TRCP 92; TRCP 194.2(c)", "party": "Respondent",
        "heading": "RESPONDENT'S ORIGINAL ANSWER — FAMILY",
        "intro": "Respondent enters a general denial under TRCP 92 and requests notice of all hearings. Filing this Answer triggers Mandatory Family Financial Disclosures within 30 days (TRCP 194.2(c)):",
        "sections": [
            ("1. GENERAL DENIAL & APPEARANCE (TRCP 92)", 80),
            ("2. INFORMATION ABOUT RESPONDENT & REQUEST FOR NOTICE", 85),
            ("3. OBJECTIONS OR COUNTER-RELIEF NOTES (Optional)", 85),
        ],
        "checkboxes": ["General Denial Entered", "Request Notice of All Hearings & Trial Settings", "30-Day TRCP 194.2(c) Disclosures Calendared"],
        "cos": True, "verification": False, "conference": False,
    },
    {
        "num": 5, "id": "tx_fam_05_financial_info_statement", "track": "family", "category": "discovery", "station": "S11",
        "title": "Financial Information Statement (TRCP 194.2(c))", "rule": "TRCP 194.2(c); Tex. Fam. Code § 154.062", "party": "Both",
        "heading": "FINANCIAL INFORMATION STATEMENT & DISCLOSURE WORKSHEET",
        "intro": "Use this clerical worksheet to organize income, monthly expenses, health insurance, and community assets/debts required within 30 days of the first Answer under TRCP 194.2(c) (redact SSNs/account numbers per TRCP 21c):",
        "sections": [
            ("1. GROSS & NET MONTHLY RESOURCES (Pay Stubs / Tax Returns — § 154.062)", 85),
            ("2. MONTHLY LIVING EXPENSES & CHILD HEALTH/DENTAL INSURANCE", 85),
            ("3. COMMUNITY & SEPARATE ASSETS / DEBTS SUMMARY", 85),
        ],
        "checkboxes": ["2 Years Tax Returns Attached (Redacted)", "Recent Pay Stubs Attached", "Health Insurance Cost Verified"],
        "cos": True, "verification": False, "conference": False,
    },
    {
        "num": 6, "id": "tx_fam_06_final_decree_proveup_checklist", "track": "family", "category": "trial_post_judgment", "station": "S15",
        "title": "Agreed Final Decree / Prove-Up Worksheet", "rule": "Tex. Fam. Code §§ 6.702, 154.125", "party": "Both",
        "heading": "AGREED FINAL DECREE & PROVE-UP SCRIPT WORKSHEET",
        "intro": "For uncontested/agreed finalization (Day 61+ after Petition filing for Divorce under § 6.702). Confirm BVS Form VS-165 is completed before the final hearing:",
        "sections": [
            ("1. PROVE-UP TESTIMONY POINTS (Residency, Marriage, 60-Day Wait, Best Interest)", 85),
            ("2. AGREED CONSERVATORSHIP, POSSESSION & SUPPORT TERMS", 85),
            ("3. AGREED PROPERTY & DEBT DIVISION SUMMARY", 85),
        ],
        "checkboxes": ["60-Day Divorce Wait Satisfied (§ 6.702)", "BVS Form VS-165 Ready for Clerk", "Both Parties Signed Agreed Decree"],
        "cos": False, "verification": False, "conference": False, "judge_sig": True,
    },
    {
        "num": 7, "id": "tx_fam_07_tro_application_affidavit", "track": "family", "category": "foundation", "station": "S06",
        "title": "Application for Temporary Restraining Order (TRO) & Temporary Orders", "rule": "TRCP 680; Tex. Fam. Code §§ 6.501, 105.001", "party": "Petitioner",
        "heading": "APPLICATION FOR TEMPORARY RESTRAINING ORDER & TEMPORARY ORDERS",
        "intro": "Emergency relief worksheet under TRCP 680 and Tex. Fam. Code §§ 6.501 / 105.001. A TRO expires after 14 days unless extended; minor children MUST use initials only (TRCP 21c):",
        "sections": [
            ("1. IMMEDIATE & IRREPARABLE HARM FACTS (Dates, Incidents — Initials Only for Minors)", 90),
            ("2. TEMPORARY RESTRAINTS & TEMPORARY ORDERS REQUESTED (Property / Children)", 85),
            ("3. SWORN AFFIDAVIT / DECLARATION IN SUPPORT (Notarize via RON or Verify per TRCP 680)", 80),
        ],
        "checkboxes": ["14-Day TRO Expiration Calendared (TRCP 680)", "Temporary Orders Hearing Date Requested", "Family Violence Safety Resources Reviewed (§ 82.002)"],
        "cos": True, "verification": True, "conference": True, "notary_jurat": True,
    },
    {
        "num": 8, "id": "tx_fam_08_bvs_vs165_checklist", "track": "family", "category": "foundation", "station": "S08",
        "title": "BVS Form VS-165, Standing Orders & Alternative Service Checklist", "rule": "Tex. Fam. Code §§ 6.409, 6.702, 108.008; TRCP 106", "party": "Petitioner",
        "heading": "TEXAS FAMILY FILING COMPANION CHECKLIST (VS-165 · STANDING ORDERS · SERVICE)",
        "intro": "Clerical companion checklist for Texas District & County Court at Law family filings. Check each county-required item before submitting on eFileTexas:",
        "sections": [
            ("1. COUNTY STANDING ORDERS & BVS FORM VS-165 (Required Before Final Decree — § 108.008)", 80),
            ("2. INCOME WITHHOLDING ORDER (IWO — § 158.001) & MEDICAL/DENTAL SUPPORT (§§ 154.181–154.183)", 80),
            ("3. MISSING SPOUSE / ALTERNATIVE SERVICE NOTES (TRCP 106 / 109 / § 6.409 Diligent Search)", 80),
        ],
        "checkboxes": ["County Standing Orders Attached", "Official DSHS Form VS-165 Prepared", "IWO & Medical/Dental Support Addressed", "QDRO / Real Estate Deed Flagged (If Applicable)"],
        "cos": False, "verification": False, "conference": False,
    },
    {
        "num": 9, "id": "tx_fam_09_spo_parenting_plan_worksheet", "track": "family", "category": "trial_post_judgment", "station": "S12",
        "title": "Standard & Expanded Possession Order (SPO/ESPO) Parenting Plan Worksheet", "rule": "Tex. Fam. Code Ch. 153, Subch. F (§§ 153.312, 153.313, 153.3171)", "party": "Both",
        "heading": "TEXAS POSSESSION SCHEDULE & HOLIDAY WORKSHEET (SPO / EXPANDED SPO)",
        "intro": "Organize possession & holiday logistics under Tex. Fam. Code Ch. 153, Subch. F. Expanded SPO (§ 153.3171) is the Texas statutory default when parents live 50 miles or less apart:",
        "sections": [
            ("1. DISTANCE TIER & SCHOOL-YEAR POSSESSION (<=50 mi ESPO / 51-100 mi SPO / >100 mi)", 85),
            ("2. HOLIDAYS, SPRING BREAK & EXTENDED SUMMER POSSESSION (30d or 42d)", 85),
            ("3. EXCHANGE LOCATION, NOTICE & CO-PARENTING COURSE NOTES", 80),
        ],
        "checkboxes": ["<= 50 Miles — Expanded SPO Default (§ 153.3171)", "51–100 Miles — Standard SPO (§ 153.312)", "> 100 Miles — Over-100-Mile SPO (§ 153.313)", "Minor Children Identified by Initials Only (TRCP 21c)"],
        "cos": False, "verification": False, "conference": False,
    },
    {
        "num": 10, "id": "tx_fam_10_uncontested_proveup_script", "track": "family", "category": "trial_post_judgment", "station": "S12",
        "title": "Uncontested Texas Divorce / SAPCR Prove-Up Hearing Script", "rule": "Tex. Fam. Code §§ 6.301, 6.702, 153.002", "party": "Petitioner",
        "heading": "UNCONTESTED TEXAS PROVE-UP HEARING SCRIPT",
        "intro": "Clerical bench testimony organizer for an uncontested Texas Divorce or SAPCR prove-up hearing (after the 60-day wait under Tex. Fam. Code § 6.702, unless waived under § 6.702(c)). Confirm local court prove-up procedures (in-person vs. Zoom) before your hearing:",
        "sections": [
            ("1. SWORN IDENTITY & RESIDENCY (Name, 6 Months TX / 90 Days County — § 6.301; Marriage / UCCJEA Date)", 80),
            ("2. GROUNDS, SERVICE/WAIVER & 60-DAY WAIT (Insupportability § 6.001; Waiver Signed Post-Filing § 6.4035)", 85),
            ("3. CHILDREN (INITIALS ONLY — TRCP 21c), BEST INTEREST (§ 153.002), SUPPORT & PROPERTY DIVISION", 95),
        ],
        "checkboxes": ["60-Day Wait Elapsed (§ 6.702)", "Signed Final Decree + BVS Form VS-165 Ready", "Waiver of Service Signed AFTER Filing (§ 6.4035)", "Minor Children Identified by Initials Only (TRCP 21c)"],
        "cos": False, "verification": False, "conference": False,
    },
    {
        "num": 11, "id": "tx_fam_11_support_and_espo_summary", "track": "family", "category": "foundation", "station": "S06",
        "title": "Texas Guideline Child Support & Expanded SPO Summary Sheet", "rule": "Tex. Fam. Code §§ 154.125, 154.129, 154.181, 153.3171", "party": "Both",
        "heading": "TEXAS CHILD SUPPORT & EXPANDED SPO SUMMARY",
        "intro": "Clerical summary of Texas statutory guideline child support (§§ 154.125, 154.129; $11,700/mo net resources cap eff. Sept 1, 2025), medical/dental reasonable-cost caps (§§ 154.181–154.1825), and Expanded Standard Possession Order (§ 153.3171):",
        "sections": [
            ("1. GUIDELINE CHILD SUPPORT CALCULATION (Obligor Net Monthly Resources, Child Count, Rate %, Monthly Amount)", 90),
            ("2. MEDICAL (9% CAP) & DENTAL (1.5% CAP) SUPPORT + INCOME WITHHOLDING ORDER (§ 158.001)", 80),
            ("3. EXPANDED SPO DEFAULT (<= 50 MILES — § 153.3171) & HOLIDAY / SUMMER SCHEDULE NOTES", 90),
        ],
        "checkboxes": ["$11,700/mo Statutory Cap Checked (§ 154.125(a-1))", "Medical (9%) & Dental (1.5%) Caps Noted", "Income Withholding Order (IWO — § 158.001) Flagged", "Expanded SPO Default (<= 50 Miles — § 153.3171)"],
        "cos": False, "verification": False, "conference": False,
    },
    {
        "num": 12, "id": "tx_fam_12_proposed_tro_order", "track": "family", "category": "foundation", "station": "S06",
        "title": "Proposed Ex Parte Temporary Restraining Order & Order Setting Hearing", "rule": "TRCP 680; Tex. Fam. Code §§ 6.501, 6.503, 105.001", "party": "Petitioner",
        "heading": "TEMPORARY RESTRAINING ORDER AND ORDER SETTING HEARING FOR TEMPORARY ORDERS",
        "intro": "On this day the Court considered Petitioner's verified Application for Temporary Restraining Order. Finding that immediate and irreparable injury, loss, or damage will result before notice and hearing, IT IS ORDERED that:",
        "sections": [
            ("1. SPECIFIC RESTRAINTS ORDERED AGAINST RESPONDENT (Property / Children — Initials Only per TRCP 21c)", 95),
            ("2. BOND REQUIREMENT (Bond Set at $________ OR Dispensed With Under Tex. Fam. Code §§ 6.503 / 105.001(d))", 65),
            ("3. ORDER SETTING HEARING FOR TEMPORARY ORDERS & 14-DAY EXPIRATION (TRCP 680 — Hearing Date, Time & Courtroom)", 80),
        ],
        "checkboxes": ["Ex Parte TRO GRANTED (Expires in 14 Days per TRCP 680)", "Bond Dispensed With (Tex. Fam. Code § 6.503 / § 105.001(d))", "Clerk Directed to Issue Notice of Show-Cause / Temporary Orders Hearing"],
        "cos": False, "verification": False, "conference": False, "judge_sig": True,
    },

    # ── TEXAS CRIMINAL DEFENSE PREP & RECORD-CLEARING FORMS (1–8) ──
    {
        "num": 1, "id": "tx_crim_01_petition_for_expunction", "track": "criminal", "category": "foundation", "station": "S06",
        "title": "Petition for Expunction of Criminal Records", "rule": "Tex. Code Crim. Proc. Ch. 55A (Arts. 55A.051–55A.253, eff. Jan 1, 2025)", "party": "Petitioner",
        "heading": "PETITION FOR EXPUNCTION OF CRIMINAL RECORDS (CCP CH. 55A)",
        "intro": "TO THE HONORABLE DISTRICT COURT JUDGE: Petitioner respectfully requests an Order of Expunction destroying all records and files relating to the arrest listed below under Tex. Code Crim. Proc. Ch. 55A:",
        "sections": [
            ("1. PETITIONER IDENTIFYING DETAILS (Name, Address; TRCP 21c Redact SSN/DL to Last 3 Digits)", 75),
            ("2. ARREST DATE, OFFENSE ALLEGED, COUNTY, ARRESTING AGENCY & DISPOSITION (Acquittal / Dismissal / No-Bill)", 90),
            ("3. STATUTORY BASIS (Art. 55A.051 Immediate or Art. 55A.052 Waiting Period Completed) & AGENCIES HOLDING RECORDS", 100),
        ],
        "checkboxes": ["Acquitted / Pardoned (Art. 55A.051)", "Dismissed / No Charges Filed — Waiting Period Met (Art. 55A.052)", "Class C Deferred Disposition Completed", "District Court Filing (Art. 55A.251)"],
        "cos": False, "verification": True, "conference": False,
    },
    {
        "num": 2, "id": "tx_crim_02_order_of_expunction", "track": "criminal", "category": "foundation", "station": "S06",
        "title": "Proposed Order of Expunction", "rule": "Tex. Code Crim. Proc. Art. 55A.254", "party": "Petitioner",
        "heading": "ORDER OF EXPUNCTION (CCP CH. 55A)",
        "intro": "On this day the Court considered Petitioner's Petition for Expunction of Criminal Records. Finding that Petitioner is entitled to expunction under Tex. Code Crim. Proc. Ch. 55A, IT IS ORDERED that:",
        "sections": [
            ("1. ARREST RECORD IDENTIFIED FOR EXPUNCTION (Date of Arrest, Offense, Cause/TRN Ref.)", 95),
            ("2. RESPONDENT AGENCIES ORDERED TO RETURN OR DESTROY RECORDS (DPS, County Clerk, DA, Arresting Agency)", 125),
        ],
        "checkboxes": ["GRANTED — Expunction Ordered", "DENIED"],
        "cos": False, "verification": False, "conference": False, "judge_sig": True,
    },
    {
        "num": 3, "id": "tx_crim_03_petition_for_nondisclosure", "track": "criminal", "category": "foundation", "station": "S06",
        "title": "Petition for Order of Nondisclosure (Record Sealing)", "rule": "Tex. Gov't Code Ch. 411, Subch. E-1 (§§ 411.072–411.074)", "party": "Petitioner",
        "heading": "PETITION FOR ORDER OF NONDISCLOSURE (GOV'T CODE CH. 411, SUBCH. E-1)",
        "intro": "TO THE HONORABLE JUDGE OF THE SENTENCING COURT: Petitioner requests an Order of Nondisclosure prohibiting criminal justice agencies from disclosing the criminal history record below to the public:",
        "sections": [
            ("1. ORIGINAL CASE, OFFENSE, SENTENCING COURT & DATE OF DISCHARGE / COMPLETION", 85),
            ("2. STATUTORY ELIGIBILITY & WAITING PERIOD (Immediate / 2-Year / 5-Year under §§ 411.072–411.0736)", 95),
            ("3. CONFIRMATION OF NO § 411.074 DISQUALIFYING OFFENSES OR NEW CONVICTIONS DURING WAIT", 85),
        ],
        "checkboxes": ["Deferred Adjudication Misdemeanor (§ 411.0725)", "Deferred Adjudication Felony — 5 Yr Wait (§ 411.0725(e)(2))", "First-Time Misdemeanor / DWI (§ 411.073 / § 411.0731)", "No § 411.074 Disqualifying Offenses"],
        "cos": True, "verification": True, "conference": False,
    },
    {
        "num": 4, "id": "tx_crim_04_order_of_nondisclosure", "track": "criminal", "category": "foundation", "station": "S06",
        "title": "Proposed Order of Nondisclosure", "rule": "Tex. Gov't Code § 411.075", "party": "Petitioner",
        "heading": "ORDER OF NONDISCLOSURE OF CRIMINAL HISTORY RECORD INFORMATION",
        "intro": "The Court finds that Petitioner satisfies the statutory requirements of Tex. Gov't Code Ch. 411, Subch. E-1, and that issuance of an Order of Nondisclosure is in the best interest of justice:",
        "sections": [
            ("1. OFFENSE, CAUSE NUMBER & DATE OF DISCHARGE COVERED BY THIS ORDER", 95),
            ("2. DIRECTIVE TO CLERK & TEXAS DPS (Tex. Gov't Code § 411.075 Sealing & Notice)", 120),
        ],
        "checkboxes": ["GRANTED — Nondisclosure Ordered", "DENIED"],
        "cos": False, "verification": False, "conference": False, "judge_sig": True,
    },
    {
        "num": 5, "id": "tx_crim_05_affidavit_of_indigency_counsel", "track": "criminal", "category": "foundation", "station": "S06",
        "title": "Affidavit of Indigency & Request for Court-Appointed Counsel", "rule": "U.S. Const. Amend. VI; Tex. Code Crim. Proc. Art. 1.051 & Art. 26.04", "party": "Defendant",
        "heading": "AFFIDAVIT OF INDIGENCY & REQUEST FOR COURT-APPOINTED COUNSEL (CCP ART. 26.04)",
        "intro": "I am the Defendant in the above-numbered criminal cause. I am financially unable to hire a private criminal defense attorney and respectfully request court-appointed counsel under the Sixth Amendment and CCP Art. 26.04:",
        "sections": [
            ("1. CHARGE(S), COURT, BOND STATUS & NEXT SCHEDULED SETTING DATE", 75),
            ("2. MONTHLY INCOME, HOUSEHOLD SIZE & ESSENTIAL LIVING EXPENSES (Do NOT include case admissions)", 95),
            ("3. ASSETS, DEPENDENTS & PUBLIC ASSISTANCE BENEFITS (SNAP / Medicaid / SSI / TANF)", 85),
        ],
        "checkboxes": ["Requesting Court-Appointed Counsel (Art. 26.04)", "Currently in Custody / Unable to Post Bond", "Released on Bond — Cannot Afford Private Counsel", "Do Not Waive Sixth Amendment Right to Counsel"],
        "cos": False, "verification": True, "conference": False,
    },
    {
        "num": 6, "id": "tx_crim_06_alr_hearing_request", "track": "criminal", "category": "foundation", "station": "S06",
        "title": "15-Day DWI ALR License Hearing Request (DPS)", "rule": "Tex. Transp. Code §§ 724.041, 524.031 (STRICT 15-DAY DEADLINE)", "party": "Defendant",
        "heading": "REQUEST FOR ADMINISTRATIVE LICENSE REVOCATION (ALR) HEARING — 15-DAY DEADLINE",
        "intro": "TO THE TEXAS DEPARTMENT OF PUBLIC SAFETY (ALR PROGRAM): Within 15 calendar days of receiving a Notice of Suspension, I timely request an administrative hearing under Tex. Transp. Code § 724.041 / § 524.031:",
        "sections": [
            ("1. DRIVER NAME, DATE OF ARREST, NOTICE DATE, COUNTY & ARRESTING AGENCY (TRCP 21c Redact Full DL/SSN)", 85),
            ("2. CONTACT ADDRESS, PHONE & EMAIL FOR HEARING NOTICE (Submit Online via DPS Portal or Certified Mail)", 90),
            ("3. REQUEST FOR STAY OF SUSPENSION PENDING ALR HEARING & DISCOVERY UNDER 1 TAC § 159.105", 85),
        ],
        "checkboxes": ["Breath / Blood Refusal Notice (Ch. 724)", "Breath / Blood Test Failure Notice (Ch. 524)", "Submitted Within 15 Calendar Days of Notice"],
        "cos": False, "verification": False, "conference": False,
    },
    {
        "num": 7, "id": "tx_crim_07_discovery_request_3914", "track": "criminal", "category": "discovery", "station": "S11",
        "title": "Michael Morton Act Discovery Request & Checklist", "rule": "Tex. Code Crim. Proc. Art. 39.14", "party": "Defendant",
        "heading": "REQUEST FOR PRODUCTION & INSPECTION OF DISCOVERY (CCP ART. 39.14)",
        "intro": "Pursuant to the Michael Morton Act, Tex. Code Crim. Proc. Art. 39.14, Defendant (through counsel or pro se where permitted) requests timely production and inspection of all discoverable State evidence:",
        "sections": [
            ("1. OFFENSE REPORTS, OFFICER NOTES, DASH-CAM / BODY-CAM VIDEO & 911 AUDIO", 90),
            ("2. WITNESS STATEMENTS, LAB / CALIBRATION RECORDS & EXCULPATORY / IMPEACHMENT EVIDENCE (Art. 39.14(h))", 95),
            ("3. PRESERVATION NOTICE (Request to Preserve All Digital Video & Audio Pending Review)", 75),
        ],
        "checkboxes": ["Offense & Arrest Reports", "Dash-Cam & Body-Cam Video", "Lab / Breathalyzer / Radar Calibration Logs", "Art. 39.14(h) Exculpatory Evidence"],
        "cos": True, "verification": False, "conference": False,
    },
    {
        "num": 8, "id": "tx_crim_08_code_compliance_dismissal", "track": "criminal", "category": "foundation", "station": "S06",
        "title": "Municipal Code Compliance Proof & Dismissal Request", "rule": "Tex. Code Crim. Proc. Ch. 45A (eff. Jan 1, 2025)", "party": "Defendant",
        "heading": "NOTICE OF CODE COMPLIANCE CURE & REQUEST FOR DISMISSAL (CCP CH. 45A)",
        "intro": "TO THE MUNICIPAL / JUSTICE COURT: Defendant submits dated proof showing the cited municipal code or ordinance condition has been cured and respectfully requests dismissal or compliance review:",
        "sections": [
            ("1. CITATION NUMBER, ORDINANCE CITED & DATE OF INSPECTION / CURE", 80),
            ("2. SUMMARY OF REMEDIAL WORK COMPLETED & ATTACHED DATED PHOTO / PERMIT EXHIBITS (EX-01+)", 110),
        ],
        "checkboxes": ["Before & After Dated Photos Attached", "City Inspector Re-Inspection Requested / Completed", "First-Time Code Citation"],
        "cos": False, "verification": False, "conference": False,
    },
    {
        "num": 9, "id": "tx_crim_09_expunction_notice_agency_list", "track": "criminal", "category": "foundation", "station": "S08",
        "title": "Expunction Notice of Hearing & Respondent Agency Service List", "rule": "Tex. Code Crim. Proc. Art. 55A.253 (30-Day Minimum Notice)", "party": "Petitioner",
        "heading": "NOTICE OF HEARING AND RESPONDENT AGENCY SERVICE LIST (CCP ART. 55A.253)",
        "intro": "Pursuant to Tex. Code Crim. Proc. Art. 55A.253, the Court sets the Petition for Expunction for hearing no sooner than 30 days from filing, and Petitioner provides the name and address of every official/agency holding records to be served by the District Clerk:",
        "sections": [
            ("1. HEARING DATE, TIME, COURTROOM & 30-DAY STATUTORY NOTICE CONFIRMATION (ART. 55A.253)", 75),
            ("2. RESPONDENT AGENCIES TO BE SERVED (TX DPS Crime Records, District Attorney, Arresting Agency, County Jail/Sheriff, OCA)", 115),
        ],
        "checkboxes": ["Texas DPS Crime Records Service Listed", "County / District Attorney Listed", "Arresting Law Enforcement Agency & Jail Listed", "Hearing Set >= 30 Days After Filing (Art. 55A.253)"],
        "cos": True, "verification": False, "conference": False,
    },
]


COLLECTION_TX_LIBRARY: list[dict[str, Any]] = [
    {
        "num": 1, "id": "tx_col_01_abstract_of_judgment_request", "category": "trial_post_judgment", "station": "S15",
        "title": "Request for Issuance of Abstract of Judgment", "rule": "Tex. Prop. Code § 52.001–52.004", "party": "Creditor",
        "heading": "REQUEST FOR ISSUANCE OF ABSTRACT OF JUDGMENT",
        "intro": "Judgment Creditor requests that the Clerk issue an Abstract of Judgment for recording in the Real Property Records of the County Clerk (Tex. Prop. Code § 52.001):",
        "sections": [
            ("1. JUDGMENT DATE, PRINCIPAL AMOUNT, INTEREST RATE & COURT COSTS", 85),
            ("2. JUDGMENT DEBTOR NAME, LAST KNOWN ADDRESS & LAST 3 DIGITS OF DL/SSN (IF KNOWN)", 85),
            ("3. CREDITS / PAYMENTS RECEIVED TO DATE & DELIVERY INSTRUCTIONS", 80),
        ],
        "checkboxes": ["Issue Abstract of Judgment", "Return Abstract to Judgment Creditor for County Clerk Recording"],
        "cos": False, "verification": False, "conference": False,
    },
    {
        "num": 2, "id": "tx_col_02_post_judgment_interrogatories", "category": "trial_post_judgment", "station": "S15",
        "title": "Post-Judgment Asset Interrogatories (TRCP 621a)", "rule": "TRCP 621a & TRCP 197", "party": "Creditor",
        "heading": "POST-JUDGMENT INTERROGATORIES IN AID OF JUDGMENT (TRCP 621a)",
        "intro": "Pursuant to TRCP 621a, Judgment Creditor serves these Post-Judgment Interrogatories requiring sworn written answers within 30 days disclosing non-exempt assets:",
        "sections": [
            ("1. EMPLOYER, WAGES & BANK / FINANCIAL INSTITUTION ACCOUNTS", 85),
            ("2. REAL ESTATE, VEHICLES & NON-EXEMPT PERSONAL PROPERTY", 85),
            ("3. BUSINESS INTERESTS, RECEIVABLES & TRANSFERS IN PAST 2 YEARS", 85),
        ],
        "checkboxes": ["Served via Certified Mail RRR", "Served via eFileTexas eService", "30-Day Response Deadline Noted"],
        "cos": True, "verification": False, "conference": False,
    },
]

COLLECTION_BC_LIBRARY: list[dict[str, Any]] = [
    {
        "num": 1, "id": "bc_col_01_garnishing_order_after_judgment", "category": "trial_post_judgment", "station": "S15",
        "title": "Affidavit & Garnishing Order After Judgment", "rule": "BC Court Order Enforcement Act, s. 3", "party": "Creditor",
        "heading": "AFFIDAVIT IN SUPPORT OF GARNISHING ORDER AFTER JUDGMENT (COEA s. 3)",
        "intro": "Judgment Creditor applies to the BC Court Registry for a Garnishing Order After Judgment directing a garnishee (bank or employer) to pay funds into Court (Court Order Enforcement Act, s. 3):",
        "sections": [
            ("1. ORDER / JUDGMENT DATE, PRINCIPAL AMOUNT, COURT COSTS & CREDITS", 85),
            ("2. JUDGMENT DEBTOR NAME, ADDRESS & GARNISHEE (BANK / EMPLOYER) DETAILS", 85),
            ("3. SWORN STATEMENT OF AMOUNT STILL JUSTLY DUE AND OWING", 80),
        ],
        "checkboxes": ["Sworn before Commissioner / BC Notary", "Served on Garnishee & Judgment Debtor", "Copy Filed at BC Registry"],
        "cos": False, "verification": True, "conference": False,
    },
    {
        "num": 2, "id": "bc_col_02_subpoena_to_debtor_payment_hearing", "category": "trial_post_judgment", "station": "S15",
        "title": "Subpoena to Debtor / Payment Hearing Request", "rule": "BCSC Rule 13-3 / Small Claims Rule 12", "party": "Creditor",
        "heading": "SUBPOENA TO DEBTOR / PAYMENT HEARING REQUEST (BC)",
        "intro": "Judgment Creditor requests a Payment Hearing / Subpoena to Debtor requiring the debtor to attend Court under oath and disclose income, bank accounts, and assets:",
        "sections": [
            ("1. JUDGMENT DETAILS & UNPAID BALANCE", 85),
            ("2. DEBTOR PERSONAL SERVICE ADDRESS & REQUESTED HEARING REGISTRY", 85),
            ("3. FINANCIAL RECORDS REQUESTED (PAY STUBS, BANK STATEMENTS, TAX RETURNS)", 85),
        ],
        "checkboxes": ["Personal Service Required (7+ Days Before Hearing)", "Affidavit of Personal Service to be Filed"],
        "cos": False, "verification": False, "conference": False,
    },
]

MUNICIPAL_TX_LIBRARY: list[dict[str, Any]] = [
    {
        "num": 1, "id": "tx_mun_01_deferred_disposition", "track": "municipal", "category": "foundation", "station": "S08",
        "title": "Request for Deferred Disposition (CCP Art. 45A.302)", "rule": "Tex. Code Crim. Proc. Arts. 45A.301-45A.307", "party": "Defendant",
        "heading": "PLEA OF NO CONTEST & REQUEST FOR DEFERRED DISPOSITION",
        "intro": "Defendant enters a plea of No Contest (Nolo Contendere), waives jury trial, and requests Deferred Disposition under Tex. Code Crim. Proc. Art. 45A.302 so the citation may be dismissed off Defendant's driving record upon completion (Art. 45A.305):",
        "sections": [
            ("1. CITATION NUMBER, COURT & OFFENSE DESCRIPTION", 72),
            ("2. STATUTORY ELIGIBILITY (NON-CDL / NOT ACTIVE WORK ZONE - ART. 45A.301)", 72),
            ("3. REQUEST FOR 90-180 DAY DEFERRAL & SPECIAL EXPENSE FEE TERMS", 72),
        ],
        "checkboxes": [
            "Plea of No Contest (Nolo Contendere) & Waiver of Jury Trial",
            "I do NOT hold a Commercial Driver's License (CDL)",
            "Request Dismissal Upon Completion (CCP Art. 45A.305)",
            "Driver Under Age 25 - Mandatory DSC Condition Noted (CCP Art. 45A.304)",
        ],
        "cos": False, "verification": False, "conference": False,
    },
    {
        "num": 2, "id": "tx_mun_02_dsc_request_affidavit", "track": "municipal", "category": "foundation", "station": "S08",
        "title": "Driving Safety Course Request & Sworn Affidavit", "rule": "Tex. Code Crim. Proc. Arts. 45A.351–45A.359", "party": "Defendant",
        "heading": "REQUEST FOR DRIVING SAFETY COURSE & SWORN AFFIDAVIT (CCP ART. 45A.352)",
        "intro": "Defendant enters a plea of No Contest and requests dismissal via a TDLR-approved Driving Safety Course under CCP Arts. 45A.351–45A.359 (formerly Art. 45.0511), attaching proof of valid TX financial responsibility (insurance) and TX Driver's License:",
        "sections": [
            ("1. CITATION NUMBER, COURT & OFFENSE (SPEEDING <25 MPH OVER & <95 MPH — ART. 45A.351)", 75),
            ("2. SWORN ELIGIBILITY AFFIDAVIT (NO DSC IN PAST 12 MONTHS / NON-CDL — ART. 45A.352)", 85),
            ("3. 90-DAY COMMITMENT (TDLR COURSE CERTIFICATE + TX DPS TYPE 3A RECORD — ARTS. 45A.355–356)", 75),
        ],
        "checkboxes": ["No DSC Taken in Past 12 Months", "Valid TX Driver's License Attached (Required)", "Proof of Liability Insurance Attached (Required)", "Court Costs + $10 Admin Fee Ready (Art. 45A.352)", "Non-CDL Driver"],
        "cos": False, "verification": True, "conference": False, "notary_jurat": True,
    },
    {
        "num": 3, "id": "tx_mun_03_compliance_dismissal", "track": "municipal", "category": "foundation", "station": "S08",
        "title": "Request for 20-Day Compliance Dismissal", "rule": "Transp. Code §§ 502.407, 521.025, 521.026", "party": "Defendant",
        "heading": "REQUEST FOR STATUTORY COMPLIANCE DISMISSAL",
        "intro": "Defendant submits proof that the cited paperwork/registration/license defect was remedied within 20 working days and tenders the applicable statutory administrative dismissal fee ($10–$20):",
        "sections": [
            ("1. CITATION NUMBER, COURT & CITED DEFECT (EXPIRED REG / EXPIRED DL / FAIL TO DISPLAY)", 75),
            ("2. DATE REMEDIED & ATTACHED PROOF (TAX ASSESSOR RECEIPT / RENEWED DL)", 85),
        ],
        "checkboxes": ["Remedy Completed Within 20 Working Days", "Dated Renewal Receipt Attached", "Statutory $10–$20 Admin Fee Ready"],
        "cos": False, "verification": False, "conference": False,
    },
    {
        "num": 4, "id": "tx_mun_04_ability_to_pay", "track": "municipal", "category": "foundation", "station": "S08",
        "title": "Request for Payment Plan / Community Service / Indigency", "rule": "Tex. Code Crim. Proc. Arts. 45A.251, 45A.254, 45A.257 & Art. 1.053", "party": "Defendant",
        "heading": "REQUEST FOR ABILITY-TO-PAY HEARING / PAYMENT PLAN / COMMUNITY SERVICE",
        "intro": "Pursuant to Tex. Code Crim. Proc. Arts. 45A.251, 45A.254, 45A.257, and Art. 1.053 (present ability to pay), Defendant respectfully requests an inquiry into ability to pay and alternative satisfaction of fines/costs:",
        "sections": [
            ("1. CITATION NUMBER, COURT & TOTAL ASSESSED FINE / COSTS", 75),
            ("2. SUMMARY OF FINANCIAL CIRCUMSTANCES & REQUESTED PLAN", 90),
        ],
        "checkboxes": ["Request Monthly Payment Plan", "Request Community Service Credit (Art. 45A.254)", "Request Partial / Full Indigency Waiver (Art. 45A.257)"],
        "cos": False, "verification": True, "conference": False,
    },
    {
        "num": 5, "id": "tx_mun_05_not_guilty_morton", "track": "municipal", "category": "foundation", "station": "S08",
        "title": "Not Guilty Plea & Michael Morton Discovery Request", "rule": "Tex. Code Crim. Proc. Arts. 45A.151, 45A.154 & Art. 39.14", "party": "Defendant",
        "heading": "PLEA OF NOT GUILTY & MICHAEL MORTON ACT DISCOVERY REQUEST (ART. 39.14)",
        "intro": "Defendant enters a formal Plea of Not Guilty (CCP Art. 45A.151), requests notice of Pre-Trial and Trial settings, and formally requests discovery from the City Prosecutor under Tex. Code Crim. Proc. Art. 39.14:",
        "sections": [
            ("1. CITATION NUMBER, COURT & TRIAL ELECTION (BENCH OR JURY TRIAL — ART. 45A.154)", 75),
            ("2. CCP ART. 39.14 DISCOVERY REQUESTED (DASHCAM, BODYCAM, RADAR/LIDAR CALIBRATION LOGS, OFFICER NOTES)", 95),
        ],
        "checkboxes": ["Plea of Not Guilty Entered", "Request Pre-Trial Conference", "Art. 39.14 Video & Radar Calibration Logs Requested"],
        "cos": True, "verification": False, "conference": False,
    },
    {
        "num": 6, "id": "tx_mun_06_warrant_recall_safe_harbor", "track": "municipal", "category": "foundation", "station": "S08",
        "title": "Motion to Recall Warrant & Set Safe-Harbor Hearing", "rule": "Tex. Code Crim. Proc. Arts. 45A.104, 45A.251, 45A.259", "party": "Defendant",
        "heading": "MOTION TO RECALL WARRANT (SAFE HARBOR ART. 45A.104)",
        "intro": "Under Texas Safe-Harbor law (Tex. Code Crim. Proc. Art. 45A.104 & Art. 45A.259), Defendant voluntarily appears in good faith to resolve a Class C citation/warrant and requests warrant recall and a docket setting:",
        "sections": [
            ("1. CITATION / CAUSE NUMBER, COURT & ORIGINAL APPEARANCE DATE", 72),
            ("2. VOLUNTARY GOOD-FAITH APPEARANCE & WARRANT RECALL (ART. 45A.104)", 78),
            ("3. REQUESTED RESOLUTION PATH (DEFERRED / DSC / ABILITY-TO-PAY / TRIAL)", 74),
        ],
        "checkboxes": ["Voluntarily Appearing in Good Faith (Art. 45A.104 Safe Harbor)", "Request Immediate Recall of Arrest / Capias Warrant", "Request Ability-to-Pay Inquiry if Fine Cannot Be Paid (Art. 45A.251)"],
        "cos": False, "verification": False, "conference": False,
    },
]

EVICTION_TX_LIBRARY: list[dict[str, Any]] = [
    {
        "num": 1, "id": "tx_evict_01_notice_to_vacate_3day", "track": "eviction", "category": "foundation", "station": "S06",
        "title": "Notice to Pay Rent or Vacate / Notice to Vacate (§ 24.005)", "rule": "Tex. Prop. Code §§ 24.0042, 24.005 (SB 38); 15 U.S.C. § 9058(c)", "party": "Landlord",
        "heading": "STATUTORY NOTICE TO PAY RENT OR VACATE / NOTICE TO VACATE (§ 24.005)",
        "intro": "TO TENANT(S) AND ALL OCCUPANTS: Pursuant to Tex. Prop. Code § 24.005 (as amended eff. Jan 1, 2026), Landlord gives written notice to PAY RENT OR VACATE (required for first-time-late nonpayment) or to VACATE within 3 days (or lease period / 30 days for CARES Act covered properties; weekend/holiday rollover per § 24.0042):",
        "sections": [
            ("1. LEASED PREMISES ADDRESS, ALL ADULT LEASE-OBLIGATED TENANTS & LEASE DATE", 75),
            ("2. NOTICE TYPE (PAY OR VACATE vs VACATE), GROUND, UNPAID RENT & PRIOR-LATE HISTORY", 85),
            ("3. PROOF OF DELIVERY (IN PERSON, MAIL, INSIDE DOOR, COMMERCIAL, OR LEASE-AUTHORIZED ELECTRONIC)", 80),
        ],
        "checkboxes": [
            "Notice to Pay Rent or Vacate (First-Time Late Nonpayment — § 24.005)",
            "Notice to Vacate (Repeat Late / Lease Breach / Holdover)",
            "CARES Act Covered Property — 30-Day Minimum Notice (15 U.S.C. § 9058(c))",
            "Delivered: In Person / Mail / Inside Door / Commercial (FedEx/UPS) / Written-Lease Electronic",
        ],
        "cos": False, "verification": False, "conference": False,
    },
    {
        "num": 2, "id": "tx_evict_02_eviction_petition_510", "track": "eviction", "category": "foundation", "station": "S06",
        "title": "Sworn Original Petition for Eviction & SCRA Affidavit", "rule": "TRCP 510 (eff. Jan 1, 2026); Tex. Prop. Code Ch. 24; 50 U.S.C. § 3931", "party": "Landlord",
        "heading": "SWORN ORIGINAL PETITION FOR EVICTION (TRCP 510)",
        "intro": "TO THE JUSTICE OF THE PEACE: Plaintiff (Landlord / Authorized Agent) files this Sworn Petition for Eviction under TRCP 510 (eff. Jan 1, 2026) and Tex. Prop. Code Ch. 24 in the precinct where the premises are located:",
        "sections": [
            ("1. PREMISES ADDRESS, ALL ADULT LEASE-OBLIGATED TENANTS, MONTHLY/UNPAID RENT (<= $20K) & ATTY FEES", 80),
            ("2. NOTICE TYPE, DELIVERY DATE & METHOD, PRIOR-LATE HISTORY & § 24.0042 EXPIRATION", 80),
            ("3. SCRA MILITARY STATUS (50 U.S.C. § 3931), SUMMARY DISPOSITION ATTACHED? & RELIEF REQUESTED", 85),
        ],
        "checkboxes": [
            "All Adult Lease-Obligated Tenants Named; Premises in This JP Precinct (§ 24.004)",
            "Notice Expired After § 24.0042 Rollover (3d / Lease / 30d CARES) BEFORE Filing",
            "Attorney's Fees Sought (Check Only If Authorized by Written Lease / § 24.006)",
            "SCRA Status Verified (50 U.S.C. § 3931) | Summary Disposition Motion Attached (Squatter Only)",
        ],
        "cos": False, "verification": True, "conference": False,
    },
    {
        "num": 3, "id": "tx_evict_03_tenant_eviction_answer", "track": "eviction", "category": "foundation", "station": "S06",
        "title": "Tenant's Eviction Answer & Statutory Defenses", "rule": "TRCP 510 (eff. Jan 1, 2026); Tex. Prop. Code §§ 24.004, 24.005, 92.331", "party": "Tenant",
        "heading": "TENANT'S EVICTION ANSWER & DEFENSES (TRCP 510)",
        "intro": "TO THE JUSTICE OF THE PEACE: Defendant (Tenant) enters a General Denial and asserts the factual statutory defenses checked below under TRCP 510 (eff. Jan 1, 2026). Note: No counterclaims or third-party claims may be joined in a JP eviction suit (Prop. Code § 24.004(c) — file damages separately):",
        "sections": [
            ("1. GENERAL DENIAL & NOTICE DEFECTS (MISSING PAY-OR-VACATE / PREMATURE / CARES 30-DAY / UNAUTHORIZED ELECTRONIC)", 85),
            ("2. PAYMENT / TENDER, RETALIATION DEFENSE (§ 92.331) OR IMPROPER CITATION SERVICE (<4 DAYS BEFORE TRIAL)", 90),
            ("3. JURY TRIAL REQUEST & RELIEF (SEPARATE SUIT NOTICE FOR DAMAGES / COUNTERCLAIMS — § 24.004(c))", 70),
        ],
        "checkboxes": [
            "Defective / Premature Notice or Missing First-Time-Late Pay-or-Vacate (§ 24.005)",
            "CARES Act Covered Property — Less Than 30 Days' Notice (15 U.S.C. § 9058(c))",
            "Rent Paid/Tendered OR Retaliatory Eviction Defense (§ 92.331)",
            "Improper Citation Service (<4 Days Before Trial — TRCP 510 eff. Jan 1, 2026)",
        ],
        "cos": True, "verification": False, "conference": False,
    },
    {
        "num": 4, "id": "tx_evict_04_eviction_appeal_5day", "track": "eviction", "category": "trial_post_judgment", "station": "S15",
        "title": "5-Day Sworn Eviction Appeal & Residential Rent Registry", "rule": "TRCP 510 (eff. Jan 1, 2026 — STRICT 5 DAYS)", "party": "Both",
        "heading": "5-DAY SWORN EVICTION APPEAL & RENT REGISTRY (TRCP 510)",
        "intro": "Appellant timely appeals the Justice Court Eviction Judgment to County Court at Law for Trial De Novo within FIVE (5) DAYS under TRCP 510 (eff. Jan 1, 2026) and swears under penalty of perjury that Appellant has a good-faith meritorious defense and this appeal is not filed for delay:",
        "sections": [
            ("1. JP JUDGMENT DATE, METHOD (BOND / CASH / TRCP 145) & SWORN GOOD-FAITH MERITORIOUS DEFENSE", 85),
            ("2. ALL RESIDENTIAL EVICTION APPEALS — RENT REGISTRY DEPOSIT (1ST PERIOD DUE WITHIN 5 DAYS)", 90),
            ("3. STAY OF WRIT NOTICE (MISSED REGISTRY PAYMENT ALLOWS IMMEDIATE WRIT WITHOUT HEARING)", 75),
        ],
        "checkboxes": [
            "Filed Within 5 Days of JP Judgment (Rolled per § 24.0042 — TRCP 510 eff. Jan 1, 2026)",
            "SWORN: Appellant Has a Good-Faith Meritorious Defense & Appeal Is Not For Delay",
            "ALL Residential Appeals: 1st Rent Registry Deposit Calendared Within 5 Days",
            "Bond / Cash Deposit / Statement of Inability (TRCP 145) Attached",
        ],
        "cos": True, "verification": True, "conference": False,
    },
    {
        "num": 5, "id": "tx_evict_05_repair_remedy_petition", "track": "eviction", "category": "foundation", "station": "S06",
        "title": "Tenant's Petition for Repair and Remedy (TRCP 509)", "rule": "Tex. Prop. Code § 92.056; TRCP 509.2", "party": "Tenant",
        "heading": "TENANT PETITION FOR REPAIR & REMEDY (TRCP 509)",
        "intro": "TO THE JUSTICE OF THE PEACE: Tenant files this Petition for Repair and Remedy under Tex. Prop. Code § 92.0563 and TRCP 509.2 seeking an order requiring Landlord to repair conditions materially affecting physical health or safety:",
        "sections": [
            ("1. PREMISES ADDRESS, LANDLORD NAME/ADDRESS & CURRENT RENT STATUS (NOT DELINQUENT)", 80),
            ("2. CONDITION AFFECTING HEALTH OR SAFETY & DATES OF WRITTEN NOTICE(S) (7-DAY PRESUMPTION)", 90),
            ("3. RELIEF REQUESTED (REPAIR ORDER, RENT REDUCTION, STATUTORY PENALTY & COURT COSTS)", 80),
        ],
        "checkboxes": ["Rent Current When Notice Given (§ 92.056(b))", "Written Notice Sent via Certified Mail / Tracking", "7-Day Reasonable Repair Window Elapsed (§ 92.056(d))", "Dated Photos of Condition Attached (EX-01+)"],
        "cos": False, "verification": False, "conference": False,
    },
    {
        "num": 6, "id": "tx_evict_06_writ_of_reentry_lockout", "track": "eviction", "category": "foundation", "station": "S06",
        "title": "Sworn Application for Writ of Reentry (Lockout)", "rule": "Tex. Prop. Code §§ 92.0081, 92.009", "party": "Tenant",
        "heading": "SWORN APPLICATION FOR WRIT OF REENTRY (§ 92.009)",
        "intro": "TO THE JUSTICE OF THE PEACE: Tenant files this Sworn Complaint for Immediate Ex Parte Writ of Reentry under Tex. Prop. Code § 92.009 because Landlord unlawfully locked Tenant out of the leased premises (or shut off utilities under § 92.008):",
        "sections": [
            ("1. PREMISES ADDRESS, LANDLORD CONTACT & EXACT DATE/TIME OF LOCKOUT OR SHUTOFF", 85),
            ("2. FACTS SHOWING UNLAWFUL LOCKOUT (NO NOTICE / REFUSAL TO PROVIDE KEY ON DEMAND — § 92.0081)", 95),
            ("3. REQUEST FOR IMMEDIATE EX PARTE WRIT OF REENTRY SERVED BY CONSTABLE", 70),
        ],
        "checkboxes": ["Unlawful Lockout / Changed Locks (§ 92.0081)", "Unlawful Utility Shutoff (§ 92.008)", "Sworn Testimony Offered Under Oath (§ 92.009(b))", "Immediate Ex Parte Writ of Reentry Requested"],
        "cos": False, "verification": True, "conference": False, "notary_jurat": True,
    },
    {
        "num": 7, "id": "tx_evict_07_proposed_writ_of_reentry", "track": "eviction", "category": "foundation", "station": "S06",
        "title": "Proposed Ex Parte Writ of Reentry (Prop. Code § 92.009(c))", "rule": "Tex. Prop. Code § 92.009(c)-(e)", "party": "Tenant",
        "heading": "EX PARTE WRIT OF REENTRY (TEX. PROP. CODE § 92.009)",
        "intro": "TO THE SHERIFF OR ANY CONSTABLE OF THIS COUNTY — GREETINGS: Finding from Tenant's sworn complaint and testimony that Landlord has unlawfully locked Tenant out of the leased premises, IT IS ORDERED that:",
        "sections": [
            ("1. LEASED PREMISES ADDRESS & LANDLORD ORDERED TO IMMEDIATELY RESTORE POSSESSION", 85),
            ("2. CONSTABLE EXECUTION & RIGHT TO REQUEST HEARING WITHIN 7 DAYS (§ 92.009(d)-(e))", 90),
        ],
        "checkboxes": ["Ex Parte Writ of Reentry GRANTED (§ 92.009(c))", "Constable Directed to Serve Landlord & Restore Possession Immediately", "Landlord Notified of Right to Request Hearing Within 7 Days (§ 92.009(e))"],
        "cos": False, "verification": False, "conference": False, "judge_sig": True,
    },
    {
        "num": 8, "id": "tx_evict_08_squatter_summary_disposition", "track": "eviction", "category": "foundation", "station": "S06",
        "title": "Sworn Motion for Summary Disposition (Unauthorized Occupant)", "rule": "Tex. Prop. Code Ch. 24 (SB 38); TRCP 510 (eff. Jan 1, 2026)", "party": "Landlord",
        "heading": "SWORN MOTION FOR SUMMARY DISPOSITION — UNAUTHORIZED OCCUPANT",
        "intro": "TO THE JUSTICE OF THE PEACE: Filed concurrently with Plaintiff's Sworn Eviction Petition under SB 38 and TRCP 510 (eff. Jan 1, 2026), Plaintiff moves for Summary Disposition of Possession against an unauthorized occupant who entered without consent and has no lease or right of occupancy (4-day occupant response window):",
        "sections": [
            ("1. PROOF OF OWNERSHIP / LEGAL CONTROL & PREMISES ADDRESS IN THIS JP PRECINCT", 80),
            ("2. SWORN FACTS: UNAUTHORIZED ENTRY WITHOUT CONSENT (NOT A TENANT, SUBTENANT, OR FAMILY MEMBER)", 95),
            ("3. REQUEST FOR SUMMARY DISPOSITION & JUDGMENT FOR POSSESSION (4-DAY RESPONSE NOTICE)", 75),
        ],
        "checkboxes": [
            "Plaintiff Holds Legal Ownership or Right of Control (Deed / Proof Attached)",
            "Occupant Entered Without Consent & NEVER Had a Lease or Lawful Entry",
            "Occupant Is NOT a Current/Former Tenant, Subtenant, or Family Member",
            "Filed Concurrently With Sworn Eviction Petition (4-Day Response Window)",
        ],
        "cos": True, "verification": True, "conference": False, "notary_jurat": True,
    },
    {
        "num": 9, "id": "tx_evict_09_proposed_summary_disposition_order", "track": "eviction", "category": "foundation", "station": "S06",
        "title": "Proposed Order Granting Summary Disposition & Possession", "rule": "Tex. Prop. Code Ch. 24 (SB 38); TRCP 510 (eff. Jan 1, 2026)", "party": "Landlord",
        "heading": "ORDER GRANTING SUMMARY DISPOSITION & POSSESSION (TRCP 510)",
        "intro": "On this day, the Court considered Plaintiff's Sworn Petition for Eviction and Sworn Motion for Summary Disposition under TRCP 510 (eff. Jan 1, 2026). Finding that Defendant is an unauthorized occupant with no lease or lawful right to occupy the premises and no genuine issue of material fact exists, IT IS ORDERED, ADJUDGED, AND DECREED that:",
        "sections": [
            ("1. PREMISES ADDRESS & JUDGMENT FOR IMMEDIATE POSSESSION AWARDED TO PLAINTIFF", 85),
            ("2. COURT COSTS & WRIT OF POSSESSION ISSUANCE PER TEX. PROP. CODE § 24.0061", 85),
        ],
        "checkboxes": [
            "Summary Disposition GRANTED — Plaintiff Awarded Possession of Premises",
            "Court Costs Taxed Against Unauthorized Occupant",
            "Writ of Possession Authorized Per Tex. Prop. Code § 24.0061 / TRCP 510",
        ],
        "cos": False, "verification": False, "conference": False, "judge_sig": True,
    },
    {
        "num": 10, "id": "tx_evict_10_termination_notice_91_001", "track": "eviction", "category": "foundation", "station": "S06",
        "title": "1-Month Written Notice of Termination of Month-to-Month Tenancy (§ 91.001)", "rule": "Tex. Prop. Code § 91.001", "party": "Landlord",
        "heading": "ONE-MONTH WRITTEN NOTICE OF TERMINATION OF MONTH-TO-MONTH TENANCY (§ 91.001)",
        "intro": "Pursuant to Tex. Prop. Code § 91.001, Landlord hereby gives formal written notice terminating the month-to-month tenancy for the premises below. The tenancy terminates on the later of the date specified below or one full month after delivery of this notice. (If Tenant remains after termination, a separate 3-Day Notice to Vacate under § 24.005 is required before filing eviction.)",
        "sections": [
            ("1. TENANT NAME(S) & PREMISES STREET ADDRESS (City, County, TX, ZIP)", 75),
            ("2. DATE NOTICE DELIVERED & TENANCY TERMINATION DATE (At Least 1 Full Month After Delivery)", 75),
            ("3. MOVE-OUT, KEY RETURN & PROOF OF DELIVERY (No Electronic Delivery Without Written Lease)", 90),
        ],
        "checkboxes": [
            "Delivered In Person to Tenant / Occupant 16+ (§ 24.005)",
            "Posted to Inside of Main Entry Door",
            "Sent by Regular Mail & Certified Mail (RRR)",
        ],
        "cos": False, "verification": False, "conference": False,
    },
    {
        "num": 11, "id": "tx_evict_11_repair_notice_92_056", "track": "eviction", "category": "foundation", "station": "S06",
        "title": "Tenant's Written Notice of Health/Safety Condition & Repair Request (§ 92.056)", "rule": "Tex. Prop. Code §§ 92.052, 92.056 (7-Day Window)", "party": "Tenant",
        "heading": "TENANT'S WRITTEN NOTICE OF CONDITION AFFECTING HEALTH OR SAFETY (§ 92.056)",
        "intro": "Pursuant to Tex. Prop. Code § 92.056, Tenant (who is current on rent) notifies Landlord in writing of a condition that materially affects the physical health or safety of an ordinary tenant and requests diligent repair within a reasonable time (presumed 7 days under § 92.056(d)). Send via Certified Mail, Return Receipt Requested to preserve a single-notice record.",
        "sections": [
            ("1. LANDLORD / PROPERTY MANAGER NAME, ADDRESS & PREMISES STREET ADDRESS", 75),
            ("2. DETAILED DESCRIPTION OF HEALTH OR SAFETY CONDITION & DATE FIRST DISCOVERED", 110),
            ("3. RENT CURRENT CONFIRMATION, ACCESS AVAILABILITY & CERTIFIED MAIL TRACKING NO.", 75),
        ],
        "checkboxes": [
            "Rent Is Current as of Notice Date (§ 92.056(b)(2))",
            "Sent via Certified Mail, Return Receipt Requested (§ 92.056(b)(3))",
            "Dated Photos / Video Preserved in Evidence Vault",
        ],
        "cos": False, "verification": False, "conference": False,
    },
    {
        "num": 12, "id": "tx_evict_12_security_deposit_demand_92_103", "track": "eviction", "category": "foundation", "station": "S06",
        "title": "Tenant's 30-Day Security Deposit Demand & Forwarding Address Notice (§ 92.103)", "rule": "Tex. Prop. Code §§ 92.103, 92.107, 92.109", "party": "Tenant",
        "heading": "WRITTEN FORWARDING ADDRESS & 30-DAY SECURITY DEPOSIT DEMAND (§§ 92.103, 92.109)",
        "intro": "Pursuant to Tex. Prop. Code §§ 92.103 and 92.107, Tenant provides written notice of Tenant's forwarding address and demands refund of the security deposit (or an itemized list of lawful deductions beyond normal wear and tear) within 30 days after surrender of the premises. Bad-faith retention triggers statutory liability of $100 + 3x the portion wrongfully withheld + reasonable attorney's fees (§ 92.109).",
        "sections": [
            ("1. FORMER PREMISES ADDRESS, MOVE-OUT / SURRENDER DATE & DEPOSIT AMOUNT PAID", 80),
            ("2. TENANT'S WRITTEN FORWARDING ADDRESS (Required Under § 92.107 to Start 30-Day Clock)", 80),
            ("3. DEMAND SUMMARY & CERTIFIED MAIL / DELIVERY DETAILS", 85),
        ],
        "checkboxes": [
            "Keys Surrendered & Move-Out Inspection Photos Saved",
            "Written Forwarding Address Provided to Landlord (§ 92.107)",
            "30 Days Elapsed Since Surrender + Forwarding Address (Bad-Faith Presumption § 92.109(d))",
        ],
        "cos": False, "verification": False, "conference": False,
    },
]


def get_library_42_spec(doc_id: str) -> dict[str, Any] | None:
    for d in LIBRARY_42:
        if d["id"] == doc_id:
            return d
    for d in FAMILY_TX_LIBRARY:
        if d["id"] == doc_id:
            return d
    for d in COLLECTION_TX_LIBRARY:
        if d["id"] == doc_id:
            return d
    for d in COLLECTION_BC_LIBRARY:
        if d["id"] == doc_id:
            return d
    for d in MUNICIPAL_TX_LIBRARY:
        if d["id"] == doc_id:
            return d
    for d in EVICTION_TX_LIBRARY:
        if d["id"] == doc_id:
            return d
    try:
        from cf2.cartridges.bc import BC_FORMS_LIBRARY
        for d in BC_FORMS_LIBRARY:
            if d["id"] == doc_id:
                return d
    except Exception:
        pass
    return None


def companions_for_motion(doc_id: str) -> list[str]:
    """Return required Texas judicial companion doc_ids that must accompany a motion for eFiling."""
    special: dict[str, list[str]] = {
        "tx_24_default_judgment": [
            "tx_10_military_status_affidavit",
            "tx_09_cert_last_known_address",
            "tx_17_proposed_judgment",
        ],
        "tx_23_substituted_service": ["tx_16_proposed_order"],
        "tx_29_traditional_msj": ["tx_16_proposed_order", "tx_15_notice_of_hearing"],
        "tx_30_no_evidence_msj": ["tx_16_proposed_order", "tx_15_notice_of_hearing"],
        "tx_31_jp_summary_disposition": ["tx_16_proposed_order", "tx_15_notice_of_hearing"],
        "tx_35_directed_verdict_jnov": ["tx_17_proposed_judgment", "tx_15_notice_of_hearing"],
        "tx_37_findings_of_fact": [],
        "tx_40_jp_appeal_bond": ["tx_04_statement_of_inability", "tx_13_certificate_of_service"],
        "tx_42_writ_execution_garnishment": ["tx_16_proposed_order"],
        "tx_fam_07_tro_application_affidavit": ["tx_fam_12_proposed_tro_order", "tx_15_notice_of_hearing"],
        "tx_evict_06_writ_of_reentry_lockout": ["tx_evict_07_proposed_writ_of_reentry"],
        "tx_evict_08_squatter_summary_disposition": ["tx_evict_09_proposed_summary_disposition_order"],
        "tx_crim_01_petition_for_expunction": ["tx_crim_02_order_of_expunction", "tx_02_civil_case_info_sheet", "tx_crim_09_expunction_notice_agency_list"],
        "tx_crim_03_petition_for_nondisclosure": ["tx_crim_04_order_of_nondisclosure", "tx_15_notice_of_hearing"],
    }
    if doc_id in special:
        return special[doc_id]
    spec = get_library_42_spec(doc_id)
    if not spec:
        return []
    if spec.get("category") in ("pleading_motions", "discovery_motions", "dispositive_pretrial", "trial_post_judgment") and not spec.get("judge_sig"):
        return ["tx_16_proposed_order", "tx_15_notice_of_hearing"]
    return []


def list_library_42_grouped(jurisdiction: str = "TX") -> list[dict[str, Any]]:
    jur = (jurisdiction or "TX").strip().upper()
    if jur == "BC":
        from cf2.cartridges.bc import BC_FORMS_LIBRARY
        source = BC_FORMS_LIBRARY
    else:
        source = LIBRARY_42
    out = []
    for cat in DRAWER_CATEGORIES:
        items = [
            {
                "num": d["num"],
                "id": d["id"],
                "title": d["title"],
                "rule_citation": d["rule"],
                "party_tag": d["party"],
                "station": d["station"],
                "tiers": ["supreme", "small_claims", "crt"] if jur == "BC" else tiers_for(d["id"]),
                "is_official_prescribed": d.get("is_official_prescribed", True),
                "official_form_url": d.get("official_form_url", ""),
                "pdf_url": f"/api/v2/library42/{d['id']}/pdf",
                "companions": [] if jur == "BC" else companions_for_motion(d["id"]),
                "bundle_zip_url": None if (jur == "BC" or not companions_for_motion(d["id"])) else f"/api/v2/library42/{d['id']}/bundle.zip",
            }
            for d in source
            if d["category"] == cat["id"]
        ]
        if items or jur == "TX":
            out.append({**cat, "templates": items})
    return out


_NEVER_PREFILL_FIELDS = {"decl_dob", "decl_ssn", "ssn", "dob", "account_no"}


def _add_text(page: fitz.Page, name: str, rect: fitz.Rect, multiline: bool = False, value: str = "", fontsize: float | None = None) -> None:
    w = fitz.Widget()
    w.field_type = fitz.PDF_WIDGET_TYPE_TEXT
    w.field_name = name
    w.rect = rect
    w.text_font = "TiRo"
    w.text_fontsize = fontsize if fontsize is not None else (10.0 if multiline else 10.5)
    w.border_color = (0.78, 0.78, 0.78) if multiline else (1.0, 1.0, 1.0)
    w.border_width = 0.5 if multiline else 0.0
    w.fill_color = (1.0, 1.0, 1.0)
    if multiline:
        w.field_flags = fitz.PDF_TX_FIELD_IS_MULTILINE
    else:
        page.draw_line((rect.x0, rect.y1), (rect.x1, rect.y1), color=(0.15, 0.15, 0.15), width=0.6)
    if value and name not in _NEVER_PREFILL_FIELDS:
        w.field_value = str(value)
    page.add_widget(w)


def _add_check(page: fitz.Page, name: str, x: float, y: float, checked: bool = False) -> None:
    w = fitz.Widget()
    w.field_type = fitz.PDF_WIDGET_TYPE_CHECKBOX
    w.field_name = name
    w.rect = fitz.Rect(x, y, x + 11, y + 11)
    w.border_color = (0.15, 0.15, 0.15)
    w.border_width = 0.8
    w.fill_color = (1.0, 1.0, 1.0)
    if checked:
        w.field_value = True
    page.add_widget(w)


def _pdf_safe(s: str) -> str:
    """Normalize Unicode punctuation that WinAnsi PDF base-14 fonts render as '?'."""
    return (
        str(s or "")
        .replace("\u2014", " - ")
        .replace("\u2013", "-")
        .replace("\u2264", "<=")
        .replace("\u2265", ">=")
        .replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2026", "...")
    )


def _footer(page: fitz.Page, num: int, rule: str, is_bc: bool = False, is_family: bool = False, track: str = "civil", page_num: int = 1) -> None:
    # Traditional centered page number + unobtrusive statutory template notice at bottom margin
    page.insert_textbox(
        fitz.Rect(72, 740, 540, 762),
        str(page_num),
        fontsize=10.0,
        fontname="tiro",
        color=(0.1, 0.1, 0.1),
        align=1,
    )
    trk = (track or ("family" if is_family else "civil")).lower()
    rule_clean = _pdf_safe(rule)
    if is_bc:
        txt = f"BC Supreme Court Drafting Worksheet ({rule_clean}) - NOT an Official Prescribed Form (BC Legal Profession Act, s. 15)"
    elif trk == "family" or is_family:
        txt = f"Texas Family Form #{num:02d} ({rule_clean}) - Blank Fillable Template (Tex. Gov't Code § 81.101(c))"
    elif trk == "municipal":
        txt = f"Texas Municipal / JP Form #{num:02d} ({rule_clean}) - Self-Help Template (Tex. Gov't Code § 81.101(c))"
    elif trk == "eviction":
        txt = f"Texas Housing & Eviction Form #{num:02d} ({rule_clean}) - Self-Help Template (Tex. Gov't Code § 81.101(c))"
    elif trk == "criminal":
        txt = f"Texas Criminal Form #{num:02d} ({rule_clean}) - Self-Help Template (Tex. Gov't Code § 81.101(c))"
    else:
        txt = f"Texas Civil Form #{num:02d} ({rule_clean}) - Blank Fillable Template (Tex. Gov't Code § 81.101(c))"
    page.insert_textbox(
        fitz.Rect(72, 764, 540, 780),
        txt,
        fontsize=7.2,
        fontname="tiro",
        color=(0.48, 0.48, 0.48),
        align=1,
    )


_STATE_VS_CRIMINAL_IDS = {
    "tx_crim_05_affidavit_of_indigency_counsel",
    "tx_crim_06_alr_hearing_request",
    "tx_crim_07_discovery_request_3914",
    "tx_crim_08_code_compliance_dismissal",
}

_AFFIDAVIT_STYLE_IDS = {
    "tx_04_statement_of_inability",
    "tx_10_military_status_affidavit",
    "tx_11_verification",
    "tx_12_unsworn_declaration",
    "tx_crim_05_affidavit_of_indigency_counsel",
    "tx_evict_06_writ_of_reentry_lockout",
    "tx_evict_08_squatter_summary_disposition",
    "tx_fam_07_tro_application_affidavit",
    "tx_mun_02_dsc_request_affidavit",
}


def generate_library_42_pdf(doc_id: str, prefill: dict[str, Any] | None = None) -> tuple[bytes, str]:
    """Generate a formal Texas court-formatted interactive AcroForm PDF (classic §-column caption)."""
    spec = get_library_42_spec(doc_id)
    if not spec:
        raise KeyError(f"Unknown Texas library document '{doc_id}'")

    pf = dict(prefill or {})
    def _pv(k: str) -> str:
        return str(pf.get(k) or "")
    def _pb(k: str) -> bool:
        return bool(pf.get(k))

    pdf = fitz.open()
    p1 = pdf.new_page(width=612, height=792)  # Standard 8.5 x 11 inch Letter (1-inch margins)
    m = 72.0

    is_bc = (spec.get("jurisdiction") or "TX").upper() == "BC"
    track_name = (spec.get("track") or "civil").lower()
    is_family = track_name == "family"
    is_municipal = track_name == "municipal"
    is_state_vs = is_municipal or (doc_id in _STATE_VS_CRIMINAL_IDS)
    is_affidavit = bool(spec.get("affidavit_header")) or (doc_id in _AFFIDAVIT_STYLE_IDS)

    def _new_page(current: fitz.Page) -> tuple[fitz.Page, float]:
        _footer(
            current,
            spec["num"],
            spec["rule"],
            is_bc=is_bc,
            is_family=is_family,
            track=track_name,
            page_num=len(pdf),
        )
        nxt = pdf.new_page(width=612, height=792)
        return nxt, 72.0

    if is_bc:
        # Flag 2 Honesty Banner: clearly label generated BC PDFs as Drafting Worksheets
        p1.draw_rect(fitz.Rect(m, 34, 540, 58), color=(0.75, 0.25, 0.1), fill=(1.0, 0.94, 0.88), width=1.0)
        p1.insert_textbox(
            fitz.Rect(m + 6, 38, 534, 56),
            "DRAFTING WORKSHEET — NOT AN OFFICIAL PRESCRIBED BCSC FORM (transfer to gov.bc.ca form before CSO filing)",
            fontsize=8.2,
            fontname="tibo",
            color=(0.65, 0.12, 0.05),
            align=1,
        )
        p1.insert_text((m, 78), "IN THE SUPREME COURT OF BRITISH COLUMBIA", fontsize=11.5, fontname="tibo")
        p1.insert_text((m, 102), "REGISTRY:", fontsize=10.5, fontname="tibo")
        _add_text(p1, "county_name", fitz.Rect(142, 89, 340, 106), value=_pv("county_name"))
        p1.insert_text((370, 102), "NO.:", fontsize=10.5, fontname="tibo")
        _add_text(p1, "cause_number", fitz.Rect(402, 89, 540, 106), value=_pv("cause_number"))
        p1.insert_text((m, 144), "PETITIONER:" if is_family else "PLAINTIFF:", fontsize=10.5, fontname="tibo")
        _add_text(p1, "plaintiff_name", fitz.Rect(148 if is_family else 140, 131, 355, 148), value=_pv("plaintiff_name"))
        p1.insert_text((m, 166), "RESPONDENT:" if is_family else "DEFENDANT:", fontsize=10.5, fontname="tibo")
        _add_text(p1, "defendant_name", fitz.Rect(156 if is_family else 150, 153, 355, 170), value=_pv("defendant_name"))
        title_top = 182.0
    else:
        # ── 1. Classic Authentic Texas Court §-Column Caption (black-on-white Times New Roman) ──
        # Centered Cause / Citation No.
        if is_municipal:
            p1.insert_text((196, 72), "CITATION / NO.", fontsize=10.5, fontname="tibo")
            _add_text(p1, "cause_number", fitz.Rect(284, 59, 418, 75), value=_pv("cause_number"))
        else:
            p1.insert_text((246, 72), "NO.", fontsize=10.5, fontname="tibo")
            _add_text(p1, "cause_number", fitz.Rect(272, 59, 398, 75), value=_pv("cause_number"))

        # Vertical § divider column down the center (x = 294)
        for sy in (98, 111, 124, 137, 150, 163):
            p1.insert_text((294, sy), "§", fontsize=10.5, fontname="tibo")

        # Left column (x = 72..282): Parties
        if is_state_vs:
            p1.insert_text((m, 100), "THE STATE OF TEXAS", fontsize=10.5, fontname="tibo")
            p1.insert_text((m, 124), "VS.", fontsize=10.0, fontname="tibo")
            _add_text(p1, "defendant_name", fitz.Rect(m, 137, 282, 153), value=_pv("defendant_name"))
            p1.insert_text((m, 163), "DEFENDANT", fontsize=8.5, fontname="tiro")
        else:
            _add_text(p1, "plaintiff_name", fitz.Rect(m, 86, 282, 102), value=_pv("plaintiff_name"))
            p1.insert_text((m, 112), "PETITIONER" if is_family else "PLAINTIFF", fontsize=8.5, fontname="tiro")
            p1.insert_text((m, 126), "VS.", fontsize=10.0, fontname="tibo")
            _add_text(p1, "defendant_name", fitz.Rect(m, 137, 282, 153), value=_pv("defendant_name"))
            p1.insert_text((m, 163), "RESPONDENT" if is_family else "DEFENDANT", fontsize=8.5, fontname="tiro")

        # Right column (x = 312..540): Court & County
        p1.insert_text((312, 100), "IN THE", fontsize=10.0, fontname="tibo")
        _add_text(p1, "court_name", fitz.Rect(350, 86, 540, 102), value=_pv("court_name"), fontsize=9.2)
        p1.insert_text((312, 124), "OF", fontsize=10.0, fontname="tibo")
        _add_text(p1, "county_name", fitz.Rect(312, 137, 444, 153), value=_pv("county_name"), fontsize=10.0)
        p1.insert_text((448, 150), "COUNTY, TEXAS", fontsize=10.0, fontname="tibo")
        title_top = 180.0

    # ── 2. Centered, Bold, ALL-CAPS, Underlined Document Title ──
    heading_txt = _pdf_safe(spec["heading"]).upper()
    intro_txt = _pdf_safe(spec["intro"])
    h_fs = 11.0 if len(heading_txt) > 54 else 12.0
    h_lines = 2 if fitz.get_text_length(heading_txt, fontname="tibo", fontsize=h_fs) > (540 - m) else 1
    h_box_h = 32.0 if h_lines > 1 else 20.0
    h_rem = p1.insert_textbox(fitz.Rect(m, title_top, 540, title_top + h_box_h), heading_txt, fontsize=h_fs, fontname="tibo", align=1)
    if h_rem < 0:
        h_box_h = 42.0
        p1.insert_textbox(fitz.Rect(m, title_top, 540, title_top + h_box_h), heading_txt, fontsize=10.2, fontname="tibo", align=1)
    # Crisp underline centered under the title (matching Texas court pleading style)
    if h_lines == 1:
        tw = min(fitz.get_text_length(heading_txt, fontname="tibo", fontsize=h_fs), 540 - m)
        ux0 = (612.0 - tw) / 2.0
        p1.draw_line((ux0, title_top + 15.5), (ux0 + tw, title_top + 15.5), color=(0.0, 0.0, 0.0), width=0.8)
    else:
        p1.draw_line((m + 24, title_top + h_box_h - 3.0), (540 - 24, title_top + h_box_h - 3.0), color=(0.0, 0.0, 0.0), width=0.8)

    y = title_top + h_box_h + 6.0

    # ── 2b. Classic Texas Affidavit Venue Block (THE STATE OF TEXAS § / COUNTY OF ___ §) ──
    if is_affidavit and not is_bc:
        p1.insert_text((m, y + 10), "THE STATE OF TEXAS", fontsize=10.0, fontname="tibo")
        p1.insert_text((246, y + 10), "§", fontsize=10.0, fontname="tibo")
        p1.insert_text((246, y + 22), "§", fontsize=10.0, fontname="tibo")
        p1.insert_text((m, y + 34), "COUNTY OF", fontsize=10.0, fontname="tibo")
        _add_text(p1, "affidavit_county", fitz.Rect(136, y + 21, 240, y + 37), value=_pv("county_name"))
        p1.insert_text((246, y + 34), "§", fontsize=10.0, fontname="tibo")
        y += 46.0

    # ── 2c. Indented Opening Paragraph ──
    intro_h = 46.0 if len(intro_txt) > 150 else 34.0
    i_rem = p1.insert_textbox(fitz.Rect(m, y, 540, y + intro_h), f"      {intro_txt}", fontsize=10.0, fontname="tiro", align=0)
    if i_rem < 0:
        intro_h = 58.0
        p1.insert_textbox(fitz.Rect(m, y, 540, y + intro_h), f"      {intro_txt}", fontsize=9.2, fontname="tiro", align=0)

    y = y + intro_h + 6.0
    cur_page = p1

    # ── 3. Concise Checkboxes ──
    if spec.get("checkboxes"):
        for idx, cb_label in enumerate(spec["checkboxes"]):
            if y > 708:
                cur_page, y = _new_page(cur_page)
            _add_check(cur_page, f"opt_{idx + 1}", m, y, checked=_pb(f"opt_{idx + 1}"))
            cur_page.insert_text((m + 18, y + 10), _pdf_safe(cb_label), fontsize=9.8, fontname="tiro")
            y += 17.5
        y += 5.0

    # ── 4. Formal Numbered Fillable Sections (wrapped headers; zero right-margin overflow) ──
    for idx, (sec_label, raw_h) in enumerate(spec["sections"], start=1):
        sec_clean = _pdf_safe(sec_label)
        est_lines = 2 if fitz.get_text_length(sec_clean, fontname="tibo", fontsize=9.5) > (540 - m) else 1
        lbl_h = 30.0 if est_lines > 1 else 16.0
        box_h = min(raw_h, 80)
        if y + lbl_h + box_h + 14 > 728:
            cur_page, y = _new_page(cur_page)
        rem = cur_page.insert_textbox(fitz.Rect(m, y, 540, y + lbl_h + 4), sec_clean, fontsize=9.5, fontname="tibo", align=0)
        if rem < 0:
            lbl_h += 14.0
            cur_page.insert_textbox(fitz.Rect(m, y, 540, y + lbl_h + 4), sec_clean, fontsize=8.8, fontname="tibo", align=0)
        y += lbl_h + 2.0
        _add_text(cur_page, f"section_{idx}", fitz.Rect(m, y, 540, y + box_h), multiline=True, value=_pdf_safe(_pv(f"section_{idx}")))
        y += box_h + 11.0

    # ── 5. Signature Block (Judge Presiding OR Right-Aligned TRCP 57 'Respectfully submitted,') ──
    if spec.get("judge_sig"):
        if y + 72 > 728:
            cur_page, y = _new_page(cur_page)
        cur_page.insert_text((m, y + 14), "SIGNED on this _____ day of ________________________, 20____.", fontsize=10.5, fontname="tiro")
        y += 46.0
        cur_page.draw_line((300, y), (540, y), color=(0.0, 0.0, 0.0), width=0.8)
        cur_page.insert_text((300, y + 14), "JUDGE PRESIDING", fontsize=10.5, fontname="tibo")
        y += 28.0
    else:
        if y + 96 > 728:
            cur_page, y = _new_page(cur_page)
        cur_page.insert_text((300, y + 10), "Respectfully submitted,", fontsize=10.2, fontname="tiro")
        y += 22.0
        cur_page.insert_text((300, y + 10), "/s/", fontsize=10.2, fontname="tibo")
        _add_text(cur_page, "sig_name", fitz.Rect(318, y - 2, 540, y + 14), value=_pv("sig_name"))
        y += 20.0
        cur_page.insert_text((300, y + 10), "Pro Se / Contact:", fontsize=9.0, fontname="tiro")
        _add_text(cur_page, "sig_address", fitz.Rect(300, y + 14, 540, y + 38), multiline=True, value=_pv("sig_address"), fontsize=8.8)
        y += 44.0
        cur_page.insert_text((300, y + 10), "Date:", fontsize=9.5, fontname="tibo")
        _add_text(cur_page, "sig_date", fitz.Rect(332, y - 2, 460, y + 13), value=_pv("sig_date"), fontsize=9.8)
        y += 24.0

    # ── 6. Verification / Sworn Declaration & Notary Jurat (CPRC § 132.001 + Notary Option) ──
    if spec.get("verification") and not spec.get("judge_sig"):
        ver_needed = 175.0 if spec.get("notary_jurat") else 130.0
        if y + ver_needed > 728:
            cur_page, y = _new_page(cur_page)
        cur_page.insert_textbox(
            fitz.Rect(m, y, 540, y + 22),
            "VERIFICATION / UNSWORN DECLARATION (CPRC § 132.001)",
            fontsize=10.5,
            fontname="tibo",
            align=1,
        )
        cur_page.draw_line((158, y + 15), (454, y + 15), color=(0.0, 0.0, 0.0), width=0.6)
        y += 22.0
        if not is_bc:
            cur_page.insert_text((m, y + 8), "THE STATE OF TEXAS", fontsize=9.2, fontname="tibo")
            cur_page.insert_text((210, y + 8), "§", fontsize=9.2, fontname="tibo")
            cur_page.insert_text((m, y + 20), "COUNTY OF ________________", fontsize=9.2, fontname="tibo")
            cur_page.insert_text((210, y + 20), "§", fontsize=9.2, fontname="tibo")
            y += 28.0
        cur_page.insert_text((m, y + 8), "My name is", fontsize=9.8, fontname="tiro")
        _add_text(cur_page, "decl_name", fitz.Rect(126, y - 4, 316, y + 11))
        cur_page.insert_text((322, y + 8), "DOB:", fontsize=9.8, fontname="tiro")
        _add_text(cur_page, "decl_dob", fitz.Rect(350, y - 4, 434, y + 11))
        y += 19.0
        cur_page.insert_text((m, y + 8), "Address:", fontsize=9.8, fontname="tiro")
        _add_text(cur_page, "decl_address", fitz.Rect(116, y - 4, 540, y + 11))
        y += 19.0
        cur_page.insert_text(
            (m, y + 8),
            "I declare under penalty of perjury that the foregoing statements are true and correct. Executed in:",
            fontsize=9.5,
            fontname="tiro",
        )
        y += 18.0
        _add_text(cur_page, "decl_county_date", fitz.Rect(m, y - 4, 340, y + 11))
        cur_page.insert_text((348, y + 8), "(County, State, Date)", fontsize=8.5, fontname="tiro")
        y += 20.0
        if spec.get("notary_jurat"):
            cur_page.insert_text(
                (m, y + 8),
                "OR NOTARY / CLERK JURAT: SUBSCRIBED AND SWORN TO BEFORE ME on this ____ day of ______________, 20____.",
                fontsize=8.8,
                fontname="tiro",
            )
            y += 24.0
            cur_page.draw_line((300, y), (540, y), color=(0.0, 0.0, 0.0), width=0.6)
            cur_page.insert_text((300, y + 11), "Notary Public / Municipal Court Clerk, State of Texas", fontsize=8.5, fontname="tiro")
            y += 18.0

    # ── 7. Certificate of Conference (TRCP 191.2) — ALWAYS rendered (flows to next page if needed) ──
    if spec.get("conference"):
        if y + 68 > 728:
            cur_page, y = _new_page(cur_page)
        cur_page.insert_textbox(
            fitz.Rect(m, y, 540, y + 22),
            "CERTIFICATE OF CONFERENCE (TRCP 191.2)",
            fontsize=10.2,
            fontname="tibo",
            align=1,
        )
        y += 18.0
        _add_text(cur_page, "cert_conference", fitz.Rect(m, y, 540, y + 36), multiline=True)
        y += 44.0

    # ── 8. Certificate of Service (TRCP 21a) — ALWAYS rendered (flows to next page if needed) ──
    if spec.get("cos"):
        if y + 80 > 728:
            cur_page, y = _new_page(cur_page)
        cur_page.insert_textbox(
            fitz.Rect(m, y, 540, y + 22),
            "CERTIFICATE OF SERVICE (TRCP 21a)",
            fontsize=10.2,
            fontname="tibo",
            align=1,
        )
        y += 19.0
        cur_page.insert_text((m, y + 8), "I certify that a true and correct copy of the foregoing was served on all parties/counsel of record via:", fontsize=9.5, fontname="tiro")
        y += 14.0
        for idx, method in enumerate(("eFileTexas", "Certified Mail", "Email", "Hand Delivery"), start=1):
            cx = m + (idx - 1) * 115
            _add_check(cur_page, f"cos_m_{idx}", cx, y)
            cur_page.insert_text((cx + 15, y + 10), method, fontsize=9.5, fontname="tiro")
        y += 18.0
        cur_page.insert_text((m, y + 10), "Date & Recipient:", fontsize=9.5, fontname="tiro")
        _add_text(cur_page, "cert_service", fitz.Rect(150, y - 2, 540, y + 13))

    _footer(cur_page, spec["num"], spec["rule"], is_bc=is_bc, is_family=is_family, track=track_name, page_num=len(pdf))
    if is_bc:
        filename = f"BC_{spec['num']:02d}_{spec['id'].split('_', 2)[-1]}_DraftingWorksheet.pdf"
    elif is_family:
        filename = f"TX_FAM_{spec['num']:02d}_{spec['id'].split('_', 3)[-1]}_Fillable.pdf"
    else:
        filename = f"TX_{spec['num']:02d}_{spec['id'].split('_', 2)[-1]}_Fillable.pdf"
    return pdf.tobytes(), filename
