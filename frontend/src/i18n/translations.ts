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
    dock_prep: 'Map & Prep',
    dock_doors: 'Lobby',
    r_binder: '🗺️ Courthouse Map',
    r_vault: '🔐 Vault Safe',
    r_discovery: 'Discovery & Conflicts',
    r_timeline: 'Timeline',
    r_deadlines: 'Deadlines',
    r_clerk: "🪟 Clerk Window",
    r_judge: 'User Recess Office',
    r_courtroom: 'Courtroom',
    r_library: 'Law Library',
    r_appeals: 'Appeals',
    r_evidence: 'Evidence & Appeals',
    drag_hint: 'Drag to orbit · Drop files on PC in User Recess Office',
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
    dock_prep: 'Mapa y Prep.',
    dock_doors: 'Vestíbulo',
    r_binder: '🗺️ Mapa y Carpeta',
    r_vault: '🔐 Caja Fuerte',
    r_discovery: 'Descubrimiento',
    r_timeline: 'Cronología',
    r_deadlines: 'Plazos',
    r_clerk: '🪟 Ventanilla',
    r_judge: 'Oficina de Receso',
    r_courtroom: 'Sala de Audiencias',
    r_library: 'Biblioteca Legal',
    r_appeals: 'Apelaciones',
    r_evidence: 'Evidencia y Apelación',
    drag_hint: 'Arrastra para girar · Suelta archivos en tu PC en la Oficina de Receso',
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
      badge: 'STEP 1 OF 2 · WELCOME TO COURTFORGE TEXAS',
      title: 'Clerical Case Organizer & Verbatim Judicial Standards',
      desc: 'In 2 quick steps you can save your optional contact details and private vault account, then take your Plaintiff or Defendant seat in the 3D Courtroom and complete your one-time intake interview on your Recess Office Desk PC — zero legal advice, zero guessing, and automatic TRCP 21c PII masking.',
      cc: 'CC [EN]: "Welcome to CourtForge Texas. Set up your optional profile, take your seat in the 3D Courtroom, and share your facts on your Office Desk PC."',
    },
    {
      badge: 'STEP 2 OF 2 · YOUR INFO & PRIVATE VAULT',
      title: 'Your Info & Private Account Setup',
      desc: 'Enter your contact info for future Texas court signature blocks and create or sign into your private vault account. Your case facts and intake interview happen directly on your Desk PC inside the User Recess Office after your courthouse walkthrough.',
      cc: 'CC [EN]: "Set up your contact info and private vault account, then enter the 3D Courthouse to choose your seat."',
    },
  ],
  es: [
    {
      badge: 'PASO 1 DE 2 · BIENVENIDO A COURTFORGE TEXAS',
      title: 'Organizador Clerical y Estándares Judiciales Citados',
      desc: 'En 2 pasos rápidos puedes guardar tus datos de contacto y cuenta privada, luego elegir tu asiento de Demandante o Demandado en la Sala 3D y completar tu entrevista única en la PC de tu Oficina de Receso — cero asesoría legal y protección automática TRCP 21c.',
      cc: 'CC [ES]: "Bienvenido a CourtForge Texas. Configura tu perfil opcional, elige tu asiento en la Sala 3D y cuenta tus hechos en la PC de tu oficina."',
    },
    {
      badge: 'PASO 2 DE 2 · TUS DATOS Y BÓVEDA PRIVADA',
      title: 'Tus Datos y Cuenta Privada',
      desc: 'Ingresa tus datos de contacto para futuros escritos de Texas y crea o inicia sesión en tu cuenta privada. La entrevista de tus hechos ocurre directamente en la PC de tu Oficina de Receso tras el recorrido del tribunal.',
      cc: 'CC [ES]: "Configura tus datos y cuenta privada, y entra al Tribunal 3D para elegir tu asiento."',
    },
  ],
};

export const ROOM_META: Record<RoomId, { kicker: string; name_en: string; name_es: string }> = {
  binder: { kicker: 'CENTER LOBBY PODIUM · COURTHOUSE DIRECTORY & BINDER', name_en: 'Courthouse Map & Case Binder', name_es: 'Mapa del Tribunal y Carpeta' },
  podium_vault: { kicker: 'USER RECESS OFFICE · RECESSED WALL SAFE', name_en: 'Evidence Vault (Office Safe)', name_es: 'Bóveda de Pruebas (Caja Fuerte)' },
  podium_discovery: { kicker: 'STAGE 2 · PRE-HEARING REVIEW ROOM', name_en: 'Discovery & Conflicts', name_es: 'Descubrimiento y Conflictos' },
  podium_timeline: { kicker: 'STAGE 1 · CHRONOLOGY ROOM', name_en: 'Timeline', name_es: 'Línea de Tiempo' },
  podium_deadlines: { kicker: 'STAGE 1 · CALENDAR CLOCK ROOM', name_en: 'Deadlines & Next Step', name_es: 'Plazos y Siguiente Paso' },
  clerk: { kicker: 'LOBBY WINDOW · FILINGS, E-FILE & SERVICE', name_en: "Clerk's Window", name_es: 'Ventanilla de Secretaría' },
  judge: { kicker: 'STAGE 2 · PRIVATE PREP & CAPTION OFFICE', name_en: 'User Recess Office', name_es: 'Oficina de Receso' },
  courtroom: { kicker: 'STAGE 2 · HEARING HALL', name_en: 'Courtroom (Hearing Hall)', name_es: 'Sala de Audiencias' },
  library: { kicker: 'STAGE 1 · VERBATIM RULES ROOM', name_en: 'Law Library', name_es: 'Biblioteca Legal' },
  appeals: { kicker: 'STAGE 3 · POST-JUDGMENT ROOM', name_en: 'Appeals & Records', name_es: 'Apelaciones y Registros' },
};
