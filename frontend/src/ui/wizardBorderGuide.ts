/**
 * 1-to-1 Courtroom Border Guide — Consistent 6th–8th Grade "Tech Layman" Voice (EN & ES).
 * Written to the 3 Official Court Self-Help Standards:
 *  - NCSC / SRLN Legal-Information-Only (never legal advice)
 *  - Plain Writing Act of 2010 § 3(3) (6th–8th grade plain language, tech & court jargon translated simply)
 *  - Cal. R. Ct. 10.960(d) (neutral and available to both sides of a case)
 */
import type { CaseDetail, LanguageCode, RoomId } from '../api/client';

export interface WizardGuideStep {
  stepNumber: number;
  roomId: RoomId;
  shortLabel: string;
  shortLabelEs: string;
  realCourtRole: string;
  ruleHeading: string;
  ruleHeadingEs: string;
  ruleText: string;
  whatToDo: string[];
  watchOutTrap: string;
  glossary: Array<{ term: string; plain: string; termEs: string; plainEs: string }>;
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

function getLegalAidLink(_jurisId: string): { label: string; url: string } {
  return { label: 'TexasLawHelp.org (Free Texas Legal Info & Aid)', url: 'https://texaslawhelp.org/' };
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
  const isPlaintiff = proc.id === 'civil_plaintiff' || (proc.id === 'business_litigation' && caseData.party_role === 'plaintiff');

  const ruleCite = (key: string): string => {
    const r = rules[key];
    return r ? `${r.citation} — ${r.text}` : '[NOT SOURCED — check your official court website]';
  };

  const crimDiscoveryText =
    'Tex. Code Crim. Proc. Art. 39.14 (Michael Morton Act) & Brady v. Maryland — Texas prosecutors must share police reports, videos, and any proof that could help your defense.';

  const crimFeeText =
    'Tex. Code Crim. Proc. Art. 26.04 — if you cannot afford a lawyer in Texas, you can ask the court for a free court-appointed defense lawyer and waived fees.';

  const crimAppealText =
    'Tex. R. App. P. 26.2 — usually 30 days after your sentence is announced in Texas court (90 days if a timely motion for new trial is filed). Always verify with defense counsel.';

  const steps: WizardGuideStep[] = [
    {
      stepNumber: 1,
      roomId: 'podium_vault',
      shortLabel: 'My Case Vault',
      shortLabelEs: 'Bóveda de Pruebas',
      realCourtRole:
        'Think of this podium like a locked digital evidence box. Judges decide cases using real papers, photos, and receipts — not just memory. Every file you drop in gets a tamper-evident seal that proves it was never altered, plus a clean tag (EX-001, EX-002) so everyone turns to the same page.',
      ruleHeading: `Evidence Rule (${c.short})`,
      ruleHeadingEs: `Regla de Pruebas (${c.short})`,
      ruleText: isAdmin ? '[NOT SOURCED FOR AGENCY] — Keep clean copies of every medical, work, or agency record you want reviewed.' : ruleCite('evidence_auth'),
      whatToDo: [
        'Drag and drop your PDFs, photos, receipts, letters, or recordings into the box on the right.',
        'Mark whether each paper is a Signed Copy, an Unsigned Draft, or a Certified Copy so nothing gets mixed up.',
        'For any audio or video file, link it to a written transcript and pin exact time stamps (like 02:14) so the Judge can jump right to that moment.',
      ],
      watchOutTrap:
        'Never upload private Social Security numbers, bank numbers, or a child’s full name/birthday straight to a public court website. Keep your raw originals safe here, and use the Redacted Copy when filing.',
      glossary: [
        {
          term: 'Exhibit Tag (Bates / EX-001)',
          plain: 'A simple page label courts use — like a sticky tab — so the Judge and both sides flip to the exact same file.',
          termEs: 'Etiqueta de Anexo (Bates / EX-001)',
          plainEs: 'Un código ordenado (como una pestaña) para que el Juez y todos abran exactamente la misma página.',
        },
        {
          term: 'Tamper-Evident Safe Seal',
          plain: 'An automatic lock calculated from the file’s data when it enters your Safe. If even one comma changes later, the seal alerts you immediately.',
          termEs: 'Sello de Integridad de la Caja Fuerte',
          plainEs: 'Un sello automático calculado cuando el archivo entra a tu Caja Fuerte. Si alguien cambia una sola letra después, el sello avisa de inmediato.',
        },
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
        ? 'In criminal court, you have a constitutional right to see the evidence against you — and anything that could help clear your name. This podium flags records mentioned inside your files so you can review them one by one.'
        : isAdmin
          ? 'In an agency appeal, the agency must share the official file it used to decide your claim. This podium helps you spot missing records or mix-ups in the paperwork.'
          : 'In regular civil court, both sides have to share key papers before trial — no surprise ambush evidence. Think of this podium like a smart highlighter: it ONLY flags items found inside files you uploaded, and nothing joins your case until you click Accept.',
      ruleHeading: isCrim ? 'Criminal Discovery Rule' : `Document Swap Rule (${c.short})`,
      ruleHeadingEs: isCrim ? 'Regla Penal de Pruebas' : `Regla de Descubrimiento (${c.short})`,
      ruleText: isCrim
        ? crimDiscoveryText
        : isAdmin
          ? '[NOT SOURCED FOR AGENCY] — Ask the agency in writing for your complete official claim file / Administrative Record.'
          : ruleCite('discovery'),
      whatToDo: [
        'Look through any Pending cards showing a missing document or a mismatch between two files.',
        'Click ✓ Accept only for real items you want to track — or click ✕ Reject to clear out noise.',
        'After you formally send a document request, enter the date you sent it to watch the reply countdown, then click ✓ Mark Received when it arrives.',
      ],
      watchOutTrap: isCrim
        ? '5th & 6th Amendment Watch-Out: Never type confessions or give up your right to stay silent or to ask for a free Public Defender.'
        : 'Nothing here is automatic legal advice. Every card stays on hold until YOU read it and click Accept or Reject.',
      glossary: [
        {
          term: 'Discovery (Document Swap)',
          plain: 'The formal court process where each side asks the other side for papers, emails, or records before trial.',
          termEs: 'Descubrimiento (Intercambio)',
          plainEs: 'El paso formal donde cada parte pide documentos o registros a la otra antes de la audiencia.',
        },
        {
          term: 'Document Conflict',
          plain: 'A real mismatch between two files — like an invoice saying you owe money while your receipt shows you already paid.',
          termEs: 'Conflicto de Documentos',
          plainEs: 'Una contradicción concreta entre dos archivos, como una fecha o cantidad de dinero que no cuadra.',
        },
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
        'Judges are busy and read stories in date order first. Think of this podium like a clean visual story line: every date points straight to a locked exhibit tag (like EX-002) so the Judge can follow what happened in two minutes.',
      ruleHeading: `Who Has to Prove What (${proc.short})`,
      ruleHeadingEs: `Quién Debe Probar Qué (${proc.short})`,
      ruleText: proc.burden_of_proof,
      whatToDo: [
        'When you drop in a dated paper, approve its date on the popup card — or click 🔍 Re-Read on any file in your Vault.',
        'Scan your timeline from top to bottom so your story flows cleanly from earliest date to latest date.',
      ],
      watchOutTrap:
        'Never guess a missing date. If a photo or note has no printed date, CourtForge leaves it honestly marked [NO DATE IN FILE] until you confirm when it happened.',
      glossary: [
        {
          term: 'Chronology (Timeline)',
          plain: 'Your story lined up in exact calendar order from start to finish.',
          termEs: 'Cronología',
          plainEs: 'Los hechos de tu caso ordenados de la fecha más antigua a la más reciente.',
        },
        {
          term: 'Anchor Exhibit',
          plain: 'The exact file (like EX-002) that proves an event really happened on that day.',
          termEs: 'Anexo de Respaldo',
          plainEs: 'El archivo exacto (como EX-002) que demuestra lo que pasó en esa fecha.',
        },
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
        'Missing a court deadline is the #1 way people lose a case by accident — even when they are 100% right on the facts. This podium works like a smart alarm clock built ONLY from official dates YOU confirm.',
      ruleHeading: `Main Deadline Rule (${c.short})`,
      ruleHeadingEs: `Regla Principal de Plazos (${c.short})`,
      ruleText: isCrim || isAdmin || isFamily || isPlaintiff
        ? 'Check the exact due date printed on your Court Order, Arraignment Notice, Right-to-Sue letter, or Agency Decision, and add it as a Document-Sourced Deadline on the right.'
        : ruleCite('answer_deadline'),
      whatToDo: [
        isCrim
          ? 'Add your Arraignment, Pretrial, or Motion dates from your official court papers under Document-Sourced Deadlines.'
          : isAdmin
            ? 'Add the exact appeal or hearing deadline printed on your Agency Notice under Document-Sourced Deadlines.'
            : isPlaintiff || isFamily
              ? 'Add any court hearing, scheduling order, or filing deadline from your official notice under Document-Sourced Deadlines.'
              : 'Enter the exact Date Served from your summons or citation (only if you were formally served with court papers).',
        'Double-check any custom due date printed on a Court Order or Agency Notice.',
        'Click Export Calendar Alerts (.ics) — one double-click drops 7-day, 3-day, and 1-day alarms right onto your phone or computer calendar.',
      ],
      watchOutTrap:
        'CourtForge NEVER guesses your service date from a random old date inside a letter. Always check the exact stamp on your Summons, Return of Service, or Court Order.',
      glossary: [
        {
          term: isCrim ? 'Arraignment / Order Date' : isAdmin ? 'Agency Notice Date' : 'Date Served',
          plain: isCrim
            ? 'The official court date when charges are read or a judge sets your next deadline.'
            : isAdmin
              ? 'The date printed on your official agency decision letter that starts your appeal window.'
              : 'The exact day court papers were legally handed or delivered to you — that is what starts the clock.',
          termEs: isCrim ? 'Fecha de Lectura de Cargos' : isAdmin ? 'Fecha de Notificación' : 'Fecha de Notificación (Date Served)',
          plainEs: 'El día oficial en que te entregaron los papeles del tribunal o agencia — ese día empieza a correr el reloj.',
        },
        {
          term: 'Weekend Roll Rule',
          plain: 'If a due date lands on Saturday, Sunday, or a court holiday, most courts push it to the next open business day.',
          termEs: 'Regla de Fin de Semana',
          plainEs: 'Si un plazo cae en fin de semana o día festivo, la mayoría de los tribunales lo mueven al siguiente día hábil.',
        },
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
        'The Clerk’s Office is the courthouse front desk and file room. Clerks stamp your papers, log them into the official record, and handle filing fees or fee waivers. Clerks stay neutral and cannot give legal advice.',
      ruleHeading: isCrim ? `Appointed Counsel & Portal (${c.short})` : `Official Portal & Fee Waiver (${c.short})`,
      ruleHeadingEs: isCrim ? `Defensor Público y Portal (${c.short})` : `Portal Oficial y Exención (${c.short})`,
      ruleText: isCrim
        ? `Portal: ${c.efiling_portal}. ${crimFeeText}`
        : `Portal: ${c.efiling_portal}. ${ruleCite('fee_waiver')}`,
      whatToDo: [
        'Check the traffic-light cards on the right and download your Word draft (marked DRAFT — NOT FILED).',
        'Run the E-File Preflight & Privacy Scan before uploading to catch unredacted SSNs, oversized PDFs, or damaged files.',
        'After you file on your court’s official website, paste your Clerk Envelope # here and log your Certified Mail proof.',
      ],
      watchOutTrap:
        'FILING IS NOT SERVING: Filing gives your paper to the Court Clerk. Serving delivers a copy to the other side. Almost every court paper requires BOTH.',
      glossary: [
        {
          term: 'Filing (e-Filing)',
          plain: 'Turning your finished, signed paper in to the Court Clerk (online or in person) so it becomes part of the case.',
          termEs: 'Presentación (Filing)',
          plainEs: 'Entregar tu documento firmado al Secretario del Tribunal para que quede registrado oficialmente.',
        },
        {
          term: 'Service (Delivering a Copy)',
          plain: 'Sending or handing a legal copy of your filing to the other side — like Certified Mail or a process server.',
          termEs: 'Notificación (Service)',
          plainEs: 'Entregar legalmente una copia de tu escrito a la otra parte (por ejemplo, correo certificado).',
        },
      ],
      progressBadge: caseData.judgment_entered ? 'Post-Judgment' : caseData.answer_filed ? 'Filed' : 'Action Needed',
      isComplete: caseData.answer_filed || counts.filing_receipts_logged > 0,
    },
    {
      stepNumber: 6,
      roomId: 'judge',
      shortLabel: 'User Recess Office',
      shortLabelEs: 'Oficina de Receso',
      realCourtRole:
        'Your quiet private courthouse prep room — because parties never walk into a Judge’s Chambers privately. Use this office to verify your Case ID Card (caption, court tier, and hearing room), check off procedural milestones, and review courtroom decorum before stepping into the Courtroom.',
      ruleHeading: 'Local Court Rules',
      ruleHeadingEs: 'Reglas Locales del Tribunal',
      ruleText: ruleCite('local_standing_orders'),
      whatToDo: [
        'Fill in your Texas Cause Number, Party Names, Your Side, and pick your exact Texas Court Tier (Justice Court, Eviction TRCP 510, County Court at Law, or District Court).',
        'Click Save Case & Court Profile so every header and clock across the whole app stays in sync.',
      ],
      watchOutTrap:
        'NO PRIVATE MESSAGES TO THE JUDGE (Ex Parte Rule): Never call, email, or message the Judge privately about your case. Everything has to go through the Clerk’s Office with a copy to the other side.',
      glossary: [
        {
          term: 'Case Caption (Top Header)',
          plain: 'The top block on every court paper showing the court name, case number, and who is suing whom.',
          termEs: 'Encabezado (Caption)',
          plainEs: 'La parte superior de todo documento judicial con el nombre del tribunal, número de caso y las partes.',
        },
        {
          term: 'Ex Parte (One-Sided Contact)',
          plain: 'Talking to the Judge without the other side included — almost always strictly banned.',
          termEs: 'Contacto Ex Parte',
          plainEs: 'Hablar con el Juez sin incluir a la otra parte — casi siempre está prohibido.',
        },
      ],
      progressBadge: caseData.court_name.includes('[MISSING:') ? 'Setup Needed' : 'Caption Set',
      isComplete: !caseData.court_name.includes('[MISSING:') && !caseData.plaintiff_name.includes('[MISSING:'),
    },
    {
      stepNumber: 7,
      roomId: 'courtroom',
      shortLabel: 'The Courtroom',
      shortLabelEs: 'Sala de Audiencias',
      realCourtRole:
        'On hearing day, staying organized beats talking fast. This room is your hearing dashboard: match each point you need to prove to a locked file, list your witnesses, add up your receipts, and log every ruling the Judge makes.',
      ruleHeading: `How a Hearing Flows (${proc.short})`,
      ruleHeadingEs: `Orden de la Audiencia (${proc.short})`,
      ruleText: `1) Check-in → 2) Short Opening → 3) ${proc.party_a_label} Presents Proof → 4) ${proc.party_b_label} Presents Proof → 5) Short Closing → 6) Judge’s Decision.`,
      whatToDo: [
        'Match each point in your case to an Exhibit Tag (EX-001) in the Claim-to-Proof Checklist.',
        'List your Witnesses (and track whether they are voluntary or need a subpoena) and add up bills, payments, or offers in the Money Ledger.',
        'Write down any objection or motion — and what the Judge ruled — in the Hearing Ruling Log so it is saved if you ever appeal.',
      ],
      watchOutTrap:
        'Always talk directly to the Judge ("Your Honor") — never get pulled into arguing back and forth with the other side. Politely ask for a clear ruling on any objection.',
      glossary: [
        {
          term: 'Subpoena (Court Order to Show Up)',
          plain: 'An official paper ordering a witness to come testify or bring specific records.',
          termEs: 'Citación Judicial (Subpoena)',
          plainEs: 'Una orden oficial del tribunal que obliga a un testigo a presentarse o entregar documentos.',
        },
        {
          term: 'Preserving the Record',
          plain: 'Making your objection out loud and getting the Judge’s ruling on the transcript so a higher court can review it later.',
          termEs: 'Preservar el Acta',
          plainEs: 'Hacer una objeción clara y obtener respuesta del Juez para que quede grabada si luego necesitas apelar.',
        },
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
        'Judges apply real written rules and real past court decisions to your facts. Think of this room like a verified reference shelf: every rule here comes from a static verified file — zero made-up AI case names.',
      ruleHeading: `Loaded Rule Pack (${c.short})`,
      ruleHeadingEs: `Reglas Cargadas (${c.short})`,
      ruleText: `${c.name} — every rule shown here is checked against official sources. Anything not loaded yet says [NOT SOURCED].`,
      whatToDo: [
        'Skim the verified rules for your court right in the drawer on the right.',
        'Use the CourtListener search box to look up real published court opinions directly on a trusted public legal database.',
      ],
      watchOutTrap:
        'Judges fine people who turn in fake case names invented by chatbots. Always open and read the real court opinion before mentioning it in court.',
      glossary: [
        {
          term: 'Statute / Court Rule',
          plain: 'Written laws passed by lawmakers or official court procedure books.',
          termEs: 'Ley / Regla Procesal',
          plainEs: 'Normas escritas que explican cómo deben funcionar los casos en ese tribunal.',
        },
        {
          term: 'Precedent (Past Ruling)',
          plain: 'A real earlier court decision explaining how a rule worked in a similar situation.',
          termEs: 'Precedente',
          plainEs: 'Una decisión real anterior de un tribunal sobre cómo se aplica una regla.',
        },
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
        'An appeal is NOT a do-over trial with new witnesses — it asks a higher court to check whether a legal mistake happened in the record. Appeal clocks are super strict and short.',
      ruleHeading: `Appeal Window (${c.short})`,
      ruleHeadingEs: `Ventana de Apelación (${c.short})`,
      ruleText: isCrim
        ? crimAppealText
        : isAdmin
          ? '[NOT SOURCED FOR AGENCY] — Agency appeal clocks are printed right on your official Decision Letter. Log that exact date right away.'
          : ruleCite('appeal_deadline'),
      whatToDo: [
        'Before a final decision: focus on saving every motion and Judge’s ruling inside the Courtroom room.',
        'Once a final judgment or decision is signed: enter that exact date here right away, check your countdown, download your Notice of Appeal starter draft, and export phone calendar alerts (.ics).',
      ],
      watchOutTrap:
        'Check your exact Texas Court Tier! A Texas Justice Court eviction appeal is ONLY 5 days (TRCP 510.9), other Justice Court cases are 21 days (TRCP 506.1), and District/County Court appeals are 30 days (TRAP 26.1).',
      glossary: [
        {
          term: 'Hard Cutoff (Jurisdictional Deadline)',
          plain: 'A strict deadline where the appeals court legally loses the power to hear your appeal if you file even one day late.',
          termEs: 'Plazo Estricto (Jurisdiccional)',
          plainEs: 'Una fecha límite definitiva: si se pasa por un solo día, el tribunal de apelación puede perder el poder de revisar tu caso.',
        },
        {
          term: "Reporter's Record (Transcript)",
          plain: 'The official word-for-word written copy of everything said out loud at your hearing.',
          termEs: 'Transcripción de Audiencia',
          plainEs: 'El registro escrito palabra por palabra de todo lo que se dijo durante tu audiencia.',
        },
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
        'The Center Podium pulls all 10 rooms into one neat, clickable Trial Binder PDF — complete with a Table of Contents, sidebar bookmarks, your Timeline, Witnesses, Money Ledger, Service Proofs, and every file’s digital fingerprint.',
      ruleHeading: 'How Your 40–90 Folder Meter Works',
      ruleHeadingEs: 'Cómo Funciona tu Medidor (40–90)',
      ruleText:
        'Your meter starts at 42 and stops at 90 (never 100, because software cannot predict how a Judge rules). Points come strictly from organization: +4 per sealed file (max +20), +4 per proven claim link (max +12), +2 per timeline date (max +8), +2 per accepted conflict (max +4), and +4 once your opening paper is filed.',
      whatToDo: [
        'Click Download Clickable Bates PDF to preview your complete courtroom Trial Binder.',
        'Click 🔎 Audit Missing Fields to get a 1-click checklist of any blank [MISSING] spots left before filing.',
        'Download your Portable Case Archive (.zip) anytime to keep a full offline backup of all your original files and logs.',
      ],
      watchOutTrap:
        'Always read every page of a DRAFT — NOT FILED document and fill in every [MISSING: ...] blank before signing or turning it in to a real court.',
      glossary: [
        {
          term: 'Trial Binder PDF',
          plain: 'One organized courtroom book with clickable tabs so you or the Judge can jump to any proof in one tap.',
          termEs: 'Carpeta de Juicio PDF',
          plainEs: 'Un solo libro digital organizado con enlaces clicables para saltar a cualquier prueba al instante.',
        },
        {
          term: 'Chain of Custody Manifest',
          plain: 'A clean summary sheet listing every file’s exact digital fingerprint from the moment you added it.',
          termEs: 'Cadena de Custodia',
          plainEs: 'Una hoja resumen con la huella digital exacta de cada archivo desde que lo guardaste.',
        },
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
      '“The term ‘plain writing’ means writing that is clear, concise, well-organized, and follows other best practices appropriate to the subject or field and intended audience.” (Paired with NACM / NCSC 6th–8th grade reading level, active voice, and immediate plain definitions of legal & tech terms.)',
  },
  {
    id: 'crc_10_960',
    title: 'Standard 3 · Neutrality & Availability (California Rule of Court 10.960)',
    citation: 'Cal. R. Ct. 10.960(b) & (d)',
    verbatim:
      '“(d) Neutrality and availability: The information and education provided by court self-help centers must be neutral and unbiased, and services must be available to all sides of a case.”',
  },
] as const;

export interface StepGateBadge {
  label: string;
  labelEs: string;
  tone: 'req' | 'blocked' | 'only' | 'ok' | 'info';
}

export function getStepGateBadge(caseData: CaseDetail, roomId: RoomId): StepGateBadge | null {
  if (roomId === 'podium_discovery') {
    if (caseData.judgment_entered) {
      return { label: 'CLOSED · POST-JUDGMENT', labelEs: 'CERRADO · POST-FALLO', tone: 'blocked' };
    }
    if (!caseData.discovery_open) {
      return { label: '🔒 GATED', labelEs: '🔒 BLOQUEADO', tone: 'blocked' };
    }
    return { label: '✓ OPEN', labelEs: '✓ ABIERTO', tone: 'ok' };
  }
  if (roomId === 'clerk') {
    if (caseData.judgment_entered) {
      return { label: 'CLOSED · POST-JUDGMENT', labelEs: 'CERRADO · POST-FALLO', tone: 'blocked' };
    }
    if (!caseData.answer_filed) {
      return { label: 'REQUIRED', labelEs: 'REQUERIDO', tone: 'req' };
    }
    return { label: '✓ FILED', labelEs: '✓ PRESENTADO', tone: 'ok' };
  }
  if (roomId === 'appeals') {
    if (caseData.judgment_entered) {
      return { label: '🔴 ONLY OPTION', labelEs: '🔴 ÚNICA OPCIÓN', tone: 'only' };
    }
    return { label: '🔒 GATED', labelEs: '🔒 BLOQUEADO', tone: 'blocked' };
  }
  return null;
}

const STEP_ES_COPY: Record<
  RoomId,
  { role: string; steps: string[]; trap: string }
> = {
  podium_vault: {
    role: 'Piensa en este podio como una caja fuerte digital para tus pruebas. Los jueces deciden con papeles, recibos y fotos reales, no solo de memoria. Cada archivo que subes queda sellado para probar que nadie lo alteró y recibe una etiqueta ordenada (EX-001, EX-002).',
    steps: [
      'Arrastra tus PDFs, fotos, recibos, cartas o grabaciones al cuadro de la derecha.',
      'Marca si el documento está Firmado, es Borrador o Copia Certificada para no confundir versiones.',
      'Si subes audio o video, vincúlalo con su transcripción escrita y marca los minutos clave (por ejemplo 02:14).',
    ],
    trap: 'Nunca subas números de Seguro Social, cuentas bancarias o el nombre completo de un menor a un portal público. Guarda tus originales aquí y usa la Copia Redactada al presentar.',
  },
  podium_discovery: {
    role: 'En el tribunal, las partes deben compartir sus documentos importantes antes del juicio para evitar sorpresas. Este podio funciona como un marcador inteligente: solo muestra tarjetas sacadas de tus propios archivos y nada entra a tu expediente hasta que tú haces clic en Aceptar.',
    steps: [
      'Revisa cada tarjeta Pendiente sobre documentos mencionados o contradicciones entre archivos.',
      'Haz clic en ✓ Aceptar solo si realmente quieres incluirlo, o en ✕ Rechazar para descartarlo.',
      'Cuando envíes una solicitud formal, guarda la fecha de envío para ver el reloj y marca ✓ Recibido cuando te contesten.',
    ],
    trap: 'Nada aquí es asesoría legal automática. Cada tarjeta queda en espera hasta que tú decides Aceptar o Rechazar.',
  },
  podium_timeline: {
    role: 'Los jueces leen las historias en orden de fechas primero. Este podio arma una línea de tiempo limpia donde cada fecha apunta directo a una prueba sellada (EX-002) para que el Juez entienda todo en dos minutos.',
    steps: [
      'Aprueba las fechas detectadas al subir archivos o haz clic en 🔍 Releer en cualquier archivo de tu Bóveda.',
      'Revisa que tu historia avance en orden claro de la fecha más antigua a la más reciente.',
    ],
    trap: 'No adivines fechas que no aparecen en el papel. Si un archivo no tiene fecha impresa, CourtForge lo deja marcado honestamente como [NO DATE IN FILE].',
  },
  podium_deadlines: {
    role: 'Perder una fecha límite es la forma más común de perder un caso por accidente, aunque tengas la razón. Este podio funciona como un reloj despertador basado únicamente en fechas oficiales que tú confirmas.',
    steps: [
      'Revisa tu fecha oficial (Fecha de Notificación, Orden del Tribunal o Carta de Agencia) y confírmala.',
      'Agrega cualquier plazo impreso en una orden o carta usando Agregar Plazo de Documento.',
      'Haz clic en Exportar Alertas de Calendario (.ics) para guardar avisos de 7, 3 y 1 día en tu teléfono.',
    ],
    trap: 'CourtForge nunca adivina tu fecha de notificación a partir de una fecha vieja dentro de una carta. Verifica siempre la fecha estampada en tu citación u orden.',
  },
  clerk: {
    role: 'La Secretaría es la ventanilla oficial del tribunal. Allí reciben tus escritos, los sellan, cobran cuotas (o procesan exenciones de pago) y llevan el expediente oficial. El personal es neutral y no puede dar asesoría legal.',
    steps: [
      'Revisa las tarjetas semáforo a la derecha y descarga tu borrador Word (marcado DRAFT — NOT FILED).',
      'Ejecuta la Revisión E-File y Privacidad antes de subir nada para detectar números privados o archivos dañados.',
      'Después de presentar en el portal oficial del tribunal, pega tu número de sobre aquí y registra tu correo certificado.',
    ],
    trap: 'PRESENTAR NO ES NOTIFICAR: Presentar entrega tu papel al Secretario. Notificar entrega copia a la otra parte. Casi todos los escritos necesitan ambos pasos.',
  },
  judge: {
    role: 'El Juez dirige la audiencia y resuelve las peticiones escritas. Piensa en esta sala como la Tarjeta de Identidad de tu caso: los datos que guardes aquí llenan automáticamente el encabezado de cada borrador y de tu Carpeta de Juicio.',
    steps: [
      'Guarda tu número de caso, los nombres de las partes, tu rol (Demandante o Demandado) y elige tu Nivel de Tribunal exacto.',
      'Haz clic en Guardar Perfil del Caso para mantener todos los encabezados y plazos sincronizados.',
    ],
    trap: 'PROHIBIDO ESCRIBIR EN PRIVADO AL JUEZ (Regla Ex Parte): Nunca llames ni envíes correos directos al Juez. Todo debe ir por escrito ante la Secretaría con copia a la otra parte.',
  },
  courtroom: {
    role: 'El día de la audiencia, estar organizado vale más que hablar rápido. Aquí conectas cada punto de tu caso con una prueba sellada, anotas tus testigos, sumas tus gastos o pagos y registras cada decisión del Juez.',
    steps: [
      'Vincula cada punto que debes demostrar a un anexo sellado (EX-001) en tu Lista de Pruebas.',
      'Registra tus testigos y anota recibos, pagos u ofertas en el Libro Contable.',
      'Anota cada objeción y la respuesta del Juez en el Registro de Audiencia para proteger tu expediente.',
    ],
    trap: 'Habla siempre directamente al Juez ("Su Señoría") y nunca te enganches a discutir directamente con la otra parte.',
  },
  library: {
    role: 'Los jueces aplican reglas escritas reales y decisiones anteriores reales a tus pruebas. Esta sala es tu estantería verificada: cada regla viene de archivos revisados, cero citas inventadas por inteligencia artificial.',
    steps: [
      'Lee las reglas verificadas cargadas para tu tribunal en el panel de la derecha.',
      'Usa el buscador de CourtListener para consultar decisiones judiciales públicas reales.',
    ],
    trap: 'Los jueces sancionan a quienes entregan citas falsas inventadas por bots. Abre y lee siempre la decisión real antes de citarla.',
  },
  appeals: {
    role: 'Una apelación NO es un juicio nuevo con testigos nuevos: le pide a un tribunal superior revisar si hubo un error legal en el expediente. Los plazos de apelación son muy cortos y estrictos.',
    steps: [
      'Antes de la sentencia final, guarda cada objeción y decisión del Juez en la Sala de Audiencias.',
      'Si se dicta una sentencia final, registra aquí la fecha exacta de inmediato, descarga tu borrador de Aviso de Apelación y exporta tus alertas (.ics).',
    ],
    trap: 'Revisa tu Nivel de Tribunal: en Texas una apelación de desalojo (eviction) vence en SOLO 5 días (21 días en otros casos de Tribunal de Paz, 30 en Distrito/Condado).',
  },
  binder: {
    role: 'El Podio Central junta las 10 salas en una sola Carpeta de Juicio PDF clicable, con índice, marcadores laterales, Cronología, Testigos, Libro Contable y las huellas digitales de cada archivo.',
    steps: [
      'Haz clic en Descargar Carpeta PDF con Bates para revisar tu libro completo de audiencia.',
      'Usa 🔎 Auditar Campos Faltantes para ver cualquier espacio [MISSING] con botones directos a cada sala.',
      'Descarga tu Archivo Portable (.zip) para guardar una copia completa en tu computadora.',
    ],
    trap: 'Revisa cada página de cualquier borrador DRAFT — NOT FILED y completa cada espacio [MISSING: ...] antes de firmar o presentar.',
  },
};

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
  const esCopy = STEP_ES_COPY[cur.roomId];
  const curGate = getStepGateBadge(caseData, cur.roomId);

  if (collapsed) {
    return `
      <button class="wg-reopen-btn" id="wg-toggle-collapse" title="${es ? 'Abrir Guía Paso a Paso' : 'Open 1-to-1 Courtroom Guide'}">
        <span class="wg-reopen-step">${cur.stepNumber}/${steps.length}</span>
        <span>${es ? 'Guía' : 'Edu Guide'} ▶</span>
      </button>
    `;
  }

  return `
    <div class="wg-head">
      <div>
        <div class="wg-kicker">${es ? `GUÍA 1-A-1 EN LENGUAJE CLARO · PASO ${cur.stepNumber} DE ${steps.length}` : `1-TO-1 PLAIN-ENGLISH GUIDE · STEP ${cur.stepNumber} OF ${steps.length}`}</div>
        <h3 class="wg-title">${esc(es ? cur.shortLabelEs : cur.shortLabel)}${curGate ? ` <span class="tag ${curGate.tone === 'only' ? 'req' : curGate.tone}" style="font-size:9px;vertical-align:middle">${esc(es ? curGate.labelEs : curGate.label)}</span>` : ''}</h3>
      </div>
      <div style="display:flex;gap:4px;align-items:center">
        <button class="btn-ghost wg-mini-btn" id="wg-charter-btn" title="${es ? 'Ver los 3 Estándares Oficiales de Autoayuda' : 'View the 3 Official Court Self-Help Standards'}">${showStandardsCharter ? (es ? '← Sala' : '← Room') : (es ? '📜 3 Est.' : '📜 3 Std')}</button>
        <button class="btn-ghost wg-mini-btn" id="wg-speak" title="${es ? 'Escuchar esta explicación en voz alta' : 'Listen to this plain-English briefing aloud'}">${isSpeaking ? '⏹' : '🔊'}</button>
        <button class="btn-ghost wg-mini-btn" id="wg-toggle-collapse" title="${es ? 'Plegar guía al borde' : 'Fold guide to border edge'}">◀</button>
      </div>
    </div>

    <div class="wg-progress-strip" role="list" aria-label="${es ? 'Secuencia de 11 Pasos' : '11-Step Courthouse Sequence'}">
      ${steps
        .map((s) => {
          const g = getStepGateBadge(caseData, s.roomId);
          const cls =
            s.roomId === cur.roomId
              ? 'active'
              : g?.tone === 'only'
                ? 'only'
                : g?.tone === 'req'
                  ? 'req'
                  : g?.tone === 'blocked'
                    ? 'gated'
                    : s.isComplete
                      ? 'done'
                      : '';
          const gateTxt = g ? ` · ${es ? g.labelEs : g.label}` : '';
          return `<button class="wg-pip ${cls}" data-wg-room="${s.roomId}" title="${es ? 'Paso' : 'Step'} ${s.stepNumber}: ${esc(es ? s.shortLabelEs : s.shortLabel)} (${esc(s.progressBadge)}${esc(gateTxt)})">${s.stepNumber}</button>`;
        })
        .join('')}
    </div>

    <div class="wg-body">
      ${
        showStandardsCharter
          ? `
            <div class="wg-block wg-rule-block">
              <div class="wg-lbl">${es ? 'Carta Oficial de 3 Estándares (Texto Textual)' : 'Verbatim 3-Standard Self-Help Charter'}</div>
              <p>${es ? 'Cada guía educativa en CourtForge se rige estrictamente por estos tres estándares oficiales publicados (texto original en inglés para precisión jurídica):' : 'Every plain-English guide in CourtForge strictly follows these three published national &amp; court self-help standards verbatim:'}</p>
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
              <div class="wg-lbl">${es ? '1. Qué es esta sala (en palabras simples)' : '1. What This Room Is (Plain English)'}</div>
              <p>${esc(es ? esCopy.role : cur.realCourtRole)}</p>
            </div>

            <div class="wg-block wg-rule-block">
              <div class="wg-lbl">2. ${esc(es ? cur.ruleHeadingEs : cur.ruleHeading)} <span class="tag info" style="font-size:9px">${es ? 'Solo Info Legal' : 'Legal Info Only'}</span></div>
              <p>${esc(cur.ruleText)}</p>
            </div>

            <div class="wg-block">
              <div class="wg-lbl">${es ? '3. Qué hacer aquí paso a paso' : '3. What To Do Here'} <span class="tag ${cur.isComplete ? 'ok' : 'req'}" style="font-size:9px">${esc(cur.progressBadge)}</span></div>
              <ol class="wg-list">
                ${(es ? esCopy.steps : cur.whatToDo).map((line) => `<li>${esc(line)}</li>`).join('')}
              </ol>
            </div>

            <div class="wg-block wg-trap-block">
              <div class="wg-lbl">${es ? '4. Ojo con esto (trampa común)' : '4. Quick Watch-Out'}</div>
              <p>${esc(es ? esCopy.trap : cur.watchOutTrap)}</p>
            </div>

            <div class="wg-block">
              <div class="wg-lbl">${es ? 'Palabras técnicas y legales en fácil' : 'Tech &amp; Court Words Made Simple'}</div>
              ${cur.glossary
                .map(
                  (g) =>
                    `<div class="wg-gloss"><strong>${esc(es ? g.termEs : g.term)}:</strong> ${esc(es ? g.plainEs : g.plain)}</div>`,
                )
                .join('')}
            </div>

            <div class="wg-block" style="font-size:10.5px;color:var(--muted);padding:6px 8px">
              <strong style="color:var(--brass-bright)">${es ? 'Base de 3 Estándares Oficiales:' : '3-Standard Charter (Verbatim Basis):'}</strong>
              Cal. R. Ct. 10.960(d) (<em>“neutral and unbiased, and services must be available to all sides of a case”</em>) ·
              Plain Writing Act § 3(3) (<em>“clear, concise, well-organized”</em>) ·
              NCSC/SRLN ${es ? 'Solo Información Legal (sin asesoría legal).' : 'Legal Information Only (no legal advice).'}
              <button class="btn-ghost" style="padding:1px 6px;font-size:10px;margin-top:4px;display:block" id="wg-open-charter-inline">${es ? 'Leer los 3 Estándares Oficiales →' : 'Read All 3 Verbatim Standards →'}</button>
            </div>
          `
      }

      <div class="wg-aid">
        <strong>${es ? '¿Necesitas un abogado o asesoría legal?' : 'Need legal advice?'}</strong> ${es ? 'CourtForge te ayuda a organizar tus papeles y entender el proceso, pero no es un bufete.' : 'CourtForge explains how court rooms work and keeps your files organized, but is not a law firm.'}
        <a href="${esc(aid.url)}" target="_blank" rel="noopener noreferrer">${esc(aid.label)} ↗</a>
      </div>
    </div>

    <div class="wg-foot">
      <button class="btn-ghost wg-nav-btn" id="wg-prev" ${prevStep ? '' : 'disabled'}>${es ? '← Atrás' : '← Back'}</button>
      <span class="wg-step-counter">${cur.stepNumber} / ${steps.length}</span>
      <button class="btn-brass wg-nav-btn" id="wg-next" ${nextStep ? '' : 'disabled'}>${nextStep ? `${es ? 'Siguiente' : 'Next'}: ${esc((es ? nextStep.shortLabelEs : nextStep.shortLabel).split(' ')[0])} →` : (es ? '✓ 11 Pasos' : '✓ All 11 Steps')}</button>
    </div>
  `;
}

function cleanForSpeech(raw: string, lang: LanguageCode): string {
  return raw
    .replace(/\[NOT SOURCED[^\]]*\]/gi, lang === 'es' ? 'no cargado todavía para este estado, así que verifica el sitio oficial de tu tribunal' : 'not loaded for this state yet, so double check your official court website')
    .replace(/\[MISSING:[^\]]*\]/gi, lang === 'es' ? 'espacio por llenar' : 'blank field to fill in')
    .replace(/\[NO DATE IN FILE\]/gi, lang === 'es' ? 'sin fecha en el archivo' : 'no date printed in the file')
    .replace(/SHA-256/gi, lang === 'es' ? 'huella digital' : 'digital fingerprint')
    .replace(/\.ics/gi, lang === 'es' ? 'archivo de calendario' : 'calendar alert file')
    .replace(/\.docx/gi, lang === 'es' ? 'documento de Word' : 'Word draft')
    .replace(/\.zip/gi, lang === 'es' ? 'carpeta comprimida' : 'zip backup folder')
    .replace(/§/g, lang === 'es' ? 'sección ' : 'section ')
    .replace(/[·—→✓✕🔒🔍🔴📦🗑🔎]/g, ', ')
    .replace(/\s+/g, ' ')
    .trim();
}

export function buildSpokenBriefingText(
  caseData: CaseDetail,
  activeRoom: RoomId,
  lang: LanguageCode = 'en',
): string {
  const steps = buildWizardGuideSteps(caseData);
  const cur = steps.find((s) => s.roomId === activeRoom) || steps[0];
  if (lang === 'es') {
    const esCopy = STEP_ES_COPY[cur.roomId];
    return cleanForSpeech(
      [
        `Paso ${cur.stepNumber} de ${steps.length}: ${cur.shortLabelEs}.`,
        esCopy.role,
        `Qué hacer aquí: ${esCopy.steps.join(' ')}`,
        `Un aviso rápido antes de seguir: ${esCopy.trap}`,
      ].join(' '),
      'es',
    );
  }
  return cleanForSpeech(
    [
      `Step ${cur.stepNumber} of ${steps.length}: ${cur.shortLabel}.`,
      cur.realCourtRole,
      `Here is the rule to keep in mind: ${cur.ruleText}`,
      `Here is what to do here: ${cur.whatToDo.join(' ')}`,
      `One quick watch out: ${cur.watchOutTrap}`,
    ].join(' '),
    'en',
  );
}
