/**
 * Unified Law Library Projection Screen Education Catalog (Texas Non-UPL, Tex. Gov't Code § 81.101(c)).
 * Powers all 4 tabs inside the Room 2 16:9 Projection Screen:
 *   1. Due Process Briefing (Civil, Family & Municipal Ticket)
 *   2. Interactive Courthouse Map (linked 1-to-1 to S01–S15 with Pre-Trial Traps & Clickable Rule Popovers)
 *   3. 1-Minute Courtroom Rehearsal (hydrated with the user's real Vault exhibits EX-01+)
 *   4. Official Texas Video Library (inline privacy-enhanced YouTube embeds + official court portals)
 */

export interface RuleGlossaryEntry {
  cite: string;
  title: string;
  plain: string;
  trap: string;
  url: string;
}

export const TEXAS_RULE_GLOSSARY: Record<string, RuleGlossaryEntry> = {
  "TRCP 4": {
    cite: "TRCP 4",
    title: "Computation of Time & Rollovers",
    plain: "If a Texas filing or response deadline falls on a Saturday, Sunday, or legal holiday, it rolls forward to the end of the next day that is not a Saturday, Sunday, or legal holiday.",
    trap: "Never assume a county holiday closes eFileTexas—verify local courthouse calendars and file early.",
    url: "https://www.txcourts.gov/rules-forms/rules-standards/",
  },
  "TRCP 21c": {
    cite: "TRCP 21c",
    title: "Privacy Protection for Filed Documents",
    plain: "Forbids putting SSNs, driver's license numbers, bank/credit account numbers, or minor children's full names/DOBs in public court filings.",
    trap: "Unredacted sensitive data is a top clerk rejection reason and exposes private data on public dockets.",
    url: "https://www.txcourts.gov/rules-forms/rules-standards/",
  },
  "TRCP 47(c)": {
    cite: "TRCP 47(c)",
    title: "Monetary Relief Band Requirement",
    plain: "Every County, District, or Business Court petition must state which monetary relief range you seek: ≤$250k (Level 1), $250k–$1M (Level 2), or Over $1,000,000 (Level 2/3).",
    trap: "Leaving out the TRCP 47(c) relief statement prevents you from conducting discovery until you amend your petition.",
    url: "https://www.txcourts.gov/rules-forms/rules-standards/",
  },
  "TRCP 99(b)": {
    cite: "TRCP 99(b)",
    title: "County / District / Business Court Answer Deadline",
    plain: "A served Defendant must file a written Original Answer by 10:00 a.m. on the Monday next after the expiration of 20 days from the date of service.",
    trap: "Missing 10:00 a.m. on that Monday exposes the Defendant to a no-answer Default Judgment.",
    url: "https://www.txcourts.gov/rules-forms/rules-standards/",
  },
  "TRCP 103": {
    cite: "TRCP 103",
    title: "Who May Serve Citation",
    plain: "No person who is a party to or interested in the outcome of a suit may serve the Citation. Use a Constable, Sheriff, JBCC-certified process server, or the Clerk.",
    trap: "Hand-delivering your own lawsuit is legally void and will not support a default judgment.",
    url: "https://www.txcourts.gov/rules-forms/rules-standards/",
  },
  "TRCP 120a": {
    cite: "TRCP 120a",
    title: "Due Order of Pleading (Special Appearance)",
    plain: "A Defendant challenging Texas personal jurisdiction (Special Appearance) or venue (TRCP 86) must file that motion BEFORE or simultaneously with their Original Answer.",
    trap: "Filing a plain Original Answer first permanently waives personal-jurisdiction and venue objections.",
    url: "https://www.txcourts.gov/rules-forms/rules-standards/",
  },
  "TRCP 166a": {
    cite: "TRCP 166a",
    title: "Summary Judgment (Traditional & No-Evidence)",
    plain: "Lets either side ask the judge to decide a claim without trial when undisputed evidence proves it (166a(c)) or the other side has no evidence on an element after discovery (166a(i)).",
    trap: "Your written response and opposing evidence are due at least 7 days before the hearing—late filings can be ignored.",
    url: "https://www.txcourts.gov/rules-forms/rules-standards/",
  },
  "TRCP 190": {
    cite: "TRCP 190.2–190.4",
    title: "Discovery Control Plans (Levels 1, 2 & 3)",
    plain: "Sets discovery time limits and counts: Level 1 (≤$250k expedited: 180d, 15 ROGs), Level 2 (default >$250k: 9 mos, 25 ROGs, 50h deps), and Level 3 (court-tailored order for complex cases).",
    trap: "Failing to plead a Discovery Level defaults you into Level 2—or can delay scheduling in complex commercial disputes.",
    url: "https://www.txcourts.gov/rules-forms/rules-standards/",
  },
  "TRCP 194.2": {
    cite: "TRCP 194.2",
    title: "Mandatory Initial Disclosures (30 Days)",
    plain: "In County, District, and Business Court, both sides must automatically exchange party info, legal theories, damages math, witnesses, and key documents within 30 days after the first Answer.",
    trap: "Documents or witnesses not timely disclosed can be excluded from evidence at trial under TRCP 193.6.",
    url: "https://www.txcourts.gov/rules-forms/rules-standards/",
  },
  "TRCP 198": {
    cite: "TRCP 198",
    title: "Requests for Admission (Deemed Admitted Trap)",
    plain: "Written statements asking the other side to admit or deny specific facts within 30 days.",
    trap: "If you ignore Requests for Admission past 30 days, every statement is automatically DEEMED ADMITTED as true—which can end your case on summary judgment.",
    url: "https://www.txcourts.gov/rules-forms/rules-standards/",
  },
  "TRE 408": {
    cite: "TRE 408",
    title: "Compromise Offers & Settlement Negotiations",
    plain: "Settlement offers and compromise negotiations are generally inadmissible to prove or disprove the validity or dollar amount of a disputed claim.",
    trap: "Never mix a settlement offer into your damages ledger—CourtForge isolates TRE 408 offers automatically.",
    url: "https://www.txcourts.gov/rules-forms/rules-standards/",
  },
  "TRE 803(6)": {
    cite: "TRE 803(6) & 902(10)",
    title: "Business Records Hearsay Exception",
    plain: "Allows invoices, contracts, ledgers, and regular business records into evidence if kept in the regular course of business and authenticated by a custodian or a 14-day TRE 902(10) affidavit.",
    trap: "A Business Records Affidavit must be served on the other side at least 14 days before trial to be self-authenticating.",
    url: "https://www.txcourts.gov/rules-forms/rules-standards/",
  },
  "CPRC Ch. 16": {
    cite: "CPRC Ch. 16",
    title: "Texas Statutes of Limitations",
    plain: "Sets the strict filing window from accrual: typically 2 years for personal injury, property damage, DTPA, and tortious interference (§ 16.003); 4 years for contract, fraud, and fiduciary duty (§ 16.004).",
    trap: "Filing even one day late can bar your claim permanently unless tolling or the discovery rule applies.",
    url: "https://statutes.capitol.texas.gov/Docs/CP/htm/CP.16.htm",
  },
  "Ch. 25A": {
    cite: "Tex. Gov't Code Ch. 25A",
    title: "Texas Business Court & Fifteenth Court of Appeals",
    plain: "Specialized Texas trial court for qualifying corporate governance (≥$5M) and major commercial disputes (≥$10M), with exclusive appeals to the Fifteenth Court of Appeals (§ 25A.007).",
    trap: "Has no family/divorce or personal-injury jurisdiction (§ 25A.004(g)-(h)).",
    url: "https://statutes.capitol.texas.gov/Docs/GV/htm/GV.25A.htm",
  },
  "TRAP 26.1": {
    cite: "TRAP 26.1",
    title: "Notice of Appeal Deadlines",
    plain: "Must be filed within 30 days after the final judgment is signed (extended to 90 days if a timely Motion for New Trial or Motion to Modify is filed under TRCP 329b).",
    trap: "Appellate deadlines are jurisdictional—missing day 30 (or day 90) almost always forfeits your appeal.",
    url: "https://www.txcourts.gov/rules-forms/rules-standards/",
  },
};

export interface StationTrapInfo {
  stationId: string;
  shortLabel: string;
  trap: string;
  cites: string[];
}

export const STATION_TRAPS: Record<string, StationTrapInfo> = {
  S01: {
    stationId: "S01",
    shortLabel: "1 · Role & Court Tier",
    trap: "Filing above the court's dollar cap (JP >$20k, County >$250k) or filing a Divorce/SAPCR in Justice Court leads to dismissal for lack of jurisdiction.",
    cites: ["TRCP 47(c)", "Ch. 25A"],
  },
  S02: {
    stationId: "S02",
    shortLabel: "2 · Story & Facts",
    trap: "Mixing settlement offers into your claimed damages violates TRE 408; unredacted SSNs or minor full names violate TRCP 21c.",
    cites: ["TRE 408", "TRCP 21c"],
  },
  S03: {
    stationId: "S03",
    shortLabel: "3 · Statutory Clocks",
    trap: "Missing a 2-year (§ 16.003) or 4-year (§ 16.004) limitations window—or a 10:00 a.m. Monday Answer deadline (TRCP 99(b))—can end a case before it starts.",
    cites: ["CPRC Ch. 16", "TRCP 99(b)", "TRCP 4"],
  },
  S04: {
    stationId: "S04",
    shortLabel: "4 · Evidence Vault",
    trap: "Showing up to trial with unauthenticated screenshots or business records without a 14-day TRE 902(10) affidavit invites an immediate hearsay exclusion.",
    cites: ["TRE 803(6)", "TRCP 21c"],
  },
  S05: {
    stationId: "S05",
    shortLabel: "5 · Law Library",
    trap: "Relying on generic internet advice instead of Texas statutory elements and Supreme Court of Texas precedent leaves essential elements unpleaded.",
    cites: ["CPRC Ch. 16", "TRCP 47(c)"],
  },
  S06: {
    stationId: "S06",
    shortLabel: "6 · Pleading Prep",
    trap: "Defendants who file a plain Answer before a Special Appearance (TRCP 120a) or Motion to Transfer Venue (TRCP 86) permanently waive those challenges.",
    cites: ["TRCP 120a", "TRCP 47(c)"],
  },
  S07: {
    stationId: "S07",
    shortLabel: "7 · Fees & Waiver",
    trap: "Submitting an eFileTexas envelope without either a payment account or an attached TRCP 145 Statement of Inability causes instant clerk rejection.",
    cites: ["TRCP 21c"],
  },
  S08: {
    stationId: "S08",
    shortLabel: "8 · Clerk & eFileTexas",
    trap: "Merging Petition, CIS, and Waiver into one single PDF—or picking the wrong Filing Code—is the #1 cause of Texas clerk returns.",
    cites: ["TRCP 21c", "TRCP 47(c)"],
  },
  S09: {
    stationId: "S09",
    shortLabel: "9 · Formal Service",
    trap: "You CANNOT hand-deliver your own Citation (TRCP 103). Use a Constable, Sheriff, or certified process server and keep the Return of Service on file.",
    cites: ["TRCP 103", "TRCP 99(b)"],
  },
  S10: {
    stationId: "S10",
    shortLabel: "10 · Answer vs. Default",
    trap: "Seeking a Default Judgment without a Return on file for 10 days (County/District) or without an SCRA Military Affidavit gets rejected at the bench.",
    cites: ["TRCP 99(b)", "TRCP 103"],
  },
  S11: {
    stationId: "S11",
    shortLabel: "11 · Discovery",
    trap: "Ignoring Requests for Admission (TRCP 198) past 30 days makes every statement DEEMED ADMITTED. Missing 30-day Initial Disclosures (TRCP 194.2) can exclude your evidence.",
    cites: ["TRCP 190", "TRCP 194.2", "TRCP 198"],
  },
  S12: {
    stationId: "S12",
    shortLabel: "12 · MSJ & Mediation",
    trap: "Summary Judgment responses (TRCP 166a(c)) must be filed at least 7 days before the hearing—late evidence is routinely disregarded by Texas judges.",
    cites: ["TRCP 166a", "TRE 408"],
  },
  S13: {
    stationId: "S13",
    shortLabel: "13 · Trial Prep",
    trap: "Jury demands and jury fees must be filed at least 30 days before trial in County/District Court (TRCP 216) or 14 days in JP (TRCP 504.1).",
    cites: ["TRE 803(6)"],
  },
  S14: {
    stationId: "S14",
    shortLabel: "14 · Courtroom Trial",
    trap: "Documents in your binder are NOT evidence until you show them to the other side, lay foundation, say 'Your Honor, I offer Exhibit EX-01,' and hear 'Admitted.'",
    cites: ["TRE 803(6)", "TRE 408"],
  },
  S15: {
    stationId: "S15",
    shortLabel: "15 · Judgment & Appeal",
    trap: "Winning a judgment does not automatically collect money, and missing the 30-day Notice of Appeal deadline (TRAP 26.1) forfeits appellate review.",
    cites: ["TRAP 26.1", "Ch. 25A"],
  },
};

export interface TexasEduVideo {
  id: string;
  title: string;
  source: string;
  duration: string;
  stationId: string;
  stationLabel: string;
  summary: string;
  youtubeId?: string;
  externalUrl: string;
}

export const TEXAS_EDU_VIDEOS: TexasEduVideo[] = [
  {
    id: "efile-new-case",
    title: "eFiling: How to File a New Case Online in Texas",
    source: "Official Video · TexasLawHelp",
    duration: "Walkthrough",
    stationId: "S08",
    stationLabel: "S08 · Clerk & eFileTexas",
    summary: "Step-by-step walkthrough of creating an eFileTexas account, selecting the court & filing code, uploading separate PDFs, and paying or attaching a TRCP 145 waiver.",
    youtubeId: "3ELVyMXAAVs",
    externalUrl: "https://www.youtube.com/watch?v=3ELVyMXAAVs",
  },
  {
    id: "efile-existing-case",
    title: "eFiling: How to File Into an Existing Legal Case",
    source: "Official Video · TexasLawHelp",
    duration: "Walkthrough",
    stationId: "S08",
    stationLabel: "S08 · Answer & Motions",
    summary: "How Defendants and Respondents look up an existing Cause Number in eFileTexas to submit an Original Answer, Motion, Proposed Order, or Certificate of Service.",
    youtubeId: "A2W4q20k8e0",
    externalUrl: "https://www.youtube.com/watch?v=A2W4q20k8e0",
  },
  {
    id: "efile-5-mistakes",
    title: "5 Common Mistakes to Avoid When eFiling in Texas",
    source: "Official Video · TexasLawHelp",
    duration: "Rejection Guide",
    stationId: "S08",
    stationLabel: "S08 · Pre-Flight Scanner",
    summary: "Prevents the top clerk rejections: merged PDFs, wrong filing codes, missing signatures (TRCP 57), unredacted sensitive data (TRCP 21c), and missing fee waivers.",
    youtubeId: "uK1X2h_Y5p0",
    externalUrl: "https://www.youtube.com/watch?v=uK1X2h_Y5p0",
  },
  {
    id: "efile-portal-training",
    title: "eFileTexas.gov Official Filer Training Library",
    source: "Official Portal · eFileTexas / OCA",
    duration: "Portal Library",
    stationId: "S08",
    stationLabel: "S08 · eFileTexas Portal",
    summary: "Official Texas Office of Court Administration & Tyler Technologies video hub for independent filer setup, payment accounts, and eService.",
    externalUrl: "https://efile.txcourts.gov/support/training/index.html",
  },
  {
    id: "tx-court-help",
    title: "Texas Court Help — Representing Yourself in Court",
    source: "Official Portal · Texas OCA",
    duration: "Courtroom Basics",
    stationId: "S14",
    stationLabel: "S14 · Courtroom Trial",
    summary: "Plain-English official Texas court orientation covering courtroom etiquette, how Texas trial courts work, serving papers, and preparing for hearings.",
    externalUrl: "https://texascourthelp.org",
  },
  {
    id: "tx-state-law-library",
    title: "Texas State Law Library — Self-Help Guides & Webinars",
    source: "Official Portal · sll.texas.gov",
    duration: "Research Hub",
    stationId: "S05",
    stationLabel: "S05 · Law Library",
    summary: "Free Texas statutes, procedural research guides, recorded library webinars, and 'Ask a Librarian' support for self-represented Texans.",
    externalUrl: "https://www.sll.texas.gov",
  },
];

export interface RehearsalScenario {
  id: string;
  badge: string;
  stationId: string;
  title: string;
  prompt: string;
  script: string;
  choices: {
    label: string;
    correct: boolean;
    feedback: string;
  }[];
}

export function buildRehearsalScenarios(
  exhibits: { exhibit_code: string; label: string; affidavit_type?: string }[],
): RehearsalScenario[] {
  const ex1 = exhibits[0] || { exhibit_code: "EX-01", label: "Written Contract or Key Agreement", affidavit_type: "business_records" };
  const ex2 = exhibits[1] || { exhibit_code: "EX-02", label: "Financial Ledger / Open-Season Data", affidavit_type: "business_records" };
  const ex1Auth =
    ex1.affidavit_type === "business_records"
      ? "a timely filed TRE 902(10) Business Records Affidavit"
      : "personal knowledge under TRE 901";

  return [
    {
      id: "offer-exhibit",
      badge: `${ex1.exhibit_code} · FOUNDATION & OFFER`,
      stationId: "S14",
      title: `Offering ${ex1.exhibit_code} (${ex1.label}) Into Evidence`,
      prompt: `You are at the podium and want the Judge to admit ${ex1.exhibit_code} ("${ex1.label}") into the official record. What is the exact Texas courtroom sequence?`,
      script: `Your Honor, I have shown opposing counsel what has been marked as Exhibit ${ex1.exhibit_code}, "${ex1.label}". I recognize this document as a true and accurate copy of the original record, authenticated by ${ex1Auth}. I now offer Exhibit ${ex1.exhibit_code} into evidence.`,
      choices: [
        {
          label: "Hand it straight to the Judge and start reading it out loud.",
          correct: false,
          feedback: "Not yet — always show the exhibit to the other side first, establish what it is (foundation under TRE 901), and formally offer it before reading its contents.",
        },
        {
          label: `Show opposing side → identify ${ex1.exhibit_code} & lay foundation → say "Your Honor, I offer ${ex1.exhibit_code} into evidence" → wait for "Admitted."`,
          correct: true,
          feedback: "Exact Texas courtroom sequence (TRE 901 / TRCP 265). Wait for the Judge to rule 'Admitted' before relying on it in argument.",
        },
        {
          label: "Assume it is already in evidence because you attached it to your binder.",
          correct: false,
          feedback: "Common pro se trap: papers in your binder or pleadings are NOT trial evidence until formally offered and admitted on the record.",
        },
      ],
    },
    {
      id: "hearsay-objection",
      badge: `${ex2.exhibit_code} · HEARSAY RESPONSE`,
      stationId: "S14",
      title: `Responding to a "Hearsay!" Objection on ${ex2.exhibit_code}`,
      prompt: `You offer ${ex2.exhibit_code} ("${ex2.label}"). Opposing counsel stands up and says: "Objection, Your Honor — Hearsay!" How do you respond calmly?`,
      script: `Your Honor, Exhibit ${ex2.exhibit_code} is admissible under Texas Rule of Evidence 803(6) as a record of a regularly conducted business activity, and any statements made by the opposing party within it are non-hearsay under Rule 801(e)(2).`,
      choices: [
        {
          label: "Argue with opposing counsel that they are lying and the document is 100% true.",
          correct: false,
          feedback: "Never argue directly with opposing counsel. Always address the Judge and cite the specific Texas Rule of Evidence exception.",
        },
        {
          label: "Address the Judge: cite TRE 803(6) (Business Records) and/or TRE 801(e)(2) (Opposing Party's Own Statement).",
          correct: true,
          feedback: "Spot on. Business records kept in regular course (TRE 803(6) + 14-day TRE 902(10) affidavit) and opposing-party statements (TRE 801(e)(2)) are the two most powerful Texas hearsay answers.",
        },
        {
          label: "Withdraw the exhibit immediately so you don't upset the Judge.",
          correct: false,
          feedback: "Don't surrender key proof prematurely — calmly state your Texas Rule of Evidence basis and let the Judge rule.",
        },
      ],
    },
    {
      id: "pretrial-trap",
      badge: "PRE-TRIAL TRAP · TRCP 166a & 198",
      stationId: "S12",
      title: "Surviving Pre-Trial Summary Judgment & Admissions",
      prompt: "Opposing counsel serves Requests for Admission and later sets a Motion for Summary Judgment hearing 21 days out. Which deadlines protect your case?",
      script: "Under Texas Rule of Civil Procedure 198, written responses to Requests for Admission are due within 30 days to prevent deemed admissions. Under Rule 166a(c), my written Summary Judgment response and opposing evidence must be filed at least 7 days before the hearing.",
      choices: [
        {
          label: "Bring your response to the Summary Judgment hearing and hand it to the Judge in person.",
          correct: false,
          feedback: "Fatal trap: under TRCP 166a(c), Summary Judgment responses and affidavits filed fewer than 7 days before the hearing can be disregarded unless you obtain written leave.",
        },
        {
          label: "Answer Requests for Admission within 30 days (TRCP 198) AND file your MSJ response + evidence at least 7 days before the hearing (TRCP 166a(c)).",
          correct: true,
          feedback: "Correct. Hitting both the 30-day TRCP 198 clock and the 7-day TRCP 166a(c) clock keeps your case alive for trial.",
        },
        {
          label: "Skip answering Requests for Admission because you already explained your side in your Petition.",
          correct: false,
          feedback: "Unanswered Requests for Admission are automatically 'deemed admitted' after 30 days under TRCP 198.2(c) — even if contradicted by your Petition.",
        },
      ],
    },
  ];
}
