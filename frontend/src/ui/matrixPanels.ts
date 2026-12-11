/**
 * Zero-bloat UI panels & event wiring connecting the 5-Role Local Encoder + SQLite FTS5
 * Matrix Engine directly into all 6 Courthouse rooms.
 */
import {
  applyExtractedCaption,
  confirmExtractedFact,
  dismissExtractedFact,
  downloadDraftDocx,
  lockTemplateInClerk,
  queryWordGroups,
  searchStateRulePack,
  unlockTemplateInClerk,
  updateEvidenceMetadata,
  type CaseDetail,
  type EvidenceItem,
  type MatrixRuleMatch,
} from '../api/client';
import { renderTxRuleChip } from './texasRuleChips';

function fmtUsd(cents: number): string {
  return '$' + (cents / 100).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function fmtPages(n: number): string {
  return n === 1 ? '1 page' : `${n} pp`;
}

/** 1-Click Apply Extracted Caption & Auto-Locate State .gov SQLite Pack Banner */
export function renderCaptionAutoHydrateBanner(caseData: CaseDetail): string {
  const hint = caseData.matrix_summary?.caption_hint;
  if (!hint) return '';
  const hasMissing =
    (caseData.court_name || '').includes('[MISSING:') ||
    (caseData.plaintiff_name || '').includes('[MISSING:') ||
    (caseData.defendant_name || '').includes('[MISSING:') ||
    (caseData.case_number || '').startsWith('PRO-SE-');
  if (!hasMissing) return '';

  const packLabels: Record<string, string> = {
    tx_trcp: 'Texas (tx_trcp.sqlite)',
  };
  const packBadge = `<span class="tag ok">Active Pack: ${esc(packLabels.tx_trcp)}</span>`;

  return `
    <div class="card" style="border-color:rgba(63,185,80,0.55);background:rgba(63,185,80,0.07)">
      <h4>⚡ Case Caption Detected in ${esc(hint.bates_number || 'Filing')} <span class="tag ok">Quote-Verified</span></h4>
      <div style="font-size:11.5px;line-height:1.45;margin:4px 0">
        ${hint.case_number ? `<div><strong>Case #:</strong> <span class="mono">${esc(hint.case_number)}</span></div>` : ''}
        ${hint.court_name ? `<div><strong>Court:</strong> ${esc(hint.court_name)}</div>` : ''}
        ${hint.plaintiff_name || hint.defendant_name ? `<div><strong>Parties:</strong> ${esc(hint.plaintiff_name || '?')} v. ${esc(hint.defendant_name || '?')}</div>` : ''}
        ${hint.date_served_iso ? `<div><strong>Date Served:</strong> <span class="mono">${esc(hint.date_served_iso)}</span></div>` : ''}
      </div>
      <div style="margin-top:6px;display:flex;gap:6px;align-items:center;flex-wrap:wrap">
        <button class="btn-brass" style="padding:5px 10px;font-size:11.5px" data-action="apply-caption-hint">✓ Apply Caption &amp; Load Jurisdiction Pack</button>
        ${packBadge}
      </div>
    </div>
  `;
}

function esc(s: string | null | undefined): string {
  return String(s ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

/** Vault (M1): Courtroom Label, Origin Toggle, PII Badge, Encoder KeyBERT Verbatim Points & Foundation Script */
export function renderVaultM1Strip(ev: EvidenceItem, caseData: CaseDetail): string {
  const ms = caseData.matrix_summary;
  const trialLbl = ev.trial_exhibit_label || ev.bates_number;
  const origin = ev.source_origin || 'my_proof';
  const pages = ev.page_count || 1;
  const pii = ev.pii_flag_count || 0;
  const kps = ms?.keyphrases_by_bates?.[ev.bates_number] || [];
  const fcard = ms?.binder_audit?.foundation_cards?.find((f) => f.bates_number === ev.bates_number);
  const profile = ms?.doc_profiles?.[ev.bates_number];
  const ents = (ms?.extracted_entities || []).filter((x) => x.bates_number === ev.bates_number);
  const cites = (ms?.statute_cites || []).filter((x) => x.bates_number === ev.bates_number);

  const originTagCls = origin === 'opposing_side' ? 'req' : origin === 'court_clerk' ? 'info' : 'ok';
  return `
    <div style="margin-top:6px;padding:7px 8px;border-radius:7px;background:rgba(15,23,36,0.7);border:1px solid rgba(255,255,255,0.08);font-size:11px">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:6px;flex-wrap:wrap">
        <div style="display:flex;align-items:center;gap:5px;flex-wrap:wrap">
          <span class="tag ${originTagCls}">${esc(trialLbl)}</span>
          <span class="mono" style="color:var(--muted)">${fmtPages(pages)}</span>
          ${profile?.document_type ? `<span class="tag info">${esc(profile.document_type)}</span>` : ''}
          ${pii > 0 ? `<span class="tag req">⚠ ${pii} PII</span>` : '<span class="tag ok">✓ PII Clean</span>'}
        </div>
        <select class="field" style="margin:0;width:auto;padding:2px 6px;font-size:10.5px" data-ev-origin="${esc(ev.id)}" title="Who produced this exhibit? (Required for contradiction cross-checking)">
          <option value="my_proof" ${origin === 'my_proof' ? 'selected' : ''}>My Proof</option>
          <option value="opposing_side" ${origin === 'opposing_side' ? 'selected' : ''}>Opposing Side</option>
          <option value="court_clerk" ${origin === 'court_clerk' ? 'selected' : ''}>Court / Clerk</option>
        </select>
      </div>
      ${
        profile?.model
          ? `<div style="margin-top:4px;font-size:10px;color:#7dd3fc">
              🛡 Verified by ${esc(profile.model)} · ${profile.filter_stats?.accepted_items ?? 0} quote-verified · ${profile.filter_stats?.rejected_ungrounded ?? 0} ungrounded dropped · ${profile.filter_stats?.blocked_upl ?? 0} UPL blocked
            </div>`
          : ''
      }
      ${
        kps.length
          ? `<div style="margin-top:5px;display:flex;gap:4px;flex-wrap:wrap;align-items:center;max-width:100%">
              <span style="color:var(--muted);font-size:10px">Key Points:</span>
              ${kps.map((k) => `<span style="padding:1px 6px;border-radius:5px;background:rgba(167,139,250,0.16);border:1px solid rgba(167,139,250,0.35);color:#ddd6fe;font-size:10px;max-width:100%;overflow-wrap:anywhere">${esc(k)}</span>`).join('')}
            </div>`
          : ''
      }
      ${
        ents.length
          ? `<div style="margin-top:5px;display:flex;gap:4px;flex-wrap:wrap;align-items:center">
              <span style="color:var(--muted);font-size:10px">People / Entities:</span>
              ${ents.slice(0, 6).map((en) => `<span style="padding:1px 6px;border-radius:5px;background:rgba(56,189,248,0.14);border:1px solid rgba(56,189,248,0.32);color:#bae6fd;font-size:10px" title="p. ${en.page_number}: ${esc(en.exact_quote)}">${esc(en.name)} (${esc(en.role)} · p.${en.page_number})</span>`).join('')}
            </div>`
          : ''
      }
      ${
        cites.length
          ? `<div style="margin-top:5px;display:flex;gap:4px;flex-wrap:wrap;align-items:center">
              <span style="color:var(--muted);font-size:10px">Statutes / Rules Cited:</span>
              ${cites.slice(0, 6).map((ct) => `<span style="padding:1px 6px;border-radius:5px;background:rgba(212,168,79,0.16);border:1px solid rgba(212,168,79,0.38);color:var(--brass-bright);font-size:10px" title="${esc(ct.detail)}">${esc(ct.citation)} (p.${ct.page_number})</span>`).join('')}
            </div>`
          : ''
      }
      ${
        fcard
          ? `<details style="margin-top:5px">
              <summary style="cursor:pointer;color:var(--brass-bright);font-size:10.5px">⚖️ Foundation (${esc(fcard.foundation_basis)}) · 2-Sentence Offer Script</summary>
              <div style="margin-top:4px;padding:6px;border-radius:6px;background:rgba(52,211,153,0.08);border:1px solid rgba(52,211,153,0.3);color:#dff7ea;font-style:italic;line-height:1.4">
                ${esc(fcard.script)}
              </div>
            </details>`
          : ''
      }
    </div>
  `;
}

/** Timeline (M2 + M3): Auto-Proposed Dates & Dollar Rows extracted once from M1 (1-click confirm) */
export function renderTimelineAutoFactsCard(caseData: CaseDetail): string {
  const ms = caseData.matrix_summary;
  const dates = ms?.proposed_dates || [];
  const amounts = ms?.proposed_amounts || [];
  const ledger = caseData.ledger_entries || [];
  const paidCents = ledger.filter((l) => l.entry_type === 'payment_credit').reduce((a, b) => a + b.amount_cents, 0);
  const claimCents = ledger.filter((l) => l.entry_type !== 'payment_credit').reduce((a, b) => a + b.amount_cents, 0);

  return `
    <div class="card" style="border-color:rgba(56,189,248,0.45)">
      <h4>⚡ Auto-Extracted Dates &amp; Dollar Amounts <span class="tag info">${dates.length + amounts.length} Pending</span></h4>
      <p style="font-size:11.5px;color:var(--muted)">Quote-verified directly from your Vault files — click <strong>✓ Confirm</strong> to add without re-typing.</p>
      ${
        dates.length
          ? `<div style="margin-top:6px"><strong style="font-size:11px;color:#7dd3fc">Proposed Timeline Dates (${dates.length})</strong>
              ${dates
                .map(
                  (d) => `<div class="ev-item" style="margin-top:4px;padding:6px 8px">
                    <div style="display:flex;justify-content:space-between;align-items:center;gap:6px">
                      <div><strong class="mono">${esc(d.value_text)}</strong> <span class="tag info">${esc(d.bates_number)}${d.page_number ? ` · p.${d.page_number}` : ''}</span></div>
                      <div style="display:flex;gap:4px">
                        <button class="btn-brass" style="padding:2px 7px;font-size:10.5px" data-fact-confirm="${esc(d.id)}">✓ Confirm</button>
                        <button class="btn-ghost" style="padding:2px 6px;font-size:10.5px" data-fact-dismiss="${esc(d.id)}">✕</button>
                      </div>
                    </div>
                    <div style="font-size:10.5px;color:var(--muted);margin-top:2px">${esc(d.context_snippet)}</div>
                  </div>`,
                )
                .join('')}
            </div>`
          : ''
      }
      ${
        amounts.length
          ? `<div style="margin-top:8px"><strong style="font-size:11px;color:#6ee7b7">Proposed Dollar Rows — Money Ledger (${amounts.length})</strong>
              ${amounts
                .map(
                  (a) => `<div class="ev-item" style="margin-top:4px;padding:6px 8px">
                    <div style="display:flex;justify-content:space-between;align-items:center;gap:6px">
                      <div><strong class="mono">${esc(a.value_text)}</strong> <span class="tag ok">${esc(a.bates_number)}${a.page_number ? ` · p.${a.page_number}` : ''}</span></div>
                      <div style="display:flex;gap:4px">
                        <button class="btn-brass" style="padding:2px 7px;font-size:10.5px" data-fact-confirm="${esc(a.id)}">✓ Confirm</button>
                        <button class="btn-ghost" style="padding:2px 6px;font-size:10.5px" data-fact-dismiss="${esc(a.id)}">✕</button>
                      </div>
                    </div>
                    <div style="font-size:10.5px;color:var(--muted);margin-top:2px">${esc(a.context_snippet)}</div>
                  </div>`,
                )
                .join('')}
            </div>`
          : ''
      }
      ${
        !dates.length && !amounts.length
          ? `<p style="font-size:11.5px;color:var(--muted);margin-top:6px">No unreviewed proposals right now — drop exhibits in Vault to extract dates &amp; dollar amounts automatically.</p>`
          : ''
      }
      <div style="margin-top:8px;padding-top:8px;border-top:1px solid var(--border);font-size:11.5px;display:flex;justify-content:space-between;flex-wrap:wrap;gap:6px">
        <span><strong>Confirmed Ledger:</strong> ${ledger.length} row(s)</span>
        <span class="mono">Paid/Credits: <strong style="color:#7ee787">${fmtUsd(paidCents)}</strong> · Claims/Expenses: <strong style="color:var(--brass-bright)">${fmtUsd(claimCents)}</strong></span>
      </div>
    </div>
  `;
}

/** Discovery & Conflicts (M4 + M11): Word-Group & Whole-Case Count FTS5 Cross-Ref + Auto-Clashes */
export function renderDiscoveryWordGroupsCard(caseData: CaseDetail): string {
  const ms = caseData.matrix_summary;
  const clusters = ms?.word_group_clusters || [];
  const clashes = ms?.detected_clashes || [];
  const autoTrack = ms?.auto_track;
  const llm = ms?.llm;
  const leads = ms?.discovery_leads || [];

  return `
    <div class="card" style="border-color:rgba(167,139,250,0.45)">
      <h4>🔎 Whole-Case Word-Group Search &amp; Cross-Ref <span class="tag info">${ms?.counts?.fts_pages_indexed ?? 0} Indexed Pages</span></h4>
      <div style="font-size:10.5px;margin-bottom:6px;color:${llm?.configured ? '#7ee787' : '#f0ca78'}">
        ${
          llm?.configured
            ? `⚡ Document Analysis Engine: <strong>${esc(llm.model)}</strong> · PII Shield + Verbatim Quote Filter + UPL Filter Active`
            : `⚙ Local Mode · Add <code>GEMINI_API_KEY</code> in <code>backend/.env</code> for full Google Gemini extraction`
        }
      </div>
      ${
        autoTrack && autoTrack.confidence > 0.2
          ? `<div style="font-size:11px;color:#7dd3fc;margin-bottom:6px">⚡ Detected Case Subject: <strong>${esc(autoTrack.label)}</strong></div>`
          : ''
      }
      <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:6px">
        <input class="field" id="wg-terms-input" style="flex:1;min-width:160px;margin:0" placeholder="Enter word group (e.g. leak, notice, repair)" />
        <select class="field" id="wg-mode-select" style="width:auto;margin:0;padding:4px 8px;font-size:11px">
          <option value="any">Any Term (OR)</option>
          <option value="all">Co-Occurring (AND)</option>
        </select>
        <button class="btn-brass" id="wg-run-btn" style="padding:5px 11px;font-size:11.5px">Count &amp; Cross-Ref</button>
      </div>
      ${
        clusters.length
          ? `<div style="margin-top:6px;display:flex;gap:5px;flex-wrap:wrap">
              ${clusters
                .map(
                  (cl) => `<button class="btn-ghost" style="padding:3px 8px;font-size:10.5px;border-color:rgba(167,139,250,0.4);color:#ddd6fe" data-wg-preset="${esc(cl.terms.join(','))}">
                    ${esc(cl.label)} · <strong>${cl.total_hits} hits</strong> (${cl.exhibit_spread} ex.)
                  </button>`,
                )
                .join('')}
            </div>`
          : ''
      }
      <div id="wg-results-box" style="margin-top:8px"></div>
      ${
        leads.length
          ? `<details style="margin-top:8px;padding:7px 8px;border-radius:7px;background:rgba(56,189,248,0.08);border:1px solid rgba(56,189,248,0.28);font-size:11px">
              <summary style="cursor:pointer;color:#7dd3fc;font-weight:700">📋 Verified Requests / Undertakings Extracted (${leads.length})</summary>
              ${leads.map((ld) => `<div style="margin-top:5px"><span class="tag info">${esc(ld.bates_number)}</span> <strong>${esc(ld.label)}</strong>: ${esc(ld.detail)}</div>`).join('')}
            </details>`
          : ''
      }
    </div>

    ${
      clashes.length
        ? `<div class="card" style="border-color:rgba(248,113,113,0.55);background:rgba(248,113,113,0.05)">
            <h4>⚠ Auto-Detected Factual Contrasts <span class="tag req">${clashes.length} Flagged</span></h4>
            <p style="font-size:11px;color:var(--muted)">Cross-checked your proof against opposing-side exhibits (PII masked).</p>
            ${clashes
              .map(
                (cl) => `<div class="ev-item" style="margin-top:6px;border-color:rgba(248,113,113,0.4)">
                  <div style="font-weight:700;font-size:12px;color:#fca5a5">${esc(cl.topic)}</div>
                  <div style="font-size:11px;margin-top:3px"><strong>Opposing:</strong> ${esc(cl.statement_a)}</div>
                  <div style="font-size:11px;margin-top:2px;color:#a7f3d0"><strong>Your Proof:</strong> ${esc(cl.statement_b)}</div>
                  <div style="font-size:10.5px;color:var(--muted);margin-top:3px">${esc(cl.reason)}</div>
                </div>`,
              )
              .join('')}
          </div>`
        : ''
    }
  `;
}

function renderRuleCardHtml(r: MatrixRuleMatch, unlockedIds: Set<string>): string {
  const isUnlocked = unlockedIds.has(r.unlock_template_id);
  return `
    <div class="ev-item" style="margin-top:7px">
      <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:6px">
        <div>
          <div style="font-weight:700;font-size:12.5px">${esc(r.title)}</div>
          <div class="mono" style="font-size:11px;color:var(--brass-bright);margin-top:1px">${esc(r.citation)}</div>
        </div>
        <span class="tag ${isUnlocked ? 'ok' : 'info'}">${isUnlocked ? '✓ Unlocked' : esc(r.arena.replace(/_/g, ' '))}</span>
      </div>
      <div style="font-size:11.5px;color:#dbe5f0;margin-top:5px;line-height:1.42">"${esc(r.verbatim_text)}"</div>
      <div style="font-size:10px;color:var(--muted);margin-top:4px;font-family:monospace">
        Source: ${esc(r.source_location)} · <a href="${esc(r.source_url)}" target="_blank" rel="noopener noreferrer" style="color:var(--brass-bright);text-decoration:underline;white-space:nowrap">Official .gov Source ↗</a>
      </div>
      ${
        r.guardrail_note
          ? `<div style="margin-top:5px;padding:5px 7px;border-radius:6px;background:rgba(240,184,73,0.1);border:1px solid rgba(240,184,73,0.32);font-size:11px;color:#f5c770">⚖️ ${esc(r.guardrail_note)}</div>`
          : ''
      }
      <div style="font-size:11px;color:#93c5fd;margin-top:5px"><strong>Structural Example:</strong> ${esc(r.example_structure)}</div>
      <div style="margin-top:7px;display:flex;gap:6px;flex-wrap:wrap;align-items:center">
        ${
          isUnlocked
            ? `<button class="btn-ghost" style="padding:3px 9px;font-size:11px" data-lock-tpl="${esc(r.unlock_template_id)}">✓ Unlocked in Clerk's Office (Remove)</button>`
            : `<button class="btn-brass" style="padding:4px 10px;font-size:11px" data-unlock-tpl="${esc(r.unlock_template_id)}" data-unlock-title="${esc(r.form_id)}" data-unlock-cite="${esc(r.citation)}" data-unlock-url="${esc(r.source_url)}">✓ I Read This Rule &amp; Example — Unlock in Clerk's Office</button>`
        }
      </div>
    </div>
  `;
}

/** Law Library (Role 4): Modular Texas Track Pack + State .gov SQLite Hybrid Search */
export function renderLawLibraryRulePackCard(caseData: CaseDetail): string {
  const ms = caseData.matrix_summary;
  const rules = ms?.matched_gov_rules || [];
  const unlockedIds = new Set((ms?.unlocked_templates || []).map((u) => u.template_id));
  const activeTp = ms?.active_track_pack || {
    id: 'tx_civil_consumer',
    label: 'TX Civil, Contract, Consumer & Property',
    short: 'Civil & Consumer',
  };
  const packs = ms?.available_track_packs || [
    { id: 'tx_civil_consumer', label: 'TX Civil, Contract, Consumer & Property', short: 'Civil & Consumer' },
    { id: 'tx_small_claims_jp', label: 'TX Justice Court Small Claims (Up to $20,000)', short: 'Small Claims (JP)' },
    { id: 'tx_debt_collection', label: 'TX Debt Claims & Sworn Account Defense', short: 'Debt & Accounts' },
    { id: 'tx_eviction_housing', label: 'TX Eviction & Landlord-Tenant', short: 'Eviction & Housing' },
  ];

  return `
    <div class="card" style="border-color:rgba(56,189,248,0.45)">
      <h4>📚 Texas Modular Track Pack &amp; .gov SQLite Rules <span class="tag ok">${esc(activeTp.short)}</span></h4>
      ${renderTxRuleChip(caseData, 'library_upl')}
      <p style="font-size:11.5px;color:var(--muted)">100% public-domain Texas <code>.gov</code> rules scoped to <strong>TX Core Civil + ${esc(activeTp.label)}</strong>. Switch Track Packs anytime or search in plain English — then unlock ONLY the templates you choose.</p>
      <div style="display:flex;gap:5px;flex-wrap:wrap;margin:6px 0 8px" id="rulepack-tp-chips">
        ${packs
          .map(
            (p) =>
              `<button type="button" class="chip ${p.id === activeTp.id ? 'active' : ''}" data-rp-pack="${esc(p.id)}" title="${esc(p.label)}">${esc(p.short)}</button>`,
          )
          .join('')}
      </div>
      <div style="display:flex;gap:6px;margin-top:6px">
        <input class="field" id="rulepack-q" style="flex:1;margin:0" placeholder="Search plain English (e.g. DTPA 60 day, conversion, fee waiver, answer deadline, business records)..." />
        <button class="btn-brass" id="rulepack-search-btn" style="padding:5px 11px;font-size:11.5px">Search .gov Pack</button>
      </div>
      <div id="rulepack-results" style="margin-top:6px">
        ${rules.map((r) => renderRuleCardHtml(r, unlockedIds)).join('')}
      </div>
    </div>
  `;
}

/** Clerk's Office: User-Unlocked Templates + Dual Paper / E-File Exit */
export function renderClerkCounterCard(caseData: CaseDetail): string {
  const ms = caseData.matrix_summary;
  const unlocked = ms?.unlocked_templates || [];
  const isEvictionPack = ms?.active_track_pack?.id === 'tx_eviction_housing';

  return `
    <div class="card" style="border-color:var(--border-brass)">
      <h4>🏛️ Filing Counter — Unlocked Templates &amp; Dual Delivery Exit</h4>
      ${renderTxRuleChip(caseData, 'clerk_filing')}
      <p style="font-size:11.5px;color:var(--muted)">Templates only appear here after you read the rule &amp; example in <strong>Law Library</strong> and unlock them.</p>
      ${
        unlocked.length
          ? unlocked
              .map(
                (u) => `<div class="ev-item" style="margin-top:6px;display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
                  <div>
                    <div style="font-weight:700;font-size:12px">${esc(u.title)}</div>
                    <div class="mono" style="font-size:10.5px;color:var(--muted)">${esc(u.rule_citation)}</div>
                  </div>
                  <div style="display:flex;gap:5px">
                    <button class="btn-brass" style="padding:4px 9px;font-size:11px" data-draft="${esc(u.template_id)}">Download Draft (.docx)</button>
                    <button class="btn-ghost" style="padding:4px 7px;font-size:10.5px" data-lock-tpl="${esc(u.template_id)}">✕</button>
                  </div>
                </div>`,
              )
              .join('')
          : `<div class="callout" style="margin-top:6px;font-size:11.5px">No templates unlocked yet — open <strong>Law Library</strong>, review the verbatim .gov rule &amp; example for your issue, and click <em>Unlock in Clerk's Office</em>.</div>`
      }
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:10px">
        <div style="padding:8px;border-radius:8px;background:rgba(52,211,153,0.08);border:1px solid rgba(52,211,153,0.35);font-size:11px">
          <strong style="color:#6ee7b7">📄 Exit A: Walk-In / Mail Paper</strong>
          <ul style="margin:4px 0 0 14px;padding:0;line-height:1.4">
            <li>Print <strong>3 identical copies</strong> (Judge, Opposing, You)</li>
            <li>Sign in blue ink &amp; ask Clerk for a <strong>File-Stamped Copy</strong></li>
            ${isEvictionPack ? `<li>Bring cashier's check if rent-registry deposit applies (TX <code>TRCP 510.9</code>)</li>` : '<li>Keep your file-stamped copy &amp; drop it on your Desk PC to seal</li>'}
          </ul>
        </div>
        <div style="padding:8px;border-radius:8px;background:rgba(56,189,248,0.08);border:1px solid rgba(56,189,248,0.35);font-size:11px">
          <strong style="color:#7dd3fc">💻 Exit B: eFileTexas Portal</strong>
          <ul style="margin:4px 0 0 14px;padding:0;line-height:1.4">
            <li>Portal: <strong>${esc(caseData.cartridge.efiling_portal)}</strong></li>
            <li>Run TRCP 21c Redaction check below to avoid preventable clerk rejections</li>
            <li>Upload Lead Filing, Exhibits &amp; Proposed Order as separate searchable PDFs</li>
          </ul>
        </div>
      </div>
    </div>
  `;
}

/** Courtroom Trial Packet (Role 5): Near-Duplicate Audit, Texas Exhibit Matrix .docx & 2-Sentence Foundation Bench Card */
export function renderBinderRole5AuditCard(caseData: CaseDetail): string {
  const ms = caseData.matrix_summary;
  const audit = ms?.binder_audit;
  if (!audit) return '';
  const dups = audit.near_duplicates || [];
  const fcards = audit.foundation_cards || [];
  const packetTitle = `${caseData.cartridge.short} Courtroom Exhibit Packet`;

  return `
    <div class="card" style="border-color:rgba(212,168,79,0.5)">
      <h4>📋 ${esc(packetTitle)} &amp; Duplicate Audit</h4>
      ${renderTxRuleChip(caseData, 'binder_packet')}
      <div style="display:flex;gap:6px;flex-wrap:wrap;margin:6px 0">
        <button class="btn-brass" style="padding:5px 10px;font-size:11.5px" data-draft="exhibit_list">⬇ Download Exhibit Matrix + Foundation Scripts (.docx)</button>
      </div>
      ${
        dups.length
          ? `<div class="callout warn" style="margin-top:6px;font-size:11.5px">
              <strong>⚠ ${dups.length} Near-Duplicate Exhibit Pair(s) Detected:</strong>
              ${dups.map((d) => `<div>${esc(d.bates_a)} (${esc(d.filename_a)}) ≈ ${esc(d.bates_b)} (${esc(d.filename_b)}) · ${Math.round(d.similarity * 100)}% match</div>`).join('')}
            </div>`
          : `<div style="font-size:11px;color:#6ee7b7;margin-top:4px">✓ Zero near-duplicate exhibits detected across your ${fcards.length} sealed file(s).</div>`
      }
      ${
        fcards.length
          ? `<details style="margin-top:7px">
              <summary style="cursor:pointer;font-size:11.5px;color:var(--brass-bright)">🎙 Counsel-Table 2-Sentence Foundation Bench Card (${fcards.length} Exhibits)</summary>
              <div style="margin-top:6px;display:flex;flex-direction:column;gap:5px">
                ${fcards
                  .map(
                    (f) => `<div style="padding:6px 8px;border-radius:6px;background:rgba(0,0,0,0.28);font-size:11px">
                      <div><strong>${esc(f.trial_exhibit_label)}</strong> (${esc(f.bates_number)} · ${fmtPages(f.page_count)} · ${esc(f.foundation_basis)})</div>
                      <div style="color:#dff7ea;font-style:italic;margin-top:2px">${esc(f.script)}</div>
                    </div>`,
                  )
                  .join('')}
              </div>
            </details>`
          : ''
      }
    </div>
  `;
}

/** Attach all Matrix Engine interactive event listeners inside the open room drawer */
export function wireMatrixPanelEvents(
  container: HTMLElement,
  caseData: CaseDetail,
  onCaseUpdated: (next: CaseDetail, toastMsg?: string) => void,
): void {
  const cid = caseData.id;

  // 1-Click Apply Extracted Caption & Auto-Load State .gov SQLite Pack
  container.querySelectorAll<HTMLElement>('[data-action="apply-caption-hint"]').forEach((btn) => {
    btn.onclick = async () => {
      const next = await applyExtractedCaption(cid);
      onCaseUpdated(next, 'Applied verified Case Caption, Service Date, and Jurisdiction Pack.');
    };
  });

  // Vault: 1-click source_origin toggle (my_proof | opposing_side | court_clerk)
  container.querySelectorAll<HTMLSelectElement>('[data-ev-origin]').forEach((sel) => {
    sel.onchange = async () => {
      const evId = sel.dataset.evOrigin!;
      const next = await updateEvidenceMetadata(cid, evId, {
        source_origin: sel.value as 'my_proof' | 'opposing_side' | 'court_clerk',
      });
      onCaseUpdated(next, `Updated exhibit origin to ${sel.value.replace(/_/g, ' ')}.`);
    };
  });

  // Timeline / Ledger: 1-click Confirm / Dismiss auto-extracted facts
  container.querySelectorAll<HTMLElement>('[data-fact-confirm]').forEach((btn) => {
    btn.onclick = async () => {
      const next = await confirmExtractedFact(cid, btn.dataset.factConfirm!);
      onCaseUpdated(next, 'Confirmed extracted fact directly into your case matrix.');
    };
  });
  container.querySelectorAll<HTMLElement>('[data-fact-dismiss]').forEach((btn) => {
    btn.onclick = async () => {
      const next = await dismissExtractedFact(cid, btn.dataset.factDismiss!);
      onCaseUpdated(next, 'Dismissed proposed fact.');
    };
  });

  // Discovery: M11 Word-Group & Whole-Case Count FTS5 Query
  const runWg = async (rawTerms: string) => {
    const terms = rawTerms
      .split(/[,\s]+/)
      .map((t) => t.trim())
      .filter(Boolean);
    const out = container.querySelector<HTMLElement>('#wg-results-box');
    const modeSel = container.querySelector<HTMLSelectElement>('#wg-mode-select');
    if (!terms.length || !out) return;
    out.innerHTML = '<div class="mono" style="font-size:11px;color:var(--muted)">Querying SQLite FTS5 whole-case index...</div>';
    const res = await queryWordGroups(cid, terms, (modeSel?.value as 'any' | 'all') || 'any');
    const perTermStr = Object.entries(res.per_term_counts)
      .map(([k, v]) => `<code>${esc(k)}</code>: <strong>${v}</strong>`)
      .join(' · ');
    out.innerHTML = `
      <div style="padding:8px;border-radius:7px;background:rgba(167,139,250,0.09);border:1px solid rgba(167,139,250,0.35);font-size:11.5px">
        <div><strong>Whole-Case Result:</strong> <span style="color:#ddd6fe;font-weight:800">${res.total_hits} total hit(s)</span> across <strong>${res.exhibit_spread} exhibit(s)</strong></div>
        <div style="font-size:11px;color:var(--muted);margin-top:3px">${perTermStr}</div>
        ${res.matches
          .map(
            (m) => `<div class="ev-item" style="margin-top:5px;padding:6px">
              <div><strong>${esc(m.bates_number)}</strong> <span class="tag ${m.source_origin === 'opposing_side' ? 'req' : 'ok'}">${esc(m.source_origin)}</span> · <strong>${m.total_hits} hits</strong> (pp. ${m.pages.join(', ')})</div>
              <div style="font-size:10.5px;color:#cbd5e1;margin-top:2px">"${esc(m.snippet)}"</div>
            </div>`,
          )
          .join('')}
        ${
          res.matched_gov_rules.length
            ? `<div style="margin-top:6px;padding-top:6px;border-top:1px solid rgba(255,255,255,0.1);font-size:11px">
                <strong>Matched .gov Rules:</strong> ${res.matched_gov_rules.map((r) => `<a href="${esc(r.source_url)}" target="_blank" rel="noopener" style="color:var(--brass-bright);margin-right:8px">${esc(r.citation)} ↗</a>`).join('')}
              </div>`
            : ''
        }
      </div>
    `;
  };

  const wgBtn = container.querySelector<HTMLElement>('#wg-run-btn');
  const wgIn = container.querySelector<HTMLInputElement>('#wg-terms-input');
  if (wgBtn && wgIn) {
    wgBtn.onclick = () => void runWg(wgIn.value);
    wgIn.onkeydown = (e) => {
      if (e.key === 'Enter') void runWg(wgIn.value);
    };
  }
  container.querySelectorAll<HTMLElement>('[data-wg-preset]').forEach((btn) => {
    btn.onclick = () => {
      const preset = btn.dataset.wgPreset || '';
      if (wgIn) wgIn.value = preset;
      void runWg(preset);
    };
  });

  // Law Library: State .gov SQLite Rule Pack Hybrid Search + Unlock/Lock
  const bindUnlockButtons = (scope: HTMLElement) => {
    scope.querySelectorAll<HTMLElement>('[data-unlock-tpl]').forEach((btn) => {
      btn.onclick = async () => {
        const next = await unlockTemplateInClerk(cid, {
          template_id: btn.dataset.unlockTpl!,
          title: btn.dataset.unlockTitle || '',
          rule_citation: btn.dataset.unlockCite || '',
          source_url: btn.dataset.unlockUrl || '',
        });
        onCaseUpdated(next, `Unlocked "${btn.dataset.unlockTitle}" in Clerk's Office.`);
      };
    });
    scope.querySelectorAll<HTMLElement>('[data-lock-tpl]').forEach((btn) => {
      btn.onclick = async () => {
        const next = await lockTemplateInClerk(cid, btn.dataset.lockTpl!);
        onCaseUpdated(next, "Removed template from Clerk's Office counter.");
      };
    });
  };
  bindUnlockButtons(container);

  const rpBtn = container.querySelector<HTMLElement>('#rulepack-search-btn');
  const rpIn = container.querySelector<HTMLInputElement>('#rulepack-q');
  const rpOut = container.querySelector<HTMLElement>('#rulepack-results');
  if (rpBtn && rpIn && rpOut) {
    const unlockedIds = new Set((caseData.matrix_summary?.unlocked_templates || []).map((u) => u.template_id));
    let selectedPack = caseData.matrix_summary?.active_track_pack?.id || 'tx_civil_consumer';
    const doSearch = async () => {
      rpOut.innerHTML = '<div class="mono" style="font-size:11px;color:var(--muted)">Searching Texas .gov SQLite Track Pack...</div>';
      const res = await searchStateRulePack(cid, rpIn.value, selectedPack);
      rpOut.innerHTML = res.rules.map((r) => renderRuleCardHtml(r, unlockedIds)).join('') || '<p style="font-size:11.5px;color:var(--muted)">No matching rules found in this Track Pack.</p>';
      bindUnlockButtons(rpOut);
    };
    rpBtn.onclick = () => void doSearch();
    rpIn.onkeydown = (e) => {
      if (e.key === 'Enter') void doSearch();
    };
    container.querySelectorAll<HTMLElement>('[data-rp-pack]').forEach((chip) => {
      chip.onclick = () => {
        selectedPack = chip.dataset.rpPack || 'tx_civil_consumer';
        container.querySelectorAll<HTMLElement>('[data-rp-pack]').forEach((c) => {
          c.classList.toggle('active', c.dataset.rpPack === selectedPack);
        });
        void doSearch();
      };
    });
  }

  // Ensure AO 187 exhibit_list draft button inside new panels also works if clicked directly
  container.querySelectorAll<HTMLElement>('[data-draft]').forEach((btn) => {
    if (!btn.onclick) {
      btn.onclick = () => {
        void downloadDraftDocx(cid, btn.dataset.draft as any, caseData.language === 'es');
      };
    }
  });
}
