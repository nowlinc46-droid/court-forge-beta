/**
 * Old-School Install-Wizard "Border Guide" (1-to-1 Court Education Layer).
 * Written to NCSC / SRLN Legal-Information-Only & 6th-grade plain-language benchmarks:
 * - Always visible on the left border (no hidden toggle required to discover guidance)
 * - Synced 1-to-1 with every Podium, Door, State Cartridge, and Proceeding Track
 * - Zero legal advice, zero invented rules, $0 ongoing cost (static + browser TTS)
 */
import type { CaseDetail, LanguageCode, RoomId } from '../api/client';

export interface WizardGuideStep {
  stepNumber: number;
  roomId: RoomId;
  shortLabel: string;
  shortLabelEs: string;
  realCourtRole: string;
  ruleHeading: string;
  ruleText: string;
  whatToDo: string[];
  watchOutTrap: string;
  glossary: Array<{ term: string; plain: string }>;
  progressBadge: string;
  isComplete: boolean;
}

export const COURTHOUSE_WIZARD_ORDER: RoomId[] = [
  'podium_vault',
  'podium_discovery',
  'podium_timeline',
  'podium_deadlines',
  'clerk',
  'judge',
  'jury',
  'courtroom',
  'library',
  'appeals',
  'binder',
];

function esc(s: string | null | undefined): string {
  return String(s ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function getLegalAidLink(jurisId: string): { label: string; url: string } {
  if (jurisId === 'tx_trcp') {
    return { label: 'TexasLawHelp.org (Free Legal Info & Aid)', url: 'https://texaslawhelp.org/' };
  }
  if (jurisId === 'ca_ccp') {
    return { label: 'California Courts Self-Help Guide', url: 'https://selfhelp.courts.ca.gov/' };
  }
  if (jurisId === 'fed_frcp') {
    return { label: 'USCourts.gov — Representing Yourself', url: 'https://www.uscourts.gov/forms-rules/forms/pro-se-forms' };
  }
  return { label: 'LawHelp.org (Find Free Local Legal Aid)', url: 'https://www.lawhelp.org/' };
}

export function buildWizardGuideSteps(caseData: CaseDetail): WizardGuideStep[] {
  const c = caseData.cartridge;
  const proc = caseData.proceeding_profile;
  const truth = caseData.truth;
  const counts = truth.counts;
  const rules = c.rules || {};
  const isCrim = proc.id === 'criminal_defense';
  const isAdmin = proc.id === 'administrative';
  const isFamily = proc.id === 'family';

  const ruleCite = (key: string): string => {
    const r = rules[key];
    return r ? `${r.citation} — ${r.text}` : '[NOT SOURCED — verify on your official court website]';
  };

  const crimDiscoveryText =
    c.id === 'tx_trcp'
      ? 'Tex. Code Crim. Proc. Art. 39.14 (Michael Morton Act) & Brady v. Maryland — prosecutors must share police reports, recordings, and evidence that could help your defense.'
      : c.id === 'fed_frcp'
        ? 'Fed. R. Crim. P. 16 & Brady v. Maryland — federal prosecutors must disclose required defense records and any exculpatory evidence.'
        : c.id === 'ca_ccp'
          ? 'Cal. Penal Code § 1054.1 & Brady v. Maryland — prosecutors must disclose witness statements, reports, and exculpatory evidence.'
          : 'Brady v. Maryland (U.S. Constitution) — check your state criminal discovery statute ([NOT SOURCED FOR THIS STATE]).';

  const steps: WizardGuideStep[] = [
    {
      stepNumber: 1,
      roomId: 'podium_vault',
      shortLabel: 'My Case Vault',
      shortLabelEs: 'Bóveda de Pruebas',
      realCourtRole:
        'Courts only decide cases using proof you actually bring and authenticate — not just what you remember. This podium seals every file with a digital fingerprint (SHA-256) and assigns a tracking number (EX-001, EX-002...).',
      ruleHeading: `Evidence Rule (${c.short})`,
      ruleText: ruleCite('evidence_auth'),
      whatToDo: [
        'Drop your PDFs, receipts, letters, photos, or recordings into the right-hand drawer.',
        'Mark each file as Signed/Executed, Unsigned Draft, or Certified Copy so you never mix them up.',
        'For any audio or video file, pair it with a written transcript exhibit and pin key timestamps (like 02:14).',
      ],
      watchOutTrap:
        'Never upload private SSNs, bank numbers, or a child’s full name/DOB directly to a public court portal. Keep raw originals private here and use the Redacted E-File Copy.',
      glossary: [
        { term: 'Bates Number (EX-001)', plain: 'A page-tracking label courts use so everyone turns to the exact same document.' },
        { term: 'SHA-256 Hash', plain: 'A tamper-proof digital fingerprint proving a file was not altered.' },
      ],
      progressBadge: `${counts.evidence_sealed} Sealed`,
      isComplete: counts.evidence_sealed > 0,
    },
    {
      stepNumber: 2,
      roomId: 'podium_discovery',
      shortLabel: 'Discovery & Conflicts',
      shortLabelEs: 'Descubrimiento',
      realCourtRole: isCrim
        ? 'In criminal court, you have a constitutional right to see the evidence against you and any evidence that could help prove your innocence. You never have to answer questions that incriminate you.'
        : isAdmin
          ? 'In an agency appeal, the agency must provide the official Administrative Record (the exact files it used to decide your claim). Look for missing records or factual errors.'
          : 'Discovery is the court rule that both sides must share key documents before trial — no surprise ambush evidence. This podium surfaces leads strictly from your uploaded files for you to Accept or Reject.',
      ruleHeading: isCrim ? 'Criminal Discovery Rule' : `Discovery Rule (${c.short})`,
      ruleText: isCrim
        ? crimDiscoveryText
        : isAdmin
          ? '[NOT SOURCED FOR AGENCY] — Request your complete official Administrative Record in writing under your agency’s rules.'
          : ruleCite('discovery'),
      whatToDo: [
        'Review any Pending discovery leads or document conflicts detected inside your files.',
        'Click ✓ Accept only for real items you want tracked — or ✕ Reject to dismiss noise.',
        'Once you formally serve a discovery request, enter Date Served to track the response clock and click ✓ Mark Received when answered.',
      ],
      watchOutTrap: isCrim
        ? '5th & 6th Amendment Guardrail: Never write factual confessions or waive your right to remain silent or to request a public defender.'
        : 'Never rely on an unreviewed suggestion. Every item stays Pending until YOU click Accept or Reject.',
      glossary: [
        { term: 'Discovery', plain: 'The formal process of requesting documents or records from the other side.' },
        { term: 'Conflict / Discrepancy', plain: 'A concrete mismatch in dates, dollar amounts, or facts between two records.' },
      ],
      progressBadge: `${counts.discovery_accepted + counts.conflicts_logged} Accepted`,
      isComplete: counts.discovery_accepted + counts.conflicts_logged > 0,
    },
    {
      stepNumber: 3,
      roomId: 'podium_timeline',
      shortLabel: 'Timeline & Facts',
      shortLabelEs: 'Cronología',
      realCourtRole:
        'Judges read stories in date order first. A clean timeline connecting each date to an exhibit number (EX-001) lets the judge follow what happened in under two minutes.',
      ruleHeading: `Burden of Proof (${proc.short})`,
      ruleText: proc.burden_of_proof,
      whatToDo: [
        'Confirm dated events when uploading files, or click 🔍 Re-Read on any Vault file to approve its extracted date.',
        'Check that every key event in your story sits in chronological order with a linked exhibit.',
      ],
      watchOutTrap:
        'Do not guess missing dates. If a file has no printed date, CourtForge leaves it honestly marked [NO DATE IN FILE] until you verify it.',
      glossary: [
        { term: 'Chronology', plain: 'Your case events arranged from earliest date to latest date.' },
        { term: 'Anchor Exhibit', plain: 'The exact file (like EX-002) that proves an event happened on that date.' },
      ],
      progressBadge: `${counts.timeline_events} Events`,
      isComplete: counts.timeline_events > 0,
    },
    {
      stepNumber: 4,
      roomId: 'podium_deadlines',
      shortLabel: 'Deadlines & Clocks',
      shortLabelEs: 'Plazos Legales',
      realCourtRole:
        'Missing a court deadline can end a case automatically (default judgment or dismissal), even if your facts are right. Every clock here calculates from dates YOU verify.',
      ruleHeading: `Primary Deadline Rule (${c.short})`,
      ruleText: isCrim || isAdmin || isFamily
        ? 'Check the exact deadline printed on your Court Order, Arraignment Notice, or Agency Letter and log it as a Document-Sourced Deadline below.'
        : ruleCite('answer_deadline'),
      whatToDo: [
        'Verify your official Date Served (only enter it if you were formally served with court papers).',
        'Log any deadline printed on a Scheduling Order or Agency Notice using Add Document-Sourced Deadline.',
        'Click Export Calendar Alerts (.ics) to put 7-day, 3-day, and 1-day reminders on your phone or computer.',
      ],
      watchOutTrap:
        'CourtForge NEVER guesses your Date Served from a historical date inside a document. Always verify the exact date stamped on your Summons, Return of Service, or Court Order.',
      glossary: [
        { term: 'Date Served', plain: 'The exact day court papers were legally delivered to you — this starts the clock.' },
        { term: 'Weekend Roll Rule', plain: 'If a due date lands on a weekend or court holiday, most courts roll it to the next business day.' },
      ],
      progressBadge: `${counts.deadlines_open} Open`,
      isComplete: Boolean(truth.served_date_iso) || counts.deadlines_satisfied > 0,
    },
    {
      stepNumber: 5,
      roomId: 'clerk',
      shortLabel: "Clerk's Office",
      shortLabelEs: 'Secretaría',
      realCourtRole:
        'The Clerk’s Office is the courthouse file room. Clerks file-stamp papers, collect fees (or process fee waivers), and keep the official docket. Clerks are neutral and CANNOT give legal advice.',
      ruleHeading: `Official Portal & Fee Waiver (${c.short})`,
      ruleText: `Portal: ${c.efiling_portal}. ${ruleCite('fee_waiver')}`,
      whatToDo: [
        'Check your next step in the Ripeness Gate and download your DRAFT — NOT FILED .docx template.',
        'Run E-File Preflight & PII Scan before submitting so you catch unredacted SSNs or oversized files.',
        'After filing with your court, paste your Clerk Envelope # and log your Certified-Mail Proof of Service.',
      ],
      watchOutTrap:
        'FILING IS NOT SERVING: Filing hands your paper to the Court Clerk. Serving delivers a copy to the other side. Almost every court paper requires BOTH plus a Certificate of Service.',
      glossary: [
        { term: 'Filing', plain: 'Submitting your signed paper to the Court Clerk to become part of the official record.' },
        { term: 'Service of Process', plain: 'Legally delivering a copy of your filing to the opposing party (or their lawyer).' },
      ],
      progressBadge: caseData.answer_filed ? 'Filed' : 'Action Needed',
      isComplete: caseData.answer_filed || counts.filing_receipts_logged > 0,
    },
    {
      stepNumber: 6,
      roomId: 'judge',
      shortLabel: "Judge's Chambers",
      shortLabelEs: 'Despacho del Juez',
      realCourtRole:
        'The Judge enforces court rules, rules on written motions, and decides your case (or instructs the jury). Your Case Caption here flows into every court draft and Trial Binder automatically.',
      ruleHeading: 'Local Standing Orders',
      ruleText: ruleCite('local_standing_orders'),
      whatToDo: [
        'Enter your exact Case / Docket Number, Party Names, Court Name (include Justice vs. District or Limited vs. Unlimited), Judge Name, and Courtroom/Zoom info.',
        'Click Save Case & Court Profile so every header and caption stays 100% consistent.',
      ],
      watchOutTrap:
        'STRICT EX PARTE RULE: Never call, email, or write the Judge privately about your case. Every request to the Judge must be filed through the Clerk’s Office with a copy served on the other side.',
      glossary: [
        { term: 'Ex Parte', plain: 'Talking to the Judge without the other side included — strictly forbidden in almost all cases.' },
        { term: 'Caption', plain: 'The top header of a court paper listing the court, case number, and party names.' },
      ],
      progressBadge: caseData.court_name.includes('[MISSING:') ? 'Setup Needed' : 'Caption Set',
      isComplete: !caseData.court_name.includes('[MISSING:') && !caseData.plaintiff_name.includes('[MISSING:'),
    },
    {
      stepNumber: 7,
      roomId: 'jury',
      shortLabel: 'Jury Chambers',
      shortLabelEs: 'Sala del Jurado',
      realCourtRole: isAdmin
        ? 'Administrative agency hearings do NOT use a civil jury — an Administrative Law Judge or Hearing Officer decides based on the written record and hearing testimony.'
        : isCrim
          ? 'In criminal cases, your right to a jury trial comes from the 6th Amendment of the U.S. Constitution — not a civil jury fee.'
          : 'Most civil cases default to a Bench Trial (Judge only) unless a party files a timely written Jury Demand and pays the jury fee (or files a Fee Waiver).',
      ruleHeading: `Jury Rule (${proc.short})`,
      ruleText: proc.jury_fee_applies ? ruleCite('jury_demand') : proc.jury_note,
      whatToDo: proc.jury_fee_applies
        ? [
            'Check whether you want a Bench Trial (Judge only) or a Jury Trial before your state’s deadline.',
            'If you file a Jury Demand, unlock the Seat Tracker to record neutral notes during jury selection (Voir Dire).',
          ]
        : ['Review the constitutional or administrative hearing notice on the right — no civil jury fee applies to this track.'],
      watchOutTrap: proc.jury_fee_applies
        ? 'Peremptory strikes can NEVER be used based on race, sex, or protected class (Batson rule). Missing the jury demand deadline usually waives your civil jury right.'
        : 'Do not file a civil jury demand form in an Administrative agency hearing.',
      glossary: [
        { term: 'Bench Trial', plain: 'A trial decided by the Judge alone, with no jury.' },
        { term: 'Voir Dire', plain: 'Questioning potential jurors before trial to spot bias.' },
      ],
      progressBadge: !proc.jury_fee_applies ? 'Track Rule' : caseData.jury_demand_filed ? 'Active' : 'Bench Mode',
      isComplete: !proc.jury_fee_applies || caseData.jury_demand_filed,
    },
    {
      stepNumber: 8,
      roomId: 'courtroom',
      shortLabel: 'The Courtroom',
      shortLabelEs: 'Sala de Audiencias',
      realCourtRole:
        'On hearing day, the Judge expects organized, element-by-element proof: which claim each exhibit supports, which witnesses will testify, exact dollar math, and a clear record of every ruling.',
      ruleHeading: `Hearing Order (${proc.short})`,
      ruleText: `1) Appearances → 2) Opening → 3) ${proc.party_a_label} Proof → 4) ${proc.party_b_label} Proof → 5) Closing → 6) Order/Judgment.`,
      whatToDo: [
        'Map each factual element from your pleading to a sealed exhibit in the Claim-to-Proof Checklist.',
        'List your Witnesses (and track subpoena status) and log documented expenses/credits/offers in the arithmetic Ledger.',
        'Record motions and evidentiary objections — plus the Judge’s exact ruling — in the Hearing Preservation Log.',
      ],
      watchOutTrap:
        'Always speak directly to the Judge ("Your Honor") — never argue back and forth with the opposing party. Ask politely for a clear ruling on every objection so it is preserved on the record.',
      glossary: [
        { term: 'Subpoena', plain: 'An official court order requiring a witness to show up or produce records.' },
        { term: 'Preserving the Record', plain: 'Making an objection and getting a Judge’s ruling on the transcript so an appeals court can review it.' },
      ],
      progressBadge: `${caseData.claim_elements.length + caseData.witnesses.length + caseData.ledger_entries.length + caseData.objection_logs.length} Items`,
      isComplete:
        caseData.claim_elements.length > 0 ||
        caseData.witnesses.length > 0 ||
        caseData.ledger_entries.length > 0 ||
        caseData.objection_logs.length > 0,
    },
    {
      stepNumber: 9,
      roomId: 'library',
      shortLabel: 'Law Library',
      shortLabelEs: 'Biblioteca Legal',
      realCourtRole:
        'Courts apply published statutes, procedural rules, and real prior court opinions to your authenticated facts. Never quote an unverified rule or AI-invented case citation to a Judge.',
      ruleHeading: `Active Rule Cartridge (${c.short})`,
      ruleText: `${c.name} — every rule shown here comes from a static verified file. Anything missing is marked [NOT SOURCED].`,
      whatToDo: [
        'Read the verified procedural rules for your active state right in this drawer.',
        'Use Public Case-Law Lookup (CourtListener) to read real published court opinions — zero fabricated citations.',
      ],
      watchOutTrap:
        'Judges sanction litigants who submit fake or hallucinated AI case names. Always open and read the actual published opinion on CourtListener or an official .gov site before citing it.',
      glossary: [
        { term: 'Statute / Rule', plain: 'Written law or court procedure passed by the legislature or supreme court.' },
        { term: 'Precedent', plain: 'A real prior published court decision interpreting a rule or law.' },
      ],
      progressBadge: c.short,
      isComplete: true,
    },
    {
      stepNumber: 10,
      roomId: 'appeals',
      shortLabel: 'Appeals Desk',
      shortLabelEs: 'Apelaciones',
      realCourtRole:
        'An appeal is NOT a brand-new trial with new witnesses — it asks a higher court to review legal errors made in the trial record. Appeal deadlines are strict and rarely extended.',
      ruleHeading: `Appeal Rule (${c.short})`,
      ruleText: isCrim || isAdmin
        ? '[NOT SOURCED] — Criminal and administrative appeal deadlines are strictly jurisdictional. Check the exact deadline on your judgment or decision notice immediately.'
        : ruleCite('appeal_deadline'),
      whatToDo: [
        'Before judgment: focus on logging every motion and ruling in your Hearing Preservation Log.',
        'If a final judgment is entered, enter the official Judgment Entry Date right away to check your court-tier appeal clock and export `.ics` alerts.',
      ],
      watchOutTrap:
        'Watch your exact Court Tier! In Texas, Justice Court appeals are 21 days (only 5 days for evictions!) vs. 30 days in District/County. In California, Limited Civil is 30 days vs. 60 days Unlimited.',
      glossary: [
        { term: 'Jurisdictional Deadline', plain: 'A hard cutoff date — if missed, the appeals court loses legal power to hear the appeal.' },
        { term: "Reporter's Record", plain: 'The official word-for-word transcript of what was said at your hearing.' },
      ],
      progressBadge: caseData.judgment_entered ? 'Judgment Entered' : 'Pre-Judgment',
      isComplete: caseData.objection_logs.length > 0 || caseData.judgment_entered,
    },
    {
      stepNumber: 11,
      roomId: 'binder',
      shortLabel: 'The Binder (Export)',
      shortLabelEs: 'Expediente Final',
      realCourtRole:
        'The Center Podium brings every room together into one courtroom-ready Trial Binder PDF (with clickable Master Index, PDF bookmarks, Timeline, Witnesses, Ledger, Service Proofs, and SHA-256 Chain of Custody).',
      ruleHeading: 'Neutrality & Readiness Notice',
      ruleText:
        'Your Readiness Meter (40–90) measures file organization only — it NEVER predicts how a judge or jury will rule.',
      whatToDo: [
        'Click Download Clickable Bates PDF to inspect your complete Trial Binder.',
        'Download your Portable Case Archive (.zip) to keep an independent backup of all original files and logs.',
        'Optional: If you choose to use an external AI bot outside CourtForge, review and sign the One-Way BYOB Liability Release here.',
      ],
      watchOutTrap:
        'Always review every single page of a DRAFT — NOT FILED document and replace every [MISSING: ...] placeholder before signing or submitting to a real court.',
      glossary: [
        { term: 'Trial Binder', plain: 'Your organized hearing book with tabbed exhibits, timeline, and indexes.' },
        { term: 'Chain of Custody', plain: 'Proof showing each file’s exact SHA-256 hash from intake to hearing day.' },
      ],
      progressBadge: `${counts.readiness_score}/90`,
      isComplete: counts.evidence_sealed > 0 && !caseData.court_name.includes('[MISSING:'),
    },
  ];

  return steps;
}

export const THREE_OFFICIAL_STANDARDS = [
  {
    id: 'ncsc_srln',
    title: 'Standard 1 · Legal Information vs. Legal Advice (NCSC / SRLN & Court Staff Guidelines)',
    citation: 'NCSC / SRLN & Texas OCA Self-Help Standards',
    verbatim:
      'CAN Provide (Legal Information): Explain court rules and procedures; provide blank forms and general instructions; define legal terms; review documents for basic administrative completeness (signatures, case numbers, attachments); and provide referrals to legal aid and law libraries. CANNOT Provide (Legal Advice): Recommend legal strategy or whether to bring a case; tell you what words to use in court papers or what to say in court; interpret how the law applies to your specific facts; recommend specific private attorneys; or predict outcomes.',
  },
  {
    id: 'plain_writing',
    title: 'Standard 2 · Plain Language Benchmark (Plain Writing Act of 2010 & NACM/NCSC)',
    citation: 'Plain Writing Act of 2010, Pub. L. 111–274, § 3(3) (5 U.S.C. 301 note)',
    verbatim:
      '“The term ‘plain writing’ means writing that is clear, concise, well-organized, and follows other best practices appropriate to the subject or field and intended audience.” (Paired with NACM / NCSC 6th-grade reading level, active voice, and immediate definitions of legal terms.)',
  },
  {
    id: 'crc_10_960',
    title: 'Standard 3 · Neutrality & Availability (California Rule of Court 10.960)',
    citation: 'Cal. R. Ct. 10.960(b) & (d)',
    verbatim:
      '“(d) Neutrality and availability: The information and education provided by court self-help centers must be neutral and unbiased, and services must be available to all sides of a case.”',
  },
] as const;

export function renderWizardBorderGuideHtml(
  caseData: CaseDetail,
  activeRoom: RoomId,
  lang: LanguageCode,
  collapsed: boolean,
  isSpeaking: boolean,
  showStandardsCharter = false,
): string {
  const steps = buildWizardGuideSteps(caseData);
  const currentIdx = Math.max(
    0,
    steps.findIndex((s) => s.roomId === activeRoom),
  );
  const cur = steps[currentIdx] || steps[0];
  const prevStep = currentIdx > 0 ? steps[currentIdx - 1] : null;
  const nextStep = currentIdx < steps.length - 1 ? steps[currentIdx + 1] : null;
  const aid = getLegalAidLink(caseData.jurisdiction_id);
  const es = lang === 'es';

  if (collapsed) {
    return `
      <button class="wg-reopen-btn" id="wg-toggle-collapse" title="Open 1-to-1 Courtroom Wizard Guide">
        <span class="wg-reopen-step">${cur.stepNumber}/${steps.length}</span>
        <span>${es ? 'Guía' : 'Edu Guide'} ▶</span>
      </button>
    `;
  }

  return `
    <div class="wg-head">
      <div>
        <div class="wg-kicker">1-TO-1 COURTROOM WIZARD · STEP ${cur.stepNumber} OF ${steps.length}</div>
        <h3 class="wg-title">${esc(es ? cur.shortLabelEs : cur.shortLabel)}</h3>
      </div>
      <div style="display:flex;gap:4px;align-items:center">
        <button class="btn-ghost wg-mini-btn" id="wg-charter-btn" title="View the 3 Verbatim Court Self-Help Standards">${showStandardsCharter ? '← Room' : '📜 3 Std'}</button>
        <button class="btn-ghost wg-mini-btn" id="wg-speak" title="Read this courtroom briefing aloud ($0 browser speech)">${isSpeaking ? '⏹' : '🔊'}</button>
        <button class="btn-ghost wg-mini-btn" id="wg-toggle-collapse" title="Fold guide to border edge">◀</button>
      </div>
    </div>

    <div class="wg-progress-strip" role="list" aria-label="11-Step Courthouse Sequence">
      ${steps
        .map((s) => {
          const cls = s.roomId === cur.roomId ? 'active' : s.isComplete ? 'done' : '';
          return `<button class="wg-pip ${cls}" data-wg-room="${s.roomId}" title="Step ${s.stepNumber}: ${esc(s.shortLabel)} (${esc(s.progressBadge)})">${s.stepNumber}</button>`;
        })
        .join('')}
    </div>

    <div class="wg-body">
      ${
        showStandardsCharter
          ? `
            <div class="wg-block wg-rule-block">
              <div class="wg-lbl">Verbatim 3-Standard Self-Help Charter</div>
              <p>Every educational guide in CourtForge is strictly governed by these three published national &amp; court standards verbatim:</p>
            </div>
            ${THREE_OFFICIAL_STANDARDS.map(
              (st) => `
                <div class="wg-block">
                  <div class="wg-lbl">${esc(st.title)}</div>
                  <div class="mono" style="font-size:10px;color:var(--blue);margin-bottom:4px">${esc(st.citation)}</div>
                  <p>${esc(st.verbatim)}</p>
                </div>
              `,
            ).join('')}
          `
          : `
            <div class="wg-block">
              <div class="wg-lbl">1. What This Room Is in Real Court</div>
              <p>${esc(cur.realCourtRole)}</p>
            </div>

            <div class="wg-block wg-rule-block">
              <div class="wg-lbl">2. ${esc(cur.ruleHeading)} <span class="tag info" style="font-size:9px">Legal Info Only</span></div>
              <p>${esc(cur.ruleText)}</p>
            </div>

            <div class="wg-block">
              <div class="wg-lbl">3. Your 1-to-1 Steps Here <span class="tag ${cur.isComplete ? 'ok' : 'req'}" style="font-size:9px">${esc(cur.progressBadge)}</span></div>
              <ol class="wg-list">
                ${cur.whatToDo.map((line) => `<li>${esc(line)}</li>`).join('')}
              </ol>
            </div>

            <div class="wg-block wg-trap-block">
              <div class="wg-lbl">4. Common Pro Se Watch-Out</div>
              <p>${esc(cur.watchOutTrap)}</p>
            </div>

            <div class="wg-block">
              <div class="wg-lbl">Plain-English Court Terms</div>
              ${cur.glossary
                .map(
                  (g) => `<div class="wg-gloss"><strong>${esc(g.term)}:</strong> ${esc(g.plain)}</div>`,
                )
                .join('')}
            </div>

            <div class="wg-block" style="font-size:10.5px;color:var(--muted);padding:6px 8px">
              <strong style="color:var(--brass-bright)">3-Standard Charter (Verbatim Basis):</strong>
              Cal. R. Ct. 10.960(d) (<em>“neutral and unbiased, and services must be available to all sides of a case”</em>) ·
              Plain Writing Act § 3(3) (<em>“clear, concise, well-organized”</em>) ·
              NCSC/SRLN Legal Information Only (no legal advice).
              <button class="btn-ghost" style="padding:1px 6px;font-size:10px;margin-top:4px;display:block" id="wg-open-charter-inline">Read All 3 Verbatim Standards →</button>
            </div>
          `
      }

      <div class="wg-aid">
        <strong>Need legal advice?</strong> CourtForge gives general procedural education only.
        <a href="${esc(aid.url)}" target="_blank" rel="noopener noreferrer">${esc(aid.label)} ↗</a>
      </div>
    </div>

    <div class="wg-foot">
      <button class="btn-ghost wg-nav-btn" id="wg-prev" ${prevStep ? '' : 'disabled'}>← Back</button>
      <span class="wg-step-counter">${cur.stepNumber} / ${steps.length}</span>
      <button class="btn-brass wg-nav-btn" id="wg-next" ${nextStep ? '' : 'disabled'}>${nextStep ? `Next: ${esc(nextStep.shortLabel.split(' ')[0])} →` : '✓ All 11 Steps'}</button>
    </div>
  `;
}

export function buildSpokenBriefingText(caseData: CaseDetail, activeRoom: RoomId): string {
  const steps = buildWizardGuideSteps(caseData);
  const cur = steps.find((s) => s.roomId === activeRoom) || steps[0];
  return [
    `Step ${cur.stepNumber} of ${steps.length}: ${cur.shortLabel}.`,
    cur.realCourtRole,
    `Applicable rule: ${cur.ruleText}`,
    `What to do here: ${cur.whatToDo.join(' ')}`,
    `Watch out: ${cur.watchOutTrap}`,
  ].join(' ');
}
