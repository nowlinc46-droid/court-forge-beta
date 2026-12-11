/** User Recess Office Desk PC — One-Time Raw Intake Interview Helper.
 * Runs once per case to capture raw voice-first (or typed) story, derive the Texas
 * procedural track via backend /debrief/parse + /debrief/apply, and display the
 * Suggested Starting Room. Permanently hands the Desk PC over to pure Drag-and-Drop Hub mode afterward.
 */
import type { CaseDetail, DebriefParsedData } from '../api/client';
import type { InterviewPrepItem } from './texasStandardsChecklist';

/** Builds the Wall Calendar Verification & Filing Prep items extracted from raw interview input.
 * Strictly kept OUT of the Wall Safe (Vault) — only hard evidence, pre-filed motions, and
 * opposing-party served docs enter the Vault directly for SHA-256 & Binder Cross-Ref sealing.
 */
export function extractInterviewPrepItems(
  parsed: DebriefParsedData | null,
  rawText: string,
  role: string,
): InterviewPrepItem[] {
  const out: InterviewPrepItem[] = [];
  let idx = 1;
  const push = (item: Omit<InterviewPrepItem, 'id' | 'verified'>) => {
    out.push({ ...item, id: `prep_${idx++}`, verified: false });
  };

  if (parsed?.court_name || parsed?.case_number) {
    push({
      kind: 'fact',
      label: 'Verify Texas Court & Cause Number',
      detail: `${parsed.court_name || 'Texas Court'} · ${parsed.case_number || 'Cause # to confirm from paperwork'}`,
      roomTarget: 'courtroom',
      roomAction: "⚖️ Courtroom · Verify Judge's Bench Caption",
    });
  }
  if (parsed?.other_party_name) {
    push({
      kind: 'party',
      label: `Verify Exact Legal Name of Opposing Party`,
      detail: `Mentioned in interview: "${parsed.other_party_name}" — match spelling exactly against official citation/contract before filing.`,
      roomTarget: 'courtroom',
      roomAction: '⚖️ Courtroom · Confirm Party Name',
    });
  }
  if (parsed?.date_served_iso) {
    push({
      kind: 'date',
      label: `Verify Served / Anchor Date (${parsed.date_served_iso})`,
      detail: parsed.date_served_quote
        ? `From interview: "${parsed.date_served_quote}" — confirm against your citation or certified mail receipt.`
        : 'Confirm against official citation or service receipt to lock your Texas deadline clocks.',
      roomTarget: 'clerk_office',
      roomAction: "🪟 Clerk's Office · Check Texas Deadlines",
    });
  }
  for (const dl of (parsed?.statutory_deadlines || []).slice(0, 4)) {
    push({
      kind: 'date',
      label: `Statutory Notice Clock (${dl.due_date_iso}): ${dl.title}`,
      detail: `${dl.rule_citation} — auto-computed from ${dl.anchor_date_iso || 'notice date'} and posted to Calendar & Deadlines.`,
      roomTarget: 'clerk_office',
      roomAction: "🪟 Clerk's Office · Review Statutory Clock",
    });
  }
  for (const cl of (parsed?.claims || []).slice(0, 6)) {
    push({
      kind: 'filing_prep',
      label: `Verify Claim Element: ${cl.claim_title}`,
      detail: `${cl.element_text || 'Added to Claim-to-Proof Checklist'} — drop hard evidence on Desk PC to prove elements.`,
      roomTarget: 'courtroom',
      roomAction: '⚖️ Courtroom · Claim-to-Proof Checklist',
    });
  }
  for (const wt of (parsed?.witnesses || []).slice(0, 4)) {
    push({
      kind: 'party',
      label: `Verify Witness: ${wt.name} (${wt.role || 'Fact Witness'})`,
      detail: wt.notes || 'Added to Witness Stand Directory for confirmation.',
      roomTarget: 'courtroom',
      roomAction: '⚖️ Courtroom · Witness Stand Directory',
    });
  }
  for (const m of (parsed?.money_amounts || []).slice(0, 4)) {
    push({
      kind: 'amount',
      label: `Verify Ledger Amount ($${Number(m.amount_usd || 0).toLocaleString()})`,
      detail: `${m.description || 'Added to Damages Ledger'} — gather hard receipts/statements to seal in Wall Safe.`,
      roomTarget: 'recess_office',
      roomAction: '🖥️ Recess Office · Seal Supporting Receipt on PC',
    });
  }
  for (const ev of (parsed?.timeline_events || []).slice(0, 6)) {
    push({
      kind: 'date',
      label: `Verify Event Date (${ev.date_iso || 'Date TBD'}): ${ev.title || 'Timeline Event'}`,
      detail: ev.exact_quote || 'Confirm exact date & drop supporting hard evidence onto Desk PC to seal with Binder Ref.',
      roomTarget: 'recess_office',
      roomAction: '🖥️ Recess Office · Drop Proof on PC',
    });
  }
  if ((parsed?.evidence_mentions || []).length > 0) {
    push({
      kind: 'filing_prep',
      label: `Seal ${parsed!.evidence_mentions!.length} Mentioned Evidence Item(s) in Wall Safe`,
      detail: `Synced automatically to your Admissibility Plan: ${parsed!.evidence_mentions!.slice(0, 5).join(', ')}`,
      roomTarget: 'recess_office',
      roomAction: '🖥️ Recess Office · Drop Hard Evidence on PC',
    });
  }

  // Always add one explicit filing-prep reminder pointing to the Law Library (never Vault-sealed)
  push({
    kind: 'filing_prep',
    label:
      role === 'defendant'
        ? 'Prepare & Verify Original Answer / Response (eFile-Ready Gate)'
        : 'Prepare & Verify Opening Petition / Motion (eFile-Ready Gate)',
    detail:
      'Built motions stay in prep until verified Complete, TRCP 21c redacted & eFile-Ready—only then are they admitted into the Wall Safe with a Binder Cross-Ref (EX-XXXX).',
    roomTarget: 'law_library',
    roomAction: '📚 Law Library · Draft & Compare Texas Forms',
  });

  if (out.length === 1 && rawText.trim().length > 0) {
    push({
      kind: 'fact',
      label: 'Verify Raw Interview Summary Before Filing',
      detail: rawText.trim().slice(0, 180),
      roomTarget: 'law_library',
      roomAction: '📚 Law Library · Review Texas Standards',
    });
  }

  return out;
}

const PC_INTAKE_DONE_PREFIX = 'cf_desk_pc_intake_done_v1:';

function getStorage(): Storage | null {
  try {
    return typeof window !== 'undefined' && window.localStorage ? window.localStorage : null;
  } catch {
    return null;
  }
}

export function isDeskPcIntakeCompleted(caseId: string, caseData?: CaseDetail | null): boolean {
  if (!caseId) return true;
  const store = getStorage();
  if (store?.getItem(`${PC_INTAKE_DONE_PREFIX}${caseId}`) === 'done') return true;
  // Already-active cases with sealed exhibits stay in permanent Drag-and-Drop Hub mode immediately
  if (caseData && (caseData.evidence_items?.length ?? 0) > 0) return true;
  return false;
}

export function markDeskPcIntakeCompleted(caseId: string): void {
  const store = getStorage();
  if (!store || !caseId) return;
  try {
    store.setItem(`${PC_INTAKE_DONE_PREFIX}${caseId}`, 'done');
  } catch {
    // ignore storage quota errors
  }
}

export function resetDeskPcIntakeForCase(caseId: string): void {
  const store = getStorage();
  if (!store || !caseId) return;
  try {
    store.removeItem(`${PC_INTAKE_DONE_PREFIX}${caseId}`);
  } catch {
    // ignore storage errors
  }
}

interface SpeechRecognitionLike {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  onresult: ((ev: { resultIndex: number; results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal: boolean }> }) => void) | null;
  onerror: ((ev: { error?: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

export class VoiceDictationHelper {
  private rec: SpeechRecognitionLike | null = null;
  private listening = false;

  public isSupported(): boolean {
    if (typeof window === 'undefined') return false;
    const w = window as unknown as Record<string, unknown>;
    return Boolean(w.SpeechRecognition || w.webkitSpeechRecognition);
  }

  public isListening(): boolean {
    return this.listening;
  }

  public start(
    onTranscript: (finalChunk: string, interimText: string) => void,
    onStateChange: (listening: boolean, errMsg?: string) => void,
  ): void {
    if (!this.isSupported()) {
      onStateChange(false, 'Voice dictation is not supported in this browser — type directly below.');
      return;
    }
    this.stop();
    const w = window as unknown as Record<string, new () => SpeechRecognitionLike>;
    const Ctor = w.SpeechRecognition || w.webkitSpeechRecognition;
    const rec = new Ctor();
    rec.continuous = true;
    rec.interimResults = true;
    rec.lang = 'en-US';
    rec.onresult = (ev) => {
      let finalChunk = '';
      let interim = '';
      for (let i = ev.resultIndex; i < ev.results.length; i++) {
        const res = ev.results[i];
        const txt = res[0]?.transcript || '';
        if (res.isFinal) finalChunk += `${txt} `;
        else interim += txt;
      }
      onTranscript(finalChunk, interim);
    };
    rec.onerror = (ev) => {
      this.listening = false;
      onStateChange(false, ev.error === 'not-allowed' ? 'Microphone permission denied — you can type directly below.' : undefined);
    };
    rec.onend = () => {
      this.listening = false;
      onStateChange(false);
    };
    this.rec = rec;
    this.listening = true;
    onStateChange(true);
    try {
      rec.start();
    } catch {
      this.listening = false;
      onStateChange(false, 'Could not start microphone — type directly below.');
    }
  }

  public stop(): void {
    this.listening = false;
    try {
      this.rec?.stop();
    } catch {
      // ignore
    }
    this.rec = null;
  }
}
