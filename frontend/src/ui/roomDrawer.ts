/** Room Drawer renderer for all 6 outer courthouse archways + Center Binder Podium. */
import type { CaseDetail, LanguageCode, RoomId } from '../api/client';

function esc(str: string): string {
  return String(str || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function statusTagClass(status: string): string {
  if (status === 'REQUIRED') return 'req';
  if (status === 'ONLY OPTION') return 'only';
  if (status === 'AVAILABLE') return 'ok';
  if (status === 'BLOCKED') return 'blocked';
  return 'info';
}

export type VaultViewMode = 'cards' | 'matrix';
export type VaultFilter = 'all' | 'no_date' | 'unlinked' | 'media' | 'hash_issue';

function buildExhibitUsageMap(caseData: CaseDetail): Map<string, string[]> {
  const map = new Map<string, string[]>();
  const add = (bates: string | undefined | null, tag: string) => {
    const key = (bates || '').trim().toUpperCase();
    if (!key) return;
    const arr = map.get(key) || [];
    if (!arr.includes(tag)) arr.push(tag);
    map.set(key, arr);
  };
  for (const t of caseData.timeline_events) add(t.linked_bates, 'Timeline');
  for (const cl of caseData.claim_elements) add(cl.linked_bates, 'Claim-Proof');
  for (const w of caseData.witnesses) add(w.linked_bates, 'Witness');
  for (const cf of caseData.conflicts) {
    if (cf.status === 'accepted') add(cf.linked_bates, 'Conflict');
  }
  for (const sp of caseData.service_proofs) add(sp.linked_bates, 'Service');
  for (const ob of caseData.objection_logs) add(ob.linked_bates, 'Objection');
  for (const le of caseData.ledger_entries) add(le.linked_bates, 'Ledger');
  for (const ev of caseData.evidence_items) {
    if (ev.linked_transcript_bates) {
      add(ev.bates_number, `Transcript:${ev.linked_transcript_bates}`);
      add(ev.linked_transcript_bates, `For:${ev.bates_number}`);
    }
  }
  return map;
}

function filterExhibits(
  caseData: CaseDetail,
  usageMap: Map<string, string[]>,
  filter: VaultFilter,
) {
  return caseData.evidence_items.filter((e) => {
    if (filter === 'no_date') return !(e.event_date || '').trim();
    if (filter === 'unlinked') return (usageMap.get(e.bates_number.toUpperCase()) || []).length === 0;
    if (filter === 'media') {
      return e.mime_type.startsWith('audio/') || e.mime_type.startsWith('video/') || e.mime_type.startsWith('image/');
    }
    if (filter === 'hash_issue') return !e.hash_verified;
    return true;
  });
}

export function renderExhibitMatrixHtml(
  caseData: CaseDetail,
  lang: LanguageCode,
  filter: VaultFilter = 'all',
  wide = false,
): string {
  const es = lang === 'es';
  const usageMap = buildExhibitUsageMap(caseData);
  const rows = filterExhibits(caseData, usageMap, filter);
  if (!caseData.evidence_items.length) {
    return `<div class="card"><p style="color:var(--muted)">${es ? '0 archivos sellados aún. Suelta PDFs, fotos, correos (.eml), videos o un .zip para llenar tu Matriz de Pruebas.' : '0 files sealed yet. Drop PDFs, photos, emails (.eml), videos, or a .zip bundle to populate your Exhibit Matrix.'}</p></div>`;
  }
  if (!rows.length) {
    return `<div class="card"><p style="color:var(--muted)">${es ? 'Ningún archivo coincide con este filtro.' : 'No exhibits match this filter.'}</p></div>`;
  }

  const statusShort = (s: string) => {
    if (s === 'executed') return 'Signed';
    if (s === 'certified_copy') return 'Certified';
    if (s === 'draft') return 'Draft';
    return 'Unclassified';
  };

  return `
    <div style="overflow-x:auto;border:1px solid var(--border);border-radius:10px;background:rgba(10,16,24,0.72)">
      <table style="width:100%;border-collapse:collapse;font-size:${wide ? '12px' : '11.5px'};text-align:left">
        <thead>
          <tr style="border-bottom:1px solid var(--border-brass);background:rgba(212,168,79,0.10);color:var(--brass-bright);font-size:10.5px;text-transform:uppercase;letter-spacing:0.5px">
            <th style="padding:7px 8px;white-space:nowrap">Tag</th>
            <th style="padding:7px 8px">${es ? 'Archivo y Pestaña' : 'File &amp; Tab'}</th>
            <th style="padding:7px 8px;white-space:nowrap">${es ? 'Fecha' : 'Date'}</th>
            ${wide ? `<th style="padding:7px 8px;white-space:nowrap">${es ? 'Estado' : 'Status'}</th>` : ''}
            <th style="padding:7px 8px">${es ? 'Usado En' : 'Used In'}</th>
            <th style="padding:7px 8px;white-space:nowrap">Hash</th>
          </tr>
        </thead>
        <tbody>
          ${rows
            .map((e) => {
              const uses = usageMap.get(e.bates_number.toUpperCase()) || [];
              const usesHtml = uses.length
                ? uses.map((u) => `<span class="tag info" style="margin:1px 3px 1px 0;font-size:10px">${esc(u)}</span>`).join('')
                : `<span style="color:var(--muted);font-size:10.5px">${es ? 'Sin vincular' : 'Unlinked'}</span>`;
              const dt = (e.event_date || '').trim();
              return `
                <tr style="border-bottom:1px solid rgba(255,255,255,0.06);${e.hash_verified ? '' : 'background:rgba(248,81,73,0.09)'}">
                  <td style="padding:7px 8px;white-space:nowrap;vertical-align:top">
                    <span class="tag ok">${esc(e.bates_number)}</span>
                  </td>
                  <td style="padding:7px 8px;vertical-align:top;max-width:${wide ? '300px' : '170px'}">
                    <div style="font-weight:700;overflow-wrap:anywhere">${esc(e.filename)}</div>
                    <div style="font-size:10.5px;color:var(--muted);margin-top:2px">
                      ${esc(e.binder_tab)} · ${(e.size_bytes / 1024).toFixed(1)} KB
                      <button class="btn-ghost" style="padding:1px 6px;font-size:10px;margin-left:4px" data-view-original="${esc(e.id)}" title="${es ? 'Ver original' : 'View untouched original'}">👁</button>
                    </div>
                  </td>
                  <td style="padding:7px 8px;white-space:nowrap;vertical-align:top" class="mono">
                    ${dt ? esc(dt) : `<span style="color:#f0b849">${es ? 'Sin fecha' : 'Missing'}</span>`}
                  </td>
                  ${
                    wide
                      ? `<td style="padding:7px 8px;white-space:nowrap;vertical-align:top">${esc(statusShort(e.doc_status))}</td>`
                      : ''
                  }
                  <td style="padding:7px 8px;vertical-align:top">${usesHtml}</td>
                  <td style="padding:7px 8px;white-space:nowrap;vertical-align:top">
                    ${e.hash_verified ? '<span style="color:#7ee787;font-weight:700">✓ OK</span>' : '<span style="color:#ff8c82;font-weight:700">⚠ FAIL</span>'}
                  </td>
                </tr>
              `;
            })
            .join('')}
        </tbody>
      </table>
    </div>
  `;
}

export function renderRoomHtml(
  caseData: CaseDetail,
  roomId: RoomId,
  tab: 'tool' | 'edu',
  lang: LanguageCode,
  vaultOpts: { viewMode: VaultViewMode; filter: VaultFilter } = { viewMode: 'cards', filter: 'all' },
): string {
  const c = caseData.cartridge;
  const proc = caseData.proceeding_profile;
  const rules = c.rules || {};
  const es = lang === 'es';
  const truth = caseData.truth;
  const counts = truth.counts;
  const r = truth.readiness;
  const juryDl = truth.deadlines.find((d) => d.id === 'jury_demand');
  const usesDefendantServedClock =
    c.id !== 'us_univ' &&
    (proc.id === 'civil_defense' || (proc.id === 'business_litigation' && caseData.party_role !== 'plaintiff'));
  const safetyHtml = proc?.safety_banner
    ? `<div class="callout warn"><strong>${esc(proc.short)} Guardrail:</strong> ${esc(proc.safety_banner)}</div>`
    : '';
  const captionStrip = `
    <div class="caption-strip">
      <strong>${esc(caseData.case_number)}</strong> · ${esc(caseData.plaintiff_name)} (${esc(proc.party_a_label)}) v. ${esc(caseData.defendant_name)} (${esc(proc.party_b_label)})<br>
      <span style="color:var(--muted)">Court: ${esc(caseData.court_name)} · Judge: ${esc(caseData.judge_name)}</span>
    </div>
  `;

  const ruleText = (key: string) => {
    const item = rules[key];
    return item ? `<strong>${esc(item.citation)}</strong> — ${esc(item.text)}` : '[NOT SOURCED]';
  };
  const isCrim = proc.id === 'criminal_defense';
  const isAdmin = proc.id === 'administrative';
  const trackDiscoveryRuleHtml = (): string => {
    if (isCrim) {
      if (c.id === 'tx_trcp') return '<strong>Tex. Code Crim. Proc. Art. 39.14 (Michael Morton Act) &amp; Brady v. Maryland</strong> — Prosecutors must disclose police reports, recordings, witness statements, and exculpatory evidence.';
      if (c.id === 'fed_frcp') return '<strong>Fed. R. Crim. P. 16 &amp; Brady v. Maryland</strong> — Federal prosecutors must disclose required defense records and any exculpatory evidence.';
      if (c.id === 'ca_ccp') return '<strong>Cal. Penal Code § 1054.1 &amp; Brady v. Maryland</strong> — Prosecutors must disclose reports, witness statements, and exculpatory evidence.';
      return '<strong>Brady v. Maryland (U.S. Const.)</strong> — [NOT SOURCED FOR THIS STATE] Verify your state criminal discovery statute.';
    }
    if (isAdmin) {
      return '<strong>[NOT SOURCED FOR AGENCY]</strong> — Request the complete official Administrative Record in writing under your agency’s rules.';
    }
    return ruleText('discovery');
  };
  const trackAppealRuleHtml = (): string => {
    if (isCrim) {
      if (c.id === 'tx_trcp') return '<strong>Tex. R. App. P. 26.2</strong> — Criminal Notice of Appeal deadline (typically 30 days after sentence imposed or suspended in open court; verify with clerk/counsel).';
      if (c.id === 'fed_frcp') return '<strong>Fed. R. App. P. 4(b)(1)(A)</strong> — Federal criminal Notice of Appeal deadline (strictly 14 days from entry of judgment; verify with counsel immediately).';
      if (c.id === 'ca_ccp') return '<strong>Cal. R. Ct. 8.308 / 8.853</strong> — California criminal Notice of Appeal deadline (60 days felony / 30 days misdemeanor; verify exact tier immediately).';
      return '<strong>[NOT SOURCED]</strong> — Criminal appeal deadlines are strictly jurisdictional; check your sentencing order immediately.';
    }
    if (isAdmin) {
      return '<strong>[NOT SOURCED FOR AGENCY]</strong> — Administrative review / appeal deadlines vary strictly by agency (SSA, VA, EEOC, state board). Check the exact deadline printed on your Agency Decision Notice.';
    }
    return ruleText('appeal_deadline');
  };
  const trackFeeRuleHtml = (): string => {
    if (isCrim) {
      if (c.id === 'tx_trcp') return '<strong>Tex. Code Crim. Proc. Art. 26.04</strong> — Indigent defendants may request court-appointed defense counsel and waiver of court costs.';
      if (c.id === 'fed_frcp') return '<strong>18 U.S.C. § 3006A (Criminal Justice Act)</strong> — Financially eligible federal defendants may request CJA appointed counsel.';
      if (c.id === 'ca_ccp') return '<strong>Cal. Penal Code § 987 / Gov. Code § 68632</strong> — Indigent defendants may request a Public Defender or court-appointed counsel.';
      return '<strong>U.S. Const. Amend. VI (Gideon v. Wainwright)</strong> — Request a Public Defender or court-appointed counsel if you cannot afford an attorney.';
    }
    return ruleText('fee_waiver');
  };
  const exhibitOptionsHtml = (selected = '') =>
    `<option value="">Unlinked</option>` +
    caseData.evidence_items
      .map(
        (ev) =>
          `<option value="${esc(ev.bates_number)}" ${ev.bates_number === selected ? 'selected' : ''}>${esc(ev.bates_number)} · ${esc(ev.filename.slice(0, 38))}</option>`,
      )
      .join('');

  if (roomId === 'podium_discovery') {
    const discProposed = caseData.discovery_items.filter((d) => d.status === 'proposed');
    const discAccepted = caseData.discovery_items.filter((d) => d.status === 'accepted' || d.status === 'received');
    const cfProposed = caseData.conflicts.filter((cf) => cf.status === 'proposed');
    const cfAccepted = caseData.conflicts.filter((cf) => cf.status === 'accepted');
    const hasAnyReal =
      discProposed.length + discAccepted.length + cfProposed.length + cfAccepted.length > 0;

    if (tab === 'edu') {
      return `
        ${captionStrip}
        <div class="callout">${es
          ? '<strong>Cómo Funciona Este Podio (Palabras Simples):</strong> Piensa en esto como un marcador inteligente. Solo muestra tarjetas sacadas de los archivos que tú subiste — nunca inventa datos ni da asesoría legal.'
          : '<strong>How This Podium Works (Plain English):</strong> Think of this like a smart highlighter. It ONLY pulls leads from files you actually uploaded — never guesses facts and never gives legal advice.'}</div>
        <div class="card">
          <h4>${es ? 'Regla de Descubrimiento' : 'Governing Discovery Rule'} (${esc(c.short)})</h4>
          <p>${trackDiscoveryRuleHtml()}</p>
        </div>
        <div class="card">
          <h4>${es ? 'Qué Hace Aceptar vs. Rechazar' : 'What Accept vs. Reject Does (Zero Typing)'}</h4>
          <p>${es
            ? '<strong>✓ Aceptar</strong> guarda el elemento verificado en tu expediente oficial y Carpeta de Juicio.<br><strong>✕ Rechazar</strong> lo descarta limpiamente para que nunca aparezca en tus borradores.'
            : '<strong>✓ Accept</strong> saves a real file-backed item into your official case record and Trial Binder.<br><strong>✕ Reject</strong> clears out noise so it never shows up in your Binder or court drafts.'}</p>
        </div>
      `;
    }

    const discGateBanner = caseData.judgment_entered
      ? `<div class="callout warn"><strong>CLOSED · POST-JUDGMENT:</strong> Final judgment has been entered. Pre-trial discovery is closed — proceed to <strong>Appeals</strong> for post-judgment review.</div>`
      : !caseData.discovery_open
        ? `<div class="callout warn"><strong>🔒 Discovery Prerequisite Gate (${esc(proc.short)}):</strong> Formal discovery is gated until opening filing/conference prerequisites are met (${esc(proc.milestone_primary_label || proc.primary_action_title)}). You can still organize read-only proposals below, then unlock when eligible.<div style="margin-top:8px"><button class="btn-ghost" data-toggle-flag="discovery_open">✓ Mark ${esc(proc.milestone_discovery_label || 'Discovery Window Open')}</button></div></div>`
        : '';

    return `
      ${captionStrip}
      ${safetyHtml}
      ${discGateBanner}
      ${
        !hasAnyReal
          ? `
            <div class="callout"><strong>${es ? 'Ayuda — Cómo Funciona Este Podio' : 'Helper — How This Shared Podium Works'} (${esc(c.short)}):</strong><br>
              • <strong>${es ? 'Regla Aplicable:' : 'Governing Rule:'}</strong> ${trackDiscoveryRuleHtml()}<br>
              • <strong>When Cards Appear:</strong> Drop real files into <strong>My Case Vault</strong>. If an uploaded file explicitly mentions another record, or two uploaded files contain a concrete discrepancy, a read-only card appears below with the exact source quote.<br>
              • <strong>Your Control:</strong> Tap <strong>✓ Accept</strong> to include it in your Case Record &amp; Trial Binder, or <strong>✕ Reject</strong> to discard it. Zero fictitious data is ever added.
            </div>
          `
          : ''
      }
      <div class="card" style="border-color:var(--border-brass)">
        <h4>Discovery Matrix (Read-Only) <span class="tag ${discProposed.length ? 'req' : 'ok'}">${discProposed.length} Pending · ${discAccepted.length} Accepted</span></h4>
        ${
          discProposed.length
            ? discProposed
                .map(
                  (d) => `
                  <div class="ev-item" style="border-color:var(--border-brass)">
                    <div style="font-weight:700;font-size:12.5px"><span class="tag req" style="margin-right:5px">PROPOSED</span>${esc(d.item_title)}</div>
                    <div style="font-size:11px;color:var(--muted);margin-top:2px">${esc(d.category)} · Source: ${esc(d.source_bates || 'Vault')}</div>
                    <div style="font-size:12px;color:#dbe7f4;margin-top:4px">${esc(d.reason_text)}</div>
                    <div style="display:flex;gap:8px;margin-top:8px">
                      <button class="btn-brass" style="padding:4px 10px;font-size:11.5px" data-decide-discovery="${esc(d.id)}" data-decision="accept">✓ Accept</button>
                      <button class="btn-ghost" style="padding:4px 10px;font-size:11.5px" data-decide-discovery="${esc(d.id)}" data-decision="reject">✕ Reject</button>
                    </div>
                  </div>
                `,
                )
                .join('')
            : ''
        }
        ${
          discAccepted.length
            ? discAccepted
                .map((d) => {
                  const has30dClock = c.id !== 'us_univ' && proc.id !== 'criminal_defense' && proc.id !== 'administrative';
                  return `
                  <div class="ev-item">
                    <div style="display:flex;justify-content:space-between;align-items:center;gap:6px">
                      <div style="font-weight:700;font-size:12.5px;min-width:0;overflow-wrap:anywhere"><span class="tag ${d.status === 'received' ? 'info' : 'ok'}" style="margin-right:5px">${esc(d.status.toUpperCase())}</span>${esc(d.item_title)}</div>
                      <button class="btn-ghost" style="padding:2px 8px;font-size:11px;white-space:nowrap;flex-shrink:0" data-receive-discovery="${esc(d.id)}">${d.status === 'received' ? 'Reopen' : '✓ Mark Received'}</button>
                    </div>
                    <div style="font-size:11px;color:var(--muted)">${esc(d.category)} · Source: ${esc(d.source_bates || 'Vault')}</div>
                    ${
                      d.served_date_iso
                        ? `<div class="mono" style="font-size:11px;color:${d.status === 'received' ? '#7ee787' : 'var(--brass-bright)'};margin-top:4px">Served ${esc(d.served_date_iso)} · ${d.status === 'received' ? 'RECEIVED / SATISFIED' : `Response Due: ${esc(d.response_due_iso || '[NOT SOURCED]')}`}</div>`
                        : ''
                    }
                    <div style="display:flex;gap:6px;align-items:center;margin-top:6px;flex-wrap:wrap">
                      <input class="field" type="date" id="disc-served-${esc(d.id)}" style="margin:0;flex:1;min-width:130px;padding:3px 6px;font-size:11px" value="${esc(d.served_date_iso || '')}" />
                      <button class="btn-ghost" style="padding:3px 8px;font-size:11px;white-space:nowrap" data-serve-discovery="${esc(d.id)}">${has30dClock ? 'Set Date Served (30d Clock)' : 'Record Date Served'}</button>
                    </div>
                  </div>
                `;
                })
                .join('')
            : discProposed.length
              ? ''
              : '<p style="color:var(--muted)">0 accepted discovery items yet.</p>'
        }
      </div>
      <div class="card">
        <h4>Conflict Matrix (Read-Only) <span class="tag ${cfProposed.length ? 'req' : 'info'}">${cfProposed.length} Pending · ${esc(counts.conflicts_summary_line)}</span></h4>
        ${
          cfProposed.length
            ? cfProposed
                .map(
                  (cf) => `
                  <div class="ev-item" style="border-color:var(--border-brass)">
                    <div style="font-weight:700;font-size:12.5px"><span class="tag req" style="margin-right:5px">PROPOSED</span>${esc(cf.category)} (${esc(cf.linked_bates || 'Vault')})</div>
                    <div style="font-size:12px;color:#dbe7f4;margin-top:4px"><strong>Claim:</strong> ${esc(cf.opposing_claim)}<br><strong>Rebuttal:</strong> ${esc(cf.evidence_rebuttal)}</div>
                    <div style="font-size:11.5px;color:var(--muted);margin-top:4px">${esc(cf.reason_text)}</div>
                    <div style="display:flex;gap:8px;margin-top:8px">
                      <button class="btn-brass" style="padding:4px 10px;font-size:11.5px" data-decide-conflict="${esc(cf.id)}" data-decision="accept">✓ Accept</button>
                      <button class="btn-ghost" style="padding:4px 10px;font-size:11.5px" data-decide-conflict="${esc(cf.id)}" data-decision="reject">✕ Reject</button>
                    </div>
                  </div>
                `,
                )
                .join('')
            : ''
        }
        ${
          cfAccepted.length
            ? cfAccepted
                .map(
                  (cf) => `
                  <div class="ev-item">
                    <div style="font-weight:700;font-size:12.5px"><span class="tag ok" style="margin-right:5px">VERIFIED</span>${esc(cf.category)} (${esc(cf.linked_bates || 'Unlinked')})</div>
                    <div style="font-size:12px;color:#c7d2df;margin-top:3px"><strong>Opposing:</strong> "${esc(cf.opposing_claim)}"<br><strong>Rebuttal:</strong> ${esc(cf.evidence_rebuttal)}</div>
                  </div>
                `,
                )
                .join('')
            : cfProposed.length
              ? ''
              : '<p style="color:var(--muted)">0 accepted conflicts yet.</p>'
        }
      </div>
    `;
  }

  if (roomId === 'podium_timeline') {
    if (tab === 'edu') {
      return `
        ${captionStrip}
        <div class="callout">${es
          ? '<strong>Línea de Tiempo y Hechos:</strong> Los jueces entienden un caso mucho más rápido cuando ven las fechas en orden. Al confirmar la fecha de cualquier archivo subido, aparece aquí automáticamente con su etiqueta de anexo.'
          : '<strong>Timeline &amp; Facts (Plain English):</strong> Judges are busy and read stories in calendar order first. Whenever you drop a dated paper and tap Confirm, it lines up here automatically with its Exhibit Tag.'}</div>
      `;
    }
    return `
      ${captionStrip}
      <div class="card">
        <h4>Plotted Chronology (Read-Only) <span class="tag info">${counts.timeline_events} Events</span></h4>
        ${
          caseData.timeline_events.length
            ? caseData.timeline_events
                .map(
                  (t) => `
                  <div class="ev-item">
                    <div class="mono" style="color:var(--brass-bright)">${esc(t.event_date)} · ${esc(t.linked_bates || 'Note')}</div>
                    <div style="font-weight:700;font-size:12.5px;margin-top:2px">${esc(t.title)}</div>
                    <div style="font-size:12px;color:#c7d2df;margin-top:2px">${esc(t.description)}</div>
                  </div>
                `,
                )
                .join('')
            : '<p style="color:var(--muted)">0 timeline events yet. Drop any dated PDF or receipt into <strong>My Case Vault</strong> and tap Confirm on the Auto-Read card.</p>'
        }
      </div>
    `;
  }

  if (roomId === 'podium_deadlines') {
    if (tab === 'edu') {
      return `
        ${captionStrip}
        <div class="callout">${es
          ? '<strong>Reloj de Plazos (En Fácil):</strong> Calcula cada fecha límite desde las fechas oficiales que tú confirmas y ajusta fines de semana o días festivos del tribunal — todo en sincronía con Secretaría y La Carpeta.'
          : '<strong>Deadlines &amp; Clocks (Plain English):</strong> Think of this like a smart courtroom alarm clock. Every countdown comes from official dates YOU confirm, rolls weekends/holidays automatically, and stays in sync across every room.'}</div>
      `;
    }
    return `
      ${captionStrip}
      ${safetyHtml}
      <div class="card" style="border-color:var(--border-brass)">
        <h4>${es ? 'Reloj Oficial de Plazos' : 'Canonical Calendar Clock'} (${esc(c.short)}${usesDefendantServedClock ? ` · ${es ? 'Notificado' : 'Served'} ${esc(truth.served_date_display)}` : ''})</h4>
        ${
          usesDefendantServedClock
            ? `<div style="display:flex;gap:6px;align-items:center;margin:6px 0 10px;padding-bottom:8px;border-bottom:1px solid var(--border);flex-wrap:wrap">
                <span style="font-size:11px;color:var(--muted);font-weight:600">${es ? 'Fecha de Notificación:' : 'Date Served:'}</span>
                <input class="field" type="date" id="dl-served-date" style="margin:0;flex:1;min-width:130px;padding:3px 6px;font-size:11.5px" value="${esc(truth.served_date_iso || '')}" />
                <button class="btn-ghost" style="padding:3px 8px;font-size:11px;white-space:nowrap" data-action="save-dl-served">${es ? 'Guardar' : 'Update'}</button>
                ${truth.served_date_iso ? `<button class="btn-ghost" style="padding:3px 8px;font-size:11px;white-space:nowrap" data-action="clear-dl-served">${es ? 'Limpiar' : 'Clear'}</button>` : ''}
              </div>`
            : `<p style="font-size:11.5px;color:var(--muted);margin-bottom:8px">${es ? 'Para este tipo de caso, agrega las fechas impresas en tu orden o carta oficial abajo en Plazos de Documentos.' : 'For this case track, add exact due dates printed on your Court Order, Agency Notice, or Right-to-Sue letter below.'}</p>`
        }
        ${truth.deadlines
          .map((d) => {
            const isCustom = d.id.startsWith('custom:');
            const isDisc = d.id.startsWith('discovery:');
            const rawId = isCustom ? d.id.slice('custom:'.length) : isDisc ? d.id.slice('discovery:'.length) : '';
            return `<div style="margin-bottom:8px;padding-bottom:6px;border-bottom:1px solid rgba(255,255,255,0.06)">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:6px">
                <strong style="min-width:0;overflow-wrap:anywhere">• ${esc(d.title)}</strong>
                ${
                  isCustom
                    ? `<span style="display:flex;gap:4px;flex-shrink:0">
                        <button class="btn-ghost" style="padding:1px 6px;font-size:10.5px;white-space:nowrap" data-toggle-deadline="${esc(rawId)}">${d.completed ? 'Reopen' : '✓ Done'}</button>
                        <button class="btn-ghost" style="padding:1px 6px;font-size:10.5px" data-delete-deadline="${esc(rawId)}">&times;</button>
                      </span>`
                    : isDisc
                      ? `<button class="btn-ghost" style="padding:1px 7px;font-size:10.5px;white-space:nowrap;flex-shrink:0" data-receive-discovery="${esc(rawId)}">${d.completed ? 'Reopen' : '✓ Received'}</button>`
                      : ''
                }
              </div>
              <span class="mono" style="color:${d.completed ? '#7ee787' : d.is_overdue ? '#ff8c82' : 'var(--brass-bright)'}">${esc(d.display_label)}</span><br>
              <span style="font-size:11px;color:var(--muted)">${esc(d.rule_citation)} · ${esc(d.basis_label)}</span>
            </div>`;
          })
          .join('')}
        <div style="margin-top:10px">
          <button class="btn-brass" data-action="download-ics">📅 Export Calendar Alerts (.ics)</button>
          <div style="font-size:11px;color:var(--muted);margin-top:5px">7d / 3d / 1d reminders for Apple, Google &amp; Outlook</div>
        </div>
      </div>
      <div class="card">
        <h4>Add Document-Sourced Deadline <span class="tag info">[SOURCE: EX-###]</span></h4>
        <p style="font-size:11.5px;color:var(--muted)">Log an exact deadline printed on an uploaded Court Scheduling Order, Criminal Arraignment Notice, or Agency Determination.</p>
        <input class="field" id="cdl-title" placeholder="Deadline title (exact text from your notice/order)" />
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <input class="field" type="date" id="cdl-date" style="flex:1" />
          <select class="field" id="cdl-source" style="flex:1">${exhibitOptionsHtml()}</select>
        </div>
        <button class="btn-ghost" data-action="add-custom-deadline">+ Add Document-Sourced Deadline</button>
      </div>
      <div class="card">
        <h4>Active Ripeness Gate Summary</h4>
        ${truth.ripeness_actions
          .map(
            (a) => `<p style="margin-bottom:6px"><span class="tag ${statusTagClass(a.status)}" style="margin-right:6px">${esc(a.status)}</span><strong>${esc(a.title)}</strong></p>`,
          )
          .join('')}
      </div>
    `;
  }

  if (roomId === 'appeals') {
    if (tab === 'edu') {
      return `
        ${captionStrip}
        <div class="callout">${es
          ? '<strong>Apelaciones (En Palabras Simples):</strong> Una apelación no es un segundo juicio con testigos nuevos — le pide a un tribunal superior revisar si hubo un error legal. Los plazos son muy cortos y estrictos.'
          : '<strong>Appeals Desk (Plain English):</strong> An appeal is not a do-over trial with new witnesses — it asks a higher court to check for legal mistakes in the record. Appeal clocks are strict and short, so save every ruling during your hearing.'}</div>
        <div class="card">
          <h4>${es ? 'Ventana de Apelación' : 'Appeal Window'} (${esc(c.short)})</h4>
          <p>${trackAppealRuleHtml()}</p>
        </div>
      `;
    }
    const appealDl = truth.deadlines.find((d) => d.id === 'notice_of_appeal');
    return `
      ${captionStrip}
      ${safetyHtml}
      <div class="card" style="border-color:${caseData.judgment_entered ? 'var(--red)' : 'var(--border)'}">
        <h4>${es ? 'Estado de Apelación' : 'Appeal Ripeness Status'} <span class="tag ${caseData.judgment_entered ? 'only' : 'blocked'}">${caseData.judgment_entered ? (es ? 'ÚNICA OPCIÓN · SENTENCIA DICTADA' : 'ONLY OPTION · JUDGMENT ENTERED') : (es ? 'BLOQUEADO · PRE-SENTENCIA' : 'GATED · PRE-JUDGMENT')}</span></h4>
        ${appealDl ? `<p class="mono" style="color:var(--brass-bright);margin-bottom:6px">${esc(appealDl.display_label)}</p>` : ''}
        <p>${trackAppealRuleHtml()}</p>
        <div style="display:flex;gap:8px;align-items:center;margin-top:8px;flex-wrap:wrap">
          <input class="field" type="date" id="inp-judgment-date" style="margin:0;flex:1" value="${esc(caseData.judgment_date_iso || '')}" />
          <button class="btn-brass" data-action="save-judgment-date">${es ? 'Guardar Fecha de Sentencia' : 'Save Judgment Date'}</button>
          <button class="btn-ghost" data-action="download-ics">📅 ${es ? 'Exportar Alerta (.ics)' : 'Export Appeal Alert (.ics)'}</button>
        </div>
        ${
          caseData.judgment_entered
            ? `<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:8px">
                <button class="btn-brass" data-draft="notice_of_appeal">${es ? 'Descargar Aviso de Apelación (.docx)' : 'Download Notice of Appeal Draft (.docx)'}</button>
                <button class="btn-ghost" data-draft="fee_waiver">${es ? 'Borrador de Exención de Cuotas (.docx)' : 'Fee Waiver Draft (.docx)'}</button>
              </div>`
            : ''
        }
        <p style="font-size:11px;color:var(--muted);margin-top:6px">${es ? 'Al guardar la fecha oficial de la Sentencia Final se calcula tu plazo de apelación (y puedes descargar tu borrador inicial arriba).' : 'Entering the official Judgment Entry / Notice Date calculates your appeal countdown under ' + esc(c.short) + ' (or marks [NOT SOURCED] for custom agency rules).'}</p>
      </div>
      <div class="card">
        <h4>Preserved Hearing Objections &amp; Rulings <span class="tag info">${caseData.objection_logs.length} Logged</span></h4>
        ${
          caseData.objection_logs.length
            ? caseData.objection_logs
                .map(
                  (o) => `<p style="margin-bottom:6px">• <strong>${esc(o.hearing_date || 'Hearing')}:</strong> ${esc(o.motion_or_objection)} — <span class="tag info">${esc(o.ruling.toUpperCase())}</span> ${o.linked_bates ? `<span class="mono">(${esc(o.linked_bates)})</span>` : ''}</p>`,
                )
                .join('')
            : '<p style="color:var(--muted)">0 hearing rulings logged yet. Log motions, suppression rulings, and objections inside the Courtroom drawer so they stay preserved for appeal.</p>'
        }
      </div>
      <div class="card">
        <h4>${isCrim ? 'Appointed Counsel / Indigency Rule' : 'Appeal Bond / Fee Waiver Rule'} (${esc(c.short)})</h4>
        <p>${trackFeeRuleHtml()}</p>
        <p style="font-size:11.5px;color:var(--muted);margin-top:4px">Verify whether your court requires an appeal bond, cash deposit, or sworn Statement of Inability to stay enforcement during appeal.</p>
      </div>
      <div class="card">
        <h4>Appeal Packet Checklist</h4>
        <p>• Preserve all evidentiary objections on the record during your hearing<br>
        • Request the official Clerk's Record &amp; Reporter's Record (transcript)<br>
        • Confirm Fee Waiver / Appeal Bond or Statement of Inability (${esc(c.short)})<br>
        • Compile your final SHA-256 verified Trial Binder PDF from The Binder podium</p>
      </div>
    `;
  }

  if (roomId === 'clerk') {
    if (tab === 'edu') {
      return `
        <div class="callout">${es
          ? '<strong>Qué hace la Secretaría:</strong> Recibe y sella mociones, emite citaciones, tramita exenciones de cuotas y mantiene el expediente oficial. <em>Los secretarios no pueden dar asesoría legal.</em>'
          : "<strong>What the Clerk's Office Does:</strong> Receives and file-stamps pleadings &amp; motions, issues citations/summons, processes fee waivers, and maintains the docket. <em>Clerks cannot give legal advice.</em>"}</div>
        <div class="card">
          <h4>Filing vs. Serving <span class="tag info">Key Concept</span></h4>
          <p><strong>Filing</strong> delivers your document to the Court Clerk. <strong>Serving</strong> delivers a copy to the opposing party. Most filings require BOTH plus a signed Certificate of Service.</p>
        </div>
        <div class="card">
          <h4>${isCrim ? 'Appointed Counsel / Indigency' : 'Fee Waiver'} (${esc(c.short)})</h4>
          <p>${trackFeeRuleHtml()}</p>
        </div>
        <div class="card">
          <h4>Official e-Filing Portal</h4>
          <p>CourtForge builds clean <code>DRAFT — NOT FILED</code> documents locally and never pretends to file for you. Submit reviewed PDFs at: <strong>${esc(c.efiling_portal)}</strong>.</p>
        </div>
      `;
    }

    const postJudgmentBanner = caseData.judgment_entered
      ? `<div class="callout warn"><strong>${es ? 'CERRADO · POST-FALLO:' : 'CLOSED · POST-JUDGMENT:'}</strong> ${es ? 'Ya se dictó sentencia final. Los escritos previos al fallo están bloqueados — continúa en Apelaciones y Registros.' : 'Final judgment has been entered. Pre-trial pleading drafts are locked — proceed to Appeals &amp; Records for your post-judgment appeal clock.'}<div style="margin-top:8px"><button class="btn-brass" data-open-room="appeals">${es ? 'Ir a Apelaciones →' : 'Open Appeals Desk →'}</button></div></div>`
      : '';
    const preJudgmentBlockedTpls = new Set([
      'original_answer',
      'original_petition',
      'family_response',
      'criminal_discovery',
      'jury_demand',
    ]);
    const effectivePrimaryTpl =
      proc.id === 'business_litigation' && caseData.party_role === 'plaintiff'
        ? 'original_petition'
        : proc.primary_template;
    const envelopeOptions: Array<{ id: string; label: string }> = caseData.judgment_entered
      ? [
          { id: 'notice_of_appeal', label: es ? 'Aviso de Apelación (.docx)' : 'Notice of Appeal (.docx)' },
          { id: 'fee_waiver', label: isCrim ? 'Indigent Defense / Appointed Counsel (.docx)' : es ? 'Exención de Cuotas (.docx)' : 'Fee Waiver (.docx)' },
          { id: 'exhibit_list', label: es ? 'Lista de Pruebas (.docx)' : 'Exhibit List (.docx)' },
        ]
      : [
          { id: effectivePrimaryTpl, label: `${proc.short}: ${effectivePrimaryTpl.replace(/_/g, ' ')} (.docx)` },
          ...(proc.id === 'business_litigation' && effectivePrimaryTpl !== 'original_petition'
            ? [{ id: 'original_petition', label: 'Commercial Complaint / Petition (.docx)' }]
            : []),
          { id: 'fee_waiver', label: isCrim ? 'Indigent Defense / Appointed Counsel (.docx)' : 'Fee Waiver (.docx)' },
          ...(proc.jury_fee_applies ? [{ id: 'jury_demand', label: 'Written Jury Demand (.docx)' }] : []),
          { id: 'exhibit_list', label: 'Exhibit List (.docx)' },
        ];
    const topDeadline = truth.primary_deadline;

    return `
      ${captionStrip}
      ${safetyHtml}
      ${postJudgmentBanner}
      <div class="callout"><strong>${es ? 'Próximo Plazo Activo' : 'Next Active Deadline'} (${esc(proc.short)} · ${esc(c.short)} · ${es ? 'al' : 'as of'} ${esc(truth.as_of_date_display)}):</strong><br>
        ${topDeadline ? `<strong>${esc(topDeadline.title)}: ${esc(topDeadline.display_label)}</strong>` : (es ? 'Todos los plazos cubiertos' : 'All statutory deadlines satisfied')}
      </div>
      ${
        usesDefendantServedClock
          ? `<div class="card">
              <h4>${es ? 'Fecha de Notificación (Reloj Único)' : 'Date Served (Single Source of Truth)'} <span class="tag info">${esc(truth.served_date_display)}</span></h4>
              <p style="font-size:12px;color:var(--muted)">${es ? 'Cada plazo en todas las salas se calcula desde esta fecha oficial.' : `Every statutory clock across Clerk's Office, Jury Chambers, The Binder, and exports calculates from this one date + ${esc(c.short)}.`}</p>
              <div style="display:flex;gap:8px;align-items:center;margin-top:6px">
                <input class="field" type="date" id="inp-served-date" style="margin:0;flex:1" value="${esc(truth.served_date_iso || '')}" />
                <button class="btn-ghost" data-action="save-served-date">${es ? 'Actualizar Fecha' : 'Update Date'}</button>
              </div>
            </div>`
          : `<div class="card">
              <h4>${es ? 'Fechas de Orden o Carta Oficial' : 'Court Order &amp; Notice Dates'}</h4>
              <p style="font-size:12px;color:var(--muted)">${es ? 'Este tipo de caso usa las fechas impresas en tu citación, orden judicial o carta de agencia.' : 'This case track uses the exact deadlines printed on your Court Order, Agency Letter, or Hearing Notice.'}</p>
              <button class="btn-ghost" data-open-room="podium_deadlines">${es ? 'Ir a Plazos y Relojes →' : 'Open Deadlines &amp; Clocks →'}</button>
            </div>`
      }
      ${truth.ripeness_actions
        .map((act) => {
          const isLockedPostJudgment =
            caseData.judgment_entered && Boolean(act.draft_template) && preJudgmentBlockedTpls.has(act.draft_template || '');
          return `
          <div class="card">
            <h4>${esc(act.title)} <span class="tag ${statusTagClass(act.status)}">${esc(act.status)}</span></h4>
            <p>${esc(act.reason)}</p>
            <p class="mono" style="color:var(--muted)">${esc(act.rule_citation)}</p>
            ${
              act.draft_template && !isLockedPostJudgment
                ? `<div style="display:flex;gap:8px;margin-top:8px;flex-wrap:wrap">
                    <button class="btn-brass" data-draft="${esc(act.draft_template)}">${es ? 'Descargar .docx (Borrador)' : 'Download .docx (DRAFT — NOT FILED)'}</button>
                  </div>`
                : isLockedPostJudgment
                  ? `<div style="margin-top:6px;font-size:11.5px;color:var(--muted)">🔒 Locked after final judgment — use Appeals Desk.</div>`
                  : ''
            }
          </div>
        `;
        })
        .join('')}
      <div class="card" style="border-color:var(--border-brass)">
        <h4>${es ? 'Revisión E-File y Escudo de Privacidad' : 'E-File Preflight &amp; PII Redaction Shield'} <span class="tag info">${esc(c.short)}</span></h4>
        <p>${es ? 'Revisa límites de tamaño, PDFs legibles, archivos dañados y números privados antes de subir al portal oficial:' : 'Checks portal file size caps, readable PDFs, damaged files, and private SSN / bank / child DOB leaks before you upload to'} <strong>${esc(c.efiling_portal)}</strong>.</p>
        <div style="margin-top:8px">
          <label class="field-label">${es ? 'Documento Principal para el Sobre (.zip):' : 'Lead Draft Included in Envelope (.zip):'}</label>
          <select class="field" id="env-template-select" style="margin-bottom:8px">
            ${envelopeOptions.map((o) => `<option value="${esc(o.id)}">${esc(o.label)}</option>`).join('')}
          </select>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <button class="btn-brass" data-action="run-preflight">${es ? 'Ejecutar Revisión E-File + PII' : 'Run E-File Preflight & PII Scan'}</button>
          <button class="btn-ghost" data-action="download-envelope">${es ? 'Descargar Sobre E-File (.zip)' : 'Download E-File Envelope (.zip)'}</button>
        </div>
        <div id="preflight-results" style="margin-top:10px"></div>
      </div>
      <div class="card">
        <h4>Clerk Filing Receipt &amp; Envelope # Tracker <span class="tag ok">${counts.filing_receipts_logged} Logged</span></h4>
        ${
          caseData.filing_receipts.length
            ? caseData.filing_receipts
                .map(
                  (rc) =>
                    `<p style="margin-bottom:6px">✓ <strong>${esc(rc.filing_title)}</strong> · Envelope <span class="mono" style="color:var(--brass-bright)">#${esc(rc.envelope_number)}</span> (${esc(rc.portal_name)})</p>`,
                )
                .join('')
            : '<p style="color:var(--muted)">No official clerk envelope numbers logged yet. After uploading to the state portal, paste your confirmation # here.</p>'
        }
        <div style="margin-top:8px;padding-top:8px;border-top:1px solid var(--border)">
          <input class="field" id="rc-title" placeholder="Filing title (exact title from your court filing)" />
          <input class="field" id="rc-env" placeholder="Official Clerk Envelope / Confirmation #" />
          <select class="field" id="rc-flag">
            <option value="">Log receipt only (no milestone change)</option>
            <option value="answer_filed">Mark ${esc(proc.milestone_primary_label || proc.primary_action_title)} (Advance Ripeness Gate)</option>
            <option value="fee_waiver_filed">${isCrim ? 'Mark Indigency / Appointed Counsel Motion Filed' : 'Mark Fee Waiver Filed'}</option>
            ${proc.jury_fee_applies ? '<option value="jury_demand_filed">Mark Jury Demand Filed (Unlock Jury Chambers)</option>' : ''}
          </select>
          <button class="btn-ghost" data-action="log-receipt">+ Save Clerk Envelope Receipt</button>
        </div>
      </div>
      <div class="card">
        <h4>Certified-Mail &amp; Service Proof Tracker <span class="tag ok">${caseData.service_proofs.length} Logged</span></h4>
        ${
          caseData.service_proofs.length
            ? caseData.service_proofs
                .map(
                  (sp) => `<div style="margin-bottom:8px;padding-bottom:6px;border-bottom:1px solid rgba(255,255,255,0.06);font-size:12px">
                    <div style="display:flex;justify-content:space-between;align-items:center;gap:6px">
                      <div style="min-width:0;overflow-wrap:anywhere">✓ <strong>${esc(sp.recipient)}</strong> · ${esc(sp.method)}${sp.tracking_number ? ` · <span class="mono">${esc(sp.tracking_number)}</span>` : ''}<br>
                      <span style="font-size:11px;color:var(--muted)">Mailed: ${esc(sp.date_mailed || 'N/A')} · Served: ${esc(sp.date_served || 'Pending')}${sp.linked_bates ? ` · Ref: ${esc(sp.linked_bates)}` : ''}</span></div>
                      <button class="btn-ghost" style="padding:1px 6px;font-size:11px;flex-shrink:0" data-delete-service-proof="${esc(sp.id)}">&times;</button>
                    </div>
                    ${
                      !sp.date_served
                        ? `<div style="display:flex;gap:5px;align-items:center;margin-top:4px">
                            <input class="field" type="date" id="sp-upd-served-${esc(sp.id)}" style="margin:0;flex:1;padding:2px 5px;font-size:11px" />
                            <button class="btn-ghost" style="padding:2px 7px;font-size:11px;white-space:nowrap" data-save-sp-served="${esc(sp.id)}">Save Served Date</button>
                          </div>`
                        : ''
                    }
                  </div>`,
                )
                .join('')
            : '<p style="color:var(--muted)">0 service proofs logged. Track USPS Certified Mail tracking numbers, postmark dates, and Return of Service dates here.</p>'
        }
        <div style="margin-top:8px;padding-top:8px;border-top:1px solid var(--border)">
          <input class="field" id="sp-recip" placeholder="Recipient / Agency / Opposing Party" />
          <div style="display:flex;gap:6px">
            <input class="field" id="sp-method" value="USPS Certified Mail" style="flex:1" />
            <input class="field" id="sp-track" placeholder="Tracking # (optional)" style="flex:1" />
          </div>
          <div style="display:flex;gap:6px">
            <input class="field" type="date" id="sp-mailed" title="Date Mailed" style="flex:1" />
            <input class="field" type="date" id="sp-served" title="Date Served / Received" style="flex:1" />
          </div>
          <select class="field" id="sp-bates">${exhibitOptionsHtml()}</select>
          <button class="btn-ghost" data-action="add-service-proof">+ Log Service / Certified-Mail Proof</button>
        </div>
      </div>
      <div class="card">
        <h4>Docket Milestones (Quick Toggle)</h4>
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:6px">
          <button class="btn-ghost" data-toggle-flag="answer_filed">${caseData.answer_filed ? '✓ ' : ''}${esc(proc.milestone_primary_label || proc.primary_action_title)}</button>
          <button class="btn-ghost" data-toggle-flag="discovery_open">${caseData.discovery_open ? '✓ ' : ''}${esc(proc.milestone_discovery_label || 'Discovery Window Open')}</button>
          <button class="btn-ghost" data-toggle-flag="judgment_entered">${caseData.judgment_entered ? '✓ ' : ''}${esc(proc.milestone_judgment_label || 'Final Judgment Entered')}</button>
        </div>
      </div>
    `;
  }

  if (roomId === 'judge') {
    if (tab === 'edu') {
      return `
        <div class="callout warn"><strong>Strict <em>Ex Parte</em> Rule:</strong> Never call, email, or write the Judge directly about your case. Every request to the Judge MUST be filed through the <strong>Clerk's Office</strong> and served on the opposing party.</div>
        <div class="card">
          <h4>What the Judge Does</h4>
          <p>The Judge rules on written motions, enforces Rules of Evidence, manages courtroom procedure, and decides the case in a bench trial (or instructs the jury in a jury trial).</p>
        </div>
        <div class="card">
          <h4>Courtroom Decorum Checklist</h4>
          <p>• Stand when the Judge enters and when speaking to the bench.<br>
          • Address the Judge as <strong>"Your Honor."</strong><br>
          • Speak to the Judge—never argue directly with the opposing party.<br>
          • Support every factual point with a Bates-stamped exhibit.</p>
        </div>
      `;
    }

    return `
      ${safetyHtml}
      <div class="callout"><strong>Public Court &amp; Case Caption (${esc(proc.name)}):</strong> Save your case caption and court details here so they flow cleanly into every <code>.docx</code> and PDF Binder.</div>
      <div class="card">
        <h4>Case Caption &amp; Court Details <span class="tag info">${esc(proc.short)} · ${esc(c.short)}</span></h4>
        <label class="field-label">Case / Cause / Docket Number</label>
        <input class="field" id="inp-case-number" value="${esc(caseData.case_number)}" />
        <label class="field-label">${esc(proc.party_a_label)}</label>
        <input class="field" id="inp-plaintiff" value="${esc(caseData.plaintiff_name)}" />
        <label class="field-label">${esc(proc.party_b_label)}</label>
        <input class="field" id="inp-defendant" value="${esc(caseData.defendant_name)}" />
        <label class="field-label">${es ? 'Tu Rol en Este Caso (¿Quién Firma los Borradores?)' : 'Your Party Role (Who Signs Generated Drafts?)'}</label>
        <select class="field" id="inp-party-role">
          <option value="plaintiff" ${caseData.party_role === 'plaintiff' ? 'selected' : ''}>${esc(proc.party_a_label)} (Party A — Pro Se)</option>
          <option value="defendant" ${caseData.party_role !== 'plaintiff' ? 'selected' : ''}>${esc(proc.party_b_label)} (Party B — Pro Se)</option>
        </select>
        ${
          c.id === 'tx_trcp'
            ? `<label class="field-label">${es ? 'Nivel de Tribunal en Texas (Ajusta los Relojes Automáticamente)' : 'Quick Texas Court Tier (Sets Exact Answer &amp; Appeal Clocks)'}</label>
               <select class="field" id="inp-court-tier">
                 <option value="">-- Pick Texas Court Tier (Optional Shortcut) --</option>
                 <option value="Justice Court">Justice Court (Small Claims / Debt · 14d Answer · 21d Appeal)</option>
                 <option value="Justice Court — Eviction (TRCP 510)">Justice Court — Eviction / Forcible Detainer (TRCP 510 · 5-Day Appeal!)</option>
                 <option value="County Court at Law">County Court at Law (TRCP 99(b) Mon-after-20d · 30d Appeal)</option>
                 <option value="District Court">District Court (TRCP 99(b) Mon-after-20d · 30d Appeal)</option>
               </select>`
            : c.id === 'ca_ccp'
              ? `<label class="field-label">${es ? 'Nivel de Tribunal en California (Ajusta los Relojes Automáticamente)' : 'Quick California Court Tier (Sets Exact Appeal &amp; Jury Rules)'}</label>
                 <select class="field" id="inp-court-tier">
                   <option value="">-- Pick California Court Tier (Optional Shortcut) --</option>
                   <option value="Small Claims">Small Claims (≤$12,500 · No Civil Jury / No Discovery)</option>
                   <option value="Limited Civil">Limited Civil (≤$35,000 · 30-Day Appeal CRC 8.822)</option>
                   <option value="Unlimited Civil">Unlimited Civil (&gt;$35,000 · 60-Day Appeal CRC 8.104)</option>
                   <option value="Criminal Misdemeanor">Criminal Misdemeanor (30-Day Appeal CRC 8.853)</option>
                   <option value="Criminal Felony">Criminal Felony (60-Day Appeal CRC 8.308)</option>
                 </select>`
              : ''
        }
        <label class="field-label">${es ? 'Nombre del Tribunal' : 'Court Name'}</label>
        <input class="field" id="inp-court-name" value="${esc(caseData.court_name)}" />
        <label class="field-label">Assigned Presiding Judge</label>
        <input class="field" id="inp-judge-name" value="${esc(caseData.judge_name)}" />
        <label class="field-label">Courtroom / Zoom Hearing Info</label>
        <input class="field" id="inp-courtroom" value="${esc(caseData.courtroom_info)}" />
        <button class="btn-brass" data-action="save-judge">Save Case &amp; Court Profile</button>
      </div>
      <div class="card">
        <h4>Procedural Stage Milestones <span class="tag info">${esc(proc.short)}</span></h4>
        <p style="font-size:11.5px;color:var(--muted);margin-bottom:8px">Toggle milestones only after you actually file or receive an official court order. These drive the Ripeness &amp; Post-Judgment Gates across all 11 rooms.</p>
        <div style="display:flex;gap:6px;flex-wrap:wrap">
          <button class="btn-ghost" data-toggle-flag="answer_filed">${caseData.answer_filed ? '✓ ' : ''}${esc(proc.milestone_primary_label || proc.primary_action_title)}</button>
          <button class="btn-ghost" data-toggle-flag="discovery_open">${caseData.discovery_open ? '✓ ' : ''}${esc(proc.milestone_discovery_label || 'Discovery Window Open')}</button>
          <button class="btn-ghost" data-toggle-flag="judgment_entered">${caseData.judgment_entered ? '✓ ' : ''}${esc(proc.milestone_judgment_label || 'Final Judgment Entered')}</button>
        </div>
      </div>
      <div class="card">
        <h4>Local Standing Orders Verification</h4>
        <p>${ruleText('local_standing_orders')}</p>
      </div>
    `;
  }

  if (roomId === 'jury') {
    if (tab === 'edu') {
      return `
        <div class="callout">${
          !proc.jury_fee_applies
            ? es
              ? `<strong>Regla de Jurado (${esc(proc.short)}):</strong> ${esc(proc.jury_note)}`
              : `<strong>Jury Rule (${esc(proc.short)}):</strong> ${esc(proc.jury_note)}`
            : es
              ? '<strong>Juez vs. Jurado (En Palabras Simples):</strong> En la mayoría de los casos civiles decide solo el Juez, a menos que pidas jurado por escrito y pagues la cuota (o presentes exención de pago) a tiempo.'
              : '<strong>Judge vs. Jury (Plain English):</strong> Most civil cases go to a Judge alone (a Bench Trial) unless someone asks for a jury in writing and pays the jury fee (or files a Fee Waiver) before the deadline.'
        }</div>
        <div class="card">
          <h4>${es ? 'Regla Aplicable' : 'Rule for'} ${esc(c.short)}</h4>
          <p>${proc.jury_fee_applies ? ruleText('jury_demand') : esc(proc.jury_note)}</p>
        </div>
        ${
          proc.jury_fee_applies
            ? `<div class="card">
                <h4>${es ? 'Conceptos Básicos de Selección (Voir Dire)' : 'Jury Picking Basics (Voir Dire)'}</h4>
                <p>• <strong>Voir Dire:</strong> Asking possible jurors fair questions to spot bias.<br>
                • <strong>Strike for Cause:</strong> Unlimited when a juror admits they cannot be fair.<br>
                • <strong>Peremptory Strike:</strong> Limited strikes with no reason needed — but NEVER based on race, sex, or a protected group (<em>Batson</em> rule).</p>
              </div>`
            : ''
        }
      `;
    }

    if (!proc.jury_fee_applies) {
      return `
        ${captionStrip}
        ${safetyHtml}
        <div class="callout">${
          proc.id === 'administrative'
            ? '<strong>Administrative Track (No Civil Jury):</strong> Administrative agency hearings (VA, SSA, EEOC, licensing boards) are decided by a hearing officer or ALJ — civil jury demands and fees do not apply.'
            : '<strong>Criminal Defense Track (Sixth Amendment Right):</strong> Your right to a jury trial in a criminal prosecution is constitutional (U.S. Const. Amend. VI), not governed by civil jury demand fees or civil deadlines. Confirm with defense counsel / public defender.'
        }</div>
        <div class="card">
          <h4>Track Jury Rule <span class="tag info">${esc(proc.short)}</span></h4>
          <p>${esc(proc.jury_note)}</p>
        </div>
      `;
    }

    return `
      ${captionStrip}
      ${safetyHtml}
      <div class="card" style="border-color:${caseData.judgment_entered ? 'var(--border)' : caseData.jury_demand_filed ? 'var(--emerald)' : 'var(--border)'}">
        <h4>Jury Demand Ripeness Gate <span class="tag ${caseData.judgment_entered ? 'blocked' : caseData.jury_demand_filed ? 'ok' : 'blocked'}">${caseData.judgment_entered ? 'CLOSED · POST-JUDGMENT' : caseData.jury_demand_filed ? 'ACTIVE · JURY DEMANDED' : 'GATED · BENCH MODE'}</span></h4>
        <p class="mono" style="color:var(--brass-bright)">${juryDl ? esc(juryDl.display_label) : '[NOT SOURCED]'}</p>
        <p>${ruleText('jury_demand')}</p>
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:8px">
          <button class="btn-ghost" data-toggle-flag="jury_demand_filed">
            ${caseData.jury_demand_filed ? 'Return to Bench Mode (Gate Tracker)' : 'Mark Jury Demand Filed (Unlock Tracker)'}
          </button>
          ${caseData.judgment_entered ? '<button class="btn-brass" data-open-room="appeals">Open Appeals Desk →</button>' : '<button class="btn-brass" data-draft="jury_demand">Draft Jury Demand (.docx)</button>'}
        </div>
      </div>
      <div class="card" style="opacity:${caseData.jury_demand_filed ? 1 : 0.58}">
        <h4>${counts.jurors_total}-Seat Juror Tracker <span class="tag info">Kept: ${counts.jurors_kept} · Struck: ${counts.jurors_struck}</span></h4>
        <p style="font-size:11.5px;color:var(--muted)">${caseData.jury_demand_filed ? 'Click any seat to cycle Neutral → Keep (Green) → Strike (Red). Persists immediately to database.' : 'Educational preview — unlock above once your Jury Demand is filed.'}</p>
        <div class="juror-grid">
          ${caseData.jurors
            .map(
              (j) => `
              <div class="seat ${esc(j.status)}" data-juror-id="${esc(j.id)}" data-juror-status="${esc(j.status)}">
                <div class="s-num">SEAT ${j.seat_number}</div>
                <div class="s-name">${esc(j.label)}</div>
                <div class="s-note">${esc(j.notes || 'Click to score')}</div>
              </div>
            `,
            )
            .join('')}
        </div>
      </div>
    `;
  }

  if (roomId === 'courtroom') {
    if (tab === 'edu') {
      return `
        ${captionStrip}
        <div class="callout"><strong>Order of a Hearing (${esc(proc.short)}):</strong> 1) Appearances → 2) Opening → 3) ${esc(proc.party_a_label)} Proof → 4) ${esc(proc.party_b_label)} Proof → 5) Closing → 6) Order/Judgment.</div>
        <div class="card">
          <h4>Exhibit Authentication Rule (${esc(c.short)})</h4>
          <p>${ruleText('evidence_auth')}</p>
          <p style="font-size:11.5px;color:var(--muted);margin-top:6px">Courtroom foundation procedure depends on your court's local rules and the type of exhibit offered. Verify local standing orders before your hearing.</p>
        </div>
        <div class="card">
          <h4>Burden of Proof (${esc(proc.short)})</h4>
          <p>${esc(proc.burden_of_proof)}</p>
        </div>
      `;
    }

    const acceptedConflicts = caseData.conflicts.filter((cf) => cf.status === 'accepted');
    return `
      ${captionStrip}
      ${safetyHtml}
      <div class="card">
        <h4>Hearing Rehearsal — Accepted Conflicts (Read-Only) <span class="tag ${counts.conflicts_logged > 0 ? 'req' : 'info'}">${esc(counts.conflicts_summary_line)}</span></h4>
        ${
          acceptedConflicts.length > 0
            ? acceptedConflicts
                .map(
                  (cf) => `
                  <p style="margin-bottom:8px">• <strong>${esc(cf.category)} (${esc(cf.linked_bates || 'Unlinked')}):</strong>
                    Opposing: "${esc(cf.opposing_claim)}" — <em>Rebuttal:</em> ${esc(cf.evidence_rebuttal)}</p>
                `,
                )
                .join('')
            : '<p style="color:var(--muted)">0 accepted conflicts yet. Review and Accept document proposals on the <strong>Discovery &amp; Conflicts</strong> inner podium.</p>'
        }
      </div>
      <div class="card">
        <h4>Claim-to-Proof Checklist (User-Entered Elements) <span class="tag ok">${counts.claim_elements_proven}/${counts.claim_elements_total} Proven</span></h4>
        ${
          caseData.claim_elements.length
            ? caseData.claim_elements
                .map(
                  (el) => `
                  <div style="margin-bottom:8px;padding-bottom:6px;border-bottom:1px solid rgba(255,255,255,0.06);font-size:12px">
                    <div style="display:flex;justify-content:space-between;align-items:center;gap:6px">
                      <div style="min-width:0;overflow-wrap:anywhere">${el.status === 'proven' ? '✓' : '⚠'} <strong>${esc(el.claim_title)}:</strong> ${esc(el.element_text)}
                        — <span class="mono" style="color:${el.status === 'proven' ? '#7ee787' : 'var(--brass-bright)'}">${esc(el.linked_bates || el.missing_note || 'GAP: NO PROOF LINKED')}</span></div>
                      <button class="btn-ghost" style="padding:1px 6px;font-size:11px;flex-shrink:0" data-delete-claim="${esc(el.id)}">&times;</button>
                    </div>
                    <div style="margin-top:4px;display:flex;gap:6px;align-items:center">
                      <select class="field" style="margin:0;flex:1;padding:2px 6px;font-size:11px" data-link-claim="${esc(el.id)}" title="Link exhibit to element">
                        ${exhibitOptionsHtml(el.linked_bates || '')}
                      </select>
                    </div>
                  </div>
                `,
                )
                .join('')
            : `<p style="color:var(--muted)">0 elements added yet. Enter elements from your own pleadings below and link each to a sealed exhibit.</p>`
        }
        <div style="margin-top:8px;padding-top:8px;border-top:1px solid var(--border)">
          <input class="field" id="clm-title" placeholder="Claim / Defense label (from your pleading)" />
          <input class="field" id="clm-text" placeholder="Specific factual element to verify" />
          <select class="field" id="clm-bates">${exhibitOptionsHtml()}</select>
          <button class="btn-ghost" data-action="add-claim">+ Add Element to Proof Checklist</button>
        </div>
      </div>
      <div class="card">
        <h4>Witness &amp; Exhibit Directory <span class="tag info">${caseData.witnesses.length} Listed</span></h4>
        ${
          caseData.witnesses.length
            ? caseData.witnesses
                .map(
                  (w) => `<div style="display:flex;justify-content:space-between;align-items:center;gap:6px;margin-bottom:6px;font-size:12px;flex-wrap:wrap">
                    <div style="min-width:0;overflow-wrap:anywhere"><strong>${esc(w.name)}</strong> (${esc(w.role)})${w.linked_bates ? ` · <span class="mono">${esc(w.linked_bates)}</span>` : ''}</div>
                    <div style="display:flex;gap:4px;align-items:center;flex-shrink:0">
                      <select class="field" style="margin:0;width:auto;padding:2px 5px;font-size:10.5px" data-wit-subp="${esc(w.id)}">
                        <option value="not_issued" ${w.subpoena_status === 'not_issued' ? 'selected' : ''}>Not Issued</option>
                        <option value="issued" ${w.subpoena_status === 'issued' ? 'selected' : ''}>Issued</option>
                        <option value="served" ${w.subpoena_status === 'served' ? 'selected' : ''}>Served</option>
                        <option value="voluntary" ${w.subpoena_status === 'voluntary' ? 'selected' : ''}>Voluntary</option>
                        <option value="testified" ${w.subpoena_status === 'testified' ? 'selected' : ''}>Testified</option>
                      </select>
                      <button class="btn-ghost" style="padding:1px 6px;font-size:11px" data-delete-witness="${esc(w.id)}">&times;</button>
                    </div>
                  </div>`,
                )
                .join('')
            : '<p style="color:var(--muted)">0 witnesses listed yet.</p>'
        }
        <div style="margin-top:8px;padding-top:8px;border-top:1px solid var(--border)">
          <div style="display:flex;gap:6px">
            <input class="field" id="wit-name" placeholder="Witness name" style="flex:1" />
            <input class="field" id="wit-role" value="Fact Witness" style="flex:1" />
          </div>
          <div style="display:flex;gap:6px">
            <select class="field" id="wit-bates" style="flex:1">${exhibitOptionsHtml()}</select>
            <select class="field" id="wit-subp" style="flex:1">
              <option value="voluntary">Voluntary (No Subpoena)</option>
              <option value="not_issued">Subpoena: Not Issued</option>
              <option value="issued">Subpoena: Issued</option>
              <option value="served">Subpoena: Served</option>
              <option value="testified">Testified</option>
            </select>
          </div>
          <input class="field" id="wit-notes" placeholder="Short note on what this witness saw or knows (optional)" />
          <button class="btn-ghost" data-action="add-witness">+ Add Witness</button>
        </div>
      </div>
      <div class="card">
        <h4>Itemized Financial &amp; Offer Ledger (Arithmetic Only) <span class="tag info">${caseData.ledger_entries.length} Rows</span></h4>
        ${(() => {
          const expCents = caseData.ledger_entries.filter((x) => x.entry_type === 'expense').reduce((s, x) => s + x.amount_cents, 0);
          const credCents = caseData.ledger_entries.filter((x) => x.entry_type === 'payment_credit').reduce((s, x) => s + x.amount_cents, 0);
          const demCents = caseData.ledger_entries.filter((x) => x.entry_type === 'demand').reduce((s, x) => s + x.amount_cents, 0);
          const offCents = caseData.ledger_entries.filter((x) => x.entry_type === 'offer').reduce((s, x) => s + x.amount_cents, 0);
          const netCents = expCents - credCents;
          const netFmt = netCents < 0 ? `-$${(Math.abs(netCents) / 100).toFixed(2)}` : `$${(netCents / 100).toFixed(2)}`;
          const settlementStr = demCents || offCents ? `<br>Demands: $${(demCents / 100).toFixed(2)} · Offers: $${(offCents / 100).toFixed(2)}` : '';
          return `<div class="mono" style="font-size:11.5px;color:var(--brass-bright);margin-bottom:6px">Documented Expenses: $${(expCents / 100).toFixed(2)} · Credits: $${(credCents / 100).toFixed(2)} · Net: ${netFmt}${settlementStr}</div>`;
        })()}
        ${
          caseData.ledger_entries.length
            ? caseData.ledger_entries
                .map(
                  (r) => `<div style="display:flex;justify-content:space-between;align-items:center;gap:6px;margin-bottom:5px;font-size:12px">
                    <div style="min-width:0;overflow-wrap:anywhere"><span class="tag info" style="margin-right:4px">${esc(r.entry_type.toUpperCase())}</span><strong>$${(r.amount_cents / 100).toFixed(2)}</strong>${r.entry_date ? ` (${esc(r.entry_date)})` : ''} — ${esc(r.description)} ${r.linked_bates ? `<span class="mono">(${esc(r.linked_bates)})</span>` : ''}</div>
                    <button class="btn-ghost" style="padding:1px 6px;font-size:11px;flex-shrink:0" data-delete-ledger="${esc(r.id)}">&times;</button>
                  </div>`,
                )
                .join('')
            : '<p style="color:var(--muted)">0 financial or offer entries logged yet.</p>'
        }
        <div style="margin-top:8px;padding-top:8px;border-top:1px solid var(--border)">
          <div style="display:flex;gap:6px">
            <select class="field" id="led-type" style="flex:1">
              <option value="expense">Documented Expense / Loss</option>
              <option value="payment_credit">Payment / Credit</option>
              <option value="demand">Settlement Demand</option>
              <option value="offer">Settlement Offer</option>
            </select>
            <input class="field" type="number" step="0.01" id="led-amt" placeholder="Amount ($)" style="flex:1" />
          </div>
          <div style="display:flex;gap:6px">
            <input class="field" type="date" id="led-date" title="Entry Date" style="flex:1" />
            <select class="field" id="led-bates" style="flex:1">${exhibitOptionsHtml()}</select>
          </div>
          <input class="field" id="led-desc" placeholder="Description (from your receipt/letter)" />
          <button class="btn-ghost" data-action="add-ledger">+ Add Ledger Entry</button>
        </div>
      </div>
      <div class="card">
        <h4>Hearing Objection &amp; Ruling Preservation Log <span class="tag info">${caseData.objection_logs.length} Logged</span></h4>
        ${
          caseData.objection_logs.length
            ? caseData.objection_logs
                .map(
                  (o) => `<div style="display:flex;justify-content:space-between;align-items:center;gap:6px;margin-bottom:6px;font-size:12px;flex-wrap:wrap">
                    <div style="min-width:0;overflow-wrap:anywhere"><strong>${esc(o.hearing_date || 'Hearing')}:</strong> ${esc(o.motion_or_objection)}${o.linked_bates ? ` <span class="mono">(${esc(o.linked_bates)})</span>` : ''}</div>
                    <div style="display:flex;gap:4px;align-items:center;flex-shrink:0">
                      <select class="field" style="margin:0;width:auto;padding:2px 5px;font-size:10.5px" data-obj-ruling="${esc(o.id)}">
                        <option value="pending" ${o.ruling === 'pending' ? 'selected' : ''}>Pending</option>
                        <option value="granted" ${o.ruling === 'granted' ? 'selected' : ''}>Granted</option>
                        <option value="denied" ${o.ruling === 'denied' ? 'selected' : ''}>Denied</option>
                        <option value="sustained" ${o.ruling === 'sustained' ? 'selected' : ''}>Sustained</option>
                        <option value="overruled" ${o.ruling === 'overruled' ? 'selected' : ''}>Overruled</option>
                      </select>
                      <button class="btn-ghost" style="padding:1px 6px;font-size:11px" data-delete-objection="${esc(o.id)}">&times;</button>
                    </div>
                  </div>`,
                )
                .join('')
            : '<p style="color:var(--muted)">0 hearing motions or objections logged yet.</p>'
        }
        <div style="margin-top:8px;padding-top:8px;border-top:1px solid var(--border)">
          <div style="display:flex;gap:6px">
            <input class="field" type="date" id="obj-date" style="flex:1" />
            <select class="field" id="obj-ruling" style="flex:1">
              <option value="pending">Ruling: Pending</option>
              <option value="granted">Granted</option>
              <option value="denied">Denied</option>
              <option value="sustained">Sustained</option>
              <option value="overruled">Overruled</option>
            </select>
          </div>
          <input class="field" id="obj-text" placeholder="Motion or evidentiary objection raised on the record" />
          <select class="field" id="obj-bates">${exhibitOptionsHtml()}</select>
          <button class="btn-ghost" data-action="add-objection">+ Log Hearing Ruling</button>
        </div>
      </div>
      <div class="card">
        <h4>Hearing Exhibits Ready (${counts.evidence_sealed})</h4>
        <p>${
          caseData.evidence_items.length
            ? caseData.evidence_items
                .map((e) => `<span class="tag info" style="margin:2px 4px 2px 0">${esc(e.bates_number)} · ${esc(e.filename)}</span>`)
                .join('')
            : '<span style="color:var(--muted)">0 exhibits sealed yet — drop files into My Case Vault.</span>'
        }</p>
      </div>
    `;
  }

  if (roomId === 'library') {
    if (tab === 'edu') {
      return `
        <div class="callout"><strong>Strict Zero-Hallucination Law Library:</strong> Every rule comes from a versioned JSON Jurisdiction Cartridge. Anything unverified is explicitly labeled <code>[NOT SOURCED]</code>.</div>
        <div class="card">
          <h4>How Legal Authority Connects to Facts</h4>
          <p>Courts apply <strong>written rules &amp; statutes</strong> to <strong>authenticated facts (your exhibits)</strong>. Cite exact rule numbers and verify current amendments on the official court website.</p>
        </div>
      `;
    }

    return `
      <div class="card" style="border-color:var(--border-brass)">
        <h4>Public Case-Law Lookup (CourtListener) <span class="tag info">External / API Search</span></h4>
        <p style="font-size:12px;color:var(--muted)">Searches real public court opinions on CourtListener.com (inline results load when an API token is configured; otherwise provides a direct CourtListener search link — zero fabricated citations).</p>
        <div style="display:flex;gap:6px;margin-top:6px">
          <input class="field" id="cl-query" style="margin:0;flex:1" placeholder="Search verified public court opinions by rule, statute, or topic..." />
          <button class="btn-brass" data-action="search-caselaw">${es ? 'Buscar' : 'Search'}</button>
        </div>
        <div id="cl-results" style="margin-top:10px"></div>
      </div>
      <div class="card">
        <h4>Active Jurisdiction Cartridge <span class="tag req">${esc(c.short)} · ${esc(proc.short)}</span></h4>
        <p><strong>${esc(c.name)}</strong><br><span style="color:var(--muted)">Default Court: ${esc(c.default_court)} · Portal: ${esc(c.efiling_portal)}</span></p>
      </div>
      ${
        isCrim || isAdmin
          ? `<div class="card" style="border-color:var(--border-brass)">
              <h4>${isCrim ? 'CRIMINAL DISCOVERY &amp; CONSTITUTIONAL RULES' : 'ADMINISTRATIVE RECORD &amp; AGENCY REVIEW'} <span class="tag info">${esc(proc.short)}</span></h4>
              <p>${trackDiscoveryRuleHtml()}</p>
              <p style="margin-top:6px">${trackAppealRuleHtml()}</p>
              ${isCrim ? `<p style="margin-top:6px">${trackFeeRuleHtml()}</p>` : ''}
            </div>`
          : ''
      }
      ${Object.entries(rules)
        .filter(([key]) => {
          if (isCrim) return !['answer_deadline', 'answer_pleading_rule', 'discovery', 'jury_demand', 'fee_waiver', 'appeal_deadline', 'summary_judgment'].includes(key);
          if (isAdmin) return !['answer_deadline', 'answer_pleading_rule', 'discovery', 'jury_demand', 'appeal_deadline', 'summary_judgment'].includes(key);
          return true;
        })
        .map(
          ([key, spec]) => `
          <div class="card">
            <h4>${esc(key.replace(/_/g, ' ').toUpperCase())} <span class="tag ${spec.citation.includes('NOT SOURCED') ? 'blocked' : 'info'}">${esc(spec.citation)}</span></h4>
            <p>${esc(spec.text)}</p>
          </div>
        `,
        )
        .join('')}
    `;
  }

  if (roomId === 'podium_vault') {
    if (tab === 'edu') {
      return `
        <div class="callout">${es
          ? '<strong>Doble Huella Digital (Navegador + Servidor):</strong> Cada archivo que sueltas recibe una huella digital (SHA-256) en tu dispositivo antes de subirlo y otra en el servidor — si algo cambia aunque sea una letra, salta la alerta de inmediato.'
          : '<strong>Double Digital Fingerprint (Plain English):</strong> Every file you drop gets a unique math fingerprint (SHA-256) right inside your browser AND again on the server. Think of it like a tamper-evident seal — if a single byte changes, you know instantly.'}</div>
        <div class="card">
          <h4>${es ? 'Correos (.eml), Carpetas .zip y Matriz de Pruebas' : 'Emails (.eml), .zip Auto-Split &amp; Exhibit Matrix'}</h4>
          <p>${es
            ? 'Suelta un correo <code>.eml</code> para sellar el mensaje y extraer cada archivo adjunto por separado. Usa el botón <strong>📊 Matriz</strong> para ver en una tabla qué anexos tienen fecha, a qué salas están conectados y cuáles faltan.'
            : 'Drop an <code>.eml</code> email to seal the message AND automatically pull out every PDF or photo attachment into its own Exhibit Tag. Switch to <strong>📊 Exhibit Matrix</strong> anytime to spot missing dates or unlinked files in one glance.'}</p>
        </div>
        <div class="card">
          <h4>${es ? 'Transcripción y Lectura de Capturas 100% Local ($0)' : '100% In-Browser Auto-Transcribe &amp; Screenshot Reader'}</h4>
          <p>${es
            ? 'Toca <strong>📝 Transcribir</strong> en videos/audios o <strong>🔤 Leer Texto (OCR)</strong> en capturas. Todo corre dentro de tu propio navegador sin subir videos gigantes a la nube. El borrador se vincula automáticamente a tu Carpeta de Juicio para que lo revises palabra por palabra.'
            : 'Click <strong>📝 Auto-Transcribe</strong> on any audio/video or <strong>🔤 Read Text (OCR)</strong> on any screenshot. It runs 100% inside your own browser (works even on big 10-minute videos!), seals a clearly marked DRAFT copy, and links it straight into your Trial Binder.'}</p>
        </div>
        <div class="card">
          <h4>${es ? 'Etiquetas Automáticas para tu Carpeta' : 'Automatic Exhibit Tags (EX-001, EX-002...)'}</h4>
          <p>${es
            ? 'Sube tus archivos con sus nombres normales. Al compilar tu Carpeta de Juicio, CourtForge agrega etiquetas ordenadas (llamadas números Bates) en cada página para que el Juez salte directo a cualquier prueba.'
            : 'Drop files with normal everyday names. When you compile your Trial Binder, CourtForge automatically stamps clean page tags (courts call them "Bates numbers") so the Judge can flip straight to any proof.'}</p>
        </div>
      `;
    }

    const usageMap = buildExhibitUsageMap(caseData);
    const activeView = vaultOpts.viewMode;
    const activeFilter = vaultOpts.filter;
    const filteredItems = filterExhibits(caseData, usageMap, activeFilter);
    const noDateCnt = caseData.evidence_items.filter((e) => !(e.event_date || '').trim()).length;
    const unlinkedCnt = caseData.evidence_items.filter((e) => (usageMap.get(e.bates_number.toUpperCase()) || []).length === 0).length;
    const mediaCnt = caseData.evidence_items.filter(
      (e) => e.mime_type.startsWith('audio/') || e.mime_type.startsWith('video/') || e.mime_type.startsWith('image/'),
    ).length;
    const hashBadCnt = caseData.evidence_items.filter((e) => !e.hash_verified).length;

    return `
      ${captionStrip}
      ${safetyHtml}
      <div class="dropzone" id="drawer-drop">
        <div style="font-weight:700;color:var(--brass-bright);margin-bottom:3px">${es ? '+ Arrastra Archivos, Correos (.eml) o un .zip Aquí' : '+ Drop Files, Emails (.eml), or a .zip Bundle Here'}</div>
        <div style="font-size:11.5px;color:var(--muted)">PDFs, photos, screenshots, <strong>.eml emails (auto-extracts attachments)</strong>, <strong>.zip bundles (auto-separates)</strong>, audio &amp; video · Seals every file with SHA-256</div>
      </div>
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:8px">
        <div style="font-size:11px;text-transform:uppercase;letter-spacing:0.7px;color:var(--muted);font-weight:700">
          ${es ? 'Tus Archivos Sellados' : 'Your Sealed Case Files'} (${counts.evidence_sealed})
        </div>
        <div style="display:flex;gap:4px">
          <button class="${activeView === 'cards' ? 'btn-brass' : 'btn-ghost'}" style="padding:3px 9px;font-size:11px" data-vault-view="cards">📋 ${es ? 'Tarjetas' : 'Cards'}</button>
          <button class="${activeView === 'matrix' ? 'btn-brass' : 'btn-ghost'}" style="padding:3px 9px;font-size:11px" data-vault-view="matrix">📊 ${es ? 'Matriz de Pruebas' : 'Exhibit Matrix'}</button>
        </div>
      </div>
      ${
        caseData.evidence_items.length
          ? `<div style="display:flex;gap:5px;flex-wrap:wrap;margin-bottom:10px">
              <button class="chip ${activeFilter === 'all' ? 'active' : ''}" data-vault-filter="all">${es ? 'Todos' : 'All'} (${counts.evidence_sealed})</button>
              <button class="chip ${activeFilter === 'no_date' ? 'active' : ''}" data-vault-filter="no_date">${es ? 'Sin Fecha' : 'No Date'} (${noDateCnt})</button>
              <button class="chip ${activeFilter === 'unlinked' ? 'active' : ''}" data-vault-filter="unlinked">${es ? 'Sin Vincular' : 'Unlinked'} (${unlinkedCnt})</button>
              <button class="chip ${activeFilter === 'media' ? 'active' : ''}" data-vault-filter="media">${es ? 'Fotos/Video' : 'Media'} (${mediaCnt})</button>
              ${hashBadCnt > 0 ? `<button class="chip ${activeFilter === 'hash_issue' ? 'active' : ''}" data-vault-filter="hash_issue">⚠ Hash (${hashBadCnt})</button>` : ''}
            </div>`
          : ''
      }
      ${
        activeView === 'matrix'
          ? renderExhibitMatrixHtml(caseData, lang, activeFilter, false)
          : filteredItems.length
            ? filteredItems
                .map((e) => {
                  const isAv = e.mime_type.startsWith('audio/') || e.mime_type.startsWith('video/');
                  const isImg = e.mime_type.startsWith('image/');
                  const isTxt = e.mime_type.startsWith('text/') || e.filename.toLowerCase().endsWith('.txt');
                  const pairedTxItem =
                    isAv && e.linked_transcript_bates
                      ? caseData.evidence_items.find(
                          (o) =>
                            o.bates_number === e.linked_transcript_bates &&
                            (o.mime_type.startsWith('text/') || o.filename.toLowerCase().endsWith('.txt')),
                        )
                      : undefined;
                  return `
                <div class="ev-item" style="${e.hash_verified ? '' : 'border-color:var(--red);background:rgba(248,81,73,0.08)'}">
                  <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px">
                    <div style="font-weight:700;font-size:12.5px;min-width:0;overflow-wrap:anywhere">
                      ${esc(e.filename)} <span class="tag ok" style="margin-left:4px">${esc(e.bates_number)}</span>${e.hash_verified ? '' : ' <span class="tag only" style="margin-left:4px">⚠ HASH MISMATCH</span>'}
                    </div>
                    <div style="display:flex;gap:4px;flex-shrink:0;flex-wrap:wrap;justify-content:flex-end">
                      <button class="btn-ghost" style="padding:2px 7px;font-size:11px;white-space:nowrap" data-view-original="${esc(e.id)}" title="${es ? 'Abrir archivo original sin cambios' : 'Open untouched original sealed file'}">👁 ${es ? 'Ver Original' : 'View Original'}</button>
                      ${
                        isAv
                          ? `<button class="btn-brass" style="padding:2px 8px;font-size:11px;white-space:nowrap" data-auto-transcribe="${esc(e.id)}" title="${es ? 'Transcribir audio/video 100% en tu navegador y conectar a La Carpeta' : 'Transcribe audio/video locally with voice enhancement & feed Trial Binder'}">📝 ${es ? 'Auto-Transcribir' : 'Auto-Transcribe'}</button>`
                          : ''
                      }
                      ${
                        pairedTxItem
                          ? `<button class="btn-ghost" style="padding:2px 8px;font-size:11px;white-space:nowrap" data-edit-transcript="${esc(pairedTxItem.id)}" data-media-parent="${esc(e.id)}" title="${es ? 'Revisar y corregir la transcripción junto al video' : 'Review & fix transcript alongside your audio/video'}">✏ ${es ? 'Revisar Texto' : 'Review / Edit'}</button>`
                          : ''
                      }
                      ${
                        isTxt
                          ? `<button class="btn-ghost" style="padding:2px 8px;font-size:11px;white-space:nowrap" data-edit-transcript="${esc(e.id)}" title="${es ? 'Revisar y corregir texto sellado' : 'Review & correct this text transcript before court'}">✏ ${es ? 'Revisar / Editar' : 'Review / Edit'}</button>`
                          : ''
                      }
                      ${
                        isImg
                          ? `<button class="btn-brass" style="padding:2px 8px;font-size:11px;white-space:nowrap" data-auto-ocr="${esc(e.id)}" title="${es ? 'Leer texto de captura/foto 100% en tu navegador y conectar a La Carpeta' : 'Read screenshot/image text locally in your browser & feed Trial Binder'}">🔤 ${es ? 'Leer Texto (OCR)' : 'Read Text (OCR)'}</button>`
                          : ''
                      }
                      <button class="btn-ghost" style="padding:2px 7px;font-size:11px;white-space:nowrap" data-scan-evidence="${esc(e.id)}" title="Re-read dates, EXIF metadata, amounts & PII">🔍 ${es ? 'Releer' : 'Re-Read'}</button>
                      <button class="btn-ghost" style="padding:2px 7px;font-size:11px;white-space:nowrap" data-delete-evidence="${esc(e.id)}" title="Remove file">&times;</button>
                    </div>
                  </div>
                  <div style="font-size:11px;color:var(--muted);margin-top:2px">${esc(e.binder_tab)} · ${esc(e.event_date || '[NO DATE IN FILE]')} · ${(e.size_bytes / 1024).toFixed(1)} KB</div>
                  <div class="ev-hash" style="${e.hash_verified ? '' : 'color:#ff8c82;font-weight:700'}">SHA-256: ${esc(e.sha256_server.slice(0, 20))}...${esc(e.sha256_server.slice(-10))} · ${e.hash_verified ? 'VERIFIED' : '⚠ MISMATCH — RE-UPLOAD ORIGINAL BEFORE FILING'}</div>
                  <div style="display:flex;gap:6px;margin-top:6px;flex-wrap:wrap;align-items:center">
                    <select class="field" style="margin:0;width:auto;padding:2px 6px;font-size:11px" data-ev-status="${esc(e.id)}" title="Document Execution Status">
                      <option value="unclassified" ${e.doc_status === 'unclassified' ? 'selected' : ''}>Status: Unclassified</option>
                      <option value="draft" ${e.doc_status === 'draft' ? 'selected' : ''}>Unsigned Draft</option>
                      <option value="executed" ${e.doc_status === 'executed' ? 'selected' : ''}>Signed / Executed</option>
                      <option value="certified_copy" ${e.doc_status === 'certified_copy' ? 'selected' : ''}>Certified Copy</option>
                    </select>
                    <input class="field" type="date" style="margin:0;width:auto;padding:2px 6px;font-size:11px" data-ev-date="${esc(e.id)}" value="${esc(/^\d{4}-\d{2}-\d{2}$/.test(e.event_date || '') ? e.event_date : '')}" title="Set/Edit Exhibit Date" />
                    ${
                      isAv
                        ? `<select class="field" style="margin:0;width:auto;padding:2px 6px;font-size:11px" id="tx-qual-${esc(e.id)}" title="Local Whisper Accuracy Model (Voice Boost + WebGPU/WASM)">
                            <option value="small" selected>Accuracy: High (Whisper Small · Best)</option>
                            <option value="base">Accuracy: Balanced (Whisper Base · Faster)</option>
                            <option value="tiny">Accuracy: Quick Draft (Whisper Tiny)</option>
                          </select>
                          <select class="field" style="margin:0;width:auto;padding:2px 6px;font-size:11px" data-ev-transcript="${esc(e.id)}" title="Pair Written Transcript Exhibit">
                            <option value="">Pair Transcript: None</option>
                            ${caseData.evidence_items
                              .filter((o) => o.id !== e.id && !o.mime_type.startsWith('audio/') && !o.mime_type.startsWith('video/'))
                              .map(
                                (o) =>
                                  `<option value="${esc(o.bates_number)}" ${o.bates_number === e.linked_transcript_bates ? 'selected' : ''}>Transcript: ${esc(o.bates_number)} (${esc(o.filename.slice(0, 22))})</option>`,
                              )
                              .join('')}
                          </select>`
                        : ''
                    }
                  </div>
                  ${(() => {
                    if (!isAv) return '';
                    let tsArr: Array<{ time: string; note: string }> = [];
                    try {
                      tsArr = JSON.parse(e.media_timestamps_json || '[]');
                    } catch {
                      tsArr = [];
                    }
                    return `
                      <div style="margin-top:6px;padding:6px;border-radius:6px;background:rgba(0,0,0,0.22);font-size:11px">
                        <div style="color:var(--brass-bright);font-weight:700;margin-bottom:4px">Timestamps (${tsArr.length})</div>
                        ${tsArr.map((t, idx) => `<div style="display:flex;justify-content:space-between;align-items:center;gap:6px;margin-bottom:2px"><span>• <span class="mono">[${esc(t.time)}]</span> ${esc(t.note)}</span><button class="btn-ghost" style="padding:0 5px;font-size:10px" data-del-ts="${esc(e.id)}" data-ts-idx="${idx}" title="Remove timestamp">&times;</button></div>`).join('')}
                        <div style="display:flex;gap:4px;margin-top:5px">
                          <input class="field" id="ts-time-${esc(e.id)}" placeholder="02:14" style="margin:0;width:62px;padding:2px 5px;font-size:11px" />
                          <input class="field" id="ts-note-${esc(e.id)}" placeholder="Timestamp note..." style="margin:0;flex:1;padding:2px 5px;font-size:11px" />
                          <button class="btn-ghost" style="padding:2px 7px;font-size:11px;white-space:nowrap" data-add-ts="${esc(e.id)}">+ Pin</button>
                        </div>
                      </div>
                    `;
                  })()}
                  <div id="media-ai-out-${esc(e.id)}" style="margin-top:6px"></div>
                  <div id="scan-out-${esc(e.id)}" style="margin-top:6px"></div>
                </div>
              `;
                })
                .join('')
            : `<div class="card"><p style="color:var(--muted)">${
                caseData.evidence_items.length
                  ? es
                    ? 'Ningún archivo coincide con este filtro.'
                    : 'No exhibits match this filter.'
                  : '0 files added yet. Drop your first summons, receipt, email (.eml), photo, video, or .zip bundle above — CourtForge will read it automatically and suggest updates with 1 click.'
              }</p></div>`
      }
      <div class="card" style="margin-top:10px">
        <h4>Exhibit Matrix &amp; Workspace Reset</h4>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <button class="btn-ghost" data-draft="exhibit_list">Download Exhibit Matrix (.docx)</button>
          <button class="btn-ghost" data-action="reset-blank">Clear &amp; Reset Blank Workspace</button>
        </div>
      </div>
    `;
  }

  // Center Podium: THE BINDER
  const evPts = Math.min(counts.evidence_sealed * 4, 20);
  const elPts = Math.min(counts.claim_elements_proven * 4, 12);
  const tlPts = Math.min(counts.timeline_events * 2, 8);
  const cfPts = Math.min(counts.conflicts_logged * 2, 4);
  const filedPts = caseData.answer_filed ? 4 : 0;
  const effectiveBinderTpl =
    proc.id === 'business_litigation' && caseData.party_role === 'plaintiff'
      ? 'original_petition'
      : proc.primary_template;

  if (tab === 'edu') {
    return `
      <div class="callout">${es
        ? '<strong>La Carpeta Central (En Fácil):</strong> Junta todas tus salas en una sola Carpeta de Juicio PDF clicable y borradores Word listos para revisar.'
        : '<strong>The Center Podium (Plain English):</strong> Pulls all 10 rooms into one neat, clickable Trial Binder PDF and clean Word drafts ready for your review.'}</div>
      <div class="card">
        <h4>${es ? '¿Por qué el Medidor va de 40 a 90 (y nunca 100)?' : 'How Your 40–90 Folder Meter Is Calculated'}</h4>
        <p>${es
          ? 'Tu medidor mide únicamente qué tan organizada está tu carpeta — NUNCA predice cómo decidirá un Juez. Empieza en 42 y suma hasta 90: +4 por archivo sellado (máx. +20), +4 por punto probado (máx. +12), +2 por fecha en línea de tiempo (máx. +8), +2 por conflicto aceptado (máx. +4) y +4 al presentar tu escrito inicial.'
          : 'Your meter measures how organized your folder is — NEVER whether you will win in court. Every clean desk starts at 42 and can climb to 90: Base (42) + Sealed Files (+4 each, max +20) + Proven Claim Links (+4 each, max +12) + Timeline Dates (+2 each, max +8) + Accepted Conflicts (+2 each, max +4) + Opening Paper Filed (+4).'}</p>
      </div>
    `;
  }

  return `
    ${captionStrip}
    ${safetyHtml}
    <div class="card" style="border-color:var(--border-brass)">
      <h4>${es ? 'Medidor de Organización (40–90)' : 'Folder Readiness Meter (40–90)'} <span class="tag req">${counts.readiness_score} / 90 (${es ? 'Solo Organización' : 'Display-Only'})</span></h4>
      <p><strong>${counts.evidence_sealed} sealed files</strong> · <strong>${esc(c.short)}</strong> · ${esc(counts.conflicts_summary_line)} · ${counts.claim_elements_proven}/${counts.claim_elements_total} claim elements proven.</p>
      <div class="mono" style="font-size:11px;color:var(--brass-bright);margin:6px 0;padding:6px 8px;border-radius:6px;background:rgba(0,0,0,0.22)">
        Base 42 + Files +${evPts}/20 + Proof Links +${elPts}/12 + Timeline +${tlPts}/8 + Conflicts +${cfPts}/4 + Opening Filed +${filedPts}/4 = <strong>${counts.readiness_score}/90</strong>
      </div>
      <p style="font-size:11.5px;color:var(--muted)">${esc(r.disclaimer)}</p>
    </div>
    <div class="card">
      <h4>${es ? 'Compilar Carpeta de Juicio (PDF con Bates)' : 'Compile Courtroom Trial Binder (Auto-Numbered PDF)'} <span class="tag ok">$0 Free Beta · Unlimited</span></h4>
      <p>Automatically compiles a complete Trial Binder with <strong>Sidebar PDF Bookmarks</strong>, clickable Master Index links, <strong>Plotted Timeline</strong>, <strong>Table of Authorities</strong>, Bates footers, and a SHA-256 Chain-of-Custody Manifest.</p>
      <div style="display:flex;gap:8px;margin-top:10px;flex-wrap:wrap">
        <button class="btn-brass" data-action="compile-binder">${es ? 'Descargar Carpeta PDF con Bates' : 'Download Clickable Bates PDF'}</button>
        ${
          caseData.judgment_entered
            ? `<button class="btn-ghost" data-draft="notice_of_appeal">${es ? 'Descargar Aviso de Apelación (.docx)' : 'Download Notice of Appeal (.docx)'}</button>`
            : `<button class="btn-ghost" data-draft="${esc(effectiveBinderTpl)}">${es ? 'Descargar Borrador Principal (.docx)' : 'Download Primary Draft (.docx)'}</button>`
        }
      </div>
    </div>
    <div class="card">
      <h4>Statutory Deadlines (Single Source · Served ${esc(truth.served_date_display)})</h4>
      ${truth.deadlines
        .map(
          (d) => `<p style="margin-bottom:8px">• <strong>${esc(d.title)}</strong><br>
            <span class="mono" style="color:${d.completed ? '#7ee787' : d.is_overdue ? '#ff8c82' : 'var(--brass-bright)'}">${esc(d.display_label)}</span><br>
            <span style="font-size:11px;color:var(--muted)">${esc(d.rule_citation)} · ${esc(d.basis_label)}</span></p>`,
        )
        .join('')}
      <div style="margin-top:8px">
        <button class="btn-ghost" data-action="download-ics">📅 Export Calendar Alerts (.ics)</button>
      </div>
    </div>
    <div class="card" style="border-color:rgba(88,166,255,0.45)">
      <h4>Privacy &amp; Data Control <span class="tag ok">Zero AI Training</span></h4>
      <p style="font-size:12px;color:var(--muted)">Private to your workspace · Never shared publicly · Never used to train AI models. Your original sealed vault files stay untouched even when generating redacted e-filing copies.</p>
      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:8px">
        <button class="btn-brass" data-action="download-archive">📦 Download Portable Case Archive (.zip)</button>
        <button class="btn-ghost" data-action="reset-blank">🗑 Permanently Wipe All Data</button>
      </div>
    </div>
    <div class="card" style="border-color:var(--border-brass)">
      <h4>Pre-Filing Completeness Audit <span class="tag ok">100% Deterministic</span></h4>
      <p style="font-size:12px;color:var(--muted)">Scans your case caption, dates, exhibits, and milestones to flag every remaining <code>[MISSING: ...]</code> slot before you compile or file.</p>
      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:8px">
        <button class="btn-brass" data-action="audit-missing">🔎 Audit Missing Fields</button>
      </div>
      <div id="ai-helper-output" style="margin-top:10px"></div>
    </div>
    <div class="card" style="border-color:rgba(63,185,80,0.4)">
      <h4>Truth &amp; Consistency Gate <span class="tag ok">✓ ${truth.consistency.checks_run}/${truth.consistency.checks_run} Passed</span></h4>
      <p class="mono" style="color:var(--muted);margin-bottom:6px">As of ${esc(truth.as_of_date_display)} · Canonical Hash #${esc(truth.consistency.truth_hash)}</p>
      ${truth.consistency.invariants.map((inv) => `<div style="font-size:11.5px;color:#c7d2df">✓ ${esc(inv)}</div>`).join('')}
    </div>
  `;
}
