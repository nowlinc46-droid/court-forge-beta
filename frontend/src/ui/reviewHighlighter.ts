/**
 * Lightweight self-contained Review Highlighter, Pin-Note & Per-Aspect Walkthrough Checklist overlay.
 * Zero impact on core app logic: Browse mode leaves pointer-events: none; all marks & per-section
 * checkboxes/comments persist in localStorage and can be copied in one click to paste into chat.
 */

type ToolMode = 'browse' | 'yellow' | 'green' | 'red' | 'pin';
type AspectStatus = 'ok' | 'edit' | 'cut';

interface HlStroke {
  color: 'yellow' | 'green' | 'red';
  room: string;
  points: Array<[number, number]>;
}

interface ReviewPin {
  id: string;
  x: number;
  y: number;
  room: string;
  tag: 'discuss' | 'keep' | 'cut';
  text: string;
}

interface AspectReviewEntry {
  key: string;
  view: string;
  label: string;
  checked: boolean;
  status: AspectStatus;
  comment: string;
  updatedAt: number;
}

const STROKES_KEY = 'cf_app_review_strokes_v1';
const PINS_KEY = 'cf_app_review_pins_v1';
const WALKTHROUGH_KEY = 'cf_app_walkthrough_notes_v1';
const WALKTHROUGH_ON_KEY = 'cf_app_walkthrough_enabled_v1';

const COLORS: Record<'yellow' | 'green' | 'red', string> = {
  yellow: '#facc15',
  green: '#4ade80',
  red: '#f87171',
};

function escHtml(str: string): string {
  return String(str || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function detectCurrentViewLabel(targetEl?: Element | null): string {
  if (targetEl) {
    if (targetEl.closest('#matrix-graph-backdrop')) {
      const activeTab = document.querySelector('#matrix-graph-backdrop .mbinder-tab.active')?.textContent?.trim();
      return activeTab ? `3D Desk Binder Matrix (${activeTab})` : '3D Desk Binder Matrix';
    }
    if (targetEl.closest('#timeline-cal-backdrop')) {
      const tTitle = document.getElementById('tcal-modal-title')?.textContent?.trim();
      return tTitle || 'Wall Calendar & Standards Checklist';
    }
    if (targetEl.closest('#pc-intake-backdrop')) {
      return 'Desk PC Intake Interview';
    }
    if (targetEl.closest('#law-notebooks-backdrop')) {
      const nbTitle = document.getElementById('law-nb-title')?.textContent?.trim();
      return nbTitle ? `Law Library (${nbTitle})` : 'Law Library Notebooks & Catalog';
    }
    if (targetEl.closest('#lib-theater-backdrop')) {
      return 'Law Library Video Theater';
    }
    if (targetEl.closest('#tour-caption-bar')) {
      const stopBadge = document.getElementById('tour-stop-badge')?.textContent?.trim();
      return stopBadge ? `Courthouse Tour (${stopBadge})` : 'Courthouse Orientation Tour';
    }
    if (targetEl.closest('#interior-hud')) {
      const hTitle = document.getElementById('ihud-title')?.textContent?.trim();
      return hTitle ? `3D Interior HUD (${hTitle})` : '3D Interior HUD';
    }
    if (targetEl.closest('#rule-viewer-backdrop')) {
      const rvTitle = document.getElementById('rv-title')?.textContent?.trim();
      return rvTitle ? `Rule Viewer (${rvTitle})` : 'Verbatim Rule Viewer';
    }
    if (targetEl.closest('#orig-viewer-backdrop')) {
      const ovTitle = document.getElementById('ov-title')?.textContent?.trim();
      return ovTitle ? `Original Evidence Viewer (${ovTitle})` : 'Original Evidence Viewer';
    }
    if (targetEl.closest('#wizard-backdrop')) {
      const badge = document.getElementById('wiz-step-badge')?.textContent?.trim();
      return badge ? `Setup Wizard (${badge})` : 'Setup Wizard';
    }
    if (targetEl.closest('#roadmap-backdrop')) {
      return 'Read-Only Judicial Roadmap';
    }
    if (targetEl.closest('#intake-backdrop')) {
      return 'Intake Confirm Modal';
    }
    if (targetEl.closest('#workbench2d')) {
      return '2D Workbench';
    }
    if (targetEl.closest('#bottom-dock')) {
      return 'Bottom Courthouse Dock';
    }
    if (targetEl.closest('#desk-edu-drawer')) {
      const title = document.getElementById('desk-edu-title')?.textContent?.trim() || 'Desk Education';
      return `Clerk Desk Edu (${title})`;
    }
    if (targetEl.closest('#d-edu-rail')) {
      const title = document.getElementById('d-title')?.textContent?.trim() || 'Room';
      return `${title} [Education Rail]`;
    }
    if (targetEl.closest('#drawer')) {
      const title = document.getElementById('d-title')?.textContent?.trim() || 'Room';
      return `${title} [Workspace]`;
    }
  }
  const mGraph = document.getElementById('matrix-graph-backdrop');
  if (mGraph && !mGraph.classList.contains('hidden')) return '3D Desk Binder Matrix';
  const tCal = document.getElementById('timeline-cal-backdrop');
  if (tCal && !tCal.classList.contains('hidden')) return 'Wall Calendar & Standards Checklist';
  const pcInt = document.getElementById('pc-intake-backdrop');
  if (pcInt && !pcInt.classList.contains('hidden')) return 'Desk PC Intake Interview';
  const libTh = document.getElementById('lib-theater-backdrop');
  if (libTh && !libTh.classList.contains('hidden')) return 'Law Library Video Theater';
  const drawer = document.getElementById('drawer');
  if (drawer && drawer.classList.contains('open')) {
    const title = document.getElementById('d-title')?.textContent?.trim();
    const eduActive = document.getElementById('tab-edu')?.classList.contains('active');
    if (title) return `${title} [${eduActive ? 'How This Room Works' : 'Case Workspace'}]`;
  }
  const wiz = document.getElementById('wizard-backdrop');
  if (wiz && !wiz.classList.contains('hidden')) {
    const badge = document.getElementById('wiz-step-badge')?.textContent?.trim();
    return badge ? `Setup Wizard (${badge})` : 'Setup Wizard';
  }
  const hud = document.getElementById('interior-hud');
  if (hud && !hud.classList.contains('hidden')) {
    const hTitle = document.getElementById('ihud-title')?.textContent?.trim();
    if (hTitle) return hTitle;
  }
  const wb = document.getElementById('workbench2d');
  if (wb && wb.classList.contains('open')) return '2D Workbench';
  return 'Main Courthouse View';
}

function deriveAspectLabel(el: HTMLElement, idx: number): string {
  if (el.id === 'bottom-dock') return 'Bottom Room Navigation Dock';
  if (el.id === 'interior-hud') {
    const t = document.getElementById('ihud-title')?.textContent?.trim();
    return t ? `3D Room HUD: ${t}` : '3D Room HUD';
  }
  if (el.id === 'tour-caption-bar') return 'Courthouse Tour Narration Bar';
  if (el.id === 'mgraph-inspector') return 'Matrix Tab Inspector';
  if (el.classList.contains('mbinder-tabs')) return 'Matrix Binder Tabs';
  if (el.classList.contains('tgraph-stage-col')) return 'Obsidian Plot Canvas';
  if (el.classList.contains('tcal-main')) return 'Monthly Calendar Grid';
  if (el.classList.contains('tcal-sidebar')) return 'Calendar / Graph Sidebar';
  if (el.classList.contains('txstd-hero')) return 'Standards Progress Hero';
  if (el.classList.contains('txstd-note')) return 'Wall Safe Admittance Policy';
  if (el.classList.contains('txstd-rights')) return 'Texas Pro Se Rights Footer';
  if (el.id === 'pc-intake-body' || el.closest('#pc-intake-backdrop')) return 'Desk PC Intake Interview';
  if (el.id === 'lvt-body' || el.classList.contains('lvt-modal-body')) return 'Law Library Video Theater';
  if (el.classList.contains('rule-viewer-card')) return 'Verbatim Single-Rule Viewer';
  if (el.classList.contains('orig-viewer-modal')) return 'Original Evidence Viewer';
  if (el.id === 'wiz-ready-summary') return 'Ready Summary Bar';
  if (el.classList.contains('wiz-stage')) {
    const t = el.querySelector('h2')?.textContent?.trim();
    return t ? `Header Stage: ${t}` : 'Wizard Stage Header';
  }
  if (el.classList.contains('caption-strip')) return 'Case Caption Strip';
  if (el.classList.contains('dropzone')) return 'Vault Dropzone';
  if (el.classList.contains('wb-banner')) return '2D Command Banner';

  const heading = el.querySelector('h4, h3, h2, strong, [id$="-head"]');
  if (heading) {
    // Clone heading without tag pills/buttons for a clean stable title
    const clone = heading.cloneNode(true) as HTMLElement;
    clone.querySelectorAll('.tag, button, .cf-wt-strip').forEach((n) => n.remove());
    const clean = (clone.textContent || '').replace(/\s+/g, ' ').trim();
    if (clean.length >= 2) return clean.slice(0, 72);
  }
  const elClone = el.cloneNode(true) as HTMLElement;
  elClone.querySelectorAll('.cf-wt-strip').forEach((n) => n.remove());
  const textSample = (elClone.textContent || '').replace(/\s+/g, ' ').trim();
  if (textSample.length >= 3) return textSample.slice(0, 56);
  return `Section #${idx + 1}`;
}

export function initReviewHighlighter(): void {
  if (document.getElementById('cf-rev-hl-root')) return;

  let mode: ToolMode = 'browse';
  let expanded = true;
  let penToolsOpen = false;
  let walkthroughEnabled = true;
  let strokes: HlStroke[] = [];
  let pins: ReviewPin[] = [];
  let aspectNotes: Record<string, AspectReviewEntry> = {};

  try {
    strokes = JSON.parse(localStorage.getItem(STROKES_KEY) || '[]');
  } catch {
    strokes = [];
  }
  try {
    pins = JSON.parse(localStorage.getItem(PINS_KEY) || '[]');
  } catch {
    pins = [];
  }
  try {
    aspectNotes = JSON.parse(localStorage.getItem(WALKTHROUGH_KEY) || '{}') || {};
  } catch {
    aspectNotes = {};
  }
  try {
    const savedOn = localStorage.getItem(WALKTHROUGH_ON_KEY);
    if (savedOn !== null) walkthroughEnabled = savedOn === '1';
  } catch {
    // default true
  }

  const save = () => {
    try {
      localStorage.setItem(STROKES_KEY, JSON.stringify(strokes));
      localStorage.setItem(PINS_KEY, JSON.stringify(pins));
      localStorage.setItem(WALKTHROUGH_KEY, JSON.stringify(aspectNotes));
      localStorage.setItem(WALKTHROUGH_ON_KEY, walkthroughEnabled ? '1' : '0');
    } catch {
      // ignore storage quota errors
    }
  };

  const countActiveWalkthroughEntries = (): number =>
    Object.values(aspectNotes).filter((e) => e.checked || e.comment.trim().length > 0).length;

  const style = document.createElement('style');
  style.textContent = `
    #cf-rev-hl-overlay {
      position: fixed; inset: 0; z-index: 9990;
      pointer-events: none; overflow: hidden;
    }
    #cf-rev-hl-overlay.active { pointer-events: auto; cursor: crosshair; }
    #cf-rev-hl-svg { width: 100%; height: 100%; display: block; }
    .cf-rev-stroke {
      fill: none; stroke-width: 18; stroke-linecap: round; stroke-linejoin: round;
      opacity: 0.42; mix-blend-mode: screen;
    }
    #cf-rev-pins { position: fixed; inset: 0; z-index: 9992; pointer-events: none; }
    .cf-rev-pin {
      position: fixed; transform: translate(-50%, -50%);
      pointer-events: auto; z-index: 9993;
      min-width: 24px; height: 24px; border-radius: 99px; padding: 0 7px;
      display: inline-flex; align-items: center; justify-content: center;
      font-size: 11px; font-weight: 800; color: #0b1018; cursor: pointer;
      box-shadow: 0 4px 14px rgba(0,0,0,0.55); border: 2px solid #0b1018;
    }
    .cf-rev-pin.discuss { background: #facc15; }
    .cf-rev-pin.keep { background: #4ade80; }
    .cf-rev-pin.cut { background: #f87171; color: #fff; }
    .cf-rev-pin-pop {
      position: fixed; z-index: 9998; width: 250px;
      background: rgba(15, 22, 34, 0.97); border: 1px solid #d4a84f;
      border-radius: 10px; padding: 10px; color: #e6edf3;
      box-shadow: 0 12px 32px rgba(0,0,0,0.65); font-family: inherit;
    }
    .cf-rev-pin-pop textarea {
      width: 100%; min-height: 54px; margin-top: 6px; padding: 6px 8px;
      background: #0b1018; color: #e6edf3; border: 1px solid #2b3a50;
      border-radius: 6px; font-size: 12px; font-family: inherit; resize: vertical;
    }
    #cf-rev-hl-bar {
      position: fixed; left: 14px; top: 12px; z-index: 9999;
      display: flex; align-items: center; gap: 5px; flex-wrap: wrap;
      background: rgba(13, 20, 32, 0.95); border: 1px solid rgba(212, 168, 79, 0.55);
      border-radius: 999px; padding: 5px 9px; backdrop-filter: blur(10px);
      box-shadow: 0 8px 26px rgba(0,0,0,0.55); user-select: none;
    }
    .cf-rev-btn {
      background: rgba(255,255,255,0.05); border: 1px solid rgba(148,163,184,0.28);
      color: #e6edf3; font-size: 11px; font-weight: 650; padding: 4px 8px;
      border-radius: 999px; cursor: pointer; transition: 0.12s ease; white-space: nowrap;
    }
    .cf-rev-btn:hover { border-color: #d4a84f; background: rgba(212,168,79,0.16); }
    .cf-rev-btn.active { border-color: #e5b84b; background: rgba(229,184,75,0.26); color: #fff; }
    .cf-rev-btn.y.active { border-color: #facc15; background: rgba(250,204,21,0.28); color: #fef08a; }
    .cf-rev-btn.g.active { border-color: #4ade80; background: rgba(74,222,128,0.28); color: #bbf7d0; }
    .cf-rev-btn.r.active { border-color: #f87171; background: rgba(248,113,113,0.28); color: #fecaca; }

    /* Inline Per-Aspect Walkthrough Checkbox + Comment Strip */
    .cf-wt-strip {
      display: flex; align-items: center; gap: 6px; flex-wrap: nowrap;
      margin: 0 0 8px 0; padding: 4px 7px;
      border-radius: 7px;
      background: rgba(11, 17, 27, 0.86);
      border: 1px dashed rgba(212, 168, 79, 0.42);
      font-family: system-ui, -apple-system, sans-serif;
      text-transform: none; letter-spacing: 0; font-weight: 500;
      text-align: left;
    }
    .cf-wt-strip.wt-ok { border-style: solid; border-color: rgba(74, 222, 128, 0.55); background: rgba(22, 101, 52, 0.22); }
    .cf-wt-strip.wt-edit { border-style: solid; border-color: rgba(250, 204, 21, 0.65); background: rgba(133, 77, 14, 0.24); }
    .cf-wt-strip.wt-cut { border-style: solid; border-color: rgba(248, 113, 113, 0.65); background: rgba(127, 29, 29, 0.26); }
    .cf-wt-chk {
      width: 15px; height: 15px; accent-color: #e5b84b; cursor: pointer; flex-shrink: 0; margin: 0;
    }
    .cf-wt-status {
      border: 1px solid rgba(148,163,184,0.35); border-radius: 999px;
      background: rgba(255,255,255,0.06); color: #e6edf3;
      font-size: 10px; font-weight: 700; padding: 2px 7px; cursor: pointer; flex-shrink: 0;
      white-space: nowrap;
    }
    .cf-wt-status.s-ok { border-color: rgba(74,222,128,0.55); color: #86efac; }
    .cf-wt-status.s-edit { border-color: rgba(250,204,21,0.65); color: #fde047; }
    .cf-wt-status.s-cut { border-color: rgba(248,113,113,0.65); color: #fca5a5; }
    .cf-wt-input {
      flex: 1; min-width: 90px;
      background: rgba(6, 10, 17, 0.9); color: #f1f5f9;
      border: 1px solid rgba(148,163,184,0.28); border-radius: 5px;
      padding: 3px 7px; font-size: 11.5px; font-family: inherit;
      outline: none;
    }
    .cf-wt-input:focus { border-color: #e5b84b; }
    .cf-wt-input::placeholder { color: #7e90a8; }

    /* Compact Dock variant anchored left so it stays clear of the right-hand drawer */
    #bottom-dock > .cf-wt-strip {
      position: absolute; top: -34px; left: 12px;
      width: min(350px, 45vw); margin: 0; z-index: 30;
      box-shadow: 0 6px 18px rgba(0,0,0,0.55);
    }
    .wiz-stage > .cf-wt-strip {
      position: relative; z-index: 4; width: min(560px, 100%); margin: 0 0 8px 0;
    }

    /* Review Summary Modal */
    #cf-wt-summary-backdrop {
      position: fixed; inset: 0; z-index: 10000;
      background: rgba(6, 10, 16, 0.8); backdrop-filter: blur(6px);
      display: flex; align-items: center; justify-content: center; padding: 18px;
    }
    #cf-wt-summary-card {
      width: min(680px, 95vw); max-height: 85vh; display: flex; flex-direction: column;
      background: #101722; border: 1px solid #d4a84f; border-radius: 14px;
      box-shadow: 0 24px 70px rgba(0,0,0,0.75); overflow: hidden; color: #e6edf3;
    }
  `;
  document.head.appendChild(style);

  const root = document.createElement('div');
  root.id = 'cf-rev-hl-root';
  root.innerHTML = `
    <div id="cf-rev-hl-overlay"><svg id="cf-rev-hl-svg"></svg></div>
    <div id="cf-rev-pins"></div>
    <div id="cf-rev-hl-bar"></div>
  `;
  document.body.appendChild(root);

  const overlay = document.getElementById('cf-rev-hl-overlay')!;
  const svg = document.getElementById('cf-rev-hl-svg')!;
  const pinsWrap = document.getElementById('cf-rev-pins')!;
  const bar = document.getElementById('cf-rev-hl-bar')!;

  let activePop: HTMLElement | null = null;
  const closePop = () => {
    if (activePop) {
      activePop.remove();
      activePop = null;
    }
  };

  const renderStrokes = () => {
    const ns = 'http://www.w3.org/2000/svg';
    svg.innerHTML = '';
    strokes.forEach((s) => {
      if (s.points.length < 2) return;
      const pl = document.createElementNS(ns, 'polyline');
      pl.setAttribute('points', s.points.map((p) => `${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(' '));
      pl.setAttribute('stroke', COLORS[s.color]);
      pl.setAttribute('class', 'cf-rev-stroke');
      svg.appendChild(pl);
    });
  };

  const openPinEditor = (pin: ReviewPin) => {
    closePop();
    const pop = document.createElement('div');
    pop.className = 'cf-rev-pin-pop';
    const left = Math.min(window.innerWidth - 268, Math.max(12, pin.x + 14));
    const top = Math.min(window.innerHeight - 190, Math.max(12, pin.y - 16));
    pop.style.left = `${left}px`;
    pop.style.top = `${top}px`;
    pop.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;font-size:11px;font-weight:700;color:#e5b84b">
        <span>Pin · ${escHtml(pin.room)}</span>
        <button class="cf-rev-btn" data-act="del" style="padding:2px 6px;font-size:10px">Delete</button>
      </div>
      <div style="display:flex;gap:4px;margin-top:6px">
        <button class="cf-rev-btn y ${pin.tag === 'discuss' ? 'active' : ''}" data-tag="discuss">★ Discuss</button>
        <button class="cf-rev-btn g ${pin.tag === 'keep' ? 'active' : ''}" data-tag="keep">✓ Keep</button>
        <button class="cf-rev-btn r ${pin.tag === 'cut' ? 'active' : ''}" data-tag="cut">✕ Cut</button>
      </div>
      <textarea placeholder="Write your review note here...">${escHtml(pin.text)}</textarea>
      <div style="display:flex;justify-content:flex-end;margin-top:6px">
        <button class="cf-rev-btn active" data-act="done">Done</button>
      </div>
    `;
    pop.querySelectorAll<HTMLElement>('[data-tag]').forEach((b) => {
      b.onclick = () => {
        pin.tag = b.dataset.tag as ReviewPin['tag'];
        save();
        renderPins();
        openPinEditor(pin);
      };
    });
    const ta = pop.querySelector('textarea')!;
    ta.oninput = () => {
      pin.text = ta.value;
      save();
    };
    pop.querySelector<HTMLElement>('[data-act="del"]')!.onclick = () => {
      pins = pins.filter((p) => p.id !== pin.id);
      save();
      closePop();
      renderPins();
    };
    pop.querySelector<HTMLElement>('[data-act="done"]')!.onclick = () => {
      closePop();
      renderPins();
    };
    document.body.appendChild(pop);
    activePop = pop;
    ta.focus();
  };

  const renderPins = () => {
    pinsWrap.innerHTML = '';
    pins.forEach((pin, idx) => {
      const el = document.createElement('button');
      el.className = `cf-rev-pin ${pin.tag}`;
      el.style.left = `${pin.x}px`;
      el.style.top = `${pin.y}px`;
      el.title = `${pin.room}: ${pin.text || '(click to edit note)'}`;
      el.textContent = String(idx + 1);
      el.onclick = (e) => {
        e.stopPropagation();
        openPinEditor(pin);
      };
      pinsWrap.appendChild(el);
    });
  };

  // ── Per-Aspect Walkthrough Checkboxes & Inline Comment Boxes (App-Wide) ──
  const ASPECT_SELECTORS = [
    '#d-body > .caption-strip',
    '#d-body > .callout',
    '#d-body > .dropzone',
    '#d-body > .card',
    '#d-body .card',
    '#d-edu-rail-body .callout',
    '#d-edu-rail-body .card',
    '#desk-edu-body .callout',
    '#desk-edu-body .card',
    '#matrix-graph-backdrop .mbinder-tabs',
    '#matrix-graph-backdrop .tgraph-stage-col',
    '#matrix-graph-backdrop #mgraph-inspector',
    '#timeline-cal-backdrop .tcal-main',
    '#timeline-cal-backdrop .tcal-sidebar',
    '#timeline-cal-backdrop .tgraph-stage-col',
    '#timeline-cal-backdrop .txstd-hero',
    '#timeline-cal-backdrop .txstd-note',
    '#timeline-cal-backdrop .txstd-row',
    '#timeline-cal-backdrop .txstd-rights',
    '#pc-intake-backdrop .intake-body',
    '#lib-theater-backdrop .lvt-modal-body',
    '#law-notebooks-backdrop .card',
    '#rule-viewer-backdrop .rule-viewer-card',
    '#orig-viewer-backdrop .orig-viewer-modal',
    '#auth-backdrop .intake-body',
    '#tour-caption-bar',
    '#interior-hud',
    '#wizard-backdrop .wiz-stage',
    '#wizard-backdrop .wiz-box',
    '#wiz-ready-summary',
    '#workbench2d .wb-banner',
    '#workbench2d .wb-col',
    '#workbench2d .wb-room-card',
    '#roadmap-body .std-card',
    '#roadmap-body .card',
    '#intake-backdrop .intake-body',
    '#bottom-dock',
  ].join(', ');

  const statusMeta: Record<AspectStatus, { text: string; cls: string; stripCls: string }> = {
    ok: { text: '✓ Keep', cls: 's-ok', stripCls: 'wt-ok' },
    edit: { text: '✎ Edit', cls: 's-edit', stripCls: 'wt-edit' },
    cut: { text: '✕ Cut', cls: 's-cut', stripCls: 'wt-cut' },
  };
  const nextStatus = (cur: AspectStatus): AspectStatus =>
    cur === 'edit' ? 'ok' : cur === 'ok' ? 'cut' : 'edit';

  const applyStripVisuals = (
    strip: HTMLElement,
    chk: HTMLInputElement,
    statusBtn: HTMLButtonElement,
    entry: AspectReviewEntry,
  ) => {
    const active = entry.checked || entry.comment.trim().length > 0;
    const m = statusMeta[entry.status];
    strip.className = `cf-wt-strip ${active ? m.stripCls : ''}`;
    chk.checked = entry.checked;
    statusBtn.className = `cf-wt-status ${m.cls}`;
    statusBtn.textContent = m.text;
  };

  const removeAllWalkthroughStrips = () => {
    document.querySelectorAll('.cf-wt-strip').forEach((el) => el.remove());
  };

  let mutatingStrips = false;

  const syncWalkthroughStrips = () => {
    if (mutatingStrips) return;
    mutatingStrips = true;
    try {
      if (!walkthroughEnabled) {
        removeAllWalkthroughStrips();
        return;
      }

      const nodes = Array.from(document.querySelectorAll<HTMLElement>(ASPECT_SELECTORS));
      const seenKeys = new Map<string, number>();

      nodes.forEach((el, idx) => {
        // Skip hidden containers or nested elements inside our own review UI
        if (el.closest('#cf-rev-hl-root') || el.closest('#cf-wt-summary-backdrop')) return;
        // Skip nested cards inside another instrumented card/col if parent already has a strip?
        // Actually in 2D workbench .wb-col has .card inside — keep .wb-col, skip tiny inner .card inside .wb-col to avoid double boxes
        if (el.classList.contains('card') && el.closest('#workbench2d')) return;

        const view = detectCurrentViewLabel(el);
        const rawLabel = deriveAspectLabel(el, idx);
        const baseKey = `${view} :: ${rawLabel}`;
        const dupCount = seenKeys.get(baseKey) || 0;
        seenKeys.set(baseKey, dupCount + 1);
        const stableKey = dupCount === 0 ? baseKey : `${baseKey} (#${dupCount + 1})`;

        const existingStrip = el.querySelector<HTMLElement>(':scope > .cf-wt-strip');
        if (existingStrip && existingStrip.dataset.wtKey === stableKey) {
          return;
        }
        if (existingStrip) existingStrip.remove();

        const entry: AspectReviewEntry = aspectNotes[stableKey] || {
          key: stableKey,
          view,
          label: dupCount === 0 ? rawLabel : `${rawLabel} (#${dupCount + 1})`,
          checked: false,
          status: 'edit',
          comment: '',
          updatedAt: Date.now(),
        };

        const strip = document.createElement('div');
        strip.className = 'cf-wt-strip';
        strip.dataset.wtKey = stableKey;

        const stop = (e: Event) => e.stopPropagation();
        strip.addEventListener('click', stop);
        strip.addEventListener('mousedown', stop);
        strip.addEventListener('pointerdown', stop);

        const chk = document.createElement('input');
        chk.type = 'checkbox';
        chk.className = 'cf-wt-chk';
        chk.title = `Mark "${entry.label}" reviewed / flagged`;

        const statusBtn = document.createElement('button');
        statusBtn.type = 'button';
        statusBtn.className = 'cf-wt-status';
        statusBtn.title = 'Click to cycle tag: Edit → Keep → Cut';

        const inp = document.createElement('input');
        inp.type = 'text';
        inp.className = 'cf-wt-input';
        inp.placeholder = `Note on "${entry.label.slice(0, 34)}"...`;
        inp.value = entry.comment;

        const commitEntry = () => {
          entry.updatedAt = Date.now();
          if (!entry.checked && !entry.comment.trim()) {
            delete aspectNotes[stableKey];
          } else {
            aspectNotes[stableKey] = entry;
          }
          save();
          applyStripVisuals(strip, chk, statusBtn, entry);
          updateBarCountersOnly();
        };

        chk.onchange = () => {
          entry.checked = chk.checked;
          commitEntry();
        };
        statusBtn.onclick = (e) => {
          e.stopPropagation();
          entry.status = nextStatus(entry.status);
          if (!entry.checked && !entry.comment.trim()) entry.checked = true;
          commitEntry();
        };
        inp.oninput = () => {
          entry.comment = inp.value;
          if (inp.value.trim() && !entry.checked) entry.checked = true;
          commitEntry();
        };
        inp.addEventListener('keydown', (e) => e.stopPropagation());

        applyStripVisuals(strip, chk, statusBtn, entry);
        strip.appendChild(chk);
        strip.appendChild(statusBtn);
        strip.appendChild(inp);

        el.insertBefore(strip, el.firstChild);
      });
    } finally {
      mutatingStrips = false;
    }
  };

  let syncTimer: number | null = null;
  const scheduleSyncStrips = () => {
    if (syncTimer !== null) window.clearTimeout(syncTimer);
    syncTimer = window.setTimeout(() => {
      syncTimer = null;
      syncWalkthroughStrips();
    }, 60);
  };

  const buildCombinedReviewMarkdown = (): string => {
    const entries = Object.values(aspectNotes)
      .filter((e) => e.checked || e.comment.trim().length > 0)
      .sort((a, b) => a.view.localeCompare(b.view) || a.updatedAt - b.updatedAt);

    const lines: string[] = ['CourtForge Walkthrough & Edit Notes:'];
    if (entries.length > 0) {
      let curView = '';
      entries.forEach((e) => {
        if (e.view !== curView) {
          curView = e.view;
          lines.push(`\n## ${curView}`);
        }
        const tag = e.status === 'ok' ? 'KEEP' : e.status === 'cut' ? 'CUT' : 'EDIT';
        const box = e.checked ? '[x]' : '[ ]';
        const note = e.comment.trim() ? ` — ${e.comment.trim()}` : '';
        lines.push(`- ${box} [${tag}] **${e.label}**${note}`);
      });
    }

    if (pins.length > 0) {
      lines.push('\n## Pinned Notes');
      pins.forEach((p, idx) => {
        lines.push(`${idx + 1}. [${p.tag.toUpperCase()}] (${p.room}): ${p.text.trim() || '(marked spot)'}`);
      });
    }

    if (strokes.length > 0) {
      const y = strokes.filter((s) => s.color === 'yellow').length;
      const g = strokes.filter((s) => s.color === 'green').length;
      const r = strokes.filter((s) => s.color === 'red').length;
      lines.push(`\n- Freehand highlights: ${strokes.length} total (${y} yellow, ${g} green, ${r} red)`);
    }

    return lines.length > 1 ? lines.join('\n') : 'No walkthrough checks, comments, or marks yet.';
  };

  const openSummaryModal = () => {
    document.getElementById('cf-wt-summary-backdrop')?.remove();
    const bd = document.createElement('div');
    bd.id = 'cf-wt-summary-backdrop';
    const md = buildCombinedReviewMarkdown();
    const count = countActiveWalkthroughEntries();
    bd.innerHTML = `
      <div id="cf-wt-summary-card">
        <div style="display:flex;justify-content:space-between;align-items:center;padding:12px 16px;border-bottom:1px solid #243247">
          <div>
            <strong style="color:#e5b84b;font-size:13.5px">☑ Walkthrough Review Summary (${count} checked/noted · ${pins.length} pins)</strong>
            <div style="font-size:11px;color:#94a3b8;margin-top:2px">Copy and paste this straight into chat so every checked edit can be executed cleanly.</div>
          </div>
          <button class="cf-rev-btn" id="cf-wt-sum-close">✕ Close</button>
        </div>
        <div style="padding:12px 16px;overflow-y:auto;flex:1">
          <textarea id="cf-wt-sum-ta" readonly style="width:100%;min-height:280px;background:#090e16;color:#dbe7f4;border:1px solid #2b3a50;border-radius:8px;padding:10px;font-family:ui-monospace,monospace;font-size:12px;line-height:1.45;resize:vertical">${escHtml(md)}</textarea>
        </div>
        <div style="display:flex;justify-content:space-between;align-items:center;padding:10px 16px;border-top:1px solid #243247;gap:8px;flex-wrap:wrap">
          <button class="cf-rev-btn r" id="cf-wt-sum-clear">🗑 Clear All Walkthrough Notes</button>
          <div style="display:flex;gap:8px">
            <button class="cf-rev-btn active" id="cf-wt-sum-copy">📋 Copy All Notes</button>
          </div>
        </div>
      </div>
    `;
    bd.onclick = (e) => {
      if (e.target === bd) bd.remove();
    };
    document.body.appendChild(bd);

    document.getElementById('cf-wt-sum-close')!.onclick = () => bd.remove();
    document.getElementById('cf-wt-sum-copy')!.onclick = () => {
      const ta = document.getElementById('cf-wt-sum-ta') as HTMLTextAreaElement;
      ta.select();
      if (navigator.clipboard) void navigator.clipboard.writeText(ta.value).catch(() => {});
      const btn = document.getElementById('cf-wt-sum-copy')!;
      btn.textContent = '✓ Copied!';
      setTimeout(() => {
        btn.textContent = '📋 Copy All Notes';
      }, 1200);
    };
    document.getElementById('cf-wt-sum-clear')!.onclick = () => {
      aspectNotes = {};
      save();
      removeAllWalkthroughStrips();
      syncWalkthroughStrips();
      renderBar();
      bd.remove();
    };
  };

  const updateBarCountersOnly = () => {
    const wtBtn = document.getElementById('cf-rev-wt');
    if (wtBtn) {
      const n = countActiveWalkthroughEntries();
      wtBtn.textContent = `☑ Checklist${n ? ` (${n})` : ''}`;
    }
    const tog = document.getElementById('cf-rev-toggle');
    if (tog) {
      tog.textContent = `🖍 Review (${strokes.length + pins.length + countActiveWalkthroughEntries()})`;
    }
  };

  const setMode = (next: ToolMode) => {
    mode = next;
    overlay.classList.toggle('active', mode !== 'browse');
    closePop();
    renderBar();
  };

  const renderBar = () => {
    const wtCount = countActiveWalkthroughEntries();
    if (!expanded) {
      bar.innerHTML = `<button class="cf-rev-btn active" id="cf-rev-toggle">🖍 Review (${strokes.length + pins.length + wtCount})</button>`;
      document.getElementById('cf-rev-toggle')!.onclick = () => {
        expanded = true;
        renderBar();
      };
      return;
    }
    const penControlsHtml = penToolsOpen
      ? `
        <button class="cf-rev-btn ${mode === 'browse' ? 'active' : ''}" data-m="browse" title="Normal clicking &amp; scrolling">🖱 Browse</button>
        <button class="cf-rev-btn y ${mode === 'yellow' ? 'active' : ''}" data-m="yellow" title="Yellow highlight — Discuss">🖍 Yellow</button>
        <button class="cf-rev-btn g ${mode === 'green' ? 'active' : ''}" data-m="green" title="Green highlight — Keep">🖍 Green</button>
        <button class="cf-rev-btn r ${mode === 'red' ? 'active' : ''}" data-m="red" title="Red highlight — Cut/Fix">🖍 Red</button>
        <button class="cf-rev-btn ${mode === 'pin' ? 'active' : ''}" data-m="pin" title="Click anywhere to drop a numbered review note">📌 Pin</button>
        <button class="cf-rev-btn" id="cf-rev-undo" title="Undo last highlight/pin">↩</button>
        <button class="cf-rev-btn" id="cf-rev-clear" title="Clear highlights &amp; pins">🗑</button>
      `
      : '';
    bar.innerHTML = `
      <button class="cf-rev-btn ${walkthroughEnabled ? 'g active' : ''}" id="cf-rev-wt" title="Show/hide checkbox &amp; comment box on every aspect across all pages &amp; drawers">☑ Checklist${wtCount ? ` (${wtCount})` : ''}</button>
      <button class="cf-rev-btn" id="cf-rev-summary" title="View &amp; edit all collected walkthrough notes">📑 Notes</button>
      <button class="cf-rev-btn" id="cf-rev-copy" title="Copy all checklist notes &amp; pins to paste in chat">📋 Copy</button>
      <button class="cf-rev-btn ${penToolsOpen || mode !== 'browse' ? 'active' : ''}" id="cf-rev-pen-toggle" title="Open highlighter pen &amp; pins">🖍 Pen</button>
      ${penControlsHtml}
      <button class="cf-rev-btn" id="cf-rev-min" title="Collapse review bar">–</button>
    `;
    document.getElementById('cf-rev-wt')!.onclick = () => {
      walkthroughEnabled = !walkthroughEnabled;
      save();
      syncWalkthroughStrips();
      renderBar();
    };
    document.getElementById('cf-rev-pen-toggle')!.onclick = () => {
      penToolsOpen = !penToolsOpen;
      if (!penToolsOpen && mode !== 'browse') {
        setMode('browse');
        return;
      }
      renderBar();
    };
    bar.querySelectorAll<HTMLElement>('[data-m]').forEach((b) => {
      b.onclick = () => setMode(b.dataset.m as ToolMode);
    });
    document.getElementById('cf-rev-summary')!.onclick = openSummaryModal;
    const undoBtn = document.getElementById('cf-rev-undo');
    if (undoBtn) {
      undoBtn.onclick = () => {
        if (strokes.length) {
          strokes.pop();
          save();
          renderStrokes();
        } else if (pins.length) {
          pins.pop();
          save();
          renderPins();
        }
      };
    }
    const clearBtn = document.getElementById('cf-rev-clear');
    if (clearBtn) {
      clearBtn.onclick = () => {
        strokes = [];
        pins = [];
        save();
        closePop();
        renderStrokes();
        renderPins();
        renderBar();
      };
    }
    document.getElementById('cf-rev-copy')!.onclick = () => {
      const txt = buildCombinedReviewMarkdown();
      if (navigator.clipboard) void navigator.clipboard.writeText(txt).catch(() => {});
      const btn = document.getElementById('cf-rev-copy');
      if (btn) {
        btn.textContent = '✓ Copied';
        setTimeout(() => {
          btn.textContent = '📋 Copy';
        }, 1200);
      }
    };
    document.getElementById('cf-rev-min')!.onclick = () => {
      setMode('browse');
      expanded = false;
      renderBar();
    };
  };

  let drawing = false;
  let activeStroke: HlStroke | null = null;

  overlay.addEventListener('pointerdown', (e) => {
    if (mode === 'browse') return;
    e.preventDefault();
    if (mode === 'pin') {
      const pin: ReviewPin = {
        id: `p_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
        x: Math.round(e.clientX),
        y: Math.round(e.clientY),
        room: detectCurrentViewLabel(),
        tag: 'discuss',
        text: '',
      };
      pins.push(pin);
      save();
      renderPins();
      openPinEditor(pin);
      return;
    }
    drawing = true;
    activeStroke = {
      color: mode,
      room: detectCurrentViewLabel(),
      points: [
        [e.clientX, e.clientY],
        [e.clientX + 0.5, e.clientY + 0.5],
      ],
    };
    strokes.push(activeStroke);
    renderStrokes();
  });

  window.addEventListener('pointermove', (e) => {
    if (!drawing || !activeStroke) return;
    const prev = activeStroke.points[activeStroke.points.length - 1];
    if (Math.hypot(e.clientX - prev[0], e.clientY - prev[1]) > 3) {
      activeStroke.points.push([e.clientX, e.clientY]);
      renderStrokes();
    }
  });

  window.addEventListener('pointerup', () => {
    if (!drawing) return;
    drawing = false;
    activeStroke = null;
    save();
  });

  // Automatically attach checkboxes & comment strips whenever drawers, tabs, wizard steps, or modals change
  const observer = new MutationObserver(() => {
    if (!mutatingStrips && walkthroughEnabled) {
      scheduleSyncStrips();
    }
  });
  observer.observe(document.body, {
    childList: true,
    subtree: true,
    attributes: true,
    attributeFilter: ['class', 'style'],
  });

  renderStrokes();
  renderPins();
  renderBar();
  scheduleSyncStrips();
}
