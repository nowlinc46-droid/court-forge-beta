/** Obsidian-style Interactive Floating Node & Link Case Timeline Graph.
 * Zero-dependency 60 FPS HTML5 Canvas force-directed physics simulation supporting:
 * - Free-Floating Constellation mode & Chronological Timeline Flow (Left -> Right) mode
 * - Dragging nodes, hovering to spotlight connected clusters, panning & zooming
 * - Clicking any node to inspect details & jump straight to its date on the Month Calendar
 */
import { fetchOriginalEvidenceBlob, type CaseDetail, type EvidenceItem, type LanguageCode } from '../api/client';
import { normalizeIsoDate } from './timelineCalendar';

function isTimelineImageExhibit(ev: EvidenceItem | undefined | null): boolean {
  if (!ev) return false;
  return ev.mime_type.startsWith('image/') || /\.(png|jpe?g|webp|gif|bmp)$/i.test(ev.filename || '');
}

export type GraphNodeKind = 'event' | 'exhibit' | 'deadline' | 'conflict' | 'party';
export type GraphLayoutMode = 'constellation' | 'timeline';

export interface GraphNode {
  id: string;
  kind: GraphNodeKind;
  label: string;
  subtitle: string;
  detail: string;
  dateIso: string | null;
  badge: string;
  color: string;
  radius: number;
  x: number;
  y: number;
  vx: number;
  vy: number;
  degree: number;
  phase: number;
  timeNorm: number | null; // 0..1 normalized chronological position for Timeline Flow mode
  evidenceId?: string;
}

export interface GraphEdge {
  source: string;
  target: string;
  kind: 'evidence' | 'chronology' | 'deadline' | 'conflict' | 'party';
  dashed?: boolean;
}

function maskPreviewPii(text: string): string {
  return String(text || '')
    .replace(/\b\d{3}-\d{2}-\d{4}\b/g, 'XXX-XX-XXXX')
    .replace(/\b\d{10,16}\b/g, (m) => `XXXX-${m.slice(-4)}`);
}

function esc(s: string): string {
  return String(s || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

export function buildCaseGraphData(
  caseData: CaseDetail,
  width: number,
  height: number,
): { nodes: GraphNode[]; edges: GraphEdge[] } {
  const nodes: GraphNode[] = [];
  const edges: GraphEdge[] = [];
  const nodeMap = new Map<string, GraphNode>();

  const cx = width / 2;
  const cy = height / 2;

  const addNode = (
    id: string,
    kind: GraphNodeKind,
    label: string,
    subtitle: string,
    detail: string,
    dateIso: string | null,
    badge: string,
    color: string,
    baseRadius: number,
  ): GraphNode => {
    const existing = nodeMap.get(id);
    if (existing) return existing;
    const angle = (nodes.length * 2.39996) % (Math.PI * 2); // golden angle spiral
    const spread = 60 + Math.sqrt(nodes.length + 1) * 44;
    const n: GraphNode = {
      id,
      kind,
      label,
      subtitle,
      detail,
      dateIso,
      badge,
      color,
      radius: baseRadius,
      x: cx + Math.cos(angle) * Math.min(spread, width * 0.36),
      y: cy + Math.sin(angle) * Math.min(spread, height * 0.34),
      vx: 0,
      vy: 0,
      degree: 0,
      phase: nodes.length * 0.9,
      timeNorm: null,
    };
    nodes.push(n);
    nodeMap.set(id, n);
    return n;
  };

  const addEdge = (source: string, target: string, kind: GraphEdge['kind'], dashed = false): void => {
    if (source === target) return;
    if (!nodeMap.has(source) || !nodeMap.has(target)) return;
    if (edges.some((e) => (e.source === source && e.target === target) || (e.source === target && e.target === source))) {
      return;
    }
    edges.push({ source, target, kind, dashed });
    nodeMap.get(source)!.degree++;
    nodeMap.get(target)!.degree++;
  };

  // 1. Central Case Anchor / Parties
  const caseAnchorId = 'case_anchor';
  const caseLabel =
    caseData.case_number && !caseData.case_number.includes('[MISSING:')
      ? caseData.case_number
      : 'Active Case';
  const servedIso = normalizeIsoDate(caseData.truth?.served_date_iso);
  addNode(
    caseAnchorId,
    'party',
    caseLabel,
    `${caseData.cartridge.short} · ${caseData.proceeding_profile.short}`,
    `${caseData.plaintiff_name} v. ${caseData.defendant_name}${servedIso ? ` · Served ${servedIso}` : ''}`,
    servedIso,
    'CASE',
    '#4ade80',
    15,
  );

  // 2. Sealed Exhibits (Gold Hub Nodes)
  const exhibitByBates = new Map<string, string>();
  for (const ev of caseData.evidence_items || []) {
    const id = `ex_${ev.id}`;
    const evDate = normalizeIsoDate(ev.event_date);
    const exNode = addNode(
      id,
      'exhibit',
      ev.bates_number,
      ev.filename.slice(0, 38),
      maskPreviewPii(ev.summary || `${ev.filename} · Sealed in Safe`),
      evDate,
      ev.bates_number,
      '#f0ca78',
      11,
    );
    exNode.evidenceId = ev.id;
    exhibitByBates.set(ev.bates_number.toUpperCase(), id);
    addEdge(caseAnchorId, id, 'party', true);
  }

  // 3. Timeline Events (Blue Chronological Nodes)
  const datedEventNodes: GraphNode[] = [];
  if (servedIso) {
    const srv = addNode(
      'ev_served_anchor',
      'event',
      `Served ${servedIso}`,
      'Official Case Clock Anchor',
      `Starting service date for ${caseData.cartridge.short} deadlines.`,
      servedIso,
      'ANCHOR',
      '#58a6ff',
      11,
    );
    datedEventNodes.push(srv);
    addEdge(caseAnchorId, srv.id, 'chronology');
  }

  for (const ev of caseData.timeline_events || []) {
    const iso = normalizeIsoDate(ev.event_date);
    const id = `ev_${ev.id}`;
    const node = addNode(
      id,
      'event',
      ev.title.slice(0, 26),
      iso || ev.event_date || 'Undated event',
      maskPreviewPii(ev.description || ev.title),
      iso,
      iso || 'EVENT',
      '#58a6ff',
      9.5,
    );
    datedEventNodes.push(node);

    // Link to mentioned Bates exhibit(s)
    const batesTokens = (ev.linked_bates || '').toUpperCase().match(/EX-\d+/g) || [];
    if (batesTokens.length > 0) {
      batesTokens.forEach((b) => {
        const targetId = exhibitByBates.get(b);
        if (targetId) addEdge(id, targetId, 'evidence');
      });
    } else {
      addEdge(caseAnchorId, id, 'chronology', true);
    }
  }

  // Connect chronological timeline events sequentially in date order
  datedEventNodes.sort((a, b) => (a.dateIso || '9999').localeCompare(b.dateIso || '9999'));
  for (let i = 0; i < datedEventNodes.length - 1; i++) {
    addEdge(datedEventNodes[i].id, datedEventNodes[i + 1].id, 'chronology', true);
  }

  // 4. Court Deadlines (Amber / Red Nodes)
  for (const dl of caseData.truth?.deadlines || []) {
    const iso = normalizeIsoDate(dl.due_date_iso);
    if (!iso && dl.status === 'UNVERIFIED') continue;
    const id = `dl_${dl.id}`;
    const isDanger = dl.status === 'OVERDUE';
    addNode(
      id,
      'deadline',
      dl.title.slice(0, 26),
      `${dl.display_label}${dl.rule_citation ? ` · ${dl.rule_citation}` : ''}`,
      `${dl.basis_label || dl.display_label}`,
      iso,
      dl.completed ? 'DONE' : dl.status,
      dl.completed ? '#4ade80' : isDanger ? '#f85149' : '#f59e0b',
      11,
    );
    addEdge(nodeMap.has('ev_served_anchor') ? 'ev_served_anchor' : caseAnchorId, id, 'deadline');
  }

  // 5. Conflicts / Contradictions (Crimson Nodes)
  for (const cf of caseData.conflicts || []) {
    if (cf.status === 'rejected') continue;
    const id = `cf_${cf.id}`;
    addNode(
      id,
      'conflict',
      (cf.category || 'Conflict').slice(0, 24),
      maskPreviewPii(cf.opposing_claim.slice(0, 44)),
      maskPreviewPii(`${cf.opposing_claim} — Rebuttal: ${cf.evidence_rebuttal}`),
      null,
      'CONFLICT',
      '#f472b6',
      9.5,
    );
    const batesTokens = (cf.linked_bates || '').toUpperCase().match(/EX-\d+/g) || [];
    if (batesTokens.length > 0) {
      batesTokens.forEach((b) => {
        const targetId = exhibitByBates.get(b);
        if (targetId) addEdge(id, targetId, 'conflict');
      });
    } else {
      addEdge(caseAnchorId, id, 'conflict', true);
    }
  }

  // Scale hub node radius subtly by degree (just like Obsidian!)
  for (const n of nodes) {
    n.radius = Math.min(20, n.radius + Math.min(6, n.degree * 0.9));
  }

  // Compute normalized chronological positions [0..1] for Timeline Flow mode
  const datedTimes = nodes
    .map((n) => (n.dateIso ? Date.parse(`${n.dateIso}T00:00:00Z`) : NaN))
    .filter((t) => Number.isFinite(t));
  if (datedTimes.length > 0) {
    const minT = Math.min(...datedTimes);
    const maxT = Math.max(...datedTimes);
    const span = Math.max(1, maxT - minT);
    for (const n of nodes) {
      if (n.dateIso) {
        const t = Date.parse(`${n.dateIso}T00:00:00Z`);
        n.timeNorm = maxT === minT ? 0.5 : (t - minT) / span;
      }
    }
  }

  return { nodes, edges };
}

export class ObsidianTimelineGraph {
  private readonly hostEl: HTMLElement;
  private readonly caseData: CaseDetail;
  private readonly lang: LanguageCode;
  private readonly onJumpToDate: (dateIso: string) => void;

  private canvas: HTMLCanvasElement | null = null;
  private ctx: CanvasRenderingContext2D | null = null;
  private nodes: GraphNode[] = [];
  private edges: GraphEdge[] = [];
  private nodeById = new Map<string, GraphNode>();

  private mode: GraphLayoutMode = 'constellation';
  private hoveredId: string | null = null;
  private selectedId: string | null = null;
  private draggingNode: GraphNode | null = null;
  private isPanning = false;
  private panStartX = 0;
  private panStartY = 0;
  private camX = 0;
  private camY = 0;
  private zoom = 1;

  private rafId: number | null = null;
  private t0 = performance.now();
  private destroyed = false;
  private readonly thumbImgs = new Map<string, HTMLImageElement>();
  private readonly thumbUrls = new Map<string, string>();
  private readonly thumbLoading = new Set<string>();

  constructor(
    hostEl: HTMLElement,
    caseData: CaseDetail,
    lang: LanguageCode,
    onJumpToDate: (dateIso: string) => void,
  ) {
    this.hostEl = hostEl;
    this.caseData = caseData;
    this.lang = lang;
    this.onJumpToDate = onJumpToDate;
    this.renderShell();
    this.initGraph();
    this.preloadImageThumbnails();
    this.loop();
  }

  public destroy(): void {
    this.destroyed = true;
    if (this.rafId !== null) {
      cancelAnimationFrame(this.rafId);
      this.rafId = null;
    }
    this.thumbUrls.forEach((url) => {
      try {
        URL.revokeObjectURL(url);
      } catch {
        // ignore revoke errors
      }
    });
    this.thumbUrls.clear();
    this.thumbImgs.clear();
    this.thumbLoading.clear();
  }

  private preloadImageThumbnails(): void {
    if (typeof window === 'undefined' || typeof Image === 'undefined') return;
    const imgExhibits = (this.caseData.evidence_items || []).filter((ev) => isTimelineImageExhibit(ev));
    for (const ev of imgExhibits) {
      if (this.thumbImgs.has(ev.id) || this.thumbLoading.has(ev.id)) continue;
      this.thumbLoading.add(ev.id);
      void fetchOriginalEvidenceBlob(this.caseData.id, ev.id)
        .then((blob) => {
          if (this.destroyed) return;
          const url = URL.createObjectURL(blob);
          this.thumbUrls.set(ev.id, url);
          const img = new Image();
          img.onload = () => {
            if (this.destroyed) return;
            this.thumbImgs.set(ev.id, img);
            for (const n of this.nodes) {
              if (n.evidenceId === ev.id) {
                n.radius = Math.max(n.radius, 18);
              }
            }
            this.renderInspector();
          };
          img.src = url;
        })
        .catch(() => {
          // Non-fatal fallback
        });
    }
  }

  private renderShell(): void {
    const es = this.lang === 'es';
    this.hostEl.innerHTML = `
      <div class="tgraph-layout">
        <div class="tgraph-stage-col">
          <div class="tgraph-toolbar">
            <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
              <button type="button" class="chip active" data-tg-mode="constellation">✦ ${es ? 'Constelación Libre' : 'Constellation'}</button>
              <button type="button" class="chip" data-tg-mode="timeline">→ ${es ? 'Flujo Cronológico' : 'Timeline Flow'}</button>
              <button type="button" class="btn-ghost" id="tg-reset-btn" style="padding:3px 9px;font-size:11px">⟳ ${es ? 'Centrar' : 'Reset View'}</button>
            </div>
            <div class="tgraph-legend">
              <span><i class="tcal-dot" style="background:#58a6ff"></i>${es ? 'Fecha' : 'Event'}</span>
              <span><i class="tcal-dot" style="background:#f0ca78"></i>${es ? 'Prueba' : 'Exhibit'}</span>
              <span><i class="tcal-dot" style="background:#f59e0b"></i>${es ? 'Plazo' : 'Deadline'}</span>
              <span><i class="tcal-dot" style="background:#f472b6"></i>${es ? 'Conflicto' : 'Conflict'}</span>
              <span><i class="tcal-dot" style="background:#4ade80"></i>${es ? 'Caso' : 'Case'}</span>
            </div>
          </div>
          <div class="tgraph-canvas-wrap">
            <canvas id="tgraph-canvas" width="700" height="460"></canvas>
          </div>
          <div class="tgraph-hint">${es ? 'Arrastra cualquier punto · Rueda para zoom · Clic para inspeccionar' : 'Drag any dot · Hover to spotlight links · Scroll to zoom · Click to inspect'}</div>
        </div>
        <aside class="tcal-sidebar" id="tgraph-inspector">
          <div style="font-size:11px;font-weight:700;color:var(--brass-bright);text-transform:uppercase;letter-spacing:0.7px;margin-bottom:8px">
            🕸️ ${es ? 'Inspector de Nodos' : 'Node Inspector'}
          </div>
          <div id="tgraph-inspector-body" style="font-size:12px;color:var(--muted);line-height:1.45">
            ${es ? 'Haz clic en cualquier punto flotante para ver sus conexiones, pruebas y fecha exacta.' : 'Click any floating dot on the graph to inspect its linked exhibits, dates, and connections.'}
          </div>
        </aside>
      </div>
    `;

    this.hostEl.querySelectorAll<HTMLElement>('[data-tg-mode]').forEach((btn) => {
      btn.onclick = () => {
        const nextMode = (btn.dataset.tgMode as GraphLayoutMode) || 'constellation';
        this.mode = nextMode;
        this.hostEl.querySelectorAll<HTMLElement>('[data-tg-mode]').forEach((b) => {
          b.classList.toggle('active', b.dataset.tgMode === nextMode);
        });
      };
    });

    const resetBtn = this.hostEl.querySelector<HTMLElement>('#tg-reset-btn');
    if (resetBtn) {
      resetBtn.onclick = () => {
        this.camX = 0;
        this.camY = 0;
        this.zoom = 1;
      };
    }
  }

  private initGraph(): void {
    this.canvas = this.hostEl.querySelector<HTMLCanvasElement>('#tgraph-canvas');
    if (!this.canvas) return;
    this.ctx = this.canvas.getContext('2d');

    const { nodes, edges } = buildCaseGraphData(this.caseData, this.canvas.width, this.canvas.height);
    this.nodes = nodes;
    this.edges = edges;
    this.nodeById.clear();
    nodes.forEach((n) => this.nodeById.set(n.id, n));

    if (nodes.length > 0) {
      this.selectedId = nodes[0].id;
      this.renderInspector();
    }

    const toWorld = (clientX: number, clientY: number): { wx: number; wy: number } => {
      const rect = this.canvas!.getBoundingClientRect();
      const sx = ((clientX - rect.left) / rect.width) * this.canvas!.width;
      const sy = ((clientY - rect.top) / rect.height) * this.canvas!.height;
      return {
        wx: (sx - this.canvas!.width / 2 - this.camX) / this.zoom + this.canvas!.width / 2,
        wy: (sy - this.canvas!.height / 2 - this.camY) / this.zoom + this.canvas!.height / 2,
      };
    };

    const hitTest = (wx: number, wy: number): GraphNode | null => {
      for (let i = this.nodes.length - 1; i >= 0; i--) {
        const n = this.nodes[i];
        if (Math.hypot(n.x - wx, n.y - wy) <= n.radius + 7) {
          return n;
        }
      }
      return null;
    };

    this.canvas.addEventListener('pointerdown', (e) => {
      const { wx, wy } = toWorld(e.clientX, e.clientY);
      const hit = hitTest(wx, wy);
      if (hit) {
        this.draggingNode = hit;
        this.selectedId = hit.id;
        this.renderInspector();
      } else {
        this.isPanning = true;
        this.panStartX = e.clientX - this.camX;
        this.panStartY = e.clientY - this.camY;
      }
      this.canvas?.setPointerCapture(e.pointerId);
    });

    this.canvas.addEventListener('pointermove', (e) => {
      const { wx, wy } = toWorld(e.clientX, e.clientY);
      if (this.draggingNode) {
        this.draggingNode.x = wx;
        this.draggingNode.y = wy;
        this.draggingNode.vx = 0;
        this.draggingNode.vy = 0;
        return;
      }
      if (this.isPanning) {
        this.camX = e.clientX - this.panStartX;
        this.camY = e.clientY - this.panStartY;
        return;
      }
      const hit = hitTest(wx, wy);
      this.hoveredId = hit ? hit.id : null;
      if (this.canvas) {
        this.canvas.style.cursor = hit ? 'pointer' : 'grab';
      }
    });

    const endDrag = () => {
      this.draggingNode = null;
      this.isPanning = false;
    };
    this.canvas.addEventListener('pointerup', endDrag);
    this.canvas.addEventListener('pointercancel', endDrag);

    this.canvas.addEventListener(
      'wheel',
      (e) => {
        e.preventDefault();
        const factor = e.deltaY < 0 ? 1.12 : 0.89;
        this.zoom = Math.max(0.45, Math.min(2.4, this.zoom * factor));
      },
      { passive: false },
    );
  }

  private getNeighborIds(nodeId: string): Set<string> {
    const out = new Set<string>([nodeId]);
    for (const e of this.edges) {
      if (e.source === nodeId) out.add(e.target);
      else if (e.target === nodeId) out.add(e.source);
    }
    return out;
  }

  private renderInspector(): void {
    const body = this.hostEl.querySelector<HTMLElement>('#tgraph-inspector-body');
    if (!body) return;
    const es = this.lang === 'es';
    const node = this.selectedId ? this.nodeById.get(this.selectedId) : null;
    if (!node) return;

    const neighborIds = Array.from(this.getNeighborIds(node.id)).filter((id) => id !== node.id);
    const neighbors = neighborIds
      .map((id) => this.nodeById.get(id))
      .filter((n): n is GraphNode => Boolean(n));

    const selectedThumbUrl = node.evidenceId ? this.thumbUrls.get(node.evidenceId) : undefined;
    body.innerHTML = `
      <div class="tcal-day-item" style="margin-top:0;border-color:${node.color}">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap">
          <strong style="color:#fff;font-size:13.5px">${esc(node.label)}</strong>
          <span class="tag info" style="border-color:${node.color};color:${node.color}">${esc(node.badge)}</span>
        </div>
        ${
          selectedThumbUrl
            ? `<div style="margin-top:8px"><img src="${selectedThumbUrl}" alt="${esc(node.label)}" style="width:100%;max-height:145px;object-fit:cover;border-radius:7px;border:1px solid rgba(240,202,120,0.45);display:block" /></div>`
            : ''
        }
        <div style="font-size:11.5px;color:var(--brass-bright);margin-top:4px">${esc(node.subtitle)}</div>
        <p style="font-size:12px;color:#cbd5e1;margin:6px 0 0;line-height:1.45">${esc(node.detail)}</p>
        ${
          node.dateIso
            ? `<button type="button" class="btn-brass" id="tg-jump-cal" style="margin-top:9px;width:100%;padding:5px 10px;font-size:11.5px">📅 ${es ? 'Ver en Calendario' : 'Jump to'} ${esc(node.dateIso)}</button>`
            : ''
        }
      </div>
      <div style="margin-top:10px">
        <div style="font-size:10.5px;font-weight:700;color:var(--muted);text-transform:uppercase;letter-spacing:0.6px;margin-bottom:6px">
          🔗 ${es ? 'Conexiones Directas' : 'Direct Links'} (${neighbors.length})
        </div>
        <div style="display:flex;flex-direction:column;gap:5px">
          ${
            neighbors.length
              ? neighbors
                  .map((nb) => {
                    const nbThumb = nb.evidenceId ? this.thumbUrls.get(nb.evidenceId) : undefined;
                    return `
                <button type="button" class="tcal-feed-item" data-tg-focus="${esc(nb.id)}" style="padding:6px 8px">
                  <div style="display:flex;align-items:center;gap:7px">
                    ${
                      nbThumb
                        ? `<img src="${nbThumb}" alt="${esc(nb.label)}" style="width:26px;height:26px;object-fit:cover;border-radius:5px;border:1px solid ${nb.color};flex-shrink:0" />`
                        : `<span class="tcal-dot" style="background:${nb.color}"></span>`
                    }
                    <div style="min-width:0;text-align:left">
                      <strong style="font-size:11.5px;display:block">${esc(nb.label)}</strong>
                      <div style="font-size:10.5px;color:var(--muted);margin-top:1px">${esc(nb.subtitle.slice(0, 48))}</div>
                    </div>
                  </div>
                </button>`;
                  })
                  .join('')
              : `<div style="font-size:11px;color:var(--muted)">${es ? 'Sin conexiones directas aún (nodo aislado).' : 'No linked nodes yet (orphan node).'}</div>`
          }
        </div>
      </div>
    `;

    const jumpBtn = body.querySelector<HTMLElement>('#tg-jump-cal');
    if (jumpBtn && node.dateIso) {
      jumpBtn.onclick = () => this.onJumpToDate(node.dateIso!);
    }
    body.querySelectorAll<HTMLElement>('[data-tg-focus]').forEach((btn) => {
      btn.onclick = () => {
        const nextId = btn.dataset.tgFocus;
        if (!nextId) return;
        this.selectedId = nextId;
        this.renderInspector();
      };
    });
  }

  private stepPhysics(tSec: number): void {
    if (!this.canvas) return;
    const W = this.canvas.width;
    const H = this.canvas.height;
    const cx = W / 2;
    const cy = H / 2;

    // 1. Pairwise node repulsion (Coulomb)
    for (let i = 0; i < this.nodes.length; i++) {
      const a = this.nodes[i];
      for (let j = i + 1; j < this.nodes.length; j++) {
        const b = this.nodes[j];
        const dx = b.x - a.x;
        const dy = b.y - a.y;
        const distSq = dx * dx + dy * dy + 16;
        const dist = Math.sqrt(distSq);
        const force = 2600 / distSq;
        const fx = (dx / dist) * force;
        const fy = (dy / dist) * force;
        a.vx -= fx;
        a.vy -= fy;
        b.vx += fx;
        b.vy += fy;
      }
    }

    // 2. Spring attraction along edges (Hooke)
    for (const e of this.edges) {
      const a = this.nodeById.get(e.source);
      const b = this.nodeById.get(e.target);
      if (!a || !b) continue;
      const dx = b.x - a.x;
      const dy = b.y - a.y;
      const dist = Math.sqrt(dx * dx + dy * dy) || 1;
      const ideal = e.kind === 'evidence' ? 88 : e.kind === 'deadline' ? 115 : 108;
      const k = e.dashed ? 0.008 : 0.016;
      const pull = (dist - ideal) * k;
      const fx = (dx / dist) * pull;
      const fy = (dy / dist) * pull;
      a.vx += fx;
      a.vy += fy;
      b.vx -= fx;
      b.vy -= fy;
    }

    // 3. Centering gravity (or Chronological X-anchor in Timeline Flow mode) + subtle organic float
    for (const n of this.nodes) {
      if (n === this.draggingNode) continue;

      if (this.mode === 'timeline' && n.timeNorm !== null) {
        const targetX = 88 + n.timeNorm * (W - 176);
        n.vx += (targetX - n.x) * 0.042;
        n.vy += (cy - n.y) * 0.008;
      } else {
        n.vx += (cx - n.x) * 0.0075;
        n.vy += (cy - n.y) * 0.0075;
      }

      // Gentle ambient Obsidian-like floating drift
      n.vx += Math.sin(tSec * 0.85 + n.phase) * 0.035;
      n.vy += Math.cos(tSec * 0.72 + n.phase * 1.3) * 0.035;

      // Damping & integration
      n.vx *= 0.86;
      n.vy *= 0.86;
      n.x += n.vx;
      n.y += n.vy;
    }
  }

  private draw(): void {
    if (!this.canvas || !this.ctx) return;
    const ctx = this.ctx;
    const W = this.canvas.width;
    const H = this.canvas.height;

    ctx.clearRect(0, 0, W, H);

    // Deep Obsidian midnight background
    const bg = ctx.createRadialGradient(W / 2, H / 2, 30, W / 2, H / 2, W * 0.7);
    bg.addColorStop(0, '#121b2c');
    bg.addColorStop(1, '#080d16');
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, W, H);

    // Subtle Timeline Axis guide in Timeline Flow mode
    if (this.mode === 'timeline') {
      ctx.save();
      ctx.strokeStyle = 'rgba(212, 168, 79, 0.22)';
      ctx.lineWidth = 1.5;
      ctx.setLineDash([6, 6]);
      ctx.beginPath();
      ctx.moveTo(48, H - 40);
      ctx.lineTo(W - 48, H - 40);
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = 'rgba(240, 202, 120, 0.65)';
      ctx.font = 'bold 10.5px monospace';
      ctx.textAlign = 'left';
      ctx.fillText('← EARLIER (PAST)', 50, H - 22);
      ctx.textAlign = 'right';
      ctx.fillText('LATER / DEADLINES (FUTURE) →', W - 50, H - 22);
      ctx.restore();
    }

    const focusId = this.hoveredId || this.selectedId;
    const spotlight = focusId ? this.getNeighborIds(focusId) : null;

    ctx.save();
    ctx.translate(W / 2 + this.camX, H / 2 + this.camY);
    ctx.scale(this.zoom, this.zoom);
    ctx.translate(-W / 2, -H / 2);

    // Draw connecting links
    for (const e of this.edges) {
      const a = this.nodeById.get(e.source);
      const b = this.nodeById.get(e.target);
      if (!a || !b) continue;
      const isLit = !spotlight || (spotlight.has(e.source) && spotlight.has(e.target));
      ctx.save();
      ctx.beginPath();
      if (e.dashed) ctx.setLineDash([5, 5]);
      ctx.moveTo(a.x, a.y);
      ctx.lineTo(b.x, b.y);
      ctx.strokeStyle = isLit
        ? e.kind === 'conflict'
          ? 'rgba(244, 114, 182, 0.65)'
          : e.kind === 'deadline'
            ? 'rgba(245, 158, 11, 0.65)'
            : 'rgba(148, 185, 232, 0.52)'
        : 'rgba(148, 163, 184, 0.12)';
      ctx.lineWidth = isLit ? 1.8 : 1;
      ctx.stroke();
      ctx.restore();
    }

    // Draw floating nodes & labels
    for (const n of this.nodes) {
      const isLit = !spotlight || spotlight.has(n.id);
      const isSel = n.id === this.selectedId;
      const isHov = n.id === this.hoveredId;

      ctx.save();
      ctx.globalAlpha = isLit ? 1 : 0.22;

      const thumbImg = n.evidenceId ? this.thumbImgs.get(n.evidenceId) : undefined;
      const drawR = thumbImg ? Math.max(n.radius, 18) : n.radius;
      if (thumbImg && n.radius < drawR) n.radius = drawR;

      // Soft outer halo on selected/hovered nodes
      if (isSel || isHov) {
        ctx.beginPath();
        ctx.arc(n.x, n.y, drawR + 7, 0, Math.PI * 2);
        ctx.fillStyle = `${n.color}33`;
        ctx.fill();
      }

      // Photo thumbnail inside circular clip when available, otherwise glowing dot
      if (thumbImg && thumbImg.naturalWidth > 0 && thumbImg.naturalHeight > 0) {
        ctx.save();
        ctx.beginPath();
        ctx.arc(n.x, n.y, drawR, 0, Math.PI * 2);
        ctx.clip();
        const side = Math.min(thumbImg.naturalWidth, thumbImg.naturalHeight);
        const sx = (thumbImg.naturalWidth - side) / 2;
        const sy = (thumbImg.naturalHeight - side) / 2;
        ctx.drawImage(thumbImg, sx, sy, side, side, n.x - drawR, n.y - drawR, drawR * 2, drawR * 2);
        ctx.restore();

        ctx.beginPath();
        ctx.arc(n.x, n.y, drawR, 0, Math.PI * 2);
        ctx.lineWidth = isSel ? 3 : 2.2;
        ctx.strokeStyle = isSel ? '#ffffff' : n.color;
        ctx.stroke();
      } else {
        ctx.beginPath();
        ctx.arc(n.x, n.y, drawR, 0, Math.PI * 2);
        ctx.fillStyle = n.color;
        ctx.fill();
        ctx.lineWidth = isSel ? 2.6 : 1.4;
        ctx.strokeStyle = isSel ? '#ffffff' : 'rgba(10, 15, 24, 0.85)';
        ctx.stroke();
      }

      // Node label right underneath
      ctx.textAlign = 'center';
      ctx.font = isSel || isHov ? 'bold 11.5px sans-serif' : '10.5px sans-serif';
      ctx.fillStyle = isSel || isHov ? '#ffffff' : '#cbd5e1';
      ctx.fillText(n.label, n.x, n.y + drawR + 14);
      ctx.restore();
    }

    ctx.restore();
  }

  private loop = (): void => {
    const tSec = (performance.now() - this.t0) / 1000;
    this.stepPhysics(tSec);
    this.draw();
    this.rafId = requestAnimationFrame(this.loop);
  };
}
