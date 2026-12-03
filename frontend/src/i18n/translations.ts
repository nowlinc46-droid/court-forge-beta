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
      badge: 'STEP 1 OF 3 · WORKSPACE ORIENTATION',
      title: "Strict Provenance: What CourtForge Is — and Isn't",
      desc: 'CourtForge ONLY surfaces facts extracted from your uploaded files and verified state procedural regulations. It is NOT a law firm, runs 100% deterministically with zero AI chatbot, marks unverified rules [NOT SOURCED], and stamps every draft DRAFT — NOT FILED.',
      cc: 'CC [EN]: "Welcome to your fresh workspace. Nothing enters your case record unless inferred from your uploaded files and verified state rules."',
    },
    {
      badge: 'STEP 2 OF 3 · STATE REGULATIONS & TRACK',
      title: 'Choose Your State Rules, Proceeding Track & Language',
      desc: 'Select your governing state cartridge and proceeding track below. Deadlines and procedural checks strictly follow only the verified rules for that track and jurisdiction — anything unverified stays [NOT SOURCED].',
      cc: 'CC [EN]: "Pick your state rules and proceeding track so CourtForge loads only verified procedures."',
    },
    {
      badge: 'STEP 3 OF 3 · FRESH WORKSPACE READY',
      title: 'Enter Your Blank 3-Ring Virtual Courthouse',
      desc: 'Your Case Vault starts completely clean (0 files, 0 invented dates, 0 fake conflicts). Drop your first real court document anywhere on screen to SHA-256 seal it as EX-001 and walk your case all the way through Trial Binder and Appeals.',
      cc: 'CC [EN]: "You are ready. Step inside the courthouse and drop your first real case file."',
    },
  ],
  es: [
    {
      badge: 'PASO 1 DE 3 · ORIENTACIÓN INICIAL',
      title: 'Qué es CourtForge — y qué NO es',
      desc: 'CourtForge SOLO muestra hechos extraídos de tus archivos subidos y reglas procesales verificadas de tu estado. NO es un bufete legal, funciona 100% de forma determinista sin bots de IA, y marca cada borrador DRAFT — NOT FILED.',
      cc: 'CC [ES]: "Bienvenido a tu espacio limpio. Nada entra a tu expediente sin respaldo de tus archivos y reglas estatales."',
    },
    {
      badge: 'PASO 2 DE 3 · REGLAS ESTATALES Y TIPO DE CASO',
      title: 'Elige tu Estado, Tipo de Proceso e Idioma',
      desc: 'Selecciona tu jurisdicción y tipo de proceso abajo. Los plazos y controles siguen estrictamente solo reglas verificadas — todo lo no verificado aparece como [NOT SOURCED].',
      cc: 'CC [ES]: "Elige tu estado y tipo de proceso para cargar únicamente reglas verificadas."',
    },
    {
      badge: 'PASO 3 DE 3 · TRIBUNAL LISTO',
      title: 'Entra a tu Tribunal Virtual en Blanco',
      desc: 'Tu bóveda comienza completamente limpia (0 archivos, 0 fechas inventadas, 0 conflictos falsos). Arrastra tu primer documento real para sellarlo con SHA-256 como EX-001.',
      cc: 'CC [ES]: "Todo listo. Entra a la rotonda y sube tu primer documento real."',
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
