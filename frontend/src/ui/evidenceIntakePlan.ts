/** Deterministic Raw-Text Evidence Intake -> Evidence Matrix Foundation Preparation Plan.
 *
 * STRICT NON-UPL DESIGN:
 *  - Never declares any item "admissible" or "inadmissible" (always notes Judge decides at hearing).
 *  - Maps strictly by general public evidence category (Audio/Video, Text/Screenshot, Email,
 *    Photo, Business Record, Contract/Official, Witness/Document) to public Rules of Evidence.
 *  - Performs objective clerical vault cross-checking (sealed file match, SHA-256, draft OCR/
 *    transcript, logged date, witness directory entry) to show what is present vs. missing.
 */
import type { CaseDetail, EvidenceItem, JurisdictionId, LanguageCode } from '../api/client';

export type EvidenceCategoryId =
  | 'audio_video'
  | 'text_chat'
  | 'email'
  | 'photo'
  | 'business_record'
  | 'contract_official'
  | 'witness_doc';

export interface FoundationRequirement {
  id: string;
  label: string;
  ruleCitation: string;
  status: 'present' | 'missing' | 'verify';
  detail: string;
  actionStep: string;
}

export interface EvidenceAdmissibilityItem {
  id: string;
  rawLabel: string;
  category: EvidenceCategoryId;
  categoryLabel: string;
  matchedExhibit: {
    id: string;
    batesNumber: string;
    filename: string;
    hasTranscript: boolean;
    hasDate: boolean;
  } | null;
  requirements: FoundationRequirement[];
  presentCount: number;
  missingCount: number;
  nextAction: string;
}

export interface EvidenceIntakeStorePayload {
  rawText: string;
  updatedAt: number;
}

const STORAGE_PREFIX = 'cf_evidence_intake_v1_';
const ACCEPTED_PREFIX = 'cf_evidence_intake_accepted_v1_';

function normEvKey(label: string): string {
  return String(label || '').trim().toLowerCase().replace(/\s+/g, ' ');
}

export function loadAcceptedEvidenceLabels(caseId: string): Set<string> {
  if (typeof localStorage === 'undefined' || !caseId) return new Set();
  try {
    const raw = localStorage.getItem(`${ACCEPTED_PREFIX}${caseId}`);
    if (!raw) return new Set();
    const arr = JSON.parse(raw);
    return new Set(Array.isArray(arr) ? arr.map((x) => normEvKey(String(x))) : []);
  } catch {
    return new Set();
  }
}

function saveAcceptedEvidenceLabels(caseId: string, set: Set<string>): void {
  if (typeof localStorage === 'undefined' || !caseId) return;
  try {
    localStorage.setItem(`${ACCEPTED_PREFIX}${caseId}`, JSON.stringify(Array.from(set)));
  } catch {
    // ignore quota errors
  }
}

export function acceptEvidenceIntakeLabel(caseId: string, rawLabel: string): void {
  if (!caseId || !rawLabel.trim()) return;
  const set = loadAcceptedEvidenceLabels(caseId);
  set.add(normEvKey(rawLabel));
  saveAcceptedEvidenceLabels(caseId, set);
}

export function rejectEvidenceIntakeLabel(caseId: string, rawLabel: string): void {
  if (!caseId || !rawLabel.trim()) return;
  const target = normEvKey(rawLabel);
  const lines = parseRawEvidenceLines(loadSavedEvidenceIntakeRaw(caseId)).filter(
    (line) => normEvKey(line) !== target,
  );
  saveEvidenceIntakeRaw(caseId, lines.join('\n'));
  const set = loadAcceptedEvidenceLabels(caseId);
  if (set.delete(target)) {
    saveAcceptedEvidenceLabels(caseId, set);
  }
}

function esc(s: string): string {
  return String(s || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

export function loadSavedEvidenceIntakeRaw(caseId: string): string {
  if (typeof localStorage === 'undefined' || !caseId) return '';
  try {
    const raw = localStorage.getItem(`${STORAGE_PREFIX}${caseId}`);
    if (!raw) return '';
    const parsed = JSON.parse(raw) as Partial<EvidenceIntakeStorePayload>;
    return typeof parsed.rawText === 'string' ? parsed.rawText : '';
  } catch {
    return '';
  }
}

export function saveEvidenceIntakeRaw(caseId: string, rawText: string): void {
  if (typeof localStorage === 'undefined' || !caseId) return;
  try {
    const payload: EvidenceIntakeStorePayload = {
      rawText: rawText.trim(),
      updatedAt: Date.now(),
    };
    localStorage.setItem(`${STORAGE_PREFIX}${caseId}`, JSON.stringify(payload));
  } catch {
    // ignore storage quota errors
  }
}

/** Split free-form raw text into clean individual declared evidence items. */
export function parseRawEvidenceLines(rawText: string): string[] {
  const cleaned = String(rawText || '').trim();
  if (!cleaned) return [];

  // Split by newlines / semicolons first; if user wrote one paragraph with commas or " and ", split clauses cleanly
  let rawChunks = cleaned
    .split(/[\r\n;]+/)
    .map((s) => s.replace(/^\s*(?:[-•*]|\d+[.)])\s*/, '').trim())
    .filter(Boolean);

  if (rawChunks.length === 1 && rawChunks[0].includes(',')) {
    const leadStripped = rawChunks[0].replace(/^(?:i\s+have|we\s+have|evidence\s*:|proof\s*:)\s+/i, '');
    rawChunks = leadStripped
      .split(/,\s*(?:and\s+)?|\s+and\s+(?=(?:a|an|the|my|our|\d+)\s+)/i)
      .map((s) => s.replace(/^\s*(?:a|an)\s+/i, (m) => m.trim() + ' ').replace(/\.$/, '').trim())
      .filter((s) => s.length >= 3);
  }

  const deduped: string[] = [];
  const seen = new Set<string>();
  for (const chunk of rawChunks) {
    const norm = chunk.replace(/\s+/g, ' ').replace(/\.$/, '').trim();
    if (norm.length < 3) continue;
    const key = norm.toLowerCase();
    if (seen.has(key)) continue;
    seen.add(key);
    deduped.push(norm.slice(0, 140));
    if (deduped.length >= 24) break;
  }
  return deduped;
}

export function classifyEvidenceCategory(rawItem: string): { id: EvidenceCategoryId; label: string } {
  const s = rawItem.toLowerCase();
  if (/\b(video|mp4|mov|webm|audio|wav|mp3|m4a|voicemail|voice\s*memo|recording|dashcam|bodycam|clip|footage|tiktok)\b/.test(s)) {
    return { id: 'audio_video', label: 'Audio / Video Recording' };
  }
  if (/\b(email|emails|e-mail|gmail|outlook|\.eml|inbox|email\s*chain|email\s*thread)\b/.test(s)) {
    return { id: 'email', label: 'Email Chain / Correspondence' };
  }
  if (/\b(text|texts|sms|imessage|whatsapp|messenger|screenshot|screenshots|dm|direct\s*message|chat|facebook|instagram|social\s*media|text\s*thread|message\s*thread)\b/.test(s)) {
    return { id: 'text_chat', label: 'Texts / Screenshots / Messages' };
  }
  if (/\b(photo|photos|picture|pictures|pic|pics|image|images|\.jpg|\.jpeg|\.png|camera|selfie)\b/.test(s)) {
    return { id: 'photo', label: 'Photograph / Image' };
  }
  if (/\b(receipt|receipts|invoice|invoices|ledger|bank|statement|zelle|venmo|cashapp|check|payment|billing|payroll|log|medical\s*record|repair\s*order|estimate)\b/.test(s)) {
    return { id: 'business_record', label: 'Receipt / Financial / Business Record' };
  }
  if (/\b(contract|lease|agreement|title|deed|bill\s*of\s*sale|summons|citation|notice|demand\s*letter|certified\s*mail|order|judgment|police\s*report|affidavit|certificate|policy)\b/.test(s)) {
    return { id: 'contract_official', label: 'Contract / Official Notice / Record' };
  }
  return { id: 'witness_doc', label: 'Document / Witness Proof' };
}

function rulePrefix(_juris: JurisdictionId): {
  auth: string;
  bestEv: string;
  opposing: string;
  bizRec: string;
  bizAff: string;
  privacy: string;
  completeness: string;
} {
  return {
    auth: 'Tex. R. Evid. 901(a)/(b)',
    bestEv: 'Tex. R. Evid. 1002 / 1003',
    opposing: 'Tex. R. Evid. 801(e)(2)',
    bizRec: 'Tex. R. Evid. 803(6)',
    bizAff: 'Tex. R. Evid. 902(10) (14-day pre-trial filing)',
    privacy: 'Tex. R. Civ. P. 21c',
    completeness: 'Tex. R. Evid. 107',
  };
}

function matchVaultExhibit(
  rawItem: string,
  cat: EvidenceCategoryId,
  exhibits: EvidenceItem[],
): EvidenceItem | null {
  if (!exhibits.length) return null;
  const lower = rawItem.toLowerCase();

  // 1. Direct Bates match (e.g. EX-003)
  const batesMatch = rawItem.toUpperCase().match(/\bEX-\d+\b/);
  if (batesMatch) {
    const found = exhibits.find((e) => e.bates_number.toUpperCase() === batesMatch[0]);
    if (found) return found;
  }

  // 2. Significant token overlap against filename / summary + MIME family match
  const stop = new Set([
    'the', 'and', 'for', 'with', 'from', 'that', 'this', 'have', 'about', 'into', 'your',
    'file', 'files', 'copy', 'copies', 'showing', 'proof', 'evidence',
  ]);
  const tokens = lower
    .replace(/[^a-z0-9]+/g, ' ')
    .split(/\s+/)
    .filter((t) => t.length >= 3 && !stop.has(t));

  let best: EvidenceItem | null = null;
  let bestScore = 0;

  for (const ev of exhibits) {
    // Skip generated draft transcripts as primary match targets
    if (/_AutoTranscript\.txt$|_OCR_Text\.txt$/i.test(ev.filename)) continue;

    const hay = `${ev.filename} ${ev.summary || ''} ${ev.binder_tab || ''}`.toLowerCase();
    const mime = (ev.mime_type || '').toLowerCase();
    let score = 0;

    for (const tok of tokens) {
      if (hay.includes(tok)) score += 3;
    }

    // MIME / extension category compatibility bonus
    const isAv = mime.startsWith('video/') || mime.startsWith('audio/') || /\.(mp4|mov|webm|wav|mp3|m4a)$/i.test(ev.filename);
    const isImg = mime.startsWith('image/') || /\.(png|jpe?g|webp|bmp)$/i.test(ev.filename);
    const isEml = mime.includes('rfc822') || /\.eml$|gmail|email/i.test(ev.filename);
    const isPdfDoc = mime.includes('pdf') || /\.(pdf|docx?|txt)$/i.test(ev.filename);

    if (cat === 'audio_video' && isAv) score += 2.5;
    if (cat === 'photo' && isImg) score += 2.5;
    if (cat === 'text_chat' && (isImg || /message|text|sms|chat|screen/i.test(hay))) score += 2.2;
    if (cat === 'email' && isEml) score += 2.8;
    if ((cat === 'business_record' || cat === 'contract_official') && (isPdfDoc || isImg)) score += 1.2;

    if (score > bestScore && score >= 3) {
      bestScore = score;
      best = ev;
    }
  }

  return best;
}

export function evaluateEvidenceIntakePlan(
  rawText: string,
  caseData: CaseDetail | null,
): EvidenceAdmissibilityItem[] {
  const lines = parseRawEvidenceLines(rawText);
  if (!lines.length) return [];

  const juris: JurisdictionId = caseData?.jurisdiction_id || 'tx_trcp';
  const rules = rulePrefix(juris);
  const exhibits = caseData?.evidence_items || [];
  const hasWitness = (caseData?.witnesses?.length || 0) > 0;

  return lines.map((rawLabel, idx) => {
    const cat = classifyEvidenceCategory(rawLabel);
    const matched = matchVaultExhibit(rawLabel, cat.id, exhibits);
    const hasSealedFile = Boolean(matched);
    const hasTranscript = Boolean(matched?.linked_transcript_bates);
    const hasDate = Boolean(matched?.event_date && !matched.event_date.includes('[MISSING'));
    const piiCount = matched?.pii_flag_count ?? 0;

    const reqs: FoundationRequirement[] = [];

    // Requirement 1: Original / Duplicate Sealed in Vault (applies to all categories)
    reqs.push({
      id: 'raw_file',
      label: 'Untouched Original File Sealed in Safe',
      ruleCitation: rules.bestEv,
      status: hasSealedFile ? 'present' : 'missing',
      detail: matched
        ? `Matched to ${matched.bates_number} (${matched.filename})`
        : 'Not matched to a physically sealed file in your Vault yet.',
      actionStep: matched
        ? 'Keep original unaltered in Vault.'
        : 'Drag & drop the raw original file onto your User Recess Office PC monitor.',
    });

    if (cat.id === 'audio_video') {
      reqs.push({
        id: 'transcript',
        label: 'Verified Draft Transcript Paired for Court Record',
        ruleCitation: rules.auth,
        status: hasTranscript ? 'present' : 'missing',
        detail: hasTranscript
          ? `Paired draft transcript: ${matched?.linked_transcript_bates} (verify word-for-word against recording)`
          : 'No transcript paired yet — courts generally expect a reviewed transcript alongside audio/video.',
        actionStep: hasSealedFile
          ? 'Automatic background transcription saves a paired copy in your Safe & Desk Binder — verify lines before court.'
          : 'Drop the media file on your Desk PC so automatic transcription seals a copy in your Safe and Desk Binder.',
      });
      reqs.push({
        id: 'date_device',
        label: 'Date, Time & Recording Device Logged',
        ruleCitation: rules.auth,
        status: hasDate ? 'present' : 'missing',
        detail: hasDate ? `Date logged: ${matched?.event_date}` : 'Recording date/time is not logged on the exhibit yet.',
        actionStep: 'Confirm the exact date recorded so it anchors on your Timeline Calendar.',
      });
      reqs.push({
        id: 'witness',
        label: 'Personal-Knowledge Witness (Who Recorded or Was Present)',
        ruleCitation: rules.auth,
        status: hasWitness ? 'verify' : 'missing',
        detail: hasWitness
          ? 'Witness directory has entries — confirm who can testify the recording is accurate and unedited.'
          : 'No witness listed yet to authenticate how and when the recording was captured.',
        actionStep: 'List yourself or the person who recorded/witnessed the clip in Courtroom → Witness Directory.',
      });
    } else if (cat.id === 'text_chat') {
      reqs.push({
        id: 'ocr_text',
        label: 'Readable Text / OCR Indexed & Complete Uncropped Thread',
        ruleCitation: `${rules.completeness} · ${rules.auth}`,
        status: hasTranscript ? 'present' : 'missing',
        detail: hasTranscript
          ? `Paired OCR extract: ${matched?.linked_transcript_bates}`
          : 'Screenshot text is not OCR-indexed yet; ensure full uncropped thread showing dates/sender.',
        actionStep: hasSealedFile
          ? 'Run Auto-OCR in Vault and check that phone numbers/usernames & timestamps are visible.'
          : 'Drop uncropped screenshots (showing contact header & dates) onto your PC.',
      });
      reqs.push({
        id: 'hearsay_check',
        label: 'Sender Identity & Hearsay Category Check',
        ruleCitation: `${rules.auth} · ${rules.opposing}`,
        status: 'verify',
        detail: 'Confirm who sent each message (phone #/account) and whether statements are by an opposing party.',
        actionStep: 'Prepare to testify how you recognize the sender’s number/account (Judge decides admissibility).',
      });
      reqs.push({
        id: 'pii_redaction',
        label: 'Sensitive Private Info Checked Before Public Filing',
        ruleCitation: rules.privacy,
        status: !hasSealedFile ? 'missing' : piiCount > 0 ? 'missing' : 'present',
        detail: !hasSealedFile
          ? 'Upload file first to run automatic PII check.'
          : piiCount > 0
            ? `${piiCount} sensitive PII item(s) detected — mask before e-filing.`
            : '0 raw SSN/account PII flags detected.',
        actionStep: 'Mask any SSN, bank number, or minor name before attaching to a public court filing.',
      });
    } else if (cat.id === 'email') {
      reqs.push({
        id: 'headers',
        label: 'Full Email Headers Visible (From / To / Date / Subject)',
        ruleCitation: rules.auth,
        status: hasSealedFile && hasDate ? 'present' : 'missing',
        detail: hasSealedFile
          ? hasDate
            ? `Date logged (${matched?.event_date}) — verify From/To/Subject headers appear on the copy.`
            : 'Log the email sent date and verify full From/To/Date headers are preserved (.eml preferred).'
          : 'Export as raw .eml or full header PDF rather than cropped text.',
        actionStep: 'Drop the raw .eml file (or full-header print-to-PDF) onto your PC monitor.',
      });
      reqs.push({
        id: 'hearsay_email',
        label: 'Author Attribution & Hearsay Basis Check',
        ruleCitation: `${rules.opposing} · ${rules.bizRec}`,
        status: 'verify',
        detail: 'Check whether the email is from an opposing party or kept in the regular course of business.',
        actionStep: 'Note the sender’s known email address & context in your Exhibit Notes (Judge decides at hearing).',
      });
    } else if (cat.id === 'photo') {
      reqs.push({
        id: 'exif_date',
        label: 'Capture Date / EXIF Metadata Logged',
        ruleCitation: rules.auth,
        status: hasDate ? 'present' : 'missing',
        detail: hasDate ? `Date logged: ${matched?.event_date}` : 'No capture date logged on the exhibit yet.',
        actionStep: 'Drop the original camera file (not a screenshot of a photo) so EXIF date stays intact.',
      });
      reqs.push({
        id: 'photo_witness',
        label: 'Witness Who Saw the Scene (Fair & Accurate Depiction)',
        ruleCitation: rules.auth,
        status: hasWitness ? 'verify' : 'missing',
        detail: hasWitness
          ? 'Confirm which listed witness can state the photo accurately shows the scene on that date.'
          : 'No witness listed yet to confirm the photo accurately depicts what they saw.',
        actionStep: 'Add yourself or the photographer in Courtroom → Witness Directory.',
      });
    } else if (cat.id === 'business_record') {
      reqs.push({
        id: 'biz_date',
        label: 'Transaction Date & Amount Logged',
        ruleCitation: rules.auth,
        status: hasDate ? 'present' : 'missing',
        detail: hasDate ? `Date logged: ${matched?.event_date}` : 'Date not yet logged on the exhibit.',
        actionStep: 'Confirm the receipt/invoice date and amount so it syncs to your Timeline & Ledger.',
      });
      reqs.push({
        id: 'biz_affidavit',
        label: 'Business Records Affidavit OR Custodian Testimony',
        ruleCitation: `${rules.bizRec} · ${rules.bizAff}`,
        status: 'missing',
        detail: 'Third-party business records typically require a records custodian witness or a timely Business Records Affidavit.',
        actionStep: `Review ${rules.bizAff} well ahead of trial if relying on third-party invoices/records.`,
      });
      reqs.push({
        id: 'biz_pii',
        label: 'Account / Card Numbers Redacted for Public Filing',
        ruleCitation: rules.privacy,
        status: !hasSealedFile ? 'missing' : piiCount > 0 ? 'missing' : 'present',
        detail: piiCount > 0 ? `${piiCount} PII flag(s) found — leave only last 4 digits.` : 'Verify only last 4 account digits show.',
        actionStep: 'Mask full bank/card account numbers before filing publicly.',
      });
    } else if (cat.id === 'contract_official') {
      reqs.push({
        id: 'complete_signed',
        label: 'Complete Executed Copy (All Pages & Signatures)',
        ruleCitation: `${rules.bestEv} · ${rules.completeness}`,
        status: hasSealedFile ? 'verify' : 'missing',
        detail: hasSealedFile
          ? 'Verify every page, addendum, and signature page is included in the sealed PDF.'
          : 'Upload all pages (including signatures & attachments), not just page 1.',
        actionStep: 'Verify all pages & signatures appear in View Original before hearing day.',
      });
      reqs.push({
        id: 'signed_date',
        label: 'Execution / Service Date Logged',
        ruleCitation: rules.auth,
        status: hasDate ? 'present' : 'missing',
        detail: hasDate ? `Date logged: ${matched?.event_date}` : 'Execution or notice date not logged yet.',
        actionStep: 'Confirm the exact signing or delivery date to anchor court clocks.',
      });
    } else {
      reqs.push({
        id: 'doc_date',
        label: 'Date & Author / Source Identified',
        ruleCitation: rules.auth,
        status: hasDate ? 'present' : 'missing',
        detail: hasDate ? `Date logged: ${matched?.event_date}` : 'Confirm when and by whom this document/proof was created.',
        actionStep: 'Log the source and date so it links cleanly into your Timeline & Matrix.',
      });
      reqs.push({
        id: 'doc_witness',
        label: 'Sponsoring Witness Identified',
        ruleCitation: rules.auth,
        status: hasWitness ? 'verify' : 'missing',
        detail: hasWitness ? 'Confirm which witness has personal knowledge of this item.' : 'No sponsoring witness listed yet.',
        actionStep: 'List the witness with personal knowledge in Courtroom → Witness Directory.',
      });
    }

    const presentCount = reqs.filter((r) => r.status === 'present').length;
    const missingCount = reqs.filter((r) => r.status === 'missing').length;
    const firstMissing = reqs.find((r) => r.status === 'missing') || reqs.find((r) => r.status === 'verify');

    return {
      id: `intake_ev_${idx + 1}`,
      rawLabel,
      category: cat.id,
      categoryLabel: cat.label,
      matchedExhibit: matched
        ? {
            id: matched.id,
            batesNumber: matched.bates_number,
            filename: matched.filename,
            hasTranscript,
            hasDate,
          }
        : null,
      requirements: reqs,
      presentCount,
      missingCount,
      nextAction: firstMissing ? firstMissing.actionStep : 'Ready for personal-knowledge review before hearing.',
    };
  });
}

/** 1-at-a-time Accept / Reject Evidence Admissibility Plan card rendered inside the Vault. */
export function renderEvidenceIntakePlanHtml(
  items: EvidenceAdmissibilityItem[],
  lang: LanguageCode,
  caseId = '',
  activeIndex = 0,
): string {
  const es = lang === 'es';
  if (!items.length) {
    return `<div style="font-size:11.5px;color:var(--muted);line-height:1.45">${
      es
        ? 'No hay pruebas enlistadas todavía. Las pruebas mencionadas en tu entrevista de la PC aparecerán aquí una por una para aceptar o rechazar.'
        : 'No declared proof items waiting right now. Proof mentioned during your Desk PC intake interview appears here one item at a time to accept or reject.'
    }</div>`;
  }

  const acceptedSet = loadAcceptedEvidenceLabels(caseId);
  const acceptedCount = items.filter((it) => acceptedSet.has(normEvKey(it.rawLabel))).length;
  const pendingCount = items.length - acceptedCount;
  const sealedMatched = items.filter((it) => Boolean(it.matchedExhibit)).length;

  const safeIdx = Math.max(0, Math.min(activeIndex, items.length - 1));
  const it = items[safeIdx];
  const isAccepted = acceptedSet.has(normEvKey(it.rawLabel));

  return `
    <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap;margin-bottom:8px;padding:6px 8px;border-radius:7px;background:rgba(212,168,79,0.10);border:1px solid rgba(212,168,79,0.32);font-size:11px">
      <strong style="color:var(--brass-bright)">${items.length} ${es ? 'Elementos' : 'Items'} · ${acceptedCount} ${es ? 'Aceptados' : 'Accepted'} · ${sealedMatched} ${es ? 'Sellados' : 'Sealed'}</strong>
      <div style="display:flex;align-items:center;gap:5px">
        <button type="button" class="btn-ghost" data-ev-plan-nav="prev" style="padding:2px 7px;font-size:10.5px"${items.length <= 1 ? ' disabled' : ''}>←</button>
        <span style="font-weight:700;color:#e2ecf8">${es ? 'Tarjeta' : 'Item'} ${safeIdx + 1} / ${items.length}</span>
        <button type="button" class="btn-ghost" data-ev-plan-nav="next" style="padding:2px 7px;font-size:10.5px"${items.length <= 1 ? ' disabled' : ''}>→</button>
      </div>
    </div>
    ${
      pendingCount === 0
        ? `<div style="margin-bottom:7px;padding:5px 8px;border-radius:6px;background:rgba(63,185,80,0.12);border:1px solid rgba(63,185,80,0.35);font-size:11px;color:#86efac">✓ ${
            es
              ? 'Todos los elementos han sido revisados y aceptados. Usa ← / → para ver cada uno.'
              : 'All declared items reviewed & accepted. Use ← / → to step through any item.'
          }</div>`
        : ''
    }
    <div style="padding:10px 11px;border-radius:8px;background:rgba(13,21,34,0.88);border:1px solid ${
      isAccepted ? 'rgba(63,185,80,0.52)' : it.matchedExhibit ? 'rgba(88,166,255,0.45)' : 'rgba(212,168,79,0.52)'
    }">
      <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:6px;flex-wrap:wrap">
        <strong style="font-size:13px;color:#fff;line-height:1.35">${esc(it.rawLabel)}</strong>
        <div style="display:flex;gap:4px;flex-wrap:wrap">
          <span class="tag ${isAccepted ? 'ok' : 'info'}" style="font-size:9.5px">${
            isAccepted ? (es ? '✓ ACEPTADO' : '✓ ACCEPTED') : (es ? 'REVISAR 1 A 1' : 'REVIEW 1 BY 1')
          }</span>
          <span class="tag ${it.matchedExhibit ? 'ok' : 'req'}" style="font-size:9.5px">${
            it.matchedExhibit ? `✓ ${esc(it.matchedExhibit.batesNumber)}` : (es ? '⚠ SIN SUBIR' : '⚠ NOT ON PC YET')
          }</span>
        </div>
      </div>
      <div style="font-size:10.5px;color:#7dd3fc;margin-top:3px">${esc(it.categoryLabel)} · ${it.presentCount}/${it.requirements.length} ${es ? 'presentes' : 'present'}</div>
      <div style="margin-top:6px;display:flex;flex-direction:column;gap:4px">
        ${it.requirements
          .map(
            (r) => `
          <div style="font-size:11px;line-height:1.35;color:${r.status === 'present' ? '#86efac' : r.status === 'missing' ? '#fca5a5' : '#fde68a'}">
            ${r.status === 'present' ? '✓' : r.status === 'missing' ? '✕' : '•'} <strong>${esc(r.label)}</strong>
            <span style="color:var(--muted)">(${esc(r.ruleCitation)})</span>
            <div style="color:#cbd5e1;padding-left:12px;font-size:10.5px">${esc(r.detail)} — <em>${es ? 'Siguiente:' : 'Next:'} ${esc(r.actionStep)}</em></div>
          </div>`,
          )
          .join('')}
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:10px;padding-top:8px;border-top:1px solid rgba(255,255,255,0.08)">
        <button type="button" class="btn-brass" data-ev-plan-accept="${esc(it.rawLabel)}" style="flex:1;min-width:130px;padding:6px 10px;font-size:11.5px;justify-content:center">
          ${
            isAccepted
              ? (es ? '✓ Aceptado · Siguiente →' : '✓ Accepted · Next Item →')
              : (es ? '✓ Aceptar y Conservar' : '✓ Accept & Keep')
          }
        </button>
        <button type="button" class="btn-ghost" data-ev-plan-reject="${esc(it.rawLabel)}" style="flex:1;min-width:130px;padding:6px 10px;font-size:11.5px;justify-content:center;border-color:rgba(248,81,73,0.48);color:#fca5a5">
          ✕ ${es ? 'Rechazar y Quitar' : 'Reject & Remove'}
        </button>
      </div>
    </div>
    <div style="margin-top:6px;font-size:10px;color:var(--muted);line-height:1.35">
      🛡 <strong>Non-UPL Preparation Checklist Only:</strong> Shows public Texas foundation rules &amp; clerical gaps. Final admissibility is always decided by the Judge.
    </div>
  `;
}
