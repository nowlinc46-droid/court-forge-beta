/** Complete EN / ES UI & Video Wizard translations (compile-time key parity). */
import type { LanguageCode, RoomId } from '../api/client';

export interface UiDictionary {
  prose_badge: string;
  juris_lbl: string;
  ready_lbl: string;
  view_3d: string;
  view_2d: string;
  replay_wiz: string;
  doors_lbl: string;
  dock_prep: string;
  dock_doors: string;
  r_binder: string;
  r_vault: string;
  r_discovery: string;
  r_timeline: string;
  r_deadlines: string;
  r_clerk: string;
  r_judge: string;
  r_jury: string;
  r_courtroom: string;
  r_library: string;
  r_appeals: string;
  r_evidence: string;
  drag_hint: string;
  tab_tool: string;
  tab_edu: string;
  wb_kicker: string;
  wb_sub: string;
  wb_add_file: string;
  wb_export: string;
  wb_doors_title: string;
  wiz_header: string;
  wiz_skip: string;
  wiz_pick_state: string;
  wiz_pick_lang: string;
  wiz_back: string;
  wiz_next: string;
  wiz_enter: string;
  wiz_free_note: string;
}

export const I18N: Record<LanguageCode, UiDictionary> = {
  en: {
    prose_badge: 'Pro Se Edition',
    juris_lbl: 'State:',
    ready_lbl: 'Readiness',
    view_3d: '3D Rotunda',
    view_2d: '2D Workbench',
    replay_wiz: '▶ Guide',
    doors_lbl: 'Courthouse Rooms',
    dock_prep: 'Prep',
    dock_doors: 'Doors',
    r_binder: 'The Binder',
    r_vault: 'Vault',
    r_discovery: 'Discovery & Conflicts',
    r_timeline: 'Timeline',
    r_deadlines: 'Deadlines',
    r_clerk: "Clerk's Office",
    r_judge: "Judge's Chambers",
    r_jury: 'Jury Chambers',
    r_courtroom: 'Courtroom',
    r_library: 'Law Library',
    r_appeals: 'Appeals',
    r_evidence: 'Evidence & Appeals',
    drag_hint: 'Drag to orbit · Drop any file to SHA-256 hash',
    tab_tool: '⚖️ Case Workspace',
    tab_edu: '📖 How This Room Works',
    wb_kicker: 'LOW-ANXIETY 2D WORKBENCH · PAST / PRESENT / FUTURE',
    wb_sub: 'Same live database state as the 3D Stone Rotunda — optimized for fast typing, mobile screens, and screen readers.',
    wb_add_file: '+ Hash & Add Evidence',
    wb_export: 'Compile Clickable Bates PDF',
    wb_doors_title: 'COURTHOUSE ROOMS (CLICK ANY DOOR TO OPEN WORKSPACE + EDUCATION)',
    wiz_header: 'CourtForge · Workspace Orientation & Setup',
    wiz_skip: 'Skip →',
    wiz_pick_state: 'Choose Your Court Jurisdiction',
    wiz_pick_lang: 'Interface & Caption Language',
    wiz_back: '← Back',
    wiz_next: 'Next Step →',
    wiz_enter: 'Enter the Courthouse →',
    wiz_free_note: 'Cloudflare R2 Ready · Switch 3D ↔ 2D anytime',
  },
  es: {
    prose_badge: 'Edición Pro Se',
    juris_lbl: 'Estado:',
    ready_lbl: 'Preparación',
    view_3d: 'Rotonda 3D',
    view_2d: 'Mesa 2D',
    replay_wiz: '▶ Guía',
    doors_lbl: 'Salas del Tribunal',
    dock_prep: 'Prep.',
    dock_doors: 'Salas',
    r_binder: 'La Carpeta',
    r_vault: 'Bóveda',
    r_discovery: 'Descubrimiento',
    r_timeline: 'Cronología',
    r_deadlines: 'Plazos',
    r_clerk: 'Secretaría',
    r_judge: 'Despacho del Juez',
    r_jury: 'Sala del Jurado',
    r_courtroom: 'Sala de Audiencias',
    r_library: 'Biblioteca Legal',
    r_appeals: 'Apelaciones',
    r_evidence: 'Evidencia y Apelación',
    drag_hint: 'Arrastra para girar · Suelta archivos para sello SHA-256',
    tab_tool: '⚖️ Área del Caso',
    tab_edu: '📖 Cómo Funciona Esta Sala',
    wb_kicker: 'MESA 2D SIN ESTRÉS · PASADO / PRESENTE / FUTURO',
    wb_sub: 'Mismos datos en vivo que la Rotonda 3D — borradores judiciales en inglés oficial + guía en español.',
    wb_add_file: '+ Sellar y Agregar Evidencia',
    wb_export: 'Compilar Carpeta PDF con Bates',
    wb_doors_title: 'SALAS DEL TRIBUNAL (HAZ CLIC EN CUALQUIER PUERTA)',
    wiz_header: 'CourtForge · Orientación Inicial y Configuración',
    wiz_skip: 'Omitir →',
    wiz_pick_state: 'Elige tu Jurisdicción',
    wiz_pick_lang: 'Idioma de Interfaz y Subtítulos',
    wiz_back: '← Atrás',
    wiz_next: 'Siguiente →',
    wiz_enter: 'Entrar al Tribunal →',
    wiz_free_note: 'Listo para Cloudflare R2 · Cambia 3D ↔ 2D cuando quieras',
  },
};

export interface WizardStepCopy {
  badge: string;
  title: string;
  desc: string;
  cc: string;
}

export const WIZARD_STEPS: Record<LanguageCode, WizardStepCopy[]> = {
  en: [
    {
      badge: 'STEP 1 OF 3 · QUICK START',
      title: 'How CourtForge Works (In Plain English)',
      desc: 'Think of CourtForge like a smart digital filing cabinet built for regular people representing themselves. It ONLY uses files you upload and verified court rules — no AI chatbot guessing your story, no made-up dates, and every draft is stamped DRAFT — NOT FILED until you review and file it yourself.',
      cc: 'CC [EN]: "Welcome in. Nothing gets added to your case unless it comes from your own files and verified court rules."',
    },
    {
      badge: 'STEP 2 OF 3 · YOUR COURT & ROLE',
      title: 'Pick Your State, Case Type & Language',
      desc: 'Tell us which court rules apply and what kind of case you have. CourtForge loads only the verified rules for that track. Anything we have not verified yet stays honestly labeled [NOT SOURCED] so you never get a bad guess.',
      cc: 'CC [EN]: "Pick your state, your case type, and your language so the courthouse loads the right rules."',
    },
    {
      badge: 'STEP 3 OF 3 · CLEAN DESK READY',
      title: 'Step Inside Your Clean Virtual Courthouse',
      desc: 'Your workspace starts completely empty — zero demo files, zero fake dates, zero clutter. Drag and drop your first court paper, receipt, or photo anywhere on the screen to lock it in with a digital fingerprint as EX-001.',
      cc: 'CC [EN]: "You are all set. Step inside and drop your first real file whenever you are ready."',
    },
  ],
  es: [
    {
      badge: 'PASO 1 DE 3 · INICIO RÁPIDO',
      title: 'Cómo Funciona CourtForge (En Palabras Simples)',
      desc: 'Piensa en CourtForge como un archivador digital hecho para personas que se representan solas. SOLO usa los archivos que tú subes y reglas oficiales verificadas — sin bots de IA inventando datos, y cada borrador lleva el sello DRAFT — NOT FILED hasta que tú lo revises.',
      cc: 'CC [ES]: "Bienvenido. Nada entra a tu expediente si no viene de tus propios archivos y reglas verificadas."',
    },
    {
      badge: 'PASO 2 DE 3 · TU TRIBUNAL E IDIOMA',
      title: 'Elige tu Estado, Tipo de Caso e Idioma',
      desc: 'Dinos qué estado y tipo de caso tienes. CourtForge cargará solo las reglas verificadas para tu caso. Lo que no esté verificado aparecerá marcado como [NOT SOURCED] para que nunca recibas datos inventados.',
      cc: 'CC [ES]: "Elige tu estado, tu tipo de caso y tu idioma para cargar las reglas correctas."',
    },
    {
      badge: 'PASO 3 DE 3 · TODO LISTO',
      title: 'Entra a tu Tribunal Virtual Limpio',
      desc: 'Tu espacio comienza totalmente en blanco — cero archivos de prueba y cero fechas inventadas. Arrastra tu primer documento, recibo o foto a la pantalla para sellarlo con huella digital como EX-001.',
      cc: 'CC [ES]: "Todo listo. Entra y arrastra tu primer archivo real cuando quieras."',
    },
  ],
};

export const ROOM_META: Record<RoomId, { kicker: string; name_en: string; name_es: string }> = {
  binder: { kicker: 'CENTER DAIS · CASE HUB', name_en: 'The Binder (Center Hub)', name_es: 'La Carpeta (Podio Central)' },
  podium_vault: { kicker: 'INNER PODIUM I · CASE FILES', name_en: 'My Case Vault', name_es: 'Mi Bóveda de Archivos' },
  podium_discovery: { kicker: 'INNER PODIUM II · READ-ONLY REVIEW', name_en: 'Discovery & Conflicts', name_es: 'Descubrimiento y Conflictos' },
  podium_timeline: { kicker: 'INNER PODIUM III · CHRONOLOGY', name_en: 'Timeline & Facts', name_es: 'Línea de Tiempo y Hechos' },
  podium_deadlines: { kicker: 'INNER PODIUM IV · CALENDAR CLOCK', name_en: 'Deadlines & Next Step', name_es: 'Plazos y Siguiente Paso' },
  clerk: { kicker: 'OUTER ARCHWAY I · FILINGS & MOTIONS', name_en: "Clerk's Office", name_es: 'Secretaría del Tribunal' },
  judge: { kicker: 'OUTER ARCHWAY II · COURT ID & DECORUM', name_en: "Judge's Chambers", name_es: 'Despacho del Juez' },
  jury: { kicker: 'OUTER ARCHWAY III · VOIR DIRE & TRACKING', name_en: 'Jury Chambers', name_es: 'Sala del Jurado' },
  courtroom: { kicker: 'OUTER ARCHWAY IV · HEARING REHEARSAL', name_en: 'Courtroom (Hearing Hall)', name_es: 'Sala de Audiencias' },
  library: { kicker: 'OUTER ARCHWAY V · VERBATIM RULES', name_en: 'Law Library', name_es: 'Biblioteca Legal' },
  appeals: { kicker: 'OUTER ARCHWAY VI · POST-JUDGMENT', name_en: 'Appeals & Records', name_es: 'Apelaciones y Registros' },
};
