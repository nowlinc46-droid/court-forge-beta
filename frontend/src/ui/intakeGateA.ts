/** Phase 2 — Gate A: 1-by-1 Intake Confirmation Cards & Neutral Texas Claim-Basis Picker.
 *
 * Replaces silent auto-apply after /debrief/parse. Every extracted fact is proposed to the user
 * across 5 focused cards (Accept / Skip / 🎙️ Speak a Fix — zero typing required) before committing
 * to the canonical server CaseRecord and DeclaredEvidence table.
 *
 * Strictly Non-UPL (Tex. Gov't Code § 81.101(c)): neutral clerical confirmation & basis labels only.
 */
import type {
  CaseDetail,
  DebriefApplyPayload,
  DebriefClaimItem,
  DebriefMoneyItem,
  DebriefParseResponse,
  DebriefStatutoryDeadlineItem,
  DebriefTimelineItem,
  DebriefWitnessItem,
} from '../api/client';
import type { VoiceDictationHelper } from './deskPcIntake';

export interface NeutralTexasClaimOption {
  title: string;
  statute: string;
  plainTag: string;
}

export const NEUTRAL_TEXAS_CLAIM_BASES: NeutralTexasClaimOption[] = [
  { title: 'Breach of Contract', statute: 'Tex. Civ. Prac. & Rem. Code § 16.004 / § 38.001', plainTag: 'Agreement / Deposit / Unfinished Work' },
  { title: 'Texas Deceptive Trade Practices Act (DTPA)', statute: 'Tex. Bus. & Com. Code § 17.46 / § 17.505', plainTag: 'Consumer / False Promise' },
  { title: 'Conversion', statute: 'Tex. Civ. Prac. & Rem. Code § 16.003', plainTag: 'Property Wrongfully Kept or Taken' },
  { title: 'Texas Theft Liability Act (TTLA)', statute: 'Tex. Civ. Prac. & Rem. Code Ch. 134', plainTag: 'Unlawful Appropriation of Property' },
  { title: 'Fraud / Fraudulent Inducement', statute: 'Tex. Civ. Prac. & Rem. Code § 16.004(a)(4)', plainTag: 'False Statement You Relied On' },
  { title: 'Property Damage / Negligence', statute: 'Tex. Civ. Prac. & Rem. Code § 16.003', plainTag: 'Damage to Property or Injury' },
  { title: 'Unjust Enrichment / Money Had & Received', statute: 'Texas Common Law', plainTag: 'Money Paid Without Value Received' },
  { title: 'Landlord-Tenant / Security Deposit', statute: 'Tex. Prop. Code Ch. 92 (§ 92.104 / § 92.056)', plainTag: 'Deposit Return / Repair Duty' },
  { title: 'Sworn Account / Debt Collection', statute: 'Tex. R. Civ. P. 185 & 508', plainTag: 'Unpaid Account / Invoice Dispute' },
];

export interface GateADraftState {
  step: number; // 0..4
  userRole: 'plaintiff' | 'defendant';
  userName: string;
  otherPartyName: string;
  countyName: string;
  courtName: string;
  courtTier: 'jp_small_claims' | 'county' | 'district' | '';
  caseNumber: string;
  preSuit: boolean;
  dateServedIso: string;
  reliefBand: string;
  juryDemand: boolean;
  language: 'en' | 'es';
  selectedClaims: Array<DebriefClaimItem & { kept: boolean }>;
  timelineEvents: Array<DebriefTimelineItem & { kept: boolean }>;
  statutoryDeadlines: Array<DebriefStatutoryDeadlineItem & { kept: boolean }>;
  witnesses: Array<DebriefWitnessItem & { kept: boolean }>;
  moneyAmounts: Array<DebriefMoneyItem & { kept: boolean; entry_type: 'demand' | 'expense' | 'offer' | 'payment_credit' }>;
  evidenceMentions: Array<{ label: string; kept: boolean }>;
}

function esc(s: string): string {
  return String(s || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function inferCourtTier(courtName: string): 'jp_small_claims' | 'county' | 'district' | '' {
  const low = (courtName || '').toLowerCase();
  if (low.includes('justice') || low.includes('small claims') || /\bjp\b/.test(low)) return 'jp_small_claims';
  if (low.includes('county court') || low.includes('county civil')) return 'county';
  if (low.includes('district')) return 'district';
  return '';
}

export function createGateAState(parsed: DebriefParseResponse, currentCase: CaseDetail): GateADraftState {
  const d = parsed.data;
  const existingSelf =
    currentCase.party_role === 'defendant' ? currentCase.defendant_name : currentCase.plaintiff_name;
  const cleanSelf = existingSelf && !existingSelf.includes('[MISSING:') ? existingSelf : '';
  const courtName = (d?.court_name || '').trim();
  const countyName = (d?.county_or_city || currentCase.county_name || '').trim();

  const claims: Array<DebriefClaimItem & { kept: boolean }> = (d?.claims || []).map((c) => ({
    ...c,
    kept: true,
  }));

  return {
    step: 0,
    userRole: (d?.user_role === 'defendant' || d?.user_role === 'plaintiff'
      ? d.user_role
      : currentCase.party_role === 'defendant'
        ? 'defendant'
        : 'plaintiff'),
    userName: (d?.user_name || '').trim() || cleanSelf,
    otherPartyName: (d?.other_party_name || '').trim(),
    countyName,
    courtName,
    courtTier: inferCourtTier(courtName),
    caseNumber: (d?.case_number || '').trim(),
    preSuit: Boolean(d?.pre_suit),
    dateServedIso: d?.pre_suit ? '' : (d?.date_served_iso || '').trim(),
    reliefBand: (d?.relief_band || '').trim(),
    juryDemand: Boolean(d?.jury_demand),
    language: d?.language === 'es' ? 'es' : 'en',
    selectedClaims: claims,
    timelineEvents: (d?.timeline_events || []).map((t) => ({ ...t, kept: true })),
    statutoryDeadlines: (d?.statutory_deadlines || []).map((s) => ({ ...s, kept: true })),
    witnesses: (d?.witnesses || []).map((w) => ({ ...w, kept: true })),
    moneyAmounts: (d?.money_amounts || []).map((m) => {
      const rawType = String(m.entry_type || '').toLowerCase();
      const normalizedType: 'demand' | 'expense' | 'offer' | 'payment_credit' =
        rawType === 'demand' || rawType === 'expense' || rawType === 'offer' || rawType === 'payment_credit'
          ? rawType
          : 'demand';
      return {
        ...m,
        kept: true,
        entry_type: normalizedType,
      };
    }),
    evidenceMentions: (d?.evidence_mentions || [])
      .map((s) => s.trim())
      .filter((s) => s.length >= 3)
      .map((label) => ({ label, kept: true })),
  };
}

export function buildApplyPayloadFromGateA(st: GateADraftState): DebriefApplyPayload {
  const defaultCourtByTier: Record<string, string> = {
    jp_small_claims: 'Justice Court (Small Claims)',
    county: 'County Court at Law',
    district: 'District Court',
  };
  const resolvedCourt = st.courtName.trim() || defaultCourtByTier[st.courtTier] || '';

  return {
    apply_rule_pack: true,
    detected_rule_pack: 'tx_trcp',
    apply_language: true,
    language: st.language,
    apply_role_and_parties: Boolean(st.userName.trim() || st.otherPartyName.trim() || st.userRole),
    user_role: st.userRole,
    user_name: st.userName.trim(),
    other_party_name: st.otherPartyName.trim(),
    apply_court_and_case: Boolean(resolvedCourt || st.countyName.trim() || st.courtTier || st.caseNumber.trim()),
    court_name: resolvedCourt,
    county_name: st.countyName.trim(),
    court_tier: st.courtTier,
    case_number: st.caseNumber.trim(),
    apply_pre_suit: true,
    pre_suit: st.preSuit,
    relief_band: st.reliefBand.trim(),
    apply_jury_demand: st.juryDemand,
    jury_demand: st.juryDemand,
    apply_served_date: !st.preSuit && Boolean(st.dateServedIso.trim()),
    date_served_iso: st.preSuit ? '' : st.dateServedIso.trim(),
    timeline_events: st.timelineEvents.filter((t) => t.kept).map(({ kept: _k, ...rest }) => rest),
    statutory_deadlines: st.statutoryDeadlines.filter((s) => s.kept).map(({ kept: _k, ...rest }) => rest),
    claims: st.selectedClaims.filter((c) => c.kept).map(({ kept: _k, ...rest }) => rest),
    witnesses: st.witnesses.filter((w) => w.kept).map(({ kept: _k, ...rest }) => rest),
    money_amounts: st.moneyAmounts.filter((m) => m.kept).map(({ kept: _k, ...rest }) => rest),
    evidence_mentions: st.evidenceMentions.filter((e) => e.kept).map((e) => e.label),
  };
}

const STEP_LABELS = [
  '1. Role & Parties',
  '2. Court & Posture',
  '3. Claim Basis',
  '4. Key Dates',
  '5. Money & Evidence',
];

export function renderGateAConfirmationHtml(st: GateADraftState): string {
  const stepPills = STEP_LABELS.map((lbl, idx) => {
    const active = st.step === idx;
    const done = idx < st.step;
    return `<button type="button" class="${active ? 'btn-brass' : 'btn-ghost'}" data-gatea-step="${idx}" style="padding:3px 9px;font-size:10.5px;${done ? 'border-color:rgba(74,222,128,.45);color:#86efac' : ''}">${done ? '✓ ' : ''}${lbl}</button>`;
  }).join('');

  let cardBody = '';

  if (st.step === 0) {
    cardBody = `
      <div style="display:flex;flex-direction:column;gap:10px">
        <div style="font-size:12px;color:#cbd5e1">Confirm who is bringing the claim and who is on the other side. Tap <strong>🎙️ Speak</strong> to fix any name without typing.</div>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <button type="button" class="${st.userRole === 'plaintiff' ? 'btn-brass' : 'btn-ghost'}" data-gatea-role="plaintiff" style="padding:6px 12px;font-size:11.5px">⚖️ I am the Plaintiff (Filing Claim)</button>
          <button type="button" class="${st.userRole === 'defendant' ? 'btn-brass' : 'btn-ghost'}" data-gatea-role="defendant" style="padding:6px 12px;font-size:11.5px">🛡️ I am the Defendant (Responding)</button>
        </div>
        <div style="display:grid;grid-template-columns:1fr auto;gap:8px;align-items:end">
          <div>
            <label style="font-size:11px;color:var(--brass-bright);font-weight:700;display:block;margin-bottom:3px">Your Full Legal Name</label>
            <input id="gatea-user-name" type="text" value="${esc(st.userName)}" placeholder="Speak or enter your full name" style="width:100%" />
          </div>
          <button type="button" class="btn-ghost" data-gatea-voice="userName" style="padding:7px 11px;font-size:11.5px">🎙️ Speak</button>
        </div>
        <div style="display:grid;grid-template-columns:1fr auto;gap:8px;align-items:end">
          <div>
            <label style="font-size:11px;color:var(--brass-bright);font-weight:700;display:block;margin-bottom:3px">Opposing Party Name(s)</label>
            <input id="gatea-other-party" type="text" value="${esc(st.otherPartyName)}" placeholder="Person or company on the other side" style="width:100%" />
          </div>
          <button type="button" class="btn-ghost" data-gatea-voice="otherPartyName" style="padding:7px 11px;font-size:11.5px">🎙️ Speak</button>
        </div>
      </div>`;
  } else if (st.step === 1) {
    cardBody = `
      <div style="display:flex;flex-direction:column;gap:10px">
        <div style="font-size:12px;color:#cbd5e1">Confirm whether this case is filed yet, which Texas county it belongs in, and the court level.</div>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <button type="button" class="${st.preSuit ? 'btn-brass' : 'btn-ghost'}" data-gatea-presuit="1" style="padding:6px 12px;font-size:11.5px">📋 Pre-Suit (Nothing Filed Yet)</button>
          <button type="button" class="${!st.preSuit ? 'btn-brass' : 'btn-ghost'}" data-gatea-presuit="0" style="padding:6px 12px;font-size:11.5px">🏛️ Already Filed / Papers Served</button>
        </div>
        <div style="display:grid;grid-template-columns:1fr auto;gap:8px;align-items:end">
          <div>
            <label style="font-size:11px;color:var(--brass-bright);font-weight:700;display:block;margin-bottom:3px">Texas County</label>
            <input id="gatea-county" type="text" value="${esc(st.countyName)}" placeholder="e.g., Harris County, Dallas County" style="width:100%" />
          </div>
          <button type="button" class="btn-ghost" data-gatea-voice="countyName" style="padding:7px 11px;font-size:11.5px">🎙️ Speak</button>
        </div>
        <div>
          <label style="font-size:11px;color:var(--brass-bright);font-weight:700;display:block;margin-bottom:5px">Texas Court Tier (1-Tap)</label>
          <div style="display:flex;gap:6px;flex-wrap:wrap">
            <button type="button" class="${st.courtTier === 'jp_small_claims' ? 'btn-brass' : 'btn-ghost'}" data-gatea-tier="jp_small_claims" style="padding:5px 10px;font-size:11px">Justice Court / Small Claims (≤ $20k)</button>
            <button type="button" class="${st.courtTier === 'county' ? 'btn-brass' : 'btn-ghost'}" data-gatea-tier="county" style="padding:5px 10px;font-size:11px">County Court at Law</button>
            <button type="button" class="${st.courtTier === 'district' ? 'btn-brass' : 'btn-ghost'}" data-gatea-tier="district" style="padding:5px 10px;font-size:11px">District Court</button>
          </div>
        </div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px">
          <div>
            <label style="font-size:11px;color:var(--muted);display:block;margin-bottom:3px">Court Name (Optional detail / precinct)</label>
            <input id="gatea-court" type="text" value="${esc(st.courtName)}" placeholder="e.g., Justice Court Precinct 1" style="width:100%" />
          </div>
          <div>
            <label style="font-size:11px;color:var(--muted);display:block;margin-bottom:3px">${st.preSuit ? 'Cause Number (blank until filed)' : 'Cause Number / Date Served'}</label>
            <input id="gatea-case-num" type="text" value="${esc(st.caseNumber)}" placeholder="${st.preSuit ? 'Assigned by Clerk at filing' : 'Exact Cause No. on Citation'}" style="width:100%" />
          </div>
        </div>
      </div>`;
  } else if (st.step === 2) {
    const activeTitles = new Set(st.selectedClaims.filter((c) => c.kept).map((c) => c.claim_title.toLowerCase()));
    const chips = NEUTRAL_TEXAS_CLAIM_BASES.map((opt) => {
      const isOn = st.selectedClaims.some(
        (c) => c.kept && c.claim_title.toLowerCase().includes(opt.title.split(' ')[0].toLowerCase()) && (c.claim_title.toLowerCase() === opt.title.toLowerCase() || opt.title.toLowerCase().includes(c.claim_title.toLowerCase())),
      ) || activeTitles.has(opt.title.toLowerCase());
      return `<button type="button" class="${isOn ? 'btn-brass' : 'btn-ghost'}" data-gatea-claim-toggle="${esc(opt.title)}" style="text-align:left;padding:8px 10px;display:flex;flex-direction:column;gap:2px">
        <span style="font-size:11.5px;font-weight:800">${isOn ? '✓ ' : '+ '}${esc(opt.title)}</span>
        <span style="font-size:10px;opacity:.85">${esc(opt.plainTag)} · ${esc(opt.statute)}</span>
      </button>`;
    }).join('');

    const customExtracted = st.selectedClaims
      .map((c, idx) => {
        const isCatalog = NEUTRAL_TEXAS_CLAIM_BASES.some(
          (o) => o.title.toLowerCase() === c.claim_title.toLowerCase(),
        );
        if (isCatalog) return '';
        return `<button type="button" class="${c.kept ? 'btn-brass' : 'btn-ghost'}" data-gatea-claim-idx="${idx}" style="padding:4px 10px;font-size:11px">${c.kept ? '✓ ' : '✕ '}${esc(c.claim_title)}</button>`;
      })
      .filter(Boolean)
      .join('');

    cardBody = `
      <div style="display:flex;flex-direction:column;gap:10px">
        <div style="font-size:12px;color:#cbd5e1">
          <strong>Neutral Texas Legal Basis Picker (Non-UPL):</strong> CourtForge never recommends which claim to file. Tap any Texas civil basis you want tracked on your Claim-to-Proof Checklist, or leave blank to decide later in the Law Library.
        </div>
        ${customExtracted ? `<div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center"><span style="font-size:10.5px;color:var(--brass-bright);font-weight:700">From your story:</span>${customExtracted}</div>` : ''}
        <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(235px,1fr));gap:7px">
          ${chips}
        </div>
      </div>`;
  } else if (st.step === 3) {
    const tlRows = st.timelineEvents.length
      ? st.timelineEvents
          .map(
            (ev, idx) => `<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;padding:6px 9px;border-radius:7px;border:1px solid rgba(255,255,255,.1);background:rgba(12,18,28,.85)">
              <div style="font-size:11.5px;color:${ev.kept ? '#e2e8f0' : 'var(--muted)'};${ev.kept ? '' : 'text-decoration:line-through'}">
                <strong style="color:var(--brass-bright)">${esc(ev.date_iso)}</strong> — ${esc(ev.title)}
              </div>
              <button type="button" class="${ev.kept ? 'btn-brass' : 'btn-ghost'}" data-gatea-tl="${idx}" style="padding:3px 9px;font-size:10.5px">${ev.kept ? '✓ Keep' : '✕ Skip'}</button>
            </div>`,
          )
          .join('')
      : `<div style="font-size:11.5px;color:var(--muted)">No specific dates were detected in your story. You can add dates anytime on the Wall Calendar.</div>`;

    const dlRows = st.statutoryDeadlines.length
      ? `<div style="margin-top:6px"><strong style="font-size:11px;color:#86efac">Statutory Notice Clocks Computed:</strong>
          ${st.statutoryDeadlines
            .map(
              (dl, idx) => `<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;padding:6px 9px;margin-top:4px;border-radius:7px;border:1px solid rgba(74,222,128,.3);background:rgba(20,40,30,.5)">
                <span style="font-size:11.5px;color:#e2e8f0"><strong>${esc(dl.due_date_iso)}</strong> — ${esc(dl.title)} (${esc(dl.rule_citation)})</span>
                <button type="button" class="${dl.kept ? 'btn-brass' : 'btn-ghost'}" data-gatea-dl="${idx}" style="padding:3px 9px;font-size:10.5px">${dl.kept ? '✓ Keep' : '✕ Skip'}</button>
              </div>`,
            )
            .join('')}
        </div>`
      : '';

    cardBody = `
      <div style="display:flex;flex-direction:column;gap:8px;max-height:300px;overflow-y:auto">
        <div style="font-size:12px;color:#cbd5e1">Confirm the key dates from your story (toggle off any date you don't want on your timeline):</div>
        ${tlRows}
        ${dlRows}
      </div>`;
  } else {
    const moneyRows = st.moneyAmounts.length
      ? st.moneyAmounts
          .map(
            (m, idx) => `<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;padding:6px 9px;border-radius:7px;border:1px solid rgba(255,255,255,.1);background:rgba(12,18,28,.85);flex-wrap:wrap">
              <div style="font-size:11.5px;color:${m.kept ? '#e2e8f0' : 'var(--muted)'}">
                <strong style="color:var(--brass-bright)">$${Number(m.amount_usd || 0).toLocaleString()}</strong> — ${esc(m.description)}
              </div>
              <div style="display:flex;gap:5px">
                <button type="button" class="${m.entry_type === 'demand' || m.entry_type === 'expense' ? 'btn-brass' : 'btn-ghost'}" data-gatea-money-type="${idx}" style="padding:3px 8px;font-size:10px">${m.entry_type === 'demand' || m.entry_type === 'expense' ? 'Amount Claimed / Owed' : 'Contract Price / Reference'}</button>
                <button type="button" class="${m.kept ? 'btn-brass' : 'btn-ghost'}" data-gatea-money="${idx}" style="padding:3px 8px;font-size:10px">${m.kept ? '✓ Keep' : '✕ Skip'}</button>
              </div>
            </div>`,
          )
          .join('')
      : `<div style="font-size:11.5px;color:var(--muted)">No dollar amounts detected.</div>`;

    const witRows = st.witnesses.length
      ? st.witnesses
          .map(
            (w, idx) => `<button type="button" class="${w.kept ? 'btn-brass' : 'btn-ghost'}" data-gatea-wit="${idx}" style="padding:4px 9px;font-size:11px">${w.kept ? '✓ ' : '✕ '}${esc(w.name)}${w.role ? ` (${esc(w.role)})` : ''}</button>`,
          )
          .join('')
      : `<span style="font-size:11.5px;color:var(--muted)">No witnesses detected.</span>`;

    const evRows = st.evidenceMentions.length
      ? st.evidenceMentions
          .map(
            (ev, idx) => `<button type="button" class="${ev.kept ? 'btn-brass' : 'btn-ghost'}" data-gatea-ev="${idx}" style="padding:4px 9px;font-size:11px">${ev.kept ? '✓ ' : '✕ '}📄 ${esc(ev.label)}</button>`,
          )
          .join('')
      : `<span style="font-size:11.5px;color:var(--muted)">No specific evidence items listed yet.</span>`;

    cardBody = `
      <div style="display:flex;flex-direction:column;gap:10px;max-height:310px;overflow-y:auto">
        <div>
          <div style="font-size:11px;font-weight:800;color:var(--brass-bright);text-transform:uppercase;margin-bottom:4px">Dollar Amounts (Tap label to classify)</div>
          <div style="display:flex;flex-direction:column;gap:5px">${moneyRows}</div>
        </div>
        <div>
          <div style="font-size:11px;font-weight:800;color:var(--brass-bright);text-transform:uppercase;margin-bottom:4px">Witnesses</div>
          <div style="display:flex;gap:6px;flex-wrap:wrap">${witRows}</div>
        </div>
        <div>
          <div style="font-size:11px;font-weight:800;color:var(--brass-bright);text-transform:uppercase;margin-bottom:4px">Declared Evidence (Saved to Server · Auto-Sealed on Vault Drop)</div>
          <div style="display:flex;gap:6px;flex-wrap:wrap">${evRows}</div>
        </div>
      </div>`;
  }

  return `
    <div style="padding:12px 14px;border-radius:11px;border:1px solid rgba(212,168,79,.48);background:rgba(14,21,33,.96);display:flex;flex-direction:column;gap:11px">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
        <div style="font-size:11px;font-weight:800;letter-spacing:.06em;text-transform:uppercase;color:var(--brass-bright)">
          GATE A · CONFIRM YOUR CASE BEFORE SAVING (STEP ${st.step + 1} OF 5)
        </div>
        <div style="display:flex;gap:4px;flex-wrap:wrap">${stepPills}</div>
      </div>

      ${cardBody}

      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;padding-top:8px;border-top:1px solid rgba(255,255,255,.08);flex-wrap:wrap">
        <button type="button" class="btn-ghost" id="gatea-prev" style="padding:6px 12px;font-size:11.5px" ${st.step === 0 ? 'disabled' : ''}>← Back</button>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          ${
            st.step < 4
              ? `<button type="button" class="btn-brass" id="gatea-next" style="padding:7px 14px;font-size:12px;font-weight:800">Confirm &amp; Next →</button>`
              : `<button type="button" class="btn-brass" id="gatea-commit" style="padding:8px 16px;font-size:12.5px;font-weight:800">✅ Confirm &amp; Save to Case Record →</button>`
          }
        </div>
      </div>
    </div>`;
}

export function wireGateAConfirmationHandlers(
  host: HTMLElement,
  st: GateADraftState,
  dictation: VoiceDictationHelper,
  callbacks: {
    rerender: () => void;
    onCommit: (payload: DebriefApplyPayload) => Promise<void>;
    toast: (msg: string) => void;
  },
): void {
  const syncInputsFromDom = () => {
    const un = host.querySelector<HTMLInputElement>('#gatea-user-name');
    if (un) st.userName = un.value;
    const op = host.querySelector<HTMLInputElement>('#gatea-other-party');
    if (op) st.otherPartyName = op.value;
    const co = host.querySelector<HTMLInputElement>('#gatea-county');
    if (co) st.countyName = co.value;
    const ct = host.querySelector<HTMLInputElement>('#gatea-court');
    if (ct) st.courtName = ct.value;
    const cn = host.querySelector<HTMLInputElement>('#gatea-case-num');
    if (cn) st.caseNumber = cn.value;
  };

  host.querySelectorAll<HTMLElement>('[data-gatea-step]').forEach((btn) => {
    btn.onclick = () => {
      syncInputsFromDom();
      st.step = Math.max(0, Math.min(4, Number(btn.dataset.gateaStep || 0)));
      callbacks.rerender();
    };
  });

  host.querySelectorAll<HTMLElement>('[data-gatea-role]').forEach((btn) => {
    btn.onclick = () => {
      syncInputsFromDom();
      st.userRole = btn.dataset.gateaRole === 'defendant' ? 'defendant' : 'plaintiff';
      callbacks.rerender();
    };
  });

  host.querySelectorAll<HTMLElement>('[data-gatea-presuit]').forEach((btn) => {
    btn.onclick = () => {
      syncInputsFromDom();
      st.preSuit = btn.dataset.gateaPresuit === '1';
      callbacks.rerender();
    };
  });

  host.querySelectorAll<HTMLElement>('[data-gatea-tier]').forEach((btn) => {
    btn.onclick = () => {
      syncInputsFromDom();
      const tier = (btn.dataset.gateaTier || '') as GateADraftState['courtTier'];
      st.courtTier = tier;
      if (!st.courtName.trim()) {
        if (tier === 'jp_small_claims') st.courtName = 'Justice Court (Small Claims)';
        else if (tier === 'county') st.courtName = 'County Court at Law';
        else if (tier === 'district') st.courtName = 'District Court';
      }
      callbacks.rerender();
    };
  });

  host.querySelectorAll<HTMLButtonElement>('[data-gatea-voice]').forEach((btn) => {
    btn.onclick = () => {
      const field = btn.dataset.gateaVoice as 'userName' | 'otherPartyName' | 'countyName';
      if (dictation.isListening()) {
        dictation.stop();
        btn.textContent = '🎙️ Speak';
        return;
      }
      if (!dictation.isSupported()) {
        callbacks.toast('Microphone dictation not supported in this browser — type directly in the box.');
        return;
      }
      let spoken = '';
      btn.textContent = '⏹ Stop';
      dictation.start(
        (chunk) => {
          if (chunk) spoken += chunk;
        },
        (listening) => {
          if (!listening) {
            btn.textContent = '🎙️ Speak';
            const clean = spoken.trim().replace(/[.,]+$/, '');
            if (clean) {
              st[field] = clean;
              callbacks.rerender();
            }
          }
        },
      );
    };
  });

  host.querySelectorAll<HTMLElement>('[data-gatea-claim-toggle]').forEach((btn) => {
    btn.onclick = () => {
      const title = btn.dataset.gateaClaimToggle || '';
      const opt = NEUTRAL_TEXAS_CLAIM_BASES.find((o) => o.title === title);
      if (!opt) return;
      const existing = st.selectedClaims.find(
        (c) => c.claim_title.toLowerCase() === title.toLowerCase() || title.toLowerCase().includes(c.claim_title.toLowerCase()),
      );
      if (existing) {
        existing.kept = !existing.kept;
      } else {
        st.selectedClaims.push({
          claim_title: opt.title,
          element_text: `${opt.statute} — selected by user in Gate A`,
          exact_quote: opt.title,
          kept: true,
        });
      }
      callbacks.rerender();
    };
  });

  host.querySelectorAll<HTMLElement>('[data-gatea-claim-idx]').forEach((btn) => {
    btn.onclick = () => {
      const idx = Number(btn.dataset.gateaClaimIdx);
      if (st.selectedClaims[idx]) {
        st.selectedClaims[idx].kept = !st.selectedClaims[idx].kept;
        callbacks.rerender();
      }
    };
  });

  host.querySelectorAll<HTMLElement>('[data-gatea-tl]').forEach((btn) => {
    btn.onclick = () => {
      const idx = Number(btn.dataset.gateaTl);
      if (st.timelineEvents[idx]) {
        st.timelineEvents[idx].kept = !st.timelineEvents[idx].kept;
        callbacks.rerender();
      }
    };
  });

  host.querySelectorAll<HTMLElement>('[data-gatea-dl]').forEach((btn) => {
    btn.onclick = () => {
      const idx = Number(btn.dataset.gateaDl);
      if (st.statutoryDeadlines[idx]) {
        st.statutoryDeadlines[idx].kept = !st.statutoryDeadlines[idx].kept;
        callbacks.rerender();
      }
    };
  });

  host.querySelectorAll<HTMLElement>('[data-gatea-money]').forEach((btn) => {
    btn.onclick = () => {
      const idx = Number(btn.dataset.gateaMoney);
      if (st.moneyAmounts[idx]) {
        st.moneyAmounts[idx].kept = !st.moneyAmounts[idx].kept;
        callbacks.rerender();
      }
    };
  });

  host.querySelectorAll<HTMLElement>('[data-gatea-money-type]').forEach((btn) => {
    btn.onclick = () => {
      const idx = Number(btn.dataset.gateaMoneyType);
      if (st.moneyAmounts[idx]) {
        const isClaimed = st.moneyAmounts[idx].entry_type === 'demand' || st.moneyAmounts[idx].entry_type === 'expense';
        st.moneyAmounts[idx].entry_type = isClaimed ? 'offer' : 'demand';
        callbacks.rerender();
      }
    };
  });

  host.querySelectorAll<HTMLElement>('[data-gatea-wit]').forEach((btn) => {
    btn.onclick = () => {
      const idx = Number(btn.dataset.gateaWit);
      if (st.witnesses[idx]) {
        st.witnesses[idx].kept = !st.witnesses[idx].kept;
        callbacks.rerender();
      }
    };
  });

  host.querySelectorAll<HTMLElement>('[data-gatea-ev]').forEach((btn) => {
    btn.onclick = () => {
      const idx = Number(btn.dataset.gateaEv);
      if (st.evidenceMentions[idx]) {
        st.evidenceMentions[idx].kept = !st.evidenceMentions[idx].kept;
        callbacks.rerender();
      }
    };
  });

  host.querySelector<HTMLButtonElement>('#gatea-prev')?.addEventListener('click', () => {
    syncInputsFromDom();
    st.step = Math.max(0, st.step - 1);
    callbacks.rerender();
  });

  host.querySelector<HTMLButtonElement>('#gatea-next')?.addEventListener('click', () => {
    syncInputsFromDom();
    if (st.step === 0 && (!st.userName.trim() || !st.otherPartyName.trim())) {
      callbacks.toast('Gate A required: Speak or enter both your name and the opposing party name before continuing.');
      const missingEl = !st.userName.trim()
        ? host.querySelector<HTMLInputElement>('#gatea-user-name')
        : host.querySelector<HTMLInputElement>('#gatea-other-party');
      missingEl?.focus();
      return;
    }
    if (st.step === 1 && !st.countyName.trim() && !st.courtName.trim() && !st.courtTier) {
      callbacks.toast('Gate A required: Speak or select your Texas county or court tier before continuing.');
      host.querySelector<HTMLInputElement>('#gatea-county')?.focus();
      return;
    }
    st.step = Math.min(4, st.step + 1);
    callbacks.rerender();
  });

  host.querySelector<HTMLButtonElement>('#gatea-commit')?.addEventListener('click', async (e) => {
    syncInputsFromDom();
    if (!st.userName.trim() || !st.otherPartyName.trim()) {
      st.step = 0;
      callbacks.rerender();
      callbacks.toast('Gate A required: Confirm both party names before saving your case record.');
      return;
    }
    if (!st.countyName.trim() && !st.courtName.trim() && !st.courtTier) {
      st.step = 1;
      callbacks.rerender();
      callbacks.toast('Gate A required: Confirm your Texas county or court tier before saving.');
      return;
    }
    const btn = e.currentTarget as HTMLButtonElement;
    btn.disabled = true;
    btn.textContent = 'Saving confirmed case record…';
    try {
      await callbacks.onCommit(buildApplyPayloadFromGateA(st));
    } finally {
      btn.disabled = false;
      btn.textContent = '✅ Confirm & Save to Case Record →';
    }
  });
}
