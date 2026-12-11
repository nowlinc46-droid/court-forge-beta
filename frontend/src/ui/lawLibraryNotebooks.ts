/** 3D Law Library — General Neutral Texas Options Catalog (Research-Before-Choose Gate)
 * + Two Physical Table Notebooks: 📒 DRAFT Notebook (Working Drafts, NOT in Safe)
 * and 📗 FINAL Notebook (Verified eFile-Ready Filings for Clerk's Office / eFileTexas).
 *
 * STRICT NON-UPL DESIGN (Tex. Gov't Code § 81.101(c)):
 *  - Presents a general neutral catalog of standard Texas filings & motions without recommending any action.
 *  - Requires the user to open and review the public Texas rule & overview of an option before pulling it into DRAFT.
 *  - Working drafts remain outside the Wall Safe until verified Complete, TRCP 21c clean & promoted to FINAL.
 */
import type { CaseDetail, DraftTemplateId, LanguageCode } from '../api/client';

export type LawCatalogCategory = 'all' | 'start_respond' | 'fees_time' | 'evidence_sworn' | 'motions_post';

export interface TexasGeneralFilingOption {
  id: string;
  title: string;
  ruleCitation: string;
  category: Exclude<LawCatalogCategory, 'all'>;
  categoryLabel: string;
  backendTemplateId?: DraftTemplateId;
  plainOverview: string;
  texasRequirements: string[];
  separatePdfNote: string;
  defaultRequiresService: boolean;
  defaultRequiresDeclaration: boolean;
}

export interface LawNotebookEntry {
  id: string;
  optionId: string;
  title: string;
  ruleCitation: string;
  backendTemplateId?: DraftTemplateId;
  status: 'draft' | 'final';
  reviewedAtIso: string;
  promotedAtIso?: string;
  selectedExhibitBates: string[];
  factBullets: string[];
  includeCertificateOfService: boolean;
  includeUnswornDeclaration: boolean;
  confirmedSeparatePdfRule: boolean;
}

export interface DraftPreflightCheck {
  id: string;
  label: string;
  ok: boolean;
  detail: string;
}

export const TEXAS_GENERAL_FILING_OPTIONS: TexasGeneralFilingOption[] = [
  {
    id: 'tx_original_petition',
    title: 'Original Petition (Civil Claim)',
    ruleCitation: 'TRCP 47, 57, 79 & 502.2 (Justice Court)',
    category: 'start_respond',
    categoryLabel: 'Starting / Responding',
    backendTemplateId: 'original_petition',
    plainOverview:
      'The initial written pleading filed by a Plaintiff to open a Texas civil lawsuit, state the court and parties, give fair notice of the factual basis of the claim, and state the monetary relief range sought under TRCP 47.',
    texasRequirements: [
      'Court Name, County & Party Names (Plaintiff v. Defendant) + Service Address for Citation',
      'TRCP 47 Monetary Relief Statement (required in District & County Courts) + Discovery Control Plan level (TRCP 190)',
      'TRCP 57 Signature Block with printed name, address, telephone number, and required e-service email address',
    ],
    separatePdfNote:
      'File the Original Petition as its own Lead Document PDF. Submit any TRCP 145 Fee Waiver or Exhibits as separate PDFs in eFileTexas.',
    defaultRequiresService: false,
    defaultRequiresDeclaration: false,
  },
  {
    id: 'tx_original_answer',
    title: 'Original Answer / General Denial',
    ruleCitation: 'TRCP 92, 99(b), 57 & 502.5 (Justice Court)',
    category: 'start_respond',
    categoryLabel: 'Starting / Responding',
    backendTemplateId: 'original_answer',
    plainOverview:
      'The standard written response filed by a Defendant to appear in a Texas civil case and prevent a default judgment. Under TRCP 92, a General Denial puts all non-verified allegations of the Petition at issue.',
    texasRequirements: [
      'Exact Cause Number, Court Name, and Party Names matching the Citation you were served',
      'TRCP 92 General Denial statement (plus any TRCP 94 affirmative defenses or TRCP 93 verified pleas if applicable)',
      'TRCP 57 Signature Block (with e-service email) and TRCP 21a Certificate of Service showing delivery to Plaintiff',
    ],
    separatePdfNote:
      'File the Original Answer as its own Lead Document PDF. Keep any TRCP 145 Fee Waiver or supporting Exhibits as separate attachments.',
    defaultRequiresService: true,
    defaultRequiresDeclaration: false,
  },
  {
    id: 'tx_fee_waiver_145',
    title: 'Statement of Inability to Afford Court Costs',
    ruleCitation: 'TRCP 145 (Texas Supreme Court Approved Form)',
    category: 'fees_time',
    categoryLabel: 'Fees & Deadlines',
    backendTemplateId: 'fee_waiver',
    plainOverview:
      'The official Texas form requesting a waiver of court filing fees, citation service fees, and clerk costs when a filer receives public benefits, is represented by legal aid, or cannot afford court costs.',
    texasRequirements: [
      'Signed under penalty of perjury (CPRC § 132.001 Unsworn Declaration or notarized jurat)',
      'Accurate summary of public benefits OR monthly household income, expenses, and dependents',
      'Mask all bank account numbers and SSNs under TRCP 21c on any attached benefit/pay documentation',
    ],
    separatePdfNote:
      'Always upload the TRCP 145 Statement of Inability as its OWN separate filing in eFileTexas — never merge it inside your Petition or Answer PDF.',
    defaultRequiresService: false,
    defaultRequiresDeclaration: true,
  },
  {
    id: 'tx_motion_continuance',
    title: 'Motion for Continuance (Postpone Hearing/Trial)',
    ruleCitation: 'TRCP 251 & 252',
    category: 'fees_time',
    categoryLabel: 'Fees & Deadlines',
    plainOverview:
      'A written motion asking the Texas court to reset a scheduled hearing or trial to a later date for sufficient cause supported by affidavit/unsworn declaration, consent of the parties, or operation of law.',
    texasRequirements: [
      'Specific factual reason why a postponement is needed and confirmation it is not sought solely for delay (TRCP 252)',
      'Verification by Affidavit or CPRC § 132.001 Unsworn Declaration (required by TRCP 251 unless agreed in writing)',
      'Certificate of Conference (check local county rules), TRCP 21a Certificate of Service, and a SEPARATE Proposed Order',
    ],
    separatePdfNote:
      'Upload the Motion for Continuance and the Proposed Order Granting Continuance as TWO separate PDFs in eFileTexas.',
    defaultRequiresService: true,
    defaultRequiresDeclaration: true,
  },
  {
    id: 'tx_motion_compel',
    title: 'Motion to Compel Disclosures / Discovery',
    ruleCitation: 'TRCP 194, 196, 197 & 215.1',
    category: 'motions_post',
    categoryLabel: 'Motions & Post-Judgment',
    plainOverview:
      'A written motion asking the court to order an opposing party to provide overdue mandatory TRCP 194 Initial Disclosures or responses to properly served written discovery requests.',
    texasRequirements: [
      'Identify the exact discovery/disclosure deadline that passed and attach the served requests/correspondence as separate Exhibits',
      'Certificate of Conference documenting reasonable efforts to resolve the dispute without court intervention (TRCP 191.2)',
      'TRCP 21a Certificate of Service and a SEPARATE Proposed Order for the Judge to sign',
    ],
    separatePdfNote:
      'Keep the Motion, Supporting Exhibits, and Proposed Order as separate PDFs when uploading to eFileTexas.',
    defaultRequiresService: true,
    defaultRequiresDeclaration: false,
  },
  {
    id: 'tx_summary_judgment',
    title: 'Summary Judgment Motion / Response',
    ruleCitation: 'TRCP 166a(c) & 166a(f)',
    category: 'motions_post',
    categoryLabel: 'Motions & Post-Judgment',
    plainOverview:
      'A pretrial motion (or written response) asking the Judge to decide a claim or defense without a live trial because there is no genuine issue of material fact. Live oral testimony is not allowed at a TRCP 166a hearing.',
    texasRequirements: [
      'Written motion stating specific grounds (must be filed/served at least 21 days before hearing; written response due at least 7 days before hearing)',
      'Sworn summary-judgment evidence under TRCP 166a(f): personal-knowledge affidavit / CPRC § 132.001 declaration authenticating attached exhibits',
      'TRCP 21a Certificate of Service and TRCP 21c sensitive-data redaction across every exhibit page',
    ],
    separatePdfNote:
      'File the Motion/Response as Lead Document, Summary Judgment Exhibits/Affidavit as labeled Attachments, and Proposed Order as a separate PDF.',
    defaultRequiresService: true,
    defaultRequiresDeclaration: true,
  },
  {
    id: 'tx_business_records_902',
    title: 'Business Records Affidavit (Self-Authentication)',
    ruleCitation: 'Tex. R. Evid. 902(10) & 803(6)',
    category: 'evidence_sworn',
    categoryLabel: 'Evidence & Sworn Proof',
    plainOverview:
      'A statutory Texas form sworn by a custodian of records (or qualified witness) allowing invoices, receipts, repair records, or account ledgers to be self-authenticated without requiring live custodian testimony at trial.',
    texasRequirements: [
      'Must be served on all opposing parties at least 14 days before trial under TRE 902(10)(A)',
      'Must state exact page count and that records were kept in the regular course of business at or near the time of the event',
      'Redact sensitive financial/personal identifiers under TRCP 21c before filing any Notice of Filing with the court',
    ],
    separatePdfNote:
      'Pair the TRE 902(10) Affidavit with the exact numbered business-record pages it covers and serve at least 14 days pre-trial.',
    defaultRequiresService: true,
    defaultRequiresDeclaration: true,
  },
  {
    id: 'tx_unsworn_declaration',
    title: 'Texas Unsworn Declaration (No-Notary Sworn Statement)',
    ruleCitation: 'Tex. Civ. Prac. & Rem. Code § 132.001',
    category: 'evidence_sworn',
    categoryLabel: 'Evidence & Sworn Proof',
    plainOverview:
      'A written factual statement signed under penalty of perjury that legally substitutes for a notarized affidavit in most Texas civil court filings (excluding certain liens and real-property instruments).',
    texasRequirements: [
      'Facts must be based on personal knowledge (avoid bare legal conclusions)',
      'Must include the exact statutory jurat: full name, date of birth (redacted if required in public copy / check TRCP 21c), address, county, state, date, and signature under penalty of perjury',
      'Remember: at a contested trial, a declaration normally cannot replace live witness testimony if hearsay is objected to (TRE 802)',
    ],
    separatePdfNote:
      'Attach as a clean supporting PDF to the motion or filing it supports, with any referenced exhibits labeled EX-XXXX.',
    defaultRequiresService: true,
    defaultRequiresDeclaration: true,
  },
  {
    id: 'tx_motion_new_trial',
    title: 'Motion for New Trial / Set Aside Default',
    ruleCitation: 'TRCP 320, 329b & 505.3 (Justice Court)',
    category: 'motions_post',
    categoryLabel: 'Motions & Post-Judgment',
    plainOverview:
      'A post-judgment motion filed within strict Texas deadlines (30 days in District/County Court; 14 days in Justice Court) asking the trial judge to vacate a judgment or grant a new trial.',
    texasRequirements: [
      'Strict calendar cutoff measured from the exact date the Judgment was signed (30 days TRCP 329b; 14 days JP TRCP 505.3)',
      'Specific factual/procedural grounds supported by sworn affidavit or declaration where facts outside the record are relied on',
      'TRCP 21a Certificate of Service + SEPARATE Proposed Order',
    ],
    separatePdfNote:
      'Upload the Motion and Proposed Order as separate PDFs in eFileTexas and verify the Clerk file-stamp date immediately.',
    defaultRequiresService: true,
    defaultRequiresDeclaration: true,
  },
  {
    id: 'tx_notice_of_appeal',
    title: 'Notice of Appeal (Post-Judgment)',
    ruleCitation: 'TRAP 25.1 / 26.1 & TRCP 506.1 / 510.9 (JP / Eviction)',
    category: 'motions_post',
    categoryLabel: 'Motions & Post-Judgment',
    backendTemplateId: 'notice_of_appeal',
    plainOverview:
      'A formal notice filed with the trial court clerk within strict statutory appeal deadlines (5 days Eviction TRCP 510.9; 21 days JP Civil TRCP 506.1; 30 days District/County TRAP 26.1) to appeal a final judgment.',
    texasRequirements: [
      'Exact trial court, cause number, exact date of signed Judgment, and name of the appellate court',
      'Appeal bond, cash deposit, or TRCP 145 Statement of Inability filed within the exact appeal window',
      'TRCP 21a Certificate of Service showing delivery to all other parties',
    ],
    separatePdfNote:
      'File the Notice of Appeal as its own Lead Document PDF and any TRCP 145 Statement of Inability as a separate PDF.',
    defaultRequiresService: true,
    defaultRequiresDeclaration: false,
  },
];

const NOTEBOOKS_KEY_PREFIX = 'cf_law_notebooks_v1:';
const SSN_RE = /\b\d{3}-\d{2}-\d{4}\b/;
const ACCT_RE = /\b\d{10,16}\b/;

function esc(s: string): string {
  return String(s || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function getStore(): Storage | null {
  try {
    return typeof window !== 'undefined' && window.localStorage ? window.localStorage : null;
  } catch {
    return null;
  }
}

export function loadLawNotebooks(caseId: string): LawNotebookEntry[] {
  const store = getStore();
  if (!store || !caseId) return [];
  try {
    const raw = store.getItem(`${NOTEBOOKS_KEY_PREFIX}${caseId}`);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? (parsed as LawNotebookEntry[]) : [];
  } catch {
    return [];
  }
}

export function saveLawNotebooks(caseId: string, entries: LawNotebookEntry[]): void {
  const store = getStore();
  if (!store || !caseId) return;
  try {
    store.setItem(`${NOTEBOOKS_KEY_PREFIX}${caseId}`, JSON.stringify(entries));
  } catch {
    // ignore storage quota errors
  }
}

export function getCaseNotebookEntries(caseData: CaseDetail): LawNotebookEntry[] {
  if (Array.isArray(caseData.draft_filings)) {
    return caseData.draft_filings.map((df) => ({
      id: df.id,
      optionId: df.option_id,
      title: df.title,
      ruleCitation: df.rule_citation,
      backendTemplateId: (df.backend_template_id || undefined) as DraftTemplateId | undefined,
      status: df.status === 'final' || df.status === 'filed' ? 'final' : 'draft',
      reviewedAtIso: df.reviewed_at,
      promotedAtIso: df.promoted_at || undefined,
      selectedExhibitBates: df.selected_exhibit_bates || [],
      factBullets: df.fact_bullets || [],
      includeCertificateOfService: Boolean(df.include_certificate_of_service),
      includeUnswornDeclaration: Boolean(df.include_unsworn_declaration),
      confirmedSeparatePdfRule: Boolean(df.confirmed_separate_pdf_rule),
    }));
  }
  return loadLawNotebooks(caseData.id);
}

export function countLawNotebooks(caseId: string, caseData?: CaseDetail | null): { drafts: number; finals: number } {
  const all = caseData ? getCaseNotebookEntries(caseData) : loadLawNotebooks(caseId);
  return {
    drafts: all.filter((e) => e.status === 'draft').length,
    finals: all.filter((e) => e.status === 'final').length,
  };
}

export function createDraftFromReviewedOption(caseData: CaseDetail, optionId: string): LawNotebookEntry | null {
  const opt = TEXAS_GENERAL_FILING_OPTIONS.find((o) => o.id === optionId);
  if (!opt) return null;

  const existing = loadLawNotebooks(caseData.id);
  const factBullets: string[] = [];
  for (const tl of (caseData.timeline_events || []).slice(0, 6)) {
    const cleanTitle = (tl.title || '').replace(/^\[User Debrief[^\]]*\]\s*/i, '').trim();
    if (cleanTitle) {
      factBullets.push(`${tl.event_date ? `${tl.event_date}: ` : ''}${cleanTitle}`);
    }
  }
  for (const cl of (caseData.claim_elements || []).slice(0, 4)) {
    if (cl.claim_title && !factBullets.some((b) => b.toLowerCase().includes(cl.claim_title.toLowerCase()))) {
      factBullets.push(`Issue noted: ${cl.claim_title}${cl.element_text ? ` — ${cl.element_text}` : ''}`);
    }
  }
  if (factBullets.length === 0) {
    factBullets.push('Factual summary to be confirmed from your Desk PC intake & sealed Wall Safe exhibits.');
  }

  const sealedBates = (caseData.evidence_items || [])
    .filter((ev) => !/\b(draft|wip|working|unsigned|unfinished)\b/i.test(ev.filename || ''))
    .slice(0, 8)
    .map((ev) => ev.bates_number);

  const entry: LawNotebookEntry = {
    id: `nb_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 6)}`,
    optionId: opt.id,
    title: opt.title,
    ruleCitation: opt.ruleCitation,
    backendTemplateId: opt.backendTemplateId,
    status: 'draft',
    reviewedAtIso: new Date().toISOString(),
    selectedExhibitBates: sealedBates,
    factBullets,
    includeCertificateOfService: opt.defaultRequiresService,
    includeUnswornDeclaration: opt.defaultRequiresDeclaration,
    confirmedSeparatePdfRule: false,
  };

  saveLawNotebooks(caseData.id, [entry, ...existing]);
  return entry;
}

export function evaluateDraftPreflight(
  entry: LawNotebookEntry,
  caseData: CaseDetail,
  signerEmailOrContactPresent: boolean,
): DraftPreflightCheck[] {
  const hasMissingCaption =
    !caseData.plaintiff_name ||
    caseData.plaintiff_name.includes('[MISSING:') ||
    !caseData.defendant_name ||
    caseData.defendant_name.includes('[MISSING:') ||
    !caseData.court_name ||
    caseData.court_name.includes('[MISSING:');

  const selectedEvs = (caseData.evidence_items || []).filter((e) =>
    entry.selectedExhibitBates.includes(e.bates_number),
  );
  const piiInFacts = entry.factBullets.some((b) => SSN_RE.test(b) || ACCT_RE.test(b));
  const piiInExhibits = selectedEvs.some((e) => (e.pii_flag_count || 0) > 0);
  const piiClean = !piiInFacts && !piiInExhibits;

  return [
    {
      id: 'caption',
      label: 'Texas Caption & Parties Complete',
      ok: !hasMissingCaption,
      detail: hasMissingCaption
        ? 'Missing court name, plaintiff, or opposing party legal name (update via Case Caption Strip).'
        : `${caseData.court_name} · ${caseData.plaintiff_name} v. ${caseData.defendant_name}`,
    },
    {
      id: 'trcp57',
      label: 'TRCP 57 Signature & Contact Info',
      ok: signerEmailOrContactPresent,
      detail: signerEmailOrContactPresent
        ? 'Pro se contact details saved for your Texas signature block.'
        : 'Add your legal name & contact info (phone/address) for the TRCP 57 signature block.',
    },
    {
      id: 'trcp21c',
      label: 'TRCP 21c Sensitive Data Check',
      ok: piiClean,
      detail: piiClean
        ? 'No unmasked SSNs or 10–16 digit account numbers detected in draft facts or attached exhibits.'
        : 'Sensitive data flagged — mask SSNs/account numbers before promoting to FINAL.',
    },
    {
      id: 'jcit_split',
      label: 'Separate-PDF eFileTexas Rule Confirmed',
      ok: entry.confirmedSeparatePdfRule,
      detail: entry.confirmedSeparatePdfRule
        ? 'Confirmed Lead Filing, Exhibits, Proposed Order & Fee Waiver stay separate PDFs.'
        : 'Tap the confirmation box below so eFileTexas will not reject a merged PDF.',
    },
  ];
}

export function buildPrintableFinalFilingHtml(
  entry: LawNotebookEntry,
  caseData: CaseDetail,
  signer: { full_name: string; phone: string; address: string; email?: string },
): string {
  const today = new Date().toLocaleDateString('en-US', { year: 'numeric', month: 'long', day: 'numeric' });
  const causeDisplay =
    caseData.case_number && !caseData.case_number.startsWith('PRO-SE-')
      ? caseData.case_number
      : '_____________________';
  const signerName =
    signer.full_name ||
    (caseData.party_role === 'defendant' ? caseData.defendant_name : caseData.plaintiff_name) ||
    '[PRO SE FILER NAME]';
  const oppName = caseData.party_role === 'defendant' ? caseData.plaintiff_name : caseData.defendant_name;

  return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>${esc(entry.title)} — ${esc(caseData.case_number)}</title>
<style>
  @page { size: letter portrait; margin: 1in; }
  body { font-family: "Times New Roman", Times, serif; font-size: 12pt; line-height: 1.5; color: #111; max-width: 7.2in; margin: 0 auto; padding: 24px; }
  .caption-table { width: 100%; border-collapse: collapse; margin-bottom: 18px; }
  .caption-table td { vertical-align: top; padding: 4px 8px; }
  .cap-left { width: 55%; border-right: 1px solid #111; }
  .cap-right { width: 45%; padding-left: 14px; }
  h1 { text-align: center; font-size: 13pt; text-transform: uppercase; letter-spacing: 0.5px; margin: 18px 0 14px; text-decoration: underline; }
  h2 { font-size: 12pt; text-transform: uppercase; margin: 16px 0 6px; }
  ol { margin: 6px 0 12px 22px; }
  li { margin-bottom: 6px; }
  .sig-block { margin-top: 28px; margin-left: 48%; }
  .rule-box { border: 1px dashed #666; padding: 8px 10px; font-size: 9.5pt; color: #333; margin-bottom: 16px; }
</style>
</head>
<body>
  <div class="rule-box">
    <strong>COURTFORGE FINAL NOTEBOOK · TEXAS PRO SE WORKING EXPORT (NON-UPL)</strong><br/>
    Public Rule Reference: ${esc(entry.ruleCitation)} · Option independently reviewed &amp; chosen by user on ${esc(entry.reviewedAtIso.slice(0, 10))}.
    Verify every line and save/print as a searchable 8.5×11 PDF before uploading to eFileTexas.gov.
  </div>

  <div style="text-align:center;font-weight:bold;margin-bottom:10px">CAUSE NO. ${esc(causeDisplay)}</div>
  <table class="caption-table">
    <tr>
      <td class="cap-left">
        <strong>${esc(caseData.plaintiff_name)}</strong>,<br/>
        &nbsp;&nbsp;&nbsp;&nbsp;Plaintiff,<br/><br/>
        v.<br/><br/>
        <strong>${esc(caseData.defendant_name)}</strong>,<br/>
        &nbsp;&nbsp;&nbsp;&nbsp;Defendant.
      </td>
      <td class="cap-right">
        &sect;&nbsp;&nbsp;&nbsp;&nbsp;IN THE ${esc(caseData.court_name.toUpperCase())}<br/>
        &sect;<br/>
        &sect;<br/>
        &sect;&nbsp;&nbsp;&nbsp;&nbsp;STATE OF TEXAS<br/>
        &sect;
      </td>
    </tr>
  </table>

  <h1>${esc(entry.title)}</h1>

  <p>TO THE HONORABLE JUDGE OF SAID COURT:</p>
  <p>NOW COMES <strong>${esc(signerName)}</strong>, appearing <em>pro se</em> (${caseData.party_role === 'defendant' ? 'Defendant' : 'Plaintiff'}), and respectfully submits this ${esc(entry.title)} (${esc(entry.ruleCitation)}), showing the Court as follows:</p>

  ${caseData.relief_band ? `<h2>I. Relief Band Statement (TRCP 47)</h2><p>As stated in party intake: ${esc(caseData.relief_band)}.</p>` : ''}

  <h2>Statement of Facts</h2>
  <ol>
    ${entry.factBullets.map((b) => `<li>${esc(b)}</li>`).join('')}
  </ol>

  ${
    entry.selectedExhibitBates.length
      ? `<h2>Referenced Exhibits (Upload Separately in eFileTexas)</h2>
         <p>The following sealed records are referenced by Binder Cross-Reference tag: <strong>${esc(entry.selectedExhibitBates.join(', '))}</strong>.</p>`
      : ''
  }

  <h2>Prayer</h2>
  <p>WHEREFORE, PREMISES CONSIDERED, ${esc(signerName)} respectfully requests that the Court consider this ${esc(entry.title)} and grant such relief to which the party may show themselves justly entitled under Texas law.</p>

  <div class="sig-block">
    Respectfully submitted,<br/><br/>
    <em>/s/ ${esc(signerName)}</em><br/>
    <strong>${esc(signerName)}</strong> (Pro Se)<br/>
    ${signer.address ? `${esc(signer.address)}<br/>` : '[Mailing Address — TRCP 57]<br/>'}
    ${signer.phone ? `Tel: ${esc(signer.phone)}<br/>` : 'Tel: [Phone — TRCP 57]<br/>'}
    ${signer.email ? `Email: ${esc(signer.email)}<br/>` : 'Email: [Required e-Service Email — TRCP 21(f)]<br/>'}
    Date: ${esc(today)}
  </div>

  ${
    entry.includeUnswornDeclaration
      ? `<hr style="margin:26px 0"/>
         <h2>Unsworn Declaration (Tex. Civ. Prac. &amp; Rem. Code &sect; 132.001)</h2>
         <p>My name is ${esc(signerName)}, my date of birth is [DOB — check TRCP 21c], and my address is ${esc(signer.address || '[Street, City, TX, ZIP]')}, United States of America. I declare under penalty of perjury that the factual statements above are true and correct based on my personal knowledge.</p>
         <p>Executed in ________________ County, State of Texas, on ${esc(today)}.</p>
         <p style="margin-top:20px"><em>/s/ ${esc(signerName)}</em> — Declarant</p>`
      : ''
  }

  ${
    entry.includeCertificateOfService
      ? `<hr style="margin:26px 0"/>
         <h2>Certificate of Service (TRCP 21a)</h2>
         <p>I certify that on ${esc(today)}, a true and correct copy of this ${esc(entry.title)} was served upon opposing party <strong>${esc(oppName)}</strong> (or counsel of record) via eFileTexas.gov e-service / certified mail / authorized TRCP 21a method.</p>
         <p style="margin-top:16px"><em>/s/ ${esc(signerName)}</em></p>`
      : ''
  }
</body>
</html>`;
}

export function renderLawCatalogHtml(
  lang: LanguageCode,
  activeCat: LawCatalogCategory,
  researchOptionId: string | null,
): string {
  const es = lang === 'es';
  if (researchOptionId) {
    const opt = TEXAS_GENERAL_FILING_OPTIONS.find((o) => o.id === researchOptionId);
    if (opt) {
      return `
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:10px;flex-wrap:wrap">
          <button type="button" class="btn-ghost" data-law-cat-back="1" style="padding:4px 10px;font-size:11.5px">← ${es ? 'Volver al Catálogo General' : 'Back to General Catalog'}</button>
          <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
            <button type="button" class="btn-ghost" data-law-opt-speak="${esc(opt.id)}" style="padding:3px 9px;font-size:11px">🔊 Replay Voice</button>
            <button type="button" class="btn-ghost" data-law-opt-stop="1" style="padding:3px 8px;font-size:11px">⏹</button>
            <span class="tag info" style="font-size:10px">📖 RESEARCH BEFORE CHOOSING · NON-UPL</span>
          </div>
        </div>
        <div class="card" style="border-color:rgba(212,168,79,0.55)">
          <div style="font-size:10px;font-weight:700;letter-spacing:0.7px;text-transform:uppercase;color:var(--brass-bright)">${esc(opt.categoryLabel)} · ${esc(opt.ruleCitation)}</div>
          <h3 style="margin:4px 0 8px;font-family:var(--font-serif);font-size:18px;color:#fff">${esc(opt.title)}</h3>
          <p style="font-size:12.5px;color:#e6edf3;line-height:1.55;margin:0 0 10px">${esc(opt.plainOverview)}</p>
          <div style="padding:9px 11px;border-radius:8px;background:rgba(88,166,255,0.08);border:1px solid rgba(88,166,255,0.28);margin-bottom:10px">
            <div style="font-size:10.5px;font-weight:700;text-transform:uppercase;color:#7dd3fc;margin-bottom:5px">Texas Public Rule &amp; Formatting Requirements</div>
            <ul style="margin:0;padding-left:18px;display:flex;flex-direction:column;gap:4px;font-size:11.8px;color:#dbe7f4;line-height:1.45">
              ${opt.texasRequirements.map((r) => `<li>${esc(r)}</li>`).join('')}
            </ul>
          </div>
          <div style="padding:8px 10px;border-radius:7px;background:rgba(212,168,79,0.10);border:1px solid rgba(212,168,79,0.35);font-size:11.5px;color:#f6e7c1;margin-bottom:12px">
            <strong>eFileTexas First-Try Rule (Texas JCIT):</strong> ${esc(opt.separatePdfNote)}
          </div>
          <div style="font-size:10.5px;color:var(--muted);margin-bottom:10px">
            🛡 <strong>User Choice Only (Tex. Gov't Code &sect; 81.101(c)):</strong> CourtForge provides neutral public Texas information and does not recommend whether this option fits your situation.
          </div>
          <button type="button" class="btn-brass" data-law-pull-draft="${esc(opt.id)}" style="width:100%;padding:9px 14px;font-size:12.5px;justify-content:center">
            ✓ ${es ? 'Revisé Esta Opción — Abrir en Cuaderno DRAFT →' : 'I Reviewed This Option — Pull Into 📒 DRAFT Notebook →'}
          </button>
        </div>
      `;
    }
  }

  const cats: Array<{ id: LawCatalogCategory; label: string }> = [
    { id: 'all', label: 'All Texas Options' },
    { id: 'start_respond', label: 'Starting / Responding' },
    { id: 'fees_time', label: 'Fees & Deadlines' },
    { id: 'evidence_sworn', label: 'Evidence & Sworn Proof' },
    { id: 'motions_post', label: 'Motions & Post-Judgment' },
  ];
  const filtered =
    activeCat === 'all'
      ? TEXAS_GENERAL_FILING_OPTIONS
      : TEXAS_GENERAL_FILING_OPTIONS.filter((o) => o.category === activeCat);

  return `
    <div style="padding:9px 11px;border-radius:8px;background:rgba(88,166,255,0.08);border:1px solid rgba(88,166,255,0.28);font-size:11.5px;color:#dbe7f4;line-height:1.45;margin-bottom:10px">
      <strong>📚 General Neutral Texas Catalog (Research Required Before Selecting):</strong>
      CourtForge does not tell you what to file. Open any option below to review its public Texas rule and eFileTexas requirements first — then choose whether to pull it into your <strong>📒 DRAFT Notebook</strong>.
    </div>
    <div style="display:flex;gap:5px;flex-wrap:wrap;margin-bottom:10px">
      ${cats
        .map(
          (c) =>
            `<button type="button" class="chip ${activeCat === c.id ? 'active' : ''}" data-law-cat="${c.id}">${esc(c.label)}</button>`,
        )
        .join('')}
    </div>
    <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(290px,1fr));gap:9px">
      ${filtered
        .map(
          (opt) => `
        <div class="card" style="margin:0;display:flex;flex-direction:column;justify-content:space-between;gap:8px">
          <div>
            <div style="font-size:10px;font-weight:700;color:var(--brass-bright);text-transform:uppercase">${esc(opt.ruleCitation)}</div>
            <strong style="font-size:13px;color:#fff;display:block;margin-top:2px">${esc(opt.title)}</strong>
            <p style="font-size:11.3px;color:var(--muted);line-height:1.4;margin:5px 0 0">${esc(opt.plainOverview.slice(0, 150))}...</p>
          </div>
          <button type="button" class="btn-ghost" data-law-research-opt="${esc(opt.id)}" style="width:100%;padding:5px 10px;font-size:11.5px;justify-content:center;border-color:var(--border-brass);color:var(--brass-bright)">
            📖 Research Option &amp; Rules →
          </button>
        </div>`,
        )
        .join('')}
    </div>
  `;
}

export function renderDraftNotebookHtml(
  caseData: CaseDetail,
  lang: LanguageCode,
  signer: { full_name: string; phone: string; address: string; email?: string },
): string {
  const es = lang === 'es';
  const drafts = getCaseNotebookEntries(caseData).filter((e) => e.status === 'draft');
  const sealedItems = (caseData.evidence_items || []).filter(
    (e) => !/\b(draft|wip|working|unsigned|unfinished)\b/i.test(e.filename || ''),
  );
  const hasSignerInfo = Boolean(signer.full_name.trim() || (signer.email || '').trim());

  if (!drafts.length) {
    return `
      <div class="card" style="text-align:center;padding:24px 18px">
        <div style="font-size:28px;margin-bottom:6px">📒</div>
        <h3 style="margin:0 0 6px;font-family:var(--font-serif);color:#fff">${es ? 'Cuaderno DRAFT Vacío' : 'Your 📒 DRAFT Notebook Is Empty'}</h3>
        <p style="font-size:12px;color:var(--muted);max-width:480px;margin:0 auto 14px;line-height:1.5">
          Browse the <strong>📚 Texas General Options Shelf</strong>, research the public rule for any filing or motion you want to prepare, and pull it into your <strong>DRAFT Notebook</strong>. Working drafts stay here (never in the Wall Safe) until verified eFile-ready.
        </p>
        <button type="button" class="btn-brass" data-law-switch-view="catalog" style="padding:7px 14px;font-size:12px">
          📚 Browse General Options Shelf →
        </button>
      </div>
    `;
  }

  return `
    <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:10px">
      <div style="font-size:11.5px;color:#fde68a">
        📒 <strong>Working Drafts (${drafts.length})</strong> — Editable here &amp; held outside your Wall Safe until all 4 eFile-Ready checks pass.
      </div>
      <button type="button" class="btn-ghost" data-law-switch-view="catalog" style="padding:4px 10px;font-size:11px">+ Research Another Option</button>
    </div>
    <div style="display:flex;flex-direction:column;gap:12px">
      ${drafts
        .map((d) => {
          const checks = evaluateDraftPreflight(d, caseData, hasSignerInfo);
          const allGreen = checks.every((c) => c.ok);
          return `
        <div class="card" style="margin:0;border-color:${allGreen ? 'rgba(74,222,128,0.52)' : 'rgba(212,168,79,0.52)'}">
          <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px;flex-wrap:wrap">
            <div>
              <span class="tag info" style="font-size:9.5px">DRAFT · NOT IN SAFE</span>
              <span style="font-size:10.5px;color:var(--muted);margin-left:6px">${esc(d.ruleCitation)}</span>
              <h4 style="margin:4px 0 2px;font-size:15px;color:#fff">${esc(d.title)}</h4>
              <div style="font-size:11px;color:var(--muted)">Reviewed by user on ${esc(d.reviewedAtIso.slice(0, 10))} · Auto-filled from ${esc(caseData.court_name)}</div>
            </div>
            <button type="button" class="btn-ghost" data-nb-delete="${esc(d.id)}" style="padding:3px 8px;font-size:11px;color:#fca5a5" title="Delete working draft">✕</button>
          </div>

          <div style="margin-top:9px;padding:8px 10px;border-radius:7px;background:rgba(13,21,34,0.75);border:1px solid var(--border)">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;margin-bottom:5px">
              <strong style="font-size:11px;color:var(--brass-bright);text-transform:uppercase">Factual Points (${d.factBullets.length})</strong>
              <button type="button" class="btn-ghost" data-nb-speak-fact="${esc(d.id)}" style="padding:2px 8px;font-size:10.5px">🎙️ Add Fact by Voice</button>
            </div>
            <div style="display:flex;flex-direction:column;gap:4px">
              ${d.factBullets
                .map(
                  (fb, i) => `
                <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:6px;font-size:11.5px;color:#dbe7f4">
                  <span>${i + 1}. ${esc(fb)}</span>
                  <button type="button" class="btn-ghost" data-nb-rm-fact="${esc(d.id)}:${i}" style="padding:1px 6px;font-size:10px;color:var(--muted)">&times;</button>
                </div>`,
                )
                .join('')}
            </div>
          </div>

          <div style="margin-top:8px;padding:8px 10px;border-radius:7px;background:rgba(13,21,34,0.75);border:1px solid var(--border)">
            <strong style="font-size:11px;color:#7dd3fc;text-transform:uppercase;display:block;margin-bottom:5px">Referenced Wall Safe Exhibits (Tap to Toggle)</strong>
            ${
              sealedItems.length
                ? `<div style="display:flex;gap:5px;flex-wrap:wrap">
                    ${sealedItems
                      .map((ev) => {
                        const on = d.selectedExhibitBates.includes(ev.bates_number);
                        return `<button type="button" class="chip ${on ? 'active' : ''}" data-nb-toggle-ex="${esc(d.id)}:${esc(ev.bates_number)}">${on ? '✓ ' : ''}${esc(ev.bates_number)} · ${esc(ev.filename.slice(0, 22))}</button>`;
                      })
                      .join('')}
                  </div>`
                : `<div style="font-size:11px;color:var(--muted)">No sealed exhibits in Safe yet — drop hard proof on your Recess Office Desk PC anytime.</div>`
            }
          </div>

          <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:8px">
            <label style="display:flex;align-items:center;gap:5px;font-size:11.5px;color:#dbe7f4;cursor:pointer">
              <input type="checkbox" data-nb-toggle-flag="${esc(d.id)}:cos" ${d.includeCertificateOfService ? 'checked' : ''} />
              Include TRCP 21a Certificate of Service
            </label>
            <label style="display:flex;align-items:center;gap:5px;font-size:11.5px;color:#dbe7f4;cursor:pointer">
              <input type="checkbox" data-nb-toggle-flag="${esc(d.id)}:decl" ${d.includeUnswornDeclaration ? 'checked' : ''} />
              Include CPRC &sect; 132.001 Unsworn Declaration
            </label>
            <label style="display:flex;align-items:center;gap:5px;font-size:11.5px;color:#fde68a;cursor:pointer">
              <input type="checkbox" data-nb-toggle-flag="${esc(d.id)}:jcit" ${d.confirmedSeparatePdfRule ? 'checked' : ''} />
              Confirm Separate-PDF eFileTexas Rule (Lead Doc / Exhibits / Order separate)
            </label>
          </div>

          <div style="margin-top:9px;padding:8px 10px;border-radius:7px;background:rgba(10,16,26,0.9);border:1px solid var(--border)">
            <div style="font-size:10.5px;font-weight:700;text-transform:uppercase;color:var(--muted);margin-bottom:5px">4-Point First-Try eFile-Ready Check</div>
            <div style="display:flex;flex-direction:column;gap:4px">
              ${checks
                .map(
                  (c) => `
                <div style="font-size:11.2px;color:${c.ok ? '#86efac' : '#fca5a5'}">
                  ${c.ok ? '✅' : '⬜'} <strong>${esc(c.label)}:</strong> <span style="color:#cbd5e1">${esc(c.detail)}</span>
                </div>`,
                )
                .join('')}
            </div>
          </div>

          <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:10px;align-items:center">
            <button type="button" class="btn-brass" data-nb-promote="${esc(d.id)}" ${allGreen ? '' : 'disabled'} style="padding:7px 14px;font-size:12px">
              📗 Promote to FINAL Notebook (eFile-Ready) →
            </button>
            ${
              !allGreen
                ? `<span style="font-size:11px;color:#fde68a">Complete all 4 checks above to unlock promotion to your FINAL Notebook.</span>`
                : ''
            }
          </div>
        </div>`;
        })
        .join('')}
    </div>
  `;
}

export function renderFinalNotebookHtml(caseData: CaseDetail, lang: LanguageCode): string {
  const es = lang === 'es';
  const finals = getCaseNotebookEntries(caseData).filter((e) => e.status === 'final');

  if (!finals.length) {
    return `
      <div class="card" style="text-align:center;padding:24px 18px">
        <div style="font-size:28px;margin-bottom:6px">📗</div>
        <h3 style="margin:0 0 6px;font-family:var(--font-serif);color:#fff">${es ? 'Cuaderno FINAL Vacío' : 'Your 📗 FINAL Notebook Is Ready'}</h3>
        <p style="font-size:12px;color:var(--muted);max-width:480px;margin:0 auto 14px;line-height:1.5">
          Filings appear in your <strong>FINAL Notebook</strong> once they pass all 4 eFile-Ready checks inside your <strong>📒 DRAFT Notebook</strong>. From here you export clean eFileTexas-ready documents and walk straight to the Clerk's Office.
        </p>
        <div style="display:flex;gap:8px;justify-content:center;flex-wrap:wrap">
          <button type="button" class="btn-brass" data-law-switch-view="draft" style="padding:7px 14px;font-size:12px">📒 Open DRAFT Notebook</button>
          <button type="button" class="btn-ghost" data-law-switch-view="catalog" style="padding:7px 14px;font-size:12px">📚 Browse General Catalog</button>
        </div>
      </div>
    `;
  }

  return `
    <div style="margin-bottom:10px;font-size:11.5px;color:#86efac">
      📗 <strong>Verified eFile-Ready Filings (${finals.length})</strong> — Checked for Texas Caption, TRCP 57 Signature, TRCP 21c Redaction &amp; Separate-PDF Standards.
    </div>
    <div style="display:flex;flex-direction:column;gap:10px">
      ${finals
        .map(
          (f) => `
        <div class="card" style="margin:0;border-color:rgba(74,222,128,0.52)">
          <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px;flex-wrap:wrap">
            <div>
              <span class="tag ok" style="font-size:9.5px">✓ FINAL · EFILE-READY</span>
              <span style="font-size:10.5px;color:var(--muted);margin-left:6px">${esc(f.ruleCitation)}</span>
              <h4 style="margin:4px 0 2px;font-size:15px;color:#fff">${esc(f.title)}</h4>
              <div style="font-size:11px;color:var(--muted)">
                Verified ${(f.promotedAtIso || f.reviewedAtIso).slice(0, 10)} · ${f.factBullets.length} fact point(s) · ${f.selectedExhibitBates.length} exhibit ref(s)
              </div>
            </div>
            <button type="button" class="btn-ghost" data-nb-demote="${esc(f.id)}" style="padding:3px 9px;font-size:11px">↩ Edit in DRAFT</button>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:10px">
            ${
              f.backendTemplateId
                ? `<button type="button" class="btn-brass" data-nb-export-docx="${esc(f.id)}" style="padding:6px 12px;font-size:11.5px">⬇ Export Official Draft (.docx)</button>`
                : ''
            }
            <button type="button" class="btn-brass" data-nb-export-print="${esc(f.id)}" style="padding:6px 12px;font-size:11.5px">🖨️ Print / Save eFile-Ready PDF</button>
            <button type="button" class="btn-ghost" data-nb-go-clerk="1" style="padding:6px 12px;font-size:11.5px;border-color:var(--border-brass);color:var(--brass-bright)">🪟 Walk to Clerk's Office (eFileTexas &amp; Receipt) →</button>
          </div>
        </div>`,
        )
        .join('')}
    </div>
  `;
}
