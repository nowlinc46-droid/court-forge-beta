/** CourtForge Online (Pro Se Edition v1) Frontend Entrypoint. */
import './styles.css';
import {
  addClaimElement,
  addCustomDeadline,
  addLedgerEntry,
  addObjectionLog,
  addServiceProof,
  addTimelineEvent,
  addWitness,
  decideConflictProposal,
  decideDiscoveryProposal,
  deleteClaimElement,
  deleteCustomDeadline,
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
  fetchRedactedAiBrief,
  intakeAndAutoReadFile,
  logFilingReceipt,
  loginAccount,
  logoutAccount,
  markDiscoveryServed,
  patchCase,
  patchJurorSeat,
  registerAccount,
  resetBlankWorkspace,
  scanExhibitFacts,
  sealLargeMediaReceipt,
  searchCourtListener,
  submitByobRelease,
  toggleCustomDeadline,
  toggleDiscoveryReceived,
  updateClaimElement,
  updateEvidenceMetadata,
  updateObjectionLog,
  updateServiceProof,
  updateWitness,
  type AuthStatus,
  type ByobBotChoice,
  type CaseDetail,
  type DraftTemplateId,
  type IntakeAutoReadResponse,
  type JurisdictionId,
  type LanguageCode,
  type ProceedingType,
  type RoomId,
} from './api/client';
import { I18N, ROOM_META, WIZARD_STEPS } from './i18n/translations';
import type { RotundaScene } from './scene/rotundaScene';
import { renderRoomHtml } from './ui/roomDrawer';
import {
  COURTHOUSE_WIZARD_ORDER,
  buildSpokenBriefingText,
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
let wizardStep = 0;
let toastTimer: number | undefined;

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

async function ensureRotunda(): Promise<RotundaScene> {
  if (rotunda) return rotunda;
  if (!rotundaLoadPromise) {
    rotundaLoadPromise = import('./scene/rotundaScene').then(({ RotundaScene: SceneCtor }) => {
      const instance = new SceneCtor(sceneContainer, (roomId) => openRoom(roomId, 'tool'));
      instance.setWizardFrameCallback(drawWizardCanvasFrame);
      rotunda = instance;
      if (currentCase) instance.syncCaseVisuals(currentCase);
      return instance;
    });
  }
  return rotundaLoadPromise;
}

function syncTopAndDots(): void {
  if (!currentCase) return;
  const truth = currentCase.truth;
  const nextDl = truth.primary_deadline ? ` · ${truth.primary_deadline.display_label}` : ' · All Deadlines Satisfied';
  document.getElementById('case-subtitle')!.textContent =
    `Case #${currentCase.case_number} · ${currentCase.proceeding_profile.short} · ${currentCase.title}${nextDl}`;
  (document.getElementById('proceeding-select') as HTMLSelectElement).value = currentCase.proceeding_type;
  (document.getElementById('juris-select') as HTMLSelectElement).value = currentCase.jurisdiction_id;
  (document.getElementById('wiz-juris') as HTMLSelectElement).value = currentCase.jurisdiction_id;
  const wizProc = document.getElementById('wiz-proc') as HTMLSelectElement | null;
  if (wizProc) wizProc.value = currentCase.proceeding_type;

  const score = truth.counts.readiness_score;
  document.getElementById('ready-val')!.textContent = `${score}/90`;
  (document.getElementById('ready-fill') as HTMLElement).style.width = `${Math.round((score / 90) * 100)}%`;

  const juryDot = document.getElementById('jury-dot')!;
  juryDot.className = currentCase.jury_demand_filed ? 'dot ok' : 'dot gated';

  const clerkDot = document.getElementById('clerk-dot')!;
  clerkDot.className = currentCase.answer_filed ? 'dot ok' : 'dot req';

  const discDot = document.getElementById('disc-dot');
  if (discDot) {
    const pendingTotal = truth.counts.discovery_pending + truth.counts.conflicts_pending;
    const acceptedTotal = truth.counts.discovery_accepted + truth.counts.conflicts_logged;
    discDot.className = pendingTotal > 0 ? 'dot req' : acceptedTotal > 0 ? 'dot ok' : 'dot info';
  }

  const dlDot = document.getElementById('dl-dot');
  if (dlDot) {
    dlDot.className = truth.counts.deadlines_overdue > 0 ? 'dot req' : truth.counts.deadlines_open > 0 ? 'dot info' : 'dot ok';
  }

  const appealsDot = document.getElementById('appeals-dot');
  if (appealsDot) {
    appealsDot.className = currentCase.judgment_entered ? 'dot req' : 'dot gated';
  }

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
      const text = buildSpokenBriefingText(currentCase, targetRoom);
      const utt = new SpeechSynthesisUtterance(text);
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
  const juryDl = truth.deadlines.find((d) => d.id === 'jury_demand');

  document.getElementById('wb-title')!.textContent =
    `${currentCase.case_number} · ${currentCase.plaintiff_name} (${proc.party_a_label}) v. ${currentCase.defendant_name} (${proc.party_b_label})`;

  document.getElementById('wb-ppf')!.innerHTML = `
    <div class="wb-col">
      <h3><span>${es ? 'PASADO · HECHOS Y PRUEBAS' : 'PAST · FACTS & EVIDENCE'}</span><span class="tag ok">${counts.evidence_sealed} Sealed</span></h3>
      <div class="card"><h4>Plotted Timeline</h4><p>${counts.timeline_events} chronological events anchored to your case vault.</p></div>
      <div class="card"><h4>Case Vault (${escHtml(currentCase.court_name)})</h4><p>${counts.evidence_sealed} tamper-proof SHA-256 files · Judge: ${escHtml(currentCase.judge_name)}</p></div>
    </div>
    <div class="wb-col">
      <h3><span>${es ? 'PRESENTE · REGLAS Y CONFLICTOS' : 'PRESENT · RULES & CONFLICTS'}</span><span class="tag ${counts.conflicts_logged > 0 ? 'req' : 'info'}">${escHtml(counts.conflicts_summary_line)}</span></h3>
      <div class="card"><h4>Active Track (${escHtml(proc.short)} · ${escHtml(c.short)})</h4><p>${escHtml(answerDl ? answerDl.display_label : '[NOT SOURCED]')} (${escHtml(answerDl ? answerDl.rule_citation : '')})</p></div>
      <div class="card"><h4>Claim-to-Proof</h4><p>${counts.claim_elements_proven} of ${counts.claim_elements_total} elements backed by verified files.</p></div>
    </div>
    <div class="wb-col">
      <h3><span>${es ? 'FUTURO · SIGUIENTE PASO' : 'FUTURE · NEXT PROCEDURAL MOVE'}</span><span class="tag ${currentCase.answer_filed ? 'ok' : 'req'}">${currentCase.answer_filed ? 'ON TRACK' : 'REQUIRED'}</span></h3>
      <div class="card"><h4>Ripeness Gate (Truth #${escHtml(truth.consistency.truth_hash)})</h4><p>${escHtml(truth.ripeness_actions[0]?.title || 'Review Clerk Desk')} — ${escHtml(truth.primary_deadline ? truth.primary_deadline.display_label : 'All deadlines satisfied')}</p></div>
      <div class="card"><h4>Jury Chambers</h4><p>${escHtml(juryDl ? juryDl.display_label : '')} · ${currentCase.jury_demand_filed ? `Tracker Active (${counts.jurors_kept} kept / ${counts.jurors_struck} struck)` : 'Gated (Bench Mode)'}</p></div>
    </div>
  `;

  const rooms: RoomId[] = [
    'binder',
    'podium_vault',
    'podium_discovery',
    'podium_timeline',
    'podium_deadlines',
    'clerk',
    'judge',
    'jury',
    'courtroom',
    'library',
    'appeals',
  ];
  document.getElementById('wb-rooms')!.innerHTML = rooms
    .map((id) => {
      const m = ROOM_META[id];
      const badge =
        id === 'clerk'
          ? `<span class="tag ${currentCase!.answer_filed ? 'ok' : 'req'}">${currentCase!.answer_filed ? 'FILED' : 'REQUIRED'}</span>`
          : id === 'jury'
            ? `<span class="tag ${currentCase!.jury_demand_filed ? 'ok' : 'blocked'}">${currentCase!.jury_demand_filed ? 'ACTIVE' : 'GATED'}</span>`
            : '<span class="tag info">OPEN</span>';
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

function openRoom(roomId: RoomId, tab: 'tool' | 'edu' = 'tool', moveCamera = true): void {
  if (!currentCase) return;
  activeRoom = roomId;
  guideRoom = roomId;
  activeTab = tab;
  const meta = ROOM_META[roomId];
  document.getElementById('d-kicker')!.textContent = meta.kicker;
  document.getElementById('d-title')!.textContent = lang === 'es' ? meta.name_es : meta.name_en;
  document.getElementById('tab-tool')!.classList.toggle('active', tab === 'tool');
  document.getElementById('tab-edu')!.classList.toggle('active', tab === 'edu');

  const body = document.getElementById('d-body')!;
  body.innerHTML = renderRoomHtml(currentCase, roomId, tab, lang);
  document.getElementById('drawer')!.classList.add('open');
  renderWizardBorderGuide();

  document.querySelectorAll<HTMLElement>('.room-btn').forEach((b) => {
    b.classList.toggle('active', b.dataset.room === roomId);
  });

  if (moveCamera && viewMode === '3d') rotunda?.focusRoom(roomId);
  wireDrawerInteractions(body);
}

function closeDrawer(): void {
  activeRoom = null;
  document.getElementById('drawer')!.classList.remove('open');
  document.querySelectorAll('.room-btn').forEach((b) => b.classList.remove('active'));
  if (viewMode === '3d') rotunda?.resetHeroView();
}

function wireDrawerInteractions(body: HTMLElement): void {
  if (!currentCase) return;
  const cid = currentCase.id;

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

  // Download DRAFT — NOT FILED .docx
  body.querySelectorAll<HTMLElement>('[data-draft]').forEach((btn) => {
    btn.onclick = async () => {
      const tpl = btn.dataset.draft as DraftTemplateId;
      showToast('Generating DRAFT — NOT FILED .docx...');
      const fname = await downloadDraftDocx(cid, tpl, lang === 'es');
      showToast(`Downloaded ${fname}`);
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

  // Save Judge & Case Caption Profile
  const saveJudge = body.querySelector<HTMLElement>('[data-action="save-judge"]');
  if (saveJudge) {
    saveJudge.onclick = async () => {
      const case_number = (document.getElementById('inp-case-number') as HTMLInputElement).value.trim();
      const plaintiff_name = (document.getElementById('inp-plaintiff') as HTMLInputElement).value.trim();
      const defendant_name = (document.getElementById('inp-defendant') as HTMLInputElement).value.trim();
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
        court_name,
        judge_name,
        courtroom_info,
      });
      refreshAllViews();
      showToast('Saved Case Caption & Court Profile to database.');
    };
  }

  // Scan Exhibit (Hybrid Native Extractor: dates, amounts, PII, proposed Timeline event)
  body.querySelectorAll<HTMLElement>('[data-scan-evidence]').forEach((btn) => {
    btn.onclick = async () => {
      const evId = btn.dataset.scanEvidence!;
      const box = document.getElementById(`scan-out-${evId}`);
      if (box) box.innerHTML = '<div class="mono" style="color:var(--muted)">Scanning exhibit text for dates, amounts &amp; PII...</div>';
      const scan = await scanExhibitFacts(cid, evId);
      if (box) {
        const datesStr = scan.extracted_dates.length ? escHtml(scan.extracted_dates.join(', ')) : 'None found';
        const amtStr = scan.extracted_amounts.length ? escHtml(scan.extracted_amounts.join(', ')) : 'None found';
        box.innerHTML = `
          <div style="padding:8px;border-radius:7px;background:rgba(212,168,79,0.08);border:1px solid var(--border-brass);font-size:11.5px">
            <div><strong>Scan Result (${escHtml(scan.bates_number)}):</strong> Dates: <span class="mono">${datesStr}</span> · Amounts: <span class="mono">${amtStr}</span> · PII Alerts: <span class="mono" style="color:${scan.pii_total > 0 ? '#ff8c82' : '#7ee787'}">${scan.pii_total}</span></div>
            <div style="color:#c7d2df;margin-top:4px">${escHtml(scan.excerpt)}</div>
            ${
              scan.suggested_timeline
                ? `<button class="btn-brass" style="margin-top:6px;padding:4px 10px;font-size:11px" id="approve-tl-${escHtml(evId)}">+ Approve to Timeline (${escHtml(scan.suggested_timeline.event_date)})</button>`
                : ''
            }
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
      }
    };
  });

  // One-Way BYOB Gate: Accept Release inside The Binder drawer
  const acceptByobDrawer = body.querySelector<HTMLElement>('[data-action="accept-byob-drawer"]');
  if (acceptByobDrawer) {
    acceptByobDrawer.onclick = async () => {
      const chk = document.getElementById('drawer-release-check') as HTMLInputElement | null;
      const botSel = document.getElementById('drawer-bot-choice') as HTMLSelectElement | null;
      if (!chk?.checked) {
        showToast('Check the Liability Release box first to unlock the One-Way BYOB Harness.');
        return;
      }
      const botChoice = (botSel?.value || 'other') as ByobBotChoice;
      currentCase = await submitByobRelease(cid, { bot_choice: botChoice, accepted: true });
      refreshAllViews();
      showToast(`Signed One-Way BYOB Liability Release for ${botChoice.toUpperCase()} — harness unlocked.`);
    };
  }

  // One-Way BYOB Gate: Revoke / Switch Bot
  const revokeByob = body.querySelector<HTMLElement>('[data-action="revoke-byob"]');
  if (revokeByob) {
    revokeByob.onclick = async () => {
      currentCase = await submitByobRelease(cid, { bot_choice: 'none', accepted: false });
      refreshAllViews();
      showToast('BYOB disabled (Standalone mode). Accept Release again to select another bot.');
    };
  }

  // One-Way BYOB Helper: Copy Locked Walk-the-Line Harness (only available after Release signed)
  const byobBtn = body.querySelector<HTMLElement>('[data-action="copy-byob-brief"]');
  if (byobBtn) {
    byobBtn.onclick = async () => {
      const res = await fetchRedactedAiBrief(cid);
      try {
        await navigator.clipboard.writeText(res.brief_text);
        showToast(`Copied One-Way BYOB Harness (${res.bot_label} · ${res.redactions_applied} redactions · Truth #${res.truth_hash})`);
      } catch {
        showToast(`Generated One-Way BYOB Harness below (${res.redactions_applied} redactions)`);
      }
      const out = document.getElementById('ai-helper-output');
      if (out) {
        out.innerHTML = `
          <div style="font-size:11px;color:#7ee787;margin-bottom:4px">✓ Locked One-Way Harness (${res.bot_label} · ${res.release_version} · ${res.privacy_rule} · ${res.redactions_applied} redactions):</div>
          <textarea class="field mono" rows="9" readonly style="font-size:10.5px">${res.brief_text.replace(/</g, '&lt;')}</textarea>
        `;
      }
    };
  }

  // Hybrid AI Helper: Deterministic Missing-Fields Audit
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
                    `<div style="font-size:12px;margin-bottom:5px"><span class="tag req" style="margin-right:4px">${g.field}</span>${g.action}</div>`,
                )
                .join('');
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
      refreshAllViews();
      showToast('Workspace cleared — ready for clean file-by-file discovery (starts at EX-001).');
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

  // Upload dropzone inside Evidence drawer
  const dropBox = document.getElementById('drawer-drop');
  if (dropBox) {
    dropBox.onclick = () => (document.getElementById('hidden-file') as HTMLInputElement).click();
  }

  // Compile Clickable Bates PDF Trial Binder (Block 051)
  const compileBtn = body.querySelector<HTMLElement>('[data-action="compile-binder"]');
  if (compileBtn) {
    compileBtn.onclick = async () => {
      showToast('Compiling Auto-Numbered Trial Binder PDF...');
      const { filename, linkCount, sha256 } = await downloadClickableBinderPdf(cid);
      currentCase = await fetchDefaultCase();
      refreshAllViews();
      const shortSha = sha256 ? ` · SHA-256 ${sha256.slice(0, 12)}...` : '';
      showToast(`Downloaded ${filename} (${linkCount} clickable links${shortSha})`);
    };
  }

  // Export RFC 5545 Calendar Alerts (.ics)
  body.querySelectorAll<HTMLElement>('[data-action="download-ics"]').forEach((icsBtn) => {
    icsBtn.onclick = async () => {
      showToast('Building Calendar Alerts (.ics with 7d/3d/1d reminders)...');
      const fname = await downloadDeadlinesIcs(cid);
      showToast(`Downloaded ${fname} — double-click to import into Apple, Google, or Outlook Calendar.`);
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
      showToast('Packaging Ready-to-Upload E-File Envelope (.zip)...');
      const { filename, verdict } = await downloadEfileEnvelopeZip(
        cid,
        currentCase.proceeding_profile.primary_template,
        lang === 'es',
      );
      currentCase = await fetchDefaultCase();
      refreshAllViews();
      showToast(`Downloaded ${filename} (Preflight: ${verdict})`);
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

  // Group 1 & Safe Group 2 Mechanical Handlers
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
      if (name.length < 2) {
        showToast('Enter witness name (at least 2 characters).');
        return;
      }
      try {
        currentCase = await addWitness(cid, { name, role, linked_bates, subpoena_status, notes: '' });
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
    `${p.doc_kind || 'Case Record'} · Sealed (${resp.evidence.sha256_server.slice(0, 12)}... · ${resp.evidence.hash_verified ? 'SHA-256 Verified' : 'Server Hashed'})`;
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
      p.pii_total > 0
        ? `<div class="callout warn"><strong>Privacy Shield Alert:</strong> Found ${p.pii_total} unredacted SSN/Card/DOB item(s) inside this file. Original stays private; redact before public e-filing.</div>`
        : ''
    }
    <div class="card">
      <h4>1. Who Sent This Document?</h4>
      <div class="chip-row" id="ic-source-chips">
        <button class="chip ${selectedIntakeSource === 'my_proof' ? 'active' : ''}" data-src="my_proof">My Proof / Record</button>
        <button class="chip ${selectedIntakeSource === 'opposing_side' ? 'active' : ''}" data-src="opposing_side">Opposing Side / Prosecutor</button>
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
      <h4>Timeline &amp; Extracted Summary</h4>
      ${
        p.suggested_timeline
          ? `<label style="display:block;margin-bottom:6px">
              <input type="checkbox" id="ic-add-tl" checked /> Add extracted date <strong>${escHtml(p.suggested_timeline.event_date)}</strong> — "${escHtml(resp.evidence.filename)}" to Plotted Timeline
            </label>`
          : `<div style="font-size:11.5px;color:var(--muted);margin-bottom:6px">No date found inside this uploaded file — no timeline date inferred.</div>`
      }
      <div style="font-size:11.5px;color:#c7d2df">${escHtml(p.excerpt)}</div>
      ${p.extracted_amounts.length ? `<div class="mono" style="color:var(--brass-bright);margin-top:5px">Amounts detected: ${escHtml(p.extracted_amounts.join(', '))}</div>` : ''}
    </div>
  `;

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
  const { proposal } = pendingIntake;
  const cid = currentCase.id;
  const useCase = (document.getElementById('ic-use-case') as HTMLInputElement | null)?.checked ?? false;
  const useCourt = (document.getElementById('ic-use-court') as HTMLInputElement | null)?.checked ?? false;
  const addTl = (document.getElementById('ic-add-tl') as HTMLInputElement | null)?.checked ?? false;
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
    const useCase = i === 0 ? firstUseCase : currentCase?.case_number === 'PRO-SE-001' && Boolean(p.case_number_hint);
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

async function handleFileUploads(files: FileList): Promise<void> {
  if (!currentCase) return;
  const batch: IntakeAutoReadResponse[] = [];
  for (const file of Array.from(files)) {
    const isMedia =
      file.type.startsWith('audio/') || file.type.startsWith('video/') || MEDIA_EXT_RE.test(file.name);
    if (isMedia && file.size > LARGE_MEDIA_THRESHOLD_BYTES) {
      showToast(`Sealing large media locally via SHA-256 (${file.name})...`);
      const result = await sealLargeMediaReceipt(currentCase.id, file);
      if (result.duplicate) {
        showToast(`Skipped duplicate: ${result.message}`);
        continue;
      }
      currentCase = result.data.case;
      batch.push(result.data);
      continue;
    }
    showToast(`Reading & sealing ${file.name}...`);
    const result = await intakeAndAutoReadFile(currentCase.id, file);
    if (result.duplicate) {
      showToast(`Skipped duplicate: ${result.message}`);
      continue;
    }
    currentCase = result.data.case;
    batch.push(result.data);
  }
  refreshAllViews(false);
  openRoom('podium_vault', 'tool');
  if (batch.length > 0) {
    intakeQueue = batch.slice(1);
    intakeBatchTotal = batch.length;
    showAutoReadConfirmCard(batch[0]);
  }
}

let wizUsingByob = false;

function renderWizard(): void {
  const stepCopy = WIZARD_STEPS[lang][wizardStep];
  const dict = I18N[lang];
  document.getElementById('wiz-step-badge')!.textContent = stepCopy.badge;
  document.getElementById('wiz-step-title')!.textContent = stepCopy.title;
  document.getElementById('wiz-step-desc')!.textContent = stepCopy.desc;
  document.getElementById('wiz-cc')!.textContent = stepCopy.cc;
  document.getElementById('wiz-cc-lang')!.textContent = lang === 'en' ? 'ES' : 'EN';
  (document.getElementById('wiz-step2-controls') as HTMLElement).style.display = wizardStep === 1 ? 'grid' : 'none';
  (document.getElementById('wiz-step3-byob') as HTMLElement).style.display = wizardStep === 2 ? 'block' : 'none';
  (document.getElementById('wiz-step4-ready') as HTMLElement).style.display = wizardStep === 3 ? 'block' : 'none';
  (document.getElementById('wiz-skip') as HTMLElement).style.visibility = wizardStep === 2 ? 'hidden' : 'visible';
  (document.getElementById('wiz-prev') as HTMLElement).style.visibility = wizardStep === 0 ? 'hidden' : 'visible';
  document.getElementById('wiz-next')!.textContent =
    wizardStep === 2
      ? wizUsingByob
        ? 'Accept Release & Continue →'
        : 'Continue Without Bot →'
      : wizardStep === 3
        ? dict.wiz_enter
        : dict.wiz_next;

  if (wizardStep === 3 && currentCase) {
    const modeTxt = currentCase.byob_release_accepted
      ? `One-Way BYOB Active (${currentCase.byob_bot_choice.toUpperCase()} · ${currentCase.byob_release_version} signed & audit-logged)`
      : 'Standalone Mode (No external AI bot — pure uploaded data + state regulations)';
    document.getElementById('wiz-ready-summary')!.innerHTML =
      `<strong>Track:</strong> ${currentCase.proceeding_profile.name} · <strong>State Rules:</strong> ${currentCase.cartridge.name}<br>` +
      `<strong>BYOB Status:</strong> ${modeTxt}<br>` +
      `<strong>Vault Status:</strong> ${currentCase.truth.counts.evidence_sealed} files sealed · Truth Gate ${currentCase.truth.consistency.checks_run}/${currentCase.truth.consistency.checks_run} Passed`;
    (document.getElementById('wiz-harness-wrap') as HTMLElement).style.display = currentCase.byob_release_accepted
      ? 'block'
      : 'none';
  }

  for (let i = 0; i < 4; i++) {
    const pip = document.getElementById(`pip-${i}`);
    if (pip) pip.className = 'wiz-pip' + (i < wizardStep ? ' done' : i === wizardStep ? ' active' : '');
  }
}

function closeWizard(): void {
  document.getElementById('wizard-backdrop')!.classList.add('hidden');
  document.body.classList.remove('wizard-open');
  rotunda?.resetHeroView();
}

function openWizard(): void {
  wizardStep = 0;
  renderWizard();
  document.getElementById('wizard-backdrop')!.classList.remove('hidden');
  document.body.classList.add('wizard-open');
}

async function applyLanguage(nextLang: LanguageCode, persist = true): Promise<void> {
  lang = nextLang;
  const dict = I18N[lang];
  document.querySelectorAll<HTMLElement>('[data-i18n]').forEach((el) => {
    const k = el.dataset.i18n as keyof typeof dict;
    if (dict[k]) el.textContent = dict[k];
  });
  document.getElementById('lang-en')!.classList.toggle('active', lang === 'en');
  document.getElementById('lang-es')!.classList.toggle('active', lang === 'es');
  (document.getElementById('wiz-lang') as HTMLSelectElement).value = lang;
  renderWizard();
  render2DWorkbench();
  renderWizardBorderGuide();
  if (activeRoom) openRoom(activeRoom, activeTab);
  if (persist && currentCase && currentCase.language !== lang) {
    currentCase = await patchCase(currentCase.id, { language: lang });
  }
}

async function applyJurisdiction(juris: JurisdictionId): Promise<void> {
  if (!currentCase) return;
  currentCase = await patchCase(currentCase.id, { jurisdiction_id: juris });
  refreshAllViews();
  showToast(`Loaded Jurisdiction Cartridge: ${currentCase.cartridge.name}`);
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
  document.getElementById('mode-3d')!.classList.toggle('active', mode === '3d');
  document.getElementById('mode-2d')!.classList.toggle('active', mode === '2d');
  document.getElementById('workbench2d')!.classList.toggle('open', mode === '2d');
  (document.getElementById('bottom-dock') as HTMLElement).style.display = mode === '3d' ? 'flex' : 'none';
}

// Wire Static UI Controls
document.getElementById('lang-en')!.onclick = () => void applyLanguage('en');
document.getElementById('lang-es')!.onclick = () => void applyLanguage('es');
document.getElementById('wiz-cc-lang')!.onclick = () => void applyLanguage(lang === 'en' ? 'es' : 'en');
(document.getElementById('wiz-lang') as HTMLSelectElement).onchange = (e) =>
  void applyLanguage((e.target as HTMLSelectElement).value as LanguageCode);
(document.getElementById('proceeding-select') as HTMLSelectElement).onchange = (e) =>
  void applyProceeding((e.target as HTMLSelectElement).value as ProceedingType);
(document.getElementById('juris-select') as HTMLSelectElement).onchange = (e) =>
  void applyJurisdiction((e.target as HTMLSelectElement).value as JurisdictionId);
(document.getElementById('wiz-juris') as HTMLSelectElement).onchange = (e) =>
  void applyJurisdiction((e.target as HTMLSelectElement).value as JurisdictionId);
(document.getElementById('wiz-proc') as HTMLSelectElement).onchange = (e) =>
  void applyProceeding((e.target as HTMLSelectElement).value as ProceedingType);

function setWizByobToggle(enabled: boolean): void {
  wizUsingByob = enabled;
  document.getElementById('wiz-byob-no')!.classList.toggle('active', !enabled);
  document.getElementById('wiz-byob-yes')!.classList.toggle('active', enabled);
  (document.getElementById('wiz-byob-none-note') as HTMLElement).style.display = enabled ? 'none' : 'block';
  (document.getElementById('wiz-byob-release-box') as HTMLElement).style.display = enabled ? 'block' : 'none';
  renderWizard();
}
document.getElementById('wiz-byob-no')!.onclick = () => setWizByobToggle(false);
document.getElementById('wiz-byob-yes')!.onclick = () => setWizByobToggle(true);

document.getElementById('wiz-copy-harness')!.onclick = async () => {
  if (!currentCase) return;
  const res = await fetchRedactedAiBrief(currentCase.id);
  try {
    await navigator.clipboard.writeText(res.brief_text);
    showToast(`Copied One-Way Walk-the-Line Harness (${res.bot_label} · Truth #${res.truth_hash})`);
  } catch {
    showToast('Opened The Binder so you can copy the One-Way Harness.');
    closeWizard();
    openRoom('binder', 'tool');
  }
};

document.getElementById('mode-3d')!.onclick = () => setViewMode('3d');
document.getElementById('mode-2d')!.onclick = () => setViewMode('2d');
document.getElementById('btn-open-wizard')!.onclick = openWizard;
document.getElementById('btn-readiness')!.onclick = () => openRoom('binder', 'tool');
document.getElementById('d-close')!.onclick = closeDrawer;
document.getElementById('tab-tool')!.onclick = () => activeRoom && openRoom(activeRoom, 'tool');
document.getElementById('tab-edu')!.onclick = () => activeRoom && openRoom(activeRoom, 'edu');
document.getElementById('wb-upload-btn')!.onclick = () => (document.getElementById('hidden-file') as HTMLInputElement).click();
document.getElementById('wb-export-btn')!.onclick = async () => {
  if (!currentCase) return;
  showToast('Compiling Auto-Numbered Trial Binder PDF...');
  const { filename, linkCount, sha256 } = await downloadClickableBinderPdf(currentCase.id);
  currentCase = await fetchDefaultCase();
  refreshAllViews(false);
  const shortSha = sha256 ? ` · SHA-256 ${sha256.slice(0, 12)}...` : '';
  showToast(`Downloaded ${filename} (${linkCount} clickable links${shortSha})`);
};

document.querySelectorAll<HTMLElement>('.room-btn').forEach((btn) => {
  btn.onclick = () => openRoom(btn.dataset.room as RoomId, 'tool');
});

document.getElementById('wiz-skip')!.onclick = async () => {
  if (currentCase && !currentCase.intake_completed) {
    currentCase = await submitByobRelease(currentCase.id, { bot_choice: 'none', accepted: false });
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
  if (wizardStep === 2 && currentCase) {
    if (wizUsingByob) {
      const chk = document.getElementById('wiz-release-check') as HTMLInputElement;
      if (!chk.checked) {
        showToast('Please check the Liability Release box before continuing with BYOB (or select Standalone Only).');
        return;
      }
      const bot = (document.getElementById('wiz-bot-choice') as HTMLSelectElement).value as ByobBotChoice;
      currentCase = await submitByobRelease(currentCase.id, { bot_choice: bot, accepted: true });
      refreshAllViews(false);
    } else {
      currentCase = await submitByobRelease(currentCase.id, { bot_choice: 'none', accepted: false });
      refreshAllViews(false);
    }
    wizardStep = 3;
    renderWizard();
    return;
  }
  if (wizardStep < 3) {
    wizardStep++;
    renderWizard();
  } else {
    closeWizard();
  }
};

// Drag & Drop SHA-256 Vault anywhere on screen
const dropOverlay = document.getElementById('drop-overlay')!;
let dragCounter = 0;
window.addEventListener('dragenter', (e) => {
  e.preventDefault();
  dragCounter++;
  dropOverlay.classList.add('show');
});
window.addEventListener('dragover', (e) => e.preventDefault());
window.addEventListener('dragleave', () => {
  dragCounter--;
  if (dragCounter <= 0) {
    dragCounter = 0;
    dropOverlay.classList.remove('show');
  }
});
window.addEventListener('drop', (e) => {
  e.preventDefault();
  dragCounter = 0;
  dropOverlay.classList.remove('show');
  if (e.dataTransfer?.files?.length) {
    void handleFileUploads(e.dataTransfer.files);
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

document.getElementById('btn-account')?.addEventListener('click', () => openAuthModal(false));
document.getElementById('auth-close')?.addEventListener('click', closeAuthModal);
document.getElementById('auth-toggle-mode')?.addEventListener('click', () => openAuthModal(!authRegisterMode));
document.getElementById('auth-logout')?.addEventListener('click', () => {
  logoutAccount();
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
    openAuthModal(false);
    return;
  }

  currentCase = await fetchDefaultCase();
  if (currentCase.byob_release_accepted) {
    wizUsingByob = true;
    const botSel = document.getElementById('wiz-bot-choice') as HTMLSelectElement | null;
    if (botSel && currentCase.byob_bot_choice) botSel.value = currentCase.byob_bot_choice;
    const chk = document.getElementById('wiz-release-check') as HTMLInputElement | null;
    if (chk) chk.checked = true;
  }
  await applyLanguage(currentCase.language, false);
  syncTopAndDots();
  render2DWorkbench();
  renderWizardBorderGuide();
  if (viewMode === '3d') {
    void ensureRotunda();
  }
  if (currentCase.intake_completed) {
    closeWizard();
  } else {
    openWizard();
  }
}

void boot();
