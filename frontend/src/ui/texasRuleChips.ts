/**
 * Strictly LLM-Gated In-App Texas Rule Chips (Zero Off-Site Redirects · Never Shows Full 369-Page PDFs).
 *
 * Completely unseen until the LLM presents relevant verbatim Texas rules via debrief or Vault analysis.
 * Clicking any revealed chip opens a focused In-App Single-Rule Viewer displaying ONLY that single
 * relevant rule excerpt from the verified local SQLite pack plus a brief Non-UPL reminder.
 */
import type { CaseDetail, DebriefParseResponse, JudicialStandardQuoteItem } from '../api/client';

export interface TxRulebookMeta {
  bookName: string;
  amended: string;
}

export const TX_OFFICIAL_RULEBOOKS: Record<string, TxRulebookMeta> = {
  TRCP: { bookName: 'Texas Rules of Civil Procedure', amended: 'Oct 1, 2026' },
  TRAP: { bookName: 'Texas Rules of Appellate Procedure', amended: 'Feb 6, 2026' },
  TRE: { bookName: 'Texas Rules of Evidence', amended: 'Jul 2, 2026' },
  CRIM_EFILE: { bookName: 'Statewide Rules Governing Electronic Filing in Criminal Cases', amended: 'May 28, 2024' },
  TRJA: { bookName: 'Texas Rules of Judicial Administration', amended: 'Jul 1, 2026' },
  JUD_CONDUCT: { bookName: 'Texas Code of Judicial Conduct', amended: 'Jun 12, 2026' },
  JUD_DISC: { bookName: 'Disciplinary Rules for Judges and Judicial Candidates', amended: 'Apr 1, 2026' },
  TDRPC: { bookName: 'Texas Disciplinary Rules of Professional Conduct', amended: 'Mar 7, 2025' },
};

export type TxRuleSlot =
  | 'vault_auth'
  | 'vault_pii'
  | 'discovery'
  | 'conflicts'
  | 'timeline'
  | 'deadlines'
  | 'clerk_filing'
  | 'clerk_service'
  | 'clerk_pii'
  | 'judge_decorum'
  | 'judge_orders'
  | 'courtroom_objections'
  | 'courtroom_exhibits'
  | 'courtroom_witnesses'
  | 'binder_packet'
  | 'appeals_window'
  | 'appeals_preservation'
  | 'library_upl';

export interface SingleRuleViewerPayload {
  citation: string;
  title: string;
  bookName: string;
  amended: string;
  verbatimText: string;
  sourceLocation: string;
  checklist: string;
  guardrail: string;
  officialForm: string;
}

interface SlotRuleSpec {
  shortCitation: string;
  bookKey: keyof typeof TX_OFFICIAL_RULEBOOKS;
  ruleMatchKeywords: string[];
  requireActiveSignal?: (ctx: LlmRelevanceContext) => boolean;
}

interface LlmRelevanceContext {
  caseData: CaseDetail;
  debrief: DebriefParseResponse | null;
  verbatimStandards: JudicialStandardQuoteItem[];
  hasLlmDocAnalysis: boolean;
  hasDebriefStandards: boolean;
  allPresentedCitations: string;
}

const SLOT_SPECS: Record<TxRuleSlot, SlotRuleSpec> = {
  vault_auth: {
    shortCitation: 'TRE 901',
    bookKey: 'TRE',
    ruleMatchKeywords: ['901', '1001', 'exhibit', 'evidence', 'authentic', 'deposit', 'repair'],
    requireActiveSignal: (ctx) => ctx.caseData.evidence_items.length > 0 || ctx.hasDebriefStandards,
  },
  vault_pii: {
    shortCitation: 'TRCP 21c',
    bookKey: 'TRCP',
    ruleMatchKeywords: ['21c', 'sensitive', 'redact', 'privacy', 'ssn'],
    requireActiveSignal: (ctx) =>
      (ctx.caseData.matrix_summary?.counts?.pii_flags_total ?? 0) > 0 ||
      (ctx.debrief?.pii_masked_before_send ?? 0) > 0 ||
      ctx.caseData.evidence_items.length > 0,
  },
  discovery: {
    shortCitation: 'TRCP 500.9 / 194',
    bookKey: 'TRCP',
    ruleMatchKeywords: ['500.9', '190', '194', '196', 'discovery'],
    requireActiveSignal: (ctx) =>
      ctx.caseData.discovery_items.length > 0 ||
      ctx.allPresentedCitations.includes('500.9') ||
      ctx.allPresentedCitations.includes('194') ||
      ctx.hasLlmDocAnalysis,
  },
  conflicts: {
    shortCitation: 'TRE 613',
    bookKey: 'TRE',
    ruleMatchKeywords: ['613', 'impeach', 'inconsistent', 'conflict', 'clash'],
    requireActiveSignal: (ctx) =>
      ctx.caseData.conflicts.length > 0 ||
      (ctx.caseData.matrix_summary?.counts?.clashes_detected ?? 0) > 0,
  },
  timeline: {
    shortCitation: 'TRE 1006 / TRCP 502.2',
    bookKey: 'TRCP',
    ruleMatchKeywords: ['47', '502.2', '1006', '92.104', '92.056', 'deposit', 'repair'],
    requireActiveSignal: (ctx) =>
      ctx.caseData.timeline_events.length > 0 ||
      (ctx.caseData.matrix_summary?.counts?.proposed_dates ?? 0) > 0 ||
      (ctx.debrief?.data?.timeline_events?.length ?? 0) > 0,
  },
  deadlines: {
    shortCitation: 'TRCP 4 / 99(b) / 502.5',
    bookKey: 'TRCP',
    ruleMatchKeywords: ['99(b)', '502.5', '166a', '510.9', 'deadline', 'answer'],
    requireActiveSignal: (ctx) =>
      Boolean(ctx.caseData.truth?.served_date_iso) ||
      ctx.allPresentedCitations.includes('99(b)') ||
      ctx.allPresentedCitations.includes('502.5') ||
      ctx.allPresentedCitations.includes('166a') ||
      ctx.allPresentedCitations.includes('510.9') ||
      ctx.hasDebriefStandards,
  },
  clerk_filing: {
    shortCitation: 'TRCP 92, 94 & 145',
    bookKey: 'TRCP',
    ruleMatchKeywords: ['92', '94', '145', '21', '502.5', 'fee waiver', 'answer'],
  },
  clerk_service: {
    shortCitation: 'TRCP 21a',
    bookKey: 'TRCP',
    ruleMatchKeywords: ['21a', 'service', 'certificate of service', 'served'],
    requireActiveSignal: (ctx) =>
      ctx.caseData.service_proofs.length > 0 || Boolean(ctx.caseData.truth?.served_date_iso) || ctx.hasDebriefStandards,
  },
  clerk_pii: {
    shortCitation: 'TRCP 21c',
    bookKey: 'TRCP',
    ruleMatchKeywords: ['21c', 'redact', 'sensitive', 'e-file'],
  },
  judge_decorum: {
    shortCitation: 'TX Canon 3B(8)',
    bookKey: 'JUD_CONDUCT',
    ruleMatchKeywords: ['canon', '3b(8)', 'ex parte', 'judicial', 'court'],
  },
  judge_orders: {
    shortCitation: 'TRJA 6 & 12',
    bookKey: 'TRJA',
    ruleMatchKeywords: ['trja', 'standing', 'admin', 'court'],
  },
  courtroom_objections: {
    shortCitation: 'TRE 103',
    bookKey: 'TRE',
    ruleMatchKeywords: ['103', 'objection', 'preserve', 'ruling', 'evidence'],
    requireActiveSignal: (ctx) => ctx.caseData.objection_logs.length > 0 || ctx.hasLlmDocAnalysis || ctx.hasDebriefStandards,
  },
  courtroom_exhibits: {
    shortCitation: 'TRE 901 / TRCP 166',
    bookKey: 'TRE',
    ruleMatchKeywords: ['901', '166', 'exhibit', 'foundation'],
    requireActiveSignal: (ctx) => ctx.caseData.evidence_items.length > 0 || ctx.hasDebriefStandards,
  },
  courtroom_witnesses: {
    shortCitation: 'TRE 602 & 614',
    bookKey: 'TRE',
    ruleMatchKeywords: ['602', '614', 'witness'],
    requireActiveSignal: (ctx) =>
      ctx.caseData.witnesses.length > 0 ||
      (ctx.caseData.matrix_summary?.extracted_entities?.length ?? 0) > 0,
  },
  binder_packet: {
    shortCitation: 'TRCP 166(l) & 21c',
    bookKey: 'TRCP',
    ruleMatchKeywords: ['166', '21c', '901', 'exhibit', 'binder'],
    requireActiveSignal: (ctx) => ctx.caseData.evidence_items.length > 0 || ctx.hasDebriefStandards,
  },
  appeals_window: {
    shortCitation: 'TRAP 25.1 / TRCP 510.9',
    bookKey: 'TRAP',
    ruleMatchKeywords: ['510.9', '26.1', '25.1', 'appeal'],
    requireActiveSignal: (ctx) =>
      ctx.caseData.judgment_entered || ctx.allPresentedCitations.includes('510.9') || ctx.allPresentedCitations.includes('appeal'),
  },
  appeals_preservation: {
    shortCitation: 'TRAP 33.1 & 34.5',
    bookKey: 'TRAP',
    ruleMatchKeywords: ['33.1', '34.5', 'objection', 'appeal', 'record'],
    requireActiveSignal: (ctx) => ctx.caseData.judgment_entered || ctx.caseData.objection_logs.length > 0,
  },
  library_upl: {
    shortCitation: 'TDRPC 5.05',
    bookKey: 'TDRPC',
    ruleMatchKeywords: ['5.05', 'upl', 'texas'],
  },
};

// In-memory lookup for the currently rendered in-app rule chips (zero DOM bloat)
const ACTIVE_RULE_VIEWER_MAP = new Map<string, SingleRuleViewerPayload>();

export function getSingleRulePayload(token: string): SingleRuleViewerPayload | null {
  return ACTIVE_RULE_VIEWER_MAP.get(token) || null;
}

function esc(s: string): string {
  return String(s || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function loadSavedDebrief(caseId: string): DebriefParseResponse | null {
  try {
    const raw = localStorage.getItem(`cf_debrief_roadmap_v1_${caseId}`);
    return raw ? (JSON.parse(raw) as DebriefParseResponse) : null;
  } catch {
    return null;
  }
}

function buildRelevanceContext(caseData: CaseDetail): LlmRelevanceContext | null {
  const debrief = loadSavedDebrief(caseData.id);
  const debriefStandards = debrief?.judicial_standards_map || [];
  const docProfiles = caseData.matrix_summary?.doc_profiles || {};
  const hasLlmDocAnalysis = Object.keys(docProfiles).length > 0;
  const hasDebriefStandards = debriefStandards.length > 0;

  // STRICT GATE 1: 100% unseen until LLM has presented relevant verbatim standards or document analysis
  if (!hasDebriefStandards && !hasLlmDocAnalysis) {
    return null;
  }

  // STRICT GATE 2: Texas rules only appear when Texas was matched by LLM or active case
  const debriefPack = debrief?.data?.detected_rule_pack || '';
  const isTexas = caseData.jurisdiction_id === 'tx_trcp' || debriefPack === 'tx_trcp';
  if (!isTexas) {
    return null;
  }

  const matchedRules = caseData.matrix_summary?.matched_gov_rules || [];
  const allPresentedCitations = [
    ...debriefStandards.map((s) => `${s.citation} ${s.title}`),
    ...matchedRules.map((r) => `${r.citation} ${r.title}`),
    ...(caseData.matrix_summary?.statute_cites || []).map((c) => c.citation),
  ]
    .join(' ')
    .toLowerCase();

  return {
    caseData,
    debrief,
    verbatimStandards: debriefStandards,
    hasLlmDocAnalysis,
    hasDebriefStandards,
    allPresentedCitations,
  };
}

function findMatchingSingleRule(
  ctx: LlmRelevanceContext,
  keywords: string[],
  book: TxRulebookMeta,
): SingleRuleViewerPayload | null {
  for (const s of ctx.verbatimStandards) {
    const hay = `${s.citation} ${s.title} ${s.verbatim_quote}`.toLowerCase();
    if (keywords.some((kw) => hay.includes(kw))) {
      return {
        citation: s.citation,
        title: s.title,
        bookName: book.bookName,
        amended: book.amended,
        verbatimText: s.verbatim_quote,
        sourceLocation: s.source_location,
        checklist: s.required_elements_checklist,
        guardrail: s.guardrail_note,
        officialForm: s.official_form,
      };
    }
  }
  for (const r of ctx.caseData.matrix_summary?.matched_gov_rules || []) {
    const hay = `${r.citation} ${r.title} ${r.verbatim_text}`.toLowerCase();
    if (keywords.some((kw) => hay.includes(kw))) {
      return {
        citation: r.citation,
        title: r.title,
        bookName: book.bookName,
        amended: book.amended,
        verbatimText: r.verbatim_text,
        sourceLocation: r.source_location,
        checklist: r.example_structure,
        guardrail: r.guardrail_note,
        officialForm: r.form_id,
      };
    }
  }
  return null;
}

/**
 * Render an in-app direct link button to ONLY the single relevant verbatim rule presented by the LLM.
 * Never links to an external website or a 369-page PDF file.
 * Returns "" (completely unseen) when the LLM has not matched a relevant verbatim rule for this slot.
 */
export function renderTxRuleChip(caseData: CaseDetail, slot: TxRuleSlot): string {
  const ctx = buildRelevanceContext(caseData);
  if (!ctx) return '';

  const spec = SLOT_SPECS[slot];
  if (!spec) return '';
  if (spec.requireActiveSignal && !spec.requireActiveSignal(ctx)) return '';

  const useCrimBook = slot === 'clerk_filing' && caseData.proceeding_type === 'criminal_defense';
  const book = useCrimBook ? TX_OFFICIAL_RULEBOOKS.CRIM_EFILE : TX_OFFICIAL_RULEBOOKS[spec.bookKey];
  const matched = findMatchingSingleRule(ctx, spec.ruleMatchKeywords, book);

  // STRICT VERBATIM GATE: Only display a chip when the LLM / local SQLite pack actually pulled
  // a specific verbatim rule excerpt for this slot — never display a generic full-file link!
  if (!matched) return '';

  const token = `${caseData.id}_${slot}`;
  ACTIVE_RULE_VIEWER_MAP.set(token, matched);

  return `
    <div class="tx-rule-chip-row">
      <button type="button" class="tx-rule-chip" data-open-rule-viewer="${esc(token)}" title="Open ONLY this single verbatim rule excerpt inside CourtForge (no external redirect)">
        ⚖️ ${esc(matched.citation)} · Read Rule Alone
      </button>
      <span class="tx-rule-upl">Verbatim public rule · Info only — not legal advice (Non-UPL)</span>
    </div>
  `;
}
