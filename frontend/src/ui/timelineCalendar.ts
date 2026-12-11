/** Interactive Timeline Calendar opened from the User Recess Office wall calendar.
 * Combines a clickable monthly calendar grid with a synchronized chronological
 * case timeline & court deadline explorer + 1-click "+ Add Event on Date" form.
 */
import type { CaseDetail, LanguageCode } from '../api/client';

export interface CalendarEntry {
  id: string;
  dateIso: string; // YYYY-MM-DD
  kind: 'event' | 'deadline' | 'served';
  title: string;
  subtitle: string;
  badge: string;
  severity: 'ok' | 'info' | 'req' | 'danger';
  linkedBates?: string;
}

export interface TimelineCalendarState {
  year: number;
  month: number; // 0-11
  selectedDate: string; // YYYY-MM-DD
  filter: 'all' | 'events' | 'deadlines';
}

function maskPreviewPii(s: string): string {
  return String(s || '')
    .replace(/\b\d{3}-\d{2}-\d{4}\b/g, 'XXX-XX-XXXX')
    .replace(/\b\d{10,16}\b/g, (m) => `XXXX-${m.slice(-4)}`);
}

function esc(s: string): string {
  return maskPreviewPii(s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

const MONTH_LOOKUP: Record<string, string> = {
  jan: '01', january: '01',
  feb: '02', february: '02',
  mar: '03', march: '03',
  apr: '04', april: '04',
  may: '05',
  jun: '06', june: '06',
  jul: '07', july: '07',
  aug: '08', august: '08',
  sep: '09', sept: '09', september: '09',
  oct: '10', october: '10',
  nov: '11', november: '11',
  dec: '12', december: '12',
};

export function normalizeIsoDate(raw: string | null | undefined): string | null {
  if (!raw) return null;
  const trimmed = raw.trim();
  const iso = trimmed.match(/(\d{4})[-/](\d{1,2})[-/](\d{1,2})/);
  if (iso) {
    const mm = iso[2].padStart(2, '0');
    const dd = iso[3].padStart(2, '0');
    if (Number(mm) >= 1 && Number(mm) <= 12 && Number(dd) >= 1 && Number(dd) <= 31) {
      return `${iso[1]}-${mm}-${dd}`;
    }
  }
  const us = trimmed.match(/\b(\d{1,2})[-/](\d{1,2})[-/](\d{2,4})\b/);
  if (us) {
    const yr = us[3].length === 2 ? `20${us[3]}` : us[3];
    const mm = us[1].padStart(2, '0');
    const dd = us[2].padStart(2, '0');
    if (Number(mm) >= 1 && Number(mm) <= 12 && Number(dd) >= 1 && Number(dd) <= 31) {
      return `${yr}-${mm}-${dd}`;
    }
  }
  const named = trimmed.match(/\b([A-Za-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b/i);
  if (named) {
    const mm = MONTH_LOOKUP[named[1].toLowerCase()];
    const dd = named[2].padStart(2, '0');
    if (mm && Number(dd) >= 1 && Number(dd) <= 31) {
      return `${named[3]}-${mm}-${dd}`;
    }
  }
  return null;
}

export function extractCalendarEntries(caseData: CaseDetail): CalendarEntry[] {
  const entries: CalendarEntry[] = [];
  const seenKeys = new Set<string>();

  // 1. Served / anchor date
  const servedIso = normalizeIsoDate(caseData.truth?.served_date_iso);
  if (servedIso) {
    entries.push({
      id: 'anchor_served',
      dateIso: servedIso,
      kind: 'served',
      title: 'Date Served / Case Clock Anchor',
      subtitle: `Official starting date used to compute ${caseData.cartridge.short} deadlines.`,
      badge: 'ANCHOR',
      severity: 'info',
    });
  }

  // 2. Court Deadlines
  for (const dl of caseData.truth?.deadlines || []) {
    const iso = normalizeIsoDate(dl.due_date_iso);
    if (!iso) continue;
    const sev: CalendarEntry['severity'] = dl.completed
      ? 'ok'
      : dl.status === 'OVERDUE'
        ? 'danger'
        : dl.status === 'DUE_SOON'
          ? 'req'
          : 'info';
    entries.push({
      id: `dl_${dl.id}`,
      dateIso: iso,
      kind: 'deadline',
      title: dl.title,
      subtitle: `${dl.display_label}${dl.rule_citation ? ` · ${dl.rule_citation}` : ''}`,
      badge: dl.completed ? 'DONE' : dl.status,
      severity: sev,
    });
  }

  // 3. Confirmed Plotted Timeline Events (directly mapped 1:1 from timeline_events!)
  for (const ev of caseData.timeline_events || []) {
    const iso = normalizeIsoDate(ev.event_date);
    if (!iso) continue;
    seenKeys.add(`${iso}|${(ev.linked_bates || '').toUpperCase()}`);
    entries.push({
      id: `ev_${ev.id}`,
      dateIso: iso,
      kind: 'event',
      title: ev.title,
      subtitle: ev.description || 'Logged case event',
      badge: ev.linked_bates ? ev.linked_bates : 'EVENT',
      severity: 'info',
      linkedBates: ev.linked_bates || '',
    });
  }

  // 4. Dated Sealed Exhibits (if an exhibit carries a date not already plotted in timeline_events)
  for (const item of caseData.evidence_items || []) {
    const iso = normalizeIsoDate(item.event_date);
    if (!iso) continue;
    const key = `${iso}|${item.bates_number.toUpperCase()}`;
    if (seenKeys.has(key)) continue;
    seenKeys.add(key);
    entries.push({
      id: `exdate_${item.id}`,
      dateIso: iso,
      kind: 'event',
      title: `${item.bates_number} · ${item.filename}`,
      subtitle: item.summary || 'Sealed exhibit date',
      badge: item.bates_number,
      severity: 'ok',
      linkedBates: item.bates_number,
    });
  }

  // 5. Auto-Extracted Document Dates (matrix_summary.proposed_dates -> visible immediately!)
  for (const pd of caseData.matrix_summary?.proposed_dates || []) {
    if (pd.status === 'rejected') continue;
    const iso = normalizeIsoDate(pd.value_text);
    if (!iso) continue;
    const key = `${iso}|${(pd.bates_number || '').toUpperCase()}`;
    if (seenKeys.has(key)) continue;
    seenKeys.add(key);
    entries.push({
      id: `pd_${pd.id}`,
      dateIso: iso,
      kind: 'event',
      title: `Detected Date (${pd.bates_number})`,
      subtitle: pd.context_snippet || `Extracted from ${pd.bates_number}`,
      badge: `AUTO · ${pd.bates_number}`,
      severity: 'info',
      linkedBates: pd.bates_number,
    });
  }

  entries.sort((a, b) => a.dateIso.localeCompare(b.dateIso) || a.kind.localeCompare(b.kind));
  return entries;
}

export function buildInitialCalendarState(caseData: CaseDetail): TimelineCalendarState {
  const entries = extractCalendarEntries(caseData);
  const today = new Date();
  const todayIso = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(today.getDate()).padStart(2, '0')}`;

  // Prefer first open deadline or most recent case timeline entry so user immediately sees case dates
  const preferred =
    entries.find((e) => e.kind === 'deadline' && e.severity !== 'ok') ||
    entries[entries.length - 1];

  const anchorIso = preferred?.dateIso || todayIso;
  const [yStr, mStr] = anchorIso.split('-');
  return {
    year: Number(yStr) || today.getFullYear(),
    month: Math.max(0, Math.min(11, (Number(mStr) || today.getMonth() + 1) - 1)),
    selectedDate: anchorIso,
    filter: 'all',
  };
}

const MONTH_NAMES_EN = [
  'January', 'February', 'March', 'April', 'May', 'June',
  'July', 'August', 'September', 'October', 'November', 'December',
];
const MONTH_NAMES_ES = [
  'Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo', 'Junio',
  'Julio', 'Agosto', 'Septiembre', 'Octubre', 'Noviembre', 'Diciembre',
];
const DAY_HEADS_EN = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
const DAY_HEADS_ES = ['Dom', 'Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb'];

export function renderInteractiveTimelineCalendar(
  caseData: CaseDetail,
  state: TimelineCalendarState,
  lang: LanguageCode,
): string {
  const es = lang === 'es';
  const allEntries = extractCalendarEntries(caseData);
  const filteredEntries = allEntries.filter((e) => {
    if (state.filter === 'events') return e.kind === 'event' || e.kind === 'served';
    if (state.filter === 'deadlines') return e.kind === 'deadline';
    return true;
  });

  const byDate = new Map<string, CalendarEntry[]>();
  for (const e of filteredEntries) {
    const arr = byDate.get(e.dateIso) || [];
    arr.push(e);
    byDate.set(e.dateIso, arr);
  }

  const today = new Date();
  const todayIso = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(today.getDate()).padStart(2, '0')}`;

  const firstOfMonth = new Date(state.year, state.month, 1);
  const startDow = firstOfMonth.getDay();
  const daysInMonth = new Date(state.year, state.month + 1, 0).getDate();
  const monthLabel = `${(es ? MONTH_NAMES_ES : MONTH_NAMES_EN)[state.month]} ${state.year}`;
  const dayHeads = es ? DAY_HEADS_ES : DAY_HEADS_EN;

  // Build 42-slot calendar cells (leading blanks + days of month)
  const cells: string[] = [];
  for (let i = 0; i < startDow; i++) {
    cells.push('<div class="tcal-cell empty"></div>');
  }
  for (let day = 1; day <= daysInMonth; day++) {
    const iso = `${state.year}-${String(state.month + 1).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
    const dayItems = byDate.get(iso) || [];
    const hasDeadline = dayItems.some((d) => d.kind === 'deadline');
    const hasDanger = dayItems.some((d) => d.severity === 'danger');
    const hasEvent = dayItems.some((d) => d.kind === 'event' || d.kind === 'served');
    const isSel = iso === state.selectedDate;
    const isToday = iso === todayIso;

    const cls = [
      'tcal-cell',
      isSel ? 'selected' : '',
      isToday ? 'today' : '',
      dayItems.length > 0 ? 'has-items' : '',
      hasDanger ? 'has-danger' : hasDeadline ? 'has-deadline' : '',
    ]
      .filter(Boolean)
      .join(' ');

    const dots = [
      hasDeadline ? `<span class="tcal-dot ${hasDanger ? 'danger' : 'req'}" title="Court Deadline"></span>` : '',
      hasEvent ? '<span class="tcal-dot info" title="Timeline Event"></span>' : '',
    ].join('');

    const preview = dayItems[0]
      ? `<div class="tcal-mini-lbl">${esc(dayItems[0].title.slice(0, 14))}</div>`
      : '';

    cells.push(`
      <button type="button" class="${cls}" data-tcal-day="${iso}">
        <div class="tcal-day-top">
          <span class="tcal-day-num">${day}</span>
          <span class="tcal-dots">${dots}</span>
        </div>
        ${preview}
      </button>
    `);
  }

  const selectedItems = byDate.get(state.selectedDate) || [];
  const batesOptions = [
    `<option value="">${es ? '-- Sin anexo vinculado (opcional) --' : '-- No linked exhibit (optional) --'}</option>`,
    ...(caseData.evidence_items || []).map(
      (ev) => `<option value="${esc(ev.bates_number)}">${esc(ev.bates_number)} · ${esc(ev.filename.slice(0, 34))}</option>`,
    ),
  ].join('');

  return `
    <div class="tcal-layout">
      <!-- LEFT: Interactive Monthly Calendar Grid -->
      <div class="tcal-main">
        <div class="tcal-toolbar">
          <div style="display:flex;align-items:center;gap:6px">
            <button type="button" class="btn-ghost" data-tcal-nav="prev" style="padding:4px 10px">◀</button>
            <strong class="tcal-month-title">${esc(monthLabel)}</strong>
            <button type="button" class="btn-ghost" data-tcal-nav="next" style="padding:4px 10px">▶</button>
            <button type="button" class="btn-ghost" data-tcal-nav="today" style="padding:4px 9px;font-size:11px">${es ? 'Hoy' : 'Today'}</button>
          </div>
          <div style="display:flex;align-items:center;gap:5px;flex-wrap:wrap">
            <button type="button" class="chip ${state.filter === 'all' ? 'active' : ''}" data-tcal-filter="all">${es ? 'Todo' : 'All'} (${allEntries.length})</button>
            <button type="button" class="chip ${state.filter === 'events' ? 'active' : ''}" data-tcal-filter="events">🔵 ${es ? 'Hechos' : 'Events'}</button>
            <button type="button" class="chip ${state.filter === 'deadlines' ? 'active' : ''}" data-tcal-filter="deadlines">🟠 ${es ? 'Plazos' : 'Deadlines'}</button>
          </div>
        </div>

        <div class="tcal-dow-row">
          ${dayHeads.map((d) => `<div class="tcal-dow">${d}</div>`).join('')}
        </div>
        <div class="tcal-grid">
          ${cells.join('')}
        </div>

        <div class="tcal-legend">
          <span><i class="tcal-dot info"></i> ${es ? 'Evento / Hecho del Caso' : 'Case Timeline Event'}</span>
          <span><i class="tcal-dot req"></i> ${es ? 'Plazo Judicial' : 'Court Deadline'}</span>
          <span><i class="tcal-dot danger"></i> ${es ? 'Vencido / Urgente' : 'Overdue / Urgent'}</span>
        </div>

        <!-- Selected Day Detail + Add Event Form -->
        <div class="card" style="margin-top:12px">
          <h4 style="display:flex;justify-content:space-between;align-items:center">
            <span>📅 ${es ? 'Fecha Seleccionada' : 'Selected Date'}: <code>${esc(state.selectedDate)}</code></span>
            <span class="tag info">${selectedItems.length} ${es ? 'registros' : selectedItems.length === 1 ? 'item' : 'items'}</span>
          </h4>
          ${
            selectedItems.length
              ? selectedItems
                  .map(
                    (it) => `
                <div class="tcal-day-item">
                  <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap">
                    <strong>${esc(it.title)}</strong>
                    <span class="tag ${it.severity === 'danger' ? 'req' : it.severity}">${esc(it.badge)}</span>
                  </div>
                  <div style="font-size:12px;color:var(--muted);margin-top:3px">${esc(it.subtitle)}</div>
                </div>`,
                  )
                  .join('')
              : `<p style="font-size:12px;color:var(--muted);margin:4px 0 8px">${es ? 'No hay eventos registrados en esta fecha todavía. Agrega uno abajo.' : 'No timeline events logged on this date yet. Add one below.'}</p>`
          }
          <div style="margin-top:10px;padding-top:10px;border-top:1px solid var(--border)">
            <div style="font-size:11px;font-weight:700;color:var(--brass-bright);text-transform:uppercase;letter-spacing:0.6px;margin-bottom:6px">
              + ${es ? 'Agregar Evento a Esta Fecha' : 'Add Timeline Event on'} ${esc(state.selectedDate)}
            </div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:6px">
              <input class="field" id="tcal-new-title" placeholder="${es ? 'Título (ej. Carta enviada, Audiencia)' : 'Event title (e.g., Notice sent, Hearing)'}" />
              <select class="field" id="tcal-new-bates">${batesOptions}</select>
            </div>
            <input class="field" id="tcal-new-desc" style="margin-top:6px" placeholder="${es ? 'Breve descripción objetiva (opcional)' : 'Brief factual note (optional)'}" />
            <div style="display:flex;justify-content:flex-end;margin-top:8px">
              <button type="button" class="btn-brass" id="tcal-add-btn" data-tcal-add-date="${esc(state.selectedDate)}">+ ${es ? 'Guardar en Línea de Tiempo' : 'Save to Case Timeline'}</button>
            </div>
          </div>
        </div>
      </div>

      <!-- RIGHT: Synchronized Chronological Case Timeline Strip -->
      <aside class="tcal-sidebar">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">
          <strong style="font-size:12px;color:var(--brass-bright);text-transform:uppercase;letter-spacing:0.7px">
            🕒 ${es ? 'Línea de Tiempo Cronológica' : 'Chronological Timeline'}
          </strong>
          <span style="font-size:11px;color:var(--muted)">${es ? 'Clic para saltar al mes' : 'Click any item to jump'}</span>
        </div>
        <div class="tcal-feed">
          ${
            filteredEntries.length
              ? filteredEntries
                  .map(
                    (it) => `
                <button type="button" class="tcal-feed-item ${it.dateIso === state.selectedDate ? 'active' : ''}" data-tcal-jump="${esc(it.dateIso)}">
                  <div style="display:flex;justify-content:space-between;align-items:center;gap:6px">
                    <span class="tcal-feed-date">${esc(it.dateIso)}</span>
                    <span class="tag ${it.severity === 'danger' ? 'req' : it.severity}" style="font-size:9.5px">${esc(it.badge)}</span>
                  </div>
                  <div class="tcal-feed-title">${esc(it.title)}</div>
                  <div class="tcal-feed-sub">${esc(it.subtitle.slice(0, 96))}</div>
                </button>`,
                  )
                  .join('')
              : `<div class="callout">${es ? 'Aún no hay fechas en el caso. Haz clic en cualquier día del calendario para agregar tu primer evento.' : 'No dated events yet. Click any day on the calendar to log your first event.'}</div>`
          }
        </div>
      </aside>
    </div>
  `;
}
