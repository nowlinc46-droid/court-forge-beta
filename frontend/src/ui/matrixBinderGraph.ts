/** Obsidian-Style Per-Matrix Binder Tabs (Opened from the 3D Desk Binder in User Recess Office).
 * Instead of clustering every matrix into one crowded web, each Matrix gets its own dedicated
 * physical Binder Tab with its own clean, spacious 60 FPS Obsidian node-and-link plot:
 *   1) Missing Refs & Proof Gaps Matrix
 *   2) Statutes & Rules Matrix
 *   3) Fact Clusters & Admissions Matrix
 *   4) Entities & Discovery Leads Matrix
 *   5) Sealed Exhibits Matrix
 *   6) Conflicts & Contradictions Matrix
 */
import { fetchOriginalEvidenceBlob, type CaseDetail, type EvidenceItem, type LanguageCode } from '../api/client';
import { evaluateEvidenceIntakePlan, loadSavedEvidenceIntakeRaw } from './evidenceIntakePlan';

function isImageExhibit(ev: EvidenceItem | undefined | null): boolean {
  if (!ev) return false;
  return ev.mime_type.startsWith('image/') || /\.(png|jpe?g|webp|gif|bmp)$/i.test(ev.filename || '');
}

export type MatrixBinderTabId =
  | 'admissibility'
  | 'missing_refs'
  | 'statutes'
  | 'clusters'
  | 'entities_leads'
  | 'exhibits'
  | 'conflicts';

export type MatrixGraphLayout = 'constellation' | 'orbit';

export interface MatrixGraphNode {
  id: string;
  role: 'hub' | 'source_exhibit' | 'item';
  label: string;
  subtitle: string;
  detail: string;
  badge: string;
  color: string;
  hollow?: boolean;
  radius: number;
  x: number;
  y: number;
  vx: number;
  vy: number;
  degree: number;
  phase: number;
  evidenceId?: string;
  isMissingGap?: boolean;
}

export interface MatrixGraphEdge {
  source: string;
  target: string;
  color: string;
  dashed?: boolean;
}

function maskPii(s: string): string {
  return String(s || '')
    .replace(/\b\d{3}-\d{2}-\d{4}\b/g, 'XXX-XX-XXXX')
    .replace(/\b\d{10,16}\b/g, (m) => `XXXX-${m.slice(-4)}`);
}

function esc(s: string): string {
  return maskPii(s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function buildTabGraphData(
  caseData: CaseDetail,
  tab: MatrixBinderTabId,
  width: number,
  height: number,
): { nodes: MatrixGraphNode[]; edges: MatrixGraphEdge[]; emptyMessage: string } {
  const nodes: MatrixGraphNode[] = [];
  const edges: MatrixGraphEdge[] = [];
  const byId = new Map<string, MatrixGraphNode>();
  const cx = width / 2;
  const cy = height / 2;

  const addNode = (
    id: string,
    role: MatrixGraphNode['role'],
    label: string,
    subtitle: string,
    detail: string,
    badge: string,
    color: string,
    baseRadius: number,
    extra: Partial<MatrixGraphNode> = {},
  ): MatrixGraphNode => {
    const existing = byId.get(id);
    if (existing) return existing;
    const angle = (nodes.length * 2.39996) % (Math.PI * 2);
    const spread = role === 'hub' ? 0 : 75 + Math.sqrt(nodes.length + 1) * 44;
    const n: MatrixGraphNode = {
      id,
      role,
      label,
      subtitle,
      detail,
      badge,
      color,
      radius: baseRadius,
      x: cx + Math.cos(angle) * Math.min(spread, width * 0.4),
      y: cy + Math.sin(angle) * Math.min(spread, height * 0.38),
      vx: 0,
      vy: 0,
      degree: 0,
      phase: nodes.length * 0.85,
      ...extra,
    };
    nodes.push(n);
    byId.set(id, n);
    return n;
  };

  const addEdge = (source: string, target: string, color: string, dashed = false): void => {
    if (source === target || !byId.has(source) || !byId.has(target)) return;
    if (
      edges.some(
        (e) =>
          (e.source === source && e.target === target) ||
          (e.source === target && e.target === source),
      )
    ) {
      return;
    }
    edges.push({ source, target, color, dashed });
    byId.get(source)!.degree++;
    byId.get(target)!.degree++;
  };

  const exhibitMapByBates = new Map<string, CaseDetail['evidence_items'][number]>();
  for (const ev of caseData.evidence_items || []) {
    exhibitMapByBates.set(ev.bates_number.toUpperCase(), ev);
  }

  const ensureSourceExhibitNode = (batesRaw: string | undefined, hubId: string, linkColor: string): string => {
    const bates = (batesRaw || '').trim().toUpperCase();
    const ev = exhibitMapByBates.get(bates);
    if (!ev) return hubId;
    const id = `src_${ev.id}`;
    addNode(
      id,
      'source_exhibit',
      ev.bates_number,
      ev.filename.slice(0, 42),
      `${ev.filename} (${ev.page_count || 1}p · ${(ev.size_bytes / 1024).toFixed(1)} KB) · Sealed in Safe`,
      `${ev.page_count || 1}p SEALED`,
      '#f0ca78',
      13.5,
      { evidenceId: ev.id },
    );
    addEdge(hubId, id, linkColor, false);
    return id;
  };

  const ms = caseData.matrix_summary;
  const caseLabel =
    caseData.case_number && !caseData.case_number.includes('[MISSING:')
      ? caseData.case_number
      : 'Active Case';

  if (tab === 'admissibility') {
    const rawIntake = loadSavedEvidenceIntakeRaw(caseData.id);
    const planItems = evaluateEvidenceIntakePlan(rawIntake, caseData);
    const sealedMatched = planItems.filter((it) => Boolean(it.matchedExhibit)).length;
    const totalMissing = planItems.reduce((acc, it) => acc + it.missingCount, 0);
    const hubId = 'hub_admissibility';
    addNode(
      hubId,
      'hub',
      'Admissibility Plan',
      `${planItems.length} declared · ${sealedMatched}/${planItems.length} sealed · ${totalMissing} steps open`,
      'Non-UPL Foundation Preparation Checklist mapping your raw-text Evidence Intake to public Rules of Evidence and sealed Vault exhibits. Final admissibility is always decided by the Judge.',
      `${planItems.length} ITEMS`,
      '#4ade80',
      16,
    );
    for (const item of planItems) {
      const itemNodeId = `adm_item_${item.id}`;
      const isSealed = Boolean(item.matchedExhibit);
      const itemColor = !isSealed ? '#f85149' : item.missingCount === 0 ? '#4ade80' : '#fbbf24';
      addNode(
        itemNodeId,
        'source_exhibit',
        item.rawLabel.slice(0, 26),
        `${item.categoryLabel} · ${isSealed ? `Matched ${item.matchedExhibit!.batesNumber}` : 'NOT ON PC YET'} · ${item.presentCount}/${item.requirements.length} present`,
        `${item.rawLabel} — ${item.presentCount} of ${item.requirements.length} foundation checks present, ${item.missingCount} missing. Next step: ${item.nextAction} (Non-UPL checklist — Judge decides admissibility).`,
        isSealed ? `✓ ${item.matchedExhibit!.batesNumber}` : 'NOT SEALED',
        itemColor,
        13,
        {
          hollow: !isSealed,
          evidenceId: item.matchedExhibit?.id,
          isMissingGap: !isSealed,
        },
      );
      addEdge(hubId, itemNodeId, isSealed ? 'rgba(74, 222, 128, 0.58)' : 'rgba(248, 81, 73, 0.6)', !isSealed);

      for (const req of item.requirements) {
        const reqNodeId = `adm_req_${item.id}_${req.id}`;
        const reqColor = req.status === 'present' ? '#4ade80' : req.status === 'missing' ? '#f85149' : '#fbbf24';
        const reqBadge = req.status === 'present' ? '✓ PRESENT' : req.status === 'missing' ? '✕ MISSING' : '• VERIFY';
        addNode(
          reqNodeId,
          'item',
          req.label.slice(0, 26),
          `${req.ruleCitation} · ${reqBadge}`,
          `${req.detail} — Next Action: ${req.actionStep}`,
          reqBadge,
          reqColor,
          req.status === 'missing' ? 10.5 : 9.5,
          {
            hollow: req.status !== 'present',
            isMissingGap: req.id === 'raw_file' && req.status === 'missing',
          },
        );
        addEdge(
          itemNodeId,
          reqNodeId,
          req.status === 'present'
            ? 'rgba(74, 222, 128, 0.55)'
            : req.status === 'missing'
              ? 'rgba(248, 81, 73, 0.65)'
              : 'rgba(251, 191, 36, 0.58)',
          req.status !== 'present',
        );
      }
    }
    return {
      nodes,
      edges,
      emptyMessage:
        'No raw evidence intake listed yet. Click "Edit Raw Evidence Intake" below (or open Guide → Step 3) to type the proof you have and generate your Admissibility Foundation Plan.',
    };
  }

  if (tab === 'missing_refs') {
    const gaps = ms?.referenced_evidence_gaps || [];
    const hubId = 'hub_missing';
    addNode(
      hubId,
      'hub',
      'Missing Proof Matrix',
      `${gaps.length} referenced item(s) not yet sealed in Vault`,
      'Files and internal exhibit tags cited inside your uploaded PDFs that have not yet been individually dropped onto your PC monitor.',
      `${gaps.length} GAPS`,
      '#f85149',
      16,
    );
    for (const gap of gaps) {
      const srcId = ensureSourceExhibitNode(gap.source_bates, hubId, 'rgba(240, 202, 120, 0.55)');
      const id = `gap_${gap.ref_id.replace(/[^a-zA-Z0-9]+/g, '_')}`;
      const isRaw = gap.ref_kind === 'raw_file';
      addNode(
        id,
        'item',
        gap.ref_id.slice(0, 28),
        `Cited in ${gap.source_bates} (p. ${gap.page_number}) · Not Sealed`,
        gap.snippet || `Referenced inside ${gap.source_bates} p. ${gap.page_number}. Drop the raw original onto your PC to seal.`,
        isRaw ? 'MISSING RAW FILE' : 'UNOFFERED REF',
        isRaw ? '#f85149' : '#fb923c',
        isRaw ? 12 : 10,
        { hollow: true, isMissingGap: true },
      );
      addEdge(srcId, id, isRaw ? 'rgba(248, 81, 73, 0.65)' : 'rgba(251, 146, 60, 0.58)', true);
    }
    return {
      nodes,
      edges,
      emptyMessage: 'Zero unoffered exhibit references detected — all referenced source files appear sealed.',
    };
  }

  if (tab === 'statutes') {
    const cites = ms?.statute_cites || [];
    const hubId = 'hub_statutes';
    addNode(
      hubId,
      'hub',
      'Statutes & Rules Matrix',
      `${cites.length} extracted citation(s) across ${caseLabel}`,
      'Verbatim Texas statutory & evidence citations extracted directly from your uploaded case files.',
      `${cites.length} CITES`,
      '#38bdf8',
      16,
    );
    const seen = new Set<string>();
    for (const st of cites) {
      const srcId = ensureSourceExhibitNode(st.bates_number, hubId, 'rgba(240, 202, 120, 0.5)');
      const norm = st.citation.trim().toLowerCase().replace(/[^a-z0-9]+/g, '_').slice(0, 36);
      const id = `st_${norm}`;
      if (!seen.has(id)) {
        seen.add(id);
        addNode(
          id,
          'item',
          st.citation.slice(0, 30),
          `Cited in ${st.bates_number} (p. ${st.page_number})`,
          st.detail || st.citation,
          'STATUTE',
          '#38bdf8',
          11.5,
        );
      }
      addEdge(srcId, id, 'rgba(56, 189, 248, 0.62)', false);
    }
    return {
      nodes,
      edges,
      emptyMessage: 'No statute citations extracted yet — drop pleadings or briefs onto your PC monitor to populate this matrix.',
    };
  }

  if (tab === 'clusters') {
    const clusters = ms?.word_group_clusters || [];
    const hubId = 'hub_clusters';
    addNode(
      hubId,
      'hub',
      'Fact Clusters Matrix',
      `${clusters.length} recurring theme(s) indexed across your Vault`,
      'Recurring factual concepts, admissions, and document themes grouped automatically across your sealed exhibits.',
      `${clusters.length} CLUSTERS`,
      '#c084fc',
      16,
    );
    for (const cl of clusters) {
      const id = `cl_${cl.id}`;
      addNode(
        id,
        'item',
        cl.label.slice(0, 28),
        `${cl.total_hits} hits across ${cl.exhibit_spread} exhibit(s)`,
        `Terms: ${cl.terms.join(', ')} · Appears in: ${cl.bates_numbers.slice(0, 12).join(', ')}${cl.bates_numbers.length > 12 ? ` (+${cl.bates_numbers.length - 12} more)` : ''}`,
        `${cl.total_hits} HITS`,
        '#c084fc',
        12.5,
      );
      addEdge(hubId, id, 'rgba(192, 132, 252, 0.6)', false);
      // Link up to 8 top exhibits per cluster so the graph stays airy and legible
      for (const b of cl.bates_numbers.slice(0, 8)) {
        const exId = ensureSourceExhibitNode(b, hubId, 'rgba(240, 202, 120, 0.25)');
        addEdge(id, exId, 'rgba(192, 132, 252, 0.5)', true);
      }
    }
    return {
      nodes,
      edges,
      emptyMessage: 'No recurring fact clusters indexed yet — upload case PDFs or emails to build topic links.',
    };
  }

  if (tab === 'entities_leads') {
    const leads = (ms?.discovery_leads || []).filter((l) => l.status !== 'rejected');
    const ents = ms?.extracted_entities || [];
    const hubId = 'hub_ent';
    addNode(
      hubId,
      'hub',
      'Entities & Leads Matrix',
      `${ents.length} entities · ${leads.length} discovery leads`,
      'People, companies, witnesses, and follow-up discovery leads extracted from your case records.',
      `${ents.length + leads.length} ITEMS`,
      '#60a5fa',
      16,
    );
    for (const l of leads.slice(0, 14)) {
      const srcId = ensureSourceExhibitNode(l.bates_number, hubId, 'rgba(240, 202, 120, 0.45)');
      const id = `lead_${l.id}`;
      addNode(
        id,
        'item',
        l.label.slice(0, 28),
        `Discovery Lead · ${l.bates_number} (p. ${l.page_number})`,
        l.detail || l.label,
        'LEAD',
        '#fbbf24',
        10.5,
      );
      addEdge(srcId, id, 'rgba(251, 191, 36, 0.58)', true);
    }
    const seenEnt = new Set<string>();
    for (const ent of ents.slice(0, 16)) {
      const k = ent.name.trim().toLowerCase();
      if (!k || seenEnt.has(k)) continue;
      seenEnt.add(k);
      const srcId = ensureSourceExhibitNode(ent.bates_number, hubId, 'rgba(240, 202, 120, 0.45)');
      const id = `ent_${k.replace(/[^a-z0-9]+/g, '_').slice(0, 30)}`;
      addNode(
        id,
        'item',
        ent.name.slice(0, 26),
        `${ent.role || 'Entity'} · ${ent.bates_number} (p. ${ent.page_number})`,
        ent.exact_quote || `${ent.name} (${ent.role})`,
        'ENTITY',
        '#60a5fa',
        10,
      );
      addEdge(srcId, id, 'rgba(96, 165, 250, 0.55)', false);
    }
    return {
      nodes,
      edges,
      emptyMessage: 'No entities or discovery leads extracted yet.',
    };
  }

  if (tab === 'conflicts') {
    const conflicts = (caseData.conflicts || []).filter((c) => c.status !== 'rejected');
    const clashes = ms?.detected_clashes || [];
    const hubId = 'hub_conflicts';
    addNode(
      hubId,
      'hub',
      'Conflicts Matrix',
      `${conflicts.length} logged · ${clashes.length} auto-detected`,
      'Contradictions and factual discrepancies mapped directly to their supporting Bates exhibits.',
      `${conflicts.length + clashes.length} CONFLICTS`,
      '#f472b6',
      16,
    );
    for (const cf of conflicts) {
      const id = `cf_${cf.id}`;
      addNode(
        id,
        'item',
        (cf.category || 'Conflict').slice(0, 26),
        cf.opposing_claim.slice(0, 48),
        `Opposing: ${cf.opposing_claim} — Rebuttal: ${cf.evidence_rebuttal}`,
        cf.status.toUpperCase(),
        '#f472b6',
        11.5,
      );
      const batesList = (cf.linked_bates || '').toUpperCase().match(/EX-\d+/g) || [];
      if (batesList.length) {
        batesList.forEach((b) => {
          const srcId = ensureSourceExhibitNode(b, hubId, 'rgba(240, 202, 120, 0.45)');
          addEdge(srcId, id, 'rgba(244, 114, 182, 0.65)', false);
        });
      } else {
        addEdge(hubId, id, 'rgba(244, 114, 182, 0.55)', true);
      }
    }
    for (let i = 0; i < clashes.length; i++) {
      const cl = clashes[i];
      const id = `clash_${i}`;
      addNode(
        id,
        'item',
        (cl.topic || cl.clash_type || 'Discrepancy').slice(0, 26),
        `${cl.bates_a} vs. ${cl.bates_b}`,
        `${cl.statement_a} VS. ${cl.statement_b} — ${cl.reason}`,
        'CLASH',
        '#fb7185',
        11,
      );
      const aId = ensureSourceExhibitNode(cl.bates_a, hubId, 'rgba(240, 202, 120, 0.4)');
      const bId = ensureSourceExhibitNode(cl.bates_b, hubId, 'rgba(240, 202, 120, 0.4)');
      addEdge(aId, id, 'rgba(251, 113, 133, 0.65)', true);
      addEdge(bId, id, 'rgba(251, 113, 133, 0.65)', true);
    }
    return {
      nodes,
      edges,
      emptyMessage: 'No contradictions logged yet. Review proposals in Discovery & Conflicts or upload opposing filings to detect clashes.',
    };
  }

  // Default: 'exhibits' — Sealed Exhibits grouped cleanly by Binder Tab (no massive single hub hairball!)
  const hubId = 'hub_exhibits';
  const items = caseData.evidence_items || [];
  addNode(
    hubId,
    'hub',
    caseLabel,
    `${items.length} sealed exhibits · ${ms?.counts?.fts_pages_indexed ?? 0} indexed pages`,
    'Your sealed exhibit vault grouped cleanly by binder section tab.',
    `${items.length} SEALED`,
    '#4ade80',
    16,
  );
  const tabGroups = new Map<string, string>();
  for (const ev of items) {
    const tabName = (ev.binder_tab || 'Tab 1 · General').trim();
    let groupId = tabGroups.get(tabName);
    if (!groupId) {
      groupId = `tabgrp_${tabGroups.size}`;
      tabGroups.set(tabName, groupId);
      addNode(
        groupId,
        'source_exhibit',
        tabName.slice(0, 26),
        'Binder Tab Group',
        `Sealed exhibits routed into ${tabName}.`,
        'TAB',
        '#58a6ff',
        13,
      );
      addEdge(hubId, groupId, 'rgba(88, 166, 255, 0.55)', false);
    }
    const id = `ex_${ev.id}`;
    addNode(
      id,
      'item',
      ev.bates_number,
      ev.filename.slice(0, 42),
      `${ev.filename} (${ev.page_count || 1}p · ${(ev.size_bytes / 1024).toFixed(1)} KB) · Sealed in Safe`,
      `${ev.page_count || 1}p`,
      '#f0ca78',
      10,
      { evidenceId: ev.id },
    );
    addEdge(groupId, id, 'rgba(240, 202, 120, 0.5)', false);
  }
  return {
    nodes,
    edges,
    emptyMessage: 'No sealed exhibits yet — drag files onto your User Recess Office PC monitor.',
  };
}

export class ObsidianMatrixBinderGraph {
  private readonly hostEl: HTMLElement;
  private readonly caseData: CaseDetail;
  private readonly lang: LanguageCode;
  private readonly onViewOriginal: (evidenceId: string) => void;
  private readonly onCloseToPc: () => void;
  private readonly onOpenEvidenceIntake?: () => void;

  private activeTab: MatrixBinderTabId = 'missing_refs';
  private layout: MatrixGraphLayout = 'constellation';
  private searchQuery = '';

  private canvas: HTMLCanvasElement | null = null;
  private ctx: CanvasRenderingContext2D | null = null;
  private nodes: MatrixGraphNode[] = [];
  private edges: MatrixGraphEdge[] = [];
  private emptyMessage = '';
  private byId = new Map<string, MatrixGraphNode>();

  private hoveredId: string | null = null;
  private selectedId: string | null = null;
  private draggingNode: MatrixGraphNode | null = null;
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
    onViewOriginal: (evidenceId: string) => void,
    onCloseToPc: () => void,
    onOpenEvidenceIntake?: () => void,
    initialTab?: MatrixBinderTabId,
  ) {
    this.hostEl = hostEl;
    this.caseData = caseData;
    this.lang = lang;
    this.onViewOriginal = onViewOriginal;
    this.onCloseToPc = onCloseToPc;
    this.onOpenEvidenceIntake = onOpenEvidenceIntake;

    // Respect explicit initialTab; otherwise prefer Admissibility Plan if populated, else Missing Refs if gaps exist, else Exhibits
    const intakeCnt = evaluateEvidenceIntakePlan(loadSavedEvidenceIntakeRaw(caseData.id), caseData).length;
    const gapCnt = caseData.matrix_summary?.counts?.referenced_evidence_gaps ?? 0;
    this.activeTab = initialTab || (intakeCnt > 0 ? 'admissibility' : gapCnt > 0 ? 'missing_refs' : 'exhibits');

    this.renderShell();
    this.loadTabGraph();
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
    const imgExhibits = (this.caseData.evidence_items || []).filter((ev) => isImageExhibit(ev));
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
            // Bump hit radius slightly on nodes displaying a photo thumbnail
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
          // Non-fatal: fall back cleanly to standard colored Obsidian dot
        });
    }
  }

  private getTabDefs(): Array<{ id: MatrixBinderTabId; icon: string; label: string; labelEs: string; count: number; accent: string }> {
    const ms = this.caseData.matrix_summary;
    const intakeCount = evaluateEvidenceIntakePlan(loadSavedEvidenceIntakeRaw(this.caseData.id), this.caseData).length;
    const conflictCount =
      (this.caseData.conflicts || []).filter((c) => c.status !== 'rejected').length +
      (ms?.detected_clashes?.length ?? 0);
    return [
      {
        id: 'admissibility',
        icon: '📋',
        label: 'Admissibility Plan',
        labelEs: 'Plan Admisibilidad',
        count: intakeCount,
        accent: '#4ade80',
      },
      {
        id: 'missing_refs',
        icon: '🔴',
        label: 'Missing Proof',
        labelEs: 'Faltantes',
        count: ms?.counts?.referenced_evidence_gaps ?? 0,
        accent: '#f85149',
      },
      {
        id: 'statutes',
        icon: '🔷',
        label: 'Statutes & Rules',
        labelEs: 'Estatutos',
        count: ms?.counts?.statute_cites ?? 0,
        accent: '#38bdf8',
      },
      {
        id: 'clusters',
        icon: '🟣',
        label: 'Fact Clusters',
        labelEs: 'Temas',
        count: ms?.counts?.word_group_clusters ?? 0,
        accent: '#c084fc',
      },
      {
        id: 'entities_leads',
        icon: '🔵',
        label: 'Entities & Leads',
        labelEs: 'Entidades',
        count: (ms?.counts?.entities_extracted ?? 0) + (ms?.counts?.discovery_leads ?? 0),
        accent: '#60a5fa',
      },
      {
        id: 'exhibits',
        icon: '🟡',
        label: 'Sealed Exhibits',
        labelEs: 'Sellados',
        count: this.caseData.evidence_items.length,
        accent: '#f0ca78',
      },
      {
        id: 'conflicts',
        icon: '⚡',
        label: 'Conflicts',
        labelEs: 'Conflictos',
        count: conflictCount,
        accent: '#f472b6',
      },
    ];
  }

  private renderShell(): void {
    const es = this.lang === 'es';
    const tabs = this.getTabDefs();

    this.hostEl.innerHTML = `
      <!-- Physical Binder Divider Tabs — 1 Clean Obsidian Matrix Plot Per Tab -->
      <div class="mbinder-tabs" role="tablist" aria-label="Matrix Binder Tabs">
        ${tabs
          .map(
            (t) => `
          <button type="button" role="tab" class="mbinder-tab ${t.id === this.activeTab ? 'active' : ''}" data-mb-tab="${t.id}" style="--tab-accent:${t.accent}">
            <span>${t.icon} ${es ? t.labelEs : t.label}</span>
            <span class="mbinder-tab-cnt">${t.count}</span>
          </button>`,
          )
          .join('')}
      </div>

      <div class="tgraph-layout" style="margin-top:10px">
        <div class="tgraph-stage-col">
          <div class="tgraph-toolbar" style="margin-bottom:8px">
            <div style="display:flex;align-items:center;gap:5px;flex-wrap:wrap">
              <button type="button" class="chip ${this.layout === 'constellation' ? 'active' : ''}" data-mg-layout="constellation">✦ ${es ? 'Constelación' : 'Constellation'}</button>
              <button type="button" class="chip ${this.layout === 'orbit' ? 'active' : ''}" data-mg-layout="orbit">◎ ${es ? 'Órbita Limpia' : 'Ring Orbit'}</button>
              <button type="button" class="btn-ghost" id="mg-reset-btn" style="padding:3px 9px;font-size:11px">⟳ ${es ? 'Centrar' : 'Reset View'}</button>
            </div>
            <input class="field" id="mg-search" value="${esc(this.searchQuery)}" style="margin:0;width:min(240px,100%);padding:4px 9px;font-size:11.5px" placeholder="${es ? 'Filtrar nodos en esta pestaña...' : 'Filter nodes in this matrix...'}" />
          </div>
          <div class="tgraph-canvas-wrap">
            <canvas id="mgraph-canvas" width="760" height="456"></canvas>
          </div>
          <div class="tgraph-hint">
            ${es ? 'Una matriz limpia por pestaña · Arrastra cualquier punto · Rueda para zoom · Clic para inspeccionar' : 'One clean matrix per binder tab · Drag any dot · Hover to spotlight · Scroll to zoom · Click to inspect'}
          </div>
        </div>
        <aside class="tcal-sidebar" id="mgraph-inspector" style="max-height:550px">
          <div style="font-size:11px;font-weight:700;color:var(--brass-bright);text-transform:uppercase;letter-spacing:0.7px;margin-bottom:8px">
            📒 ${es ? 'Inspector de Pestaña' : 'Matrix Tab Inspector'}
          </div>
          <div id="mgraph-inspector-body" style="font-size:12px;color:var(--muted);line-height:1.45;overflow-y:auto;flex:1"></div>
        </aside>
      </div>
    `;

    // Wire binder divider tabs
    this.hostEl.querySelectorAll<HTMLElement>('[data-mb-tab]').forEach((btn) => {
      btn.onclick = () => {
        const nextTab = btn.dataset.mbTab as MatrixBinderTabId;
        if (!nextTab || nextTab === this.activeTab) return;
        this.activeTab = nextTab;
        this.searchQuery = '';
        this.camX = 0;
        this.camY = 0;
        this.zoom = 1;
        this.hostEl.querySelectorAll<HTMLElement>('[data-mb-tab]').forEach((b) => {
          b.classList.toggle('active', b.dataset.mbTab === nextTab);
        });
        const sInp = this.hostEl.querySelector<HTMLInputElement>('#mg-search');
        if (sInp) sInp.value = '';
        this.loadTabGraph();
      };
    });

    this.hostEl.querySelectorAll<HTMLElement>('[data-mg-layout]').forEach((btn) => {
      btn.onclick = () => {
        const next = (btn.dataset.mgLayout as MatrixGraphLayout) || 'constellation';
        this.layout = next;
        this.hostEl.querySelectorAll<HTMLElement>('[data-mg-layout]').forEach((b) => {
          b.classList.toggle('active', b.dataset.mgLayout === next);
        });
      };
    });

    const searchInp = this.hostEl.querySelector<HTMLInputElement>('#mg-search');
    if (searchInp) {
      searchInp.oninput = () => {
        this.searchQuery = searchInp.value.trim().toLowerCase();
      };
    }

    this.hostEl.querySelector<HTMLElement>('#mg-reset-btn')?.addEventListener('click', () => {
      this.camX = 0;
      this.camY = 0;
      this.zoom = 1;
    });

    this.wireCanvasPointerEvents();
  }

  private wireCanvasPointerEvents(): void {
    this.canvas = this.hostEl.querySelector<HTMLCanvasElement>('#mgraph-canvas');
    if (!this.canvas) return;
    this.ctx = this.canvas.getContext('2d');

    const toWorld = (clientX: number, clientY: number): { wx: number; wy: number } => {
      const rect = this.canvas!.getBoundingClientRect();
      const sx = ((clientX - rect.left) / rect.width) * this.canvas!.width;
      const sy = ((clientY - rect.top) / rect.height) * this.canvas!.height;
      return {
        wx: (sx - this.canvas!.width / 2 - this.camX) / this.zoom + this.canvas!.width / 2,
        wy: (sy - this.canvas!.height / 2 - this.camY) / this.zoom + this.canvas!.height / 2,
      };
    };

    const hitTest = (wx: number, wy: number): MatrixGraphNode | null => {
      for (let i = this.nodes.length - 1; i >= 0; i--) {
        const n = this.nodes[i];
        if (Math.hypot(n.x - wx, n.y - wy) <= n.radius + 7) return n;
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
      if (this.canvas) this.canvas.style.cursor = hit ? 'pointer' : 'grab';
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

  private loadTabGraph(): void {
    const W = this.canvas?.width || 760;
    const H = this.canvas?.height || 456;
    const built = buildTabGraphData(this.caseData, this.activeTab, W, H);
    this.nodes = built.nodes;
    this.edges = built.edges;
    this.emptyMessage = built.emptyMessage;
    this.byId.clear();
    this.nodes.forEach((n) => this.byId.set(n.id, n));
    this.hoveredId = null;
    this.draggingNode = null;

    // Select first real item node (or hub if empty)
    const firstItem = this.nodes.find((n) => n.role === 'item') || this.nodes[0] || null;
    this.selectedId = firstItem?.id || null;
    this.renderInspector();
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
    const body = this.hostEl.querySelector<HTMLElement>('#mgraph-inspector-body');
    if (!body) return;
    const es = this.lang === 'es';
    const node = this.selectedId ? this.byId.get(this.selectedId) : null;
    const itemCount = this.nodes.filter((n) => n.role === 'item').length;

    if (!node) {
      body.innerHTML = `<p style="color:var(--muted)">${esc(this.emptyMessage)}</p>`;
      return;
    }

    const neighborIds = Array.from(this.getNeighborIds(node.id)).filter((id) => id !== node.id);
    const neighbors = neighborIds
      .map((id) => this.byId.get(id))
      .filter((n): n is MatrixGraphNode => Boolean(n));

    const selectedThumbUrl = node.evidenceId ? this.thumbUrls.get(node.evidenceId) : undefined;
    body.innerHTML = `
      ${itemCount === 0 ? `<div class="callout" style="margin-bottom:8px;font-size:11.5px">${esc(this.emptyMessage)}</div>` : ''}
      <div class="tcal-day-item" style="margin-top:0;border-color:${node.color}">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap">
          <strong style="color:#fff;font-size:13.5px;overflow-wrap:anywhere">${esc(node.label)}</strong>
          <span class="tag info" style="border-color:${node.color};color:${node.color}">${esc(node.badge)}</span>
        </div>
        ${
          selectedThumbUrl
            ? `<div style="margin-top:8px"><img src="${selectedThumbUrl}" alt="${esc(node.label)}" id="mg-thumb-preview" style="width:100%;max-height:150px;object-fit:cover;border-radius:7px;border:1px solid rgba(240,202,120,0.45);cursor:pointer;display:block" title="${es ? 'Clic para abrir foto completa' : 'Click to open full original photo'}" /></div>`
            : ''
        }
        <div style="font-size:11.5px;color:var(--brass-bright);margin-top:4px">${esc(node.subtitle)}</div>
        <p style="font-size:11.8px;color:#cbd5e1;margin:6px 0 0;line-height:1.45">${esc(node.detail)}</p>
        ${
          node.evidenceId
            ? `<button type="button" class="btn-brass" id="mg-view-orig" style="margin-top:9px;width:100%;padding:5px 10px;font-size:11.5px">👁 ${es ? 'Ver Archivo Original' : 'View Untouched Original'}</button>`
            : node.isMissingGap
              ? `<button type="button" class="btn-brass" id="mg-drop-pc" style="margin-top:9px;width:100%;padding:5px 10px;font-size:11.5px">🖥️ ${es ? 'Volver a PC para Subir Archivo' : 'Return to PC to Drop Missing File'}</button>`
              : ''
        }
        ${
          this.activeTab === 'admissibility' && this.onOpenEvidenceIntake
            ? `<button type="button" class="btn-ghost" id="mg-edit-ev-intake" style="margin-top:7px;width:100%;padding:5px 10px;font-size:11.5px">✎ ${es ? 'Editar Lista de Pruebas (Texto)' : 'Edit Raw Evidence Intake'}</button>`
            : ''
        }
      </div>
      <div style="margin-top:10px">
        <div style="font-size:10.5px;font-weight:700;color:var(--muted);text-transform:uppercase;letter-spacing:0.6px;margin-bottom:6px">
          🔗 ${es ? 'Conexiones en Esta Matriz' : 'Links in This Matrix'} (${neighbors.length})
        </div>
        <div style="display:flex;flex-direction:column;gap:5px">
          ${neighbors
            .map((nb) => {
              const nbThumb = nb.evidenceId ? this.thumbUrls.get(nb.evidenceId) : undefined;
              return `
              <button type="button" class="tcal-feed-item" data-mg-focus="${esc(nb.id)}" style="padding:6px 8px">
                <div style="display:flex;align-items:center;gap:7px">
                  ${
                    nbThumb
                      ? `<img src="${nbThumb}" alt="${esc(nb.label)}" style="width:28px;height:28px;object-fit:cover;border-radius:5px;border:1px solid ${nb.color};flex-shrink:0" />`
                      : `<span class="tcal-dot" style="background:${nb.hollow ? 'transparent' : nb.color};border:${nb.hollow ? `2px dashed ${nb.color}` : 'none'}"></span>`
                  }
                  <div style="min-width:0;text-align:left">
                    <strong style="font-size:11.5px;display:block">${esc(nb.label)}</strong>
                    <div style="font-size:10.5px;color:var(--muted);margin-top:1px">${esc(nb.subtitle.slice(0, 52))}</div>
                  </div>
                </div>
              </button>`;
            })
            .join('')}
        </div>
      </div>
    `;

    body.querySelector<HTMLElement>('#mg-view-orig')?.addEventListener('click', () => {
      if (node.evidenceId) this.onViewOriginal(node.evidenceId);
    });
    body.querySelector<HTMLElement>('#mg-thumb-preview')?.addEventListener('click', () => {
      if (node.evidenceId) this.onViewOriginal(node.evidenceId);
    });
    body.querySelector<HTMLElement>('#mg-drop-pc')?.addEventListener('click', () => {
      this.onCloseToPc();
    });
    body.querySelector<HTMLElement>('#mg-edit-ev-intake')?.addEventListener('click', () => {
      this.onOpenEvidenceIntake?.();
    });
    body.querySelectorAll<HTMLElement>('[data-mg-focus]').forEach((btn) => {
      btn.onclick = () => {
        const nextId = btn.dataset.mgFocus;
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

    for (let i = 0; i < this.nodes.length; i++) {
      const a = this.nodes[i];
      for (let j = i + 1; j < this.nodes.length; j++) {
        const b = this.nodes[j];
        const dx = b.x - a.x;
        const dy = b.y - a.y;
        const distSq = dx * dx + dy * dy + 24;
        const dist = Math.sqrt(distSq);
        const force = 3100 / distSq;
        const fx = (dx / dist) * force;
        const fy = (dy / dist) * force;
        a.vx -= fx;
        a.vy -= fy;
        b.vx += fx;
        b.vy += fy;
      }
    }

    for (const e of this.edges) {
      const a = this.byId.get(e.source);
      const b = this.byId.get(e.target);
      if (!a || !b) continue;
      const dx = b.x - a.x;
      const dy = b.y - a.y;
      const dist = Math.sqrt(dx * dx + dy * dy) || 1;
      const ideal = e.dashed ? 124 : 108;
      const pull = (dist - ideal) * 0.015;
      const fx = (dx / dist) * pull;
      const fy = (dy / dist) * pull;
      a.vx += fx;
      a.vy += fy;
      b.vx -= fx;
      b.vy -= fy;
    }

    for (const n of this.nodes) {
      if (n === this.draggingNode) continue;
      if (this.layout === 'orbit') {
        const targetR = n.role === 'hub' ? 0 : n.role === 'source_exhibit' ? 92 : 178;
        if (targetR === 0) {
          n.vx += (cx - n.x) * 0.06;
          n.vy += (cy - n.y) * 0.06;
        } else {
          const dx = n.x - cx;
          const dy = n.y - cy;
          const curR = Math.sqrt(dx * dx + dy * dy) || 1;
          const err = targetR - curR;
          n.vx += (dx / curR) * err * 0.032;
          n.vy += (dy / curR) * err * 0.032;
        }
      } else {
        const pull = n.role === 'hub' ? 0.025 : 0.007;
        n.vx += (cx - n.x) * pull;
        n.vy += (cy - n.y) * pull;
      }

      n.vx += Math.sin(tSec * 0.8 + n.phase) * 0.032;
      n.vy += Math.cos(tSec * 0.68 + n.phase * 1.2) * 0.032;

      n.vx *= 0.85;
      n.vy *= 0.85;
      n.x += n.vx;
      n.y += n.vy;
    }
  }

  private draw(): void {
    if (!this.canvas || !this.ctx) return;
    const ctx = this.ctx;
    const W = this.canvas.width;
    const H = this.canvas.height;

    const bg = ctx.createRadialGradient(W / 2, H / 2, 30, W / 2, H / 2, W * 0.72);
    bg.addColorStop(0, '#121c2e');
    bg.addColorStop(1, '#070b14');
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, W, H);

    const q = this.searchQuery;
    const focusId = this.hoveredId || this.selectedId;
    const spotlight = !q && focusId ? this.getNeighborIds(focusId) : null;

    ctx.save();
    ctx.translate(W / 2 + this.camX, H / 2 + this.camY);
    ctx.scale(this.zoom, this.zoom);
    ctx.translate(-W / 2, -H / 2);

    if (this.layout === 'orbit') {
      ctx.save();
      ctx.strokeStyle = 'rgba(212, 168, 79, 0.12)';
      ctx.setLineDash([4, 6]);
      [92, 178].forEach((r) => {
        ctx.beginPath();
        ctx.arc(W / 2, H / 2, r, 0, Math.PI * 2);
        ctx.stroke();
      });
      ctx.restore();
    }

    for (const e of this.edges) {
      const a = this.byId.get(e.source);
      const b = this.byId.get(e.target);
      if (!a || !b) continue;
      const isLit = !spotlight || (spotlight.has(e.source) && spotlight.has(e.target));
      ctx.save();
      ctx.beginPath();
      if (e.dashed) ctx.setLineDash([5, 5]);
      ctx.moveTo(a.x, a.y);
      ctx.lineTo(b.x, b.y);
      ctx.strokeStyle = isLit ? e.color : 'rgba(148, 163, 184, 0.12)';
      ctx.lineWidth = isLit ? 1.8 : 0.9;
      ctx.stroke();
      ctx.restore();
    }

    for (const n of this.nodes) {
      const matchesSearch =
        !q ||
        n.label.toLowerCase().includes(q) ||
        n.subtitle.toLowerCase().includes(q) ||
        n.detail.toLowerCase().includes(q);
      const isLit = q ? matchesSearch : !spotlight || spotlight.has(n.id);
      const isSel = n.id === this.selectedId;
      const isHov = n.id === this.hoveredId;

      ctx.save();
      ctx.globalAlpha = isLit ? 1 : 0.2;

      const thumbImg = n.evidenceId ? this.thumbImgs.get(n.evidenceId) : undefined;
      const drawR = thumbImg ? Math.max(n.radius, 18) : n.radius;
      if (thumbImg && n.radius < drawR) n.radius = drawR;

      if (isSel || isHov || (q && matchesSearch)) {
        ctx.beginPath();
        ctx.arc(n.x, n.y, drawR + 7, 0, Math.PI * 2);
        ctx.fillStyle = `${n.color}33`;
        ctx.fill();
      }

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
        if (n.hollow) {
          ctx.fillStyle = 'rgba(248, 81, 73, 0.14)';
          ctx.fill();
          ctx.setLineDash([4, 3]);
          ctx.lineWidth = isSel ? 2.8 : 2.2;
          ctx.strokeStyle = isSel ? '#ffffff' : n.color;
          ctx.stroke();
          ctx.setLineDash([]);
        } else {
          ctx.fillStyle = n.color;
          ctx.fill();
          ctx.lineWidth = isSel ? 2.6 : 1.4;
          ctx.strokeStyle = isSel ? '#ffffff' : 'rgba(7, 11, 20, 0.85)';
          ctx.stroke();
        }
      }

      ctx.textAlign = 'center';
      ctx.font = isSel || isHov ? 'bold 11.5px sans-serif' : '10.5px sans-serif';
      ctx.fillStyle = isSel || isHov ? '#ffffff' : '#d5e0ee';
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
