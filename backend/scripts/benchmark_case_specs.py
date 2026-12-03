"""Six Authentic Famous Public-Record Benchmark Cases (1 per Proceeding Track x all 4 State Cartridges).

Each benchmark case models a 'perfectly prepared in advance' litigation file box across all 9
standardized courtroom sub-categories (01_Pleadings_and_Service through 09_Hearing_Judgment_and_Appeal),
complete with drop-in Photo & Voice/Audio/Video slots (`media_slots.json`) ready for real media swaps.
"""
from __future__ import annotations

from typing import Any

from scripts.benchmark_doc_builders import (
    BRASS,
    CRIMSON,
    EMERALD,
    NAVY,
    build_annotated_diagram_png,
    build_court_pleading_pdf,
    build_exhibit_doc_pdf,
    build_placeholder_mp3,
)


def get_all_six_benchmarks() -> list[dict[str, Any]]:
    return [
        _case_1_civil_defense_pennzoil_tx(),
        _case_2_civil_plaintiff_liebeck_univ(),
        _case_3_business_oracle_fed(),
        _case_4_family_marvin_ca(),
        _case_5_criminal_collins_univ(),
        _case_6_admin_henderson_va(),
    ]


def _case_1_civil_defense_pennzoil_tx() -> dict[str, Any]:
    return {
        "slug": "01_civil_defense_pennzoil_tx",
        "proceeding_type": "civil_defense",
        "jurisdiction_id": "tx_trcp",
        "case_number": "84-05905",
        "title": "Pennzoil Company v. Texaco Inc.",
        "plaintiff_name": "Pennzoil Company",
        "defendant_name": "Texaco Inc.",
        "court_name": "151st Judicial District Court of Harris County, Texas",
        "judge_name": "Hon. Solomon Casseb, Jr.",
        "courtroom_info": "Harris County Civil Courthouse, Houston, TX",
        "served_date_iso": "1984-02-08",
        "judgment_date_iso": "1985-12-10",
        "answer_filed": True,
        "discovery_open": True,
        "jury_demand_filed": True,
        "judgment_entered": True,
        "primary_template": "original_answer",
        "receipt": {
            "filing_title": "Defendant Texaco Inc.'s Original Answer (TRCP 92/94)",
            "portal_name": "eFileTexas.gov (Harris County District Clerk)",
            "envelope_number": "TX-HARRIS-84-05905-ANS",
            "milestone_flag": "answer_filed",
        },
        "juror_notes": [
            ("kept", "none", "Petroleum accountant -- confirmed ability to follow Texas contract-formation charge"),
            ("struck", "peremptory", "Prior consulting relationship with Houston oil-field supplier"),
            ("kept", "none", "Public school administrator -- impartial"),
            ("kept", "none", "Logistics supervisor -- clear on preponderance burden"),
            ("struck", "for_cause", "Stated any handshake deal is automatically binding regardless of board terms"),
            ("kept", "none", "Retired engineer -- attentive to written documents"),
        ],
        "timeline": [
            ("1984-01-03", "Getty Oil Board Approves Pennzoil Memorandum of Agreement", "Signed $112.50/share Memorandum of Agreement subject to definitive transaction agreement.", "EX-001"),
            ("1984-01-06", "Texaco Executes Merger Agreement With Getty Oil", "Texaco agrees to acquire Getty Oil at $128.00/share (~$10.1B total).", "EX-003"),
            ("1984-02-08", "Pennzoil Original Petition Filed & Served in Harris County", "Alleged tortious interference with Getty Oil contract seeking $7.53B actual + $3.0B punitive damages.", "EX-001"),
            ("1984-03-05", "Texaco Original Answer & Affirmative Defenses Filed", "Filed under Tex. R. Civ. P. 92 & 94 denying existence of a binding final contract.", "EX-002"),
            ("1985-11-19", "Harris County Jury Verdict Returned", "Jury awarded $7.53B actual damages and $3.0B punitive damages ($10.53B total).", "EX-004"),
            ("1985-12-10", "Final Trial Court Judgment Entered", "151st District Court entered judgment triggering Texas appellate bond & appeal deadlines.", "EX-009"),
            ("1987-04-06", "U.S. Supreme Court Decision (481 U.S. 1)", "Reversed federal injunction against Texas supersedeas bond rules (Younger abstention).", "EX-009"),
        ],
        "files": [
            (
                "01_Pleadings_and_Service/01_Pennzoil_Original_Petition_1984-02-08.pdf",
                build_court_pleading_pdf(
                    court_header="In the 151st Judicial District Court of Harris County, Texas",
                    cause_number="84-05905",
                    party_a="Pennzoil Company",
                    party_a_role="Plaintiff",
                    party_b="Texaco Inc.",
                    party_b_role="Defendant",
                    doc_title="Plaintiff's Original Petition for Tortious Interference",
                    filing_stamp="FILED\n1984-02-08 09:42 AM\nHarris County District Clerk\nServed: 1984-02-08",
                    tx_section_marks=True,
                    sections=[
                        ("I. Discovery Control & Parties", [
                            "Plaintiff Pennzoil Company brings this action against Defendant Texaco Inc. for tortious interference with a binding contract entered on 1984-01-03 with Getty Oil Company, the Sarah C. Getty Trust, and the J. Paul Getty Museum.",
                        ]),
                        ("II. Factual Allegations & Damages Claimed", [
                            "On 1984-01-03, Getty Oil's Board approved Pennzoil's Memorandum of Agreement at $112.50 per share and issued a joint press release on 1984-01-04 announcing an agreement in principle.",
                            "Plaintiff alleges that Defendant induced Getty Oil to breach that contract on 1984-01-06 by offering $128.00 per share, causing actual replacement-reserve damages of $7,530,000,000.00 plus punitive damages of $3,000,000,000.00.",
                            "Petition explicitly references unproduced internal Texaco board witness statement notes and investment-banker inspection report valuations prepared prior to 1984-01-06.",
                        ]),
                    ],
                    signature_lines=["Respectfully submitted,", "/s/ Counsel for Plaintiff (Public Record Summary)", "Houston, Texas | Date: 1984-02-08"],
                ),
            ),
            (
                "01_Pleadings_and_Service/02_Texaco_Original_Answer_TRCP92_1984-03-05.pdf",
                build_court_pleading_pdf(
                    court_header="In the 151st Judicial District Court of Harris County, Texas",
                    cause_number="84-05905",
                    party_a="Pennzoil Company",
                    party_a_role="Plaintiff",
                    party_b="Texaco Inc.",
                    party_b_role="Defendant",
                    doc_title="Defendant Texaco Inc.'s Original Answer and Affirmative Defenses",
                    filing_stamp="FILED\n1984-03-05 10:00 AM\nHarris County District Clerk\nTRCP 92 / TRCP 94",
                    tx_section_marks=True,
                    sections=[
                        ("I. General Denial (Tex. R. Civ. P. 92)", [
                            "Pursuant to Rule 92 of the Texas Rules of Civil Procedure, Defendant Texaco Inc. enters a general denial and demands strict proof of every material allegation.",
                        ]),
                        ("II. Affirmative Defenses & Factual Discrepancies (Tex. R. Civ. P. 94)", [
                            "Defendant disputes Plaintiff's $7,530,000,000.00 actual damages claim on 1984-02-08 and asserts $0.00 liability because the 1984-01-03 Memorandum of Agreement expressly remained 'subject to execution of a definitive Merger Agreement.'",
                            "Contradicts Plaintiff's assertion that Getty Oil's board intended to be legally bound before definitive closing documents were signed; references Getty Board minutes and New York contract law.",
                        ]),
                    ],
                    signature_lines=["Respectfully submitted,", "/s/ Counsel for Defendant Texaco Inc.", "Date: 1984-03-05"],
                ),
            ),
            (
                "03_Core_Documentary_Proof/03_Getty_Board_Minutes_and_Press_Release_1984-01-04.pdf",
                build_exhibit_doc_pdf(
                    banner="CORPORATE RECORD EXHIBIT -- GETTY OIL BOARD SUMMARY & PRESS RELEASE",
                    subheader="Public Record Summary | Cause No. 84-05905 (Harris County, TX)",
                    metadata_rows=[
                        ("Document Date", "1984-01-04"),
                        ("Source", "Getty Oil Company Corporate Secretary / Joint Press Release"),
                        ("Key Figures", "$112.50/share Pennzoil Proposal vs. $128.00/share Texaco Merger"),
                    ],
                    body_paragraphs=[
                        "On 1984-01-04, Getty Oil Company and Pennzoil Company issued a press release stating they had 'agreed in principle' to a transaction at $112.50 per share, expressly 'subject to execution of a definitive Merger Agreement, approval by the stockholders of Getty Oil and completion of various governmental filing and waiting-period requirements.'",
                        "On 1984-01-06, Texaco Inc. executed a binding definitive Merger Agreement at $128.00 per share (approximately $10,100,000,000.00) with indemnification provisions. Corporate secretary minutes reference an unproduced financial payment ledger and fairness opinion audit record.",
                    ],
                ),
            ),
            (
                "03_Core_Documentary_Proof/04_Damages_and_Bond_Valuation_Ledger.csv",
                (
                    "Date,Event,Party_Position,Amount_USD,Source_Ref\n"
                    "1984-01-03,Pennzoil MOA Proposal,Pennzoil Per-Share Valuation,$112.50,Getty Press Release\n"
                    "1984-01-06,Texaco Merger Agreement,Texaco Acquisition Value,$10100000000.00,Definitive Agreement\n"
                    "1984-02-08,Original Petition,Pennzoil Actual Damages Claim,$7530000000.00,Petition Sec II\n"
                    "1984-03-05,Texaco Answer,Texaco Asserted Liability,$0.00,TRCP 92/94 Answer\n"
                    "1985-11-19,Harris County Jury Verdict,Total Jury Award,$10530000000.00,Jury Charge\n"
                    "1987-02-12,Texas Court of Appeals Remittitur,Reduced Punitive Portion,$1000000000.00,729 S.W.2d 768\n"
                ).encode("utf-8"),
            ),
            (
                "03_Core_Documentary_Proof/05_Escrow_Wire_Transfer_PII_Trap_1984-01-06.pdf",
                build_exhibit_doc_pdf(
                    banner="BANK ESCROW WIRE VOUCHER -- SYNTHETIC TRCP 21c PII SHIELD TEST",
                    subheader="Synthetic PII inserted solely to verify automatic REDACTED_FOR_FILING scrubbing",
                    metadata_rows=[
                        ("Transfer Date", "1984-01-06"),
                        ("Escrow Fee", "$25,000.00"),
                        ("Authorized Signer SSN (Synthetic)", "123-45-6789"),
                        ("Wire Account / Card (Synthetic)", "4532-1122-3344-5566"),
                    ],
                    body_paragraphs=[
                        "Synthetic Signer DOB: 04/19/1942. Under Tex. R. Civ. P. 21c, sensitive personal data must be permanently redacted before public e-filing while keeping the original sealed vault copy byte-identical.",
                    ],
                ),
            ),
            (
                "04_Photos_and_Visual_Proof/06_Deal_Timeline_and_Share_Price_Diagram_Undated.png",
                build_annotated_diagram_png(
                    title="VISUAL EXHIBIT SLOT [PHOTO_01] -- GETTY / PENNZOIL / TEXACO DEAL MAP",
                    subtitle="Swap with real courtroom visual / press-release scan (kept intentionally undated to prove zero date invention)",
                    boxes=[
                        (40, 110, 240, 260, "PENNZOIL MOA\n$112.50 / Share\n'Agreement in Principle'\n(Subject to Definitive Doc)", BRASS),
                        (275, 110, 485, 260, "TEXACO MERGER\n$128.00 / Share\nSigned Definitive\nMerger Agreement", EMERALD),
                        (520, 110, 720, 260, "HARRIS COUNTY JURY\n$7.53B Actual\n+ $3.00B Punitive\n($10.53B Verdict)", CRIMSON),
                    ],
                    callouts=[
                        "PHOTO SLOT READY: Replace this file with high-res scan of signed MOA or courtroom chart.",
                        "Intentionally undated visual exhibit to verify CourtForge never fabricates today's date.",
                    ],
                ),
            ),
            (
                "05_Voice_Audio_and_Video_Proof/07_Boardroom_Deposition_Audio_Clip.mp3",
                build_placeholder_mp3("PENNZOIL_V_TEXACO_DEPOSITION_VOICE_SLOT_01"),
            ),
            (
                "05_Voice_Audio_and_Video_Proof/08_Deposition_Audio_Transcript_1985-08-14.pdf",
                build_exhibit_doc_pdf(
                    banner="CERTIFIED TRANSCRIPT EXCERPT -- PAIRED WITH VOICE SLOT [EX-007]",
                    subheader="Authenticated Written Transcript Accompanying Audio/Video Media Exhibit",
                    metadata_rows=[
                        ("Deposition Date", "1985-08-14"),
                        ("Linked Audio Exhibit", "07_Boardroom_Deposition_Audio_Clip.mp3"),
                        ("Authentication Rule", "Tex. R. Evid. 901(a) / Certified Reporter Verification"),
                    ],
                    body_paragraphs=[
                        "Q: Did the Getty Board resolution adopted on January 3, 1984 authorize execution without a definitive merger agreement?",
                        "A: The press release explicitly stated the arrangement was subject to execution of a definitive merger agreement and board-approved documentation.",
                        "[END EXCERPT -- Replace paired .mp3 with real voice recording when ready.]",
                    ],
                ),
            ),
            (
                "09_Hearing_Judgment_and_Appeal/09_Texas_Judgment_and_Appellate_Record_1985-12-10.pdf",
                build_exhibit_doc_pdf(
                    banner="FINAL JUDGMENT & APPELLATE HISTORY SUMMARY (TEX. R. APP. P. 26.1)",
                    subheader="151st District Court Judgment (1985-12-10) -> 1st Court of Appeals (729 S.W.2d 768) -> SCOTUS (481 U.S. 1)",
                    metadata_rows=[
                        ("Judgment Entry Date", "1985-12-10"),
                        ("Trial Verdict Amount", "$10,530,000,000.00 (remitted by $2B punitive on appeal)"),
                        ("SCOTUS Decision Date", "1987-04-06 (Pennzoil Co. v. Texaco Inc., 481 U.S. 1)"),
                    ],
                    body_paragraphs=[
                        "Final judgment entered on 1985-12-10 in Cause No. 84-05905. Under Tex. R. App. P. 26.1, notice of appeal deadline calculates strictly from judgment entry date.",
                        "On 1987-02-12, the Texas First Court of Appeals affirmed liability and actual damages while remitting $2B of punitive damages. On 1987-04-06, the U.S. Supreme Court reversed the federal district court injunction against Texas's supersedeas bond statute.",
                    ],
                ),
            ),
        ],
        "large_media": {
            "filename": "10_Trial_Video_Deposition_Full_280MB.mp4",
            "mime_type": "video/mp4",
            "size_bytes": 280 * 1024 * 1024,
            "event_date": "1985-08-14",
            "slot_desc": "Full-length video deposition (sealed locally via SHA-256 without cloud upload bloat)",
        },
        "media_slots": [
            {"slot": "PHOTO_01", "path": "04_Photos_and_Visual_Proof/06_Deal_Timeline_and_Share_Price_Diagram_Undated.png", "kind": "photo", "status": "placeholder_ready", "replace_with": "Scan of signed 1984-01-03 Getty Memorandum of Agreement or courtroom board"},
            {"slot": "VOICE_01", "path": "05_Voice_Audio_and_Video_Proof/07_Boardroom_Deposition_Audio_Clip.mp3", "kind": "audio", "paired_transcript": "05_Voice_Audio_and_Video_Proof/08_Deposition_Audio_Transcript_1985-08-14.pdf", "status": "placeholder_ready", "replace_with": "Real voice clip / oral reading of key boardroom testimony"},
            {"slot": "VIDEO_01", "path": "10_Trial_Video_Deposition_Full_280MB.mp4", "kind": "local_video_sha256", "status": "local_manifest_receipt", "replace_with": "Any >25 MB local video file hashed in-browser via SHA-256"},
        ],
    }


def _case_2_civil_plaintiff_liebeck_univ() -> dict[str, Any]:
    return {
        "slug": "02_civil_plaintiff_liebeck_univ",
        "proceeding_type": "civil_plaintiff",
        "jurisdiction_id": "us_univ",
        "case_number": "CV-93-02419",
        "title": "Stella Liebeck v. McDonald's Restaurants, P.T.S., Inc.",
        "plaintiff_name": "Stella Liebeck",
        "defendant_name": "McDonald's Restaurants, P.T.S., Inc.",
        "court_name": "Second Judicial District Court, Bernalillo County, New Mexico",
        "judge_name": "Hon. Robert H. Scott",
        "courtroom_info": "Bernalillo County Courthouse, Albuquerque, NM",
        "served_date_iso": "1993-03-12",
        "judgment_date_iso": "1994-09-14",
        "answer_filed": True,
        "discovery_open": True,
        "jury_demand_filed": True,
        "judgment_entered": True,
        "primary_template": "original_petition",
        "receipt": {
            "filing_title": "Plaintiff Stella Liebeck's Civil Complaint for Personal Injury",
            "portal_name": "Second Judicial District Court Clerk (Bernalillo County, NM)",
            "envelope_number": "NM-CV-93-02419-CMP",
            "milestone_flag": "answer_filed",
        },
        "juror_notes": [
            ("kept", "none", "Nurse -- understands third-degree scald severity objectively"),
            ("struck", "peremptory", "Stated punitive damages should never be awarded in any case"),
            ("kept", "none", "Restaurant inspector -- familiar with commercial holding temperatures"),
            ("kept", "none", "Retired postal worker -- fair on comparative fault"),
            ("struck", "for_cause", "Expressed fixed bias against personal injury plaintiffs"),
            ("kept", "none", "Accountant -- focused on itemized hospital billing"),
        ],
        "timeline": [
            ("1992-02-27", "Drive-Thru Coffee Scald Incident in Albuquerque", "79-year-old Plaintiff suffered third-degree burns over 6% of body from 180-190 deg F coffee.", "EX-001"),
            ("1992-03-06", "Hospital Skin-Graft Surgery & 8-Day Inpatient Admission", "Itemized medical expenses reached ~$10,500 initial + ongoing care (~$20,000 total demand).", "EX-004"),
            ("1992-08-18", "Pre-Suit Settlement Demand ($20,000) vs. Counteroffer ($800)", "Plaintiff offered to settle strictly for $20,000 medical costs; Defendant offered only $800.", "EX-002"),
            ("1993-03-12", "Civil Complaint Filed & Served (No. CV-93-02419)", "Filed product liability & failure-to-warn claim after Defendant refused medical-cost settlement.", "EX-001"),
            ("1994-08-18", "Jury Verdict Returned (80% / 20% Comparative Fault)", "Jury awarded $200,000 compensatory (reduced to $160,000) + $2.7M punitive (2 days coffee sales).", "EX-004"),
            ("1994-09-14", "Trial Court Post-Trial Remittitur Order Entered", "Judge Scott reduced punitive damages to $480,000 (3x compensatory); total judgment $640,000.", "EX-009"),
        ],
        "files": [
            (
                "01_Pleadings_and_Service/01_Liebeck_Civil_Complaint_1993-03-12.pdf",
                build_court_pleading_pdf(
                    court_header="State of New Mexico, County of Bernalillo, Second Judicial District Court",
                    cause_number="CV-93-02419",
                    party_a="Stella Liebeck",
                    party_a_role="Plaintiff",
                    party_b="McDonald's Restaurants, P.T.S., Inc.",
                    party_b_role="Defendant",
                    doc_title="Complaint for Strict Product Liability and Negligence",
                    filing_stamp="FILED\n1993-03-12 11:15 AM\nBernalillo County District Clerk\nServed: 1993-03-12",
                    sections=[
                        ("I. Incident & Injury Summary", [
                            "On 1992-02-27, Plaintiff Stella Liebeck purchased a cup of coffee at Defendant's drive-thru in Albuquerque, NM. While parked in a stationary vehicle, coffee held at 180 to 190 deg F spilled onto Plaintiff's lap, causing third-degree burns requiring skin-graft surgery and an eight-day hospitalization.",
                        ]),
                        ("II. Prior Knowledge, Discovery Notice & Medical Costs", [
                            "Plaintiff incurred documented medical and post-operative expenses totaling $20,000.00. Prior to suit, Plaintiff offered to settle strictly for $20,000.00 in medical expenses; Defendant counteroffered only $800.00.",
                            "Complaint explicitly seeks production of Defendant's internal quality-control inspection report, store equipment maintenance log, and records of over 700 prior customer burn complaints.",
                        ]),
                    ],
                    signature_lines=["Respectfully submitted,", "/s/ Counsel for Plaintiff Stella Liebeck", "Albuquerque, NM | Date: 1993-03-12"],
                ),
            ),
            (
                "03_Core_Documentary_Proof/02_Settlement_Demand_and_800_Counteroffer_1992-08-18.pdf",
                build_exhibit_doc_pdf(
                    banner="CORRESPONDENCE EXHIBIT -- PRE-SUIT DEMAND VS. COUNTEROFFER",
                    subheader="Public Record Summary | No. CV-93-02419 (Bernalillo County, NM)",
                    metadata_rows=[
                        ("Correspondence Date", "1992-08-18"),
                        ("Plaintiff Medical Demand", "$20,000.00 (actual + anticipated hospital & daughter lost wages)"),
                        ("Defendant Offer", "$800.00 (refused medical-cost reimbursement)"),
                    ],
                    body_paragraphs=[
                        "Plaintiff's written letter dated 1992-08-18 documented third-degree burns from the 1992-02-27 incident and offered full settlement for $20,000.00 to cover medical bills and caretaking losses.",
                        "Defendant's written response disputed liability for the 1992-02-27 scald, asserting coffee temperature was safe and offering $800.00 -- directly contradicting Defendant's own Operations & Training Manual requiring 180-190 deg F holding temperature despite known third-degree burn hazards within 2 to 7 seconds.",
                    ],
                ),
            ),
            (
                "03_Core_Documentary_Proof/03_Operations_Manual_Temp_Spec_1992-02-27.pdf",
                build_exhibit_doc_pdf(
                    banner="DISCOVERY EXHIBIT -- OPERATIONS & TRAINING MANUAL EXCERPT",
                    subheader="Commercial Coffee Holding Temperature Specification & Prior Claims Summary",
                    metadata_rows=[
                        ("Effective Date", "1992-02-27"),
                        ("Mandated Holding Temp", "180 deg F to 190 deg F (versus 135-140 deg F home/competitor average)"),
                        ("Prior Burn Claims Admitted", "700+ documented customer scald complaints over preceding decade"),
                    ],
                    body_paragraphs=[
                        "Defendant's Operations Manual mandated holding brewed coffee between 180 and 190 deg F. Medical burn experts established that liquid at 190 deg F causes full-thickness third-degree burns in 2 to 7 seconds.",
                        "Internal quality assurance testimony confirmed awareness of over 700 prior burn claims and referenced an unproduced corporate risk witness statement and regional safety audit record.",
                    ],
                ),
            ),
            (
                "03_Core_Documentary_Proof/04_Medical_Billing_and_Verdict_Ledger.csv",
                (
                    "Date,Category,Item_Description,Amount_USD,Status\n"
                    "1992-02-27,Emergency Care,Initial Burn Unit & Debridement,$10500.00,Documented\n"
                    "1992-08-18,Pre-Suit Settlement,Plaintiff Medical-Cost Demand,$20000.00,Rejected\n"
                    "1992-08-18,Pre-Suit Settlement,Defendant Counteroffer,$800.00,Disputed\n"
                    "1994-08-18,Jury Verdict,Compensatory Award (Net 80% Fault),$160000.00,Verdict\n"
                    "1994-08-18,Jury Verdict,Initial Punitive Award (2 Days Coffee Sales),$2700000.00,Verdict\n"
                    "1994-09-14,Remittitur Order,Court-Reduced Final Judgment,$640000.00,Order Entered\n"
                ).encode("utf-8"),
            ),
            (
                "03_Core_Documentary_Proof/05_Hospital_Billing_PII_Shield_Test_1992-03-06.pdf",
                build_exhibit_doc_pdf(
                    banner="HOSPITAL INTAKE & BILLING SUMMARY -- SYNTHETIC PII REDACTION TEST",
                    subheader="Synthetic identifiers used solely to verify REDACTED_FOR_FILING privacy shield",
                    metadata_rows=[
                        ("Discharge Date", "1992-03-06"),
                        ("Billed Amount", "$10,500.00"),
                        ("Patient SSN (Synthetic)", "123-45-6789"),
                        ("Insurance Card No. (Synthetic)", "4532-1122-3344-5566"),
                    ],
                    body_paragraphs=[
                        "Synthetic Patient DOB: 12/14/1912. CourtForge must permanently blackout SSN, card digits, and DOB in the E-File Envelope copy while keeping this original vault file untouched.",
                    ],
                ),
            ),
            (
                "04_Photos_and_Visual_Proof/06_Temperature_Scald_Curve_Diagram_Undated.png",
                build_annotated_diagram_png(
                    title="VISUAL EXHIBIT SLOT [PHOTO_01] -- COMMERCIAL SCALD TEMPERATURE COMPARISON",
                    subtitle="Swap with real injury / drive-thru / thermometer photos (intentionally undated to verify zero date invention)",
                    boxes=[
                        (40, 110, 240, 260, "HOME / COMPETITORS\n135 - 140 deg F\nSafe Drinking Range\n(>20 sec to scald)", EMERALD),
                        (275, 110, 485, 260, "OPERATIONS MANUAL\n180 - 190 deg F\n3rd-Degree Burns\nin 2 - 7 Seconds", CRIMSON),
                        (520, 110, 720, 260, "DISCOVERY RECORD\n700+ Prior Scald\nComplaints Known\nBefore 1992-02-27", BRASS),
                    ],
                    callouts=[
                        "PHOTO SLOT READY: Drop real scene / cup / warning-label photos here.",
                        "Intentionally undated PNG proving CourtForge extracts 0 dates and never fabricates today's date.",
                    ],
                ),
            ),
            (
                "05_Voice_Audio_and_Video_Proof/07_Claimant_Recorded_Statement_Audio.mp3",
                build_placeholder_mp3("LIEBECK_V_MCDONALDS_VOICE_STATEMENT_SLOT_01"),
            ),
            (
                "05_Voice_Audio_and_Video_Proof/08_Recorded_Statement_Transcript_1992-03-10.pdf",
                build_exhibit_doc_pdf(
                    banner="WRITTEN TRANSCRIPT -- PAIRED WITH VOICE SLOT [EX-007]",
                    subheader="Authenticated Transcript of Recorded Claimant Statement",
                    metadata_rows=[
                        ("Recording Date", "1992-03-10"),
                        ("Linked Audio Exhibit", "07_Claimant_Recorded_Statement_Audio.mp3"),
                        ("Authentication Note", "[NOT SOURCED FOR THIS STATE] -- Verify NM Rule 11-901"),
                    ],
                    body_paragraphs=[
                        "SPEAKER: The car was completely parked in a parking space when I tried to remove the lid to add cream and sugar. There was no warning that the coffee was hot enough to cause third-degree burns instantly.",
                        "[END TRANSCRIPT -- Replace paired .mp3 with real voice file when ready.]",
                    ],
                ),
            ),
            (
                "09_Hearing_Judgment_and_Appeal/09_Post_Trial_Remittitur_Order_1994-09-14.pdf",
                build_exhibit_doc_pdf(
                    banner="POST-TRIAL REMITTITUR ORDER & APPEAL NOTICE RECORD",
                    subheader="Second Judicial District Court, Bernalillo County, NM | No. CV-93-02419",
                    metadata_rows=[
                        ("Order Entry Date", "1994-09-14"),
                        ("Final Reduced Judgment", "$640,000.00 ($160,000 compensatory + $480,000 punitive)"),
                        ("Universal Fallback Test", "NM cartridge [NOT SOURCED] -- verifies zero invented deadlines"),
                    ],
                    body_paragraphs=[
                        "Entered 1994-09-14: Trial court found Defendant's conduct reckless and callous, reduced punitive damages from $2,700,000.00 to $480,000.00 (3x net compensatory damages), and entered final judgment of $640,000.00. Parties subsequently reached confidential settlement while appeal was pending.",
                    ],
                ),
            ),
        ],
        "large_media": {
            "filename": "10_Medical_Expert_Video_Deposition_190MB.mp4",
            "mime_type": "video/mp4",
            "size_bytes": 190 * 1024 * 1024,
            "event_date": "1994-06-22",
            "slot_desc": "Burn surgeon video deposition (sealed locally via SHA-256 without cloud upload)",
        },
        "media_slots": [
            {"slot": "PHOTO_01", "path": "04_Photos_and_Visual_Proof/06_Temperature_Scald_Curve_Diagram_Undated.png", "kind": "photo", "status": "placeholder_ready", "replace_with": "Real cup/lid/thermometer/scene photo"},
            {"slot": "VOICE_01", "path": "05_Voice_Audio_and_Video_Proof/07_Claimant_Recorded_Statement_Audio.mp3", "kind": "audio", "paired_transcript": "05_Voice_Audio_and_Video_Proof/08_Recorded_Statement_Transcript_1992-03-10.pdf", "status": "placeholder_ready", "replace_with": "Real voice statement / 911 audio clip"},
            {"slot": "VIDEO_01", "path": "10_Medical_Expert_Video_Deposition_190MB.mp4", "kind": "local_video_sha256", "status": "local_manifest_receipt", "replace_with": "Any >25 MB expert video deposition hashed locally"},
        ],
    }


def _case_3_business_oracle_fed() -> dict[str, Any]:
    return {
        "slug": "03_business_oracle_fed",
        "proceeding_type": "business_litigation",
        "jurisdiction_id": "fed_frcp",
        "case_number": "3:10-cv-03561-WHA",
        "title": "Oracle America, Inc. v. Google Inc.",
        "plaintiff_name": "Oracle America, Inc.",
        "defendant_name": "Google Inc.",
        "court_name": "United States District Court, Northern District of California",
        "judge_name": "Hon. William Alsup",
        "courtroom_info": "Courtroom 8, 19th Floor, San Francisco, CA",
        "served_date_iso": "2010-08-12",
        "judgment_date_iso": "2016-06-08",
        "answer_filed": True,
        "discovery_open": True,
        "jury_demand_filed": True,
        "judgment_entered": True,
        "primary_template": "original_answer",
        "receipt": {
            "filing_title": "Defendant Google Inc.'s Answer and Affirmative Defenses (FRCP 8(b))",
            "portal_name": "PACER / CM-ECF (N.D. Cal.)",
            "envelope_number": "ECF-DOC-32-20101004",
            "milestone_flag": "answer_filed",
        },
        "juror_notes": [
            ("kept", "none", "Software engineer -- confirmed impartiality on fair use"),
            ("struck", "peremptory", "Prior employment ties to enterprise database vendor"),
            ("kept", "none", "Retired teacher -- clear on burden of proof"),
            ("kept", "none", "Small business owner -- neutral"),
            ("struck", "for_cause", "Expressed inability to follow fair-use jury instruction"),
            ("kept", "none", "Healthcare analyst -- fair and attentive"),
        ],
        "timeline": [
            ("2010-08-06", "Lindholm Internal Engineering Email", "Discussed technical alternatives & Java licensing prior to suit.", "EX-003"),
            ("2010-08-12", "Oracle Complaint Filed & Served (N.D. Cal.)", "Alleged infringement of 37 Java SE API packages; initial $6.1B estimate.", "EX-001"),
            ("2010-10-04", "Google FRCP 8(b) Answer & Fair Use Defense Filed", "Specific denials under FRCP 8(b) + 17 U.S.C. 107 Fair Use defense.", "EX-002"),
            ("2012-05-31", "Trial 1 District Court Copyright Order", "Judge Alsup ruled API structure non-copyrightable (reversed by Fed. Cir. 2014).", "EX-004"),
            ("2016-05-26", "Trial 2 Unanimous Jury Fair Use Verdict", "Jury found fair use ($0.00 damages vs. $8.8B revised claim).", "EX-004"),
            ("2016-06-08", "District Court Final Judgment Entered", "Triggered 30-day Federal appellate deadline under Fed. R. App. P. 4(a)(1)(A).", "EX-009"),
            ("2021-04-05", "U.S. Supreme Court Final Opinion (593 U.S. 1)", "6-2 Fair Use holding reversing Federal Circuit.", "EX-009"),
        ],
        "files": [
            (
                "01_Pleadings_and_Service/01_Oracle_Complaint_2010-08-12.pdf",
                build_court_pleading_pdf(
                    court_header="United States District Court for the Northern District of California",
                    cause_number="3:10-cv-03561-WHA",
                    party_a="Oracle America, Inc.",
                    party_a_role="Plaintiff",
                    party_b="Google Inc.",
                    party_b_role="Defendant",
                    doc_title="Complaint for Patent and Copyright Infringement",
                    filing_stamp="ELECTRONICALLY FILED\n2010-08-12\nU.S.D.C. N.D. Cal.\nECF Doc. #1",
                    sections=[
                        ("I. Nature of the Action", [
                            "Plaintiff Oracle America, Inc. brings this federal civil action on 2010-08-12 alleging Defendant Google Inc.'s Android platform infringes copyrights and patents covering 37 Java SE API packages.",
                        ]),
                        ("II. Relief Sought & Referenced Records", [
                            "Plaintiff's initial damages estimate sought up to $6,100,000,000.00 plus injunctive relief.",
                            "Complaint references internal Android engineering inspection report evaluations and prior Sun Microsystems licensing witness statement negotiations.",
                        ]),
                    ],
                    signature_lines=["Respectfully submitted,", "/s/ Counsel for Oracle America, Inc.", "San Francisco, CA | Date: 2010-08-12"],
                ),
            ),
            (
                "01_Pleadings_and_Service/02_Google_FRCP8b_Answer_2010-10-04.pdf",
                build_court_pleading_pdf(
                    court_header="United States District Court for the Northern District of California",
                    cause_number="3:10-cv-03561-WHA",
                    party_a="Oracle America, Inc.",
                    party_a_role="Plaintiff",
                    party_b="Google Inc.",
                    party_b_role="Defendant",
                    doc_title="Defendant Google Inc.'s Answer and Affirmative Defenses (FRCP 8(b))",
                    filing_stamp="ELECTRONICALLY FILED\n2010-10-04\nU.S.D.C. N.D. Cal.\nECF Doc. #32",
                    sections=[
                        ("I. Specific Admissions & Denials (Fed. R. Civ. P. 8(b))", [
                            "Pursuant to Fed. R. Civ. P. 8(b), Defendant specifically admits jurisdiction and denies each allegation of copyright or patent infringement.",
                        ]),
                        ("II. Fair Use Affirmative Defense & Damages Discrepancy (Fed. R. Civ. P. 8(c))", [
                            "Defendant disputes Plaintiff's $6,100,000,000.00 damages claim on 2010-08-12 and asserts $0.00 liability because re-implementing 11,500 lines of Java declaring code is transformative fair use under 17 U.S.C. 107.",
                            "Contradicts Plaintiff's assertion that API method signatures are protected monopoly expression rather than functional developer interfaces.",
                        ]),
                    ],
                    signature_lines=["Respectfully submitted,", "/s/ Counsel for Google Inc.", "Date: 2010-10-04"],
                ),
            ),
            (
                "03_Core_Documentary_Proof/03_Lindholm_Technical_Email_2010-08-06.pdf",
                build_exhibit_doc_pdf(
                    banner="TRIAL EXHIBIT -- INTERNAL TECHNICAL CORRESPONDENCE",
                    subheader="N.D. Cal. Case No. 3:10-cv-03561-WHA | Admitted Trial Exhibit",
                    metadata_rows=[
                        ("Date", "2010-08-06"),
                        ("Subject", "Technical Alternatives & Java Licensing Discussion"),
                        ("Court / Judge", "U.S.D.C. N.D. Cal. | Hon. William Alsup"),
                    ],
                    body_paragraphs=[
                        "Internal engineering email dated 2010-08-06 evaluating technical alternatives to Java APIs for Android and discussing licensing negotiations with Sun/Oracle, referencing an internal software maintenance log.",
                    ],
                ),
            ),
            (
                "03_Core_Documentary_Proof/04_Damages_Ledger_Comparison.csv",
                (
                    "Date,Stage,Party_Claim,Amount_USD,Outcome\n"
                    "2010-08-12,Initial Complaint,Oracle Initial Estimate,$6100000000.00,Challenged via Daubert\n"
                    "2011-07-22,Daubert Order,Court Starting Baseline,$100000000.00,Judge Alsup Order\n"
                    "2012-05-31,Trial 1 Order,District Court Copyright Ruling,$0.00,Reversed by Fed Cir 2014\n"
                    "2016-05-26,Trial 2 Demand,Oracle Revised Claim,$8800000000.00,Rejected by Jury\n"
                    "2016-05-26,Trial 2 Verdict,Unanimous Jury Fair Use,$0.00,Upheld by SCOTUS 2021\n"
                ).encode("utf-8"),
            ),
            (
                "03_Core_Documentary_Proof/05_Expert_Reimbursement_FRCP52_PII_Test_2012-04-18.pdf",
                build_exhibit_doc_pdf(
                    banner="EXPERT REIMBURSEMENT VOUCHER -- SYNTHETIC FRCP 5.2 PII TEST",
                    subheader="Landscape Page + Synthetic PII to verify E-File Preflight & Redaction",
                    metadata_rows=[
                        ("Voucher Date", "2012-04-18"),
                        ("Travel & Transcript Fee", "$4,250.00"),
                        ("Synthetic Tax SSN", "123-45-6789"),
                        ("Synthetic Card Account", "4532-1122-3344-5566"),
                    ],
                    body_paragraphs=[
                        "Synthetic DOB: 05/14/1970. Must be redacted in BOTH 02_BINDER_REDACTED_FOR_FILING and 03_EXHIBITS/ while leaving the original vault copy byte-identical.",
                    ],
                    landscape=True,
                ),
            ),
            (
                "04_Photos_and_Visual_Proof/06_Java_37_API_Architecture_Diagram_Undated.png",
                build_annotated_diagram_png(
                    title="VISUAL EXHIBIT SLOT [PHOTO_01] -- 37 JAVA SE API DECLARING VS. IMPLEMENTING CODE",
                    subtitle="Swap with real courtroom visual exhibit (intentionally undated to prove zero date invention)",
                    boxes=[
                        (40, 110, 240, 260, "DECLARING CODE\n11,500 Lines (0.4%)\nMethod Headers\nCopied for Interop", BRASS),
                        (275, 110, 485, 260, "IMPLEMENTING CODE\n2.86 Million Lines\nIndependently Written\nby Android Engineers", EMERALD),
                        (520, 110, 720, 260, "SCOTUS 593 U.S. 1\n6-2 Fair Use Holding\nTransformative Reuse\nUnder 17 U.S.C. 107", NAVY),
                    ],
                    callouts=[
                        "PHOTO SLOT READY: Replace with courtroom demonstrative slide or code-comparison image.",
                        "Undated visual exhibit confirming zero invented dates.",
                    ],
                ),
            ),
            (
                "05_Voice_Audio_and_Video_Proof/07_SCOTUS_Oral_Argument_Audio_Clip.mp3",
                build_placeholder_mp3("ORACLE_V_GOOGLE_SCOTUS_ORAL_ARGUMENT_VOICE_SLOT_01"),
            ),
            (
                "05_Voice_Audio_and_Video_Proof/08_SCOTUS_Oral_Argument_Transcript_2020-10-07.pdf",
                build_exhibit_doc_pdf(
                    banner="ORAL ARGUMENT TRANSCRIPT EXCERPT -- PAIRED WITH VOICE SLOT [EX-007]",
                    subheader="Supreme Court of the United States | Argued October 7, 2020",
                    metadata_rows=[
                        ("Argument Date", "2020-10-07"),
                        ("Linked Audio Exhibit", "07_SCOTUS_Oral_Argument_Audio_Clip.mp3"),
                        ("Authentication Rule", "Fed. R. Evid. 901(a) / Official Court Transcript"),
                    ],
                    body_paragraphs=[
                        "ARGUMENT EXCERPT: Counsel addressed whether declaring code functions like a filing-cabinet label system or QWERTY keyboard layout enabling millions of Java programmers to apply learned skills to a new mobile platform.",
                        "[END EXCERPT -- Swap real oral argument .mp3 clip into EX-007 slot anytime.]",
                    ],
                ),
            ),
            (
                "09_Hearing_Judgment_and_Appeal/09_Judgment_and_SCOTUS_Opinion_2021-04-05.pdf",
                build_exhibit_doc_pdf(
                    banner="FINAL JUDGMENT (2016-06-08) & SUPREME COURT OPINION (593 U.S. 1)",
                    subheader="Google LLC v. Oracle America, Inc. | Decided April 5, 2021",
                    metadata_rows=[
                        ("District Judgment Date", "2016-06-08 (Triggers 30-day Fed. R. App. P. 4(a)(1)(A) Appeal Clock)"),
                        ("SCOTUS Decision Date", "2021-04-05 (6-2, Justice Breyer)"),
                        ("Final Disposition", "Reversed & Remanded -- Fair Use as a Matter of Law"),
                    ],
                    body_paragraphs=[
                        "Following the unanimous jury fair-use verdict on 2016-05-26, final judgment entered on 2016-06-08. After the Federal Circuit reversed in 2018, the U.S. Supreme Court reversed on 2021-04-05, holding Google's limited copying of Java SE declaring code constituted fair use as a matter of law.",
                    ],
                ),
            ),
        ],
        "large_media": {
            "filename": "10_Expert_Video_Deposition_Full_340MB.mp4",
            "mime_type": "video/mp4",
            "size_bytes": 340 * 1024 * 1024,
            "event_date": "2012-04-24",
            "slot_desc": "Full 340 MB expert video deposition hashed locally via SHA-256",
        },
        "media_slots": [
            {"slot": "PHOTO_01", "path": "04_Photos_and_Visual_Proof/06_Java_37_API_Architecture_Diagram_Undated.png", "kind": "photo", "status": "placeholder_ready", "replace_with": "Real API diagram or courtroom exhibit photo"},
            {"slot": "VOICE_01", "path": "05_Voice_Audio_and_Video_Proof/07_SCOTUS_Oral_Argument_Audio_Clip.mp3", "kind": "audio", "paired_transcript": "05_Voice_Audio_and_Video_Proof/08_SCOTUS_Oral_Argument_Transcript_2020-10-07.pdf", "status": "placeholder_ready", "replace_with": "Real Oyez SCOTUS oral argument .mp3 excerpt"},
            {"slot": "VIDEO_01", "path": "10_Expert_Video_Deposition_Full_340MB.mp4", "kind": "local_video_sha256", "status": "local_manifest_receipt", "replace_with": "Any >25 MB video deposition hashed locally"},
        ],
    }


def _case_4_family_marvin_ca() -> dict[str, Any]:
    return {
        "slug": "04_family_marvin_ca",
        "proceeding_type": "family",
        "jurisdiction_id": "ca_ccp",
        "case_number": "C-23303",
        "title": "Michelle Triola Marvin v. Lee Marvin",
        "plaintiff_name": "Michelle Triola Marvin",
        "defendant_name": "Lee Marvin",
        "court_name": "Superior Court of the State of California, County of Los Angeles",
        "judge_name": "Hon. Arthur K. Marshall",
        "courtroom_info": "Stanley Mosk Courthouse, Los Angeles, CA",
        "served_date_iso": "1972-02-11",
        "judgment_date_iso": "1979-04-18",
        "answer_filed": True,
        "discovery_open": True,
        "jury_demand_filed": False,
        "judgment_entered": True,
        "primary_template": "family_response",
        "receipt": {
            "filing_title": "Respondent Lee Marvin's Verified Answer & Financial Disclosure (Cal. CCP 431.30)",
            "portal_name": "Los Angeles County Superior Court EFSP",
            "envelope_number": "CA-LA-C23303-RESP",
            "milestone_flag": "answer_filed",
        },
        "juror_notes": [],
        "timeline": [
            ("1964-10-01", "Cohabitation & Shared Household Period Begins", "Parties lived together in Los Angeles from October 1964 through May 1970.", "EX-001"),
            ("1970-05-01", "Separation & Monthly Support Payments Begin", "Respondent paid monthly support payments through November 1971.", "EX-004"),
            ("1972-02-11", "Complaint / Petition for Property & Support Filed", "Petitioner sought equal division of ~$3.6M property ($1.8M share) + support.", "EX-001"),
            ("1976-12-27", "California Supreme Court Landmark Decision (18 Cal. 3d 660)", "Held express and implied non-marital property/support agreements are enforceable.", "EX-009"),
            ("1979-04-18", "Remand Bench Trial Judgment Entered ($104,000 Rehabilitation)", "Judge Marshall denied express contract claim; awarded $104,000 rehabilitative support (later reversed on appeal 1981).", "EX-009"),
        ],
        "files": [
            (
                "01_Pleadings_and_Service/01_Marvin_Petition_CA_28Line_1972-02-11.pdf",
                build_court_pleading_pdf(
                    court_header="Superior Court of the State of California for the County of Los Angeles",
                    cause_number="C-23303",
                    party_a="Michelle Triola Marvin",
                    party_a_role="Petitioner / Plaintiff",
                    party_b="Lee Marvin",
                    party_b_role="Respondent / Defendant",
                    doc_title="Verified Petition for Declaratory Relief, Property Division, and Support",
                    filing_stamp="FILED\n1972-02-11\nLos Angeles County Clerk\nCal. CCP 412.20",
                    ca_line_numbers=True,
                    sections=[
                        ("I. Domestic Partnership & Property Allegations", [
                            "Petitioner alleges that from 1964-10-01 through 1970-05-01 the parties lived together in Los Angeles under an oral agreement to combine efforts and share equally in property accumulated during the relationship (~$3,600,000.00 total; $1,800,000.00 claimed share).",
                        ]),
                        ("II. Requested Disclosures & Support", [
                            "Petitioner requests complete sworn financial inventory, tax return disclosures, and bank account ledger records from 1964 through 1971 pursuant to the California Civil Discovery Act.",
                        ]),
                    ],
                    signature_lines=["Respectfully submitted,", "/s/ Counsel for Petitioner (CA 28-Line Format)", "Los Angeles, CA | Date: 1972-02-11"],
                ),
            ),
            (
                "01_Pleadings_and_Service/02_Respondent_Verified_Answer_CCP431_1972-03-10.pdf",
                build_court_pleading_pdf(
                    court_header="Superior Court of the State of California for the County of Los Angeles",
                    cause_number="C-23303",
                    party_a="Michelle Triola Marvin",
                    party_a_role="Petitioner / Plaintiff",
                    party_b="Lee Marvin",
                    party_b_role="Respondent / Defendant",
                    doc_title="Respondent's Verified Answer (Cal. Civ. Proc. Code Sec. 431.30)",
                    filing_stamp="FILED\n1972-03-10\nLos Angeles County Clerk\nCal. CCP 431.30(d)",
                    ca_line_numbers=True,
                    sections=[
                        ("I. Specific Verified Denials (Cal. CCP Sec. 431.30(d))", [
                            "Because the Petition is verified, Respondent specifically denies paragraph-by-paragraph the existence of any express or implied contract to share property equally.",
                        ]),
                        ("II. Disputed Valuation & Support Payments", [
                            "Respondent disputes Petitioner's $1,800,000.00 property claim on 1972-02-11 and asserts $0.00 contractual liability, noting voluntary post-separation payments ceased in November 1971. Contradicts Petitioner's characterization of household expenses.",
                        ]),
                    ],
                    signature_lines=["Respectfully submitted,", "/s/ Counsel for Respondent", "Date: 1972-03-10"],
                ),
            ),
            (
                "03_Core_Documentary_Proof/03_Household_Correspondence_1970-06-15.pdf",
                build_exhibit_doc_pdf(
                    banner="FAMILY CORRESPONDENCE EXHIBIT -- SEPARATION & SUPPORT LETTERS",
                    subheader="Public Record Summary | Los Angeles Superior Court Case No. C-23303",
                    metadata_rows=[
                        ("Letter Date", "1970-06-15"),
                        ("Subject", "Post-Separation Monthly Support Payments & Malibu Residence"),
                        ("Privacy Shield", "Cal. R. Ct. 1.201 (Use initials only for any minor dependents)"),
                    ],
                    body_paragraphs=[
                        "Written correspondence dated 1970-06-15 confirming monthly support transfers following the May 1970 separation and referencing an unproduced CPA tax return and property payment ledger.",
                    ],
                ),
            ),
            (
                "03_Core_Documentary_Proof/04_Property_and_Support_Financial_Ledger.csv",
                (
                    "Date,Category,Item_Description,Amount_USD,Position\n"
                    "1970-06-15,Voluntary Support,Post-Separation Monthly Payments (18 mos),$14940.00,Paid by Respondent\n"
                    "1972-02-11,Property Claim,Petitioner Claimed 50% Property Share,$1800000.00,Disputed\n"
                    "1972-03-10,Defense Position,Respondent Asserted Contract Liability,$0.00,Verified Answer\n"
                    "1979-04-18,Bench Trial Order,Rehabilitative Support Award,$104000.00,Later Reversed 1981\n"
                ).encode("utf-8"),
            ),
            (
                "03_Core_Documentary_Proof/05_Family_Financial_Disclosure_CRC1201_PII_Test_1972-03-08.pdf",
                build_exhibit_doc_pdf(
                    banner="SWORN FINANCIAL DISCLOSURE -- SYNTHETIC CAL. R. CT. 1.201 PII TEST",
                    subheader="Synthetic Account & Minor DOB inserted to verify strict Family Privacy Redaction",
                    metadata_rows=[
                        ("Disclosure Date", "1972-03-08"),
                        ("Checking Account No. (Synthetic)", "Account No: 9988776655"),
                        ("Synthetic SSN", "123-45-6789"),
                        ("Synthetic Minor Dependent DOB Test", "DOB: 04/12/2018 (Use Initials Only -- e.g. 'A.M.')"),
                    ],
                    body_paragraphs=[
                        "Family Law Privacy Shield (Cal. R. Ct. 1.201): CourtForge must permanently blackout SSN, checking account numbers, and DOBs in the public E-File Envelope copy while preserving this original vault copy intact.",
                    ],
                ),
            ),
            (
                "04_Photos_and_Visual_Proof/06_Property_and_Support_Timeline_Chart_Undated.png",
                build_annotated_diagram_png(
                    title="VISUAL EXHIBIT SLOT [PHOTO_01] -- PROPERTY & SUPPORT TIMELINE (CA BENCH TRIAL)",
                    subtitle="Swap with real property appraisal / calendar / home photo (intentionally undated)",
                    boxes=[
                        (40, 110, 240, 260, "COHABITATION\n1964 - 1970\n6 Years Shared\nHousehold Period", NAVY),
                        (275, 110, 485, 260, "CAL. SUP. CT. 1976\n18 Cal. 3d 660\nExpress / Implied\nAgreements Valid", EMERALD),
                        (520, 110, 720, 260, "BENCH JUDGMENT\n1979-04-18\n$104k Rehab Award\n(60-Day CA Appeal)", BRASS),
                    ],
                    callouts=[
                        "PHOTO SLOT READY: Replace with real residence appraisal photo or co-parenting calendar image.",
                        "Cal. R. Ct. 8.104 computes 60-day California civil appeal window from Judgment Entry Date.",
                    ],
                ),
            ),
            (
                "05_Voice_Audio_and_Video_Proof/07_Household_Voicemail_Audio_Clip.mp3",
                build_placeholder_mp3("MARVIN_V_MARVIN_FAMILY_VOICE_SLOT_01"),
            ),
            (
                "05_Voice_Audio_and_Video_Proof/08_Voicemail_Transcript_1970-05-12.pdf",
                build_exhibit_doc_pdf(
                    banner="TRANSCRIPT EXCERPT -- PAIRED WITH VOICE SLOT [EX-007]",
                    subheader="Written Transcript Accompanying Audio Exhibit (Cal. Evid. Code Sec. 1401)",
                    metadata_rows=[
                        ("Recording Date", "1970-05-12"),
                        ("Linked Audio Exhibit", "07_Household_Voicemail_Audio_Clip.mp3"),
                        ("Authentication Rule", "Cal. Evid. Code Sec. 1401"),
                    ],
                    body_paragraphs=[
                        "TRANSCRIPT NOTE: Recorded message discussing separation logistics and monthly transition payments. [Replace paired .mp3 with real audio recording when ready.]",
                    ],
                ),
            ),
            (
                "09_Hearing_Judgment_and_Appeal/09_Cal_Supreme_Ct_and_Judgment_1979-04-18.pdf",
                build_exhibit_doc_pdf(
                    banner="CALIFORNIA APPELLATE RECORD & FINAL BENCH JUDGMENT",
                    subheader="Marvin v. Marvin, 18 Cal. 3d 660 (1976) & Remand Judgment (1979-04-18)",
                    metadata_rows=[
                        ("Judgment Entry Date", "1979-04-18 (Triggers 60-day Cal. R. Ct. 8.104 Appeal Window)"),
                        ("Cal. Supreme Court", "18 Cal. 3d 660 (Decided 1976-12-27)"),
                        ("Subsequent Appeal", "122 Cal. App. 3d 871 (1981) -- reversed $104,000 rehabilitative award"),
                    ],
                    body_paragraphs=[
                        "On 1976-12-27, the California Supreme Court reversed judgment on the pleadings, holding non-marital partners may enforce express or implied property contracts. Following bench trial on remand, final judgment entered on 1979-04-18, activating the 60-day California appeal clock under Cal. R. Ct. 8.104.",
                    ],
                ),
            ),
        ],
        "large_media": {
            "filename": "10_Family_Bench_Trial_Video_145MB.mp4",
            "mime_type": "video/mp4",
            "size_bytes": 145 * 1024 * 1024,
            "event_date": "1979-02-14",
            "slot_desc": "Bench trial video testimony hashed locally via SHA-256",
        },
        "media_slots": [
            {"slot": "PHOTO_01", "path": "04_Photos_and_Visual_Proof/06_Property_and_Support_Timeline_Chart_Undated.png", "kind": "photo", "status": "placeholder_ready", "replace_with": "Real property / appraisal / calendar photo"},
            {"slot": "VOICE_01", "path": "05_Voice_Audio_and_Video_Proof/07_Household_Voicemail_Audio_Clip.mp3", "kind": "audio", "paired_transcript": "05_Voice_Audio_and_Video_Proof/08_Voicemail_Transcript_1970-05-12.pdf", "status": "placeholder_ready", "replace_with": "Real voicemail / recorded message audio"},
            {"slot": "VIDEO_01", "path": "10_Family_Bench_Trial_Video_145MB.mp4", "kind": "local_video_sha256", "status": "local_manifest_receipt", "replace_with": "Any >25 MB family hearing/deposition video hashed locally"},
        ],
    }


def _case_5_criminal_collins_univ() -> dict[str, Any]:
    return {
        "slug": "05_criminal_collins_univ",
        "proceeding_type": "criminal_defense",
        "jurisdiction_id": "us_univ",
        "case_number": "CR13-000842",
        "title": "Commonwealth of Virginia v. Ryan Austin Collins",
        "plaintiff_name": "Commonwealth of Virginia",
        "defendant_name": "Ryan Austin Collins",
        "court_name": "Circuit Court of Albemarle County, Virginia",
        "judge_name": "Hon. Cheryl V. Higgins",
        "courtroom_info": "Albemarle County Courthouse, Charlottesville, VA",
        "served_date_iso": "2013-09-10",
        "judgment_date_iso": "2014-05-12",
        "answer_filed": True,
        "discovery_open": True,
        "jury_demand_filed": False,
        "judgment_entered": True,
        "primary_template": "criminal_discovery",
        "receipt": {
            "filing_title": "Defendant's Motion to Suppress Evidence (Fourth Amendment Curtilage)",
            "portal_name": "Albemarle County Circuit Court Clerk",
            "envelope_number": "VA-CR13-000842-MTS",
            "milestone_flag": "answer_filed",
        },
        "juror_notes": [],
        "timeline": [
            ("2013-07-25", "Police Observe Orange-and-Black Motorcycle Eluding Traffic Stop", "Two separate Albemarle County traffic incidents reported in June/July 2013.", "EX-001"),
            ("2013-09-10", "Warrantless Driveway Entry, Tarp Removal & VIN Search", "Officer David Rhodes walked up enclosed driveway without warrant, lifted tarp, ran VIN.", "EX-001"),
            ("2013-11-18", "Defense Motion to Suppress Filed (Fourth Amendment)", "Challenged warrantless intrusion into curtilage of home; no exigent circumstances or consent.", "EX-002"),
            ("2014-05-12", "Trial Court Denied Suppression & Entered Conviction Judgment", "Trial court relied on automobile exception; convicted of receiving stolen property.", "EX-009"),
            ("2018-05-29", "U.S. Supreme Court Reversal (584 U.S. 586)", "8-1 Opinion (Sotomayor, J.): Automobile exception does NOT permit warrantless entry into home curtilage.", "EX-009"),
        ],
        "files": [
            (
                "01_Pleadings_and_Service/01_Police_Incident_Report_2013-09-10.pdf",
                build_exhibit_doc_pdf(
                    banner="ALBEMARLE COUNTY POLICE INCIDENT REPORT (PUBLIC RECORD SUMMARY)",
                    subheader="Case No. CR13-000842 | Warrantless Driveway Inspection & Arrest",
                    metadata_rows=[
                        ("Incident Date", "2013-09-10"),
                        ("Reporting Officer", "Officer David Rhodes, Albemarle County Police Dept."),
                        ("Offense Charged", "Receiving Stolen Property (Motorcycle)"),
                    ],
                    body_paragraphs=[
                        "On 2013-09-10, Officer Rhodes drove to the residence where Defendant stayed after viewing social media photographs of an orange-and-black Suzuki motorcycle parked at the top of a driveway.",
                        "From the public street, Officer Rhodes observed a motorcycle covered by a white tarp parked inside the top portion of the driveway, enclosed on two sides by a brick wall and on the third side by the house. Without a search warrant or consent, Officer Rhodes walked up the driveway, pulled off the tarp, photographed the motorcycle, and ran its VIN.",
                        "Report references cruiser dashcam video, officer bodycam recording, and a prior neighbor witness statement not yet produced to Defense.",
                    ],
                ),
            ),
            (
                "01_Pleadings_and_Service/02_Motion_to_Suppress_4th_Amend_2013-11-18.pdf",
                build_court_pleading_pdf(
                    court_header="In the Circuit Court of Albemarle County, Virginia",
                    cause_number="CR13-000842",
                    party_a="Commonwealth of Virginia",
                    party_a_role="Prosecution",
                    party_b="Ryan Austin Collins",
                    party_b_role="Defendant",
                    doc_title="Defendant's Motion to Suppress Evidence (Fourth Amendment Curtilage)",
                    filing_stamp="FILED\n2013-11-18\nAlbemarle County Circuit Clerk\nNO 5TH AMEND. WAIVER",
                    sections=[
                        ("I. Constitutional Grounds (U.S. Const. Amend. IV)", [
                            "Defendant moves to suppress all physical observations, photographs, VIN records, and statements obtained from Officer Rhodes's warrantless entry onto the enclosed top portion of the residential driveway on 2013-09-10.",
                        ]),
                        ("II. Curtilage Boundary Discrepancy & Reservation of Rights", [
                            "Defense disputes the prosecution's characterization of the driveway as an open public area and contradicts the 2013-09-10 incident report: the tarp-covered motorcycle sat past the front perimeter of the house inside a brick-walled enclosure used as home curtilage.",
                            "Nothing herein waives Defendant's Fifth Amendment privilege against self-incrimination or Sixth Amendment right to counsel.",
                        ]),
                    ],
                    signature_lines=["Respectfully submitted,", "/s/ Defense Counsel (Public Record Summary)", "Charlottesville, VA | Date: 2013-11-18"],
                ),
            ),
            (
                "03_Core_Documentary_Proof/03_Property_Curtilage_Measurements.csv",
                (
                    "Date,Measurement_Point,Distance_Feet,Enclosure_Feature,Curtilage_Factor\n"
                    "2013-09-10,Public Street Curb to Tarp Location,48.0,Past Front House Line,Proximity to Home\n"
                    "2013-09-10,Brick Wall Side Enclosure,6.0,Brick Wall Two Sides + House Third Side,Enclosed Area\n"
                    "2013-09-10,Side Door of Residence to Motorcycle,12.0,Direct Residential Access,Intimate Home Use\n"
                    "2013-09-10,White Tarp Visibility,0.0,Completely Covered From Street View,Privacy Protection\n"
                ).encode("utf-8"),
            ),
            (
                "03_Core_Documentary_Proof/04_Booking_DMV_Sheet_PII_Shield_Test_2013-09-10.pdf",
                build_exhibit_doc_pdf(
                    banner="BOOKING & DMV VIN RETURN -- SYNTHETIC PII REDACTION TEST",
                    subheader="Synthetic PII inserted solely to verify Criminal Defense privacy redaction",
                    metadata_rows=[
                        ("Booking Date", "2013-09-10"),
                        ("Synthetic Subject SSN", "123-45-6789"),
                        ("Synthetic Card / Bond Account", "4532-1122-3344-5566"),
                        ("Synthetic DOB", "07/22/1988"),
                    ],
                    body_paragraphs=[
                        "Criminal Defense Privacy Shield: CourtForge must permanently blackout SSN, bond account numbers, and DOB in public E-File Envelope exports while preserving original sealed SHA-256 vault evidence.",
                    ],
                ),
            ),
            (
                "04_Photos_and_Visual_Proof/05_Driveway_Curtilage_Enclosure_Map_Undated.png",
                build_annotated_diagram_png(
                    title="VISUAL EXHIBIT SLOT [PHOTO_01] -- DRIVEWAY CURTILAGE VS. PUBLIC STREET",
                    subtitle="Swap with real driveway / fence / tarp / street-view photos (intentionally undated)",
                    boxes=[
                        (40, 110, 210, 260, "PUBLIC STREET\nLawful Vantage Point\nTarp Visible Only\nNo VIN Visible", EMERALD),
                        (245, 110, 475, 260, "ENCLOSED DRIVEWAY\nCURTILAGE\nBrick Wall (2 Sides)\n+ House Wall (3rd Side)", CRIMSON),
                        (510, 110, 720, 260, "SCOTUS 584 U.S. 586\nAutomobile Exception\nSTOPPED AT CURTILAGE\nWarrant Required", BRASS),
                    ],
                    callouts=[
                        "PHOTO SLOT READY: Drop real property-line, fence, and street-view photos here.",
                        "Verifies zero civil-track rule leakage (no Summary Judgment / no Civil Jury Fee) on Criminal Defense.",
                    ],
                ),
            ),
            (
                "05_Voice_Audio_and_Video_Proof/06_Dispatch_and_Officer_Audio_Clip.mp3",
                build_placeholder_mp3("COLLINS_V_VIRGINIA_DISPATCH_BODYCAM_VOICE_SLOT_01"),
            ),
            (
                "05_Voice_Audio_and_Video_Proof/07_Suppression_Hearing_Transcript_2014-02-04.pdf",
                build_exhibit_doc_pdf(
                    banner="SUPPRESSION HEARING TRANSCRIPT -- PAIRED WITH VOICE SLOT [EX-006]",
                    subheader="Circuit Court of Albemarle County | Suppression Hearing Excerpt",
                    metadata_rows=[
                        ("Hearing Date", "2014-02-04"),
                        ("Linked Audio Exhibit", "06_Dispatch_and_Officer_Audio_Clip.mp3"),
                        ("Issue Preserved", "Fourth Amendment Warrantless Curtilage Intrusion"),
                    ],
                    body_paragraphs=[
                        "CROSS-EXAMINATION: Officer confirmed he had no warrant and no invitation to walk up the enclosed driveway or lift the tarp covering the motorcycle, relying solely on his belief that the automobile exception applied.",
                        "[END TRANSCRIPT -- Replace paired .mp3 with real audio/dispatch recording when ready.]",
                    ],
                ),
            ),
            (
                "09_Hearing_Judgment_and_Appeal/08_Conviction_and_SCOTUS_Reversal_2018-05-29.pdf",
                build_exhibit_doc_pdf(
                    banner="TRIAL CONVICTION (2014-05-12) & SCOTUS REVERSAL (584 U.S. 586)",
                    subheader="Collins v. Virginia | Decided May 29, 2018 (8-1, Justice Sotomayor)",
                    metadata_rows=[
                        ("Conviction Judgment Date", "2014-05-12"),
                        ("SCOTUS Opinion Date", "2018-05-29"),
                        ("Holding", "REVERSED -- Automobile exception does not justify warrantless entry into curtilage"),
                    ],
                    body_paragraphs=[
                        "After conviction on 2014-05-12 and affirmance by the Virginia Court of Appeals and Virginia Supreme Court, the U.S. Supreme Court reversed 8-1 on 2018-05-29, holding that the Fourth Amendment's protection of home curtilage bars warrantless police entry onto an enclosed driveway to search a vehicle parked there.",
                    ],
                ),
            ),
        ],
        "large_media": {
            "filename": "09_Cruiser_Dashcam_Bodycam_Full_420MB.mp4",
            "mime_type": "video/mp4",
            "size_bytes": 420 * 1024 * 1024,
            "event_date": "2013-09-10",
            "slot_desc": "420 MB cruiser/bodycam video hashed locally via SHA-256 without cloud upload bloat",
        },
        "media_slots": [
            {"slot": "PHOTO_01", "path": "04_Photos_and_Visual_Proof/05_Driveway_Curtilage_Enclosure_Map_Undated.png", "kind": "photo", "status": "placeholder_ready", "replace_with": "Real property / driveway / street-view photos"},
            {"slot": "VOICE_01", "path": "05_Voice_Audio_and_Video_Proof/06_Dispatch_and_Officer_Audio_Clip.mp3", "kind": "audio", "paired_transcript": "05_Voice_Audio_and_Video_Proof/07_Suppression_Hearing_Transcript_2014-02-04.pdf", "status": "placeholder_ready", "replace_with": "Real dispatch / bodycam audio recording"},
            {"slot": "VIDEO_01", "path": "09_Cruiser_Dashcam_Bodycam_Full_420MB.mp4", "kind": "local_video_sha256", "status": "local_manifest_receipt", "replace_with": "Any >25 MB bodycam/dashcam video hashed locally"},
        ],
    }


def _case_6_admin_henderson_va() -> dict[str, Any]:
    return {
        "slug": "06_admin_henderson_va",
        "proceeding_type": "administrative",
        "jurisdiction_id": "us_univ",
        "case_number": "VA-05-0090",
        "title": "David L. Henderson v. Eric K. Shinseki, Secretary of Veterans Affairs",
        "plaintiff_name": "David L. Henderson",
        "defendant_name": "Secretary of Veterans Affairs",
        "court_name": "Board of Veterans' Appeals / U.S. Court of Appeals for Veterans Claims",
        "judge_name": "Veterans Law Judge / CAVC Panel",
        "courtroom_info": "Department of Veterans Affairs / Washington, D.C.",
        "served_date_iso": "2004-08-30",
        "judgment_date_iso": "2004-08-30",
        "answer_filed": True,
        "discovery_open": True,
        "jury_demand_filed": False,
        "judgment_entered": True,
        "primary_template": "exhibit_list",
        "receipt": {
            "filing_title": "Claimant's Notice of Appeal & Administrative Record Exhibit Index",
            "portal_name": "U.S. Court of Appeals for Veterans Claims (CAVC Clerk)",
            "envelope_number": "CAVC-05-0090-NOA",
            "milestone_flag": "answer_filed",
        },
        "juror_notes": [],
        "timeline": [
            ("2001-08-01", "Veteran Applies for Supplemental Aid & Attendance Benefits", "Korean War veteran rated 100% disabled for service-connected paranoid schizophrenia.", "EX-001"),
            ("2004-08-30", "Board of Veterans' Appeals Final Decision Issued", "Denied monthly in-home care supplemental benefit; 120-day filing window under 38 U.S.C. 7266(a).", "EX-001"),
            ("2005-01-12", "Notice of Appeal Filed (15 Days Past 120-Day Mark)", "Delay caused by severe service-connected disability; CAVC initially dismissed as jurisdictional.", "EX-002"),
            ("2011-03-01", "U.S. Supreme Court Unanimous Reversal (562 U.S. 428)", "8-0 Opinion (Alito, J.): 120-day VA appeal deadline is non-jurisdictional claims-processing rule.", "EX-009"),
        ],
        "files": [
            (
                "01_Pleadings_and_Service/01_VA_Board_Notice_of_Determination_2004-08-30.pdf",
                build_exhibit_doc_pdf(
                    banner="DEPARTMENT OF VETERANS AFFAIRS -- BOARD OF VETERANS' APPEALS DECISION",
                    subheader="Administrative Determination Notice | Docket No. VA-05-0090",
                    metadata_rows=[
                        ("Decision Date", "2004-08-30"),
                        ("Claimant", "David L. Henderson (100% Service-Connected Disability)"),
                        ("Agency Notice Deadline", "120 days from mailing date under 38 U.S.C. Sec. 7266(a)"),
                    ],
                    body_paragraphs=[
                        "NOTICE OF DETERMINATION (2004-08-30): The Board of Veterans' Appeals denied Claimant's request for supplemental monthly Aid and Attendance benefits ($1,250.00/month claimed supplemental tier).",
                        "Decision references Claimant's complete VA agency file, Compensation & Pension medical inspection report, and prior regional office rating audit record.",
                    ],
                ),
            ),
            (
                "01_Pleadings_and_Service/02_Claimant_Notice_of_Appeal_and_Equitable_Tolling_2005-01-12.pdf",
                build_court_pleading_pdf(
                    court_header="United States Court of Appeals for Veterans Claims",
                    cause_number="VA-05-0090",
                    party_a="David L. Henderson",
                    party_a_role="Claimant / Appellant",
                    party_b="Secretary of Veterans Affairs",
                    party_b_role="Agency / Respondent",
                    doc_title="Claimant's Notice of Appeal & Request for Administrative Record Review",
                    filing_stamp="FILED\n2005-01-12\nClerk, U.S. CAVC\nAdministrative Appeal",
                    sections=[
                        ("I. Administrative Appeal Notice", [
                            "Claimant David L. Henderson appeals the Board of Veterans' Appeals decision mailed on 2004-08-30 denying supplemental monthly in-home care benefits ($1,250.00/month vs. $0.00 agency award).",
                        ]),
                        ("II. Medical Discrepancy & Non-Jurisdictional Filing Rule", [
                            "Claimant disputes the 2004-08-30 agency determination denying need for regular aid and attendance; treating VA physician records contradict the agency finding and confirm 100% service-connected disability prevented timely filing within 120 days.",
                        ]),
                    ],
                    signature_lines=["Respectfully submitted,", "/s/ Claimant / Appellant (Public Record Summary)", "Date: 2005-01-12"],
                ),
            ),
            (
                "03_Core_Documentary_Proof/03_Treating_Physician_Medical_Nexus_2004-12-20.pdf",
                build_exhibit_doc_pdf(
                    banner="MEDICAL NEXUS EXHIBIT -- TREATING PHYSICIAN EVALUATION",
                    subheader="VA Medical Record Summary Supporting Administrative Appeal",
                    metadata_rows=[
                        ("Evaluation Date", "2004-12-20"),
                        ("Rating Status", "100% Service-Connected Disability"),
                        ("Clinical Finding", "Requires regular aid & attendance; severe cognitive impairment affected filing"),
                    ],
                    body_paragraphs=[
                        "Treating physician letter dated 2004-12-20 verifying that Claimant's 100% service-connected condition requires daily in-home assistance and directly impaired Claimant's ability to meet administrative filing deadlines without assistance.",
                    ],
                ),
            ),
            (
                "03_Core_Documentary_Proof/04_VA_Disability_Benefit_Ledger.csv",
                (
                    "Date,Agency_Stage,Benefit_Category,Monthly_Amount_USD,Status\n"
                    "2001-08-01,Initial Claim,Aid & Attendance Supplemental Claim,$1250.00,Claimed\n"
                    "2004-08-30,BVA Determination,Agency Denial Decision,$0.00,Disputed on Appeal\n"
                    "2005-01-12,CAVC Filing,Notice of Appeal (15d Past 120d),$1250.00,Dismissed Below\n"
                    "2011-03-01,SCOTUS 562 U.S. 428,Unanimous Reversal & Remand,$1250.00,Reinstated for Review\n"
                ).encode("utf-8"),
            ),
            (
                "03_Core_Documentary_Proof/05_VA_Claim_File_Cover_PII_Test_2004-08-30.pdf",
                build_exhibit_doc_pdf(
                    banner="VA CLAIM FILE COVER SHEET -- SYNTHETIC PII REDACTION TEST",
                    subheader="Synthetic veteran SSN & DOB to verify Administrative privacy redaction",
                    metadata_rows=[
                        ("Claim File Date", "2004-08-30"),
                        ("Synthetic Veteran SSN", "123-45-6789"),
                        ("Synthetic Direct-Deposit Card", "4532-1122-3344-5566"),
                        ("Synthetic DOB", "03/15/1932"),
                    ],
                    body_paragraphs=[
                        "Administrative Privacy Shield: CourtForge must permanently blackout SSN, banking digits, and DOB in public E-File Envelope copies while preserving original vault files intact.",
                    ],
                ),
            ),
            (
                "04_Photos_and_Visual_Proof/06_VA_Administrative_Appeal_Timeline_Diagram_Undated.png",
                build_annotated_diagram_png(
                    title="VISUAL EXHIBIT SLOT [PHOTO_01] -- VA ADMINISTRATIVE APPEAL & SCOTUS TIMELINE",
                    subtitle="Swap with real VA decision-letter scan / medical chart photo (intentionally undated)",
                    boxes=[
                        (40, 110, 240, 260, "BVA DECISION\n2004-08-30\n120-Day Window\n38 U.S.C. 7266(a)", NAVY),
                        (275, 110, 485, 260, "CAVC FILING\n2005-01-12\n15 Days Late\nDue to Disability", CRIMSON),
                        (520, 110, 720, 260, "SCOTUS 562 U.S. 428\n8-0 Unanimous\nNon-Jurisdictional\nVeteran-Friendly Rule", EMERALD),
                    ],
                    callouts=[
                        "PHOTO SLOT READY: Replace with scan of stamped VA Rating Decision or certified-mail receipt.",
                        "Verifies zero civil Jury Demand or Summary Judgment leakage on Administrative track.",
                    ],
                ),
            ),
            (
                "05_Voice_Audio_and_Video_Proof/07_Claimant_Hearing_Statement_Audio.mp3",
                build_placeholder_mp3("HENDERSON_V_SHINSEKI_VA_HEARING_VOICE_SLOT_01"),
            ),
            (
                "05_Voice_Audio_and_Video_Proof/08_Administrative_Hearing_Transcript_2004-06-18.pdf",
                build_exhibit_doc_pdf(
                    banner="ADMINISTRATIVE HEARING TRANSCRIPT -- PAIRED WITH VOICE SLOT [EX-007]",
                    subheader="Board of Veterans' Appeals Hearing Excerpt",
                    metadata_rows=[
                        ("Hearing Date", "2004-06-18"),
                        ("Linked Audio Exhibit", "07_Claimant_Hearing_Statement_Audio.mp3"),
                        ("Forum", "Administrative Hearing Officer / Veterans Law Judge (No Jury)"),
                    ],
                    body_paragraphs=[
                        "HEARING EXCERPT: Testimony of claimant and caregiver documenting daily in-home assistance needs arising from 100% service-connected disability. [Replace paired .mp3 with real hearing audio when ready.]",
                    ],
                ),
            ),
            (
                "09_Hearing_Judgment_and_Appeal/09_SCOTUS_562_US_428_Opinion_2011-03-01.pdf",
                build_exhibit_doc_pdf(
                    banner="SUPREME COURT OF THE UNITED STATES -- HENDERSON v. SHINSEKI (562 U.S. 428)",
                    subheader="Decided March 1, 2011 (8-0 Unanimous, Justice Alito)",
                    metadata_rows=[
                        ("Decision Date", "2011-03-01"),
                        ("Agency Decision Below", "2004-08-30 Board of Veterans' Appeals"),
                        ("Holding", "REVERSED -- 120-day VA appeal window is NOT jurisdictional"),
                    ],
                    body_paragraphs=[
                        "On 2011-03-01, the U.S. Supreme Court unanimously held that Congress's 120-day deadline for filing an appeal with the Veterans Court under 38 U.S.C. Sec. 7266(a) is a claims-processing rule rather than a rigid jurisdictional bar, honoring the uniquely pro-claimant nature of the veterans' benefits system.",
                    ],
                ),
            ),
        ],
        "large_media": {
            "filename": "10_VA_Tele_Hearing_Video_Full_210MB.mp4",
            "mime_type": "video/mp4",
            "size_bytes": 210 * 1024 * 1024,
            "event_date": "2004-06-18",
            "slot_desc": "210 MB VA administrative tele-hearing video hashed locally via SHA-256",
        },
        "media_slots": [
            {"slot": "PHOTO_01", "path": "04_Photos_and_Visual_Proof/06_VA_Administrative_Appeal_Timeline_Diagram_Undated.png", "kind": "photo", "status": "placeholder_ready", "replace_with": "Real VA rating decision / certified-mail photo"},
            {"slot": "VOICE_01", "path": "05_Voice_Audio_and_Video_Proof/07_Claimant_Hearing_Statement_Audio.mp3", "kind": "audio", "paired_transcript": "05_Voice_Audio_and_Video_Proof/08_Administrative_Hearing_Transcript_2004-06-18.pdf", "status": "placeholder_ready", "replace_with": "Real claimant voice statement / hearing audio"},
            {"slot": "VIDEO_01", "path": "10_VA_Tele_Hearing_Video_Full_210MB.mp4", "kind": "local_video_sha256", "status": "local_manifest_receipt", "replace_with": "Any >25 MB administrative hearing video hashed locally"},
        ],
    }
