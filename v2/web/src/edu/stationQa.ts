/**
 * Subject-specific Example Q&A for every door/station (S01-S15).
 * Plain-English Texas procedural education (Tex. Gov't Code § 81.101(c)).
 */
export interface StationQa {
  q: string;
  a: string;
  group?: "motions" | "efile";
}

export const STATION_QA: Record<string, StationQa[]> = {
  S01: [
    {
      q: "Which entry door is mine — Plaintiff or Defendant?",
      a: "If you are starting the lawsuit to ask the court for money or relief, choose the Plaintiff door. If someone else sued you or served you with court papers, choose the Defendant door.",
    },
    {
      q: "Justice Court vs. County or District Court — what's the difference?",
      a: "Justice Court handles civil claims up to $20,000 with simpler rules (TRCP Part V). County Courts at Law and District Courts handle larger amounts (and special claims like land title or injunctions) under stricter procedural and evidence rules.",
    },
    {
      q: "What if my case was already filed or I already have a hearing date?",
      a: "Pick the posture that matches where your case stands today (for example, 'Answer already filed' or 'Hearing set'). The courthouse will jump you straight to that wing while keeping earlier rooms open in review mode.",
    },
  ],
  S02: [
    {
      q: "What should I include when I tell my story?",
      a: "Stick to who was involved, what happened, exact or approximate dates, dollar amounts, and any documents, photos, or texts you have. Courts decide cases on provable facts rather than opinions.",
    },
    {
      q: "How does CourtForge protect my private numbers (TRCP 21c)?",
      a: "Before anything is analyzed or drafted, TRCP 21c redaction masks Social Security numbers, bank or credit-card account numbers, and driver's license numbers so they do not end up in public court filings.",
    },
    {
      q: "Why does Texas require my address, phone, and email?",
      a: "Under TRCP 57, every self-represented party must sign their filings and include a current mailing address, telephone number, and email address so the court and the other side can send notices.",
    },
  ],
  S03: [
    {
      q: "How does Texas count my Answer deadline?",
      a: "In Justice Court (TRCP 502.5), you have 14 calendar days after the day you were served. In County or District Court (TRCP 99(b)), your Answer is due by 10:00 a.m. on the Monday next after 20 days from service.",
    },
    {
      q: "What if a deadline falls on a weekend or holiday?",
      a: "Under TRCP 4 and CPRC § 16.072, if the last day of a deadline falls on a Saturday, Sunday, or legal court holiday, the deadline rolls forward to the end of the next open court day.",
    },
    {
      q: "When is a 60-day pre-suit notice letter required?",
      a: "For Texas Deceptive Trade Practices Act (DTPA) claims, Tex. Bus. & Com. Code § 17.505 generally requires sending a written notice letter detailing your complaint and damages at least 60 days before filing suit.",
    },
  ],
  S04: [
    {
      q: "How do I get photos, texts, or receipts admitted in court?",
      a: "Under Tex. R. Evid. 901, you authenticate an exhibit by showing it is what you claim it is — usually through your own testimony that you took the photo or received the text, or through a sworn affidavit.",
    },
    {
      q: "When should I stamp a Business Records Affidavit (TRE 902(10))?",
      a: "Use it for records kept in the regular course of business (like invoices, bank statements, or repair logs) when you want to self-authenticate them without calling a records custodian to testify live.",
    },
    {
      q: "Why does one uploaded file match at most one item I mentioned?",
      a: "Strict 1-to-1 matching prevents a single PDF or photo from accidentally checking off multiple unrelated exhibits on your proof list, so you always know which items are still missing.",
    },
  ],
  S05: [
    {
      q: "What is a Certificate of Service (TRCP 21a)?",
      a: "It is a short signed statement at the end of your filing confirming when and how (eFileTexas eService, certified mail, or email) you sent a copy of the document to the other side.",
    },
    {
      q: "What are the top reasons Texas clerks reject a filing?",
      a: "Missing signature or TRCP 57 contact info, unredacted sensitive data under TRCP 21c, wrong court or cause number, or failing to pay the fee / attach a TRCP 145 Statement of Inability.",
    },
    {
      q: "Do Justice Court cases follow the formal Rules of Evidence?",
      a: "Under TRCP 500.3(e), formal Rules of Evidence do not strictly apply in Justice Court unless the judge decides a specific rule is necessary to ensure fairness — though organized, authenticated proof is always stronger.",
    },
  ],
  S06: [
    {
      q: "What does a General Denial (TRCP 92) do?",
      a: "A General Denial tells the court you deny all of the Plaintiff's allegations and forces the Plaintiff to prove every element of their claim with evidence.",
    },
    {
      q: "Which defenses are waived if I leave them out of my Answer?",
      a: "Certain denials under TRCP 93 (like denying a sworn account under TRCP 185 or denying assignment/standing) and Affirmative Defenses under TRCP 94 (like Statute of Limitations or Payment) must be pleaded in your Answer.",
    },
    {
      q: "When do I use the Motion Cabinets?",
      a: "The 2 filing cabinets hold 23 blank fillable Texas motion PDFs (like Motion to Transfer Venue, Special Exceptions, Motion to Compel, or Business Records Affidavit) for specific procedural requests beyond your opening pleading.",
    },
  ],
  S07: [
    {
      q: "Who qualifies for a TRCP 145 Statement of Inability?",
      a: "Under TRCP 145, you can ask the court to waive fees if you receive government benefits based on indigence (SNAP, Medicaid, SSI, TANF, WIC), are represented by Legal Aid, or cannot pay costs without skipping basic necessities.",
    },
    {
      q: "Can the clerk refuse my filing if I submit a TRCP 145 Statement?",
      a: "No. Under TRCP 145(c), the clerk must file your Statement of Inability and your pleading without requiring upfront payment unless a judge later orders otherwise after a noticed hearing.",
    },
    {
      q: "Do Defendants have to pay a filing fee for an Original Answer?",
      a: "In most Texas courts, filing a basic Original Answer costs $0. Filing a Counterclaim, Third-Party Petition, or Jury Demand usually carries a separate fee (which TRCP 145 can also cover).",
    },
  ],
  S08: [
    // ── Top 10 Most Used Foundational Motions ("What Is It?") ──
    {
      group: "motions",
      q: "1. What is a Motion for Substituted Service (TRCP 106(b))?",
      a: "When personal delivery of your lawsuit fails after diligent attempts, this motion asks the judge to authorize an alternate method—such as affixing the Citation to the front door, leaving it with someone over 16, or electronic service—supported by a sworn statement of prior attempts.",
    },
    {
      group: "motions",
      q: "2. What is a Motion for Default Judgment (TRCP 239 / 503.1)?",
      a: "If the Defendant was properly served, the Return of Service is on file, and the Answer deadline passed with no Answer, this motion asks the court to enter judgment in your favor. You must also file an SCRA Military Status Affidavit and a TRCP 239a Certificate of Last Known Address.",
    },
    {
      group: "motions",
      q: "3. What is a Motion to Set Aside Default / Craddock (TRCP 329b / 505.3)?",
      a: "Asks the judge to undo a default judgment and reopen the case. Under Texas's Craddock test, you must support with sworn facts that (1) failing to answer was accident or mistake, (2) you have a meritorious defense, and (3) reopening will not cause undue delay or injury (14 days in JP, 30 days in County/District).",
    },
    {
      group: "motions",
      q: "4. What are Special Exceptions (TRCP 91)?",
      a: "A written objection pointing out specific vague, missing, or legally defective paragraphs in the other side's Petition or Answer, asking the judge to order them to replead with clear facts so you have fair notice.",
    },
    {
      group: "motions",
      q: "5. What is a Motion to Transfer Venue (TRCP 86–87 / 502.4)?",
      a: "Objects that the lawsuit was filed in the wrong Texas county or JP precinct and asks to move it to the proper one. CRITICAL: Under TRCP 86, it must be filed BEFORE or AT THE SAME TIME as your Original Answer, or improper venue is waived.",
    },
    {
      group: "motions",
      q: "6. What is a Motion to Compel Discovery (TRCP 215.1)?",
      a: "Asks the judge to order the opposing party to answer overdue discovery (Initial Disclosures, Production, Interrogatories) or overrule improper objections. Texas requires a TRCP 191.2 Certificate of Conference showing you tried to resolve it first.",
    },
    {
      group: "motions",
      q: "7. What is a Motion for Continuance (TRCP 251–254)?",
      a: "Asks the judge to postpone a scheduled hearing or trial for good cause (medical emergency, unavailable witness, unfinished discovery). Unless agreed by all parties, TRCP 251 requires a sworn affidavit or unsworn declaration stating it is not sought for delay only.",
    },
    {
      group: "motions",
      q: "8. What is a Motion for Summary Judgment — MSJ (TRCP 166a)?",
      a: "Asks the judge to rule without a trial because undisputed evidence proves your case as a matter of law (Traditional, TRCP 166a) or the other side has no evidence on an essential element after discovery (No-Evidence, TRCP 166a). Under the March 1, 2026 TRCP 166a overhaul, responses are due 21 days after filing (replies 7 days later).",
    },
    {
      group: "motions",
      q: "9. What is a Motion in Limine (TRE 103 / 403 / 408)?",
      a: "Filed before a jury trial to ask the judge to instruct both sides not to mention prejudicial or inadmissible topics—like settlement offers (TRE 408) or insurance (TRE 411)—in front of the jury without first approaching the bench.",
    },
    {
      group: "motions",
      q: "10. What is a Motion for New Trial (TRCP 320 / 329b / 505.3)?",
      a: "Asks the trial judge to vacate the judgment and grant a new trial due to legal error, insufficient evidence, or newly discovered evidence. Strict deadline: 14 days after judgment in Justice Court, 30 days in County or District Court.",
    },
    // ── All 10 eFileTexas Rejection Standards (TRCP 21 / 21c / 21(f)) ──
    {
      group: "efile",
      q: "eFile Standard 1: Why is Wrong Filing Code the #1 rejection cause?",
      a: "Clerks route envelopes strictly by the Filing Code you pick in eFileTexas (e.g., 'Original Petition' vs. 'Original Answer' vs. 'Motion'). Picking a mismatched code causes an automatic clerk return—always match the exact code to your document title and court tier.",
    },
    {
      group: "efile",
      q: "eFile Standard 2: Missing Signature or TRCP 57 Contact Info",
      a: "Under TRCP 21 and TRCP 57, every pro se filing must be signed (typed /s/ Full Legal Name is valid for e-filing) and list your mailing address, phone number, and email address. Unsigned filings get rejected or struck.",
    },
    {
      group: "efile",
      q: "eFile Standard 3: Unredacted Sensitive Data (TRCP 21c)",
      a: "TRCP 21c forbids filing Social Security numbers, driver's license numbers, bank/credit account numbers, or minor children's names/DOBs in open court filings. Leave them out or redact to the last 3–4 digits before creating your PDF.",
    },
    {
      group: "efile",
      q: "eFile Standard 4: Non-Searchable Scan, Wrong Page Size, or Oversized PDF",
      a: "TRCP 21(f) and eFileTexas require text-searchable PDFs (not flat phone photos), standard 8.5×11 inch Letter size, upright orientation, and within the court's MB size limit (typically 25–35 MB per document).",
    },
    {
      group: "efile",
      q: "eFile Standard 5: Wrong Court, County, or Cause Number",
      a: "For a brand-new lawsuit, leave the Cause Number blank—the clerk assigns it upon acceptance. For any filing in an existing case (like an Answer or Motion), you must type the exact assigned Cause Number and court or it gets rejected or misfiled.",
    },
    {
      group: "efile",
      q: "eFile Standard 6: Missing Filing Fee or TRCP 145 Statement of Inability",
      a: "If a filing carries a court fee, you must attach a payment account in eFileTexas OR upload a completed TRCP 145 Statement of Inability to Afford Court Costs in the same envelope. Submitting neither results in immediate rejection.",
    },
    {
      group: "efile",
      q: "eFile Standard 7: Missing Certificate of Service (TRCP 21a) or Conference (TRCP 191.2)",
      a: "Every filing after the Original Petition requires a signed TRCP 21a Certificate of Service proving you sent a copy to all other parties. Discovery motions also require a TRCP 191.2 Certificate of Conference.",
    },
    {
      group: "efile",
      q: "eFile Standard 8: Combining Multiple Filings Into One Single PDF",
      a: "Do NOT merge a Motion, Proposed Order, and TRCP 145 Waiver into one combined PDF. Upload each distinct filing as its own separate Lead Document in the eFileTexas envelope so the clerk can stamp and route each one.",
    },
    {
      group: "efile",
      q: "eFile Standard 9: Missing Proposed Order (When Required by Local Rules)",
      a: "Most Texas County and District courts expect a separate Proposed Order uploaded alongside any motion so the judge has an order ready to sign if granted.",
    },
    {
      group: "efile",
      q: "eFile Standard 10: Clerk Rejection Cure Window (TRCP 21(f)(6))",
      a: "If the clerk rejects an e-filing for a technical defect, read the exact rejection reason, fix only that issue, and resubmit promptly. Under TRCP 21(f)(6), a timely corrected refiling can preserve your original submission date for deadline purposes.",
    },
  ],
  S09: [
    {
      q: "Why can't I hand-deliver my own lawsuit (TRCP 103)?",
      a: "Texas TRCP 103 forbids any party to the lawsuit from serving the Citation. Service must be done by a Constable, Sheriff, JBCC-certified process server, or the Clerk via certified mail.",
    },
    {
      q: "What is a Return of Service (TRCP 107)?",
      a: "It is the server's signed proof filed with the clerk stating who was served, when, where, and how. A default judgment generally cannot be granted unless the Return has been on file for at least 10 days (County/District).",
    },
    {
      q: "What if the Defendant avoids service?",
      a: "After documented failed attempts at a valid address, you can file a Motion for Substituted Service (TRCP 106(b) / 501.2(e)) with a sworn affidavit asking the judge to allow leaving the papers with an adult, on the door, or electronically.",
    },
  ],
  S10: [
    {
      q: "What is an SCRA Military Status Affidavit?",
      a: "Under federal law (50 U.S.C. § 3931), before a court can enter a default judgment against an individual, the Plaintiff must file an affidavit stating whether the Defendant is on active military duty.",
    },
    {
      q: "When is a court hearing required for default damages (TRCP 243)?",
      a: "If damages are proved by a written contract or clear invoice ('liquidated', TRCP 241), the judge may rule on the papers. If damages require testimony to calculate ('unliquidated', TRCP 243), you must present evidence at a hearing.",
    },
    {
      q: "What is the 3-part Craddock test to undo a default judgment?",
      a: "To set aside a default judgment, a Defendant must show: (1) failure to answer was an accident or mistake, not intentional; (2) a meritorious defense; and (3) granting a new trial won't cause undue delay or injury.",
    },
  ],
  S11: [
    {
      q: "What are Texas Discovery Control Plans (TRCP 190.2, 190.3, and 190.4)?",
      a: "Every County, District, or Business Court petition must plead a Discovery Level: Level 1 (TRCP 190.2, ≤$250k expedited: 180-day period, 15 ROGs/RFPs), Level 2 (TRCP 190.3, default >$250k: 9 months, 25 ROGs, 50h deps), or Level 3 (TRCP 190.4, court-tailored scheduling order for complex commercial cases).",
    },
    {
      q: "What are Mandatory Initial Disclosures (TRCP 194.2)?",
      a: "In County, District, and Business Court, both sides must automatically exchange basic case info (party names, legal theories, damages math, key witnesses, and supporting documents) within 30 days after the first Answer is filed.",
    },
    {
      q: "Why are Requests for Admission (TRCP 198) so dangerous to ignore?",
      a: "If you do not serve written responses to Requests for Admission within 30 days, every statement in the request is automatically 'deemed admitted' as true — which can end the case without a trial.",
    },
    {
      q: "Why does Justice Court require judge permission for discovery?",
      a: "Under TRCP 500.9, Justice Court is designed to stay fast and affordable, so pretrial discovery is limited to what the judge approves as reasonable and necessary after a written motion.",
    },
  ],
  S12: [
    {
      q: "What is the difference between Traditional and No-Evidence Summary Judgment?",
      a: "Traditional MSJ (TRCP 166a(c)) argues the attached evidence proves there is no genuine fact dispute. No-Evidence MSJ (TRCP 166a(i)) challenges the other side to produce at least some evidence on a required element.",
    },
    {
      q: "Why is the 21-day MSJ response deadline so strict?",
      a: "Under amended TRCP 166a (eff. March 1, 2026), your written response and opposing evidence must be filed and served within 21 days after the motion is filed (no longer tied to a hearing date), with the movant's reply due 7 days later. Late responses may be ignored without written leave.",
    },
    {
      q: "Is what we say in Mediation confidential?",
      a: "Yes. Under Tex. Civ. Prac. & Rem. Code § 154.073, mediation communications are generally confidential and cannot be used as evidence against you at trial if the case does not settle.",
    },
  ],
  S13: [
    {
      q: "Bench Trial vs. Jury Trial — what's the difference?",
      a: "In a Bench Trial, the judge hears the evidence and decides the case (usually faster, no jury fee). In a Jury Trial, 6 jurors (JP/County) or 12 jurors (District) decide disputed facts after you file a timely Jury Demand and fee.",
    },
    {
      q: "When is the Jury Demand and fee deadline?",
      a: "At least 14 days before trial in Justice Court (TRCP 504.1) and at least 30 days before trial in County or District Court (TRCP 216).",
    },
    {
      q: "How do I require a reluctant witness to attend trial?",
      a: "Request a Trial Subpoena under TRCP 176 (or TRCP 500.8 in JP) from the clerk and have it properly served with the statutory witness fee well before the trial date.",
    },
  ],
  S14: [
    {
      q: "What is the exact Order of Proof in a Texas civil trial (TRCP 265)?",
      a: "1) Jury selection (if jury), 2) Opening statements (Plaintiff then Defendant), 3) Plaintiff's evidence & witnesses, 4) Defendant's Motion for Directed Verdict, 5) Defendant's evidence, 6) Plaintiff's rebuttal, 7) Closing arguments, 8) Verdict.",
    },
    {
      q: "How do I formally offer an exhibit on the record?",
      a: "Show it to the other side, hand it to the witness or identify it yourself, establish what it is and that it is accurate, and say: 'Your Honor, I offer Exhibit EX-01 into evidence.' Wait for the judge to say 'Admitted.'",
    },
    {
      q: "What is a Motion for Directed Verdict (TRCP 268)?",
      a: "After the Plaintiff finishes presenting all evidence and rests, the Defendant may ask the judge to rule immediately if the Plaintiff failed to offer evidence on an essential element of their claim.",
    },
  ],
  S15: [
    {
      q: "How does an appeal from County, District, or Business Court work (TRAP 26.1)?",
      a: "File a Notice of Appeal within 30 days after the final judgment is signed (extended to 90 days if a timely Motion for New Trial or Motion to Modify is filed under TRCP 329b). Appeals from District/County go to your regional Court of Appeals; Texas Business Court appeals go to the Fifteenth Court of Appeals (Tex. Gov't Code § 25A.007).",
    },
    {
      q: "What is the difference between a Motion for New Trial and an Appeal?",
      a: "A Motion for New Trial asks the same trial judge to reconsider or redo the trial (14 days JP / 30 days County-District). An Appeal asks a higher court to review the case (or retry it de novo from JP).",
    },
    {
      q: "If I win a judgment, does the court automatically collect the money?",
      a: "No. The prevailing party must take enforcement steps — such as recording an Abstract of Judgment (Prop. Code § 52.001), requesting a Writ of Execution after 30 days (TRCP 627), or serving post-judgment discovery (TRCP 621a).",
    },
    {
      q: "How does an appeal from Justice Court work (TRCP 506.1)?",
      a: "If you file an appeal bond, cash deposit, or TRCP 145 Statement within 21 days of a Justice Court judgment (5 days for evictions), the case moves to County Court for a brand-new trial ('Trial De Novo').",
    },
  ],
};
