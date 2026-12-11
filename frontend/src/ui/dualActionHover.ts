/** Dual-Action Hover ID System:
 *  - Hovering ANY clickable 3D object (doors, podium, Desk PC, Wall Safe, Matrix Binder, Wall Calendar,
 *    Clerk stepped folders/pegboard, Law Library projection screen) OR any 2D UI action button/tab
 *    immediately identifies what it is and what clicking will open in a sleek floating glass pill.
 *  - Clicking ALWAYS opens / triggers the target cleanly (pointer-events: none on the pill).
 */
import type { LanguageCode } from '../api/client';

export interface HoverIdPayload {
  icon: string;
  title: string;
  detail: string;
  actionCue?: string;
}

const ACTION_DESCRIPTIONS: Record<string, { icon: string; detail: string; detailEs?: string; cue?: string }> = {
  'compile-binder': {
    icon: '📕',
    detail: 'Compiles your sealed files into a clickable Bates-numbered Texas Trial Binder PDF with bookmarks & manifest.',
    detailEs: 'Compila tus pruebas en una Carpeta de Juicio PDF clicable con marcadores y manifiesto.',
    cue: 'Click to compile →',
  },
  'open-case-roadmap': {
    icon: '📜',
    detail: 'Opens your read-only assessment mapped with verbatim public Texas .gov court rules.',
    detailEs: 'Abre tu evaluación de solo lectura con reglas públicas de Texas citadas textualmente.',
    cue: 'Click to open →',
  },
  'open-setup-wizard': {
    icon: '👤',
    detail: 'Opens Setup Steps 1–3 to edit your profile, plain-words perspective, or Raw-Text Evidence Intake.',
    detailEs: 'Abre la configuración inicial y la entrada de pruebas en texto.',
    cue: 'Click to open →',
  },
  'run-preflight': {
    icon: '🛡️',
    detail: 'Scans every sealed exhibit for eFileTexas.gov size limits, encryption, readability & TRCP 21c PII leaks.',
    detailEs: 'Revisa límites de eFileTexas, archivos dañados y datos privados (TRCP 21c).',
    cue: 'Click to scan →',
  },
  'download-envelope': {
    icon: '📦',
    detail: 'Packages a ready-to-upload eFileTexas.gov .zip envelope with redacted filing copies & upload checklist.',
    detailEs: 'Empaqueta un sobre .zip listo para eFileTexas con copias redactadas.',
    cue: 'Click to build .zip →',
  },
  'audit-missing': {
    icon: '🔎',
    detail: 'Deterministic scan for remaining [MISSING: ...] caption, court, date, or proof slots before e-filing.',
    detailEs: 'Escanea campos [MISSING: ...] pendientes antes de presentar.',
    cue: 'Click to audit →',
  },
  'download-archive': {
    icon: '📦',
    detail: 'Exports a portable .zip backup of your entire case database record and all untouched sealed originals.',
    detailEs: 'Exporta un respaldo .zip portátil de tu caso y archivos originales.',
    cue: 'Click to export →',
  },
  'reset-blank': {
    icon: '🗑',
    detail: 'Permanently clears all exhibits, dates, and logs to reset to a blank Texas case (asks confirmation first).',
    detailEs: 'Limpia y reinicia el espacio a un caso en blanco (pide confirmación).',
    cue: 'Click to reset →',
  },
  'download-ics': {
    icon: '📅',
    detail: 'Downloads an .ics calendar file with 7-day, 3-day, and 1-day filing alerts for Apple, Google & Outlook.',
    detailEs: 'Descarga alertas de calendario (.ics) de 7, 3 y 1 día.',
    cue: 'Click to export →',
  },
  'log-receipt': {
    icon: '🧾',
    detail: 'Saves your official eFileTexas confirmation envelope # and optionally advances case milestones.',
    detailEs: 'Guarda tu número oficial de sobre de eFileTexas.',
    cue: 'Click to save →',
  },
  'save-judge': {
    icon: '⚖️',
    detail: 'Saves your Texas Cause #, Court Tier, Presiding Judge, and party roles across every room & draft.',
    detailEs: 'Guarda tu número de causa, tribunal de Texas, juez y partes.',
    cue: 'Click to save →',
  },
  'apply-caption-hint': {
    icon: '⚡',
    detail: 'Applies quote-verified Cause #, Court Name, and parties detected directly from your uploaded filing.',
    detailEs: 'Aplica los datos del encabezado verificados de tu documento.',
    cue: 'Click to apply →',
  },
  'search-caselaw': {
    icon: '📚',
    detail: 'Searches real published Texas court opinions via CourtListener (zero invented citations).',
    detailEs: 'Busca opiniones reales publicadas en CourtListener.',
    cue: 'Click to search →',
  },
};

const ID_DESCRIPTIONS: Record<string, { icon: string; title: string; detail: string; cue: string }> = {
  'ihud-open-binder': {
    icon: '📒',
    title: 'Case Matrix Binder',
    detail: 'Opens 7 dedicated Obsidian node-and-link plots (Admissibility Plan, Missing Proof, Statutes, Conflicts).',
    cue: 'Click to open →',
  },
  'ihud-open-calendar': {
    icon: '📅',
    title: 'Interactive Timeline Calendar',
    detail: 'Opens your Month Calendar & toggled Obsidian Case Graph with Texas statutory deadlines.',
    cue: 'Click to open →',
  },
  'ihud-open-full': {
    icon: '🔐',
    title: 'Full Room Workstation / Safe',
    detail: 'Opens the complete interactive workspace drawer for the room you are standing in.',
    cue: 'Click to open →',
  },
  'ihud-exit-lobby': {
    icon: '🏛️',
    title: 'Exit to Rotunda Lobby',
    detail: 'Steps back out to the 3D Courthouse Lobby with all 4 doors and Center Map Podium.',
    cue: 'Click to exit →',
  },
  'd-close': {
    icon: '🏛️',
    title: 'Return to 3D Courthouse',
    detail: 'Closes this workspace drawer and returns to the 3D Courthouse view.',
    cue: 'Click to close →',
  },
};

function esc(s: string): string {
  return String(s || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

export class DualActionHoverController {
  private pill: HTMLElement | null = null;
  private visible = false;
  private activeSource: '3d' | '2d' | null = null;
  private lang: LanguageCode = 'en';
  private active2dTarget: HTMLElement | null = null;

  constructor() {
    this.pill = document.getElementById('hover-id-pill');
    this.attachDelegated2dListeners();
  }

  public setLanguage(nextLang: LanguageCode): void {
    this.lang = nextLang;
  }

  /** Called by RotundaScene raycaster when hovering or leaving a 3D clickable object. */
  public set3dHover(payload: HoverIdPayload | null, clientX: number, clientY: number): void {
    if (!payload) {
      if (this.activeSource === '3d') {
        this.hide();
      }
      return;
    }
    this.activeSource = '3d';
    this.active2dTarget = null;
    this.show(payload, clientX, clientY);
  }

  public hide(): void {
    if (!this.pill) return;
    this.visible = false;
    this.activeSource = null;
    this.active2dTarget = null;
    this.pill.classList.add('hidden');
  }

  private show(payload: HoverIdPayload, clientX: number, clientY: number): void {
    if (!this.pill) return;
    const cue = payload.actionCue || (this.lang === 'es' ? 'Clic para abrir →' : 'Click to open →');
    this.pill.innerHTML = `
      <div class="hid-head">
        <span class="hid-title">${esc(payload.icon)} ${esc(payload.title)}</span>
        <span class="hid-cue">${esc(cue)}</span>
      </div>
      ${payload.detail ? `<div class="hid-detail">${esc(payload.detail)}</div>` : ''}
    `;
    this.pill.classList.remove('hidden');
    this.visible = true;
    this.positionNear(clientX, clientY);
  }

  private positionNear(clientX: number, clientY: number): void {
    if (!this.pill || !this.visible) return;
    const pad = 16;
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const rect = this.pill.getBoundingClientRect();
    const w = rect.width || 270;
    const h = rect.height || 58;

    let x = clientX + 18;
    let y = clientY + 18;
    if (x + w + pad > vw) {
      x = Math.max(pad, clientX - w - 16);
    }
    if (y + h + pad > vh) {
      y = Math.max(pad, clientY - h - 16);
    }
    this.pill.style.transform = `translate3d(${Math.round(x)}px, ${Math.round(y)}px, 0)`;
  }

  private describe2dElement(el: HTMLElement): HoverIdPayload | null {
    const es = this.lang === 'es';
    const rawLabel = (el.textContent || '').replace(/\s+/g, ' ').trim();
    const cleanTitle = rawLabel.slice(0, 56) || 'Action';

    // Explicit custom attributes win first
    if (el.dataset.hoverTitle || el.dataset.hoverDetail) {
      return {
        icon: el.dataset.hoverIcon || '✦',
        title: el.dataset.hoverTitle || cleanTitle,
        detail: el.dataset.hoverDetail || '',
        actionCue: el.dataset.hoverCue || (es ? 'Clic para abrir →' : 'Click to open →'),
      };
    }

    // Known element IDs (HUD / Wizard / Drawer)
    if (el.id && ID_DESCRIPTIONS[el.id]) {
      const m = ID_DESCRIPTIONS[el.id];
      return { icon: m.icon, title: cleanTitle || m.title, detail: m.detail, actionCue: m.cue };
    }

    // Known data-action buttons
    const act = el.dataset.action;
    if (act && ACTION_DESCRIPTIONS[act]) {
      const m = ACTION_DESCRIPTIONS[act];
      return {
        icon: m.icon,
        title: cleanTitle,
        detail: es && m.detailEs ? m.detailEs : m.detail,
        actionCue: m.cue || (es ? 'Clic para ejecutar →' : 'Click to run →'),
      };
    }

    if (el.dataset.viewOriginal) {
      return {
        icon: '👁',
        title: es ? 'Ver Original Intacto' : 'View Untouched Original',
        detail: es
          ? 'Abre el archivo sellado original dentro de la app sin salir ni abrir ventanas bloqueadas.'
          : 'Opens the unaltered original sealed file right inside the app (multi-page PDF, image, video, or text).',
        actionCue: es ? 'Clic para ver →' : 'Click to view →',
      };
    }

    if (el.dataset.autoOcr) {
      return {
        icon: '🔤',
        title: es ? 'Leer Texto (OCR Local)' : 'Read Text (Local OCR)',
        detail: es
          ? 'Extrae texto de esta captura 100% en tu navegador y crea un borrador vinculado para la Matriz.'
          : 'Reads screenshot text 100% in your browser and seals a linked DRAFT copy for Matrix search.',
        actionCue: es ? 'Clic para leer →' : 'Click to run OCR →',
      };
    }

    if (el.dataset.autoTranscribe) {
      return {
        icon: '🎙',
        title: es ? 'Auto-Transcribir Audio/Video' : 'Auto-Transcribe Audio / Video',
        detail: es
          ? 'Transcribe audio/video localmente en tu dispositivo y vincula el borrador para tu revisión humana.'
          : 'Transcribes locally in your browser and pairs a clearly marked DRAFT transcript for your review.',
        actionCue: es ? 'Clic para transcribir →' : 'Click to transcribe →',
      };
    }

    if (el.dataset.draft) {
      return {
        icon: '📄',
        title: cleanTitle,
        detail: es
          ? 'Genera un borrador Word (.docx) con encabezado oficial de Texas listo para revisar y llenar.'
          : 'Generates an editable Texas court Word draft (.docx) with authentic § caption & cited rules.',
        actionCue: es ? 'Clic para descargar →' : 'Click to download →',
      };
    }

    if (el.dataset.openRuleViewer) {
      return {
        icon: '⚖️',
        title: es ? 'Leer Regla de Texas Textual' : 'Read Single Texas Rule Verbatim',
        detail: es
          ? 'Abre únicamente el texto oficial exacto de esta regla en un visor interno (sin PDFs gigantes).'
          : 'Opens ONLY this single official Texas rule verbatim in-app (no external links or 300-page PDFs).',
        actionCue: es ? 'Clic para leer →' : 'Click to read →',
      };
    }

    if (el.dataset.openEvIntake) {
      return {
        icon: '✎',
        title: es ? 'Editar Entrada de Pruebas (Texto)' : 'Edit Raw-Text Evidence Intake',
        detail: es
          ? 'Abre el Paso 3 para enlistar tus pruebas en texto y actualizar tu Plan de Admisibilidad.'
          : 'Jumps to Setup Step 3 so you can list your proof in plain text and update your Admissibility Plan.',
        actionCue: es ? 'Clic para editar →' : 'Click to open →',
      };
    }

    if (el.dataset.openMatrixAdmissibility) {
      return {
        icon: '📒',
        title: es ? 'Ver Plan en Carpeta 3D' : 'Open Admissibility Plot in 3D Binder',
        detail: es
          ? 'Abre la pestaña Plan de Admisibilidad en el grafo interactivo estilo Obsidian.'
          : 'Opens the Admissibility Plan tab inside your Obsidian-style 3D Matrix Binder.',
        actionCue: es ? 'Clic para abrir →' : 'Click to open →',
      };
    }

    if (el.dataset.enterRecess) {
      return {
        icon: '🖥️',
        title: es ? 'Entrar a tu Oficina de Receso 3D' : 'Enter 3D User Recess Office',
        detail: es
          ? 'Regresa a tu escritorio 3D con PC para soltar archivos, Caja Fuerte, Carpeta y Calendario.'
          : 'Steps back into your 3D office with the drag-and-drop PC, Wall Safe, Matrix Binder & Calendar.',
        actionCue: es ? 'Clic para entrar →' : 'Click to enter →',
      };
    }

    if (el.dataset.batchMediaAi) {
      return {
        icon: '⚡',
        title: cleanTitle,
        detail: es
          ? 'Procesa capturas y videos pendientes en segundo plano hacia borradores para tu Matriz (Non-UPL).'
          : 'Queues local draft OCR & transcription in the background for all pending images/videos (Non-UPL).',
        actionCue: es ? 'Clic para iniciar →' : 'Click to start →',
      };
    }

    if (el.dataset.roomJump) {
      return {
        icon: '🚪',
        title: cleanTitle,
        detail: es ? 'Salta directamente a esta sala del tribunal.' : 'Jumps straight into this courthouse room.',
        actionCue: es ? 'Clic para abrir →' : 'Click to open →',
      };
    }

    if (el.dataset.mbTab) {
      return {
        icon: '📒',
        title: cleanTitle,
        detail: es
          ? 'Cambia la pestaña física de la Carpeta para ver esta matriz limpia por separado.'
          : 'Switches physical binder divider tab to isolate this single Obsidian matrix plot.',
        actionCue: es ? 'Clic para cambiar →' : 'Click to view tab →',
      };
    }

    // Fallback: any button with a helpful native `title` attribute -> upgrade to instant Hover ID pill!
    const nativeTitle = el.dataset.origTitle || el.getAttribute('title');
    if (nativeTitle && nativeTitle.trim().length >= 6) {
      if (el.hasAttribute('title')) {
        el.dataset.origTitle = nativeTitle;
        el.removeAttribute('title');
      }
      return {
        icon: '✦',
        title: cleanTitle,
        detail: nativeTitle.trim(),
        actionCue: es ? 'Clic →' : 'Click →',
      };
    }

    return null;
  }

  private attachDelegated2dListeners(): void {
    const selector = [
      'button[data-action]',
      'button[data-draft]',
      'button[data-view-original]',
      'button[data-auto-ocr]',
      'button[data-auto-transcribe]',
      'button[data-open-ev-intake]',
      'button[data-open-matrix-admissibility]',
      '[data-open-rule-viewer]',
      'button[data-room-jump]',
      'button[data-enter-recess]',
      'button[data-batch-media-ai]',
      'button[data-mb-tab]',
      'button[data-hover-title]',
      'button[id^="ihud-"]',
      '#d-close',
      'button[title]',
    ].join(',');

    document.addEventListener('pointerover', (e) => {
      const target = (e.target as HTMLElement | null)?.closest<HTMLElement>(selector);
      if (!target) {
        if (this.activeSource === '2d') this.hide();
        return;
      }
      if (target === this.active2dTarget) return;
      const payload = this.describe2dElement(target);
      if (!payload) {
        if (this.activeSource === '2d') this.hide();
        return;
      }
      this.activeSource = '2d';
      this.active2dTarget = target;
      this.show(payload, e.clientX, e.clientY);
    });

    document.addEventListener('pointermove', (e) => {
      if (this.activeSource === '2d' && this.visible) {
        this.positionNear(e.clientX, e.clientY);
      }
    });

    document.addEventListener('pointerout', (e) => {
      if (this.activeSource !== '2d') return;
      const rel = e.relatedTarget as HTMLElement | null;
      if (rel && this.active2dTarget && this.active2dTarget.contains(rel)) return;
      this.hide();
    });

    document.addEventListener('pointerdown', () => {
      this.hide();
    });

    window.addEventListener('blur', () => this.hide());
  }
}
