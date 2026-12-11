/** CourtForge Online (Pro Se Edition v1) Frontend Entrypoint. */
import './styles.css';
import { initReviewHighlighter } from './ui/reviewHighlighter';
import { renderLawLibraryRulePackCard, wireMatrixPanelEvents } from './ui/matrixPanels';
import { renderClerkDeskEdu } from './ui/clerkDeskEduDrawer';
import { LibraryVideoTheater } from './ui/libraryVideoTheater';
import { DualActionHoverController } from './ui/dualActionHover';
import {
  CourthouseTourController,
  isCourthouseTourCompleted,
  resetCourthouseTourForCase,
  type TourStopRoom,
} from './ui/courthouseTour';
import {
  VoiceDictationHelper,
  extractInterviewPrepItems,
  isDeskPcIntakeCompleted,
  markDeskPcIntakeCompleted,
  resetDeskPcIntakeForCase,
} from './ui/deskPcIntake';
import {
  createGateAState,
  renderGateAConfirmationHtml,
  wireGateAConfirmationHandlers,
} from './ui/intakeGateA';
import {
  checkRoomGate,
  renderPipelinePillHtml,
  type PipelineRoomTarget,
} from './ui/pipelineGate';
import {
  computeSuggestedStartRoom,
  renderTexasStandardsChecklistHtml,
  saveInterviewPrepItems,
  toggleInterviewPrepVerified,
  toggleStandardNotApplicable,
  type StandardsRoomTarget,
} from './ui/texasStandardsChecklist';
import { ObsidianMatrixBinderGraph, type MatrixBinderTabId } from './ui/matrixBinderGraph';
import {
  acceptEvidenceIntakeLabel,
  evaluateEvidenceIntakePlan,
  loadAcceptedEvidenceLabels,
  loadSavedEvidenceIntakeRaw,
  rejectEvidenceIntakeLabel,
  saveEvidenceIntakeRaw,
} from './ui/evidenceIntakePlan';
import { ObsidianTimelineGraph } from './ui/timelineGraph';
import {
  buildInitialCalendarState,
  renderInteractiveTimelineCalendar,
  type TimelineCalendarState,
} from './ui/timelineCalendar';
import { getSingleRulePayload, type SingleRuleViewerPayload } from './ui/texasRuleChips';
import { getTexasSubjectEdu } from './ui/texasSubjectEdu';
import {
  resetSpokenEduForCase,
  speakEduTextNow,
  speakOnceOnFirstEncounter,
  stopEduVoice,
} from './ui/eduVoiceNarrator';
import {
  TEXAS_GENERAL_FILING_OPTIONS,
  buildPrintableFinalFilingHtml,
  countLawNotebooks,
  getCaseNotebookEntries,
  renderDraftNotebookHtml,
  renderFinalNotebookHtml,
  renderLawCatalogHtml,
  type LawCatalogCategory,
} from './ui/lawLibraryNotebooks';
import {
  createInitialTemplatesShelfState,
  getMotionDrawerTitle,
  renderTemplatesShelfHtml,
  wireTemplatesShelfHandlers,
} from './ui/lawLibraryTemplatesShelf';
import {
  addClaimElement,
  addCustomDeadline,
  addLedgerEntry,
  addObjectionLog,
  addServiceProof,
  addTimelineEvent,
  addWitness,
  applyIntakeDebrief,
  attachAutoTranscript,
  createDraftFiling,
  decideConflictProposal,
  decideDiscoveryProposal,
  deleteClaimElement,
  deleteCustomDeadline,
  deleteDraftFiling,
  deleteEvidenceItem,
  deleteLedgerEntry,
  deleteObjectionLog,
  deleteServiceProof,
  deleteWitness,
  downloadClickableBinderPdf,
  downloadDeadlinesIcs,
  downloadDraftDocx,
  downloadEfileEnvelopeZip,
  downloadPortableArchiveZip,
  fetchAuthStatus,
  fetchDefaultCase,
  fetchEfilePreflight,
  fetchMissingFieldsAudit,
  fetchOriginalEvidenceBlob,
  fetchOriginalEvidenceDetails,
  fetchOriginalPdfMeta,
  fetchOriginalPdfPageBlob,
  intakeAndAutoReadFile,
  intakeEmailFile,
  intakeZipArchive,
  logFilingReceipt,
  loginAccount,
  logoutAccount,
  markDiscoveryServed,
  parseIntakeDebrief,
  patchCase,
  patchJurorSeat,
  promoteDraftFiling,
  registerAccount,
  resetBlankWorkspace,
  scanExhibitFacts,
  sealLargeMediaReceipt,
  searchCourtListener,
  toggleCustomDeadline,
  toggleDiscoveryReceived,
  updateClaimElement,
  updateDraftFiling,
  updateEvidenceMetadata,
  updateObjectionLog,
  updateServiceProof,
  updateTranscriptTextExhibit,
  updateWitness,
  type AuthStatus,
  type CaseDetail,
  type DebriefParseResponse,
  type DraftTemplateId,
  type IntakeAutoReadResponse,
  type LanguageCode,
  type ProceedingType,
  type RoomId,
} from './api/client';
import { I18N, ROOM_META, WIZARD_STEPS } from './i18n/translations';
import type { ClerkStationId, CourtroomStationId, LawLibraryStationId, MotionCabinetDrawerId, RotundaScene } from './scene/rotundaScene';
import {
  renderExhibitMatrixHtml,
  renderRoomHtml,
  type VaultFilter,
  type VaultViewMode,
} from './ui/roomDrawer';
import {
  COURTHOUSE_WIZARD_ORDER,
  buildSpokenBriefingText,
  getStepGateBadge,
  renderWizardBorderGuideHtml,
} from './ui/wizardBorderGuide';

// HTML escape helper for all untrusted document/API text interpolated into innerHTML
function escHtml(s: string | null | undefined): string {
  return String(s ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

// Keep --topbar-h synced to actual wrapped #topbar height so #drawer / #workbench2d / #toast NEVER overlap it
const topbarEl = document.getElementById('topbar');
if (topbarEl) {
  const syncTopbarHeight = () => {
    const h = Math.ceil(topbarEl.getBoundingClientRect().height) + 22;
    document.documentElement.style.setProperty('--topbar-h', `${h}px`);
  };
  syncTopbarHeight();
  if (typeof ResizeObserver !== 'undefined') {
    new ResizeObserver(syncTopbarHeight).observe(topbarEl);
  }
  window.addEventListener('resize', syncTopbarHeight);
}

// Keep --dock-h synced to actual wrapped #bottom-dock height so #drawer NEVER overlaps dock pills
const dockEl = document.getElementById('bottom-dock');
if (dockEl) {
  const syncDockHeight = () => {
    const h = Math.ceil(dockEl.getBoundingClientRect().height) + 22;
    document.documentElement.style.setProperty('--dock-h', `${h}px`);
  };
  syncDockHeight();
  if (typeof ResizeObserver !== 'undefined') {
    new ResizeObserver(syncDockHeight).observe(dockEl);
  }
  window.addEventListener('resize', syncDockHeight);
} else {
  document.documentElement.style.setProperty('--dock-h', '14px');
}

// Global runtime error banner
window.onerror = (msg, src, line) => {
  const b = document.getElementById('errbox');
  if (b) {
    b.style.display = 'block';
    b.textContent += `ERROR: ${String(msg)} @${String(src || '').split('/').pop()}:${line}\n`;
  }
};
window.onunhandledrejection = (ev) => {
  const b = document.getElementById('errbox');
  if (b) {
    b.style.display = 'block';
    b.textContent += `REJECTION: ${String(ev.reason?.message || ev.reason || 'unknown')}\n`;
  }
};

let currentCase: CaseDetail | null = null;
let lang: LanguageCode = 'en';
let viewMode: '3d' | '2d' = '3d';
let activeRoom: RoomId | null = null;
let activeTab: 'tool' | 'edu' = 'tool';
let vaultViewMode: VaultViewMode = 'cards';
let vaultFilter: VaultFilter = 'all';
let vaultAdmissibilityIdx = 0;
const sessionLocalFiles = new Map<string, File>();
let wizardStep = 0;
let toastTimer: number | undefined;

function pickLocalFileOnce(accept: string): Promise<File | null> {
  return new Promise((resolve) => {
    const inp = document.createElement('input');
    inp.type = 'file';
    inp.accept = accept;
    inp.style.display = 'none';
    document.body.appendChild(inp);
    let settled = false;
    const finish = (f: File | null) => {
      if (settled) return;
      settled = true;
      inp.remove();
      resolve(f);
    };
    inp.onchange = () => finish(inp.files?.[0] ?? null);
    inp.addEventListener('cancel', () => finish(null));
    inp.click();
  });
}

function showToast(msg: string): void {
  const t = document.getElementById('toast')!;
  t.textContent = msg;
  t.style.display = 'block';
  window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => {
    t.style.display = 'none';
  }, 4000);
}

// Lazy-loaded 3D Stone-Pillar Round Courthouse (code-split Three.js chunk)
const sceneContainer = document.getElementById('scene')!;
const hoverCtrl = new DualActionHoverController();
const wCanvas = document.getElementById('wiz-canvas') as HTMLCanvasElement;
const wCtx = wCanvas.getContext('2d')!;
let rotunda: RotundaScene | null = null;
let rotundaLoadPromise: Promise<RotundaScene> | null = null;

function drawWizardCanvasFrame(t: number): void {
  wCtx.clearRect(0, 0, wCanvas.width, wCanvas.height);
  const cx = wCanvas.width / 2;
  const cy = wCanvas.height / 2 + 20;
  wCtx.strokeStyle = 'rgba(212, 168, 79, 0.35)';
  wCtx.lineWidth = 1.2;
  for (let i = 0; i < 3; i++) {
    const r = 65 + i * 52 + Math.sin(t * 0.8 + i) * 5;
    wCtx.beginPath();
    wCtx.ellipse(cx, cy, r * 1.9, r * 0.65, 0, 0, Math.PI * 2);
    wCtx.stroke();
  }
  for (let i = 0; i < 12; i++) {
    const a = t * 0.12 + i * (Math.PI / 6);
    const x = cx + Math.cos(a) * 230;
    const y = cy + Math.sin(a) * 75;
    wCtx.fillStyle = i % 2 === 0 ? 'rgba(240,202,120,0.65)' : 'rgba(88,166,255,0.45)';
    wCtx.beginPath();
    wCtx.arc(x, y, 3.2, 0, Math.PI * 2);
    wCtx.fill();
  }
}

function syncInteriorHud(): void {
  const hud = document.getElementById('interior-hud');
  const titleEl = document.getElementById('ihud-title');
  const trackEl = document.getElementById('ihud-track');
  const subEl = document.getElementById('ihud-sub');
  const fullBtn = document.getElementById('ihud-open-full');
  const calBtn = document.getElementById('ihud-open-calendar');
  const bindBtn = document.getElementById('ihud-open-binder');
  const replayTourBtn = document.getElementById('ihud-replay-tour');
  const pcIntakeBtn = document.getElementById('ihud-pc-intake');
  const lawExitBtn = document.getElementById('law-exit-rotunda');
  if (!hud) return;
  const active = rotunda?.getActiveScene() || 'lobby';
  if (lawExitBtn) lawExitBtn.classList.toggle('hidden', active !== 'law_library');
  // Law Library uses pure independent 3D clicks with ZERO top header bar
  const inInterior = active === 'clerk_office' || active === 'recess_office' || active === 'courtroom';
  hud.classList.toggle('hidden', !inInterior);
  if (!inInterior) return;

  if (replayTourBtn) replayTourBtn.style.display = active === 'courtroom' ? 'inline-flex' : 'none';
  if (pcIntakeBtn) {
    const showPcBtn = active === 'recess_office' && Boolean(currentCase);
    pcIntakeBtn.style.display = showPcBtn ? 'inline-flex' : 'none';
    if (showPcBtn && currentCase) {
      const done = isDeskPcIntakeCompleted(currentCase.id, currentCase);
      pcIntakeBtn.textContent = done ? '🎙️ Intake Interview' : '🎙️ Start One-Time Intake';
    }
  }

  if (active === 'courtroom') {
    const pickingSeat = isSeatSelectionPendingForCurrentCase();
    const roleLabel = currentCase?.party_role === 'defendant' ? 'DEFENDANT' : 'PLAINTIFF';
    if (titleEl) {
      titleEl.textContent = pickingSeat
        ? '⚖️ Courtroom · Choose Your Seat'
        : '⚖️ Courtroom · 3D Hearing Hall';
    }
    if (trackEl) {
      trackEl.style.display = '';
      trackEl.textContent = pickingSeat ? 'TX · TRCP · PICK A SEAT' : `TX · TRCP · ${roleLabel}`;
    }
    if (subEl) {
      subEl.style.display = '';
      subEl.textContent = pickingSeat
        ? 'Click the PLAINTIFF or DEFENDANT counsel table to choose your role and start your Texas orientation'
        : 'Click your seat for Trial Checklist · Click the other table to switch role · Click Bench or Witness Stand';
    }
    if (bindBtn) bindBtn.style.display = 'none';
    if (calBtn) calBtn.style.display = 'none';
    if (fullBtn) {
      fullBtn.style.display = '';
      fullBtn.textContent = '📋 Open Full Courtroom Prep';
    }
  } else if (active === 'recess_office') {
    const sealed = currentCase?.truth?.counts?.evidence_sealed ?? 0;
    if (titleEl) titleEl.textContent = '🖥️ User Recess Office · PC & Wall Safe';
    if (trackEl) {
      trackEl.style.display = '';
      trackEl.textContent = `🔐 ${sealed} ${sealed === 1 ? 'FILE IN SAFE' : 'FILES IN SAFE'}`;
    }
    if (subEl) {
      subEl.style.display = '';
      subEl.textContent = 'Drop files on PC · Click Wall Safe for Vault · Click Desk Binder for Matrix · Click Wall Calendar';
    }
    if (bindBtn) bindBtn.style.display = 'inline-flex';
    if (calBtn) calBtn.style.display = 'inline-flex';
    if (fullBtn) {
      fullBtn.style.display = '';
      fullBtn.textContent = '🔐 Open Wall Safe (Vault)';
    }
  } else {
    if (titleEl) titleEl.textContent = "🪟 Clerk's Office · 3D Workstation";
    if (trackEl) {
      trackEl.style.display = '';
      if (currentCase) {
        trackEl.textContent = `${currentCase.cartridge.short} · ${currentCase.proceeding_profile.short}`;
      }
    }
    if (subEl) {
      subEl.style.display = '';
      subEl.textContent = 'Click any desk tool or wall pegboard item';
    }
    if (bindBtn) bindBtn.style.display = 'none';
    if (calBtn) calBtn.style.display = 'none';
    if (fullBtn) {
      fullBtn.style.display = '';
      fullBtn.textContent = '📋 Open Full Clerk Workstation';
    }
  }
}

let timelineCalState: TimelineCalendarState | null = null;
let timelineCalViewMode: 'calendar' | 'graph' | 'checklist' = 'calendar';
let activeTimelineGraph: ObsidianTimelineGraph | null = null;
let activeMatrixBinderGraph: ObsidianMatrixBinderGraph | null = null;
let libraryTheater: LibraryVideoTheater | null = null;
const pcDictation = new VoiceDictationHelper();

function closeMatrixBinderGraphModal(): void {
  activeMatrixBinderGraph?.destroy();
  activeMatrixBinderGraph = null;
  document.getElementById('matrix-graph-backdrop')?.classList.add('hidden');
}

function openMatrixBinderGraphModal(initialTab?: MatrixBinderTabId): void {
  if (!currentCase) return;
  closeDrawer();
  closeDeskEduDrawer();
  closeTimelineCalendarModal();
  closeLibraryVideoTheater();
  const backdrop = document.getElementById('matrix-graph-backdrop');
  const body = document.getElementById('mgraph-body');
  const titleEl = document.getElementById('mgraph-modal-title');
  if (!backdrop || !body) return;
  if (titleEl) {
    titleEl.textContent = `${currentCase.case_number} · Full Case Matrix Index (Obsidian Plot)`;
  }
  activeMatrixBinderGraph?.destroy();
  const cidNow = currentCase.id;
  activeMatrixBinderGraph = new ObsidianMatrixBinderGraph(
    body,
    currentCase,
    lang,
    (evidenceId) => {
      void openOriginalEvidenceModal(cidNow, evidenceId);
    },
    () => {
      closeMatrixBinderGraphModal();
      showToast('Drop the missing raw file directly onto your 3D PC monitor to resolve the gap.');
    },
    () => {
      closeMatrixBinderGraphModal();
      openRoom('podium_vault', 'tool', false);
      window.setTimeout(() => {
        const ed = document.getElementById('vault-ev-intake-editor');
        if (ed) ed.style.display = 'block';
        document.getElementById('vault-ev-intake-ta')?.focus();
      }, 60);
    },
    initialTab,
  );
  backdrop.classList.remove('hidden');
}

let activeOrigViewerUrl: string | null = null;
let activeOrigPageUrl: string | null = null;

function closeOriginalEvidenceModal(): void {
  document.getElementById('orig-viewer-backdrop')?.classList.add('hidden');
  const body = document.getElementById('orig-viewer-body');
  if (body) body.innerHTML = '';
  if (activeOrigViewerUrl) {
    URL.revokeObjectURL(activeOrigViewerUrl);
    activeOrigViewerUrl = null;
  }
  if (activeOrigPageUrl) {
    URL.revokeObjectURL(activeOrigPageUrl);
    activeOrigPageUrl = null;
  }
}

async function openOriginalEvidenceModal(caseId: string, evidenceId: string): Promise<void> {
  const backdrop = document.getElementById('orig-viewer-backdrop');
  const kickerEl = document.getElementById('orig-viewer-kicker');
  const titleEl = document.getElementById('orig-viewer-title');
  const dlLink = document.getElementById('orig-viewer-download') as HTMLAnchorElement | null;
  const bodyEl = document.getElementById('orig-viewer-body');
  if (!backdrop || !bodyEl) return;

  const ev = currentCase?.evidence_items.find((x) => x.id === evidenceId) || null;
  const fname = ev?.filename || `exhibit-${evidenceId}`;
  const bates = ev?.bates_number || 'EXHIBIT';

  if (kickerEl) {
    kickerEl.textContent = `${bates} · UNALTERED SEALED ORIGINAL FILE`;
  }
  if (titleEl) {
    titleEl.textContent = fname;
  }
  if (dlLink) dlLink.style.display = 'none';
  bodyEl.innerHTML = `<div style="padding:36px;color:var(--muted);font-size:13px">Loading sealed original bytes...</div>`;
  backdrop.classList.remove('hidden');

  try {
    let blob: Blob;
    let contentType = ev?.mime_type || 'application/octet-stream';
    let sha256 = ev?.sha256_server || '';

    const localFile = sessionLocalFiles.get(evidenceId);
    if (localFile) {
      blob = localFile;
      contentType = localFile.type || contentType;
    } else {
      const res = await fetchOriginalEvidenceDetails(caseId, evidenceId);
      blob = res.blob;
      contentType = res.contentType || contentType;
      sha256 = res.sha256 || sha256;
    }

    if (activeOrigViewerUrl) URL.revokeObjectURL(activeOrigViewerUrl);
    const objUrl = URL.createObjectURL(blob);
    activeOrigViewerUrl = objUrl;

    if (kickerEl) {
      kickerEl.textContent = `${bates} · UNALTERED SEALED ORIGINAL${sha256 ? ' · VERIFIED' : ''}`;
    }
    if (dlLink) {
      dlLink.href = objUrl;
      dlLink.download = fname;
      dlLink.style.display = 'inline-flex';
    }

    const lowerName = fname.toLowerCase();
    const mime = contentType.toLowerCase();

    if (mime.includes('pdf') || lowerName.endsWith('.pdf')) {
      // Render crisp PNG pages from the server via PyMuPDF so PDFs ALWAYS display in embedded webviews & all browsers!
      try {
        const meta = await fetchOriginalPdfMeta(caseId, evidenceId);
        const totalPages = Math.max(1, meta.page_count || 1);
        let curPage = 1;
        let zoomPct = 100;

        bodyEl.innerHTML = `
          <div style="width:100%;display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;padding:6px 10px;margin-bottom:10px;border-radius:8px;background:#121b2b;border:1px solid var(--border)">
            <div style="display:flex;align-items:center;gap:6px">
              <button type="button" class="btn-ghost" id="ov-prev" style="padding:3px 10px;font-size:11.5px">◀ Prev</button>
              <span id="ov-page-lbl" class="mono" style="font-size:12px;color:#fff;min-width:96px;text-align:center">Page 1 of ${totalPages}</span>
              <button type="button" class="btn-ghost" id="ov-next" style="padding:3px 10px;font-size:11.5px">Next ▶</button>
            </div>
            <div style="display:flex;align-items:center;gap:6px">
              <button type="button" class="btn-ghost" id="ov-zout" style="padding:3px 8px;font-size:11.5px">−</button>
              <span id="ov-zoom-lbl" class="mono" style="font-size:11.5px;color:var(--muted);min-width:44px;text-align:center">100%</span>
              <button type="button" class="btn-ghost" id="ov-zin" style="padding:3px 8px;font-size:11.5px">+</button>
            </div>
          </div>
          <div id="ov-page-stage" style="width:100%;display:flex;justify-content:center;padding-bottom:16px">
            <div style="padding:28px;color:var(--muted);font-size:12.5px">Rendering page 1...</div>
          </div>
        `;

        const renderPage = async () => {
          const stage = bodyEl.querySelector<HTMLElement>('#ov-page-stage');
          const lbl = bodyEl.querySelector<HTMLElement>('#ov-page-lbl');
          const prevBtn = bodyEl.querySelector<HTMLButtonElement>('#ov-prev');
          const nextBtn = bodyEl.querySelector<HTMLButtonElement>('#ov-next');
          if (lbl) lbl.textContent = `Page ${curPage} of ${totalPages}`;
          if (prevBtn) prevBtn.disabled = curPage <= 1;
          if (nextBtn) nextBtn.disabled = curPage >= totalPages;
          if (!stage) return;
          stage.innerHTML = `<div style="padding:28px;color:var(--muted);font-size:12.5px">Rendering page ${curPage} of ${totalPages}...</div>`;
          const pngBlob = await fetchOriginalPdfPageBlob(caseId, evidenceId, curPage);
          if (activeOrigPageUrl) URL.revokeObjectURL(activeOrigPageUrl);
          activeOrigPageUrl = URL.createObjectURL(pngBlob);
          stage.innerHTML = `<img id="ov-pdf-img" src="${activeOrigPageUrl}" alt="${escHtml(fname)} — Page ${curPage}" style="width:${zoomPct}%;max-width:none;height:auto;border-radius:6px;background:#fff;box-shadow:0 10px 30px rgba(0,0,0,0.65)" />`;
        };

        const applyZoom = () => {
          const zLbl = bodyEl.querySelector<HTMLElement>('#ov-zoom-lbl');
          const img = bodyEl.querySelector<HTMLImageElement>('#ov-pdf-img');
          if (zLbl) zLbl.textContent = `${zoomPct}%`;
          if (img) img.style.width = `${zoomPct}%`;
        };

        bodyEl.querySelector<HTMLElement>('#ov-prev')?.addEventListener('click', () => {
          if (curPage > 1) {
            curPage--;
            void renderPage();
          }
        });
        bodyEl.querySelector<HTMLElement>('#ov-next')?.addEventListener('click', () => {
          if (curPage < totalPages) {
            curPage++;
            void renderPage();
          }
        });
        bodyEl.querySelector<HTMLElement>('#ov-zout')?.addEventListener('click', () => {
          zoomPct = Math.max(50, zoomPct - 15);
          applyZoom();
        });
        bodyEl.querySelector<HTMLElement>('#ov-zin')?.addEventListener('click', () => {
          zoomPct = Math.min(200, zoomPct + 15);
          applyZoom();
        });

        await renderPage();
      } catch {
        // Fallback to native PDF iframe if server page renderer unavailable
        bodyEl.innerHTML = `<iframe class="orig-viewer-frame" src="${objUrl}" title="${escHtml(fname)}"></iframe>`;
      }
    } else if (mime.startsWith('image/') || /\.(png|jpe?g|gif|webp|bmp|svg)$/.test(lowerName)) {
      bodyEl.innerHTML = `<img class="orig-viewer-img" src="${objUrl}" alt="${escHtml(fname)}" />`;
    } else if (mime.startsWith('audio/') || /\.(mp3|wav|m4a|ogg|aac|flac)$/.test(lowerName)) {
      bodyEl.innerHTML = `<div style="width:100%;max-width:620px;padding:28px;text-align:center"><audio controls style="width:100%" src="${objUrl}"></audio></div>`;
    } else if (mime.startsWith('video/') || /\.(mp4|webm|mov|mkv)$/.test(lowerName)) {
      bodyEl.innerHTML = `<video controls style="max-width:100%;max-height:calc(84vh - 110px);border-radius:8px" src="${objUrl}"></video>`;
    } else if (
      mime.startsWith('text/') ||
      mime.includes('json') ||
      mime.includes('xml') ||
      mime.includes('message/rfc822') ||
      /\.(txt|md|csv|eml|json|log|htm|html)$/.test(lowerName)
    ) {
      const txt = await blob.text();
      bodyEl.innerHTML = `<pre class="orig-viewer-pre">${escHtml(txt.slice(0, 180_000))}</pre>`;
    } else {
      bodyEl.innerHTML = `
        <div class="card" style="max-width:520px;margin:28px auto;text-align:center">
          <h4>${escHtml(fname)}</h4>
          <p style="font-size:12.5px;color:var(--muted)">This file type (<code>${escHtml(contentType)}</code>, ${(blob.size / 1024).toFixed(1)} KB) cannot be previewed inline inside the browser, so you can download the untouched original file directly.</p>
          <a class="btn-brass" href="${objUrl}" download="${escHtml(fname)}" style="display:inline-flex;margin-top:8px;text-decoration:none">⬇ Download Untouched Original</a>
        </div>
      `;
    }
  } catch (err) {
    const msg = err instanceof Error ? err.message : 'Could not load original file.';
    bodyEl.innerHTML = `<div class="callout warn" style="max-width:540px;margin:24px auto"><strong>Could not load original file:</strong> ${escHtml(msg)}</div>`;
  }
}

type LibraryScreenTab = 'edu' | 'rules' | 'todos';
let libraryScreenTab: LibraryScreenTab = 'edu';

function syncLibraryScreenTabsUi(): void {
  const eduBtn = document.getElementById('lvt-mode-edu');
  const rulesBtn = document.getElementById('lvt-mode-rules');
  const todosBtn = document.getElementById('lvt-mode-todos');
  if (eduBtn) eduBtn.className = libraryScreenTab === 'edu' ? 'btn-brass' : 'btn-ghost';
  if (rulesBtn) rulesBtn.className = libraryScreenTab === 'rules' ? 'btn-brass' : 'btn-ghost';
  if (todosBtn) todosBtn.className = libraryScreenTab === 'todos' ? 'btn-brass' : 'btn-ghost';
}

function wireStandardsChecklistInteractiveHandlers(
  container: HTMLElement,
  onRerender: () => void,
  onCloseHost: () => void,
): void {
  container.querySelectorAll<HTMLElement>('[data-std-jump-room]').forEach((btn) => {
    btn.onclick = () => {
      const target = btn.dataset.stdJumpRoom as StandardsRoomTarget | undefined;
      if (!target) return;
      onCloseHost();
      void jumpToStandardsRoom(target);
    };
  });
  container.querySelectorAll<HTMLElement>('[data-std-toggle-na]').forEach((btn) => {
    btn.onclick = () => {
      if (!currentCase) return;
      const itemId = btn.dataset.stdToggleNa;
      if (!itemId) return;
      const markedNa = toggleStandardNotApplicable(currentCase.id, itemId);
      onRerender();
      showToast(markedNa ? 'Option marked N/A (you can restore anytime).' : 'Option restored to active standards checklist.');
    };
  });
  container.querySelectorAll<HTMLElement>('[data-prep-toggle-id]').forEach((btn) => {
    btn.onclick = () => {
      if (!currentCase) return;
      const prepId = btn.dataset.prepToggleId;
      if (!prepId) return;
      const verified = toggleInterviewPrepVerified(currentCase.id, prepId);
      onRerender();
      showToast(verified ? 'Interview item marked verified (kept on Calendar Prep List, not in Safe).' : 'Interview item unchecked.');
    };
  });
  container.querySelectorAll<HTMLElement>('[data-std-open-ev]').forEach((btn) => {
    btn.onclick = () => {
      if (!currentCase) return;
      const evId = btn.dataset.stdOpenEv;
      if (!evId) return;
      void openOriginalEvidenceModal(currentCase.id, evId);
    };
  });
  container.querySelectorAll<HTMLElement>('[data-std-submit-doc]').forEach((btn) => {
    btn.onclick = () => {
      showToast('Select your written notice letter or certified mail receipt to seal directly into your Wall Safe.');
      (document.getElementById('hidden-file') as HTMLInputElement | null)?.click();
    };
  });
  container.querySelectorAll<HTMLElement>('[data-std-edit-opposing]').forEach((btn) => {
    btn.onclick = () => {
      const ed = container.querySelector<HTMLElement>('#txstd-opposing-editor');
      if (!ed) return;
      const opening = ed.style.display === 'none';
      ed.style.display = opening ? 'block' : 'none';
      if (opening) container.querySelector<HTMLInputElement>('#txstd-opposing-input')?.focus();
    };
  });
  const stdOppMic = container.querySelector<HTMLButtonElement>('#txstd-opposing-mic');
  if (stdOppMic) {
    stdOppMic.onclick = () => {
      const inp = container.querySelector<HTMLInputElement>('#txstd-opposing-input');
      if (!inp) return;
      if (pcDictation.isListening()) {
        pcDictation.stop();
        stdOppMic.textContent = '🎙️ Speak';
        return;
      }
      let spoken = '';
      pcDictation.start(
        (chunk, interim) => {
          if (chunk) spoken += chunk;
          inp.value = `${spoken}${interim}`.trim();
        },
        (listening) => {
          stdOppMic.textContent = listening ? '⏹ Stop' : '🎙️ Speak';
        },
      );
    };
  }
  const stdOppSave = container.querySelector<HTMLButtonElement>('#txstd-opposing-save');
  if (stdOppSave) {
    stdOppSave.onclick = async () => {
      if (!currentCase) return;
      pcDictation.stop();
      const inp = container.querySelector<HTMLInputElement>('#txstd-opposing-input');
      const nextName = inp?.value.trim() || '';
      if (!nextName) {
        showToast('Enter or speak the opposing party legal name first.');
        inp?.focus();
        return;
      }
      stdOppSave.disabled = true;
      try {
        const field = currentCase.party_role === 'defendant' ? 'plaintiff_name' : 'defendant_name';
        currentCase = await patchCase(currentCase.id, { [field]: nextName });
        refreshAllViews(false);
        onRerender();
        showToast(`Updated opposing party legal name to "${nextName}" across all rooms.`);
      } catch (err) {
        showToast(`Could not update opposing party: ${err instanceof Error ? err.message : String(err)}`);
      } finally {
        stdOppSave.disabled = false;
      }
    };
  }
}

function closeLibraryVideoTheater(): void {
  stopEduVoice();
  libraryTheater?.destroy();
  libraryTheater = null;
  document.getElementById('lib-theater-backdrop')?.classList.add('hidden');
}

function renderLibraryProjectionScreenContent(): void {
  const host = document.getElementById('lvt-body');
  const titleEl = document.getElementById('lvt-modal-title');
  if (!host) return;
  syncLibraryScreenTabsUi();
  libraryTheater?.destroy();
  libraryTheater = null;

  if (libraryScreenTab === 'edu') {
    if (titleEl) titleEl.textContent = 'General Edu · Pro Se Plain-Language Videos';
    libraryTheater = new LibraryVideoTheater(host, lang);
    libraryTheater.startAutoPlay();
    return;
  }

  if (!currentCase) {
    host.innerHTML = '<div class="callout">Loading Texas case workspace...</div>';
    return;
  }

  if (libraryScreenTab === 'rules') {
    if (titleEl) titleEl.textContent = 'Relevant Texas Rules · Single-Rule Verbatim Reference';
    const rulesObj = currentCase.cartridge?.rules || {};
    const isEvictionPack = currentCase.matrix_summary?.active_track_pack?.id === 'tx_eviction_housing';
    const ruleCards = Object.entries(rulesObj)
      .filter(([, spec]) => Boolean(spec && spec.citation && !spec.citation.includes('NOT SOURCED')))
      .map(
        ([key, spec]) => {
          const cleanText = isEvictionPack
            ? spec.text
            : spec.text.replace(/\s*\(5 days in eviction cases under TRCP 510\.9\)/gi, '');
          return `
        <div class="card" style="margin:0">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap">
            <strong style="font-size:12.5px;color:#fff">${escHtml(key.replace(/_/g, ' ').toUpperCase())}</strong>
            <span class="tag info" style="font-size:10px">${escHtml(spec.citation)}</span>
          </div>
          <p style="font-size:11.8px;color:#cbd5e1;line-height:1.45;margin:6px 0 0">${escHtml(cleanText)}</p>
        </div>`;
        },
      )
      .join('');
    host.innerHTML = `
      <div style="padding:14px 16px;display:flex;flex-direction:column;gap:10px">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
          <div style="font-size:11.5px;color:var(--muted)">
            Focused Texas rules for your seat &amp; posture — click any verbatim rule chip to read the single rule in-app (never a 369-page PDF dump).
          </div>
          <button type="button" class="btn-brass" id="lvt-jump-catalog" style="padding:5px 11px;font-size:11.5px">📚 Browse General Options Shelf →</button>
        </div>
        ${renderLawLibraryRulePackCard(currentCase)}
        <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(310px,1fr));gap:9px">
          ${ruleCards}
        </div>
      </div>`;
    host.querySelector<HTMLElement>('#lvt-jump-catalog')?.addEventListener('click', () => {
      closeLibraryVideoTheater();
      openLawNotebooksModal('catalog');
    });
    wireMatrixPanelEvents(host, currentCase, (nextCase, msg) => {
      currentCase = nextCase;
      refreshAllViews(false);
      renderLibraryProjectionScreenContent();
      if (msg) showToast(msg);
    });
    if (!courthouseTour.isActive()) {
      speakOnceOnFirstEncounter(
        currentCase.id,
        'law_screen:rules',
        'Relevant Texas Rules. Click any rule chip on this screen to open and hear that single verified Texas rule verbatim, without searching through full rulebooks.',
        lang,
      );
    }
    return;
  }

  // libraryScreenTab === 'todos'
  if (titleEl) titleEl.textContent = 'Pre-Defined To-Do Checklist · Texas Procedural Status';
  host.innerHTML = `<div style="padding:14px 16px">${renderTexasStandardsChecklistHtml(currentCase, lang)}</div>`;
  wireStandardsChecklistInteractiveHandlers(
    host,
    () => renderLibraryProjectionScreenContent(),
    () => closeLibraryVideoTheater(),
  );
  if (!courthouseTour.isActive()) {
    speakOnceOnFirstEncounter(
      currentCase.id,
      'law_screen:todos',
      'Pre-Defined Texas Procedural Checklist. This tracks your sealed Safe records and interview notes. Tap Learn on any claim element for a spoken plain-language guide.',
      lang,
    );
  }
}

function openLibraryVideoTheater(initialTab: LibraryScreenTab = 'edu'): void {
  closeDrawer();
  closeDeskEduDrawer();
  closeTimelineCalendarModal();
  closeLawNotebooksModal();
  libraryScreenTab = initialTab;
  const backdrop = document.getElementById('lib-theater-backdrop');
  if (!backdrop) return;
  backdrop.classList.remove('hidden');
  renderLibraryProjectionScreenContent();
}

type LawNotebookModalTab = 'catalog' | 'templates' | 'draft' | 'final';
let lawNotebookTab: LawNotebookModalTab = 'catalog';
let lawCatalogCategory: LawCatalogCategory = 'all';
let lawResearchOptionId: string | null = null;
const templatesShelfState = createInitialTemplatesShelfState();

function closeLawNotebooksModal(): void {
  pcDictation.stop();
  stopEduVoice();
  rotunda?.setOpenMotionDrawer(null);
  document.getElementById('law-notebooks-backdrop')?.classList.add('hidden');
}

function syncLawNotebooks3dAndHud(): void {
  if (!currentCase) return;
  const c = countLawNotebooks(currentCase.id, currentCase);
  rotunda?.refreshLawLibraryNotebooks(c.drafts, c.finals);
  syncInteriorHud();
}

function renderAndWireLawNotebooksModal(): void {
  if (!currentCase) return;
  const body = document.getElementById('law-nb-body');
  const titleEl = document.getElementById('law-nb-title');
  const iconEl = document.getElementById('law-nb-icon');
  const kickerEl = document.getElementById('law-nb-kicker');
  if (!body) return;

  const prof = loadLocalUserProfile();
  const signer = {
    full_name: prof.full_name || authStatus?.display_name || '',
    phone: prof.phone,
    address: prof.address,
    email: authStatus?.email || '',
  };

  if (lawNotebookTab === 'templates') {
    const hdr = getMotionDrawerTitle(templatesShelfState.activeDrawer);
    if (iconEl) iconEl.textContent = '🗄️';
    if (kickerEl) kickerEl.textContent = hdr.kicker;
    if (titleEl) titleEl.textContent = hdr.title;
    body.innerHTML = renderTemplatesShelfHtml(currentCase, templatesShelfState);
    wireTemplatesShelfHandlers(body, currentCase, templatesShelfState, lang, {
      rerender: () => renderAndWireLawNotebooksModal(),
      onDrawerChanged: (drawerId) => {
        rotunda?.setOpenMotionDrawer(drawerId);
      },
      onCountChanged: (count) => {
        rotunda?.refreshLawLibraryTemplateCount(count);
      },
      toast: (msg) => showToast(msg),
    });
    return;
  }

  if (lawNotebookTab === 'catalog') {
    if (iconEl) iconEl.textContent = '📚';
    if (kickerEl) kickerEl.textContent = 'LAW LIBRARY · RESEARCH & TEXAS OPTIONS';
    if (titleEl) titleEl.textContent = 'General Neutral Texas Options Shelf (Research Before Choosing)';
    body.innerHTML = renderLawCatalogHtml(lang, lawCatalogCategory, lawResearchOptionId);
    if (lawResearchOptionId) {
      const opt = TEXAS_GENERAL_FILING_OPTIONS.find((o) => o.id === lawResearchOptionId);
      if (opt) {
        const optSpeech = `${opt.title}, under ${opt.ruleCitation}. ${opt.plainOverview} Key Texas requirements: ${opt.texasRequirements.join(' ')} ${opt.separatePdfNote}`;
        if (!courthouseTour.isActive()) {
          speakOnceOnFirstEncounter(currentCase.id, `law_opt:${opt.id}`, optSpeech, lang);
        }
        body.querySelector<HTMLElement>('[data-law-opt-speak]')?.addEventListener('click', () => {
          speakEduTextNow(optSpeech, lang);
        });
        body.querySelector<HTMLElement>('[data-law-opt-stop]')?.addEventListener('click', () => {
          stopEduVoice();
        });
      }
    }
  } else if (lawNotebookTab === 'draft') {
    if (iconEl) iconEl.textContent = '📒';
    if (kickerEl) kickerEl.textContent = 'LAW LIBRARY · TABLE NOTEBOOK (WORKING)';
    if (titleEl) titleEl.textContent = 'DRAFT Notebook · Working Auto-Filled Filings (Not in Safe)';
    body.innerHTML = renderDraftNotebookHtml(currentCase, lang, signer);
  } else {
    if (iconEl) iconEl.textContent = '📗';
    if (kickerEl) kickerEl.textContent = 'LAW LIBRARY · TABLE NOTEBOOK (EFILE-READY)';
    if (titleEl) titleEl.textContent = 'FINAL Notebook · Verified eFile-Ready Filings';
    body.innerHTML = renderFinalNotebookHtml(currentCase, lang);
  }

  // Wire General Catalog interactions
  body.querySelectorAll<HTMLElement>('[data-law-cat]').forEach((btn) => {
    btn.onclick = () => {
      lawCatalogCategory = (btn.dataset.lawCat as LawCatalogCategory) || 'all';
      lawResearchOptionId = null;
      renderAndWireLawNotebooksModal();
    };
  });
  body.querySelectorAll<HTMLElement>('[data-law-research-opt]').forEach((btn) => {
    btn.onclick = () => {
      lawResearchOptionId = btn.dataset.lawResearchOpt || null;
      renderAndWireLawNotebooksModal();
    };
  });
  body.querySelectorAll<HTMLElement>('[data-law-cat-back]').forEach((btn) => {
    btn.onclick = () => {
      lawResearchOptionId = null;
      renderAndWireLawNotebooksModal();
    };
  });
  body.querySelectorAll<HTMLElement>('[data-law-pull-draft]').forEach((btn) => {
    btn.onclick = async () => {
      if (!currentCase) return;
      const optId = btn.dataset.lawPullDraft || '';
      const opt = TEXAS_GENERAL_FILING_OPTIONS.find((o) => o.id === optId);
      if (!opt) return;
      try {
        currentCase = await createDraftFiling(currentCase.id, {
          option_id: opt.id,
          backend_template_id: opt.backendTemplateId || '',
          title: opt.title,
          rule_citation: opt.ruleCitation,
          include_certificate_of_service: opt.defaultRequiresService,
          include_unsworn_declaration: opt.defaultRequiresDeclaration,
        });
        lawResearchOptionId = null;
        lawNotebookTab = 'draft';
        syncLawNotebooks3dAndHud();
        renderAndWireLawNotebooksModal();
        showToast(`Saved "${opt.title}" to your server-backed 📒 DRAFT Notebook.`);
      } catch (err) {
        showToast(err instanceof Error ? err.message : 'Could not create draft filing.');
      }
    };
  });
  body.querySelectorAll<HTMLElement>('[data-law-switch-view]').forEach((btn) => {
    btn.onclick = () => {
      const target = btn.dataset.lawSwitchView as LawNotebookModalTab | undefined;
      if (!target) return;
      lawNotebookTab = target;
      lawResearchOptionId = null;
      renderAndWireLawNotebooksModal();
    };
  });

  // Wire DRAFT Notebook interactions (server-persisted DraftFiling spine)
  body.querySelectorAll<HTMLElement>('[data-nb-delete]').forEach((btn) => {
    btn.onclick = async () => {
      if (!currentCase) return;
      const id = btn.dataset.nbDelete || '';
      try {
        currentCase = await deleteDraftFiling(currentCase.id, id);
        syncLawNotebooks3dAndHud();
        renderAndWireLawNotebooksModal();
        showToast('Removed working draft from DRAFT Notebook.');
      } catch (err) {
        showToast(err instanceof Error ? err.message : 'Could not delete draft.');
      }
    };
  });
  body.querySelectorAll<HTMLElement>('[data-nb-rm-fact]').forEach((btn) => {
    btn.onclick = async () => {
      if (!currentCase) return;
      const [id, idxStr] = (btn.dataset.nbRmFact || '').split(':');
      const idx = Number(idxStr);
      const target = getCaseNotebookEntries(currentCase).find((e) => e.id === id);
      if (!target || Number.isNaN(idx)) return;
      const nextFacts = [...target.factBullets];
      nextFacts.splice(idx, 1);
      try {
        currentCase = await updateDraftFiling(currentCase.id, id, { fact_bullets: nextFacts });
        renderAndWireLawNotebooksModal();
      } catch (err) {
        showToast(err instanceof Error ? err.message : 'Could not update draft facts.');
      }
    };
  });
  body.querySelectorAll<HTMLButtonElement>('[data-nb-speak-fact]').forEach((btn) => {
    btn.onclick = async () => {
      if (!currentCase) return;
      const id = btn.dataset.nbSpeakFact || '';
      const appendFact = async (text: string) => {
        if (!currentCase || !text.trim()) return;
        const target = getCaseNotebookEntries(currentCase).find((e) => e.id === id);
        if (!target) return;
        currentCase = await updateDraftFiling(currentCase.id, id, {
          fact_bullets: [...target.factBullets, text.trim()],
        });
        renderAndWireLawNotebooksModal();
        showToast('Added fact to your server-backed DRAFT Notebook.');
      };
      if (pcDictation.isListening()) {
        pcDictation.stop();
        btn.textContent = '🎙️ Add Fact by Voice';
        return;
      }
      if (!pcDictation.isSupported()) {
        const typed = window.prompt('Enter one plain-language factual point to add to this draft:');
        if (typed && typed.trim()) await appendFact(typed);
        return;
      }
      let spoken = '';
      btn.textContent = '⏹ Stop & Add Fact';
      pcDictation.start(
        (chunk) => {
          if (chunk) spoken += chunk;
        },
        (listening) => {
          if (!listening) {
            btn.textContent = '🎙️ Add Fact by Voice';
            if (spoken.trim()) void appendFact(spoken);
          }
        },
      );
    };
  });
  body.querySelectorAll<HTMLElement>('[data-nb-toggle-ex]').forEach((btn) => {
    btn.onclick = async () => {
      if (!currentCase) return;
      const [id, bates] = (btn.dataset.nbToggleEx || '').split(':');
      const target = getCaseNotebookEntries(currentCase).find((e) => e.id === id);
      if (!target || !bates) return;
      const nextBates = target.selectedExhibitBates.includes(bates)
        ? target.selectedExhibitBates.filter((b) => b !== bates)
        : [...target.selectedExhibitBates, bates];
      try {
        currentCase = await updateDraftFiling(currentCase.id, id, { selected_exhibit_bates: nextBates });
        renderAndWireLawNotebooksModal();
      } catch (err) {
        showToast(err instanceof Error ? err.message : 'Could not update exhibit selection.');
      }
    };
  });
  body.querySelectorAll<HTMLInputElement>('[data-nb-toggle-flag]').forEach((chk) => {
    chk.onchange = async () => {
      if (!currentCase) return;
      const [id, flag] = (chk.dataset.nbToggleFlag || '').split(':');
      const patch: Record<string, boolean> = {};
      if (flag === 'cos') patch.include_certificate_of_service = chk.checked;
      else if (flag === 'decl') patch.include_unsworn_declaration = chk.checked;
      else if (flag === 'jcit') patch.confirmed_separate_pdf_rule = chk.checked;
      try {
        currentCase = await updateDraftFiling(currentCase.id, id, patch);
        renderAndWireLawNotebooksModal();
      } catch (err) {
        showToast(err instanceof Error ? err.message : 'Could not save draft checkbox.');
      }
    };
  });
  body.querySelectorAll<HTMLElement>('[data-nb-promote]').forEach((btn) => {
    btn.onclick = async () => {
      if (!currentCase) return;
      const id = btn.dataset.nbPromote || '';
      const target = getCaseNotebookEntries(currentCase).find((e) => e.id === id);
      if (!target) return;
      try {
        currentCase = await promoteDraftFiling(currentCase.id, id);
        lawNotebookTab = 'final';
        syncLawNotebooks3dAndHud();
        renderAndWireLawNotebooksModal();
        showToast(`Gate B passed — promoted "${target.title}" to 📗 FINAL Notebook (eFile-Ready)!`);
      } catch (err) {
        showToast(err instanceof Error ? err.message : 'Gate B blocked promotion — complete all checks first.');
      }
    };
  });

  // Wire FINAL Notebook interactions
  body.querySelectorAll<HTMLElement>('[data-nb-export-docx]').forEach((btn) => {
    btn.onclick = async () => {
      if (!currentCase) return;
      const id = btn.dataset.nbExportDocx || '';
      const target = getCaseNotebookEntries(currentCase).find((e) => e.id === id);
      if (!target?.backendTemplateId) return;
      try {
        showToast(`Generating eFile-ready ${target.title} (.docx)...`);
        const fname = await downloadDraftDocx(currentCase.id, target.backendTemplateId, lang === 'es', target.id);
        showToast(`Downloaded ${fname}`);
      } catch (err) {
        showToast(`Export error: ${err instanceof Error ? err.message : String(err)}`);
      }
    };
  });
  body.querySelectorAll<HTMLElement>('[data-nb-export-print]').forEach((btn) => {
    btn.onclick = () => {
      if (!currentCase) return;
      const id = btn.dataset.nbExportPrint || '';
      const target = getCaseNotebookEntries(currentCase).find((e) => e.id === id);
      if (!target) return;
      const html = buildPrintableFinalFilingHtml(target, currentCase, signer);
      const blob = new Blob([html], { type: 'text/html;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${target.optionId}_${currentCase.case_number.replace(/[^A-Za-z0-9_-]/g, '_')}_eFileReady.html`;
      a.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 4000);
      showToast('Saved eFile-ready Texas filing sheet — open & Print → Save as PDF (8.5×11 searchable) for eFileTexas.');
    };
  });
  body.querySelectorAll<HTMLElement>('[data-nb-go-clerk]').forEach((btn) => {
    btn.onclick = () => {
      closeLawNotebooksModal();
      void enterClerkOfficeScene();
    };
  });
}

function openLawNotebooksModal(initialTab: LawNotebookModalTab = 'catalog'): void {
  if (!currentCase) return;
  closeDrawer();
  closeDeskEduDrawer();
  closeTimelineCalendarModal();
  closeLibraryVideoTheater();
  lawNotebookTab = initialTab;
  lawResearchOptionId = null;
  document.getElementById('law-notebooks-backdrop')?.classList.remove('hidden');
  renderAndWireLawNotebooksModal();
}

function handleLawLibraryStationClick(station: LawLibraryStationId, drawerId?: MotionCabinetDrawerId): void {
  if (station === 'projection_screen') {
    openLibraryVideoTheater('edu');
  } else if (station === 'templates_shelf') {
    templatesShelfState.activeDrawer = drawerId || null;
    rotunda?.setOpenMotionDrawer(drawerId || null);
    openLawNotebooksModal('templates');
  } else if (station === 'bookshelves') {
    openLawNotebooksModal('catalog');
  } else if (station === 'draft_notebook') {
    openLawNotebooksModal('draft');
  } else if (station === 'final_notebook') {
    openLawNotebooksModal('final');
  }
}

function syncTimelineViewSwitchUi(): void {
  const calBtn = document.getElementById('tcal-mode-calendar');
  const grBtn = document.getElementById('tcal-mode-graph');
  const chkBtn = document.getElementById('tcal-mode-checklist');
  if (calBtn) {
    calBtn.className = timelineCalViewMode === 'calendar' ? 'btn-brass' : 'btn-ghost';
  }
  if (grBtn) {
    grBtn.className = timelineCalViewMode === 'graph' ? 'btn-brass' : 'btn-ghost';
  }
  if (chkBtn) {
    chkBtn.className = timelineCalViewMode === 'checklist' ? 'btn-brass' : 'btn-ghost';
  }
}

function closeTimelineCalendarModal(): void {
  activeTimelineGraph?.destroy();
  activeTimelineGraph = null;
  document.getElementById('timeline-cal-backdrop')?.classList.add('hidden');
}

function renderAndWireTimelineCalendar(): void {
  if (!currentCase) return;
  const body = document.getElementById('tcal-body');
  const titleEl = document.getElementById('tcal-modal-title');
  if (!body) return;
  if (!timelineCalState) {
    timelineCalState = buildInitialCalendarState(currentCase);
  }
  syncTimelineViewSwitchUi();

  // Always destroy prior graph RAF before re-rendering either view
  activeTimelineGraph?.destroy();
  activeTimelineGraph = null;

  if (timelineCalViewMode === 'checklist') {
    if (titleEl) {
      titleEl.textContent = `${currentCase.case_number} · Texas Standards Checklist (Auto-Sealed via Vault)`;
    }
    body.innerHTML = renderTexasStandardsChecklistHtml(currentCase, lang);
    wireStandardsChecklistInteractiveHandlers(
      body,
      () => renderAndWireTimelineCalendar(),
      () => closeTimelineCalendarModal(),
    );
    return;
  }

  if (timelineCalViewMode === 'graph') {
    if (titleEl) {
      titleEl.textContent = `${currentCase.case_number} · Interactive Case Graph (Nodes & Links)`;
    }
    activeTimelineGraph = new ObsidianTimelineGraph(body, currentCase, lang, (dateIso) => {
      const [yStr, mStr] = dateIso.split('-');
      if (timelineCalState) {
        timelineCalState.year = Number(yStr) || timelineCalState.year;
        timelineCalState.month = Math.max(0, Math.min(11, (Number(mStr) || 1) - 1));
        timelineCalState.selectedDate = dateIso;
      }
      timelineCalViewMode = 'calendar';
      renderAndWireTimelineCalendar();
    });
    return;
  }

  if (titleEl) {
    titleEl.textContent = `${currentCase.case_number} · Interactive Timeline & Court Deadlines`;
  }
  body.innerHTML = renderInteractiveTimelineCalendar(currentCase, timelineCalState, lang);

  // Month navigation
  body.querySelectorAll<HTMLElement>('[data-tcal-nav]').forEach((btn) => {
    btn.onclick = () => {
      if (!timelineCalState) return;
      const dir = btn.dataset.tcalNav;
      if (dir === 'prev') {
        timelineCalState.month--;
        if (timelineCalState.month < 0) {
          timelineCalState.month = 11;
          timelineCalState.year--;
        }
      } else if (dir === 'next') {
        timelineCalState.month++;
        if (timelineCalState.month > 11) {
          timelineCalState.month = 0;
          timelineCalState.year++;
        }
      } else if (dir === 'today') {
        const now = new Date();
        timelineCalState.year = now.getFullYear();
        timelineCalState.month = now.getMonth();
        timelineCalState.selectedDate = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;
      }
      renderAndWireTimelineCalendar();
    };
  });

  // Filter chips
  body.querySelectorAll<HTMLElement>('[data-tcal-filter]').forEach((btn) => {
    btn.onclick = () => {
      if (!timelineCalState) return;
      timelineCalState.filter = (btn.dataset.tcalFilter as TimelineCalendarState['filter']) || 'all';
      renderAndWireTimelineCalendar();
    };
  });

  // Click any day cell
  body.querySelectorAll<HTMLElement>('[data-tcal-day]').forEach((btn) => {
    btn.onclick = () => {
      if (!timelineCalState) return;
      const iso = btn.dataset.tcalDay;
      if (!iso) return;
      timelineCalState.selectedDate = iso;
      renderAndWireTimelineCalendar();
    };
  });

  // Click any chronological timeline item to jump month + select day
  body.querySelectorAll<HTMLElement>('[data-tcal-jump]').forEach((btn) => {
    btn.onclick = () => {
      if (!timelineCalState) return;
      const iso = btn.dataset.tcalJump;
      if (!iso) return;
      const [yStr, mStr] = iso.split('-');
      timelineCalState.year = Number(yStr) || timelineCalState.year;
      timelineCalState.month = Math.max(0, Math.min(11, (Number(mStr) || 1) - 1));
      timelineCalState.selectedDate = iso;
      renderAndWireTimelineCalendar();
    };
  });

  // Quick Add Event on Selected Date
  const addBtn = body.querySelector<HTMLButtonElement>('#tcal-add-btn');
  if (addBtn) {
    addBtn.onclick = async () => {
      if (!currentCase) return;
      const dateIso = addBtn.dataset.tcalAddDate || timelineCalState?.selectedDate || '';
      const titleInp = body.querySelector<HTMLInputElement>('#tcal-new-title');
      const descInp = body.querySelector<HTMLInputElement>('#tcal-new-desc');
      const batesSel = body.querySelector<HTMLSelectElement>('#tcal-new-bates');
      const title = titleInp?.value.trim() || '';
      if (!title) {
        showToast('Enter an event title first.');
        titleInp?.focus();
        return;
      }
      addBtn.disabled = true;
      try {
        await addTimelineEvent(currentCase.id, {
          event_date: dateIso,
          title,
          description: descInp?.value.trim() || '',
          linked_bates: batesSel?.value || '',
        });
        currentCase = await fetchDefaultCase();
        refreshAllViews(false);
        renderAndWireTimelineCalendar();
        showToast(`Saved "${title}" on ${dateIso} to your Case Timeline.`);
      } catch (err) {
        showToast(`Could not save event: ${err instanceof Error ? err.message : String(err)}`);
      } finally {
        addBtn.disabled = false;
      }
    };
  }
}

function openTimelineCalendarModal(): void {
  if (!currentCase) return;
  closeDrawer();
  closeDeskEduDrawer();
  timelineCalState = buildInitialCalendarState(currentCase);
  renderAndWireTimelineCalendar();
  document.getElementById('timeline-cal-backdrop')?.classList.remove('hidden');
}

function closeDeskEduDrawer(): void {
  stopEduVoice();
  document.getElementById('desk-edu-drawer')?.classList.remove('open');
}

function openDeskEduDrawer(station: ClerkStationId): void {
  if (!currentCase) return;
  const view = renderClerkDeskEdu(currentCase, station, lang);
  if (!view) return;
  const drawerEl = document.getElementById('desk-edu-drawer');
  const kickerEl = document.getElementById('desk-edu-kicker');
  const titleEl = document.getElementById('desk-edu-title');
  const bodyEl = document.getElementById('desk-edu-body');
  if (!drawerEl || !kickerEl || !titleEl || !bodyEl) return;
  kickerEl.textContent = view.kicker;
  titleEl.textContent = view.title;
  bodyEl.innerHTML = view.html;
  bodyEl.scrollTop = 0;
  drawerEl.classList.add('open');
  const speechScript = `${view.title}. ${bodyEl.textContent || ''}`;
  if (!courthouseTour.isActive()) {
    speakOnceOnFirstEncounter(currentCase.id, `clerk_edu:${station}`, speechScript, lang);
  }
  const spBtn = document.getElementById('desk-edu-speak');
  const stBtn = document.getElementById('desk-edu-stop');
  if (spBtn) spBtn.onclick = () => speakEduTextNow(speechScript, lang);
  if (stBtn) stBtn.onclick = () => stopEduVoice();
}

function syncPipelinePill(): void {
  const host = document.getElementById('cf-pipeline-pill');
  if (!host) return;
  if (!currentCase || courthouseTour.isActive()) {
    host.innerHTML = '';
    return;
  }
  host.innerHTML = renderPipelinePillHtml(currentCase);
  host.querySelector<HTMLButtonElement>('[data-pipeline-next-room]')?.addEventListener('click', (e) => {
    const target = (e.currentTarget as HTMLButtonElement).dataset.pipelineNextRoom as PipelineRoomTarget | undefined;
    if (!target) return;
    if (target === 'courtroom') void enterCourtroomScene();
    else if (target === 'recess_office') void enterRecessOfficeScene();
    else if (target === 'law_library') void enterLawLibraryScene();
    else if (target === 'clerk_office') void enterClerkOfficeScene();
  });
}

async function enterClerkOfficeScene(): Promise<void> {
  if (!currentCase) return;
  if (!courthouseTour.isActive()) {
    const gate = checkRoomGate(currentCase, 'clerk_office');
    if (!gate.allowed) {
      showToast(gate.message);
      if (gate.requiredRoom === 'courtroom') await enterCourtroomScene();
      else if (gate.requiredRoom === 'recess_office') await enterRecessOfficeScene();
      return;
    }
  }
  closeDrawer();
  closeDeskEduDrawer();
  const scene = await ensureRotunda();
  scene.enterClerkOffice(currentCase);
  syncInteriorHud();
  syncPipelinePill();
  document.querySelectorAll<HTMLElement>('.room-btn').forEach((b) => {
    b.classList.toggle('active', b.dataset.room === 'clerk');
  });
  showToast("Entered 3D Clerk's Office — click any desk object for its dedicated plain-language Edu guide.");
}

async function enterRecessOfficeScene(): Promise<void> {
  if (!currentCase) return;
  if (!courthouseTour.isActive()) {
    const gate = checkRoomGate(currentCase, 'recess_office');
    if (!gate.allowed) {
      showToast(gate.message);
      if (gate.requiredRoom === 'courtroom') await enterCourtroomScene();
      return;
    }
  }
  closeDrawer();
  closeDeskEduDrawer();
  closeTimelineCalendarModal();
  const scene = await ensureRotunda();
  scene.enterRecessOffice(currentCase);
  syncInteriorHud();
  syncPipelinePill();
  document.querySelectorAll<HTMLElement>('.room-btn').forEach((b) => {
    b.classList.toggle('active', b.dataset.room === 'judge');
  });
  showToast('Entered 3D User Recess Office — drop files on PC, click the Wall Safe for your Vault, Desk Binder for Matrix, or Wall Calendar.');
}

async function enterLawLibraryScene(): Promise<void> {
  if (currentCase && !courthouseTour.isActive()) {
    const gate = checkRoomGate(currentCase, 'law_library');
    if (!gate.allowed) {
      showToast(gate.message);
      if (gate.requiredRoom === 'courtroom') await enterCourtroomScene();
      else if (gate.requiredRoom === 'recess_office') await enterRecessOfficeScene();
      return;
    }
  }
  closeDrawer();
  closeDeskEduDrawer();
  closeTimelineCalendarModal();
  closeLawNotebooksModal();
  const scene = await ensureRotunda();
  if (currentCase) {
    const c = countLawNotebooks(currentCase.id, currentCase);
    scene.refreshLawLibraryNotebooks(c.drafts, c.finals);
  }
  scene.enterLawLibrary();
  syncInteriorHud();
  syncPipelinePill();
  document.querySelectorAll<HTMLElement>('.room-btn').forEach((b) => {
    b.classList.toggle('active', b.dataset.room === 'library');
  });
}

function isSeatSelectionPendingForCurrentCase(): boolean {
  return Boolean(currentCase && !courthouseTour.isActive() && !isCourthouseTourCompleted(currentCase.id, currentCase));
}

async function enterCourtroomScene(): Promise<void> {
  closeDrawer();
  closeDeskEduDrawer();
  closeTimelineCalendarModal();
  closeMatrixBinderGraphModal();
  closeLibraryVideoTheater();
  const scene = await ensureRotunda();
  const pickingSeat = isSeatSelectionPendingForCurrentCase();
  scene.setSeatSelectionPending(pickingSeat);
  scene.enterCourtroom(currentCase);
  syncInteriorHud();
  document.querySelectorAll<HTMLElement>('.room-btn').forEach((b) => {
    b.classList.toggle('active', b.dataset.room === 'courtroom');
  });
  showToast(
    pickingSeat
      ? 'Welcome to the 3D Courtroom — click the PLAINTIFF or DEFENDANT counsel table to choose your seat.'
      : "Entered 3D Courtroom — click your seat for Checklist, the other table to switch role, or Bench / Witness Stand.",
  );
}

async function jumpToStandardsRoom(target: StandardsRoomTarget): Promise<void> {
  if (target === 'recess_office') {
    await enterRecessOfficeScene();
  } else if (target === 'law_library') {
    await enterLawLibraryScene();
  } else if (target === 'clerk_office') {
    await enterClerkOfficeScene();
  } else if (target === 'courtroom') {
    await enterCourtroomScene();
  }
}

const courthouseTour = new CourthouseTourController({
  onEnterStopRoom: async (room: TourStopRoom) => {
    if (room === 'courtroom') await enterCourtroomScene();
    else if (room === 'recess_office') await enterRecessOfficeScene();
    else if (room === 'law_library') await enterLawLibraryScene();
    else if (room === 'clerk_office') await enterClerkOfficeScene();
  },
  onFinishTour: (openPcIntake: boolean) => {
    void (async () => {
      await enterRecessOfficeScene();
      if (openPcIntake && currentCase && !isDeskPcIntakeCompleted(currentCase.id, currentCase)) {
        openDeskPcIntakeModal();
      } else {
        showToast('Orientation complete — all 4 courthouse rooms are open to roam anytime.');
      }
    })();
  },
});

function closeDeskPcIntakeModal(): void {
  pcDictation.stop();
  document.getElementById('pc-intake-backdrop')?.classList.add('hidden');
  const micBtn = document.getElementById('pc-intake-mic');
  if (micBtn) micBtn.textContent = '🎙️ Tap to Speak';
}

function openDeskPcIntakeModal(): void {
  if (!currentCase) return;
  closeDrawer();
  closeDeskEduDrawer();
  closeTimelineCalendarModal();
  closeMatrixBinderGraphModal();
  closeLibraryVideoTheater();
  const backdrop = document.getElementById('pc-intake-backdrop');
  const ta = document.getElementById('pc-intake-text') as HTMLTextAreaElement | null;
  const resBox = document.getElementById('pc-intake-result');
  const finishBtn = document.getElementById('pc-intake-finish');
  const runBtn = document.getElementById('pc-intake-run');
  const statusEl = document.getElementById('pc-intake-mic-status');
  if (!backdrop) return;
  if (ta) ta.value = '';
  if (resBox) {
    resBox.innerHTML = '';
    resBox.classList.add('hidden');
  }
  finishBtn?.classList.add('hidden');
  runBtn?.classList.remove('hidden');
  if (statusEl) {
    statusEl.textContent = pcDictation.isSupported()
      ? 'Ready — click "Tap to Speak" or type your facts directly below.'
      : 'Type your plain-English story directly below.';
  }
  backdrop.classList.remove('hidden');
}

function handleCourtroomStationClick(station: CourtroomStationId): void {
  if (station === 'plaintiff_table' || station === 'defendant_table') {
    const chosenRole: 'plaintiff' | 'defendant' = station === 'defendant_table' ? 'defendant' : 'plaintiff';
    const targetProceeding: ProceedingType = chosenRole === 'plaintiff' ? 'civil_plaintiff' : 'civil_defense';
    if (currentCase && !isCourthouseTourCompleted(currentCase.id, currentCase)) {
      closeDrawer();
      closeDeskEduDrawer();
      const cid = currentCase.id;
      void (async () => {
        try {
          const patchPayload: Record<string, unknown> = {
            party_role: chosenRole,
            intake_completed: true,
          };
          if (
            !currentCase?.proceeding_type ||
            currentCase.proceeding_type === 'civil_defense' ||
            currentCase.proceeding_type === 'civil_plaintiff'
          ) {
            patchPayload.proceeding_type = targetProceeding;
          }
          currentCase = await patchCase(cid, patchPayload);
        } catch {
          // Proceed with tour even if network patch is slow
        }
        rotunda?.setSeatSelectionPending(false);
        refreshAllViews(false);
        courthouseTour.start(cid, chosenRole);
        syncInteriorHud();
      })();
      return;
    }
    // After initial tour completes: clicking the OTHER counsel table switches your seat & syncs every room!
    if (currentCase && currentCase.party_role !== chosenRole) {
      closeDrawer();
      closeDeskEduDrawer();
      const cid = currentCase.id;
      void (async () => {
        try {
          const patchPayload: Record<string, unknown> = { party_role: chosenRole };
          if (
            currentCase?.proceeding_type === 'civil_defense' ||
            currentCase?.proceeding_type === 'civil_plaintiff'
          ) {
            patchPayload.proceeding_type = targetProceeding;
          }
          currentCase = await patchCase(cid, patchPayload);
          rotunda?.setSeatSelectionPending(false);
          refreshAllViews(false);
          syncInteriorHud();
          showToast(
            `Seat switched to ${chosenRole === 'plaintiff' ? 'PLAINTIFF' : 'DEFENDANT'} — all Texas rooms & checklists updated.`,
          );
        } catch (err) {
          showToast(`Could not switch seat: ${err instanceof Error ? err.message : String(err)}`);
        }
      })();
      return;
    }
  }
  closeDeskEduDrawer();
  openRoom('courtroom', 'tool', false);
  if (station === 'bench') {
    scrollDrawerToEl('#inp-case-number');
  } else if (station === 'witness_stand') {
    scrollDrawerToEl('#wit-name');
  } else {
    scrollDrawerToEl('#clm-title');
  }
}

function handleRecessPcClick(): void {
  if (currentCase && !isDeskPcIntakeCompleted(currentCase.id, currentCase)) {
    openDeskPcIntakeModal();
    return;
  }
  (document.getElementById('hidden-file') as HTMLInputElement | null)?.click();
}

function exitInteriorToLobby(): void {
  if (courthouseTour.isActive()) courthouseTour.skip();
  closeDeskPcIntakeModal();
  closeDrawer();
  closeDeskEduDrawer();
  closeTimelineCalendarModal();
  closeMatrixBinderGraphModal();
  closeLibraryVideoTheater();
  closeLawNotebooksModal();
  rotunda?.exitToLobby();
  syncInteriorHud();
  document.querySelectorAll('.room-btn').forEach((b) => b.classList.remove('active'));
}

function scrollDrawerToEl(selector: string): void {
  window.setTimeout(() => {
    const target = document.querySelector<HTMLElement>(selector);
    const card = target?.closest<HTMLElement>('.card') || target;
    card?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }, 60);
}

function handleClerkStationClick(station: ClerkStationId): void {
  // Objects ON THE DESK open their own dedicated Plain-Language Education Drawer for that subject alone
  if (
    station === 'clerk_filing' ||
    station === 'clerk_pii' ||
    station === 'clerk_service' ||
    station === 'clerk_receipt' ||
    station === 'clerk_appeals'
  ) {
    closeDrawer();
    openDeskEduDrawer(station);
    return;
  }
  // Wall Pegboard tools open their corresponding utility workspace
  closeDeskEduDrawer();
  if (station === 'peg_calendar') {
    openRoom('podium_deadlines', 'tool', false);
    return;
  }
  if (station === 'peg_rules') {
    void enterLawLibraryScene();
    return;
  }
  if (station === 'peg_map') {
    openRoom('binder', 'tool', false);
    return;
  }
  openRoom('clerk', 'tool', false);
  if (station === 'peg_receipts') {
    scrollDrawerToEl('#rc-title');
  }
}

async function ensureRotunda(): Promise<RotundaScene> {
  if (rotunda) return rotunda;
  if (!rotundaLoadPromise) {
    rotundaLoadPromise = import('./scene/rotundaScene').then(({ RotundaScene: SceneCtor }) => {
      const instance = new SceneCtor(
        sceneContainer,
        (roomId) => {
          if (roomId === 'clerk' && viewMode === '3d') {
            void enterClerkOfficeScene();
          } else if (roomId === 'judge' && viewMode === '3d') {
            void enterRecessOfficeScene();
          } else if (roomId === 'library' && viewMode === '3d') {
            void enterLawLibraryScene();
          } else if (roomId === 'courtroom' && viewMode === '3d') {
            void enterCourtroomScene();
          } else {
            openRoom(roomId, 'tool');
          }
        },
        handleClerkStationClick,
        handleRecessPcClick,
        openTimelineCalendarModal,
        openLibraryVideoTheater,
        openMatrixBinderGraphModal,
        () => openRoom('podium_vault', 'tool', false),
      );
      instance.setCourtroomStationCallback(handleCourtroomStationClick);
      instance.setLawLibraryStationCallback(handleLawLibraryStationClick);
      instance.setWizardFrameCallback(drawWizardCanvasFrame);
      instance.setHoverCallback((payload, x, y) => hoverCtrl.set3dHover(payload, x, y));
      rotunda = instance;
      instance.setLanguage(lang);
      instance.setSeatSelectionPending(isSeatSelectionPendingForCurrentCase());
      if (currentCase) {
        instance.syncCaseVisuals(currentCase);
        const nb = countLawNotebooks(currentCase.id);
        instance.refreshLawLibraryNotebooks(nb.drafts, nb.finals);
      }
      return instance;
    });
  }
  return rotundaLoadPromise;
}

function syncTopAndDots(): void {
  if (!currentCase) return;
  const truth = currentCase.truth;
  const nextDl = truth.primary_deadline ? ` · ${truth.primary_deadline.display_label}` : ' · All Deadlines Satisfied';
  const subEl = document.getElementById('case-subtitle');
  if (subEl) {
    subEl.textContent =
      `Case #${currentCase.case_number} · ${currentCase.proceeding_profile.short} · ${currentCase.title}${nextDl}`;
  }
  const procSel = document.getElementById('proceeding-select') as HTMLSelectElement | null;
  if (procSel) procSel.value = currentCase.proceeding_type;
  const wizProc = document.getElementById('wiz-proc') as HTMLSelectElement | null;
  if (wizProc) wizProc.value = currentCase.proceeding_type;

  const score = truth.counts.readiness_score;
  const readyVal = document.getElementById('ready-val');
  if (readyVal) readyVal.textContent = `${score}/90`;
  const readyFill = document.getElementById('ready-fill') as HTMLElement | null;
  if (readyFill) readyFill.style.width = `${Math.round((score / 90) * 100)}%`;

  const clerkDot = document.getElementById('clerk-dot');
  if (clerkDot) {
    clerkDot.className = currentCase.judgment_entered ? 'dot gated' : currentCase.answer_filed ? 'dot ok' : 'dot req';
  }

  const discDot = document.getElementById('disc-dot');
  if (discDot) {
    const pendingTotal = truth.counts.discovery_pending + truth.counts.conflicts_pending;
    const acceptedTotal = truth.counts.discovery_accepted + truth.counts.conflicts_logged;
    discDot.className = currentCase.judgment_entered
      ? 'dot gated'
      : pendingTotal > 0
        ? 'dot req'
        : !currentCase.discovery_open
          ? 'dot gated'
          : acceptedTotal > 0
            ? 'dot ok'
            : 'dot info';
  }

  const dlDot = document.getElementById('dl-dot');
  if (dlDot) {
    dlDot.className = truth.counts.deadlines_overdue > 0 ? 'dot req' : truth.counts.deadlines_open > 0 ? 'dot info' : 'dot ok';
  }

  const appealsDot = document.getElementById('appeals-dot');
  if (appealsDot) {
    appealsDot.className = currentCase.judgment_entered ? 'dot req' : 'dot gated';
  }

  rotunda?.setSeatSelectionPending(isSeatSelectionPendingForCurrentCase());
  rotunda?.syncCaseVisuals(currentCase);
}

/** Single unified UI sync: Top Bar + 3D Rotunda Hub + 2D Workbench + Left Wizard Border Guide + Open Drawer ALWAYS agree! */
let guideRoom: RoomId = 'podium_vault';
let guideCollapsed = false;
let guideSpeaking = false;
let guideShowCharter = false;

function stopGuideSpeech(): void {
  if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
    try {
      window.speechSynthesis.cancel();
    } catch {
      // ignore speech synthesis cancellation errors
    }
  }
  guideSpeaking = false;
}

function renderWizardBorderGuide(): void {
  const el = document.getElementById('edu-border-guide');
  if (!el || !currentCase) return;
  const targetRoom = activeRoom || guideRoom;
  guideRoom = targetRoom;
  el.classList.toggle('collapsed', guideCollapsed);
  document.body.classList.toggle('edu-guide-open', !guideCollapsed);
  el.innerHTML = renderWizardBorderGuideHtml(
    currentCase,
    targetRoom,
    lang,
    guideCollapsed,
    guideSpeaking,
    guideShowCharter,
  );

  const toggleBtn = el.querySelector<HTMLElement>('#wg-toggle-collapse');
  if (toggleBtn) {
    toggleBtn.onclick = () => {
      guideCollapsed = !guideCollapsed;
      if (guideCollapsed) stopGuideSpeech();
      renderWizardBorderGuide();
    };
  }

  const charterBtn = el.querySelector<HTMLElement>('#wg-charter-btn');
  if (charterBtn) {
    charterBtn.onclick = () => {
      guideShowCharter = !guideShowCharter;
      renderWizardBorderGuide();
    };
  }
  const inlineCharterBtn = el.querySelector<HTMLElement>('#wg-open-charter-inline');
  if (inlineCharterBtn) {
    inlineCharterBtn.onclick = () => {
      guideShowCharter = true;
      renderWizardBorderGuide();
    };
  }

  const speakBtn = el.querySelector<HTMLElement>('#wg-speak');
  if (speakBtn) {
    speakBtn.onclick = () => {
      if (!currentCase) return;
      if (guideSpeaking) {
        stopGuideSpeech();
        renderWizardBorderGuide();
        return;
      }
      if (typeof window === 'undefined' || !('speechSynthesis' in window)) {
        showToast('Browser speech synthesis is unavailable in this browser.');
        return;
      }
      stopGuideSpeech();
      const text = buildSpokenBriefingText(currentCase, targetRoom, lang);
      const utt = new SpeechSynthesisUtterance(text);
      utt.lang = lang === 'es' ? 'es-US' : 'en-US';
      utt.rate = 0.96;
      utt.onend = () => {
        guideSpeaking = false;
        renderWizardBorderGuide();
      };
      utt.onerror = () => {
        guideSpeaking = false;
        renderWizardBorderGuide();
      };
      guideSpeaking = true;
      renderWizardBorderGuide();
      window.speechSynthesis.speak(utt);
    };
  }

  const goStep = (room: RoomId) => {
    stopGuideSpeech();
    guideShowCharter = false;
    guideRoom = room;
    openRoom(room, 'tool', true);
  };

  el.querySelectorAll<HTMLElement>('[data-wg-room]').forEach((btn) => {
    btn.onclick = () => goStep(btn.dataset.wgRoom as RoomId);
  });

  const idx = COURTHOUSE_WIZARD_ORDER.indexOf(targetRoom);
  const prevBtn = el.querySelector<HTMLButtonElement>('#wg-prev');
  if (prevBtn && idx > 0) {
    prevBtn.onclick = () => goStep(COURTHOUSE_WIZARD_ORDER[idx - 1]);
  }
  const nextBtn = el.querySelector<HTMLButtonElement>('#wg-next');
  if (nextBtn && idx >= 0 && idx < COURTHOUSE_WIZARD_ORDER.length - 1) {
    nextBtn.onclick = () => goStep(COURTHOUSE_WIZARD_ORDER[idx + 1]);
  }
}

function refreshAllViews(reopenDrawer = true): void {
  if (!currentCase) return;
  syncTopAndDots();
  syncInteriorHud();
  syncPipelinePill();
  render2DWorkbench();
  renderWizardBorderGuide();
  if (reopenDrawer && activeRoom) {
    openRoom(activeRoom, activeTab, false);
  }
}

function render2DWorkbench(): void {
  if (!currentCase) return;
  const c = currentCase.cartridge;
  const proc = currentCase.proceeding_profile;
  const truth = currentCase.truth;
  const counts = truth.counts;
  const es = lang === 'es';
  const answerDl = truth.deadlines.find((d) => d.id === 'original_answer');

  document.getElementById('wb-title')!.textContent =
    `${currentCase.case_number} · ${currentCase.plaintiff_name} (${proc.party_a_label}) v. ${currentCase.defendant_name} (${proc.party_b_label})`;

  document.getElementById('wb-ppf')!.innerHTML = `
    <div class="wb-col">
      <h3><span>${es ? 'PASADO · HECHOS Y PRUEBAS' : 'PAST · FACTS & EVIDENCE'}</span><span class="tag ok">${counts.evidence_sealed} Sealed</span></h3>
      <div class="card"><h4>Plotted Timeline</h4><p>${counts.timeline_events} chronological events anchored to your case vault.</p></div>
      <div class="card"><h4>Office Wall Safe (${escHtml(currentCase.court_name)})</h4><p>${counts.evidence_sealed} unaltered sealed files · Judge: ${escHtml(currentCase.judge_name)}</p></div>
    </div>
    <div class="wb-col">
      <h3><span>${es ? 'PRESENTE · REGLAS Y CONFLICTOS' : 'PRESENT · RULES & CONFLICTS'}</span><span class="tag ${counts.conflicts_logged > 0 ? 'req' : 'info'}">${escHtml(counts.conflicts_summary_line)}</span></h3>
      <div class="card"><h4>Active Track (${escHtml(proc.short)} · ${escHtml(c.short)})</h4><p>${escHtml(answerDl ? answerDl.display_label : '[NOT SOURCED]')} (${escHtml(answerDl ? answerDl.rule_citation : '')})</p></div>
      <div class="card"><h4>Claim-to-Proof</h4><p>${counts.claim_elements_proven} of ${counts.claim_elements_total} elements backed by verified files.</p></div>
    </div>
    <div class="wb-col">
      <h3><span>${es ? 'FUTURO · SIGUIENTE PASO' : 'FUTURE · NEXT PROCEDURAL MOVE'}</span><span class="tag ${currentCase.judgment_entered ? 'only' : currentCase.answer_filed ? 'ok' : 'req'}">${currentCase.judgment_entered ? (es ? 'SOLO APELACIÓN' : 'APPEAL ONLY') : currentCase.answer_filed ? 'ON TRACK' : 'REQUIRED'}</span></h3>
      <div class="card"><h4>Ripeness Gate (Truth #${escHtml(truth.consistency.truth_hash)})</h4><p>${escHtml(truth.ripeness_actions[0]?.title || 'Review Clerk Desk')} — ${escHtml(truth.primary_deadline ? truth.primary_deadline.display_label : 'All deadlines satisfied')}</p></div>
      <div class="card"><h4>Auto-Read Intake</h4><p>${counts.evidence_sealed > 0 ? `${counts.evidence_sealed} file(s) sealed · Jurisdiction &amp; rules matched to ${escHtml(c.short)}` : 'Drop files in My Case Vault to auto-detect court, caption &amp; rules.'}</p></div>
    </div>
  `;

  const wbMatrixEl = document.getElementById('wb-matrix');
  if (wbMatrixEl) {
    if (currentCase.evidence_items.length > 0) {
      wbMatrixEl.innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:8px">
          <div class="drawer-kicker" style="margin:0">${es ? `MATRIZ MAESTRA DE PRUEBAS (${counts.evidence_sealed} ARCHIVOS)` : `MASTER EXHIBIT CROSS-REFERENCE MATRIX (${counts.evidence_sealed} FILES)`}</div>
          <button class="btn-ghost" style="padding:4px 10px;font-size:11.5px" id="wb-matrix-docx">${es ? 'Descargar Matriz (.docx)' : 'Download Exhibit Matrix (.docx)'}</button>
        </div>
        ${renderExhibitMatrixHtml(currentCase, lang, 'all', true)}
      `;
      const cidNow = currentCase.id;
      wbMatrixEl.querySelectorAll<HTMLElement>('[data-view-original]').forEach((btn) => {
        btn.onclick = () => {
          void openOriginalEvidenceModal(cidNow, btn.dataset.viewOriginal!);
        };
      });
      const mxDocxBtn = wbMatrixEl.querySelector<HTMLElement>('#wb-matrix-docx');
      if (mxDocxBtn) {
        mxDocxBtn.onclick = async () => {
          showToast('Generating Exhibit Matrix (.docx)...');
          const fname = await downloadDraftDocx(cidNow, 'exhibit_list', lang === 'es');
          showToast(`Downloaded ${fname}`);
        };
      }
    } else {
      wbMatrixEl.innerHTML = '';
    }
  }

  const rooms: RoomId[] = [
    'binder',
    'podium_vault',
    'podium_discovery',
    'podium_timeline',
    'podium_deadlines',
    'clerk',
    'judge',
    'courtroom',
    'library',
    'appeals',
  ];
  document.getElementById('wb-rooms')!.innerHTML = rooms
    .map((id) => {
      const m = ROOM_META[id];
      const gate = getStepGateBadge(currentCase!, id);
      const badge = gate
        ? `<span class="tag ${gate.tone === 'only' ? 'only' : gate.tone}">${escHtml(es ? gate.labelEs : gate.label)}</span>`
        : `<span class="tag info">${es ? 'ABIERTO' : 'OPEN'}</span>`;
      return `
        <div class="wb-room-card" data-wb-room="${id}">
          <div class="drawer-kicker">${m.kicker}</div>
          <h4 style="margin:4px 0 6px;font-family:var(--font-serif);font-size:16px;display:flex;justify-content:space-between;align-items:center">
            <span>${es ? m.name_es : m.name_en}</span>${badge}
          </h4>
          <div style="font-size:12px;color:var(--muted)">${es ? 'Guía educativa + herramienta conectada a la base de datos.' : 'Plain-language education + live database workspace.'}</div>
        </div>
      `;
    })
    .join('');

  document.querySelectorAll<HTMLElement>('[data-wb-room]').forEach((el) => {
    el.onclick = () => openRoom(el.dataset.wbRoom as RoomId, 'tool');
  });
}

function computeRoomStagePill(caseData: CaseDetail, roomId: RoomId): { label: string; cls: string } {
  if (roomId === 'appeals') {
    return caseData.judgment_entered
      ? { label: 'STAGE 3 · ACTIVE POST-JUDGMENT', cls: 'only' }
      : { label: 'STAGE 3 · GATED UNTIL JUDGMENT', cls: 'blocked' };
  }
  if (roomId === 'clerk') {
    if (caseData.judgment_entered) return { label: 'CLOSED · POST-JUDGMENT', cls: 'blocked' };
    return caseData.answer_filed
      ? { label: 'STAGE 1 · FILED / ACTIVE WINDOW', cls: 'ok' }
      : { label: 'STAGE 1 · FIRST STOP (FILING & E-FILE)', cls: 'req' };
  }
  if (roomId === 'podium_vault' || roomId === 'podium_timeline' || roomId === 'podium_deadlines' || roomId === 'library' || roomId === 'binder') {
    return { label: 'STAGE 1 · PREP & VERIFIED RULES', cls: 'ok' };
  }
  if (caseData.judgment_entered) {
    return { label: 'POST-JUDGMENT · SEE APPEALS', cls: 'blocked' };
  }
  return caseData.answer_filed
    ? { label: 'STAGE 2 · PRE-HEARING & COURTROOM READY', cls: 'ok' }
    : { label: 'STAGE 2 · UPCOMING (AFTER FILING / ANSWER)', cls: 'info' };
}

function openRoom(roomId: RoomId, tab: 'tool' | 'edu' = 'tool', moveCamera = true): void {
  if (!currentCase) return;
  closeDeskEduDrawer();
  activeRoom = roomId;
  guideRoom = roomId;
  activeTab = tab;
  const meta = ROOM_META[roomId];
  document.getElementById('d-kicker')!.textContent = meta.kicker;
  document.getElementById('d-title')!.textContent = lang === 'es' ? meta.name_es : meta.name_en;
  document.getElementById('tab-tool')!.classList.toggle('active', tab === 'tool');
  document.getElementById('tab-edu')!.classList.toggle('active', tab === 'edu');

  const stagePill = document.getElementById('d-stage-pill');
  if (stagePill) {
    const st = computeRoomStagePill(currentCase, roomId);
    stagePill.textContent = st.label;
    stagePill.className = `tag ${st.cls}`;
  }

  const body = document.getElementById('d-body')!;
  body.innerHTML = renderRoomHtml(currentCase, roomId, 'tool', lang, {
    viewMode: vaultViewMode,
    filter: vaultFilter,
    admissibilityIndex: vaultAdmissibilityIdx,
  });
  body.scrollTop = 0;

  // Populate the always-visible side-by-side Education Rail simultaneously
  const eduRailBody = document.getElementById('d-edu-rail-body');
  if (eduRailBody) {
    eduRailBody.innerHTML = renderRoomHtml(currentCase, roomId, 'edu', lang, {
      viewMode: vaultViewMode,
      filter: vaultFilter,
      admissibilityIndex: vaultAdmissibilityIdx,
    });
    eduRailBody.scrollTop = 0;
    const railText = `${lang === 'es' ? meta.name_es : meta.name_en}. ${eduRailBody.textContent || ''}`;
    if (!courthouseTour.isActive() && (eduRailBody.textContent || '').trim().length > 10) {
      speakOnceOnFirstEncounter(currentCase.id, `room_edu:${roomId}`, railText, lang);
    }
    const railSpeak = document.getElementById('edu-rail-speak');
    const railStop = document.getElementById('edu-rail-stop');
    if (railSpeak) railSpeak.onclick = () => speakEduTextNow(railText, lang);
    if (railStop) railStop.onclick = () => stopEduVoice();
  }

  if (roomId === 'podium_vault') {
    autoQueuePendingVaultMedia(currentCase);
  }

  document.getElementById('d-close')!.textContent =
    rotunda?.getActiveScene() === 'clerk_office' ? '← Back to 3D Clerk Desk' : '← Return to Rotunda Lobby';
  document.getElementById('drawer')!.classList.add('open');
  renderWizardBorderGuide();

  document.querySelectorAll<HTMLElement>('.room-btn').forEach((b) => {
    b.classList.toggle('active', b.dataset.room === roomId);
  });

  if (moveCamera && viewMode === '3d') rotunda?.focusRoom(roomId);
  wireDrawerInteractions(body);
}

function closeDrawer(): void {
  stopEduVoice();
  activeRoom = null;
  document.getElementById('drawer')!.classList.remove('open');
  document.querySelectorAll('.room-btn').forEach((b) => b.classList.remove('active'));
  if (viewMode === '3d') rotunda?.resetHeroView();
}

function wireDrawerInteractions(body: HTMLElement): void {
  if (!currentCase) return;
  const cid = currentCase.id;

  // Open Account & Profile Setup wizard or Quoted Judicial Roadmap from The Binder
  const setupWizBtn = body.querySelector<HTMLElement>('[data-action="open-setup-wizard"]');
  if (setupWizBtn) {
    setupWizBtn.onclick = () => openWizard(1);
  }
  const roadmapBtn = body.querySelector<HTMLElement>('[data-action="open-case-roadmap"]');
  if (roadmapBtn) {
    roadmapBtn.onclick = () => openCaseRoadmap();
  }

  // Toggle case milestone flags (Answer, Discovery, Jury Demand, Judgment)
  body.querySelectorAll<HTMLElement>('[data-toggle-flag]').forEach((btn) => {
    btn.onclick = async () => {
      if (!currentCase) return;
      const flag = btn.dataset.toggleFlag as keyof CaseDetail;
      const nextVal = !currentCase[flag];
      currentCase = await patchCase(cid, { [flag]: nextVal });
      refreshAllViews();
      showToast(`Updated ${String(flag).replace(/_/g, ' ')} → ${nextVal ? 'ON' : 'OFF'}`);
    };
  });

  // Cross-room quick navigation buttons & SVG Courthouse Map graph nodes
  body.querySelectorAll<Element>('[data-open-room]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const target = btn.getAttribute('data-open-room') as RoomId | null;
      if (!target) return;
      if (target === 'clerk' && viewMode === '3d') {
        void enterClerkOfficeScene();
      } else if (target === 'judge' && viewMode === '3d') {
        void enterRecessOfficeScene();
      } else if (target === 'library' && viewMode === '3d') {
        void enterLawLibraryScene();
      } else if (target === 'courtroom' && viewMode === '3d') {
        void enterCourtroomScene();
      } else {
        openRoom(target, 'tool');
      }
    });
  });

  // Jump straight to the 3D User Recess Office PC drag-and-drop hub
  body.querySelectorAll<HTMLElement>('[data-enter-recess]').forEach((btn) => {
    btn.onclick = () => {
      void enterRecessOfficeScene();
    };
  });

  // 1-Click Batch Auto-OCR & Auto-Transcribe for all pending screenshots/media already in Vault (Non-UPL Draft)
  body.querySelectorAll<HTMLElement>('[data-batch-media-ai]').forEach((btn) => {
    btn.onclick = () => {
      if (!currentCase) return;
      const pending = currentCase.evidence_items.filter(
        (e) =>
          (e.mime_type.startsWith('image/') ||
            e.mime_type.startsWith('audio/') ||
            e.mime_type.startsWith('video/') ||
            IMAGE_EXT_RE.test(e.filename) ||
            MEDIA_EXT_RE.test(e.filename)) &&
          !e.linked_transcript_bates,
      );
      if (!pending.length) {
        showToast('All screenshots and audio/video files already have paired text extracts.');
        return;
      }
      enqueueAutoMediaJobs(
        pending.map((e) => ({
          caseId: currentCase!.id,
          evidenceId: e.id,
          bates: e.bates_number,
          filename: e.filename,
          kind:
            e.mime_type.startsWith('audio/') || e.mime_type.startsWith('video/') || MEDIA_EXT_RE.test(e.filename)
              ? 'audio_video'
              : 'image_ocr',
        })),
      );
    };
  });

  // Graph-Style Courthouse Map interactive hover highlight & Calendar/Graph launcher
  body.querySelectorAll<Element>('[data-open-calendar-graph]').forEach((btn) => {
    btn.addEventListener('click', () => {
      timelineCalViewMode = 'graph';
      openTimelineCalendarModal();
    });
  });
  body.querySelectorAll<Element>('[data-open-calendar-month]').forEach((btn) => {
    btn.addEventListener('click', () => {
      timelineCalViewMode = 'calendar';
      openTimelineCalendarModal();
    });
  });
  const mapNodes = body.querySelectorAll<SVGGElement>('[data-map-node]');
  if (mapNodes.length) {
    const mapEdges = body.querySelectorAll<SVGPathElement>('.cmap-edge');
    const tipBar = body.querySelector<HTMLElement>('#cmap-tip-bar');
    const defaultTip = tipBar?.textContent || '';
    mapNodes.forEach((nodeEl) => {
      const nodeId = nodeEl.dataset.mapNode || '';
      const tipText = nodeEl.dataset.mapTip || defaultTip;
      const highlight = () => {
        const connected = new Set<string>([nodeId]);
        mapEdges.forEach((edge) => {
          const f = edge.dataset.edgeFrom || '';
          const t = edge.dataset.edgeTo || '';
          const hit = f === nodeId || t === nodeId;
          edge.classList.toggle('lit', hit);
          edge.classList.toggle('dim', !hit);
          if (hit) {
            connected.add(f);
            connected.add(t);
          }
        });
        mapNodes.forEach((n) => {
          n.classList.toggle('dim', !connected.has(n.dataset.mapNode || ''));
        });
        if (tipBar) tipBar.textContent = tipText;
      };
      const clear = () => {
        mapEdges.forEach((edge) => {
          edge.classList.remove('lit', 'dim');
        });
        mapNodes.forEach((n) => n.classList.remove('dim'));
        if (tipBar) tipBar.textContent = defaultTip;
      };
      nodeEl.addEventListener('mouseenter', highlight);
      nodeEl.addEventListener('focus', highlight);
      nodeEl.addEventListener('mouseleave', clear);
      nodeEl.addEventListener('blur', clear);
      nodeEl.addEventListener('keydown', (ev) => {
        if (ev.key === 'Enter' || ev.key === ' ') {
          ev.preventDefault();
          nodeEl.dispatchEvent(new MouseEvent('click', { bubbles: true }));
        }
      });
    });
  }

  // Download DRAFT — NOT FILED .docx
  body.querySelectorAll<HTMLElement>('[data-draft]').forEach((btn) => {
    btn.onclick = async () => {
      const tpl = btn.dataset.draft as DraftTemplateId;
      showToast('Generating DRAFT — NOT FILED .docx...');
      try {
        const fname = await downloadDraftDocx(cid, tpl, lang === 'es');
        showToast(`Downloaded ${fname}`);
      } catch (err) {
        showToast(err instanceof Error ? err.message : 'Draft download blocked for current case stage.');
      }
    };
  });

  // Save Date Served (Single Source of Truth for ALL deadlines)
  const saveServed = body.querySelector<HTMLElement>('[data-action="save-served-date"]');
  if (saveServed) {
    saveServed.onclick = async () => {
      const served_date_iso = (document.getElementById('inp-served-date') as HTMLInputElement).value.trim();
      currentCase = await patchCase(cid, { served_date_iso });
      refreshAllViews();
      const nextLbl = currentCase.truth.primary_deadline?.display_label || 'All deadlines satisfied';
      showToast(`Recalculated all rooms from Date Served → ${nextLbl}`);
    };
  }

  // Save Judgment Entry Date (computes statutory Appeal Deadline under active state cartridge)
  const saveJudgmentDate = body.querySelector<HTMLElement>('[data-action="save-judgment-date"]');
  if (saveJudgmentDate) {
    saveJudgmentDate.onclick = async () => {
      const judgment_date_iso = (document.getElementById('inp-judgment-date') as HTMLInputElement).value.trim();
      currentCase = await patchCase(cid, {
        judgment_date_iso,
        judgment_entered: judgment_date_iso.length > 0,
      });
      refreshAllViews();
      const appDl = currentCase.truth.deadlines.find((d) => d.id === 'notice_of_appeal');
      showToast(`Updated Appeal Clock → ${appDl ? appDl.display_label : 'Pre-Judgment'}`);
    };
  }

  // User Recess Office: Quick Court-Tier shortcut populates Court Name with exact tier keyword
  const tierSel = body.querySelector<HTMLSelectElement>('#inp-court-tier');
  if (tierSel) {
    tierSel.onchange = () => {
      const tier = tierSel.value.trim();
      if (!tier) return;
      const courtInp = document.getElementById('inp-court-name') as HTMLInputElement | null;
      if (!courtInp) return;
      const curVal = courtInp.value.trim();
      if (!curVal || curVal.includes('[MISSING:')) {
        courtInp.value = `${tier}, Texas`;
      } else if (!curVal.toLowerCase().includes(tier.toLowerCase())) {
        courtInp.value = `${curVal.replace(/\s+—\s+.*$/, '')} — ${tier}`;
      }
      showToast(`Court Tier applied: ${tier} — click Save Case & Court Profile.`);
    };
  }

  // Save Judge & Case Caption Profile
  const saveJudge = body.querySelector<HTMLElement>('[data-action="save-judge"]');
  if (saveJudge) {
    saveJudge.onclick = async () => {
      const case_number = (document.getElementById('inp-case-number') as HTMLInputElement).value.trim();
      const plaintiff_name = (document.getElementById('inp-plaintiff') as HTMLInputElement).value.trim();
      const defendant_name = (document.getElementById('inp-defendant') as HTMLInputElement).value.trim();
      const party_role = (document.getElementById('inp-party-role') as HTMLSelectElement | null)?.value || currentCase?.party_role || 'defendant';
      const court_name = (document.getElementById('inp-court-name') as HTMLInputElement).value.trim();
      const judge_name = (document.getElementById('inp-judge-name') as HTMLInputElement).value.trim();
      const courtroom_info = (document.getElementById('inp-courtroom') as HTMLInputElement).value.trim();
      const title =
        plaintiff_name && defendant_name && !plaintiff_name.includes('[MISSING:') && !defendant_name.includes('[MISSING:')
          ? `${plaintiff_name} v. ${defendant_name}`
          : currentCase?.title || 'New Pro Se Civil Case';
      currentCase = await patchCase(cid, {
        case_number,
        title,
        plaintiff_name,
        defendant_name,
        party_role,
        court_name,
        judge_name,
        courtroom_info,
      });
      refreshAllViews();
      showToast('Saved Case Caption & Court Profile to database.');
    };
  }

  // Matrix Engine & 5-Role Local Encoder interactive drawer handlers
  wireMatrixPanelEvents(body, currentCase, (next, msg) => {
    currentCase = next;
    refreshAllViews();
    if (msg) showToast(msg);
  });

  // Vault: Cards | Exhibit Matrix toggle & quick filter chips
  body.querySelectorAll<HTMLElement>('[data-vault-view]').forEach((btn) => {
    btn.onclick = () => {
      vaultViewMode = btn.dataset.vaultView === 'matrix' ? 'matrix' : 'cards';
      if (activeRoom === 'podium_vault') openRoom('podium_vault', 'tool', false);
    };
  });
  body.querySelectorAll<HTMLElement>('[data-vault-filter]').forEach((btn) => {
    btn.onclick = () => {
      vaultFilter = (btn.dataset.vaultFilter as VaultFilter) || 'all';
      if (activeRoom === 'podium_vault') openRoom('podium_vault', 'tool', false);
    };
  });

  // View untouched original sealed file directly in-app (never blocked by popup blockers!)
  body.querySelectorAll<HTMLElement>('[data-view-original]').forEach((btn) => {
    btn.onclick = () => {
      const evId = btn.dataset.viewOriginal!;
      void openOriginalEvidenceModal(cid, evId);
    };
  });

  // 100% In-Browser Opt-In Auto-Transcribe (Audio/Video via lazy-loaded Whisper) -> feeds Binder Compiler
  body.querySelectorAll<HTMLButtonElement>('[data-auto-transcribe]').forEach((btn) => {
    btn.onclick = async () => {
      if (!currentCase) return;
      const evId = btn.dataset.autoTranscribe!;
      const ev = currentCase.evidence_items.find((x) => x.id === evId);
      if (!ev) return;
      const outBox = document.getElementById(`media-ai-out-${evId}`);
      const setStatus = (msg: string, isErr = false) => {
        if (outBox) {
          outBox.innerHTML = `<div class="mono" style="padding:7px;border-radius:6px;font-size:11px;background:${isErr ? 'rgba(248,81,73,0.12)' : 'rgba(212,168,79,0.10)'};border:1px solid ${isErr ? 'var(--red)' : 'var(--border-brass)'};color:${isErr ? '#ff8c82' : 'var(--brass-bright)'}">${escHtml(msg)}</div>`;
        }
      };

      btn.disabled = true;
      try {
        let sourceBlob: Blob | null = sessionLocalFiles.get(evId) ?? null;
        if (!sourceBlob) {
          try {
            setStatus('Loading audio/video file from vault...');
            sourceBlob = await fetchOriginalEvidenceBlob(cid, evId);
          } catch {
            // Large >25 MB video sealed locally in an earlier session — prompt user to select their local file (never uploaded!)
            showToast(`Pick your local copy of ${ev.filename} — it stays 100% on your device.`);
            setStatus(`Select your local copy of "${ev.filename}" to transcribe locally (never uploaded to server)...`);
            const picked = await pickLocalFileOnce('video/*,audio/*');
            if (!picked) {
              setStatus('Cancelled local file selection.');
              return;
            }
            sessionLocalFiles.set(evId, picked);
            sourceBlob = picked;
          }
        }

        const qualSel = document.getElementById(`tx-qual-${evId}`) as HTMLSelectElement | null;
        const quality = (qualSel?.value === 'base' || qualSel?.value === 'tiny' ? qualSel.value : 'small') as
          | 'small'
          | 'base'
          | 'tiny';

        const { runLocalAudioVideoTranscribe } = await import('./services/localMediaAi');
        const result = await runLocalAudioVideoTranscribe(sourceBlob, lang, (msg) => setStatus(msg), quality);
        setStatus('Sealing UNVERIFIED DRAFT transcript & pairing into your Trial Binder...');
        const saved = await attachAutoTranscript(cid, evId, {
          transcript_text: result.text,
          source_kind: 'audio_video',
          model_label: result.modelLabel,
          timestamps: result.timestamps,
        });
        currentCase = saved.case;
        refreshAllViews();
        showToast(
          `Paired auto-transcript ${saved.evidence.bates_number} to ${saved.parent_bates} (${result.timestamps.length} timestamps) — click Review / Edit to verify & polish!`,
        );
      } catch (err) {
        const msg = err instanceof Error ? err.message : String(err);
        setStatus(`Auto-Transcribe notice: ${msg}`, true);
        showToast(msg);
      } finally {
        btn.disabled = false;
      }
    };
  });

  // Inline Transcript Review & Edit (with optional local audio/video player & clickable [MM:SS] timestamp jump!)
  body.querySelectorAll<HTMLButtonElement>('[data-edit-transcript]').forEach((btn) => {
    btn.onclick = async () => {
      if (!currentCase) return;
      const txId = btn.dataset.editTranscript!;
      const mediaParentId = btn.dataset.mediaParent || '';
      const hostId = mediaParentId || txId;
      const txEv = currentCase.evidence_items.find((x) => x.id === txId);
      const mediaParent =
        (mediaParentId
          ? currentCase.evidence_items.find((x) => x.id === mediaParentId)
          : currentCase.evidence_items.find(
              (x) => txEv && x.linked_transcript_bates === txEv.bates_number,
            )) || null;
      const outBox = document.getElementById(`media-ai-out-${hostId}`);
      if (!outBox || !txEv) return;

      outBox.innerHTML = '<div class="mono" style="font-size:11px;color:var(--muted)">Loading transcript text for review...</div>';
      try {
        const txtBlob = await fetchOriginalEvidenceBlob(cid, txId);
        const rawText = await txtBlob.text();

        // Parse up to 24 [MM:SS] / [HH:MM:SS] markers for 1-click player seek
        const tsMatches: Array<{ label: string; sec: number }> = [];
        const seenStamps = new Set<string>();
        const tsRe = /\[(\d{1,2}:\d{2}(?::\d{2})?)\]/g;
        let m: RegExpExecArray | null;
        while ((m = tsRe.exec(rawText)) !== null && tsMatches.length < 24) {
          const lbl = m[1];
          if (seenStamps.has(lbl)) continue;
          seenStamps.add(lbl);
          const parts = lbl.split(':').map(Number);
          const sec = parts.length === 3 ? parts[0] * 3600 + parts[1] * 60 + parts[2] : parts[0] * 60 + parts[1];
          if (Number.isFinite(sec)) tsMatches.push({ label: lbl, sec });
        }

        let mediaUrl = '';
        if (mediaParent) {
          const cached = sessionLocalFiles.get(mediaParent.id);
          if (cached) {
            mediaUrl = URL.createObjectURL(cached);
          } else if (mediaParent.size_bytes <= LARGE_MEDIA_THRESHOLD_BYTES) {
            try {
              const mBlob = await fetchOriginalEvidenceBlob(cid, mediaParent.id);
              mediaUrl = URL.createObjectURL(mBlob);
            } catch {
              mediaUrl = '';
            }
          }
        }

        const isVideo = Boolean(mediaParent?.mime_type.startsWith('video/'));
        const playerId = `tx-player-${txId}`;
        const areaId = `tx-area-${txId}`;
        const revChkId = `tx-rev-${txId}`;

        outBox.innerHTML = `
          <div style="padding:10px;border-radius:8px;background:rgba(10,16,24,0.88);border:1px solid var(--border-brass)">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;margin-bottom:6px">
              <strong style="font-size:12px;color:var(--brass-bright)">✏ Review &amp; Edit ${escHtml(txEv.bates_number)} (${escHtml(txEv.filename)})</strong>
              <button class="btn-ghost" style="padding:1px 7px;font-size:11px" id="tx-close-${escHtml(txId)}">&times;</button>
            </div>
            ${
              mediaParent
                ? `<div id="tx-player-wrap-${escHtml(txId)}" style="margin-bottom:8px">
                    ${
                      mediaUrl
                        ? isVideo
                          ? `<video id="${escHtml(playerId)}" src="${mediaUrl}" controls style="width:100%;max-height:180px;border-radius:6px;background:#000"></video>`
                          : `<audio id="${escHtml(playerId)}" src="${mediaUrl}" controls style="width:100%"></audio>`
                        : `<button class="btn-ghost" style="padding:3px 9px;font-size:11px" id="tx-load-media-${escHtml(txId)}">▶ Load Local "${escHtml(mediaParent.filename)}" to Listen Along</button>`
                    }
                  </div>`
                : ''
            }
            ${
              tsMatches.length && mediaParent
                ? `<div style="display:flex;gap:4px;flex-wrap:wrap;margin-bottom:8px">
                    <span style="font-size:10.5px;color:var(--muted);align-self:center">Jump:</span>
                    ${tsMatches
                      .map(
                        (t) =>
                          `<button class="chip" style="padding:1px 6px;font-size:10.5px" data-tx-seek="${t.sec}">[${escHtml(t.label)}]</button>`,
                      )
                      .join('')}
                  </div>`
                : ''
            }
            <textarea class="field" id="${escHtml(areaId)}" rows="10" style="font-family:var(--font-mono,monospace);font-size:11.5px;line-height:1.45;resize:vertical;margin-bottom:8px">${escHtml(rawText)}</textarea>
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
              <label style="font-size:11.5px;display:flex;align-items:center;gap:5px;cursor:pointer">
                <input type="checkbox" id="${escHtml(revChkId)}" ${txEv.doc_status === 'executed' ? 'checked' : ''} />
                Mark as Human-Reviewed (verified against original)
              </label>
              <button class="btn-brass" style="padding:4px 12px;font-size:11.5px" id="tx-save-${escHtml(txId)}">💾 Save Reviewed Transcript</button>
            </div>
          </div>
        `;

        const wireSeekButtons = () => {
          outBox.querySelectorAll<HTMLElement>('[data-tx-seek]').forEach((chip) => {
            chip.onclick = () => {
              const el = document.getElementById(playerId) as HTMLMediaElement | null;
              if (!el) {
                showToast('Click "Load Local..." above first to listen & jump to timestamps.');
                return;
              }
              el.currentTime = Number(chip.dataset.txSeek || 0);
              void el.play().catch(() => {});
            };
          });
        };
        wireSeekButtons();

        const loadMediaBtn = document.getElementById(`tx-load-media-${txId}`);
        if (loadMediaBtn && mediaParent) {
          loadMediaBtn.onclick = async () => {
            const picked = await pickLocalFileOnce('video/*,audio/*');
            if (!picked) return;
            sessionLocalFiles.set(mediaParent.id, picked);
            const url = URL.createObjectURL(picked);
            const wrap = document.getElementById(`tx-player-wrap-${txId}`);
            if (wrap) {
              wrap.innerHTML = isVideo
                ? `<video id="${escHtml(playerId)}" src="${url}" controls style="width:100%;max-height:180px;border-radius:6px;background:#000"></video>`
                : `<audio id="${escHtml(playerId)}" src="${url}" controls style="width:100%"></audio>`;
            }
            wireSeekButtons();
          };
        }

        const closeBtn = document.getElementById(`tx-close-${txId}`);
        if (closeBtn) {
          closeBtn.onclick = () => {
            if (mediaUrl) URL.revokeObjectURL(mediaUrl);
            outBox.innerHTML = '';
          };
        }

        const saveBtn = document.getElementById(`tx-save-${txId}`) as HTMLButtonElement | null;
        if (saveBtn) {
          saveBtn.onclick = async () => {
            const area = document.getElementById(areaId) as HTMLTextAreaElement | null;
            const chk = document.getElementById(revChkId) as HTMLInputElement | null;
            const updatedText = area?.value.trim() || '';
            if (updatedText.length < 2) {
              showToast('Transcript text cannot be empty.');
              return;
            }
            saveBtn.disabled = true;
            try {
              currentCase = await updateTranscriptTextExhibit(cid, txId, updatedText, Boolean(chk?.checked));
              if (mediaUrl) URL.revokeObjectURL(mediaUrl);
              refreshAllViews();
              showToast(`Saved & re-sealed ${txEv.bates_number} — updated straight into your Trial Binder!`);
            } catch (err) {
              showToast(`Could not save transcript: ${err instanceof Error ? err.message : String(err)}`);
              saveBtn.disabled = false;
            }
          };
        }
      } catch (err) {
        outBox.innerHTML = `<div class="mono" style="font-size:11px;color:#ff8c82">${escHtml(err instanceof Error ? err.message : String(err))}</div>`;
      }
    };
  });

  // 100% In-Browser Opt-In Screenshot / Image Text Reader (lazy-loaded Tesseract.js OCR) -> feeds Binder Compiler
  body.querySelectorAll<HTMLButtonElement>('[data-auto-ocr]').forEach((btn) => {
    btn.onclick = async () => {
      if (!currentCase) return;
      const evId = btn.dataset.autoOcr!;
      const ev = currentCase.evidence_items.find((x) => x.id === evId);
      if (!ev) return;
      const outBox = document.getElementById(`media-ai-out-${evId}`);
      const setStatus = (msg: string, isErr = false) => {
        if (outBox) {
          outBox.innerHTML = `<div class="mono" style="padding:7px;border-radius:6px;font-size:11px;background:${isErr ? 'rgba(248,81,73,0.12)' : 'rgba(212,168,79,0.10)'};border:1px solid ${isErr ? 'var(--red)' : 'var(--border-brass)'};color:${isErr ? '#ff8c82' : 'var(--brass-bright)'}">${escHtml(msg)}</div>`;
        }
      };

      btn.disabled = true;
      try {
        setStatus('Loading screenshot/photo for local OCR...');
        const sourceBlob: Blob = sessionLocalFiles.get(evId) ?? (await fetchOriginalEvidenceBlob(cid, evId));
        const { runLocalImageOcr } = await import('./services/localMediaAi');
        const result = await runLocalImageOcr(sourceBlob, lang, (msg) => setStatus(msg));
        setStatus('Sealing OCR text copy & pairing into your Trial Binder...');
        const saved = await attachAutoTranscript(cid, evId, {
          transcript_text: result.text,
          source_kind: 'image_ocr',
          model_label: result.modelLabel,
        });
        currentCase = saved.case;
        refreshAllViews();
        showToast(
          `Read screenshot text → sealed ${saved.evidence.bates_number} & paired to ${saved.parent_bates} — feeds your Trial Binder!`,
        );
      } catch (err) {
        const msg = err instanceof Error ? err.message : String(err);
        setStatus(`OCR notice: ${msg}`, true);
        showToast(msg);
      } finally {
        btn.disabled = false;
      }
    };
  });

  // Scan Exhibit (Hybrid Native Extractor: dates, EXIF photo metadata, amounts, PII, proposed Timeline event)
  body.querySelectorAll<HTMLElement>('[data-scan-evidence]').forEach((btn) => {
    btn.onclick = async () => {
      const evId = btn.dataset.scanEvidence!;
      const box = document.getElementById(`scan-out-${evId}`);
      if (box) box.innerHTML = '<div class="mono" style="color:var(--muted)">Scanning exhibit text &amp; photo metadata for dates, amounts &amp; private numbers...</div>';
      const scan = await scanExhibitFacts(cid, evId);
      if (box) {
        const datesStr = scan.extracted_dates.length ? escHtml(scan.extracted_dates.join(', ')) : 'None found';
        const amtStr = scan.extracted_amounts.length ? escHtml(scan.extracted_amounts.join(', ')) : 'None found';
        const exifLine = scan.exif_captured_at
          ? `<div style="margin-top:4px;color:var(--brass-bright)"><strong>📸 Photo / Screenshot Metadata (${scan.exif_source === 'exif' ? 'EXIF' : 'Filename'}):</strong> <span class="mono">${escHtml(scan.exif_captured_at)}</span>${scan.exif_device ? ` · ${escHtml(scan.exif_device)}` : ''}</div>`
          : '';
        box.innerHTML = `
          <div style="padding:8px;border-radius:7px;background:rgba(212,168,79,0.08);border:1px solid var(--border-brass);font-size:11.5px">
            <div><strong>Scan Result (${escHtml(scan.bates_number)}):</strong> Dates: <span class="mono">${datesStr}</span> · Amounts: <span class="mono">${amtStr}</span> · PII Alerts: <span class="mono" style="color:${scan.pii_total > 0 ? '#ff8c82' : '#7ee787'}">${scan.pii_total}</span></div>
            ${exifLine}
            <div style="color:#c7d2df;margin-top:4px">${escHtml(scan.excerpt)}</div>
            <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:6px">
              ${
                scan.suggested_timeline
                  ? `<button class="btn-brass" style="padding:4px 10px;font-size:11px" id="approve-tl-${escHtml(evId)}">+ Approve to Timeline (${escHtml(scan.suggested_timeline.event_date)})</button>`
                  : ''
              }
              ${
                scan.exif_date_iso
                  ? `<button class="btn-ghost" style="padding:4px 10px;font-size:11px" id="use-exif-dt-${escHtml(evId)}">📸 Stamp Capture Date (${escHtml(scan.exif_date_iso)})</button>`
                  : ''
              }
            </div>
          </div>
        `;
        const approveBtn = document.getElementById(`approve-tl-${evId}`);
        if (approveBtn && scan.suggested_timeline) {
          const proposal = scan.suggested_timeline;
          approveBtn.onclick = async () => {
            await addTimelineEvent(cid, proposal);
            currentCase = await fetchDefaultCase();
            refreshAllViews();
            showToast(`Added ${proposal.title} (${proposal.event_date}) to Plotted Timeline.`);
          };
        }
        const exifBtn = document.getElementById(`use-exif-dt-${evId}`);
        if (exifBtn && scan.exif_date_iso) {
          const dtIso = scan.exif_date_iso;
          exifBtn.onclick = async () => {
            currentCase = await updateEvidenceMetadata(cid, evId, { event_date: dtIso });
            refreshAllViews();
            showToast(`Stamped EXIF capture date (${dtIso}) onto ${scan.bates_number}.`);
          };
        }
      }
    };
  });

  // Deterministic Pre-Filing Missing-Fields Audit (with clickable 1-click room jump buttons)
  const auditBtn = body.querySelector<HTMLElement>('[data-action="audit-missing"]');
  if (auditBtn) {
    auditBtn.onclick = async () => {
      const res = await fetchMissingFieldsAudit(cid);
      const out = document.getElementById('ai-helper-output');
      if (out) {
        out.innerHTML =
          res.gaps.length === 0
            ? '<div style="color:#7ee787;font-size:12px">✓ Zero missing core setup fields detected.</div>'
            : res.gaps
                .map(
                  (g) =>
                    `<div style="font-size:12px;margin-bottom:6px;display:flex;justify-content:space-between;align-items:flex-start;gap:6px">
                      <div style="min-width:0"><span class="tag req" style="margin-right:4px">${escHtml(g.field)}</span>${escHtml(g.action)}</div>
                      <button class="btn-ghost" style="padding:2px 7px;font-size:10.5px;white-space:nowrap;flex-shrink:0" data-audit-jump="${escHtml(g.room)}">Go →</button>
                    </div>`,
                )
                .join('');
        out.querySelectorAll<HTMLElement>('[data-audit-jump]').forEach((jumpBtn) => {
          jumpBtn.onclick = () => {
            const room = jumpBtn.dataset.auditJump as RoomId;
            if (room) openRoom(room, 'tool');
          };
        });
        out.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      }
      showToast(`Missing-Fields Audit: ${res.gap_count} item(s) to review.`);
    };
  }

  // Delete individual uploaded exhibit (with confirmation guard)
  body.querySelectorAll<HTMLElement>('[data-delete-evidence]').forEach((btn) => {
    btn.onclick = async () => {
      const evId = btn.dataset.deleteEvidence!;
      const ev = currentCase?.evidence_items.find((x) => x.id === evId);
      if (!window.confirm(`Remove ${ev ? `${ev.bates_number} (${ev.filename})` : 'this exhibit'} from your Evidence Vault? Linked references will be cleanly detached.`)) {
        return;
      }
      currentCase = await deleteEvidenceItem(cid, evId);
      refreshAllViews();
      showToast('Removed exhibit from Evidence Vault (linked references detached).');
    };
  });

  // Reset entire workspace back to clean blank state (with confirmation guard)
  const resetBtn = body.querySelector<HTMLElement>('[data-action="reset-blank"]');
  if (resetBtn) {
    resetBtn.onclick = async () => {
      if (!window.confirm('Permanently clear all sealed exhibits, deadlines, logs, and reset this workspace to blank? This cannot be undone.')) {
        return;
      }
      currentCase = await resetBlankWorkspace(cid);
      resetCourthouseTourForCase(cid);
      resetDeskPcIntakeForCase(cid);
      resetSpokenEduForCase(cid);
      try {
        for (const key of [
          `cf_evidence_intake_v1_${cid}`,
          `cf_evidence_intake_accepted_v1_${cid}`,
          `cf_law_notebooks_v1:${cid}`,
          `cf_tx_interview_prep_v1:${cid}`,
          `cf_tx_std_na_v1:${cid}`,
          `cf_debrief_roadmap_v1_${cid}`,
        ]) {
          window.localStorage.removeItem(key);
        }
      } catch {
        // ignore storage errors
      }
      closeDrawer();
      refreshAllViews(false);
      if (viewMode === '3d') {
        closeWizard();
        await enterCourtroomScene();
      } else {
        openWizard();
      }
      showToast('Workspace cleared — click PLAINTIFF or DEFENDANT in the 3D Courtroom to begin.');
    };
  }

  // Click Juror seats to cycle status
  body.querySelectorAll<HTMLElement>('[data-juror-id]').forEach((el) => {
    el.onclick = async () => {
      if (!currentCase?.jury_demand_filed) {
        showToast('Unlock the Jury Demand Gate above to score juror seats.');
        return;
      }
      const seatId = el.dataset.jurorId!;
      const cur = el.dataset.jurorStatus as 'neutral' | 'kept' | 'struck';
      const order: Array<'neutral' | 'kept' | 'struck'> = ['neutral', 'kept', 'struck'];
      const next = order[(order.indexOf(cur) + 1) % order.length];
      await patchJurorSeat(cid, seatId, {
        status: next,
        strike_type: next === 'struck' ? 'peremptory' : 'none',
      });
      currentCase = await fetchDefaultCase();
      refreshAllViews();
      showToast(`Juror seat updated → ${next.toUpperCase()}`);
    };
  });

  // Read-Only Discovery & Conflicts Podium: Accept / Reject Proposal Buttons
  body.querySelectorAll<HTMLElement>('[data-decide-discovery]').forEach((btn) => {
    btn.onclick = async () => {
      const itemId = btn.dataset.decideDiscovery!;
      const decision = btn.dataset.decision as 'accept' | 'reject';
      currentCase = await decideDiscoveryProposal(cid, itemId, decision);
      refreshAllViews();
      showToast(decision === 'accept' ? 'Accepted Discovery item into your verified record.' : 'Rejected Discovery proposal.');
    };
  });
  body.querySelectorAll<HTMLElement>('[data-decide-conflict]').forEach((btn) => {
    btn.onclick = async () => {
      const cfId = btn.dataset.decideConflict!;
      const decision = btn.dataset.decision as 'accept' | 'reject';
      currentCase = await decideConflictProposal(cid, cfId, decision);
      refreshAllViews();
      showToast(decision === 'accept' ? 'Accepted Contradiction into your Trial Binder.' : 'Rejected Contradiction proposal.');
    };
  });

  // Upload dropzone inside Evidence drawer (click OR direct drag-and-drop onto Vault box)
  const dropBox = document.getElementById('drawer-drop');
  if (dropBox) {
    dropBox.onclick = () => (document.getElementById('hidden-file') as HTMLInputElement).click();
    dropBox.ondragover = (e) => {
      e.preventDefault();
      e.stopPropagation();
      if (e.dataTransfer) e.dataTransfer.dropEffect = 'copy';
      dropBox.style.borderColor = 'var(--emerald)';
      dropBox.style.background = 'rgba(63, 185, 80, 0.14)';
    };
    dropBox.ondragleave = () => {
      dropBox.style.borderColor = '';
      dropBox.style.background = '';
    };
    dropBox.ondrop = (e) => {
      e.preventDefault();
      e.stopPropagation();
      dropBox.style.borderColor = '';
      dropBox.style.background = '';
      dragCounter = 0;
      dropOverlay.classList.remove('show');
      if (e.dataTransfer?.files?.length) {
        void handleFileUploads(e.dataTransfer.files);
      }
    };
  }

  // Compile Clickable Bates PDF Trial Binder (Block 051)
  const compileBtn = body.querySelector<HTMLElement>('[data-action="compile-binder"]');
  if (compileBtn) {
    compileBtn.onclick = async () => {
      showToast('Compiling Auto-Numbered Trial Binder PDF...');
      const { filename, linkCount } = await downloadClickableBinderPdf(cid);
      currentCase = await fetchDefaultCase();
      refreshAllViews();
      showToast(`Downloaded ${filename} (${linkCount} clickable links · manifest sealed)`);
    };
  }

  // Export RFC 5545 Calendar Alerts (.ics)
  body.querySelectorAll<HTMLElement>('[data-action="download-ics"]').forEach((icsBtn) => {
    icsBtn.onclick = async () => {
      const datedOpenCount = (currentCase?.truth.deadlines || []).filter((d) => !d.completed && Boolean(d.due_date_iso)).length;
      showToast('Building Calendar Alerts (.ics with 7d/3d/1d reminders)...');
      const fname = await downloadDeadlinesIcs(cid);
      if (datedOpenCount === 0) {
        showToast(`Downloaded ${fname} (0 dated events — set Date Served or add a Document-Sourced Deadline first).`);
      } else {
        showToast(`Downloaded ${fname} (${datedOpenCount} dated reminder(s) — double-click to import into Apple, Google, or Outlook Calendar).`);
      }
    };
  });

  // Generic room jump buttons inside drawers (e.g. Binder -> Office Wall Safe Vault)
  body.querySelectorAll<HTMLElement>('[data-room-jump]').forEach((btn) => {
    btn.onclick = () => {
      const target = btn.dataset.roomJump as RoomId;
      if (target) openRoom(target, 'tool');
    };
  });

  // Export Portable Case Archive (.zip)
  const archiveBtn = body.querySelector<HTMLElement>('[data-action="download-archive"]');
  if (archiveBtn) {
    archiveBtn.onclick = async () => {
      showToast('Packaging Portable Case Archive (.zip)...');
      const fname = await downloadPortableArchiveZip(cid);
      showToast(`Downloaded ${fname} (full Case Truth JSON + all sealed vault files).`);
    };
  }

  // Clerk's Office: Run E-File Preflight & PII Redaction Shield
  const preflightBtn = body.querySelector<HTMLElement>('[data-action="run-preflight"]');
  if (preflightBtn) {
    preflightBtn.onclick = async () => {
      const box = document.getElementById('preflight-results');
      if (box) box.innerHTML = '<div class="mono" style="color:var(--muted)">Scanning PDFs, portal caps, and PII patterns...</div>';
      const rep = await fetchEfilePreflight(cid);
      const badgeCls = rep.verdict === 'CLERK_READY' ? 'ok' : rep.verdict === 'CLERK_BLOCKED' ? 'only' : 'req';
      if (box) {
        box.innerHTML = `
          <div style="padding:10px;border-radius:8px;background:rgba(0,0,0,0.28);border:1px solid var(--border)">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px">
              <strong>${escHtml(rep.portal_name)}</strong>
              <span class="tag ${badgeCls}">${escHtml(rep.verdict)}</span>
            </div>
            <div class="mono" style="color:var(--muted);margin-bottom:6px">
              Envelope: ${rep.total_envelope_mb} / ${rep.max_envelope_mb} MB · File Cap: ${rep.max_file_mb} MB · PII Hits: ${rep.total_pii_hits}
            </div>
            ${
              rep.issues.length
                ? rep.issues
                    .map(
                      (iss) =>
                        `<div style="font-size:12px;margin-bottom:4px"><span class="tag ${iss.severity === 'BLOCKER' ? 'only' : 'req'}" style="margin-right:4px">${escHtml(iss.severity)}</span>${escHtml(iss.message)}</div>`,
                    )
                    .join('')
                : '<div style="font-size:12px;color:#7ee787">✓ Zero blockers or warnings detected.</div>'
            }
            <div style="margin-top:8px;padding-top:6px;border-top:1px solid var(--border);font-size:11.5px;color:#c7d2df">
              ${rep.upload_checklist.map((step) => `<div>${escHtml(step)}</div>`).join('')}
            </div>
          </div>
        `;
      }
      showToast(`E-File Preflight: ${rep.verdict} (${rep.blocker_count} blockers, ${rep.warning_count} warnings)`);
    };
  }

  // Clerk's Office: Download Ready-to-Upload E-File Envelope (.zip)
  const envBtn = body.querySelector<HTMLElement>('[data-action="download-envelope"]');
  if (envBtn) {
    envBtn.onclick = async () => {
      if (!currentCase) return;
      const selTpl =
        ((document.getElementById('env-template-select') as HTMLSelectElement | null)?.value as DraftTemplateId) ||
        (currentCase.judgment_entered ? 'notice_of_appeal' : currentCase.proceeding_profile.primary_template);
      showToast('Packaging Ready-to-Upload E-File Envelope (.zip)...');
      try {
        const { filename, verdict } = await downloadEfileEnvelopeZip(cid, selTpl, lang === 'es');
        currentCase = await fetchDefaultCase();
        refreshAllViews();
        showToast(`Downloaded ${filename} (Preflight: ${verdict})`);
      } catch (err) {
        showToast(err instanceof Error ? err.message : 'E-File envelope blocked for current case stage.');
      }
    };
  }

  // Clerk's Office: Log Official Clerk Envelope Receipt
  const rcBtn = body.querySelector<HTMLElement>('[data-action="log-receipt"]');
  if (rcBtn) {
    rcBtn.onclick = async () => {
      if (!currentCase) return;
      const filing_title = (document.getElementById('rc-title') as HTMLInputElement).value.trim();
      const envelope_number = (document.getElementById('rc-env') as HTMLInputElement).value.trim();
      const milestone_flag = (document.getElementById('rc-flag') as HTMLSelectElement).value as
        | ''
        | 'answer_filed'
        | 'fee_waiver_filed'
        | 'jury_demand_filed';
      if (!filing_title || !envelope_number) {
        showToast('Enter both Filing Title and Clerk Envelope # first.');
        return;
      }
      await logFilingReceipt(cid, {
        filing_title,
        portal_name: currentCase.cartridge.efiling_portal,
        envelope_number,
        milestone_flag,
        notes: 'Logged via Clerk Office Archway',
      });
      currentCase = await fetchDefaultCase();
      syncTopAndDots();
      render2DWorkbench();
      openRoom('clerk', 'tool');
      showToast(`Logged Clerk Envelope #${envelope_number}`);
    };
  }

  // Law Library: Live CourtListener Opinion Search
  const clBtn = body.querySelector<HTMLElement>('[data-action="search-caselaw"]');
  if (clBtn) {
    const runSearch = async () => {
      if (!currentCase) return;
      const inp = document.getElementById('cl-query') as HTMLInputElement;
      const out = document.getElementById('cl-results')!;
      const q = inp.value.trim();
      if (q.length < 2) {
        showToast('Enter at least 2 characters to search public opinions.');
        return;
      }
      out.innerHTML = '<div class="mono" style="color:var(--muted)">Querying CourtListener public opinion database...</div>';
      const resp = await searchCourtListener(q, currentCase.jurisdiction_id);
      if (resp.results.length > 0) {
        out.innerHTML = `
          <div style="font-size:11.5px;color:#7ee787;margin-bottom:6px">${escHtml(resp.notice)}</div>
          ${resp.results
            .map(
              (r) => `
              <div class="ev-item">
                <div style="font-weight:700;font-size:12.5px">
                  <a href="${escHtml(r.url)}" target="_blank" rel="noopener noreferrer" style="color:var(--brass-bright);text-decoration:none">${escHtml(r.case_name)} ↗</a>
                </div>
                <div class="mono" style="color:var(--blue);margin-top:2px">${escHtml(r.citation)} · ${escHtml(r.court)} · ${escHtml(r.date_filed)}</div>
                <div style="font-size:11.5px;color:#c7d2df;margin-top:4px">${escHtml(r.snippet)}</div>
              </div>
            `,
            )
            .join('')}
        `;
      } else {
        out.innerHTML = `
          <div class="callout" style="margin-bottom:0">
            ${escHtml(resp.notice)}
            ${
              resp.manual_search_url
                ? `<div style="margin-top:6px"><a href="${escHtml(resp.manual_search_url)}" target="_blank" rel="noopener noreferrer" style="color:var(--brass-bright);font-weight:700">Open Live Search on CourtListener.com ↗</a></div>`
                : ''
            }
          </div>
        `;
      }
    };
    clBtn.onclick = () => void runSearch();
    const clInput = document.getElementById('cl-query') as HTMLInputElement | null;
    if (clInput) {
      clInput.onkeydown = (e) => {
        if (e.key === 'Enter') void runSearch();
      };
    }
  }

  // Permanent Case Caption Strip: 1-tap Edit Opposing Party legal name across all rooms
  body.querySelectorAll<HTMLElement>('[data-caption-edit-opposing]').forEach((btn) => {
    btn.onclick = () => {
      const ed = body.querySelector<HTMLElement>('#cap-opp-editor');
      if (!ed) return;
      const opening = ed.style.display === 'none';
      ed.style.display = opening ? 'block' : 'none';
      if (opening) body.querySelector<HTMLInputElement>('#cap-opp-input')?.focus();
    };
  });
  const capOppMic = body.querySelector<HTMLButtonElement>('#cap-opp-mic');
  if (capOppMic) {
    capOppMic.onclick = () => {
      const inp = body.querySelector<HTMLInputElement>('#cap-opp-input');
      if (!inp) return;
      if (pcDictation.isListening()) {
        pcDictation.stop();
        capOppMic.textContent = '🎙️';
        return;
      }
      let spoken = '';
      pcDictation.start(
        (chunk, interim) => {
          if (chunk) spoken += chunk;
          inp.value = `${spoken}${interim}`.trim();
        },
        (listening) => {
          capOppMic.textContent = listening ? '⏹' : '🎙️';
        },
      );
    };
  }
  const capOppSave = body.querySelector<HTMLButtonElement>('#cap-opp-save');
  if (capOppSave) {
    capOppSave.onclick = async () => {
      if (!currentCase) return;
      pcDictation.stop();
      const inp = body.querySelector<HTMLInputElement>('#cap-opp-input');
      const nextName = inp?.value.trim() || '';
      if (!nextName) {
        showToast('Enter or speak the opposing party legal name first.');
        inp?.focus();
        return;
      }
      capOppSave.disabled = true;
      try {
        const field = currentCase.party_role === 'defendant' ? 'plaintiff_name' : 'defendant_name';
        currentCase = await patchCase(currentCase.id, { [field]: nextName });
        refreshAllViews(true);
        showToast(`Updated opposing party legal name to "${nextName}" across all rooms.`);
      } catch (err) {
        showToast(`Could not update opposing party: ${err instanceof Error ? err.message : String(err)}`);
      } finally {
        capOppSave.disabled = false;
      }
    };
  }

  // Vault: 1-at-a-Time Evidence Admissibility Plan (Accept / Reject / Prev-Next)
  body.querySelectorAll<HTMLElement>('[data-ev-plan-nav]').forEach((btn) => {
    btn.onclick = () => {
      if (!currentCase) return;
      const items = evaluateEvidenceIntakePlan(loadSavedEvidenceIntakeRaw(currentCase.id), currentCase);
      if (items.length <= 1) return;
      const dir = btn.dataset.evPlanNav === 'prev' ? -1 : 1;
      vaultAdmissibilityIdx = (vaultAdmissibilityIdx + dir + items.length) % items.length;
      openRoom('podium_vault', activeTab, false);
    };
  });
  body.querySelectorAll<HTMLElement>('[data-ev-plan-accept]').forEach((btn) => {
    btn.onclick = () => {
      if (!currentCase) return;
      const rawLabel = btn.dataset.evPlanAccept || '';
      acceptEvidenceIntakeLabel(currentCase.id, rawLabel);
      const items = evaluateEvidenceIntakePlan(loadSavedEvidenceIntakeRaw(currentCase.id), currentCase);
      const accepted = loadAcceptedEvidenceLabels(currentCase.id);
      const nextPending = items.findIndex(
        (it, i) => i > vaultAdmissibilityIdx && !accepted.has(it.rawLabel.trim().toLowerCase().replace(/\s+/g, ' ')),
      );
      if (nextPending >= 0) {
        vaultAdmissibilityIdx = nextPending;
      } else {
        const firstPending = items.findIndex(
          (it) => !accepted.has(it.rawLabel.trim().toLowerCase().replace(/\s+/g, ' ')),
        );
        vaultAdmissibilityIdx = firstPending >= 0 ? firstPending : items.length > 0 ? (vaultAdmissibilityIdx + 1) % items.length : 0;
      }
      refreshAllViews(true);
      showToast(`Accepted "${rawLabel.slice(0, 48)}" — kept in your Admissibility Plan & Binder.`);
    };
  });
  body.querySelectorAll<HTMLElement>('[data-ev-plan-reject]').forEach((btn) => {
    btn.onclick = () => {
      if (!currentCase) return;
      const rawLabel = btn.dataset.evPlanReject || '';
      rejectEvidenceIntakeLabel(currentCase.id, rawLabel);
      const remaining = evaluateEvidenceIntakePlan(loadSavedEvidenceIntakeRaw(currentCase.id), currentCase);
      if (vaultAdmissibilityIdx >= remaining.length) {
        vaultAdmissibilityIdx = Math.max(0, remaining.length - 1);
      }
      refreshAllViews(true);
      showToast(`Removed "${rawLabel.slice(0, 48)}" from your Admissibility Plan & Binder.`);
    };
  });

  // Vault: Toggle inline Raw Evidence Intake editor or Jump Straight to 3D Matrix Binder Admissibility Plan
  body.querySelectorAll<HTMLElement>('[data-open-ev-intake]').forEach((btn) => {
    btn.onclick = () => {
      const ed = body.querySelector<HTMLElement>('#vault-ev-intake-editor');
      if (!ed) return;
      const opening = ed.style.display === 'none';
      ed.style.display = opening ? 'block' : 'none';
      if (opening) {
        body.querySelector<HTMLTextAreaElement>('#vault-ev-intake-ta')?.focus();
      }
    };
  });
  const saveVaultEvBtn = body.querySelector<HTMLElement>('#vault-ev-intake-save');
  if (saveVaultEvBtn) {
    saveVaultEvBtn.onclick = () => {
      if (!currentCase) return;
      const ta = body.querySelector<HTMLTextAreaElement>('#vault-ev-intake-ta');
      const raw = ta?.value.trim() || '';
      saveEvidenceIntakeRaw(currentCase.id, raw);
      const plan = evaluateEvidenceIntakePlan(raw, currentCase);
      refreshAllViews(true);
      showToast(
        plan.length > 0
          ? `Mapped ${plan.length} evidence item(s) to your Admissibility Plan.`
          : 'Cleared raw evidence intake list.',
      );
    };
  }
  const cancelVaultEvBtn = body.querySelector<HTMLElement>('#vault-ev-intake-cancel');
  if (cancelVaultEvBtn) {
    cancelVaultEvBtn.onclick = () => {
      const ed = body.querySelector<HTMLElement>('#vault-ev-intake-editor');
      if (ed) ed.style.display = 'none';
    };
  }
  body.querySelectorAll<HTMLElement>('[data-open-matrix-admissibility]').forEach((btn) => {
    btn.onclick = () => {
      openMatrixBinderGraphModal('admissibility');
    };
  });

  // Vault: Draft/Executed status selector
  body.querySelectorAll<HTMLSelectElement>('[data-ev-status]').forEach((sel) => {
    sel.onchange = async () => {
      const evId = sel.dataset.evStatus!;
      currentCase = await updateEvidenceMetadata(cid, evId, {
        doc_status: sel.value as 'unclassified' | 'draft' | 'executed' | 'certified_copy',
      });
      refreshAllViews();
      showToast(`Updated document status → ${sel.value.replace(/_/g, ' ').toUpperCase()}`);
    };
  });

  // Vault: Inline Exhibit Date update
  body.querySelectorAll<HTMLInputElement>('[data-ev-date]').forEach((inp) => {
    inp.onchange = async () => {
      const evId = inp.dataset.evDate!;
      currentCase = await updateEvidenceMetadata(cid, evId, { event_date: inp.value.trim() });
      refreshAllViews();
      showToast(inp.value ? `Updated exhibit date → ${inp.value}` : 'Cleared exhibit date.');
    };
  });

  // Vault: Pair written Transcript exhibit to Audio/Video exhibit
  body.querySelectorAll<HTMLSelectElement>('[data-ev-transcript]').forEach((sel) => {
    sel.onchange = async () => {
      const evId = sel.dataset.evTranscript!;
      currentCase = await updateEvidenceMetadata(cid, evId, { linked_transcript_bates: sel.value });
      refreshAllViews();
      showToast(sel.value ? `Paired written transcript ${sel.value}.` : 'Unpaired written transcript.');
    };
  });

  // Vault: Pin & Delete Audio/Video Timestamp Bookmarks
  body.querySelectorAll<HTMLElement>('[data-add-ts]').forEach((btn) => {
    btn.onclick = async () => {
      if (!currentCase) return;
      const evId = btn.dataset.addTs!;
      const ev = currentCase.evidence_items.find((x) => x.id === evId);
      const timeVal = (document.getElementById(`ts-time-${evId}`) as HTMLInputElement | null)?.value.trim() || '';
      const noteVal = (document.getElementById(`ts-note-${evId}`) as HTMLInputElement | null)?.value.trim() || '';
      if (!timeVal || !noteVal) {
        showToast('Enter both a timestamp (e.g. 02:14) and a short factual note.');
        return;
      }
      let existing: Array<{ time: string; note: string }> = [];
      try {
        existing = JSON.parse(ev?.media_timestamps_json || '[]');
      } catch {
        existing = [];
      }
      existing.push({ time: timeVal, note: noteVal });
      try {
        currentCase = await updateEvidenceMetadata(cid, evId, { media_timestamps: existing });
        refreshAllViews();
        showToast(`Pinned timestamp [${timeVal}] onto ${ev?.bates_number || 'exhibit'}.`);
      } catch (err) {
        showToast(`Could not pin timestamp: ${err instanceof Error ? err.message : String(err)}`);
      }
    };
  });
  body.querySelectorAll<HTMLElement>('[data-del-ts]').forEach((btn) => {
    btn.onclick = async () => {
      if (!currentCase) return;
      const evId = btn.dataset.delTs!;
      const idx = Number(btn.dataset.tsIdx);
      const ev = currentCase.evidence_items.find((x) => x.id === evId);
      let existing: Array<{ time: string; note: string }> = [];
      try {
        existing = JSON.parse(ev?.media_timestamps_json || '[]');
      } catch {
        existing = [];
      }
      existing.splice(idx, 1);
      currentCase = await updateEvidenceMetadata(cid, evId, { media_timestamps: existing });
      refreshAllViews();
      showToast('Removed timestamp bookmark.');
    };
  });

  // Discovery: Set Date Served & Mark Received / Reopen
  body.querySelectorAll<HTMLElement>('[data-serve-discovery]').forEach((btn) => {
    btn.onclick = async () => {
      const itemId = btn.dataset.serveDiscovery!;
      const dateVal = (document.getElementById(`disc-served-${itemId}`) as HTMLInputElement | null)?.value.trim() || '';
      if (!dateVal) {
        showToast('Pick the exact Date Discovery Was Served first.');
        return;
      }
      try {
        currentCase = await markDiscoveryServed(cid, itemId, dateVal);
        refreshAllViews();
        showToast('Recorded Discovery Date Served and synced response clock.');
      } catch (err) {
        showToast(`Could not save Date Served: ${err instanceof Error ? err.message : String(err)}`);
      }
    };
  });
  body.querySelectorAll<HTMLElement>('[data-receive-discovery]').forEach((btn) => {
    btn.onclick = async () => {
      const itemId = btn.dataset.receiveDiscovery!;
      currentCase = await toggleDiscoveryReceived(cid, itemId);
      refreshAllViews();
      showToast('Updated discovery status and synced Deadlines clock.');
    };
  });

  // Deadlines: Inline Date Served Update / Clear + Custom Deadline CRUD
  const saveDlServed = body.querySelector<HTMLElement>('[data-action="save-dl-served"]');
  if (saveDlServed) {
    saveDlServed.onclick = async () => {
      const val = (document.getElementById('dl-served-date') as HTMLInputElement | null)?.value.trim() || '';
      currentCase = await patchCase(cid, { served_date_iso: val });
      refreshAllViews();
      showToast(val ? `Updated Date Served → ${val}` : 'Cleared Date Served.');
    };
  }
  const clearDlServed = body.querySelector<HTMLElement>('[data-action="clear-dl-served"]');
  if (clearDlServed) {
    clearDlServed.onclick = async () => {
      currentCase = await patchCase(cid, { served_date_iso: '' });
      refreshAllViews();
      showToast('Cleared Date Served across all statutory clocks.');
    };
  }

  const addCdl = body.querySelector<HTMLElement>('[data-action="add-custom-deadline"]');
  if (addCdl) {
    addCdl.onclick = async () => {
      const title = (document.getElementById('cdl-title') as HTMLInputElement).value.trim();
      const due_date_iso = (document.getElementById('cdl-date') as HTMLInputElement).value.trim();
      const source_bates = (document.getElementById('cdl-source') as HTMLSelectElement).value;
      if (title.length < 2 || !due_date_iso) {
        showToast('Enter a deadline title (at least 2 characters) and due date.');
        return;
      }
      try {
        currentCase = await addCustomDeadline(cid, { title, due_date_iso, source_bates });
        refreshAllViews();
        showToast(`Added document-sourced deadline (${due_date_iso}).`);
      } catch (err) {
        showToast(`Could not add deadline: ${err instanceof Error ? err.message : String(err)}`);
      }
    };
  }
  body.querySelectorAll<HTMLElement>('[data-toggle-deadline]').forEach((btn) => {
    btn.onclick = async () => {
      currentCase = await toggleCustomDeadline(cid, btn.dataset.toggleDeadline!);
      refreshAllViews();
    };
  });
  body.querySelectorAll<HTMLElement>('[data-delete-deadline]').forEach((btn) => {
    btn.onclick = async () => {
      currentCase = await deleteCustomDeadline(cid, btn.dataset.deleteDeadline!);
      refreshAllViews();
    };
  });

  // Courtroom: Claim-to-Proof Element Mapper (Add + Inline Exhibit Link + Delete)
  const addClm = body.querySelector<HTMLElement>('[data-action="add-claim"]');
  if (addClm) {
    addClm.onclick = async () => {
      const claim_title = (document.getElementById('clm-title') as HTMLInputElement).value.trim();
      const element_text = (document.getElementById('clm-text') as HTMLInputElement).value.trim();
      const linked_bates = (document.getElementById('clm-bates') as HTMLSelectElement).value;
      if (claim_title.length < 2 || element_text.length < 2) {
        showToast('Enter both a Claim/Defense label and element (at least 2 characters each).');
        return;
      }
      try {
        currentCase = await addClaimElement(cid, {
          claim_title,
          element_text,
          linked_bates,
          status: linked_bates ? 'proven' : 'missing',
        });
        refreshAllViews();
        showToast('Added element to Claim-to-Proof Checklist.');
      } catch (err) {
        showToast(`Could not add claim element: ${err instanceof Error ? err.message : String(err)}`);
      }
    };
  }
  body.querySelectorAll<HTMLSelectElement>('[data-link-claim]').forEach((sel) => {
    sel.onchange = async () => {
      const clId = sel.dataset.linkClaim!;
      currentCase = await updateClaimElement(cid, clId, {
        linked_bates: sel.value,
        status: sel.value ? 'proven' : 'missing',
      });
      refreshAllViews();
      showToast(sel.value ? `Linked ${sel.value} → PROVEN.` : 'Unlinked exhibit → GAP.');
    };
  });
  body.querySelectorAll<HTMLElement>('[data-delete-claim]').forEach((btn) => {
    btn.onclick = async () => {
      currentCase = await deleteClaimElement(cid, btn.dataset.deleteClaim!);
      refreshAllViews();
    };
  });

  // Courtroom: Witness & Exhibit Directory (Add + Inline Subpoena Status + Delete)
  const addWit = body.querySelector<HTMLElement>('[data-action="add-witness"]');
  if (addWit) {
    addWit.onclick = async () => {
      const name = (document.getElementById('wit-name') as HTMLInputElement).value.trim();
      const role = (document.getElementById('wit-role') as HTMLInputElement).value.trim() || 'Fact Witness';
      const linked_bates = (document.getElementById('wit-bates') as HTMLSelectElement).value;
      const subpoena_status = (document.getElementById('wit-subp') as HTMLSelectElement).value;
      const notes = (document.getElementById('wit-notes') as HTMLInputElement | null)?.value.trim() || '';
      if (name.length < 2) {
        showToast('Enter witness name (at least 2 characters).');
        return;
      }
      try {
        currentCase = await addWitness(cid, { name, role, linked_bates, subpoena_status, notes });
        refreshAllViews();
        showToast(`Added witness ${name}.`);
      } catch (err) {
        showToast(`Could not add witness: ${err instanceof Error ? err.message : String(err)}`);
      }
    };
  }
  body.querySelectorAll<HTMLSelectElement>('[data-wit-subp]').forEach((sel) => {
    sel.onchange = async () => {
      currentCase = await updateWitness(cid, sel.dataset.witSubp!, { subpoena_status: sel.value });
      refreshAllViews();
      showToast(`Updated witness subpoena status → ${sel.value.replace(/_/g, ' ')}.`);
    };
  });
  body.querySelectorAll<HTMLElement>('[data-delete-witness]').forEach((btn) => {
    btn.onclick = async () => {
      currentCase = await deleteWitness(cid, btn.dataset.deleteWitness!);
      refreshAllViews();
    };
  });

  // Clerk: Certified-Mail & Service Proof Tracker (Add + Inline Served Date + Delete)
  const addSp = body.querySelector<HTMLElement>('[data-action="add-service-proof"]');
  if (addSp) {
    addSp.onclick = async () => {
      const recipient = (document.getElementById('sp-recip') as HTMLInputElement).value.trim();
      const method = (document.getElementById('sp-method') as HTMLInputElement).value.trim() || 'USPS Certified Mail';
      const tracking_number = (document.getElementById('sp-track') as HTMLInputElement).value.trim();
      const date_mailed = (document.getElementById('sp-mailed') as HTMLInputElement).value.trim();
      const date_served = (document.getElementById('sp-served') as HTMLInputElement).value.trim();
      const linked_bates = (document.getElementById('sp-bates') as HTMLSelectElement).value;
      if (recipient.length < 2) {
        showToast('Enter recipient name (at least 2 characters).');
        return;
      }
      try {
        currentCase = await addServiceProof(cid, {
          recipient,
          method,
          tracking_number,
          date_mailed,
          date_served,
          linked_bates,
        });
        refreshAllViews();
        showToast(`Logged service proof for ${recipient}.`);
      } catch (err) {
        showToast(`Could not log service proof: ${err instanceof Error ? err.message : String(err)}`);
      }
    };
  }
  body.querySelectorAll<HTMLElement>('[data-save-sp-served]').forEach((btn) => {
    btn.onclick = async () => {
      const spId = btn.dataset.saveSpServed!;
      const dt = (document.getElementById(`sp-upd-served-${spId}`) as HTMLInputElement | null)?.value.trim() || '';
      if (!dt) {
        showToast('Pick the Date Served first.');
        return;
      }
      currentCase = await updateServiceProof(cid, spId, { date_served: dt });
      refreshAllViews();
      showToast(`Recorded Service Proof date served (${dt}).`);
    };
  });
  body.querySelectorAll<HTMLElement>('[data-delete-service-proof]').forEach((btn) => {
    btn.onclick = async () => {
      currentCase = await deleteServiceProof(cid, btn.dataset.deleteServiceProof!);
      refreshAllViews();
    };
  });

  // Courtroom: Itemized Financial & Settlement Ledger
  const addLed = body.querySelector<HTMLElement>('[data-action="add-ledger"]');
  if (addLed) {
    addLed.onclick = async () => {
      const entry_type = (document.getElementById('led-type') as HTMLSelectElement).value as
        | 'expense'
        | 'payment_credit'
        | 'demand'
        | 'offer';
      const amount_dollars = Number((document.getElementById('led-amt') as HTMLInputElement).value);
      const entry_date = (document.getElementById('led-date') as HTMLInputElement | null)?.value.trim() || '';
      const description = (document.getElementById('led-desc') as HTMLInputElement).value.trim();
      const linked_bates = (document.getElementById('led-bates') as HTMLSelectElement).value;
      if (description.length < 2 || Number.isNaN(amount_dollars) || amount_dollars < 0) {
        showToast('Enter a description (at least 2 characters) and a valid non-negative dollar amount.');
        return;
      }
      try {
        currentCase = await addLedgerEntry(cid, {
          entry_type,
          entry_date,
          description,
          amount_dollars,
          linked_bates,
        });
        refreshAllViews();
        showToast(`Logged $${amount_dollars.toFixed(2)} entry to ledger.`);
      } catch (err) {
        showToast(`Could not add ledger entry: ${err instanceof Error ? err.message : String(err)}`);
      }
    };
  }
  body.querySelectorAll<HTMLElement>('[data-delete-ledger]').forEach((btn) => {
    btn.onclick = async () => {
      currentCase = await deleteLedgerEntry(cid, btn.dataset.deleteLedger!);
      refreshAllViews();
    };
  });

  // Courtroom: Hearing Objection & Ruling Preservation Log (Add + Inline Ruling + Delete)
  const addObj = body.querySelector<HTMLElement>('[data-action="add-objection"]');
  if (addObj) {
    addObj.onclick = async () => {
      const hearing_date = (document.getElementById('obj-date') as HTMLInputElement).value.trim();
      const ruling = (document.getElementById('obj-ruling') as HTMLSelectElement).value;
      const motion_or_objection = (document.getElementById('obj-text') as HTMLInputElement).value.trim();
      const linked_bates = (document.getElementById('obj-bates') as HTMLSelectElement).value;
      if (motion_or_objection.length < 2) {
        showToast('Enter the motion or objection raised on the record (at least 2 characters).');
        return;
      }
      try {
        currentCase = await addObjectionLog(cid, {
          hearing_date,
          motion_or_objection,
          ruling,
          linked_bates,
          notes: '',
        });
        refreshAllViews();
        showToast('Logged hearing ruling for appellate preservation.');
      } catch (err) {
        showToast(`Could not log hearing ruling: ${err instanceof Error ? err.message : String(err)}`);
      }
    };
  }
  body.querySelectorAll<HTMLSelectElement>('[data-obj-ruling]').forEach((sel) => {
    sel.onchange = async () => {
      currentCase = await updateObjectionLog(cid, sel.dataset.objRuling!, { ruling: sel.value });
      refreshAllViews();
      showToast(`Updated hearing ruling → ${sel.value.toUpperCase()}.`);
    };
  });
  body.querySelectorAll<HTMLElement>('[data-delete-objection]').forEach((btn) => {
    btn.onclick = async () => {
      currentCase = await deleteObjectionLog(cid, btn.dataset.deleteObjection!);
      refreshAllViews();
    };
  });
}

let intakeQueue: IntakeAutoReadResponse[] = [];
let intakeBatchTotal = 0;
let pendingIntake: IntakeAutoReadResponse | null = null;
let selectedIntakeSource: 'my_proof' | 'opposing_side' | 'court_clerk' = 'my_proof';
let selectedServedDate = '';

function closeIntakeModal(clearQueue = true): void {
  pendingIntake = null;
  if (clearQueue) {
    intakeQueue = [];
    intakeBatchTotal = 0;
  }
  document.getElementById('intake-backdrop')!.classList.add('hidden');
}

function advanceIntakeQueue(): void {
  if (intakeQueue.length > 0) {
    const nextItem = intakeQueue.shift()!;
    showAutoReadConfirmCard(nextItem);
  } else {
    closeIntakeModal(true);
  }
}

function showAutoReadConfirmCard(resp: IntakeAutoReadResponse): void {
  pendingIntake = resp;
  const p = resp.proposal;
  selectedIntakeSource = p.suggested_source || 'my_proof';
  // Strict Provenance & Pure Accept/Reject: NEVER auto-select an arbitrary extracted document date as Date Served!
  selectedServedDate = '';

  const curIdx = Math.max(1, intakeBatchTotal - intakeQueue.length);
  const queueTag = intakeBatchTotal > 1 ? ` (${curIdx} of ${intakeBatchTotal})` : '';
  document.getElementById('ic-header')!.textContent = `Read "${resp.evidence.filename}"${queueTag}`;
  document.getElementById('ic-sub')!.textContent =
    `${p.doc_kind || 'Case Record'} · ${resp.evidence.hash_verified ? 'Sealed in Safe · Original Verified' : '⚠ INTEGRITY MISMATCH — RE-UPLOAD ORIGINAL'}`;
  const applyAllBtn = document.getElementById('ic-apply-all') as HTMLElement | null;
  if (applyAllBtn) {
    applyAllBtn.style.display = intakeQueue.length > 0 ? 'inline-block' : 'none';
    applyAllBtn.textContent = `✓ Confirm All Remaining (${intakeQueue.length + 1})`;
  }
  document.getElementById('ic-apply')!.textContent =
    intakeQueue.length > 0 ? '✓ Confirm & Next File →' : '✓ Confirm & Apply';

  const body = document.getElementById('ic-body')!;
  const dates = p.extracted_dates || [];
  body.innerHTML = `
    ${
      !resp.evidence.hash_verified
        ? `<div class="callout warn" style="border-color:var(--red)"><strong>⚠ Digital Fingerprint Mismatch:</strong> The file bytes changed during upload. Remove and re-upload your original file before court filing.</div>`
        : ''
    }
    ${
      p.pii_total > 0
        ? `<div class="callout warn"><strong>Privacy Shield Alert:</strong> Found ${p.pii_total} unredacted SSN/Card/DOB item(s) inside this file. Original stays private; use the Redacted Copy before public e-filing.</div>`
        : ''
    }
    <div class="card">
      <h4>1. Who Sent This Document?</h4>
      <div class="chip-row" id="ic-source-chips">
        <button class="chip ${selectedIntakeSource === 'my_proof' ? 'active' : ''}" data-src="my_proof">My Proof / Record</button>
        <button class="chip ${selectedIntakeSource === 'opposing_side' ? 'active' : ''}" data-src="opposing_side">${currentCase?.proceeding_type === 'criminal_defense' ? 'Prosecutor / State' : 'Opposing Party'}</button>
        <button class="chip ${selectedIntakeSource === 'court_clerk' ? 'active' : ''}" data-src="court_clerk">Court / Clerk Notice</button>
      </div>
    </div>
    ${
      p.case_number_hint || p.court_hint
        ? `<div class="card">
            <h4>2. Detected Case &amp; Court Details</h4>
            ${p.case_number_hint ? `<label style="display:block;margin-bottom:4px"><input type="checkbox" id="ic-use-case" checked /> Set Case Number to <strong>${escHtml(p.case_number_hint)}</strong></label>` : ''}
            ${p.court_hint ? `<label style="display:block"><input type="checkbox" id="ic-use-court" checked /> Set Court Name to <strong>${escHtml(p.court_hint)}</strong></label>` : ''}
          </div>`
        : ''
    }
    <div class="card">
      <h4>${p.case_number_hint || p.court_hint ? '3.' : '2.'} Dates Found Inside Document (Opt-In Only)</h4>
      <p style="font-size:12px;color:var(--muted)">CourtForge never guesses your service date. Only click a date chip below if it is your verified <strong>Date Served / Received</strong>:</p>
      <div class="chip-row" id="ic-date-chips">
        <button class="chip active" data-dt="">Keep Current Date Served (Default)</button>
        ${dates.map((d) => `<button class="chip" data-dt="${escHtml(d)}">Served: ${escHtml(d)}</button>`).join('')}
      </div>
    </div>
    <div class="card">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:6px">
        <h4 style="margin:0">Timeline &amp; Extracted Summary</h4>
        <button class="btn-ghost" style="padding:2px 8px;font-size:11px" id="ic-view-orig">👁 View Original</button>
      </div>
      ${
        p.exif_captured_at
          ? `<div style="margin-bottom:8px;padding:7px 9px;border-radius:6px;background:rgba(212,168,79,0.08);border:1px solid var(--border-brass);font-size:11.5px">
              <div style="color:var(--brass-bright);font-weight:700">📸 Photo / Screenshot Metadata (${p.exif_source === 'exif' ? 'EXIF' : 'Filename'}): <span class="mono">${escHtml(p.exif_captured_at)}</span>${p.exif_device ? ` · ${escHtml(p.exif_device)}` : ''}</div>
              ${
                p.exif_date_iso
                  ? `<label style="display:block;margin-top:4px"><input type="checkbox" id="ic-use-exif-date" /> Stamp capture date (<strong>${escHtml(p.exif_date_iso)}</strong>) on this exhibit <span style="color:var(--muted)">(for screenshots of text messages, leave unchecked and type the actual message date later)</span></label>`
                  : ''
              }
            </div>`
          : ''
      }
      ${
        p.suggested_timeline
          ? `<label style="display:block;margin-bottom:6px">
              <input type="checkbox" id="ic-add-tl" checked /> Add extracted date <strong>${escHtml(p.suggested_timeline.event_date)}</strong> — "${escHtml(resp.evidence.filename)}" to Plotted Timeline
            </label>`
          : `<div style="font-size:11.5px;color:var(--muted);margin-bottom:6px">No document text date found inside this uploaded file — no timeline date inferred.</div>`
      }
      <div style="font-size:11.5px;color:#c7d2df">${escHtml(p.excerpt)}</div>
      ${p.extracted_amounts.length ? `<div class="mono" style="color:var(--brass-bright);margin-top:5px">Amounts detected: ${escHtml(p.extracted_amounts.join(', '))}</div>` : ''}
    </div>
  `;

  const icViewBtn = body.querySelector<HTMLElement>('#ic-view-orig');
  if (icViewBtn && currentCase) {
    const cidNow = currentCase.id;
    const evIdNow = resp.evidence.id;
    icViewBtn.onclick = () => {
      void openOriginalEvidenceModal(cidNow, evIdNow);
    };
  }

  body.querySelectorAll<HTMLElement>('#ic-source-chips .chip').forEach((btn) => {
    btn.onclick = () => {
      selectedIntakeSource = btn.dataset.src as 'my_proof' | 'opposing_side' | 'court_clerk';
      body.querySelectorAll('#ic-source-chips .chip').forEach((c) => c.classList.toggle('active', c === btn));
    };
  });
  body.querySelectorAll<HTMLElement>('#ic-date-chips .chip').forEach((btn) => {
    btn.onclick = () => {
      selectedServedDate = btn.dataset.dt || '';
      body.querySelectorAll('#ic-date-chips .chip').forEach((c) => c.classList.toggle('active', c === btn));
    };
  });

  document.getElementById('intake-backdrop')!.classList.remove('hidden');
}

document.getElementById('ic-close')!.onclick = () => closeIntakeModal(true);
document.getElementById('ic-skip')!.onclick = () => advanceIntakeQueue();

async function applyProposalToCase(
  cid: string,
  proposal: IntakeAutoReadResponse['proposal'],
  sourceTag: 'my_proof' | 'opposing_side' | 'court_clerk',
  useCaseHint: boolean,
  useCourtHint: boolean,
  servedDt: string,
  addTimeline: boolean,
): Promise<void> {
  const patch: Record<string, unknown> = {};
  if (useCaseHint && proposal.case_number_hint) {
    patch.case_number = proposal.case_number_hint;
    if (currentCase?.title.startsWith('Untitled Case Workspace')) {
      patch.title = `Active Case Workspace (#${proposal.case_number_hint})`;
    }
  }
  if (useCourtHint && proposal.court_hint) patch.court_name = proposal.court_hint;
  if (servedDt) patch.served_date_iso = servedDt;
  if (Object.keys(patch).length > 0) {
    currentCase = await patchCase(cid, patch);
  }
  if (addTimeline && proposal.suggested_timeline) {
    const srcPrefix =
      sourceTag === 'court_clerk' ? '[Court] ' : sourceTag === 'opposing_side' ? '[Opposing] ' : '';
    await addTimelineEvent(cid, {
      ...proposal.suggested_timeline,
      title: `${srcPrefix}${proposal.suggested_timeline.title}`,
    });
  }
}

document.getElementById('ic-apply')!.onclick = async () => {
  if (!pendingIntake || !currentCase) return;
  const { proposal, evidence } = pendingIntake;
  const cid = currentCase.id;
  const useCase = (document.getElementById('ic-use-case') as HTMLInputElement | null)?.checked ?? false;
  const useCourt = (document.getElementById('ic-use-court') as HTMLInputElement | null)?.checked ?? false;
  const addTl = (document.getElementById('ic-add-tl') as HTMLInputElement | null)?.checked ?? false;
  const useExifDate = (document.getElementById('ic-use-exif-date') as HTMLInputElement | null)?.checked ?? false;
  if (useExifDate && proposal.exif_date_iso) {
    await updateEvidenceMetadata(cid, evidence.id, { event_date: proposal.exif_date_iso });
  }
  await applyProposalToCase(cid, proposal, selectedIntakeSource, useCase, useCourt, selectedServedDate, addTl);

  currentCase = await fetchDefaultCase();
  refreshAllViews();
  if (intakeQueue.length > 0) {
    advanceIntakeQueue();
  } else {
    closeIntakeModal(true);
    showToast('Applied confirmed document facts — Ripeness Gate & deadlines updated across all rooms.');
  }
};

document.getElementById('ic-apply-all')!.onclick = async () => {
  if (!pendingIntake || !currentCase) return;
  const cid = currentCase.id;
  const firstUseCase = (document.getElementById('ic-use-case') as HTMLInputElement | null)?.checked ?? false;
  const firstUseCourt = (document.getElementById('ic-use-court') as HTMLInputElement | null)?.checked ?? false;
  const firstAddTl = (document.getElementById('ic-add-tl') as HTMLInputElement | null)?.checked ?? false;
  const allItems = [pendingIntake, ...intakeQueue];
  for (let i = 0; i < allItems.length; i++) {
    const p = allItems[i].proposal;
    const src = i === 0 ? selectedIntakeSource : p.suggested_source || 'my_proof';
    // Strict Accept/Reject: ONLY apply Date Served if user explicitly selected one on current card (never guess on files 2..N!)
    const srv = i === 0 ? selectedServedDate : '';
    const useCase = i === 0 ? firstUseCase : (currentCase?.case_number || '').startsWith('PRO-SE-') && Boolean(p.case_number_hint);
    const useCourt = i === 0 ? firstUseCourt : Boolean(currentCase?.court_name.includes('[MISSING:')) && Boolean(p.court_hint);
    const addTl = i === 0 ? firstAddTl : Boolean(p.suggested_timeline);
    await applyProposalToCase(cid, p, src, useCase, useCourt, srv, addTl);
  }
  closeIntakeModal(true);
  currentCase = await fetchDefaultCase();
  refreshAllViews();
  showToast(`Confirmed & applied all ${allItems.length} uploaded files cleanly (no dates guessed).`);
};

const LARGE_MEDIA_THRESHOLD_BYTES = 25 * 1024 * 1024;
const MEDIA_EXT_RE = /\.(mp3|wav|m4a|ogg|mp4|mov|webm)$/i;
const IMAGE_EXT_RE = /\.(png|jpe?g|webp|bmp|gif)$/i;

interface AutoMediaJob {
  caseId: string;
  evidenceId: string;
  bates: string;
  filename: string;
  kind: 'image_ocr' | 'audio_video';
}

const autoMediaQueue: AutoMediaJob[] = [];
let autoMediaRunning = false;
let autoMediaCancelled = false;

function updateMediaBgPill(visible: boolean, icon = '🎙', title = '', sub = ''): void {
  const pill = document.getElementById('media-bg-pill');
  const iconEl = document.getElementById('media-bg-icon');
  const titleEl = document.getElementById('media-bg-title');
  const subEl = document.getElementById('media-bg-sub');
  if (!pill) return;
  pill.classList.toggle('hidden', !visible);
  if (!visible) return;
  if (iconEl) iconEl.textContent = icon;
  if (titleEl) titleEl.textContent = title;
  if (subEl) subEl.textContent = sub;
}

document.getElementById('media-bg-cancel')?.addEventListener('click', () => {
  autoMediaCancelled = true;
  autoMediaQueue.length = 0;
  updateMediaBgPill(false);
  showToast('Stopped background media OCR / transcription queue.');
});

function autoQueuePendingVaultMedia(caseData: CaseDetail | null): void {
  if (!caseData) return;
  const pending = (caseData.evidence_items || []).filter((e) => {
    if (e.linked_transcript_bates) return false;
    const isMedia =
      e.mime_type.startsWith('audio/') || e.mime_type.startsWith('video/') || MEDIA_EXT_RE.test(e.filename);
    const isImg = e.mime_type.startsWith('image/') || IMAGE_EXT_RE.test(e.filename);
    if (!isMedia && !isImg) return false;
    // Skip >25MB local-only media from an earlier browser session unless still in sessionLocalFiles
    if (isMedia && e.size_bytes > LARGE_MEDIA_THRESHOLD_BYTES && !sessionLocalFiles.has(e.id)) {
      return false;
    }
    return true;
  });
  if (!pending.length) return;
  enqueueAutoMediaJobs(
    pending.map((e) => ({
      caseId: caseData.id,
      evidenceId: e.id,
      bates: e.bates_number,
      filename: e.filename,
      kind:
        e.mime_type.startsWith('audio/') || e.mime_type.startsWith('video/') || MEDIA_EXT_RE.test(e.filename)
          ? 'audio_video'
          : 'image_ocr',
    })),
  );
}

function enqueueAutoMediaJobs(jobs: AutoMediaJob[]): void {
  let added = 0;
  for (const job of jobs) {
    if (autoMediaQueue.some((q) => q.evidenceId === job.evidenceId)) continue;
    autoMediaQueue.push(job);
    added++;
  }
  if (added > 0 && !autoMediaRunning) {
    autoMediaCancelled = false;
    void processAutoMediaQueue();
  }
}

async function processAutoMediaQueue(): Promise<void> {
  if (autoMediaRunning) return;
  autoMediaRunning = true;
  let completed = 0;
  let skippedLocalOnly = 0;

  try {
    while (autoMediaQueue.length > 0 && !autoMediaCancelled) {
      const job = autoMediaQueue.shift()!;
      const remaining = autoMediaQueue.length + 1;
      const icon = job.kind === 'audio_video' ? '🎙' : '🔎';
      const label = job.kind === 'audio_video' ? 'Transcribing' : 'Reading OCR';
      updateMediaBgPill(
        true,
        icon,
        `${label} ${job.bates} (${remaining} left · Non-UPL Draft)`,
        job.filename,
      );

      try {
        // Resolve original bytes: prefer in-memory session file (handles >25MB local-only videos seamlessly!)
        let sourceBlob: Blob | undefined = sessionLocalFiles.get(job.evidenceId);
        if (!sourceBlob) {
          try {
            sourceBlob = await fetchOriginalEvidenceBlob(job.caseId, job.evidenceId);
          } catch {
            // Large >25MB media from a prior session is local-only on the user's disk — skip quietly in auto-batch
            skippedLocalOnly++;
            continue;
          }
        }
        if (autoMediaCancelled) break;

        if (job.kind === 'image_ocr') {
          const { runLocalImageOcr } = await import('./services/localMediaAi');
          const res = await runLocalImageOcr(sourceBlob, lang, (msg) => {
            updateMediaBgPill(true, '🔎', `OCR ${job.bates} (${remaining} left · Non-UPL Draft)`, msg);
          });
          if (autoMediaCancelled) break;
          const saved = await attachAutoTranscript(job.caseId, job.evidenceId, {
            transcript_text: res.text,
            source_kind: 'image_ocr',
            model_label: res.modelLabel,
            timestamps: [],
          });
          currentCase = saved.case;
          completed++;
          refreshAllViews(false);
        } else {
          const { runLocalAudioVideoTranscribe } = await import('./services/localMediaAi');
          // Use balanced 'base' Whisper for smooth background auto-transcription on drop
          const res = await runLocalAudioVideoTranscribe(
            sourceBlob,
            lang,
            (msg) => {
              updateMediaBgPill(true, '🎙', `Transcribing ${job.bates} (${remaining} left · Non-UPL Draft)`, msg);
            },
            'base',
          );
          if (autoMediaCancelled) break;
          const saved = await attachAutoTranscript(job.caseId, job.evidenceId, {
            transcript_text: res.text,
            source_kind: 'audio_video',
            model_label: res.modelLabel,
            timestamps: res.timestamps,
          });
          currentCase = saved.case;
          completed++;
          refreshAllViews(false);
        }
      } catch (err) {
        console.warn(`Auto media evaluation skipped for ${job.bates}:`, err);
      }
    }
  } finally {
    autoMediaRunning = false;
    updateMediaBgPill(false);
    if (completed > 0) {
      showToast(
        `✓ Auto-indexed ${completed} media/screenshot draft extract(s) into Matrix, Calendar & Discrepancy checks (Human Review Required).`,
      );
      if (activeRoom === 'podium_vault') openRoom('podium_vault', 'tool', false);
    } else if (skippedLocalOnly > 0) {
      showToast(
        `Skipped ${skippedLocalOnly} large >25 MB local-only video(s) from an earlier session — click Auto-Transcribe on that card to re-select its local file.`,
      );
    }
  }
}

function isUnfinishedBuiltMotionFilename(filename: string): boolean {
  const isPleading = /\b(motion|petition|answer|general\s*denial|continuance|summary\s*judgment|dismiss|compel|trcp\s*145|inability)\b/i.test(
    filename,
  );
  if (!isPleading) return false;
  // Pre-filed motions, file-stamped copies, court orders, and opposing-party served docs enter Vault directly!
  if (/\b(pre[\s-]*filed|file[\s-]*stamp|filed|served|opposing|order|citation|clerk|final|efile[\s-]*ready)\b/i.test(filename)) {
    return false;
  }
  return /\b(draft|wip|working|unsigned|unfinished)\b/i.test(filename);
}

async function handleFileUploads(files: FileList): Promise<void> {
  if (!currentCase) return;
  const batch: IntakeAutoReadResponse[] = [];
  const mediaJobsToQueue: AutoMediaJob[] = [];
  for (const file of Array.from(files)) {
    try {
      if (isUnfinishedBuiltMotionFilename(file.name)) {
        showToast(
          `🔒 Vault Gate Blocked "${file.name}": Built draft motions must be verified Complete, TRCP 21c redacted & eFile-Ready before Vault admittance. (Hard evidence, pre-filed motions & opposing served docs enter directly.)`,
        );
        continue;
      }
      const isZip =
        file.name.toLowerCase().endsWith('.zip') ||
        file.type === 'application/zip' ||
        file.type === 'application/x-zip-compressed';
      if (isZip) {
        showToast(`Auto-separating files inside ${file.name}...`);
        const zipRes = await intakeZipArchive(currentCase.id, file);
        currentCase = zipRes.case;
        for (const entry of zipRes.items) {
          batch.push({ evidence: entry.evidence, proposal: entry.proposal, case: zipRes.case });
        }
        const skipNote = zipRes.skipped_count > 0 ? ` (${zipRes.skipped_count} skipped)` : '';
        showToast(`Auto-separated ${zipRes.separated_count} file(s) from ${file.name}${skipNote}.`);
        continue;
      }
      const isEml = file.name.toLowerCase().endsWith('.eml') || file.type === 'message/rfc822';
      if (isEml) {
        showToast(`Sealing email & extracting attachments from ${file.name}...`);
        const emlRes = await intakeEmailFile(currentCase.id, file);
        currentCase = emlRes.case;
        for (const entry of emlRes.items) {
          batch.push({ evidence: entry.evidence, proposal: entry.proposal, case: emlRes.case });
        }
        const skipNote = emlRes.skipped_count > 0 ? ` (${emlRes.skipped_count} skipped)` : '';
        showToast(
          `Sealed email & extracted ${emlRes.extracted_attachments} attachment(s) from ${file.name}${skipNote}.`,
        );
        continue;
      }
      const isMedia =
        file.type.startsWith('audio/') || file.type.startsWith('video/') || MEDIA_EXT_RE.test(file.name);
      const isImage = file.type.startsWith('image/') || IMAGE_EXT_RE.test(file.name);
      if (isMedia && file.size > LARGE_MEDIA_THRESHOLD_BYTES) {
        showToast(`Sealing large media locally via digital fingerprint (${file.name})...`);
        const result = await sealLargeMediaReceipt(currentCase.id, file);
        if (result.duplicate) {
          showToast(`Skipped duplicate: ${result.message}`);
          continue;
        }
        sessionLocalFiles.set(result.data.evidence.id, file);
        currentCase = result.data.case;
        batch.push(result.data);
        mediaJobsToQueue.push({
          caseId: currentCase.id,
          evidenceId: result.data.evidence.id,
          bates: result.data.evidence.bates_number,
          filename: result.data.evidence.filename,
          kind: 'audio_video',
        });
        continue;
      }
      showToast(`Reading & sealing ${file.name}...`);
      const result = await intakeAndAutoReadFile(currentCase.id, file);
      if (result.duplicate) {
        showToast(`Skipped duplicate: ${result.message}`);
        continue;
      }
      sessionLocalFiles.set(result.data.evidence.id, file);
      currentCase = result.data.case;
      batch.push(result.data);
      if ((isMedia || isImage) && !result.data.evidence.linked_transcript_bates) {
        mediaJobsToQueue.push({
          caseId: currentCase.id,
          evidenceId: result.data.evidence.id,
          bates: result.data.evidence.bates_number,
          filename: result.data.evidence.filename,
          kind: isMedia ? 'audio_video' : 'image_ocr',
        });
      }
    } catch (err) {
      showToast(`Could not add "${file.name}": ${err instanceof Error ? err.message : String(err)}`);
    }
  }
  refreshAllViews(false);
  const tcalOpen = !document.getElementById('timeline-cal-backdrop')?.classList.contains('hidden');
  if (tcalOpen) {
    renderAndWireTimelineCalendar();
  }
  if (mediaJobsToQueue.length > 0) {
    enqueueAutoMediaJobs(mediaJobsToQueue);
  }
  if (!tcalOpen && rotunda?.getActiveScene() !== 'recess_office') {
    openRoom('podium_vault', 'tool');
  }
  if (batch.length > 0) {
    intakeQueue = batch.slice(1);
    intakeBatchTotal = batch.length;
    showAutoReadConfirmCard(batch[0]);
  }
}

let wizAuthIsRegister = true;
const USER_PROFILE_KEY = 'cf_user_intake_profile_v1';

interface LocalUserProfile {
  full_name: string;
  party_role: 'plaintiff' | 'defendant';
  phone: string;
  address: string;
}

function loadLocalUserProfile(): LocalUserProfile {
  try {
    const raw = JSON.parse(localStorage.getItem(USER_PROFILE_KEY) || '{}');
    return {
      full_name: String(raw.full_name || ''),
      party_role: raw.party_role === 'plaintiff' ? 'plaintiff' : 'defendant',
      phone: String(raw.phone || ''),
      address: String(raw.address || ''),
    };
  } catch {
    return { full_name: '', party_role: 'defendant', phone: '', address: '' };
  }
}

function saveLocalUserProfile(profile: LocalUserProfile): void {
  try {
    localStorage.setItem(USER_PROFILE_KEY, JSON.stringify(profile));
  } catch {
    // ignore quota errors
  }
}

function syncWizardStep2Ui(): void {
  const prof = loadLocalUserProfile();
  const nameIn = document.getElementById('wiz-user-name') as HTMLInputElement | null;
  const roleSel = document.getElementById('wiz-user-role') as HTMLSelectElement | null;
  const phoneIn = document.getElementById('wiz-user-phone') as HTMLInputElement | null;
  const addrIn = document.getElementById('wiz-user-address') as HTMLInputElement | null;
  if (nameIn && !nameIn.value) {
    nameIn.value = prof.full_name || authStatus?.display_name || '';
  }
  if (roleSel) roleSel.value = currentCase?.party_role || prof.party_role;
  if (phoneIn && !phoneIn.value) phoneIn.value = prof.phone;
  if (addrIn && !addrIn.value) addrIn.value = prof.address;

  const signedInBox = document.getElementById('wiz-auth-signedin');
  const formBox = document.getElementById('wiz-auth-form');
  const tabsBox = document.getElementById('wiz-auth-tabs');
  const emailLbl = document.getElementById('wiz-auth-signedin-email');
  const isAuthed = Boolean(authStatus?.authenticated && authStatus?.email);
  if (signedInBox) signedInBox.style.display = isAuthed ? 'block' : 'none';
  if (formBox) formBox.style.display = isAuthed ? 'none' : 'flex';
  if (tabsBox) tabsBox.style.display = isAuthed ? 'none' : 'inline-flex';
  if (emailLbl && isAuthed) {
    emailLbl.textContent = `✓ Signed in as ${authStatus!.email}`;
  }
  document.getElementById('wiz-tab-register')?.classList.toggle('active', wizAuthIsRegister);
  document.getElementById('wiz-tab-login')?.classList.toggle('active', !wizAuthIsRegister);
  const submitBtn = document.getElementById('wiz-auth-submit');
  if (submitBtn) submitBtn.textContent = wizAuthIsRegister ? 'Create Private Account' : 'Sign In to Account';
}

function renderWizard(): void {
  const maxStep = WIZARD_STEPS[lang].length - 1;
  if (wizardStep > maxStep) wizardStep = maxStep;
  const stepCopy = WIZARD_STEPS[lang][wizardStep];
  const dict = I18N[lang];
  document.getElementById('wiz-step-badge')!.textContent = stepCopy.badge;
  document.getElementById('wiz-step-title')!.textContent = stepCopy.title;
  document.getElementById('wiz-step-desc')!.textContent = stepCopy.desc;
  document.getElementById('wiz-cc')!.textContent = stepCopy.cc;
  document.getElementById('wiz-cc-lang')!.textContent = lang === 'en' ? 'ES' : 'EN';
  (document.getElementById('wiz-step2-controls') as HTMLElement).style.display = wizardStep === 1 ? 'grid' : 'none';
  (document.getElementById('wiz-skip') as HTMLElement).style.visibility = 'visible';
  (document.getElementById('wiz-prev') as HTMLElement).style.visibility = wizardStep === 0 ? 'hidden' : 'visible';
  document.getElementById('wiz-next')!.textContent = wizardStep >= maxStep ? dict.wiz_enter : dict.wiz_next;

  if (wizardStep === 1) {
    syncWizardStep2Ui();
  }

  for (let i = 0; i <= maxStep; i++) {
    const pip = document.getElementById(`pip-${i}`);
    if (pip) pip.className = 'wiz-pip' + (i < wizardStep ? ' done' : i === wizardStep ? ' active' : '');
  }
}

function closeWizard(): void {
  document.getElementById('wizard-backdrop')!.classList.add('hidden');
  document.body.classList.remove('wizard-open');
  rotunda?.resetHeroView();
}

function openWizard(startStep = 0): void {
  wizardStep = Math.max(0, Math.min(startStep, WIZARD_STEPS[lang].length - 1));
  renderWizard();
  document.getElementById('wizard-backdrop')!.classList.remove('hidden');
  document.body.classList.add('wizard-open');
}

async function applyLanguage(nextLang: LanguageCode, persist = true): Promise<void> {
  lang = nextLang;
  hoverCtrl.setLanguage(lang);
  const dict = I18N[lang];
  document.querySelectorAll<HTMLElement>('[data-i18n]').forEach((el) => {
    const k = el.dataset.i18n as keyof typeof dict;
    if (dict[k]) el.textContent = dict[k];
  });
  document.getElementById('lang-en')?.classList.toggle('active', lang === 'en');
  document.getElementById('lang-es')?.classList.toggle('active', lang === 'es');
  const wizLangEl = document.getElementById('wiz-lang') as HTMLSelectElement | null;
  if (wizLangEl) wizLangEl.value = lang;
  renderWizard();
  render2DWorkbench();
  renderWizardBorderGuide();
  rotunda?.setLanguage(lang);
  if (activeRoom) openRoom(activeRoom, activeTab);
  if (persist && currentCase && currentCase.language !== lang) {
    currentCase = await patchCase(currentCase.id, { language: lang });
  }
}

async function applyProceeding(proc: ProceedingType): Promise<void> {
  if (!currentCase) return;
  currentCase = await patchCase(currentCase.id, { proceeding_type: proc });
  refreshAllViews();
  showToast(`Switched Proceeding Track: ${currentCase.proceeding_profile.name}`);
}

function setViewMode(mode: '3d' | '2d'): void {
  viewMode = mode;
  if (mode === '2d') {
    activeRoom = null;
    document.getElementById('drawer')!.classList.remove('open');
  } else {
    void ensureRotunda();
  }
  document.getElementById('mode-3d')?.classList.toggle('active', mode === '3d');
  document.getElementById('mode-2d')?.classList.toggle('active', mode === '2d');
  document.getElementById('workbench2d')!.classList.toggle('open', mode === '2d');
  const bDock = document.getElementById('bottom-dock');
  if (bDock) bDock.style.display = mode === '3d' ? 'flex' : 'none';
}

// Wire Static UI Controls
const langEnBtn = document.getElementById('lang-en');
if (langEnBtn) langEnBtn.onclick = () => void applyLanguage('en');
const langEsBtn = document.getElementById('lang-es');
if (langEsBtn) langEsBtn.onclick = () => void applyLanguage('es');
document.getElementById('wiz-cc-lang')!.onclick = () => void applyLanguage(lang === 'en' ? 'es' : 'en');
const wizLangWire = document.getElementById('wiz-lang') as HTMLSelectElement | null;
if (wizLangWire) {
  wizLangWire.onchange = (e) => void applyLanguage((e.target as HTMLSelectElement).value as LanguageCode);
}
const procSelWire = document.getElementById('proceeding-select') as HTMLSelectElement | null;
if (procSelWire) procSelWire.onchange = (e) =>
  void applyProceeding((e.target as HTMLSelectElement).value as ProceedingType);
const wizProcWire = document.getElementById('wiz-proc') as HTMLSelectElement | null;
if (wizProcWire) {
  wizProcWire.onchange = (e) => void applyProceeding((e.target as HTMLSelectElement).value as ProceedingType);
}

// Wire Step 2 Inline Account Creation / Sign-In
document.getElementById('wiz-tab-register')?.addEventListener('click', () => {
  wizAuthIsRegister = true;
  syncWizardStep2Ui();
});
document.getElementById('wiz-tab-login')?.addEventListener('click', () => {
  wizAuthIsRegister = false;
  syncWizardStep2Ui();
});
document.getElementById('wiz-auth-logout')?.addEventListener('click', () => {
  logoutAccount();
  authStatus = { auth_enforced: Boolean(authStatus?.auth_enforced), authenticated: false, user_id: '', email: '', display_name: '' };
  syncWizardStep2Ui();
  showToast('Signed out of account.');
});
document.getElementById('wiz-auth-submit')?.addEventListener('click', async () => {
  const email = (document.getElementById('wiz-auth-email') as HTMLInputElement)?.value.trim() || '';
  const password = (document.getElementById('wiz-auth-password') as HTMLInputElement)?.value || '';
  const fullName = (document.getElementById('wiz-user-name') as HTMLInputElement)?.value.trim() || '';
  const msgEl = document.getElementById('wiz-auth-msg');
  if (!msgEl) return;
  msgEl.style.display = 'none';
  try {
    if (wizAuthIsRegister) {
      await registerAccount(email, password, fullName);
    } else {
      await loginAccount(email, password);
    }
    authStatus = await fetchAuthStatus();
    currentCase = await fetchDefaultCase();
    refreshAllViews(false);
    const pwEl = document.getElementById('wiz-auth-password') as HTMLInputElement | null;
    if (pwEl) pwEl.value = '';
    syncWizardStep2Ui();
    msgEl.style.display = 'block';
    msgEl.style.background = 'rgba(63,185,80,0.16)';
    msgEl.style.color = '#7ee787';
    msgEl.textContent = wizAuthIsRegister ? 'Private account created and signed in.' : 'Signed in to your private vault.';
  } catch (err) {
    msgEl.style.display = 'block';
    msgEl.style.background = 'rgba(248,81,73,0.16)';
    msgEl.style.color = '#fca5a5';
    msgEl.textContent = err instanceof Error ? err.message : String(err);
  }
});

// Read-Only Quoted Judicial Standards Roadmap snapshot (populated by Desk PC One-Time Intake Interview)
let lastDebriefResult: DebriefParseResponse | null = null;

function roadmapStorageKey(caseId: string): string {
  return `cf_debrief_roadmap_v1_${caseId}`;
}

function saveDebriefRoadmapSnapshot(caseId: string, resp: DebriefParseResponse): void {
  try {
    localStorage.setItem(roadmapStorageKey(caseId), JSON.stringify(resp));
  } catch {
    // ignore storage quota errors
  }
}

function loadDebriefRoadmapSnapshot(caseId: string): DebriefParseResponse | null {
  try {
    const raw = localStorage.getItem(roadmapStorageKey(caseId));
    return raw ? (JSON.parse(raw) as DebriefParseResponse) : null;
  } catch {
    return null;
  }
}

function closeSingleRuleViewer(): void {
  stopEduVoice();
  document.getElementById('rule-viewer-backdrop')?.classList.add('hidden');
}

function openSingleRuleViewer(rule: SingleRuleViewerPayload): void {
  const bd = document.getElementById('rule-viewer-backdrop');
  const kicker = document.getElementById('rv-kicker');
  const title = document.getElementById('rv-title');
  const body = document.getElementById('rv-body');
  if (!bd || !kicker || !title || !body) return;

  kicker.textContent = `${rule.bookName.toUpperCase()} · AMENDED ${rule.amended.toUpperCase()} · SINGLE RULE EXCERPT`;
  title.textContent = `${rule.citation} — ${rule.title}`;
  body.innerHTML = `
    <blockquote class="std-quote" style="margin:0">“${escHtml(rule.verbatimText)}”</blockquote>
    <div style="font-size:11px;color:var(--muted)"><strong>Verified Public Source:</strong> ${escHtml(rule.sourceLocation)} (Local Verified SQLite Pack — no external redirect)</div>
    <div class="std-meta-grid">
      <div style="padding:8px 10px;border-radius:7px;background:rgba(63,185,80,0.08);border:1px solid rgba(63,185,80,0.28)">
        <div style="font-size:10px;font-weight:700;text-transform:uppercase;color:#7ee787;margin-bottom:3px">What Judicial Standards Expect</div>
        <div style="color:#dbe7f4;line-height:1.45">${escHtml(rule.checklist)}</div>
      </div>
      <div style="padding:8px 10px;border-radius:7px;background:rgba(212,168,79,0.08);border:1px solid rgba(212,168,79,0.28)">
        <div style="font-size:10px;font-weight:700;text-transform:uppercase;color:var(--brass-bright);margin-bottom:3px">Procedural Guardrail</div>
        <div style="color:#e9d9b4;line-height:1.45">${escHtml(rule.guardrail)}</div>
        ${rule.officialForm ? `<div class="mono" style="color:#94a3b8;font-size:10.5px;margin-top:4px">Form: ${escHtml(rule.officialForm)}</div>` : ''}
      </div>
    </div>
  `;
  bd.classList.remove('hidden');
  const ruleSpeech = `${rule.citation}, ${rule.title}. ${rule.verbatimText}. What courts expect: ${rule.checklist}. Guardrail: ${rule.guardrail}.`;
  if (currentCase && !courthouseTour.isActive()) {
    speakOnceOnFirstEncounter(currentCase.id, `rule:${rule.citation}`, ruleSpeech, lang);
  }
  const spBtn = document.getElementById('rv-speak');
  const stBtn = document.getElementById('rv-stop');
  if (spBtn) spBtn.onclick = () => speakEduTextNow(ruleSpeech, lang);
  if (stBtn) stBtn.onclick = () => stopEduVoice();
  const cBtn = document.getElementById('rv-close');
  const dBtn = document.getElementById('rv-done');
  if (cBtn) cBtn.onclick = () => closeSingleRuleViewer();
  if (dBtn) dBtn.onclick = () => closeSingleRuleViewer();
  bd.onclick = (e) => {
    if (e.target === bd) closeSingleRuleViewer();
  };
}

function openSubjectEduViewer(rawSubject: string): void {
  const edu = getTexasSubjectEdu(rawSubject);
  const bd = document.getElementById('rule-viewer-backdrop');
  const kicker = document.getElementById('rv-kicker');
  const title = document.getElementById('rv-title');
  const body = document.getElementById('rv-body');
  if (!bd || !kicker || !title || !body) return;

  kicker.textContent = 'TEXAS PLAIN-LANGUAGE SUBJECT GUIDE · STRICTLY EDUCATIONAL (NON-UPL)';
  title.textContent = `📖 ${edu.subjectTitle}`;
  body.innerHTML = `
    <div style="font-size:12.5px;color:#e6edf3;line-height:1.55">${escHtml(edu.plainDefinition)}</div>
    <div style="font-size:11px;color:var(--brass-bright)"><strong>Public Texas Authority:</strong> ${escHtml(edu.authority)}</div>
    <div style="padding:9px 11px;border-radius:8px;background:rgba(88,166,255,0.08);border:1px solid rgba(88,166,255,0.30)">
      <div style="font-size:10.5px;font-weight:700;text-transform:uppercase;color:#7dd3fc;margin-bottom:5px">Published Texas Elements (What Courts Generally Look At)</div>
      <ul style="margin:0;padding-left:18px;display:flex;flex-direction:column;gap:4px;font-size:11.8px;color:#dbe7f4;line-height:1.45">
        ${edu.elements.map((el) => `<li>${escHtml(el)}</li>`).join('')}
      </ul>
    </div>
    <div style="padding:9px 11px;border-radius:8px;background:rgba(63,185,80,0.08);border:1px solid rgba(63,185,80,0.28)">
      <div style="font-size:10.5px;font-weight:700;text-transform:uppercase;color:#7ee787;margin-bottom:5px">Common Neutral Proof Examples</div>
      <ul style="margin:0;padding-left:18px;display:flex;flex-direction:column;gap:3px;font-size:11.5px;color:#d1fae5;line-height:1.4">
        ${edu.typicalProofExamples.map((ex) => `<li>${escHtml(ex)}</li>`).join('')}
      </ul>
    </div>
    <div style="padding:8px 10px;border-radius:7px;background:rgba(212,168,79,0.08);border:1px solid rgba(212,168,79,0.28);font-size:11.2px;color:#e9d9b4;line-height:1.45">
      <strong>Procedural Note (Non-UPL):</strong> ${escHtml(edu.watchOut)}
    </div>
  `;
  bd.classList.remove('hidden');
  const subjSpeech = `${edu.subjectTitle}. ${edu.plainDefinition} Key Texas elements include: ${edu.elements.slice(0, 3).join(' ')} ${edu.watchOut}`;
  if (currentCase && !courthouseTour.isActive()) {
    speakOnceOnFirstEncounter(currentCase.id, `subject:${edu.key}`, subjSpeech, lang);
  }
  const spBtn = document.getElementById('rv-speak');
  const stBtn = document.getElementById('rv-stop');
  if (spBtn) spBtn.onclick = () => speakEduTextNow(subjSpeech, lang);
  if (stBtn) stBtn.onclick = () => stopEduVoice();
  const cBtn = document.getElementById('rv-close');
  const dBtn = document.getElementById('rv-done');
  if (cBtn) cBtn.onclick = () => closeSingleRuleViewer();
  if (dBtn) dBtn.onclick = () => closeSingleRuleViewer();
  bd.onclick = (e) => {
    if (e.target === bd) closeSingleRuleViewer();
  };
}

document.addEventListener('click', (e) => {
  const subjBtn = (e.target as HTMLElement | null)?.closest<HTMLElement>('[data-open-subject-edu]');
  if (subjBtn) {
    e.preventDefault();
    e.stopPropagation();
    const subject = subjBtn.dataset.openSubjectEdu || '';
    if (subject) openSubjectEduViewer(subject);
    return;
  }
  const target = (e.target as HTMLElement | null)?.closest<HTMLElement>('[data-open-rule-viewer]');
  if (!target) return;
  e.preventDefault();
  e.stopPropagation();
  const token = target.dataset.openRuleViewer || '';
  const payload = getSingleRulePayload(token);
  if (payload) openSingleRuleViewer(payload);
});

function closeCaseRoadmap(): void {
  const bd = document.getElementById('roadmap-backdrop');
  if (bd) {
    bd.classList.add('hidden');
    bd.style.display = '';
  }
}

function wireRoadmapControls(): void {
  const bd = document.getElementById('roadmap-backdrop');
  const closeBtn = document.getElementById('roadmap-close');
  const enterBtn = document.getElementById('roadmap-enter-hall');
  const vaultBtn = document.getElementById('roadmap-go-vault');
  const libBtn = document.getElementById('roadmap-go-library');
  const editBtn = document.getElementById('roadmap-edit-debrief');
  if (closeBtn) closeBtn.onclick = () => closeCaseRoadmap();
  if (enterBtn) enterBtn.onclick = () => closeCaseRoadmap();
  if (vaultBtn) {
    vaultBtn.onclick = () => {
      closeCaseRoadmap();
      openRoom('podium_vault', 'tool');
    };
  }
  if (libBtn) {
    libBtn.onclick = () => {
      closeCaseRoadmap();
      openRoom('library', 'tool');
    };
  }
  if (editBtn) {
    editBtn.onclick = () => {
      closeCaseRoadmap();
      openDeskPcIntakeModal();
    };
  }
  if (bd) {
    bd.onclick = (e) => {
      if (e.target === bd) closeCaseRoadmap();
    };
  }
}

function openCaseRoadmap(explicitResp?: DebriefParseResponse | null): void {
  if (!currentCase) return;
  const resp = explicitResp || lastDebriefResult || loadDebriefRoadmapSnapshot(currentCase.id);
  const bd = document.getElementById('roadmap-backdrop');
  const bodyEl = document.getElementById('roadmap-body');
  const titleEl = document.getElementById('roadmap-title');
  if (!bd || !bodyEl || !titleEl) return;

  if (!resp || !resp.data) {
    titleEl.textContent = 'Start With Your Desk PC Intake Interview';
    bodyEl.innerHTML = `
      <div class="callout">
        <strong>No Intake Interview Saved Yet:</strong> Share your facts in plain English on your <strong>User Recess Office Desk PC</strong> so CourtForge can extract your Texas dates, claims, witnesses, and quote the publicly verified <code>.gov</code> judicial standards for your case.
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap">
        <button class="btn-brass" id="rm-launch-step3">🎙️ Open Desk PC Intake Interview →</button>
      </div>
    `;
    bd.classList.remove('hidden');
    document.getElementById('rm-launch-step3')?.addEventListener('click', () => {
      closeCaseRoadmap();
      openDeskPcIntakeModal();
    });
    return;
  }

  const d = resp.data;
  const ov = resp.roadmap_overview;
  const stds = resp.judicial_standards_map || [];
  const prof = loadLocalUserProfile();
  const effectiveRole = d.user_role || prof.party_role || currentCase.party_role || 'defendant';
  const roleAction = effectiveRole === 'plaintiff' ? 'Pursuing a Claim' : 'Defending / Responding to a Claim';

  titleEl.textContent = `${d.case_arena_label || 'Case Orientation'} — ${roleAction}`;

  const factsBadges: string[] = [];
  if (d.state_or_jurisdiction) factsBadges.push(`State: ${d.state_or_jurisdiction}${d.county_or_city ? ` (${d.county_or_city})` : ''}`);
  if (d.other_party_name) factsBadges.push(`Other Party: ${d.other_party_name}`);
  if (d.court_name) factsBadges.push(`Court: ${d.court_name}`);
  if (d.case_number) factsBadges.push(`Case #: ${d.case_number}`);
  if (d.date_served_iso) factsBadges.push(`Date Served: ${d.date_served_iso}`);

  const packBannerCls = ov?.pack_is_state_specific ? 'ok' : 'req';
  const stdCardsHtml = stds
    .map(
      (s) => `
      <div class="std-card">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px;flex-wrap:wrap">
          <div>
            <span class="tag info" style="margin-right:6px">STANDARD ${s.step_number}</span>
            <strong style="font-size:14px;color:#fff">${escHtml(s.title)}</strong>
          </div>
          <span class="tag ok">✓ Verbatim .gov Quote</span>
        </div>
        <div class="mono" style="color:var(--brass-bright);margin-top:4px;font-size:11.5px">${escHtml(s.citation)}</div>
        <blockquote class="std-quote">“${escHtml(s.verbatim_quote)}”</blockquote>
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;font-size:11px;color:var(--muted)">
          <span><strong>Public Source:</strong> ${escHtml(s.source_location)}</span>
          <span class="tag info" style="font-size:10px">Single Rule Excerpt · Stay In-App</span>
        </div>
        <div class="std-meta-grid">
          <div style="padding:8px 10px;border-radius:7px;background:rgba(63,185,80,0.08);border:1px solid rgba(63,185,80,0.28)">
            <div style="font-size:10px;font-weight:700;text-transform:uppercase;color:#7ee787;margin-bottom:3px">What Judicial Standards Publicly Expect</div>
            <div style="color:#dbe7f4;line-height:1.45">${escHtml(s.required_elements_checklist)}</div>
          </div>
          <div style="padding:8px 10px;border-radius:7px;background:rgba(212,168,79,0.08);border:1px solid rgba(212,168,79,0.28)">
            <div style="font-size:10px;font-weight:700;text-transform:uppercase;color:var(--brass-bright);margin-bottom:3px">Procedural Guardrail &amp; Official Form</div>
            <div style="color:#e9d9b4;line-height:1.45">${escHtml(s.guardrail_note)}</div>
            <div class="mono" style="color:#94a3b8;font-size:10.5px;margin-top:4px">Form: ${escHtml(s.official_form)}</div>
          </div>
        </div>
      </div>
    `,
    )
    .join('');

  bodyEl.innerHTML = `
    <div class="callout" style="margin:0;border-left-color:#7ee787;background:rgba(63,185,80,0.08);color:#dff7ea">
      <strong>🛡 ${escHtml(ov?.provenance_stamp || 'Read-Only Clerical Assessment · 100% Verbatim Public .gov Quotes · Non-UPL')}</strong><br>
      <span style="font-size:12px;color:#c7d2df">${escHtml(resp.non_upl_notice || 'CourtForge organizes ONLY facts from your own words and quotes public .gov rules verbatim — never legal advice.')}</span>
    </div>

    <div class="card" style="margin:0;border-color:rgba(88,166,255,0.45)">
      <h4>
        <span>1. Read-Only Clerical Assessment (From Your Perspective)</span>
        <span class="tag ${packBannerCls}">${escHtml(ov?.pack_label || d.detected_rule_pack_label)}</span>
      </h4>
      <p style="color:#eef5ff;font-size:13px;line-height:1.5;margin-bottom:8px">${escHtml(d.plain_summary)}</p>
      <div style="font-size:11.5px;color:#93c5fd;margin-bottom:8px">${escHtml(ov?.state_coverage_note || '')}</div>
      ${
        factsBadges.length
          ? `<div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px">${factsBadges
              .map((b) => `<span class="tag info" style="text-transform:none;font-size:11px">${escHtml(b)}</span>`)
              .join('')}</div>`
          : ''
      }
      <div class="mono" style="font-size:10.5px;color:#7ee787">
        Engine: ${escHtml(resp.provider === 'google_gemini' ? `Gemini (${resp.model})` : 'Local Clerical Parser')} ·
        PII Masked Pre-Send: ${resp.pii_masked_before_send} ·
        Facts Grounded to Your Words: ${d.filter_stats.accepted_items} ·
        UPL Blocked: ${d.filter_stats.blocked_upl} ·
        Vault Files Sealed: ${currentCase.evidence_items.length}
      </div>
      ${
        d.missing_basic_questions.length
          ? `<div style="margin-top:8px;padding:8px 10px;border-radius:7px;background:rgba(88,166,255,0.08);border:1px solid rgba(88,166,255,0.28);font-size:11.5px;color:#cfe4ff">
              <strong>Factual Gaps to Clarify or Back With Documents in Your Vault:</strong>
              ${d.missing_basic_questions.map((q) => `<div style="margin-top:2px">• ${escHtml(q)}</div>`).join('')}
            </div>`
          : ''
      }
    </div>

    <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-top:2px">
      <div class="drawer-kicker" style="margin:0">2. VERBATIM QUOTED JUDICIAL STANDARDS (${stds.length} PUBLIC .GOV RULES MATCHED)</div>
      <span style="font-size:11px;color:var(--muted)">Quoted word-for-word from read-only .gov SQLite rule packs</span>
    </div>
    ${stdCardsHtml || '<div class="card"><p>No judicial standard rows matched yet.</p></div>'}
  `;

  bd.classList.remove('hidden');
  wireRoadmapControls();
}

wireRoadmapControls();

document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    const rv = document.getElementById('rule-viewer-backdrop');
    if (rv && !rv.classList.contains('hidden')) {
      closeSingleRuleViewer();
      return;
    }
    const bd = document.getElementById('roadmap-backdrop');
    if (bd && !bd.classList.contains('hidden')) {
      closeCaseRoadmap();
    }
  }
});

const mode3dBtn = document.getElementById('mode-3d');
if (mode3dBtn) mode3dBtn.onclick = () => setViewMode('3d');
const mode2dBtn = document.getElementById('mode-2d');
if (mode2dBtn) mode2dBtn.onclick = () => setViewMode('2d');
const openWizBtn = document.getElementById('btn-open-wizard');
if (openWizBtn) openWizBtn.onclick = () => openWizard(0);
const readinessBtn = document.getElementById('btn-readiness');
if (readinessBtn) readinessBtn.onclick = () => openRoom('binder', 'tool');
document.getElementById('d-close')!.onclick = closeDrawer;
document.getElementById('tab-tool')!.onclick = () => activeRoom && openRoom(activeRoom, 'tool');
document.getElementById('tab-edu')!.onclick = () => activeRoom && openRoom(activeRoom, 'edu');
document.getElementById('wb-upload-btn')!.onclick = () => (document.getElementById('hidden-file') as HTMLInputElement).click();
document.getElementById('wb-export-btn')!.onclick = async () => {
  if (!currentCase) return;
  showToast('Compiling Auto-Numbered Trial Binder PDF...');
  const { filename, linkCount } = await downloadClickableBinderPdf(currentCase.id);
  currentCase = await fetchDefaultCase();
  refreshAllViews(false);
  showToast(`Downloaded ${filename} (${linkCount} clickable links · manifest sealed)`);
};

document.getElementById('desk-edu-close')?.addEventListener('click', closeDeskEduDrawer);
document.getElementById('orig-viewer-close')?.addEventListener('click', closeOriginalEvidenceModal);
document.getElementById('orig-viewer-backdrop')?.addEventListener('click', (e) => {
  if (e.target === e.currentTarget) closeOriginalEvidenceModal();
});
document.getElementById('mgraph-close')?.addEventListener('click', closeMatrixBinderGraphModal);
document.getElementById('matrix-graph-backdrop')?.addEventListener('click', (e) => {
  if (e.target === e.currentTarget) closeMatrixBinderGraphModal();
});
document.getElementById('lvt-close')?.addEventListener('click', closeLibraryVideoTheater);
document.getElementById('lvt-mode-edu')?.addEventListener('click', () => {
  libraryScreenTab = 'edu';
  renderLibraryProjectionScreenContent();
});
document.getElementById('lvt-mode-rules')?.addEventListener('click', () => {
  libraryScreenTab = 'rules';
  renderLibraryProjectionScreenContent();
});
document.getElementById('lvt-mode-todos')?.addEventListener('click', () => {
  libraryScreenTab = 'todos';
  renderLibraryProjectionScreenContent();
});
document.getElementById('lib-theater-backdrop')?.addEventListener('click', (e) => {
  if (e.target === e.currentTarget) closeLibraryVideoTheater();
});
document.getElementById('law-nb-close')?.addEventListener('click', closeLawNotebooksModal);
document.getElementById('law-notebooks-backdrop')?.addEventListener('click', (e) => {
  if (e.target === e.currentTarget) closeLawNotebooksModal();
});
document.getElementById('law-exit-rotunda')?.addEventListener('click', () => {
  exitInteriorToLobby();
});
document.getElementById('tcal-close')?.addEventListener('click', closeTimelineCalendarModal);
document.getElementById('tcal-mode-calendar')?.addEventListener('click', () => {
  timelineCalViewMode = 'calendar';
  renderAndWireTimelineCalendar();
});
document.getElementById('tcal-mode-graph')?.addEventListener('click', () => {
  timelineCalViewMode = 'graph';
  renderAndWireTimelineCalendar();
});
document.getElementById('tcal-mode-checklist')?.addEventListener('click', () => {
  timelineCalViewMode = 'checklist';
  renderAndWireTimelineCalendar();
});
document.getElementById('timeline-cal-backdrop')?.addEventListener('click', (e) => {
  if (e.target === e.currentTarget) closeTimelineCalendarModal();
});
document.getElementById('tour-btn-next')?.addEventListener('click', () => courthouseTour.next());
document.getElementById('tour-btn-replay')?.addEventListener('click', () => courthouseTour.replayCurrent());
document.getElementById('tour-btn-mute')?.addEventListener('click', () => {
  courthouseTour.toggleMute();
});
document.getElementById('tour-btn-skip')?.addEventListener('click', () => courthouseTour.skip());

document.getElementById('pc-intake-close')?.addEventListener('click', closeDeskPcIntakeModal);
document.getElementById('pc-intake-backdrop')?.addEventListener('click', (e) => {
  if (e.target === e.currentTarget) closeDeskPcIntakeModal();
});
document.getElementById('pc-intake-mic')?.addEventListener('click', () => {
  const micBtn = document.getElementById('pc-intake-mic');
  const statusEl = document.getElementById('pc-intake-mic-status');
  const ta = document.getElementById('pc-intake-text') as HTMLTextAreaElement | null;
  if (pcDictation.isListening()) {
    pcDictation.stop();
    if (micBtn) micBtn.textContent = '🎙️ Tap to Speak';
    if (statusEl) statusEl.textContent = 'Dictation paused — review or edit your text below.';
    return;
  }
  let baseText = ta?.value.trim() ? `${ta.value.trim()} ` : '';
  pcDictation.start(
    (finalChunk, interim) => {
      if (finalChunk) baseText += finalChunk;
      if (ta) ta.value = `${baseText}${interim}`.trim();
    },
    (listening, errMsg) => {
      if (micBtn) micBtn.textContent = listening ? '⏹ Stop Dictation' : '🎙️ Tap to Speak';
      if (statusEl) {
        statusEl.textContent = errMsg || (listening ? 'Listening... speak naturally in plain English.' : 'Dictation complete.');
      }
    },
  );
});
document.getElementById('pc-intake-skip')?.addEventListener('click', () => {
  if (currentCase) {
    markDeskPcIntakeCompleted(currentCase.id);
    rotunda?.refreshRecessPcScreen(currentCase);
    syncInteriorHud();
  }
  closeDeskPcIntakeModal();
  showToast('Desk PC is now in permanent Drag-and-Drop Hub mode.');
});
document.getElementById('pc-intake-run')?.addEventListener('click', async () => {
  if (!currentCase) return;
  pcDictation.stop();
  const ta = document.getElementById('pc-intake-text') as HTMLTextAreaElement | null;
  const runBtn = document.getElementById('pc-intake-run') as HTMLButtonElement | null;
  const finishBtn = document.getElementById('pc-intake-finish');
  const resBox = document.getElementById('pc-intake-result');
  const raw = ta?.value.trim() || '';
  if (raw.length < 15) {
    showToast('Share a sentence or two about what happened (who, when, amount, Texas county).');
    ta?.focus();
    return;
  }
  if (runBtn) {
    runBtn.disabled = true;
    runBtn.textContent = 'Analyzing facts (TRCP 21c masked)...';
  }
  try {
    const parsed = await parseIntakeDebrief(currentCase.id, {
      debrief_text: raw,
      user_role_hint: currentCase.party_role,
    });
    lastDebriefResult = parsed;
    saveDebriefRoadmapSnapshot(currentCase.id, parsed);

    if (resBox) {
      const gateState = createGateAState(parsed, currentCase);
      const renderGateA = () => {
        if (!resBox || !currentCase) return;
        resBox.innerHTML = renderGateAConfirmationHtml(gateState);
        resBox.classList.remove('hidden');
        wireGateAConfirmationHandlers(resBox, gateState, pcDictation, {
          rerender: renderGateA,
          toast: (m) => showToast(m),
          onCommit: async (payload) => {
            if (!currentCase) return;
            currentCase = await applyIntakeDebrief(currentCase.id, payload);
            if ((payload.evidence_mentions || []).length > 0) {
              const existingRaw = loadSavedEvidenceIntakeRaw(currentCase.id);
              const mergedText = Array.from(
                new Set([
                  ...existingRaw.split(/\r?\n/).map((s) => s.trim()).filter(Boolean),
                  ...(payload.evidence_mentions || []).map((s) => s.trim()).filter(Boolean),
                ]),
              ).join('\n');
              saveEvidenceIntakeRaw(currentCase.id, mergedText);
            }
            const prepItems = extractInterviewPrepItems(parsed.data, raw, currentCase.party_role);
            saveInterviewPrepItems(currentCase.id, prepItems);
            markDeskPcIntakeCompleted(currentCase.id);
            refreshAllViews(false);
            rotunda?.refreshRecessPcScreen(currentCase);
            syncInteriorHud();

            const cue = computeSuggestedStartRoom(currentCase);
            const declCount = (currentCase.declared_evidence || []).length;
            resBox.innerHTML = `
              <div style="font-size:10px;font-weight:700;letter-spacing:0.8px;text-transform:uppercase;color:#7ee787">
                ✓ GATE A CONFIRMED · CASE RECORD SAVED (${declCount} DECLARED EVIDENCE ITEM(S) ON SERVER) · PC IS NOW YOUR DROP HUB
              </div>
              <div style="margin-top:5px;font-size:14px;font-weight:700;color:#fff">
                Next Step: ${escHtml(cue.roomName)} — ${escHtml(cue.headline)}
              </div>
              <div style="margin-top:4px;font-size:12px;color:#cbd5e1;line-height:1.45">${escHtml(cue.reason)}</div>
              <div style="margin-top:8px;display:flex;gap:8px;flex-wrap:wrap">
                <button type="button" class="btn-brass" id="pc-intake-jump-start" style="padding:6px 13px;font-size:12px;font-weight:800">
                  Walk Straight to ${escHtml(cue.roomName)} →
                </button>
              </div>`;
            resBox.querySelector<HTMLElement>('#pc-intake-jump-start')?.addEventListener('click', () => {
              closeDeskPcIntakeModal();
              void jumpToStandardsRoom(cue.roomTarget);
            });
            runBtn?.classList.add('hidden');
            finishBtn?.classList.remove('hidden');
            showToast('Gate A confirmed — case record saved. Drop your evidence PDFs onto the Desk PC to auto-seal.');
          },
        });
      };
      renderGateA();
      showToast('Review your extracted facts across Gate A (5 quick cards) before saving to your case.');
    }
  } catch (err) {
    showToast(`Could not analyze intake: ${err instanceof Error ? err.message : String(err)}`);
  } finally {
    if (runBtn) {
      runBtn.disabled = false;
      runBtn.textContent = '⚡ Analyze Story & Find Starting Room';
    }
  }
});
document.getElementById('pc-intake-finish')?.addEventListener('click', () => {
  closeDeskPcIntakeModal();
  timelineCalViewMode = 'checklist';
  openTimelineCalendarModal();
});

document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    closeDeskPcIntakeModal();
    closeOriginalEvidenceModal();
    closeMatrixBinderGraphModal();
    closeTimelineCalendarModal();
    closeLibraryVideoTheater();
    closeLawNotebooksModal();
  }
});
document.getElementById('ihud-replay-tour')?.addEventListener('click', () => {
  if (!currentCase) return;
  const role: 'plaintiff' | 'defendant' = currentCase.party_role === 'defendant' ? 'defendant' : 'plaintiff';
  courthouseTour.start(currentCase.id, role);
});
document.getElementById('ihud-pc-intake')?.addEventListener('click', () => {
  openDeskPcIntakeModal();
});
document.getElementById('ihud-open-binder')?.addEventListener('click', () => openMatrixBinderGraphModal());
document.getElementById('ihud-open-calendar')?.addEventListener('click', openTimelineCalendarModal);
document.getElementById('ihud-open-full')?.addEventListener('click', () => {
  closeDeskEduDrawer();
  const active = rotunda?.getActiveScene();
  if (active === 'recess_office') {
    openRoom('podium_vault', 'tool', false);
  } else if (active === 'courtroom') {
    openRoom('courtroom', 'tool', false);
  } else {
    openRoom('clerk', 'tool', false);
  }
});
document.getElementById('ihud-exit-lobby')?.addEventListener('click', exitInteriorToLobby);

document.querySelectorAll<HTMLElement>('.room-btn').forEach((btn) => {
  btn.onclick = () => {
    const targetRoom = btn.dataset.room as RoomId;
    if (targetRoom === 'clerk' && viewMode === '3d') {
      void enterClerkOfficeScene();
      return;
    }
    if (targetRoom === 'judge' && viewMode === '3d') {
      void enterRecessOfficeScene();
      return;
    }
    if (targetRoom === 'library' && viewMode === '3d') {
      void enterLawLibraryScene();
      return;
    }
    if (targetRoom === 'courtroom' && viewMode === '3d') {
      void enterCourtroomScene();
      return;
    }
    if (rotunda && rotunda.getActiveScene() !== 'lobby') {
      rotunda.exitToLobby();
      syncInteriorHud();
    }
    openRoom(targetRoom, 'tool');
  };
});

document.getElementById('wiz-skip')!.onclick = async () => {
  if (currentCase && !currentCase.intake_completed) {
    currentCase = await patchCase(currentCase.id, { intake_completed: true });
    refreshAllViews(false);
  }
  closeWizard();
};
document.getElementById('wiz-prev')!.onclick = () => {
  if (wizardStep > 0) {
    wizardStep--;
    renderWizard();
  }
};
document.getElementById('wiz-next')!.onclick = async () => {
  if (wizardStep === 0) {
    wizardStep = 1;
    renderWizard();
    return;
  }
  // Step 2 (Final): Persist User Contact Info + Party Role cleanly into local profile & Case Caption, then enter courthouse
  const fullName = (document.getElementById('wiz-user-name') as HTMLInputElement)?.value.trim() || '';
  const roleVal = ((document.getElementById('wiz-user-role') as HTMLSelectElement)?.value || 'defendant') as 'plaintiff' | 'defendant';
  const phone = (document.getElementById('wiz-user-phone') as HTMLInputElement)?.value.trim() || '';
  const address = (document.getElementById('wiz-user-address') as HTMLInputElement)?.value.trim() || '';
  saveLocalUserProfile({ full_name: fullName, party_role: roleVal, phone, address });
  if (currentCase) {
    const patch: Record<string, unknown> = {
      party_role: roleVal,
      intake_completed: true,
      filer_address: address,
      filer_phone: phone,
      filer_email: authStatus?.email || '',
    };
    if (fullName) {
      if (roleVal === 'plaintiff' && (currentCase.plaintiff_name || '').includes('[MISSING:')) {
        patch.plaintiff_name = fullName;
      } else if (roleVal === 'defendant' && (currentCase.defendant_name || '').includes('[MISSING:')) {
        patch.defendant_name = fullName;
      }
    }
    try {
      currentCase = await patchCase(currentCase.id, patch);
      refreshAllViews(false);
    } catch (err) {
      console.warn('Step 2 profile patch deferred:', err);
    }
  }
  closeWizard();
  if (viewMode === '3d' && currentCase && !isCourthouseTourCompleted(currentCase.id, currentCase)) {
    await enterCourtroomScene();
  }
};

// Lone-Ranger Drag & Drop Hub: ONLY active inside the 3D User Recess Office PC!
const dropOverlay = document.getElementById('drop-overlay')!;
let dragCounter = 0;
const hasDraggedFiles = (e: DragEvent): boolean => {
  const types = e.dataTransfer?.types;
  if (!types) return true;
  return Array.from(types).includes('Files');
};
const isRecessPcDropActive = (): boolean =>
  rotunda?.getActiveScene() === 'recess_office' &&
  !document.getElementById('drawer')?.classList.contains('open') &&
  Boolean(document.getElementById('timeline-cal-backdrop')?.classList.contains('hidden')) &&
  Boolean(document.getElementById('matrix-graph-backdrop')?.classList.contains('hidden'));

document.addEventListener('dragenter', (e) => {
  if (!hasDraggedFiles(e)) return;
  e.preventDefault();
  dragCounter++;
  if (isRecessPcDropActive()) {
    rotunda?.setRecessPcDragHover(true);
  }
});
document.addEventListener('dragover', (e) => {
  if (!hasDraggedFiles(e)) return;
  e.preventDefault();
  if (isRecessPcDropActive()) {
    if (e.dataTransfer) e.dataTransfer.dropEffect = 'copy';
    rotunda?.setRecessPcDragHover(true);
  } else if (e.dataTransfer) {
    e.dataTransfer.dropEffect = 'none';
  }
});
document.addEventListener('dragleave', (e) => {
  if (!hasDraggedFiles(e)) return;
  dragCounter--;
  if (dragCounter <= 0) {
    dragCounter = 0;
    dropOverlay.classList.remove('show');
    rotunda?.setRecessPcDragHover(false);
  }
});
document.addEventListener('drop', (e) => {
  e.preventDefault();
  dragCounter = 0;
  dropOverlay.classList.remove('show');
  rotunda?.setRecessPcDragHover(false);
  if (!e.dataTransfer?.files?.length) return;
  if (isRecessPcDropActive()) {
    void handleFileUploads(e.dataTransfer.files);
  } else {
    showToast('Enter the User Recess Office to drag & drop files onto your PC.');
  }
});
(document.getElementById('hidden-file') as HTMLInputElement).addEventListener('change', (e) => {
  const input = e.target as HTMLInputElement;
  if (input.files?.length) {
    void handleFileUploads(input.files);
  }
  input.value = '';
});

// Account Auth Modal (Private Per-User Vault Isolation)
let authStatus: AuthStatus | null = null;
let authRegisterMode = false;

function syncAuthButton(): void {
  const btn = document.getElementById('btn-account');
  if (!btn || !authStatus) return;
  if (authStatus.authenticated) {
    const label = authStatus.display_name || authStatus.email || 'Signed In';
    btn.textContent = `👤 ${label.slice(0, 18)}`;
    btn.title = `Signed in as ${authStatus.email || authStatus.user_id} — click to manage account or sign out`;
  } else {
    btn.textContent = authStatus.auth_enforced ? '🔒 Sign In' : '👤 Sign In';
    btn.title = authStatus.auth_enforced
      ? 'Sign in required to access your private case vault'
      : 'Local workspace active — sign in or register for isolated per-user vaults';
  }
}

function openAuthModal(forceRegister = false): void {
  authRegisterMode = forceRegister;
  const bd = document.getElementById('auth-backdrop')!;
  const title = document.getElementById('auth-modal-title')!;
  const displayIn = document.getElementById('auth-display') as HTMLInputElement;
  const submitBtn = document.getElementById('auth-submit')!;
  const toggleBtn = document.getElementById('auth-toggle-mode')!;
  const logoutBtn = document.getElementById('auth-logout')!;
  const closeBtn = document.getElementById('auth-close')!;
  const errBox = document.getElementById('auth-err')!;

  errBox.style.display = 'none';
  errBox.textContent = '';
  const mustAuth = Boolean(authStatus?.auth_enforced && !authStatus?.authenticated);
  closeBtn.style.display = mustAuth ? 'none' : 'inline-flex';
  logoutBtn.style.display = authStatus?.authenticated ? 'inline-flex' : 'none';
  title.textContent = authRegisterMode ? '🔒 Create Private Vault Account' : '🔒 Private Vault Sign In';
  displayIn.style.display = authRegisterMode ? 'block' : 'none';
  submitBtn.textContent = authRegisterMode ? 'Create Account' : 'Sign In';
  toggleBtn.textContent = authRegisterMode ? 'Already have an account? Sign In' : 'Need an account? Register';
  bd.classList.remove('hidden');
}

function closeAuthModal(): void {
  if (authStatus?.auth_enforced && !authStatus?.authenticated) return;
  document.getElementById('auth-backdrop')!.classList.add('hidden');
}

function clearAuthenticatedWorkspaceUi(): void {
  stopGuideSpeech();
  closeDrawer();
  closeWizard();
  closeIntakeModal(true);
  currentCase = null;
  document.getElementById('d-body')!.innerHTML = '';
  document.getElementById('d-title')!.textContent = '';
  document.getElementById('d-kicker')!.textContent = '';
  document.getElementById('wb-title')!.textContent = 'Pro Se Case Command Center';
  sessionLocalFiles.clear();
  document.getElementById('wb-ppf')!.innerHTML = '';
  const wbMx = document.getElementById('wb-matrix');
  if (wbMx) wbMx.innerHTML = '';
  document.getElementById('wb-rooms')!.innerHTML = '';
  const guideEl = document.getElementById('edu-border-guide');
  if (guideEl) guideEl.innerHTML = '';
  const subClr = document.getElementById('case-subtitle');
  if (subClr) subClr.textContent = 'Sign in to open your private CourtForge vault';
  const rValClr = document.getElementById('ready-val');
  if (rValClr) rValClr.textContent = '--/90';
  const fill = document.getElementById('ready-fill') as HTMLElement | null;
  if (fill) fill.style.width = '0%';
  ['clerk-dot', 'disc-dot', 'dl-dot', 'appeals-dot'].forEach((id) => {
    const dot = document.getElementById(id);
    if (dot) dot.className = 'dot gated';
  });
}

document.getElementById('btn-account')?.addEventListener('click', () => openAuthModal(false));
document.getElementById('auth-close')?.addEventListener('click', closeAuthModal);
document.getElementById('auth-toggle-mode')?.addEventListener('click', () => openAuthModal(!authRegisterMode));
document.getElementById('auth-logout')?.addEventListener('click', () => {
  logoutAccount();
  clearAuthenticatedWorkspaceUi();
  closeAuthModal();
  showToast('Signed out of private account.');
  void boot();
});
document.getElementById('auth-submit')?.addEventListener('click', async () => {
  const email = (document.getElementById('auth-email') as HTMLInputElement).value.trim();
  const password = (document.getElementById('auth-password') as HTMLInputElement).value;
  const display = (document.getElementById('auth-display') as HTMLInputElement).value.trim();
  const errBox = document.getElementById('auth-err')!;
  errBox.style.display = 'none';
  try {
    if (authRegisterMode) {
      await registerAccount(email, password, display);
      showToast('Private account created — isolated vault ready.');
    } else {
      await loginAccount(email, password);
      showToast('Signed in to your private vault.');
    }
    (document.getElementById('auth-password') as HTMLInputElement).value = '';
    document.getElementById('auth-backdrop')!.classList.add('hidden');
    await boot();
  } catch (err) {
    errBox.textContent = (err as Error).message;
    errBox.style.display = 'block';
  }
});

// Boot from live FastAPI backend
async function boot(): Promise<void> {
  authStatus = await fetchAuthStatus();
  syncAuthButton();
  if (authStatus.auth_enforced && !authStatus.authenticated) {
    clearAuthenticatedWorkspaceUi();
    openAuthModal(false);
    return;
  }

  currentCase = await fetchDefaultCase();
  await applyLanguage(currentCase.language, false);
  syncTopAndDots();
  render2DWorkbench();
  renderWizardBorderGuide();
  autoQueuePendingVaultMedia(currentCase);
  if (viewMode === '3d') {
    void ensureRotunda();
  }
  if (currentCase.intake_completed) {
    closeWizard();
  } else if (viewMode === '3d' && !isCourthouseTourCompleted(currentCase.id, currentCase)) {
    closeWizard();
    await enterCourtroomScene();
  } else {
    openWizard();
  }
}

void boot();

// Dev-only QA Review Highlighter & Walkthrough Checklist (hidden from end users; enable via ?dev=1 or Ctrl+Shift+D)
(() => {
  const params = new URLSearchParams(window.location.search);
  const devParam = params.get('dev');
  if (devParam === '1') {
    try { window.localStorage.setItem('cf_dev_review_mode', '1'); } catch { /* ignore */ }
  } else if (devParam === '0') {
    try { window.localStorage.removeItem('cf_dev_review_mode'); } catch { /* ignore */ }
  }
  const devOn = devParam === '1' || (() => {
    try { return window.localStorage.getItem('cf_dev_review_mode') === '1'; } catch { return false; }
  })();
  if (devOn) initReviewHighlighter();

  window.addEventListener('keydown', (e) => {
    if (e.ctrlKey && e.shiftKey && e.key.toLowerCase() === 'd') {
      e.preventDefault();
      let next = true;
      try {
        next = window.localStorage.getItem('cf_dev_review_mode') !== '1';
        if (next) window.localStorage.setItem('cf_dev_review_mode', '1');
        else window.localStorage.removeItem('cf_dev_review_mode');
      } catch { /* ignore */ }
      window.location.reload();
    }
  });
})();
