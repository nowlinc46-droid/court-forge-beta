/** Interactive Graph-Style Courthouse Map rendered inside the Center Podium (binder) drawer.
 * Displays the simplified 4-door Courthouse (User Recess Office, Law Library, Clerk's Window,
 * Courtroom) plus live prep nodes (Vault, Timeline/Graph, Deadlines, Discovery) as an
 * interactive SVG node-and-path flow graph — click any node to walk straight into that space.
 */
import type { CaseDetail, LanguageCode, RoomId } from '../api/client';

export interface MapGraphNode {
  id: string;
  targetRoom: RoomId | 'open_calendar_graph';
  x: number;
  y: number;
  icon: string;
  title: string;
  titleEs: string;
  statusText: string;
  tip: string;
  tipEs: string;
  tone: 'gold' | 'emerald' | 'blue' | 'amber' | 'danger' | 'muted';
  isMainDoor?: boolean;
  isCurrentFocus?: boolean;
}

export interface MapGraphEdge {
  from: string;
  to: string;
  active?: boolean;
  dashed?: boolean;
}

function esc(s: string): string {
  return String(s || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

export function renderCourthouseMapGraph(caseData: CaseDetail, lang: LanguageCode): string {
  const es = lang === 'es';
  const counts = caseData.truth.counts;
  const hasFiles = counts.evidence_sealed > 0;
  const answerFiled = Boolean(caseData.answer_filed);
  const overdueCount = counts.deadlines_overdue;

  const nodes: MapGraphNode[] = [
    {
      id: 'recess',
      targetRoom: 'judge',
      x: 108,
      y: 158,
      icon: '🖥️',
      title: 'User Recess Office',
      titleEs: 'Oficina de Receso',
      statusText: `${counts.evidence_sealed} In Safe · PC Hub`,
      tip: 'Your private 3D office — drag-and-drop PC monitor, recessed Wall Evidence Safe, Matrix Binder & Timeline Calendar.',
      tipEs: 'Tu oficina 3D privada — PC de carga, Caja Fuerte de Pruebas en pared, Carpeta Matriz y Calendario.',
      tone: hasFiles ? 'emerald' : 'gold',
      isMainDoor: true,
      isCurrentFocus: !hasFiles,
    },
    {
      id: 'vault',
      targetRoom: 'podium_vault',
      x: 274,
      y: 66,
      icon: '🔐',
      title: 'Evidence Safe',
      titleEs: 'Caja Fuerte',
      statusText: `${counts.evidence_sealed} Sealed Files`,
      tip: 'Wall Safe inside User Recess Office — unaltered sealed originals, Admissibility Plan, OCR, Portable Archive & Vault Security.',
      tipEs: 'Caja Fuerte en la Oficina de Receso — anexos sellados intactos, Plan de Admisibilidad, OCR y respaldo portátil.',
      tone: hasFiles ? 'emerald' : 'blue',
    },
    {
      id: 'calendar',
      targetRoom: 'open_calendar_graph',
      x: 274,
      y: 162,
      icon: '🕸️',
      title: 'Calendar & Graph',
      titleEs: 'Calendario y Grafo',
      statusText: `${counts.timeline_events} Dates · Obsidian`,
      tip: 'Interactive Month Calendar + floating Obsidian-style Case Node & Link Graph.',
      tipEs: 'Calendario mensual interactivo y grafo flotante de conexiones del caso.',
      tone: 'blue',
    },
    {
      id: 'deadlines',
      targetRoom: 'podium_deadlines',
      x: 274,
      y: 258,
      icon: '⏱',
      title: 'Deadlines',
      titleEs: 'Plazos',
      statusText: overdueCount > 0 ? `${overdueCount} Overdue` : `${counts.deadlines_open} Open`,
      tip: 'Rule-computed filing clocks anchored to your official served date.',
      tipEs: 'Relojes procesales calculados según tu fecha oficial de notificación.',
      tone: overdueCount > 0 ? 'danger' : 'amber',
    },
    {
      id: 'library',
      targetRoom: 'library',
      x: 454,
      y: 78,
      icon: '📚',
      title: 'Law Library',
      titleEs: 'Biblioteca Legal',
      statusText: '3D Books · Edu Theater',
      tip: '3D bookcase room with projection screen theater for plain-language Pro Se videos.',
      tipEs: 'Sala 3D con estanterías y pantalla de proyección de videos educativos.',
      tone: 'blue',
      isMainDoor: true,
    },
    {
      id: 'clerk',
      targetRoom: 'clerk',
      x: 454,
      y: 174,
      icon: '🪟',
      title: "Clerk's Window",
      titleEs: 'Ventanilla Secretaría',
      statusText: answerFiled ? '✓ Filed · 3D Desk' : 'Active · e-File Desk',
      tip: '3D Clerk Workstation with letter-size stepped Edu folders for zero-rejection e-filing.',
      tipEs: 'Estación 3D de Secretaría con guías visuales para presentar sin rechazos.',
      tone: answerFiled ? 'emerald' : 'gold',
      isMainDoor: true,
      isCurrentFocus: hasFiles && !answerFiled,
    },
    {
      id: 'discovery',
      targetRoom: 'podium_discovery',
      x: 454,
      y: 266,
      icon: '🔎',
      title: 'Discovery & Conflicts',
      titleEs: 'Conflictos',
      statusText: `${counts.conflicts_logged} Logged`,
      tip: 'Review document contradictions and organize discovery requests before hearing day.',
      tipEs: 'Revisa contradicciones entre documentos antes de tu audiencia.',
      tone: counts.conflicts_pending > 0 ? 'amber' : 'blue',
    },
    {
      id: 'courtroom',
      targetRoom: 'courtroom',
      x: 626,
      y: 174,
      icon: '⚖️',
      title: 'Courtroom',
      titleEs: 'Sala de Audiencias',
      statusText: answerFiled ? 'Ready · Hearing Hall' : 'Court ID & Trial Prep',
      tip: 'Court & Presiding Judge profile, standing orders, courtroom decorum, and trial binder rehearsal.',
      tipEs: 'Perfil del tribunal y juez, decoro en sala y preparación para audiencia.',
      tone: answerFiled ? 'emerald' : 'muted',
      isMainDoor: true,
      isCurrentFocus: answerFiled,
    },
  ];

  const edges: MapGraphEdge[] = [
    { from: 'recess', to: 'vault', active: hasFiles },
    { from: 'recess', to: 'calendar', active: true },
    { from: 'recess', to: 'deadlines', active: true },
    { from: 'vault', to: 'library', dashed: true },
    { from: 'vault', to: 'clerk', active: hasFiles },
    { from: 'calendar', to: 'clerk', active: hasFiles },
    { from: 'deadlines', to: 'clerk', active: true },
    { from: 'deadlines', to: 'discovery', dashed: true },
    { from: 'library', to: 'clerk', dashed: true },
    { from: 'library', to: 'courtroom', dashed: true },
    { from: 'clerk', to: 'courtroom', active: answerFiled },
    { from: 'discovery', to: 'courtroom', active: counts.conflicts_logged > 0, dashed: !answerFiled },
  ];

  const byId = new Map(nodes.map((n) => [n.id, n]));
  const toneStroke: Record<MapGraphNode['tone'], string> = {
    gold: '#f0ca78',
    emerald: '#4ade80',
    blue: '#58a6ff',
    amber: '#f59e0b',
    danger: '#f85149',
    muted: '#64748b',
  };

  const edgeSvg = edges
    .map((e) => {
      const a = byId.get(e.from);
      const b = byId.get(e.to);
      if (!a || !b) return '';
      const mx = (a.x + b.x) / 2;
      const d = `M ${a.x} ${a.y} C ${mx} ${a.y}, ${mx} ${b.y}, ${b.x} ${b.y}`;
      const cls = `cmap-edge${e.active ? ' active' : ''}${e.dashed ? ' dashed' : ''}`;
      return `<path class="${cls}" data-edge-from="${e.from}" data-edge-to="${e.to}" d="${d}" />`;
    })
    .join('');

  const nodeSvg = nodes
    .map((n) => {
      const stroke = toneStroke[n.tone];
      const w = n.isMainDoor ? 132 : 118;
      const h = n.isMainDoor ? 56 : 48;
      const rx = n.x - w / 2;
      const ry = n.y - h / 2;
      const lbl = es ? n.titleEs : n.title;
      const tip = es ? n.tipEs : n.tip;
      const openAttr =
        n.targetRoom === 'open_calendar_graph'
          ? 'data-open-calendar-graph="1"'
          : `data-open-room="${n.targetRoom}"`;

      return `
        <g class="cmap-node${n.isCurrentFocus ? ' focus' : ''}${n.isMainDoor ? ' main-door' : ''}"
           data-map-node="${n.id}"
           data-map-tip="${esc(tip)}"
           ${openAttr}
           role="button"
           tabindex="0"
           aria-label="${esc(lbl)} — ${esc(n.statusText)}">
          ${
            n.isCurrentFocus
              ? `<rect x="${rx - 4}" y="${ry - 4}" width="${w + 8}" height="${h + 8}" rx="13" fill="none" stroke="${stroke}" stroke-opacity="0.45" stroke-width="2" />`
              : ''
          }
          <rect x="${rx}" y="${ry}" width="${w}" height="${h}" rx="10"
                fill="${n.isMainDoor ? '#152134' : '#101826'}"
                stroke="${stroke}" stroke-width="${n.isMainDoor ? '2' : '1.4'}" />
          <circle cx="${rx + 12}" cy="${ry + 13}" r="3.6" fill="${stroke}" />
          <text x="${n.x + 4}" y="${n.y - 4}" text-anchor="middle" fill="#ffffff" font-size="${n.isMainDoor ? '11.5' : '10.8'}" font-weight="700" font-family="system-ui, sans-serif">${n.icon} ${esc(lbl)}</text>
          <text x="${n.x}" y="${n.y + 13}" text-anchor="middle" fill="${stroke}" font-size="9.2" font-family="ui-monospace, monospace" font-weight="600">${esc(n.statusText.slice(0, 22))}</text>
        </g>
      `;
    })
    .join('');

  return `
    <div class="card" style="border-color:var(--border-brass);padding:12px">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:8px">
        <h4 style="margin:0">🗺️ ${es ? 'Mapa Interactivo del Tribunal (Grafo de Salas)' : 'Courthouse Map — Interactive Room & Stage Graph'}</h4>
        <span class="tag ok" style="font-size:10px">${es ? '4 Puertas · Clic en Cualquier Nodo' : '4 Lobby Doors · Click Any Node'}</span>
      </div>
      <div class="cmap-wrap">
        <svg class="cmap-svg" viewBox="0 0 720 326" preserveAspectRatio="xMidYMid meet" aria-label="Interactive Courthouse Map Graph">
          <defs>
            <radialGradient id="cmap-bg" cx="50%" cy="50%" r="65%">
              <stop offset="0%" stop-color="#131e30" />
              <stop offset="100%" stop-color="#090e18" />
            </radialGradient>
          </defs>
          <rect x="0" y="0" width="720" height="326" rx="10" fill="url(#cmap-bg)" />
          <!-- Stage Column Guides -->
          <text x="108" y="22" text-anchor="middle" fill="#64748b" font-size="9.5" font-weight="700" font-family="ui-monospace, monospace">1. YOUR SPACE</text>
          <text x="274" y="22" text-anchor="middle" fill="#64748b" font-size="9.5" font-weight="700" font-family="ui-monospace, monospace">2. ORGANIZE</text>
          <text x="454" y="22" text-anchor="middle" fill="#64748b" font-size="9.5" font-weight="700" font-family="ui-monospace, monospace">3. LEARN &amp; FILE</text>
          <text x="626" y="22" text-anchor="middle" fill="#64748b" font-size="9.5" font-weight="700" font-family="ui-monospace, monospace">4. HEARING</text>
          ${edgeSvg}
          ${nodeSvg}
        </svg>
      </div>
      <div class="cmap-tip-bar" id="cmap-tip-bar">
        ${es ? 'Pasa el cursor sobre cualquier nodo para ver su función — haz clic para entrar directamente.' : 'Hover any node to highlight its path — click any node to walk straight into that room.'}
      </div>
    </div>
  `;
}
