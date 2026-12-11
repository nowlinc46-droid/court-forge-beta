/** Three.js Virtual Courthouse: Grand Rotunda Lobby + Interactive 3D Clerk's Office Interior (Track-Aware Desk & Wall Pegboard). */
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import type { CaseDetail, LanguageCode, RoomId } from '../api/client';
import type { HoverIdPayload } from '../ui/dualActionHover';
import { isDeskPcIntakeCompleted } from '../ui/deskPcIntake';
import { computeSuggestedStartRoom } from '../ui/texasStandardsChecklist';

export type ClerkStationId =
  | 'clerk_filing'
  | 'clerk_pii'
  | 'clerk_service'
  | 'clerk_receipt'
  | 'clerk_appeals'
  | 'peg_calendar'
  | 'peg_receipts'
  | 'peg_rules'
  | 'peg_map';

export type CourtroomStationId = 'bench' | 'witness_stand' | 'plaintiff_table' | 'defendant_table';
export type LawLibraryStationId = 'projection_screen' | 'draft_notebook' | 'final_notebook' | 'bookshelves' | 'templates_shelf';
export type MotionCabinetDrawerId =
  | 'early_threshold'
  | 'scheduling_case'
  | 'discovery_evidence'
  | 'dispositive_trial'
  | 'post_judgment'
  | 'companions';

interface DoorEntry {
  glowMat: THREE.MeshStandardMaterial;
  angle: number;
  group: THREE.Group;
  label: THREE.Sprite;
}

const OUTER_STATIONS: Array<{
  id: 'clerk' | 'judge' | 'courtroom' | 'library' | 'appeals';
  kind: 'window' | 'door';
  title: string;
  titleEs: string;
  sub: string;
  subEs: string;
  angle: number;
  color: number;
  hex: string;
}> = [
  {
    id: 'clerk',
    kind: 'window',
    title: "CLERK'S WINDOW",
    titleEs: 'VENTANILLA DE SECRETARÍA',
    sub: 'CLICK TO ENTER OFFICE',
    subEs: 'ENTRAR A SECRETARÍA',
    angle: -Math.PI * 0.5,
    color: 0xd4a84f,
    hex: '#f0ca78',
  },
  {
    id: 'library',
    kind: 'door',
    title: 'LAW LIBRARY',
    titleEs: 'BIBLIOTECA LEGAL',
    sub: 'BOOKS & EDU THEATER · ENTER',
    subEs: 'LIBROS Y VIDEO · ENTRAR',
    angle: 0,
    color: 0x58a6ff,
    hex: '#8cc4ff',
  },
  {
    id: 'judge',
    kind: 'door',
    title: 'USER RECESS OFFICE',
    titleEs: 'OFICINA DE RECESO',
    sub: 'PRIVATE PC · CLICK TO ENTER',
    subEs: 'PC PRIVADA · ENTRAR',
    angle: Math.PI * 0.5,
    color: 0x58a6ff,
    hex: '#8cc4ff',
  },
  {
    id: 'courtroom',
    kind: 'door',
    title: 'COURTROOM',
    titleEs: 'SALA DE AUDIENCIAS',
    sub: 'HEARING HALL · CLICK TO ENTER',
    subEs: 'SALA 3D · CLIC PARA ENTRAR',
    angle: Math.PI,
    color: 0x3fb950,
    hex: '#7ee787',
  },
];

function makeLabelTexture(title: string, subtitle: string, accent: string): { tex: THREE.CanvasTexture; w: number; h: number } {
  const c = document.createElement('canvas');
  let ctx = c.getContext('2d')!;
  const pad = 24;
  ctx.font = 'bold 40px Georgia, serif';
  const w1 = ctx.measureText(title).width;
  ctx.font = 'bold 23px monospace';
  const w2 = subtitle ? ctx.measureText(subtitle).width : 0;
  c.width = Math.ceil(Math.max(w1, w2)) + pad * 2;
  c.height = subtitle ? 112 : 80;
  ctx = c.getContext('2d')!;

  ctx.fillStyle = 'rgba(13, 18, 26, 0.92)';
  ctx.beginPath();
  ctx.roundRect(3, 3, c.width - 6, c.height - 6, 15);
  ctx.fill();
  ctx.strokeStyle = accent;
  ctx.lineWidth = 4;
  ctx.stroke();

  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.font = 'bold 38px Georgia, serif';
  ctx.fillStyle = '#f0f4f8';
  ctx.fillText(title, c.width / 2, subtitle ? 40 : c.height / 2 + 1);

  if (subtitle) {
    ctx.font = 'bold 21px monospace';
    ctx.fillStyle = accent;
    ctx.fillText(subtitle, c.width / 2, 81);
  }
  const tex = new THREE.CanvasTexture(c);
  tex.anisotropy = 4;
  return { tex, w: c.width, h: c.height };
}

function makeLabelSprite(title: string, subtitle: string, accent = '#d4a84f', scale = 0.01): THREE.Sprite {
  const { tex, w, h } = makeLabelTexture(title, subtitle, accent);
  const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, transparent: true, depthWrite: false }));
  sp.scale.set(w * scale, h * scale, 1);
  return sp;
}

/** High-resolution illuminated architectural Courthouse Floorplan texture for the Center Podium Map Table. */
function makeCourthouseMapTexture(): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = 512;
  c.height = 512;
  const ctx = c.getContext('2d')!;

  const grad = ctx.createRadialGradient(256, 256, 20, 256, 256, 256);
  grad.addColorStop(0, '#182538');
  grad.addColorStop(1, '#0b111b');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 512, 512);

  ctx.strokeStyle = '#d4a84f';
  ctx.lineWidth = 8;
  ctx.strokeRect(10, 10, 492, 492);
  ctx.strokeStyle = 'rgba(212,168,79,0.4)';
  ctx.lineWidth = 2;
  ctx.strokeRect(22, 22, 468, 468);

  ctx.fillStyle = '#f0ca78';
  ctx.font = 'bold 22px Georgia, serif';
  ctx.textAlign = 'center';
  ctx.fillText('COURTHOUSE DIRECTORY MAP', 256, 54);

  const cx = 256;
  const cy = 272;
  [162, 118, 52].forEach((r, idx) => {
    ctx.beginPath();
    ctx.arc(cx, cy, r, 0, Math.PI * 2);
    ctx.strokeStyle = idx === 0 ? '#d4a84f' : idx === 1 ? 'rgba(88,166,255,0.55)' : '#7ee787';
    ctx.lineWidth = idx === 0 ? 4 : 2;
    ctx.stroke();
  });

  const mapPoints = [
    { lbl: 'CLERK WINDOW', a: -Math.PI * 0.5, col: '#f0ca78' },
    { lbl: 'LAW LIBRARY', a: -Math.PI * 0.5 + (Math.PI * 2) / 5, col: '#7dd3fc' },
    { lbl: 'JUDGE', a: -Math.PI * 0.5 + (Math.PI * 4) / 5, col: '#7dd3fc' },
    { lbl: 'COURTROOM', a: -Math.PI * 0.5 + (Math.PI * 6) / 5, col: '#7ee787' },
    { lbl: 'APPEALS', a: -Math.PI * 0.5 + (Math.PI * 8) / 5, col: '#94a3b8' },
  ];
  mapPoints.forEach((pt) => {
    const x1 = cx + Math.cos(pt.a) * 56;
    const y1 = cy + Math.sin(pt.a) * 56;
    const x2 = cx + Math.cos(pt.a) * 155;
    const y2 = cy + Math.sin(pt.a) * 155;
    ctx.beginPath();
    ctx.moveTo(x1, y1);
    ctx.lineTo(x2, y2);
    ctx.strokeStyle = 'rgba(212,168,79,0.35)';
    ctx.lineWidth = 2;
    ctx.stroke();

    ctx.beginPath();
    ctx.arc(x2, y2, 10, 0, Math.PI * 2);
    ctx.fillStyle = pt.col;
    ctx.fill();

    const lx = cx + Math.cos(pt.a) * 188;
    const ly = cy + Math.sin(pt.a) * 188;
    ctx.fillStyle = '#e6edf3';
    ctx.font = 'bold 13px monospace';
    ctx.fillText(pt.lbl, Math.max(70, Math.min(442, lx)), Math.max(82, Math.min(476, ly + 4)));
  });

  ctx.beginPath();
  ctx.arc(cx, cy, 18, 0, Math.PI * 2);
  ctx.fillStyle = '#d4a84f';
  ctx.fill();
  ctx.fillStyle = '#0b0f15';
  ctx.font = 'bold 14px Georgia, serif';
  ctx.fillText('CF', cx, cy + 5);

  ctx.fillStyle = '#7ee787';
  ctx.font = 'bold 13px monospace';
  ctx.fillText('YOU ARE HERE · CLICK MAP', cx, cy + 36);

  const tex = new THREE.CanvasTexture(c);
  tex.anisotropy = 4;
  return tex;
}

/** Perforated wooden/slate wall pegboard texture for the Clerk's Office wall. */
function makePegboardTexture(): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = 512;
  c.height = 256;
  const ctx = c.getContext('2d')!;
  ctx.fillStyle = '#1b2432';
  ctx.fillRect(0, 0, 512, 256);
  ctx.strokeStyle = '#d4a84f';
  ctx.lineWidth = 6;
  ctx.strokeRect(4, 4, 504, 248);

  // Subtle pegboard holes grid
  ctx.fillStyle = '#0c1119';
  for (let x = 22; x < 496; x += 20) {
    for (let y = 24; y < 238; y += 20) {
      ctx.beginPath();
      ctx.arc(x, y, 2.4, 0, Math.PI * 2);
      ctx.fill();
    }
  }
  const tex = new THREE.CanvasTexture(c);
  tex.anisotropy = 4;
  return tex;
}

/** Live clickable Wall Calendar canvas texture displaying the case's next statutory deadline! */
function makeWallCalendarTexture(caseData: CaseDetail | null): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = 280;
  c.height = 240;
  const ctx = c.getContext('2d')!;

  ctx.fillStyle = '#f8fafc';
  ctx.fillRect(0, 0, 280, 240);
  // Crimson calendar header band
  ctx.fillStyle = '#b42318';
  ctx.fillRect(0, 0, 280, 52);

  ctx.fillStyle = '#fff';
  ctx.font = 'bold 20px Georgia, serif';
  ctx.textAlign = 'center';
  ctx.fillText('COURT CALENDAR', 140, 33);

  // Mini calendar grid
  ctx.fillStyle = '#334155';
  ctx.font = 'bold 12px monospace';
  const days = ['S', 'M', 'T', 'W', 'T', 'F', 'S'];
  days.forEach((d, i) => ctx.fillText(d, 28 + i * 37, 74));

  const primary = caseData?.truth?.primary_deadline;
  const highlightDay = primary?.due_date_iso ? Number(primary.due_date_iso.slice(-2)) || 15 : 15;

  let dayNum = 1;
  for (let row = 0; row < 4; row++) {
    for (let col = 0; col < 7; col++) {
      const x = 28 + col * 37;
      const y = 98 + row * 24;
      if (dayNum === highlightDay) {
        ctx.fillStyle = '#d4a84f';
        ctx.beginPath();
        ctx.arc(x, y - 4, 11, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = '#0b0f15';
      } else {
        ctx.fillStyle = '#1e293b';
      }
      ctx.font = 'bold 12px monospace';
      ctx.fillText(String(dayNum), x, y);
      dayNum++;
    }
  }

  // Bottom next-deadline strip
  ctx.fillStyle = '#0f172a';
  ctx.fillRect(8, 190, 264, 42);
  ctx.fillStyle = '#f0ca78';
  ctx.font = 'bold 12px monospace';
  const dlText = primary ? primary.display_label.slice(0, 32) : 'CLICK TO VIEW DEADLINES';
  ctx.fillText(dlText, 140, 215);

  const tex = new THREE.CanvasTexture(c);
  tex.anisotropy = 4;
  return tex;
}

/** High-res texture for an upright folder inside the Standing Stepped File Divider.
 *  Top exposed header band shows the large crisp clickable title + status; lower body is executive folder stock. */
function makeSteppedFolderTexture(
  accent: string,
  icon: string,
  title: string,
  subtitle: string,
  totalHeightUnits: number,
): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = 512;
  c.height = Math.round(totalHeightUnits * 200);
  const ctx = c.getContext('2d')!;

  // Warm dark-slate executive folder card stock
  ctx.fillStyle = '#152030';
  ctx.fillRect(0, 0, c.width, c.height);

  // Exposed stepped top band sized cleanly for true letter-paper proportions
  const bandH = Math.min(126, Math.round(c.height * 0.58));
  ctx.fillStyle = '#0c131f';
  ctx.fillRect(0, 0, c.width, bandH);

  // Colored top accent bar + folder tab border
  ctx.fillStyle = accent;
  ctx.fillRect(0, 0, c.width, 14);
  ctx.strokeStyle = accent;
  ctx.lineWidth = 5;
  ctx.strokeRect(3, 3, c.width - 6, c.height - 6);

  // Divider line below title strip
  ctx.fillStyle = 'rgba(212, 168, 79, 0.35)';
  ctx.fillRect(14, bandH - 2, c.width - 28, 2);

  // Extra-crisp bold title on the exposed stepped header (legible at true sheet-of-paper scale)
  ctx.textAlign = 'left';
  ctx.textBaseline = 'middle';
  ctx.font = '34px sans-serif';
  ctx.fillText(icon, 16, 52);

  ctx.fillStyle = '#f8fafc';
  ctx.font = 'bold 34px Georgia, serif';
  ctx.fillText(title, 62, 50);

  ctx.fillStyle = accent;
  ctx.font = 'bold 21px monospace';
  ctx.fillText(subtitle, 62, 94);

  // Subtle decorative folder lines on lower body (mostly visible on front folder)
  if (c.height > bandH + 40) {
    ctx.fillStyle = 'rgba(148, 163, 184, 0.14)';
    ctx.fillRect(28, bandH + 22, c.width - 56, 6);
    ctx.fillRect(28, bandH + 40, c.width - 140, 6);
  }

  const tex = new THREE.CanvasTexture(c);
  tex.anisotropy = 4;
  return tex;
}

/** Crisp pinned utility card texture for pegboard items. */
function makePegCardTexture(accent: string, icon: string, title: string, line2: string): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = 260;
  c.height = 190;
  const ctx = c.getContext('2d')!;
  ctx.fillStyle = '#101824';
  ctx.fillRect(0, 0, 260, 190);
  ctx.strokeStyle = accent;
  ctx.lineWidth = 6;
  ctx.strokeRect(4, 4, 252, 182);

  // Brass pin head at top
  ctx.beginPath();
  ctx.arc(130, 22, 9, 0, Math.PI * 2);
  ctx.fillStyle = '#f0ca78';
  ctx.fill();

  ctx.textAlign = 'center';
  ctx.font = '38px sans-serif';
  ctx.fillText(icon, 130, 82);
  ctx.fillStyle = '#f1f5f9';
  ctx.font = 'bold 20px Georgia, serif';
  ctx.fillText(title, 130, 126);
  ctx.fillStyle = accent;
  ctx.font = 'bold 14px monospace';
  ctx.fillText(line2.slice(0, 26), 130, 158);

  const tex = new THREE.CanvasTexture(c);
  tex.anisotropy = 4;
  return tex;
}

function makeRecessPcScreenTexture(
  caseData: CaseDetail | null,
  isDragHover: boolean,
  lang: LanguageCode,
): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = 1024;
  c.height = 580;
  const ctx = c.getContext('2d')!;
  const es = lang === 'es';
  const sealedCount = caseData?.truth?.counts?.evidence_sealed ?? 0;
  const caseNum =
    caseData?.case_number && !caseData.case_number.includes('[MISSING:')
      ? caseData.case_number
      : es
        ? 'Caso Nuevo'
        : 'Active Case';

  // Calm dark OS desktop background
  const bg = ctx.createLinearGradient(0, 0, 1024, 580);
  if (isDragHover) {
    bg.addColorStop(0, '#09241b');
    bg.addColorStop(1, '#0d3225');
  } else {
    bg.addColorStop(0, '#0d1522');
    bg.addColorStop(1, '#142033');
  }
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, 1024, 580);

  // Subtle top OS title bar
  ctx.fillStyle = isDragHover ? '#103b2c' : '#182438';
  ctx.fillRect(0, 0, 1024, 58);
  ctx.fillStyle = isDragHover ? '#3fb950' : '#d4a84f';
  ctx.fillRect(0, 56, 1024, 3);

  // Window control dots
  ['#f87171', '#fbbf24', '#4ade80'].forEach((dotCol, i) => {
    ctx.beginPath();
    ctx.arc(34 + i * 24, 29, 7, 0, Math.PI * 2);
    ctx.fillStyle = dotCol;
    ctx.fill();
  });

  ctx.textAlign = 'left';
  ctx.fillStyle = '#e6edf3';
  ctx.font = 'bold 20px sans-serif';
  ctx.fillText(es ? 'PC DE OFICINA DE RECESO · CENTRO DE ARCHIVOS' : 'USER RECESS PC · PRIVATE FILE HUB', 124, 36);

  ctx.textAlign = 'right';
  ctx.fillStyle = isDragHover ? '#7ee787' : '#7dd3fc';
  ctx.font = 'bold 17px monospace';
  ctx.fillText(es ? 'LECTURA AUTO' : 'AUTO-READ INTAKE', 992, 35);

  // Main centered Drag-and-Drop target panel
  const boxX = 88;
  const boxY = 98;
  const boxW = 848;
  const boxH = 374;
  ctx.fillStyle = isDragHover ? 'rgba(63, 185, 80, 0.22)' : 'rgba(15, 25, 42, 0.78)';
  ctx.fillRect(boxX, boxY, boxW, boxH);
  ctx.save();
  ctx.strokeStyle = isDragHover ? '#7ee787' : '#58a6ff';
  ctx.lineWidth = isDragHover ? 6 : 4;
  ctx.setLineDash([18, 12]);
  ctx.strokeRect(boxX, boxY, boxW, boxH);
  ctx.restore();

  const needsOneTimeIntake = Boolean(caseData && !isDeskPcIntakeCompleted(caseData.id, caseData));
  const startCue = computeSuggestedStartRoom(caseData);

  ctx.textAlign = 'center';
  ctx.font = '68px sans-serif';
  ctx.fillText(isDragHover ? '📥' : needsOneTimeIntake ? '🎙️' : '🖥️', 512, 206);

  ctx.fillStyle = isDragHover ? '#86efac' : needsOneTimeIntake ? '#f4cf82' : '#ffffff';
  ctx.font = 'bold 38px Georgia, serif';
  ctx.fillText(
    isDragHover
      ? es
        ? 'SUELTA AQUÍ PARA SELLAR EN TU PC'
        : 'RELEASE TO SEAL ON YOUR PC'
      : needsOneTimeIntake
        ? es
          ? 'ENTREVISTA INICIAL DE UN SOLO USO'
          : 'ONE-TIME CASE INTAKE INTERVIEW'
        : es
          ? 'ARRASTRA Y SUELTA ARCHIVOS AQUÍ'
          : 'DRAG & DROP CASE FILES HERE',
    512,
    278,
  );

  ctx.fillStyle = isDragHover ? '#dcfce7' : '#b6c5d8';
  ctx.font = '21px sans-serif';
  ctx.fillText(
    isDragHover
      ? es
        ? 'Sellado automático en Caja Fuerte · Lee fechas y datos'
        : 'Auto-sealing into Wall Safe · Reads dates, amounts & caption'
      : needsOneTimeIntake
        ? es
          ? 'Habla o escribe los hechos una vez · Luego esta PC es tu centro de archivos'
          : 'Speak or type your facts once · Permanently becomes your Drop Hub after'
        : es
          ? 'PDF · Fotos · Correos · Recibos · Audio · Alimenta todo el tribunal'
          : 'PDF · Photos · Emails · Receipts · Audio · Feeds Everything Downstream',
    512,
    326,
  );

  // Click-to-browse / start-intake pill inside screen
  const pillW = 430;
  const pillH = 54;
  const pillX = 512 - pillW / 2;
  const pillY = 366;
  ctx.fillStyle = isDragHover ? '#2ea043' : needsOneTimeIntake ? '#3fb950' : '#d4a84f';
  ctx.fillRect(pillX, pillY, pillW, pillH);
  ctx.fillStyle = '#0d131d';
  ctx.font = 'bold 21px sans-serif';
  ctx.fillText(
    isDragHover
      ? es
        ? '✓ LISTO PARA RECIBIR'
        : '✓ READY TO RECEIVE'
      : needsOneTimeIntake
        ? es
          ? '🎙️ Clic en pantalla · Iniciar Entrevista'
          : '🎙️ Click Monitor · Start Intake Interview'
        : es
          ? '📂 Haz clic en la pantalla para elegir'
          : '📂 Click Monitor to Browse & Seal Files',
    512,
    401,
  );

  // Bottom OS taskbar
  ctx.fillStyle = '#0a1019';
  ctx.fillRect(0, 514, 1024, 66);
  ctx.fillStyle = '#243247';
  ctx.fillRect(0, 514, 1024, 2);

  ctx.textAlign = 'left';
  ctx.fillStyle = '#f0ca78';
  ctx.font = 'bold 18px monospace';
  ctx.fillText(
    es
      ? `← CAJA FUERTE: ${sealedCount} ARCHIVOS`
      : `← SAFE: ${sealedCount} ${sealedCount === 1 ? 'FILE' : 'FILES'} · ${startCue.shortMonitorLine}`,
    28,
    555,
  );

  ctx.textAlign = 'right';
  ctx.fillStyle = '#9fb0c6';
  ctx.font = 'bold 18px monospace';
  ctx.fillText(`${es ? 'CASO' : 'CASE'}: ${caseNum.slice(0, 22)}`, 994, 554);

  const tex = new THREE.CanvasTexture(c);
  tex.anisotropy = 4;
  return tex;
}

function makeRecessVaultScreenTexture(
  caseData: CaseDetail | null,
  lang: LanguageCode,
): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = 512;
  c.height = 300;
  const ctx = c.getContext('2d')!;
  const es = lang === 'es';
  const items = caseData?.evidence_items || [];
  const sealedCount = caseData?.truth?.counts?.evidence_sealed ?? items.length;
  const badHashCount = items.filter((e) => !e.hash_verified).length;
  const pendingMedia = items.filter(
    (e) =>
      (e.mime_type.startsWith('audio/') ||
        e.mime_type.startsWith('video/') ||
        e.mime_type.startsWith('image/')) &&
      !e.linked_transcript_bates,
  ).length;

  // Recessed dark steel digital safe display
  const bg = ctx.createLinearGradient(0, 0, 0, 300);
  bg.addColorStop(0, '#0a121c');
  bg.addColorStop(1, '#101b29');
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, 512, 300);

  // Brass header bar
  ctx.fillStyle = '#182436';
  ctx.fillRect(0, 0, 512, 54);
  ctx.fillStyle = '#d4a84f';
  ctx.fillRect(0, 52, 512, 4);

  ctx.textAlign = 'center';
  ctx.fillStyle = '#f0ca78';
  ctx.font = 'bold 24px Georgia, serif';
  ctx.fillText(es ? '🔐 BÓVEDA DE PRUEBAS' : '🔐 EVIDENCE VAULT', 256, 36);

  // Big live sealed file counter
  ctx.fillStyle = '#ffffff';
  ctx.font = 'bold 58px monospace';
  ctx.fillText(`${sealedCount}`, 256, 126);

  ctx.fillStyle = '#9fb0c6';
  ctx.font = 'bold 17px sans-serif';
  ctx.fillText(
    es
      ? sealedCount === 1
        ? 'ARCHIVO SELLADO · TRCP 21c'
        : 'ARCHIVOS SELLADOS · TRCP 21c'
      : sealedCount === 1
        ? 'SEALED EXHIBIT · TX TRCP 21c'
        : 'SEALED EXHIBITS · TX TRCP 21c',
    256,
    156,
  );

  // Chain-of-Custody seal status pill
  const ok = badHashCount === 0;
  ctx.fillStyle = ok ? 'rgba(63, 185, 80, 0.20)' : 'rgba(248, 81, 73, 0.24)';
  ctx.fillRect(42, 174, 428, 44);
  ctx.strokeStyle = ok ? '#4ade80' : '#f85149';
  ctx.lineWidth = 2.5;
  ctx.strokeRect(42, 174, 428, 44);
  ctx.fillStyle = ok ? '#86efac' : '#fca5a5';
  ctx.font = 'bold 19px monospace';
  ctx.fillText(
    ok
      ? es
        ? '✓ SELLADO · ARCHIVOS INTACTOS'
        : '✓ SAFE SEAL VERIFIED'
      : `⚠ ${badHashCount} FILE INTEGRITY ALERT`,
    256,
    203,
  );

  // Sub-status + click prompt
  ctx.fillStyle = pendingMedia > 0 ? '#fbbf24' : '#7dd3fc';
  ctx.font = 'bold 15px sans-serif';
  ctx.fillText(
    pendingMedia > 0
      ? es
        ? `${pendingMedia} medio(s) por transcribir/OCR · Clic para abrir`
        : `${pendingMedia} media item(s) ready for OCR/Transcribe`
      : es
        ? 'Originales · Plan de Admisibilidad · Archivo .zip'
        : 'Originals · Admissibility Plan · Archive .zip',
    256,
    248,
  );

  ctx.fillStyle = '#f0ca78';
  ctx.font = 'bold 16px sans-serif';
  ctx.fillText(es ? 'HAZ CLIC EN LA CAJA FUERTE →' : 'CLICK SAFE TO OPEN VAULT →', 256, 280);

  const tex = new THREE.CanvasTexture(c);
  tex.anisotropy = 4;
  return tex;
}

function makeBookshelfBayTexture(seed: number): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = 512;
  c.height = 768;
  const ctx = c.getContext('2d')!;

  // Deterministic pseudo-random helper so shelves stay crisp & consistent
  let s = (seed * 9301 + 49297) % 233280;
  const rand = (): number => {
    s = (s * 9301 + 49297) % 233280;
    return s / 233280;
  };

  // Deep recessed walnut bookcase interior backing
  ctx.fillStyle = '#1b110b';
  ctx.fillRect(0, 0, 512, 768);

  const palette = [
    '#6b1d24', // burgundy buckram
    '#7c2d23', // crimson law reporter
    '#1e3552', // navy statute volume
    '#1c4532', // forest green digest
    '#7c582b', // tan sheepskin
    '#3b2820', // dark espresso leather
    '#4a2c38', // plum leather
    '#2a3d45', // slate cloth
    '#8b6938', // ochre binding
  ];

  const shelfCount = 6;
  const shelfSpacing = 768 / shelfCount;
  const plankH = 14;

  for (let row = 0; row < shelfCount; row++) {
    const shelfBottom = (row + 1) * shelfSpacing - plankH;
    const shelfTop = row * shelfSpacing + 8;
    const maxBookH = shelfBottom - shelfTop - 8;

    // Subtle recessed back-shadow gradient per shelf bay
    const shGrad = ctx.createLinearGradient(0, shelfTop, 0, shelfBottom);
    shGrad.addColorStop(0, '#120a06');
    shGrad.addColorStop(0.45, '#1f130c');
    shGrad.addColorStop(1, '#140c07');
    ctx.fillStyle = shGrad;
    ctx.fillRect(8, shelfTop, 496, shelfBottom - shelfTop);

    // Fill row with individual varied law books (pure visual spines — ZERO text)
    let x = 14;
    while (x < 488) {
      // Occasional tiny natural gap
      if (rand() < 0.06) {
        x += 8 + Math.floor(rand() * 14);
        continue;
      }
      const bw = 16 + Math.floor(rand() * 20);
      if (x + bw > 496) break;
      const bh = Math.floor(maxBookH * (0.72 + rand() * 0.25));
      const by = shelfBottom - bh;
      const col = palette[Math.floor(rand() * palette.length)];

      // Book spine body with subtle horizontal cylindrical shading
      const bGrad = ctx.createLinearGradient(x, by, x + bw, by);
      bGrad.addColorStop(0, 'rgba(0,0,0,0.34)');
      bGrad.addColorStop(0.28, 'rgba(255,255,255,0.10)');
      bGrad.addColorStop(0.82, 'rgba(0,0,0,0.06)');
      bGrad.addColorStop(1, 'rgba(0,0,0,0.42)');
      ctx.fillStyle = col;
      ctx.fillRect(x, by, bw, bh);
      ctx.fillStyle = bGrad;
      ctx.fillRect(x, by, bw, bh);

      // Decorative gold/brass spine bands (pure geometric lines, zero text)
      ctx.fillStyle = rand() < 0.72 ? 'rgba(218, 178, 92, 0.78)' : 'rgba(205, 195, 175, 0.45)';
      ctx.fillRect(x + 2, by + 10, bw - 4, 2);
      ctx.fillRect(x + 2, by + 16, bw - 4, 2);
      if (rand() < 0.65) {
        ctx.fillRect(x + 2, by + bh - 16, bw - 4, 2);
      }
      if (rand() < 0.45) {
        // Subtle darker contrast title block (solid color band, zero text)
        ctx.fillStyle = 'rgba(12, 16, 22, 0.48)';
        ctx.fillRect(x + 2, by + 22, bw - 4, Math.min(18, Math.floor(bh * 0.22)));
      }

      x += bw + 1;
    }

    // Walnut wooden shelf plank
    const plankGrad = ctx.createLinearGradient(0, shelfBottom, 0, shelfBottom + plankH);
    plankGrad.addColorStop(0, '#5a3924');
    plankGrad.addColorStop(0.55, '#422818');
    plankGrad.addColorStop(1, '#26160d');
    ctx.fillStyle = plankGrad;
    ctx.fillRect(0, shelfBottom, 512, plankH);
  }

  // Side vertical frame strips
  ctx.fillStyle = '#382215';
  ctx.fillRect(0, 0, 10, 768);
  ctx.fillRect(502, 0, 10, 768);

  const tex = new THREE.CanvasTexture(c);
  tex.anisotropy = 4;
  return tex;
}

function makeBrassWallPlaqueTexture(label: string): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = 1024;
  c.height = 220;
  const ctx = c.getContext('2d')!;

  // Rich brushed dark-bronze / walnut-black engraved plaque body
  const bg = ctx.createLinearGradient(0, 0, c.width, c.height);
  bg.addColorStop(0, '#181410');
  bg.addColorStop(0.5, '#251e16');
  bg.addColorStop(1, '#14100d');
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, c.width, c.height);

  // Outer & inner beveled engraved brass border
  ctx.strokeStyle = '#e5be6c';
  ctx.lineWidth = 10;
  ctx.strokeRect(10, 10, c.width - 20, c.height - 20);
  ctx.strokeStyle = 'rgba(220, 178, 90, 0.55)';
  ctx.lineWidth = 3;
  ctx.strokeRect(26, 26, c.width - 52, c.height - 52);

  // 4 corner brass mounting rosettes
  const bolts = [
    [48, 48],
    [c.width - 48, 48],
    [48, c.height - 48],
    [c.width - 48, c.height - 48],
  ];
  for (const [bx, by] of bolts) {
    ctx.beginPath();
    ctx.arc(bx, by, 10, 0, Math.PI * 2);
    ctx.fillStyle = '#dcb25a';
    ctx.fill();
    ctx.beginPath();
    ctx.arc(bx - 2, by - 2, 4, 0, Math.PI * 2);
    ctx.fillStyle = '#fff1c9';
    ctx.fill();
  }

  // Classic engraved courthouse brass lettering
  ctx.fillStyle = '#f6dfb0';
  ctx.font = '700 66px Georgia, "Times New Roman", serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(label, c.width / 2, c.height / 2 + 2);

  const tex = new THREE.CanvasTexture(c);
  tex.anisotropy = 4;
  return tex;
}

function makeDrawerIndexCardTexture(code: string, subtitle: string): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = 512;
  c.height = 176;
  const ctx = c.getContext('2d')!;

  // Warm cream archival index card
  ctx.fillStyle = '#f5ecd9';
  ctx.fillRect(0, 0, c.width, c.height);

  // Subtle horizontal archival rule line
  ctx.strokeStyle = 'rgba(130, 82, 42, 0.35)';
  ctx.lineWidth = 3;
  ctx.strokeRect(8, 8, c.width - 16, c.height - 16);

  // Top bold stage header
  ctx.fillStyle = '#7f1d1d';
  ctx.font = '800 54px "Segoe UI", system-ui, sans-serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(code, c.width / 2, 64);

  // Subtitle
  ctx.fillStyle = '#1e293b';
  ctx.font = '700 34px "Segoe UI", system-ui, sans-serif';
  ctx.fillText(subtitle, c.width / 2, 126);

  const tex = new THREE.CanvasTexture(c);
  tex.anisotropy = 4;
  return tex;
}

function makeBookcaseSignPlaqueTexture(
  title: string,
  subtitle: string,
  accentHex: string,
): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = 1024;
  c.height = 144;
  const ctx = c.getContext('2d')!;

  ctx.fillStyle = '#121822';
  ctx.fillRect(0, 0, c.width, c.height);

  // Brass double frame
  ctx.strokeStyle = '#dcb25a';
  ctx.lineWidth = 6;
  ctx.strokeRect(6, 6, c.width - 12, c.height - 12);
  ctx.strokeStyle = accentHex;
  ctx.lineWidth = 2.5;
  ctx.strokeRect(16, 16, c.width - 32, c.height - 32);

  ctx.fillStyle = '#f8e6bd';
  ctx.font = '800 38px "Segoe UI", system-ui, sans-serif';
  ctx.textAlign = 'center';
  ctx.fillText(title, c.width / 2, 70);

  ctx.fillStyle = accentHex;
  ctx.font = '700 21px "Segoe UI", system-ui, sans-serif';
  ctx.fillText(subtitle, c.width / 2, 110);

  const tex = new THREE.CanvasTexture(c);
  tex.anisotropy = 4;
  return tex;
}

function makeLibraryProjectionScreenTexture(): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = 1280;
  c.height = 720;
  const ctx = c.getContext('2d')!;

  // Soft projector-lit cinema canvas gradient
  const bg = ctx.createRadialGradient(640, 340, 60, 640, 360, 740);
  bg.addColorStop(0, '#18263b');
  bg.addColorStop(0.55, '#101928');
  bg.addColorStop(1, '#080d16');
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, 1280, 720);

  // Subtle architectural cinema border
  ctx.strokeStyle = 'rgba(212, 168, 79, 0.42)';
  ctx.lineWidth = 4;
  ctx.strokeRect(32, 32, 1216, 656);

  // Top badge
  ctx.textAlign = 'center';
  ctx.fillStyle = '#f0ca78';
  ctx.font = 'bold 24px sans-serif';
  ctx.fillText('LAW LIBRARY · PRO SE EDUCATIONAL VIDEO THEATER', 640, 114);

  // Center luminous play medallion
  ctx.beginPath();
  ctx.arc(640, 328, 92, 0, Math.PI * 2);
  ctx.fillStyle = 'rgba(212, 168, 79, 0.16)';
  ctx.fill();
  ctx.lineWidth = 5;
  ctx.strokeStyle = '#f0ca78';
  ctx.stroke();

  // Play triangle
  ctx.beginPath();
  ctx.moveTo(614, 282);
  ctx.lineTo(614, 374);
  ctx.lineTo(692, 328);
  ctx.closePath();
  ctx.fillStyle = '#f4cf82';
  ctx.fill();

  // Clear prompt below play button
  ctx.fillStyle = '#ffffff';
  ctx.font = 'bold 42px Georgia, serif';
  ctx.fillText('Click Screen to Watch Edu Videos', 640, 494);

  ctx.fillStyle = '#9fb0c6';
  ctx.font = '25px sans-serif';
  ctx.fillText('Short Plain-Language Visual Guides · Closed Captions · EN / ES · Non-UPL', 640, 548);

  // Subtle module chips along bottom
  const chips = ['1. Filing Basics', '2. Hide Private Info', '3. Send Their Copy', '4. Fee Help & Receipt'];
  const chipW = 258;
  const gap = 18;
  const totalW = chips.length * chipW + (chips.length - 1) * gap;
  const startX = (1280 - totalW) / 2;
  chips.forEach((lbl, idx) => {
    const cx = startX + idx * (chipW + gap);
    ctx.fillStyle = 'rgba(255, 255, 255, 0.06)';
    ctx.fillRect(cx, 596, chipW, 50);
    ctx.strokeStyle = 'rgba(212, 168, 79, 0.35)';
    ctx.lineWidth = 2;
    ctx.strokeRect(cx, 596, chipW, 50);
    ctx.fillStyle = '#e6edf3';
    ctx.font = 'bold 19px sans-serif';
    ctx.fillText(lbl, cx + chipW / 2, 628);
  });

  const tex = new THREE.CanvasTexture(c);
  tex.anisotropy = 4;
  return tex;
}

function makeRecessBinderCoverTexture(caseData: CaseDetail | null, lang: LanguageCode): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = 512;
  c.height = 640;
  const ctx = c.getContext('2d')!;
  const es = lang === 'es';

  const sealed = caseData?.truth?.counts?.evidence_sealed ?? 0;
  const gaps = caseData?.matrix_summary?.counts?.referenced_evidence_gaps ?? 0;
  const clusters = caseData?.matrix_summary?.counts?.word_group_clusters ?? 0;

  // Deep navy leather hardcover gradient
  const bg = ctx.createLinearGradient(0, 0, 512, 640);
  bg.addColorStop(0, '#132036');
  bg.addColorStop(1, '#0c1524');
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, 512, 640);

  // Brass spine strip on left
  ctx.fillStyle = '#c89e48';
  ctx.fillRect(0, 0, 34, 640);
  ctx.fillStyle = '#8b6928';
  ctx.fillRect(34, 0, 6, 640);

  // Gold-tooled border frame
  ctx.strokeStyle = '#e5be6a';
  ctx.lineWidth = 4;
  ctx.strokeRect(58, 34, 420, 572);
  ctx.strokeStyle = 'rgba(229, 190, 106, 0.35)';
  ctx.lineWidth = 2;
  ctx.strokeRect(72, 48, 392, 544);

  // Title header
  ctx.textAlign = 'center';
  ctx.fillStyle = '#f4cf82';
  ctx.font = 'bold 34px Georgia, serif';
  ctx.fillText(es ? 'CARPETA MATRIZ' : 'MATRIX BINDER', 268, 126);

  ctx.fillStyle = '#93c5fd';
  ctx.font = 'bold 19px monospace';
  ctx.fillText(es ? 'ÍNDICE GRAFO OBSIDIAN' : 'OBSIDIAN MATRIX PLOT', 268, 166);

  // Decorative mini constellation node-and-link diagram on the binder cover
  const pts: Array<[number, number, string, number]> = [
    [268, 312, '#4ade80', 16],
    [164, 246, '#f0ca78', 12],
    [372, 244, '#58a6ff', 12],
    [154, 376, '#c084fc', 11],
    [382, 378, '#f87171', 12],
    [268, 424, '#38bdf8', 11],
    [268, 210, '#f59e0b', 10],
  ];
  ctx.strokeStyle = 'rgba(148, 185, 232, 0.55)';
  ctx.lineWidth = 2.5;
  for (let i = 1; i < pts.length; i++) {
    ctx.beginPath();
    ctx.moveTo(pts[0][0], pts[0][1]);
    ctx.lineTo(pts[i][0], pts[i][1]);
    ctx.stroke();
  }
  ctx.setLineDash([5, 5]);
  ctx.beginPath();
  ctx.moveTo(pts[1][0], pts[1][1]);
  ctx.lineTo(pts[3][0], pts[3][1]);
  ctx.lineTo(pts[5][0], pts[5][1]);
  ctx.lineTo(pts[4][0], pts[4][1]);
  ctx.lineTo(pts[2][0], pts[2][1]);
  ctx.stroke();
  ctx.setLineDash([]);

  for (const [px, py, col, r] of pts) {
    ctx.beginPath();
    ctx.arc(px, py, r + 5, 0, Math.PI * 2);
    ctx.fillStyle = `${col}33`;
    ctx.fill();
    ctx.beginPath();
    ctx.arc(px, py, r, 0, Math.PI * 2);
    ctx.fillStyle = col;
    ctx.fill();
  }

  // Live stats pill near bottom of cover
  ctx.fillStyle = 'rgba(212, 168, 79, 0.16)';
  ctx.fillRect(92, 474, 352, 54);
  ctx.strokeStyle = 'rgba(240, 202, 120, 0.65)';
  ctx.lineWidth = 2;
  ctx.strokeRect(92, 474, 352, 54);

  ctx.fillStyle = '#ffffff';
  ctx.font = 'bold 21px monospace';
  const statLine =
    gaps > 0
      ? `${sealed} SEALED · ${gaps} MISSING REFS`
      : `${sealed} SEALED · ${clusters} CLUSTERS`;
  ctx.fillText(statLine, 268, 509);

  ctx.fillStyle = '#7ee787';
  ctx.font = 'bold 18px sans-serif';
  ctx.fillText(es ? 'Clic para abrir Grafo Matriz' : 'Click Binder to Open Matrix Plot', 268, 566);

  const tex = new THREE.CanvasTexture(c);
  tex.anisotropy = 4;
  return tex;
}

function makeLibraryNotebookCoverTexture(
  title: string,
  sub: string,
  isFinal: boolean,
): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = 512;
  c.height = 640;
  const ctx = c.getContext('2d')!;

  const grad = ctx.createLinearGradient(0, 0, 512, 640);
  if (isFinal) {
    grad.addColorStop(0, '#0f3322');
    grad.addColorStop(1, '#194d34');
  } else {
    grad.addColorStop(0, '#4a2b14');
    grad.addColorStop(1, '#683c1c');
  }
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 512, 640);

  // Spine strip
  ctx.fillStyle = isFinal ? '#0a2418' : '#321c0d';
  ctx.fillRect(0, 0, 52, 640);

  // Embossed double gold/emerald frame
  ctx.strokeStyle = isFinal ? '#4ade80' : '#f0ca78';
  ctx.lineWidth = 8;
  ctx.strokeRect(72, 34, 412, 572);
  ctx.strokeStyle = isFinal ? 'rgba(74,222,128,0.45)' : 'rgba(240,202,120,0.45)';
  ctx.lineWidth = 2.5;
  ctx.strokeRect(86, 48, 384, 544);

  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillStyle = isFinal ? '#86efac' : '#f4cf82';
  ctx.font = 'bold 26px sans-serif';
  ctx.fillText(isFinal ? 'EFILE-READY' : 'WORKING COPY', 278, 128);

  ctx.fillStyle = '#ffffff';
  ctx.font = 'bold 72px Georgia, serif';
  ctx.fillText(title, 278, 260);

  ctx.fillStyle = isFinal ? '#4ade80' : '#f0ca78';
  ctx.fillRect(148, 326, 260, 4);

  ctx.fillStyle = '#e6edf3';
  ctx.font = 'bold 30px monospace';
  ctx.fillText(sub.slice(0, 22), 278, 398);

  ctx.fillStyle = isFinal ? '#bbf7d0' : '#fde68a';
  ctx.font = 'bold 22px sans-serif';
  ctx.fillText(isFinal ? 'VERIFIED · CLERK READY' : 'NOT IN WALL SAFE YET', 278, 492);
  ctx.fillStyle = '#cbd5e1';
  ctx.font = '20px sans-serif';
  ctx.fillText('CLICK NOTEBOOK TO OPEN', 278, 548);

  const tex = new THREE.CanvasTexture(c);
  tex.anisotropy = 4;
  return tex;
}

function makeCourtroomBenchPlaqueTexture(caseData: CaseDetail | null, lang: LanguageCode): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = 768;
  c.height = 256;
  const ctx = c.getContext('2d')!;
  const es = lang === 'es';

  const bg = ctx.createLinearGradient(0, 0, 768, 256);
  bg.addColorStop(0, '#101826');
  bg.addColorStop(1, '#1a2538');
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, 768, 256);

  ctx.strokeStyle = '#d4a84f';
  ctx.lineWidth = 6;
  ctx.strokeRect(10, 10, 748, 236);
  ctx.strokeStyle = 'rgba(212, 168, 79, 0.35)';
  ctx.lineWidth = 2;
  ctx.strokeRect(20, 20, 728, 216);

  const rawCourt = caseData?.court_name && !caseData.court_name.includes('[MISSING')
    ? caseData.court_name
    : es ? 'TRIBUNAL CIVIL DE TEXAS' : 'TEXAS CIVIL COURTROOM';
  const rawCause = caseData?.case_number && !caseData.case_number.includes('[MISSING')
    ? `CAUSE NO. ${caseData.case_number}`
    : 'TX · TRCP HEARING HALL';
  const rawJudge = caseData?.judge_name && !caseData.judge_name.includes('[MISSING')
    ? `HON. ${caseData.judge_name}`
    : es ? 'ESTRADOS DEL JUEZ · CLIC PARA EDITAR' : "JUDGE'S BENCH · CLICK TO EDIT PROFILE";

  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillStyle = '#f4cf82';
  ctx.font = 'bold 28px Georgia, serif';
  ctx.fillText(rawCourt.slice(0, 42).toUpperCase(), 384, 72);

  ctx.fillStyle = '#e6edf3';
  ctx.font = 'bold 24px monospace';
  ctx.fillText(rawCause.slice(0, 40), 384, 134);

  ctx.fillStyle = '#93c5fd';
  ctx.font = 'bold 19px sans-serif';
  ctx.fillText(rawJudge.slice(0, 48), 384, 192);

  const tex = new THREE.CanvasTexture(c);
  tex.anisotropy = 4;
  return tex;
}

function makeCourtroomTablePlacardTexture(
  label: string,
  sub: string,
  isUserSide: boolean,
): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = 512;
  c.height = 144;
  const ctx = c.getContext('2d')!;

  ctx.fillStyle = isUserSide ? '#0f231b' : '#141c28';
  ctx.fillRect(0, 0, 512, 144);
  ctx.strokeStyle = isUserSide ? '#4ade80' : '#d4a84f';
  ctx.lineWidth = 6;
  ctx.strokeRect(6, 6, 500, 132);

  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillStyle = isUserSide ? '#86efac' : '#f4cf82';
  ctx.font = 'bold 34px Georgia, serif';
  ctx.fillText(label, 256, 54);

  ctx.fillStyle = isUserSide ? '#d1fae5' : '#9fb0c6';
  ctx.font = 'bold 20px monospace';
  ctx.fillText(sub.slice(0, 34), 256, 102);

  const tex = new THREE.CanvasTexture(c);
  tex.anisotropy = 4;
  return tex;
}

export class RotundaScene {
  private readonly renderer: THREE.WebGLRenderer;
  private readonly scene: THREE.Scene;
  private readonly camera: THREE.PerspectiveCamera;
  private readonly controls: OrbitControls;
  private readonly clock = new THREE.Clock();

  private readonly lobbyGroup = new THREE.Group();
  private readonly clerkRoomGroup = new THREE.Group();
  private readonly clerkDynamicGroup = new THREE.Group();
  private readonly recessRoomGroup = new THREE.Group();
  private readonly lawLibraryGroup = new THREE.Group();
  private readonly courtroomGroup = new THREE.Group();

  private readonly lobbyPickables: THREE.Object3D[] = [];
  private clerkPickables: THREE.Object3D[] = [];
  private recessPickables: THREE.Object3D[] = [];
  private lawLibraryPickables: THREE.Object3D[] = [];
  private courtroomPickables: THREE.Object3D[] = [];
  private courtBenchPlaqueMat: THREE.MeshBasicMaterial | null = null;
  private courtPlfPlacardMat: THREE.MeshBasicMaterial | null = null;
  private courtDefPlacardMat: THREE.MeshBasicMaterial | null = null;
  private courtPlfEdgeMat: THREE.MeshStandardMaterial | null = null;
  private courtDefEdgeMat: THREE.MeshStandardMaterial | null = null;
  private recessScreenMat: THREE.MeshBasicMaterial | null = null;
  private recessVaultMat: THREE.MeshBasicMaterial | null = null;
  private recessCalendarMat: THREE.MeshBasicMaterial | null = null;
  private recessBinderMat: THREE.MeshBasicMaterial | null = null;
  private recessRimMat: THREE.MeshStandardMaterial | null = null;
  private recessDragHover = false;
  private readonly floatingGems: THREE.Mesh[] = [];
  private clerkFloatingBadges: THREE.Object3D[] = [];

  private readonly doors: Record<string, DoorEntry> = {};
  private activeScene: 'lobby' | 'clerk_office' | 'recess_office' | 'law_library' | 'courtroom' = 'lobby';
  private lang: LanguageCode = 'en';
  private lastCaseData: CaseDetail | null = null;
  private seatSelectionPending = false;
  private readonly mapTableGrp: THREE.Group;
  private readonly halo: THREE.Mesh;
  private centerLabel: THREE.Sprite;
  private readonly podiumGrp: THREE.Group;
  private camGoalPos: THREE.Vector3 | null = null;
  private camGoalTarget: THREE.Vector3 | null = null;
  private onWizardFrame: ((t: number) => void) | null = null;
  private onSelectClerkStation: ((station: ClerkStationId) => void) | null = null;
  private onSelectRecessPc: (() => void) | null = null;
  private onSelectRecessVault: (() => void) | null = null;
  private onSelectRecessCalendar: (() => void) | null = null;
  private onSelectRecessBinder: (() => void) | null = null;
  private onSelectLibraryScreen: (() => void) | null = null;
  private onSelectLawStation: ((station: LawLibraryStationId, drawerId?: MotionCabinetDrawerId) => void) | null = null;
  private onSelectCourtroomStation: ((station: CourtroomStationId) => void) | null = null;
  private motionDrawerGroups = new Map<MotionCabinetDrawerId, THREE.Group>();
  private openMotionDrawerId: MotionCabinetDrawerId | null = null;
  private lawDraftCoverMat: THREE.MeshBasicMaterial | null = null;
  private lawFinalCoverMat: THREE.MeshBasicMaterial | null = null;
  private lawDraftCount = 0;
  private lawFinalCount = 0;
  private lawTemplateCount = 0;
  private onHoverTarget: ((payload: HoverIdPayload | null, x: number, y: number) => void) | null = null;

  // Shared materials for dynamic interior rebuilds
  private readonly brassMat: THREE.MeshStandardMaterial;
  private readonly stoneLightMat: THREE.MeshStandardMaterial;
  private readonly stoneDarkMat: THREE.MeshStandardMaterial;
  private readonly woodMat: THREE.MeshStandardMaterial;

  constructor(
    container: HTMLElement,
    onSelectRoom: (room: RoomId) => void,
    onSelectClerkStation?: (station: ClerkStationId) => void,
    onSelectRecessPc?: () => void,
    onSelectRecessCalendar?: () => void,
    onSelectLibraryScreen?: () => void,
    onSelectRecessBinder?: () => void,
    onSelectRecessVault?: () => void,
  ) {
    this.onSelectClerkStation = onSelectClerkStation || null;
    this.onSelectRecessPc = onSelectRecessPc || null;
    this.onSelectRecessCalendar = onSelectRecessCalendar || null;
    this.onSelectLibraryScreen = onSelectLibraryScreen || null;
    this.onSelectRecessBinder = onSelectRecessBinder || null;
    this.onSelectRecessVault = onSelectRecessVault || null;

    this.renderer = new THREE.WebGLRenderer({ antialias: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.setSize(window.innerWidth, window.innerHeight);
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.14;
    container.appendChild(this.renderer.domElement);

    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0x0b0f15);
    this.scene.fog = new THREE.FogExp2(0x0b0f15, 0.0135);

    this.camera = new THREE.PerspectiveCamera(52, window.innerWidth / window.innerHeight, 0.1, 180);
    this.camera.position.set(0, 9.6, 16.4);

    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.target.set(0, 3.6, -2.5);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.06;
    this.controls.minDistance = 5.0;
    this.controls.maxDistance = 18.0;
    this.controls.maxPolarAngle = Math.PI * 0.48;
    this.controls.minPolarAngle = 0.22;

    // Warm courthouse lighting
    this.scene.add(new THREE.HemisphereLight(0xc2d5ec, 0x1b2433, 1.5));
    const keyLight = new THREE.DirectionalLight(0xfff4e0, 1.65);
    keyLight.position.set(16, 30, 18);
    this.scene.add(keyLight);

    const centerWarm = new THREE.PointLight(0xffd794, 100, 46, 1.4);
    centerWarm.position.set(0, 12.5, 0);
    this.scene.add(centerWarm);

    const coolFill = new THREE.DirectionalLight(0x78b7ff, 0.85);
    coolFill.position.set(-20, 16, -18);
    this.scene.add(coolFill);

    // Shared Stone, Marble, Walnut & Brass Materials
    const stoneMat = new THREE.MeshStandardMaterial({ color: 0x414f63, roughness: 0.78, metalness: 0.08 });
    this.stoneLightMat = new THREE.MeshStandardMaterial({ color: 0x56667c, roughness: 0.72, metalness: 0.12 });
    this.stoneDarkMat = new THREE.MeshStandardMaterial({ color: 0x222b38, roughness: 0.86, metalness: 0.08 });
    const floorMat = new THREE.MeshStandardMaterial({ color: 0x18202c, roughness: 0.64, metalness: 0.22 });
    this.brassMat = new THREE.MeshStandardMaterial({ color: 0xdcb25a, roughness: 0.28, metalness: 0.84 });
    const brassGlowMat = new THREE.MeshStandardMaterial({ color: 0xf4cf82, emissive: 0xd4a84f, emissiveIntensity: 0.55, roughness: 0.28, metalness: 0.72 });
    const doorWoodMat = new THREE.MeshStandardMaterial({ color: 0x2c3647, roughness: 0.56, metalness: 0.22 });
    this.woodMat = new THREE.MeshStandardMaterial({ color: 0x3b271c, roughness: 0.56, metalness: 0.14 });

    // =========================================================================
    // SCENE 1: GRAND COURTHOUSE ROTUNDA LOBBY (this.lobbyGroup)
    // =========================================================================
    const floorDisk = new THREE.Mesh(new THREE.CylinderGeometry(23.5, 24.0, 0.6, 64), floorMat);
    floorDisk.position.y = -0.3;
    this.lobbyGroup.add(floorDisk);

    [5.4, 11.4, 17.6, 21.8].forEach((r, idx) => {
      const ring = new THREE.Mesh(
        new THREE.RingGeometry(r - 0.09, r + 0.09, 72),
        new THREE.MeshBasicMaterial({ color: idx === 0 ? 0xd4a84f : 0x303c4d, side: THREE.DoubleSide }),
      );
      ring.rotation.x = -Math.PI / 2;
      ring.position.y = 0.02;
      this.lobbyGroup.add(ring);
    });

    OUTER_STATIONS.forEach((st) => {
      const a = st.angle;
      const spoke = new THREE.Mesh(
        new THREE.PlaneGeometry(0.16, 13.8),
        new THREE.MeshBasicMaterial({ color: st.id === 'clerk' ? 0x6b5830 : 0x263140, side: THREE.DoubleSide }),
      );
      spoke.rotation.x = -Math.PI / 2;
      spoke.rotation.z = -a + Math.PI / 2;
      spoke.position.set(Math.cos(a) * 12.2, 0.015, Math.sin(a) * 12.2);
      this.lobbyGroup.add(spoke);
    });

    const outerWall = new THREE.Mesh(
      new THREE.CylinderGeometry(22.6, 22.8, 13.5, 64, 1, true),
      new THREE.MeshStandardMaterial({ color: 0x232d3b, roughness: 0.88, side: THREE.BackSide }),
    );
    outerWall.position.y = 6.75;
    this.lobbyGroup.add(outerWall);

    const cornice = new THREE.Mesh(new THREE.TorusGeometry(19.6, 0.55, 12, 72), this.stoneLightMat);
    cornice.rotation.x = Math.PI / 2;
    cornice.position.y = 12.2;
    this.lobbyGroup.add(cornice);

    const brassCrown = new THREE.Mesh(new THREE.TorusGeometry(19.1, 0.11, 10, 72), this.brassMat);
    brassCrown.rotation.x = Math.PI / 2;
    brassCrown.position.y = 11.55;
    this.lobbyGroup.add(brassCrown);

    const oculus = new THREE.Mesh(new THREE.TorusGeometry(9.2, 0.22, 12, 64), brassGlowMat);
    oculus.rotation.x = Math.PI / 2;
    oculus.position.y = 15.2;
    this.lobbyGroup.add(oculus);

    // 8 symmetrical colonnade pillars framing the 4 doors cleanly (±22.5° clear on both sides of every door)
    const pillarRadius = 19.6;
    for (let i = 0; i < 8; i++) {
      const angle = -Math.PI * 0.5 + (i + 0.5) * ((Math.PI * 2) / 8);
      const pGrp = new THREE.Group();
      pGrp.position.set(Math.cos(angle) * pillarRadius, 0, Math.sin(angle) * pillarRadius);

      const plinth = new THREE.Mesh(new THREE.BoxGeometry(2.1, 0.9, 2.1), this.stoneDarkMat);
      plinth.position.y = 0.45;
      pGrp.add(plinth);

      const baseRing = new THREE.Mesh(new THREE.CylinderGeometry(0.95, 1.05, 0.45, 16), this.stoneLightMat);
      baseRing.position.y = 1.1;
      pGrp.add(baseRing);

      const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.76, 0.88, 9.8, 16), stoneMat);
      shaft.position.y = 6.2;
      pGrp.add(shaft);

      const neckBrass = new THREE.Mesh(new THREE.TorusGeometry(0.8, 0.06, 8, 24), this.brassMat);
      neckBrass.rotation.x = Math.PI / 2;
      neckBrass.position.y = 10.9;
      pGrp.add(neckBrass);

      const capital = new THREE.Mesh(new THREE.BoxGeometry(2.2, 0.65, 2.2), this.stoneLightMat);
      capital.position.y = 11.45;
      pGrp.add(capital);

      const sconce = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.75, 0.24), new THREE.MeshBasicMaterial({ color: 0xf4cf84 }));
      sconce.position.set(-Math.cos(angle) * 0.9, 6.2, -Math.sin(angle) * 0.9);
      pGrp.add(sconce);

      this.lobbyGroup.add(pGrp);
    }

    // Center Dais: Illuminated Courthouse Floorplan Map Podium
    this.podiumGrp = new THREE.Group();
    const step1 = new THREE.Mesh(new THREE.CylinderGeometry(4.6, 5.0, 0.35, 48), this.stoneDarkMat);
    step1.position.y = 0.175;
    this.podiumGrp.add(step1);

    const step2 = new THREE.Mesh(new THREE.CylinderGeometry(3.5, 3.8, 0.35, 48), stoneMat);
    step2.position.y = 0.525;
    this.podiumGrp.add(step2);

    const daisRing = new THREE.Mesh(new THREE.TorusGeometry(3.65, 0.08, 10, 48), this.brassMat);
    daisRing.rotation.x = Math.PI / 2;
    daisRing.position.y = 0.72;
    this.podiumGrp.add(daisRing);

    const pedestal = new THREE.Mesh(new THREE.CylinderGeometry(1.65, 2.05, 1.85, 32), this.stoneLightMat);
    pedestal.position.y = 1.62;
    pedestal.userData.room = 'binder';
    this.podiumGrp.add(pedestal);
    this.lobbyPickables.push(pedestal);

    const pedestalRim = new THREE.Mesh(new THREE.TorusGeometry(1.75, 0.09, 10, 40), this.brassMat);
    pedestalRim.rotation.x = Math.PI / 2;
    pedestalRim.position.y = 2.56;
    this.podiumGrp.add(pedestalRim);

    this.mapTableGrp = new THREE.Group();
    this.mapTableGrp.position.y = 3.05;

    const mapFrame = new THREE.Mesh(new THREE.BoxGeometry(3.5, 0.22, 3.5), this.brassMat);
    mapFrame.rotation.x = 0.26;
    mapFrame.userData.room = 'binder';
    this.mapTableGrp.add(mapFrame);
    this.lobbyPickables.push(mapFrame);

    const mapSurface = new THREE.Mesh(
      new THREE.PlaneGeometry(3.22, 3.22),
      new THREE.MeshBasicMaterial({ map: makeCourthouseMapTexture() }),
    );
    mapSurface.rotation.x = -Math.PI / 2 + 0.26;
    mapSurface.position.set(0, 0.13, 0.03);
    mapSurface.userData.room = 'binder';
    this.mapTableGrp.add(mapSurface);
    this.lobbyPickables.push(mapSurface);

    this.podiumGrp.add(this.mapTableGrp);

    this.halo = new THREE.Mesh(
      new THREE.TorusGeometry(2.75, 0.05, 8, 56),
      new THREE.MeshBasicMaterial({ color: 0xd4a84f, transparent: true, opacity: 0.75 }),
    );
    this.halo.rotation.x = Math.PI / 2;
    this.halo.position.y = 2.65;
    this.podiumGrp.add(this.halo);

    this.centerLabel = makeLabelSprite('COURTHOUSE MAP', 'CASE DIRECTORY & BINDER', '#f0ca78', 0.0072);
    this.centerLabel.position.y = 5.1;
    this.podiumGrp.add(this.centerLabel);
    this.lobbyGroup.add(this.podiumGrp);

    // Outer Lobby Perimeter: Clerk Window + 4 Grand Doors
    const wallRadius = 20.6;
    OUTER_STATIONS.forEach((d) => {
      const grp = new THREE.Group();
      grp.position.set(Math.cos(d.angle) * wallRadius, 0, Math.sin(d.angle) * wallRadius);
      grp.lookAt(0, 0, 0);

      const frameLeft = new THREE.Mesh(new THREE.BoxGeometry(0.75, 7.6, 0.95), this.stoneLightMat);
      frameLeft.position.set(-2.65, 3.8, 0);
      grp.add(frameLeft);
      const frameRight = frameLeft.clone();
      frameRight.position.x = 2.65;
      grp.add(frameRight);

      const lintel = new THREE.Mesh(new THREE.BoxGeometry(6.2, 0.95, 1.1), this.stoneLightMat);
      lintel.position.set(0, 7.95, 0);
      grp.add(lintel);

      if (d.kind === 'window') {
        const baseWall = new THREE.Mesh(new THREE.BoxGeometry(4.6, 3.1, 0.65), this.stoneDarkMat);
        baseWall.position.set(0, 1.55, -0.05);
        baseWall.userData.room = d.id;
        grp.add(baseWall);
        this.lobbyPickables.push(baseWall);

        const counterLedge = new THREE.Mesh(new THREE.BoxGeometry(5.2, 0.26, 1.45), this.stoneLightMat);
        counterLedge.position.set(0, 3.16, 0.35);
        counterLedge.userData.room = d.id;
        grp.add(counterLedge);
        this.lobbyPickables.push(counterLedge);

        const passTray = new THREE.Mesh(new THREE.BoxGeometry(1.4, 0.06, 0.72), this.brassMat);
        passTray.position.set(0, 3.31, 0.42);
        passTray.userData.room = d.id;
        grp.add(passTray);
        this.lobbyPickables.push(passTray);

        const windowGlass = new THREE.Mesh(
          new THREE.PlaneGeometry(4.45, 4.15),
          new THREE.MeshStandardMaterial({
            color: 0xfef3d6,
            emissive: 0xd4a84f,
            emissiveIntensity: 0.42,
            roughness: 0.25,
            metalness: 0.15,
          }),
        );
        windowGlass.position.set(0, 5.38, -0.08);
        windowGlass.userData.room = d.id;
        grp.add(windowGlass);
        this.lobbyPickables.push(windowGlass);

        [-1.65, -0.82, 0, 0.82, 1.65].forEach((bx) => {
          const bar = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.035, 4.15, 8), this.brassMat);
          bar.position.set(bx, 5.38, 0.04);
          grp.add(bar);
        });
        const transomBar = new THREE.Mesh(new THREE.BoxGeometry(4.55, 0.12, 0.14), this.brassMat);
        transomBar.position.set(0, 6.75, 0.04);
        grp.add(transomBar);

        const speakRing = new THREE.Mesh(new THREE.TorusGeometry(0.42, 0.045, 8, 24), this.brassMat);
        speakRing.position.set(0, 4.75, 0.06);
        grp.add(speakRing);
      } else {
        const mat = d.id === 'courtroom' ? this.woodMat : doorWoodMat;
        const doorSlab = new THREE.Mesh(new THREE.BoxGeometry(4.55, 7.4, 0.45), mat);
        doorSlab.position.set(0, 3.7, -0.15);
        doorSlab.userData.room = d.id;
        grp.add(doorSlab);
        this.lobbyPickables.push(doorSlab);

        const seam = new THREE.Mesh(new THREE.BoxGeometry(0.06, 7.3, 0.5), this.stoneDarkMat);
        seam.position.set(0, 3.7, -0.12);
        grp.add(seam);

        [-0.32, 0.32].forEach((hx) => {
          const handle = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 0.85, 10), this.brassMat);
          handle.position.set(hx, 3.4, 0.16);
          grp.add(handle);
        });

        const kickplate = new THREE.Mesh(new THREE.BoxGeometry(4.3, 0.55, 0.06), this.brassMat);
        kickplate.position.set(0, 0.35, 0.1);
        grp.add(kickplate);
      }

      const glowMat = new THREE.MeshStandardMaterial({
        color: d.color,
        emissive: d.color,
        emissiveIntensity: d.id === 'clerk' ? 1.35 : 0.75,
        roughness: 0.3,
      });
      const glowBar = new THREE.Mesh(new THREE.BoxGeometry(4.8, 0.22, 0.3), glowMat);
      glowBar.position.set(0, 8.6, 0.22);
      grp.add(glowBar);

      const beacon = new THREE.Mesh(new THREE.OctahedronGeometry(0.42), glowMat);
      beacon.position.set(0, 9.6, 0.4);
      beacon.userData = { room: d.id, baseY: 9.6, phase: d.angle };
      grp.add(beacon);
      this.lobbyPickables.push(beacon);
      this.floatingGems.push(beacon);

      const lbl = makeLabelSprite(d.title, d.sub, d.hex, 0.0092);
      lbl.position.set(0, 6.75, 1.05);
      grp.add(lbl);

      this.lobbyGroup.add(grp);
      this.doors[d.id] = { glowMat, angle: d.angle, group: grp, label: lbl };
    });

    this.scene.add(this.lobbyGroup);

    // =========================================================================
    // SCENE 2: 3D CLERK'S OFFICE INTERIOR (Teller Desk + Wall Pegboard)
    // =========================================================================
    this.buildClerkOfficeStaticShell(floorMat, stoneMat);
    this.clerkRoomGroup.add(this.clerkDynamicGroup);
    this.clerkRoomGroup.visible = false;
    this.scene.add(this.clerkRoomGroup);

    // =========================================================================
    // SCENE 3: 3D USER RECESS OFFICE INTERIOR (Wooden Desk + Drag-and-Drop PC)
    // =========================================================================
    this.buildRecessOfficeStaticShell(floorMat);
    this.recessRoomGroup.visible = false;
    this.scene.add(this.recessRoomGroup);

    // =========================================================================
    // SCENE 4: 3D LAW LIBRARY INTERIOR (4 Bookcase-Lined Walls + Center Table)
    // Pure architectural room — no text, no actions, no links
    // =========================================================================
    this.buildLawLibraryStaticShell();
    this.lawLibraryGroup.visible = false;
    this.scene.add(this.lawLibraryGroup);

    // =========================================================================
    // SCENE 5: 3D SKELETON COURTROOM (Judge's Bench, Witness Stand, Counsel Tables, Gallery)
    // =========================================================================
    this.buildCourtroomStaticShell();
    this.courtroomGroup.visible = false;
    this.scene.add(this.courtroomGroup);

    // Dual-Action Raycasting: Hover identifies any clickable 3D object; Click opens/enters it!
    const ray = new THREE.Raycaster();
    const ptr = new THREE.Vector2();
    let downX = 0;
    let downY = 0;
    let pointerDownActive = false;

    const getActivePickables = (): THREE.Object3D[] =>
      this.activeScene === 'clerk_office'
        ? this.clerkPickables
        : this.activeScene === 'recess_office'
          ? this.recessPickables
          : this.activeScene === 'law_library'
            ? this.lawLibraryPickables
            : this.activeScene === 'courtroom'
              ? this.courtroomPickables
              : this.lobbyPickables;

    this.renderer.domElement.addEventListener('pointerdown', (e) => {
      pointerDownActive = true;
      downX = e.clientX;
      downY = e.clientY;
      this.camGoalPos = null;
      this.camGoalTarget = null;
      this.onHoverTarget?.(null, 0, 0);
    });

    this.renderer.domElement.addEventListener('pointermove', (e) => {
      if (pointerDownActive) return;
      ptr.x = (e.clientX / window.innerWidth) * 2 - 1;
      ptr.y = -(e.clientY / window.innerHeight) * 2 + 1;
      ray.setFromCamera(ptr, this.camera);
      const hit = ray.intersectObjects(getActivePickables(), false)[0];
      if (!hit) {
        this.renderer.domElement.style.cursor = 'grab';
        this.onHoverTarget?.(null, 0, 0);
        return;
      }
      const desc = this.describe3dHoverObject(hit.object);
      if (desc) {
        this.renderer.domElement.style.cursor = 'pointer';
        this.onHoverTarget?.(desc, e.clientX, e.clientY);
      } else {
        this.renderer.domElement.style.cursor = 'grab';
        this.onHoverTarget?.(null, 0, 0);
      }
    });

    this.renderer.domElement.addEventListener('pointerleave', () => {
      pointerDownActive = false;
      this.renderer.domElement.style.cursor = 'grab';
      this.onHoverTarget?.(null, 0, 0);
    });

    this.renderer.domElement.addEventListener('pointerup', (e) => {
      pointerDownActive = false;
      if (Math.hypot(e.clientX - downX, e.clientY - downY) > 7) return;
      ptr.x = (e.clientX / window.innerWidth) * 2 - 1;
      ptr.y = -(e.clientY / window.innerHeight) * 2 + 1;
      ray.setFromCamera(ptr, this.camera);
      const hit = ray.intersectObjects(getActivePickables(), false)[0];
      if (!hit) return;
      this.onHoverTarget?.(null, 0, 0);
      if (this.activeScene === 'clerk_office' && hit.object.userData.clerkStation) {
        this.onSelectClerkStation?.(hit.object.userData.clerkStation as ClerkStationId);
      } else if (this.activeScene === 'recess_office' && hit.object.userData.recessVault) {
        this.onSelectRecessVault?.();
      } else if (this.activeScene === 'recess_office' && hit.object.userData.recessCalendar) {
        this.onSelectRecessCalendar?.();
      } else if (this.activeScene === 'recess_office' && hit.object.userData.recessBinder) {
        this.onSelectRecessBinder?.();
      } else if (this.activeScene === 'recess_office' && hit.object.userData.recessPc) {
        this.onSelectRecessPc?.();
      } else if (this.activeScene === 'law_library' && hit.object.userData.lawStation) {
        const st = hit.object.userData.lawStation as LawLibraryStationId;
        const drawerId = hit.object.userData.motionDrawer as MotionCabinetDrawerId | undefined;
        if (this.onSelectLawStation) {
          this.onSelectLawStation(st, drawerId);
        } else if (st === 'projection_screen') {
          this.onSelectLibraryScreen?.();
        }
      } else if (this.activeScene === 'law_library' && hit.object.userData.lawProjectionScreen) {
        if (this.onSelectLawStation) this.onSelectLawStation('projection_screen');
        else this.onSelectLibraryScreen?.();
      } else if (this.activeScene === 'courtroom' && hit.object.userData.courtStation) {
        this.onSelectCourtroomStation?.(hit.object.userData.courtStation as CourtroomStationId);
      } else if (hit.object.userData.room) {
        onSelectRoom(hit.object.userData.room as RoomId);
      }
    });

    window.addEventListener('resize', () => {
      this.camera.aspect = window.innerWidth / window.innerHeight;
      this.camera.updateProjectionMatrix();
      this.renderer.setSize(window.innerWidth, window.innerHeight);
    });

    this.animate();
  }

  private buildClerkOfficeStaticShell(
    floorMat: THREE.MeshStandardMaterial,
    stoneMat: THREE.MeshStandardMaterial,
  ): void {
    // Clean room floor & warm stone/walnut walls
    const roomFloor = new THREE.Mesh(new THREE.BoxGeometry(20, 0.5, 16), floorMat);
    roomFloor.position.set(0, -0.25, 0);
    this.clerkRoomGroup.add(roomFloor);

    const wallMat = new THREE.MeshStandardMaterial({ color: 0x1e2836, roughness: 0.85 });
    const backWall = new THREE.Mesh(new THREE.BoxGeometry(20, 10.5, 0.5), wallMat);
    backWall.position.set(0, 5.25, -4.4);
    this.clerkRoomGroup.add(backWall);

    // Lower walnut wainscoting on back wall
    const wainscot = new THREE.Mesh(new THREE.BoxGeometry(19.6, 2.7, 0.56), this.woodMat);
    wainscot.position.set(0, 1.35, -4.34);
    this.clerkRoomGroup.add(wainscot);

    const railTrim = new THREE.Mesh(new THREE.BoxGeometry(19.6, 0.14, 0.62), this.brassMat);
    railTrim.position.set(0, 2.74, -4.32);
    this.clerkRoomGroup.add(railTrim);

    // Side walls framing the office cleanly
    [-9.8, 9.8].forEach((wx) => {
      const side = new THREE.Mesh(new THREE.BoxGeometry(0.5, 10.5, 16), wallMat);
      side.position.set(wx, 5.25, 0);
      this.clerkRoomGroup.add(side);
    });

    // Overhead warm desk lamp bar
    const lampFixture = new THREE.Mesh(new THREE.BoxGeometry(9.6, 0.22, 0.4), this.brassMat);
    lampFixture.position.set(0, 7.6, -0.5);
    this.clerkRoomGroup.add(lampFixture);
    const deskSpot = new THREE.PointLight(0xffe4b3, 45, 22, 1.4);
    deskSpot.position.set(0, 6.8, 0.6);
    this.clerkRoomGroup.add(deskSpot);

    // ── MAIN CLERK TELLER DESK & MARBLE COUNTER (Front-and-Center Workstation) ──
    const deskBase = new THREE.Mesh(new THREE.BoxGeometry(10.6, 2.15, 2.4), this.woodMat);
    deskBase.position.set(0, 1.075, 0.4);
    this.clerkRoomGroup.add(deskBase);

    const deskKick = new THREE.Mesh(new THREE.BoxGeometry(10.65, 0.22, 2.45), this.brassMat);
    deskKick.position.set(0, 0.11, 0.4);
    this.clerkRoomGroup.add(deskKick);

    const deskTop = new THREE.Mesh(new THREE.BoxGeometry(11.1, 0.22, 2.85), this.stoneLightMat);
    deskTop.position.set(0, 2.26, 0.45);
    this.clerkRoomGroup.add(deskTop);

    const deskBrassTrim = new THREE.Mesh(new THREE.BoxGeometry(11.14, 0.06, 2.89), this.brassMat);
    deskBrassTrim.position.set(0, 2.38, 0.45);
    this.clerkRoomGroup.add(deskBrassTrim);

    // Subtle brass teller window side stanchions framing the desk ends
    [-5.3, 5.3].forEach((sx) => {
      const post = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.1, 3.6, 12), this.brassMat);
      post.position.set(sx, 4.1, 1.65);
      this.clerkRoomGroup.add(post);
      const base = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.28, 0.18, 12), stoneMat);
      base.position.set(sx, 2.44, 1.65);
      this.clerkRoomGroup.add(base);
    });

    // ── MOUNTED WALL PEGBOARD (Positioned cleanly above the desk & file divider) ──
    const pegBoard = new THREE.Mesh(
      new THREE.BoxGeometry(10.0, 2.95, 0.16),
      new THREE.MeshBasicMaterial({ map: makePegboardTexture() }),
    );
    pegBoard.position.set(0.55, 5.55, -4.05);
    this.clerkRoomGroup.add(pegBoard);
  }

  /** Rebuild ONLY the track-relevant items on the Clerk Desk + live Wall Pegboard utilities. */
  public rebuildClerkInteriorForCase(caseData: CaseDetail | null): void {
    // Clear previous dynamic meshes cleanly
    while (this.clerkDynamicGroup.children.length > 0) {
      this.clerkDynamicGroup.remove(this.clerkDynamicGroup.children[0]);
    }
    this.clerkPickables = [];
    this.clerkFloatingBadges = [];

    const es = this.lang === 'es';
    const isJudgment = Boolean(caseData?.judgment_entered);
    const isPlaintiff =
      caseData?.proceeding_type === 'civil_plaintiff' ||
      (caseData?.proceeding_type === 'business_litigation' && caseData?.party_role === 'plaintiff');
    const answerFiled = Boolean(caseData?.answer_filed);
    const piiFlags = caseData?.matrix_summary?.counts?.pii_flags_total ?? 0;
    const svcCount = caseData?.service_proofs?.length ?? 0;
    const rcCount = caseData?.filing_receipts?.length ?? 0;
    const jurisShort = caseData?.cartridge?.short || 'TX · TRCP';

    // ── 1. STANDING STEPPED FILE DIVIDER ON THE LEFT CORNER OF THE MARBLE DESK ──
    const deskItems: Array<{
      station: ClerkStationId;
      icon: string;
      title: string;
      sub: string;
      color: number;
      hex: string;
    }> = isJudgment
      ? [
          {
            station: 'clerk_appeals',
            icon: '📜',
            title: es ? '1. Pedir Apelación' : '1. File Appeal Notice',
            sub: es ? 'Paso Post-Fallo · Clic para Guía' : 'Post-Judgment · Click for Guide',
            color: 0xf85149,
            hex: '#ff8c82',
          },
          {
            station: 'clerk_filing',
            icon: '💵',
            title: es ? '2. Ayuda de Cuotas' : '2. Appeal Fee Help',
            sub: `${jurisShort} · Click for Guide`,
            color: 0xd4a84f,
            hex: '#f0ca78',
          },
        ]
      : isPlaintiff
        ? [
            {
              station: 'clerk_filing',
              icon: '📄',
              title: es ? '1. Iniciar Caso' : '1. Start Your Case',
              sub: answerFiled ? '✓ Sent to Court · Guide' : 'Send Claim to Court · Guide',
              color: answerFiled ? 0x3fb950 : 0xd4a84f,
              hex: answerFiled ? '#7ee787' : '#f0ca78',
            },
            {
              station: 'clerk_pii',
              icon: '🛡',
              title: es ? '2. Ocultar Datos' : '2. Hide Private Info',
              sub: piiFlags > 0 ? `${piiFlags} Auto-Hidden · Guide` : '✓ Safe to Send · Guide',
              color: piiFlags > 0 ? 0xf59e0b : 0x3fb950,
              hex: piiFlags > 0 ? '#fbbf24' : '#7ee787',
            },
            {
              station: 'clerk_service',
              icon: '✉️',
              title: es ? '3. Entregar Copia' : '3. Deliver Notice',
              sub: `${svcCount} Sent · Guide`,
              color: 0x58a6ff,
              hex: '#8cc4ff',
            },
            {
              station: 'clerk_receipt',
              icon: '🧾',
              title: es ? '4. Cuotas y Recibo' : '4. Fee Help & Receipt',
              sub: `${rcCount} Saved · Guide`,
              color: 0x3fb950,
              hex: '#7ee787',
            },
          ]
        : [
            {
              station: 'clerk_filing',
              icon: '📄',
              title: es ? '1. Presentar Escrito' : '1. File Your Pleading',
              sub: answerFiled ? '✓ Reply Filed · Guide' : 'Send to Court · Guide',
              color: answerFiled ? 0x3fb950 : 0xd4a84f,
              hex: answerFiled ? '#7ee787' : '#f0ca78',
            },
            {
              station: 'clerk_pii',
              icon: '🛡',
              title: es ? '2. Ocultar Datos' : '2. Hide Private Info',
              sub: piiFlags > 0 ? `${piiFlags} Auto-Hidden · Guide` : '✓ Safe to Send · Guide',
              color: piiFlags > 0 ? 0xf59e0b : 0x3fb950,
              hex: piiFlags > 0 ? '#fbbf24' : '#7ee787',
            },
            {
              station: 'clerk_service',
              icon: '✉️',
              title: es ? '3. Enviar su Copia' : '3. Send Their Copy',
              sub: `${svcCount} Sent · Guide`,
              color: 0x58a6ff,
              hex: '#8cc4ff',
            },
            {
              station: 'clerk_receipt',
              icon: '🧾',
              title: es ? '4. Cuotas y Recibo' : '4. Fee Help & Receipt',
              sub: `${rcCount} Saved · Guide`,
              color: 0x3fb950,
              hex: '#7ee787',
            },
          ];

    // Standing Stepped File Divider scaled to realistic letter-sheet proportions (8.5" x 11")
    // tucked cleanly onto the front-left corner of the marble desk (100% in-frame, zero overlap with wall calendar!)
    const dividerGrp = new THREE.Group();
    dividerGrp.position.set(-3.25, 2.41, 0.48);
    dividerGrp.rotation.y = 0.24;

    const folderW = 1.98;
    const baseDepth = 1.32;
    const baseTray = new THREE.Mesh(new THREE.BoxGeometry(folderW + 0.24, 0.1, baseDepth), this.woodMat);
    baseTray.position.y = 0.05;
    dividerGrp.add(baseTray);

    const baseTrim = new THREE.Mesh(new THREE.BoxGeometry(folderW + 0.28, 0.03, baseDepth + 0.04), this.brassMat);
    baseTrim.position.y = 0.11;
    dividerGrp.add(baseTrim);

    // Stepped side cheeks & brass wire rails scaled to true letter-sheet height
    const slotCount = deskItems.length;
    const zFront = 0.44;
    const zStep = 0.28;
    const baseH = 0.62;
    const hStep = 0.34;

    deskItems.forEach((item, idx) => {
      const fHeight = baseH + idx * hStep;
      const fZ = zFront - idx * zStep;

      [-folderW / 2 - 0.06, folderW / 2 + 0.06].forEach((sx) => {
        const cheek = new THREE.Mesh(new THREE.BoxGeometry(0.08, fHeight * 0.82, 0.24), this.woodMat);
        cheek.position.set(sx, 0.1 + (fHeight * 0.82) / 2, fZ);
        dividerGrp.add(cheek);
        const rail = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.035, 0.26), this.brassMat);
        rail.position.set(sx, 0.1 + fHeight * 0.82, fZ);
        dividerGrp.add(rail);
      });

      const sepBar = new THREE.Mesh(new THREE.BoxGeometry(folderW + 0.1, 0.03, 0.03), this.brassMat);
      sepBar.position.set(0, 0.1 + fHeight * 0.46, fZ + 0.12);
      dividerGrp.add(sepBar);

      const folderSlab = new THREE.Mesh(
        new THREE.BoxGeometry(folderW, fHeight, 0.08),
        new THREE.MeshStandardMaterial({ color: 0x162030, roughness: 0.55, metalness: 0.18 }),
      );
      folderSlab.position.set(0, 0.1 + fHeight / 2, fZ);
      folderSlab.userData.clerkStation = item.station;
      dividerGrp.add(folderSlab);
      this.clerkPickables.push(folderSlab);

      const faceTex = makeSteppedFolderTexture(item.hex, item.icon, item.title, item.sub, fHeight * 1.45);
      const facePlane = new THREE.Mesh(
        new THREE.PlaneGeometry(folderW - 0.03, fHeight - 0.03),
        new THREE.MeshBasicMaterial({ map: faceTex }),
      );
      facePlane.position.set(0, 0.1 + fHeight / 2, fZ + 0.045);
      facePlane.userData.clerkStation = item.station;
      dividerGrp.add(facePlane);
      this.clerkPickables.push(facePlane);

      const topTab = new THREE.Mesh(
        new THREE.BoxGeometry(folderW, 0.035, 0.09),
        new THREE.MeshStandardMaterial({
          color: item.color,
          emissive: item.color,
          emissiveIntensity: 0.55,
          roughness: 0.3,
        }),
      );
      topTab.position.set(0, 0.1 + fHeight + 0.01, fZ);
      topTab.userData.clerkStation = item.station;
      dividerGrp.add(topTab);
      this.clerkPickables.push(topTab);
    });

    const backH = baseH + (slotCount - 1) * hStep + 0.12;
    const backZ = zFront - (slotCount - 1) * zStep - 0.1;
    const backPlate = new THREE.Mesh(new THREE.BoxGeometry(folderW + 0.22, backH, 0.06), this.woodMat);
    backPlate.position.set(0, 0.1 + backH / 2, backZ);
    dividerGrp.add(backPlate);

    this.clerkDynamicGroup.add(dividerGrp);

    // Clean, calm leather-and-brass desk blotter centered across the open teller counter
    const blotter = new THREE.Mesh(
      new THREE.BoxGeometry(5.6, 0.04, 1.75),
      new THREE.MeshStandardMaterial({ color: 0x101824, roughness: 0.72, metalness: 0.12 }),
    );
    blotter.position.set(1.25, 2.41, 0.55);
    this.clerkDynamicGroup.add(blotter);
    const blotterFrame = new THREE.Mesh(new THREE.BoxGeometry(5.68, 0.025, 1.83), this.brassMat);
    blotterFrame.position.set(1.25, 2.40, 0.55);
    this.clerkDynamicGroup.add(blotterFrame);

    // ── 2. WALL PEGBOARD MISC TOOLS (Calendar relocated to User Recess Office wall!) ──
    const pegItems: Array<{
      station: ClerkStationId;
      x: number;
      w: number;
      h: number;
      tex: THREE.CanvasTexture;
    }> = [
      {
        station: 'peg_receipts',
        x: -2.15,
        w: 2.15,
        h: 1.65,
        tex: makePegCardTexture('#7ee787', '🧾', 'RECEIPT LOG', `${rcCount} ENVELOPES`),
      },
      {
        station: 'peg_rules',
        x: 0.55,
        w: 2.15,
        h: 1.65,
        tex: makePegCardTexture('#7dd3fc', '📚', 'LAW LIBRARY', `${jurisShort} RULES`),
      },
      {
        station: 'peg_map',
        x: 3.25,
        w: 2.15,
        h: 1.65,
        tex: makePegCardTexture('#f0ca78', '🗺️', 'FLOOR MAP', 'ALL ROOMS & BINDER'),
      },
    ];

    pegItems.forEach((p) => {
      const card = new THREE.Mesh(
        new THREE.BoxGeometry(p.w, p.h, 0.08),
        new THREE.MeshBasicMaterial({ map: p.tex }),
      );
      card.position.set(p.x, 5.55, -3.9);
      card.userData.clerkStation = p.station;
      this.clerkDynamicGroup.add(card);
      this.clerkPickables.push(card);
    });
  }

  private buildRecessOfficeStaticShell(floorMat: THREE.MeshStandardMaterial): void {
    const oakMat = new THREE.MeshStandardMaterial({ color: 0x623d23, roughness: 0.46, metalness: 0.1 });
    const oakDarkMat = new THREE.MeshStandardMaterial({ color: 0x3f2515, roughness: 0.56, metalness: 0.12 });
    const wallMat = new THREE.MeshStandardMaterial({ color: 0x1b2432, roughness: 0.86 });
    const pcChassisMat = new THREE.MeshStandardMaterial({ color: 0x141a24, roughness: 0.35, metalness: 0.48 });
    const pcMetalMat = new THREE.MeshStandardMaterial({ color: 0x334155, roughness: 0.32, metalness: 0.72 });

    // Calm private office floor & walls
    const roomFloor = new THREE.Mesh(new THREE.BoxGeometry(20, 0.5, 16), floorMat);
    roomFloor.position.set(0, -0.25, 0);
    this.recessRoomGroup.add(roomFloor);

    const backWall = new THREE.Mesh(new THREE.BoxGeometry(20, 10.5, 0.5), wallMat);
    backWall.position.set(0, 5.25, -4.3);
    this.recessRoomGroup.add(backWall);

    const wainscot = new THREE.Mesh(new THREE.BoxGeometry(19.6, 2.65, 0.56), this.woodMat);
    wainscot.position.set(0, 1.325, -4.24);
    this.recessRoomGroup.add(wainscot);

    const chairRail = new THREE.Mesh(new THREE.BoxGeometry(19.6, 0.14, 0.62), this.brassMat);
    chairRail.position.set(0, 2.7, -4.22);
    this.recessRoomGroup.add(chairRail);

    [-9.8, 9.8].forEach((wx) => {
      const side = new THREE.Mesh(new THREE.BoxGeometry(0.5, 10.5, 16), wallMat);
      side.position.set(wx, 5.25, 0);
      this.recessRoomGroup.add(side);
    });

    // Overhead warm brass pendant light bar
    const lampFixture = new THREE.Mesh(new THREE.BoxGeometry(6.8, 0.18, 0.32), this.brassMat);
    lampFixture.position.set(0, 7.55, -0.25);
    this.recessRoomGroup.add(lampFixture);
    const deskSpot = new THREE.PointLight(0xffe7bd, 46, 22, 1.35);
    deskSpot.position.set(0, 6.7, 0.8);
    this.recessRoomGroup.add(deskSpot);

    // ── WALL TOOLS & BUILT-IN EVIDENCE SAFE ──
    // 1) Recessed Steel & Brass Courthouse Evidence Safe / Vault on rear-left wall (replaces old window!)
    const safeSteelMat = new THREE.MeshStandardMaterial({ color: 0x1e2736, roughness: 0.34, metalness: 0.78 });
    const safeDoorMat = new THREE.MeshStandardMaterial({ color: 0x2a3648, roughness: 0.3, metalness: 0.8 });
    const safeTrimMat = new THREE.MeshStandardMaterial({ color: 0x111722, roughness: 0.45, metalness: 0.65 });
    const vaultGrp = new THREE.Group();
    vaultGrp.position.set(-5.05, 5.15, -4.02);

    const markVault = (m: THREE.Mesh): THREE.Mesh => {
      m.userData.recessVault = true;
      vaultGrp.add(m);
      this.recessPickables.push(m);
      return m;
    };

    // Brushed brass outer wall flange + heavy steel casing
    const vaultFlange = markVault(new THREE.Mesh(new THREE.BoxGeometry(2.86, 3.34, 0.08), this.brassMat));
    vaultFlange.position.set(0, 0, -0.02);

    const vaultCasing = markVault(new THREE.Mesh(new THREE.BoxGeometry(2.72, 3.2, 0.22), safeSteelMat));
    vaultCasing.position.set(0, 0, 0.06);

    // Thick armored safe door with recessed inner panel
    const vaultDoor = markVault(new THREE.Mesh(new THREE.BoxGeometry(2.44, 2.92, 0.14), safeDoorMat));
    vaultDoor.position.set(0, 0, 0.19);

    const vaultInset = markVault(new THREE.Mesh(new THREE.BoxGeometry(2.22, 2.7, 0.04), safeTrimMat));
    vaultInset.position.set(0, 0, 0.26);

    // 2 heavy brushed-brass barrel hinges along the left door edge
    [-0.92, 0.92].forEach((hy) => {
      const hinge = markVault(new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.08, 0.38, 12), this.brassMat));
      hinge.position.set(-1.24, hy, 0.24);
    });

    // 4 subtle brass corner bolts
    [
      [-1.02, 1.24],
      [1.02, 1.24],
      [-1.02, -1.24],
      [1.02, -1.24],
    ].forEach(([rx, ry]) => {
      const rivet = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.045, 0.05, 10), this.brassMat);
      rivet.rotation.x = Math.PI * 0.5;
      rivet.position.set(rx, ry, 0.29);
      vaultGrp.add(rivet);
    });

    // Live illuminated digital Vault Status Screen on upper half of the safe door
    this.recessVaultMat = new THREE.MeshBasicMaterial({
      map: makeRecessVaultScreenTexture(null, this.lang),
    });
    const vaultScreen = markVault(new THREE.Mesh(new THREE.PlaneGeometry(2.04, 1.2), this.recessVaultMat));
    vaultScreen.position.set(0, 0.62, 0.295);

    // 3D Brass Combination Spin-Wheel Handle on lower-center of the safe door
    const wheelY = -0.66;
    const wheelX = 0.22;
    const wheelRing = markVault(new THREE.Mesh(new THREE.TorusGeometry(0.42, 0.055, 12, 28), this.brassMat));
    wheelRing.position.set(wheelX, wheelY, 0.38);

    const wheelHub = markVault(new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.16, 0.16, 16), this.brassMat));
    wheelHub.rotation.x = Math.PI * 0.5;
    wheelHub.position.set(wheelX, wheelY, 0.34);

    [0, (Math.PI * 2) / 3, (Math.PI * 4) / 3].forEach((ang) => {
      const spoke = markVault(new THREE.Mesh(new THREE.CylinderGeometry(0.032, 0.032, 0.82, 10), this.brassMat));
      spoke.position.set(wheelX, wheelY, 0.38);
      spoke.rotation.z = ang;
    });

    // Digital security keypad + glowing emerald lock-status LED beside the wheel
    const keypad = markVault(new THREE.Mesh(new THREE.BoxGeometry(0.48, 0.72, 0.07), safeSteelMat));
    keypad.position.set(-0.68, wheelY, 0.31);
    const lockLed = new THREE.Mesh(
      new THREE.SphereGeometry(0.045, 10, 10),
      new THREE.MeshBasicMaterial({ color: 0x4ade80 }),
    );
    lockLed.position.set(-0.68, wheelY + 0.24, 0.36);
    vaultGrp.add(lockLed);

    this.recessRoomGroup.add(vaultGrp);

    // Subtle warm brass accent light highlighting the safe steel & brass wheel
    const vaultSpot = new THREE.PointLight(0xf3d49b, 14, 10, 1.6);
    vaultSpot.position.set(-4.6, 5.6, -2.5);
    this.recessRoomGroup.add(vaultSpot);

    // 2) Relocated Clickable Wall Calendar on rear-right wall (opens Interactive Timeline Calendar!)
    const calFrame = new THREE.Mesh(new THREE.BoxGeometry(2.68, 2.55, 0.12), oakDarkMat);
    calFrame.position.set(4.95, 5.2, -4.0);
    calFrame.userData.recessCalendar = true;
    this.recessRoomGroup.add(calFrame);
    this.recessPickables.push(calFrame);

    const calBrassRim = new THREE.Mesh(new THREE.BoxGeometry(2.74, 2.61, 0.06), this.brassMat);
    calBrassRim.position.set(4.95, 5.2, -4.04);
    this.recessRoomGroup.add(calBrassRim);

    this.recessCalendarMat = new THREE.MeshBasicMaterial({
      map: makeWallCalendarTexture(null),
    });
    const calFace = new THREE.Mesh(new THREE.PlaneGeometry(2.44, 2.3), this.recessCalendarMat);
    calFace.position.set(4.95, 5.2, -3.93);
    calFace.userData.recessCalendar = true;
    this.recessRoomGroup.add(calFace);
    this.recessPickables.push(calFace);

    // 3) Quiet potted plant tucked in far back-left corner
    const pot = new THREE.Mesh(
      new THREE.CylinderGeometry(0.42, 0.3, 0.72, 16),
      new THREE.MeshStandardMaterial({ color: 0x334155, roughness: 0.72 }),
    );
    pot.position.set(-6.2, 0.36, -2.7);
    this.recessRoomGroup.add(pot);
    const leafMat = new THREE.MeshStandardMaterial({ color: 0x22543d, roughness: 0.78 });
    [
      [0, 1.15, 0, 0.54],
      [-0.28, 1.48, 0.16, 0.38],
      [0.26, 1.56, -0.14, 0.4],
      [0.04, 1.82, 0.06, 0.34],
    ].forEach(([ox, oy, oz, r]) => {
      const foliage = new THREE.Mesh(new THREE.SphereGeometry(r, 12, 10), leafMat);
      foliage.position.set(-6.2 + ox, oy, -2.7 + oz);
      this.recessRoomGroup.add(foliage);
    });

    // ── WARM WOODEN EXECUTIVE DESK (Front & Center) ──
    const deskTop = new THREE.Mesh(new THREE.BoxGeometry(8.9, 0.22, 3.15), oakMat);
    deskTop.position.set(0, 2.39, 0.25);
    this.recessRoomGroup.add(deskTop);

    const deskLip = new THREE.Mesh(new THREE.BoxGeometry(8.7, 0.12, 2.95), oakDarkMat);
    deskLip.position.set(0, 2.22, 0.25);
    this.recessRoomGroup.add(deskLip);

    // Modesty panel & left/right drawer pedestals
    const modesty = new THREE.Mesh(new THREE.BoxGeometry(4.7, 1.88, 0.14), oakDarkMat);
    modesty.position.set(0, 1.24, -0.82);
    this.recessRoomGroup.add(modesty);

    [-3.25, 3.25].forEach((px) => {
      const ped = new THREE.Mesh(new THREE.BoxGeometry(1.9, 2.22, 2.65), oakMat);
      ped.position.set(px, 1.11, 0.22);
      this.recessRoomGroup.add(ped);
      // 3 subtle brass drawer pulls on front face
      [0.52, 1.14, 1.76].forEach((dy) => {
        const pull = new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.06, 0.08), this.brassMat);
        pull.position.set(px, dy, 1.58);
        this.recessRoomGroup.add(pull);
      });
    });

    // ── THE ONLY INTERACTIVE OBJECT ON THE DESK: DRAG-AND-DROP PC MONITOR ──
    const pcBase = new THREE.Mesh(new THREE.BoxGeometry(1.65, 0.08, 0.96), pcMetalMat);
    pcBase.position.set(0, 2.54, -0.25);
    this.recessRoomGroup.add(pcBase);

    const pcNeck = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.9, 0.14), pcMetalMat);
    pcNeck.position.set(0, 3.0, -0.42);
    pcNeck.rotation.x = 0.14;
    this.recessRoomGroup.add(pcNeck);

    // Outer subtle emissive rim (glows bright emerald during file drag-hover!)
    this.recessRimMat = new THREE.MeshStandardMaterial({
      color: 0x3b4c63,
      emissive: 0x58a6ff,
      emissiveIntensity: 0.35,
      roughness: 0.35,
      metalness: 0.55,
    });
    const monitorRim = new THREE.Mesh(new THREE.BoxGeometry(4.94, 2.98, 0.15), this.recessRimMat);
    monitorRim.position.set(0, 4.28, -0.27);
    monitorRim.userData.recessPc = true;
    this.recessRoomGroup.add(monitorRim);
    this.recessPickables.push(monitorRim);

    const monitorBody = new THREE.Mesh(new THREE.BoxGeometry(4.82, 2.86, 0.18), pcChassisMat);
    monitorBody.position.set(0, 4.28, -0.25);
    monitorBody.userData.recessPc = true;
    this.recessRoomGroup.add(monitorBody);
    this.recessPickables.push(monitorBody);

    // Live interactive PC display screen
    this.recessScreenMat = new THREE.MeshBasicMaterial({
      map: makeRecessPcScreenTexture(null, false, this.lang),
    });
    const screenPlane = new THREE.Mesh(new THREE.PlaneGeometry(4.56, 2.58), this.recessScreenMat);
    screenPlane.position.set(0, 4.28, -0.155);
    screenPlane.userData.recessPc = true;
    this.recessRoomGroup.add(screenPlane);
    this.recessPickables.push(screenPlane);

    // Tiny glowing green power LED at bottom-right corner of bezel
    const powerLed = new THREE.Mesh(
      new THREE.SphereGeometry(0.036, 10, 10),
      new THREE.MeshBasicMaterial({ color: 0x4ade80 }),
    );
    powerLed.position.set(2.18, 2.92, -0.15);
    this.recessRoomGroup.add(powerLed);

    // Slim matching keyboard & wireless mouse directly in front of the monitor
    const keyboard = new THREE.Mesh(new THREE.BoxGeometry(2.1, 0.055, 0.68), pcChassisMat);
    keyboard.position.set(-0.22, 2.53, 0.88);
    keyboard.userData.recessPc = true;
    this.recessRoomGroup.add(keyboard);
    this.recessPickables.push(keyboard);

    const keyDeck = new THREE.Mesh(
      new THREE.BoxGeometry(1.94, 0.02, 0.54),
      new THREE.MeshStandardMaterial({ color: 0x263142, roughness: 0.6 }),
    );
    keyDeck.position.set(-0.22, 2.565, 0.88);
    keyDeck.userData.recessPc = true;
    this.recessRoomGroup.add(keyDeck);
    this.recessPickables.push(keyDeck);

    const mouse = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.07, 0.44), pcChassisMat);
    mouse.position.set(1.32, 2.535, 0.9);
    mouse.userData.recessPc = true;
    this.recessRoomGroup.add(mouse);
    this.recessPickables.push(mouse);

    // ── CASE MATRIX BINDER ON LEFT SIDE OF DESK (Opens Obsidian-Style Full Matrix Graph!) ──
    const binderGrp = new THREE.Group();
    binderGrp.position.set(-3.12, 2.52, 0.62);
    binderGrp.rotation.y = 0.24;
    // Slight ergonomic easel tilt toward the user so the cover reads crisply from the chair
    binderGrp.rotation.x = 0.28;

    const binderCoverMat = new THREE.MeshStandardMaterial({ color: 0x122036, roughness: 0.52, metalness: 0.18 });
    const binderPaperMat = new THREE.MeshStandardMaterial({ color: 0xe6dfd0, roughness: 0.85 });

    // Thick hardcover binder body + recessed paper stack edges
    const binderBase = new THREE.Mesh(new THREE.BoxGeometry(1.56, 0.24, 1.94), binderCoverMat);
    binderBase.position.y = 0.16;
    binderBase.userData.recessBinder = true;
    binderGrp.add(binderBase);
    this.recessPickables.push(binderBase);

    const paperBlock = new THREE.Mesh(new THREE.BoxGeometry(1.46, 0.18, 1.84), binderPaperMat);
    paperBlock.position.set(0.06, 0.16, 0);
    paperBlock.userData.recessBinder = true;
    binderGrp.add(paperBlock);
    this.recessPickables.push(paperBlock);

    // Brass spine plate + 3 ring clasps along the left edge
    const spinePlate = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.26, 1.96), this.brassMat);
    spinePlate.position.set(-0.78, 0.16, 0);
    spinePlate.userData.recessBinder = true;
    binderGrp.add(spinePlate);
    this.recessPickables.push(spinePlate);

    [-0.55, 0, 0.55].forEach((rz) => {
      const ring = new THREE.Mesh(new THREE.TorusGeometry(0.08, 0.018, 8, 16), this.brassMat);
      ring.position.set(-0.74, 0.28, rz);
      ring.rotation.y = Math.PI * 0.5;
      binderGrp.add(ring);
    });

    // Crisp illuminated front cover plane displaying live Matrix Binder Graph badge
    this.recessBinderMat = new THREE.MeshBasicMaterial({
      map: makeRecessBinderCoverTexture(null, this.lang),
    });
    const binderTopFace = new THREE.Mesh(new THREE.PlaneGeometry(1.52, 1.9), this.recessBinderMat);
    binderTopFace.rotation.x = -Math.PI * 0.5;
    binderTopFace.position.set(0, 0.286, 0);
    binderTopFace.userData.recessBinder = true;
    binderGrp.add(binderTopFace);
    this.recessPickables.push(binderTopFace);

    this.recessRoomGroup.add(binderGrp);
  }

  public refreshRecessPcScreen(caseData: CaseDetail | null = this.lastCaseData): void {
    if (this.recessScreenMat) {
      const prev = this.recessScreenMat.map;
      this.recessScreenMat.map = makeRecessPcScreenTexture(caseData, this.recessDragHover, this.lang);
      this.recessScreenMat.needsUpdate = true;
      prev?.dispose();
    }
    if (this.recessVaultMat) {
      const prevVault = this.recessVaultMat.map;
      this.recessVaultMat.map = makeRecessVaultScreenTexture(caseData, this.lang);
      this.recessVaultMat.needsUpdate = true;
      prevVault?.dispose();
    }
    if (this.recessCalendarMat) {
      const prevCal = this.recessCalendarMat.map;
      this.recessCalendarMat.map = makeWallCalendarTexture(caseData);
      this.recessCalendarMat.needsUpdate = true;
      prevCal?.dispose();
    }
    if (this.recessBinderMat) {
      const prevBind = this.recessBinderMat.map;
      this.recessBinderMat.map = makeRecessBinderCoverTexture(caseData, this.lang);
      this.recessBinderMat.needsUpdate = true;
      prevBind?.dispose();
    }
    if (this.recessRimMat) {
      if (this.recessDragHover) {
        this.recessRimMat.color.setHex(0x3fb950);
        this.recessRimMat.emissive.setHex(0x4ade80);
        this.recessRimMat.emissiveIntensity = 1.15;
      } else {
        this.recessRimMat.color.setHex(0x3b4c63);
        this.recessRimMat.emissive.setHex(0x58a6ff);
        this.recessRimMat.emissiveIntensity = 0.35;
      }
    }
  }

  public setRecessPcDragHover(active: boolean): void {
    if (this.recessDragHover === active) return;
    this.recessDragHover = active;
    this.refreshRecessPcScreen();
  }

  /** Pure 4-wall bookcase-lined Law Library + Center Reading Table (no text, no actions, no links). */
  private buildLawLibraryStaticShell(): void {
    const walnutMat = new THREE.MeshStandardMaterial({ color: 0x3f2516, roughness: 0.52, metalness: 0.12 });
    const walnutTrimMat = new THREE.MeshStandardMaterial({ color: 0x563520, roughness: 0.46, metalness: 0.14 });
    const floorWoodMat = new THREE.MeshStandardMaterial({ color: 0x241710, roughness: 0.62, metalness: 0.15 });
    const ceilingMat = new THREE.MeshStandardMaterial({ color: 0x161d28, roughness: 0.88 });
    const rugMat = new THREE.MeshStandardMaterial({ color: 0x3b171c, roughness: 0.9 });
    const leatherMat = new THREE.MeshStandardMaterial({ color: 0x16241d, roughness: 0.68, metalness: 0.1 });
    const lampShadeMat = new THREE.MeshStandardMaterial({
      color: 0x1f7a4c,
      emissive: 0x175c38,
      emissiveIntensity: 0.72,
      roughness: 0.25,
    });

    const half = 7.8; // 15.6 x 15.6 enclosed room
    const wallH = 9.0;

    // Warm dark hardwood floor + ceiling + subtle woven rug under the center table
    const floor = new THREE.Mesh(new THREE.BoxGeometry(half * 2 + 0.6, 0.4, half * 2 + 0.6), floorWoodMat);
    floor.position.set(0, -0.2, 0);
    this.lawLibraryGroup.add(floor);

    const rug = new THREE.Mesh(new THREE.BoxGeometry(7.6, 0.04, 4.8), rugMat);
    rug.position.set(0, 0.02, 0);
    this.lawLibraryGroup.add(rug);
    const rugBorder = new THREE.Mesh(new THREE.BoxGeometry(7.8, 0.03, 5.0), this.brassMat);
    rugBorder.position.set(0, 0.015, 0);
    this.lawLibraryGroup.add(rugBorder);

    const ceiling = new THREE.Mesh(new THREE.BoxGeometry(half * 2 + 0.6, 0.4, half * 2 + 0.6), ceilingMat);
    ceiling.position.set(0, wallH + 0.2, 0);
    this.lawLibraryGroup.add(ceiling);

    // Prepare 4 distinct procedural bookshelf bay textures (zero text, pure book spines)
    const bayMaterials = [1, 2, 3, 4].map(
      (seed) => new THREE.MeshStandardMaterial({ map: makeBookshelfBayTexture(seed), roughness: 0.72, metalness: 0.06 }),
    );

    // Helper to build one full bookcase-lined wall (3 wide floor-to-ceiling bays + 3D pilasters, crown & plinth)
    const buildBookcaseWall = (
      rotY: number,
      wallSeedOffset: number,
      mode: 'research' | 'templates' = 'research',
      plaqueSpec?: { title: string; subtitle: string; accent: string },
    ): void => {
      const wallGrp = new THREE.Group();
      wallGrp.rotation.y = rotY;
      const isTemplates = mode === 'templates';
      const stationId: LawLibraryStationId = isTemplates ? 'templates_shelf' : 'bookshelves';

      const backZ = -half;
      // Solid structural wall behind bookcases
      const backing = new THREE.Mesh(new THREE.BoxGeometry(half * 2 + 0.4, wallH, 0.35), walnutMat);
      backing.position.set(0, wallH / 2, backZ - 0.2);
      wallGrp.add(backing);

      // Lower wooden baseboard plinth & upper walnut crown molding + brass gallery rail
      const plinth = new THREE.Mesh(new THREE.BoxGeometry(half * 2, 0.62, 0.72), walnutMat);
      plinth.position.set(0, 0.31, backZ + 0.34);
      wallGrp.add(plinth);

      const crown = new THREE.Mesh(new THREE.BoxGeometry(half * 2, 0.56, 0.78), walnutTrimMat);
      crown.position.set(0, wallH - 0.28, backZ + 0.36);
      wallGrp.add(crown);

      const railMat = isTemplates
        ? new THREE.MeshStandardMaterial({
            color: 0xf4cf82,
            emissive: 0xd4a84f,
            emissiveIntensity: 0.42,
            roughness: 0.28,
            metalness: 0.76,
          })
        : this.brassMat;
      const brassRail = new THREE.Mesh(new THREE.BoxGeometry(half * 2 - 0.6, 0.09, 0.1), railMat);
      brassRail.position.set(0, wallH - 0.62, backZ + 0.72);
      wallGrp.add(brassRail);

      // Engraved plaque identifying the bookcase (center-bay brass plaque above 2 filing cabinets for Motion Templates)
      if (plaqueSpec) {
        if (isTemplates) {
          const plaqueW = 3.96;
          const plaqueH = 0.86;
          const plaqueY = 5.35;
          const plaqueBacking = new THREE.Mesh(
            new THREE.BoxGeometry(plaqueW + 0.18, plaqueH + 0.18, 0.14),
            this.brassMat,
          );
          plaqueBacking.position.set(0, plaqueY, backZ + 0.56);
          plaqueBacking.userData.lawStation = 'templates_shelf';
          wallGrp.add(plaqueBacking);
          this.lawLibraryPickables.push(plaqueBacking);

          const plaqueFace = new THREE.Mesh(
            new THREE.PlaneGeometry(plaqueW, plaqueH),
            new THREE.MeshBasicMaterial({
              map: makeBrassWallPlaqueTexture(plaqueSpec.title),
            }),
          );
          plaqueFace.position.set(0, plaqueY, backZ + 0.64);
          plaqueFace.userData.lawStation = 'templates_shelf';
          wallGrp.add(plaqueFace);
          this.lawLibraryPickables.push(plaqueFace);
        } else {
          const plaqueW = 7.4;
          const plaqueH = 1.04;
          const plaqueBacking = new THREE.Mesh(
            new THREE.BoxGeometry(plaqueW + 0.16, plaqueH + 0.16, 0.12),
            this.brassMat,
          );
          plaqueBacking.position.set(0, wallH - 0.62, backZ + 0.78);
          plaqueBacking.userData.lawStation = stationId;
          wallGrp.add(plaqueBacking);
          this.lawLibraryPickables.push(plaqueBacking);

          const plaqueFace = new THREE.Mesh(
            new THREE.PlaneGeometry(plaqueW, plaqueH),
            new THREE.MeshBasicMaterial({
              map: makeBookcaseSignPlaqueTexture(plaqueSpec.title, plaqueSpec.subtitle, plaqueSpec.accent),
            }),
          );
          plaqueFace.position.set(0, wallH - 0.62, backZ + 0.85);
          plaqueFace.userData.lawStation = stationId;
          wallGrp.add(plaqueFace);
          this.lawLibraryPickables.push(plaqueFace);
        }
      }

      // 3 wide bays spanning the wall
      const bayCount = 3;
      const usableW = half * 2 - 0.8;
      const bayW = usableW / bayCount;
      const bayH = wallH - 1.18;

      const cabBodyMat = new THREE.MeshStandardMaterial({ color: 0x202835, roughness: 0.42, metalness: 0.52 });
      const cabDrawerMat = new THREE.MeshStandardMaterial({ color: 0x2a3446, roughness: 0.38, metalness: 0.46 });
      const cabCardMat = new THREE.MeshStandardMaterial({ color: 0xf2ead7, roughness: 0.85, metalness: 0.04 });
      const alcovePanelMat = new THREE.MeshStandardMaterial({ color: 0x28180f, roughness: 0.68, metalness: 0.08 });

      for (let i = 0; i < bayCount; i++) {
        const bx = -usableW / 2 + bayW * (i + 0.5);
        const isCabinetBay = isTemplates && i === 1;

        if (isCabinetBay) {
          // Center Motions bay: clean walnut architectural alcove + 2 tall 4-drawer legal filing cabinets
          const alcoveBack = new THREE.Mesh(new THREE.PlaneGeometry(bayW - 0.34, bayH), alcovePanelMat);
          alcoveBack.position.set(bx, 0.62 + bayH / 2, backZ + 0.38);
          alcoveBack.userData.lawStation = 'templates_shelf';
          wallGrp.add(alcoveBack);
          this.lawLibraryPickables.push(alcoveBack);

          const cabW = 1.86;
          const cabH = 4.25;
          const cabD = 1.32;
          const cabZ = backZ + 0.96;

          // 6 Motion Stage Drawers: ALL 4 drawers on Left Cabinet (Stages 1-4) + TOP 2 drawers on Right Cabinet (Stage 5 + Companions)
          const cabinetDrawerMap: Array<
            Array<{ id: MotionCabinetDrawerId; code: string; sub: string } | null>
          > = [
            // Left cabinet (d=0 bottom -> d=3 top)
            [
              { id: 'dispositive_trial', code: 'STAGE 4', sub: 'Dispositive & Trial' },
              { id: 'discovery_evidence', code: 'STAGE 3', sub: 'Discovery & Evid.' },
              { id: 'scheduling_case', code: 'STAGE 2', sub: 'Deadlines & Mgmt' },
              { id: 'early_threshold', code: 'STAGE 1', sub: 'Early & Threshold' },
            ],
            // Right cabinet (d=0 bottom -> d=3 top: bottom 2 reserve, top 2 active)
            [
              null,
              null,
              { id: 'companions', code: 'COMPANIONS', sub: 'Orders & Sworn' },
              { id: 'post_judgment', code: 'STAGE 5', sub: 'Post-Judgment' },
            ],
          ];

          [-1.06, 1.06].forEach((cx, cabIdx) => {
            const cabGrp = new THREE.Group();
            cabGrp.position.set(bx + cx, 0, cabZ);

            // Solid steel cabinet body resting on floor
            const body = new THREE.Mesh(new THREE.BoxGeometry(cabW, cabH, cabD), cabBodyMat);
            body.position.set(0, cabH / 2, 0);
            body.userData.lawStation = 'templates_shelf';
            cabGrp.add(body);
            this.lawLibraryPickables.push(body);

            // Walnut & brass architectural top cap
            const topCap = new THREE.Mesh(new THREE.BoxGeometry(cabW + 0.08, 0.09, cabD + 0.06), walnutTrimMat);
            topCap.position.set(0, cabH + 0.045, 0);
            topCap.userData.lawStation = 'templates_shelf';
            cabGrp.add(topCap);
            this.lawLibraryPickables.push(topCap);

            const topRim = new THREE.Mesh(new THREE.BoxGeometry(cabW + 0.1, 0.03, cabD + 0.08), this.brassMat);
            topRim.position.set(0, cabH + 0.095, 0);
            cabGrp.add(topRim);

            // 4 tall legal drawers with readable brass index-card labels & pull handles
            const drawerCount = 4;
            const innerH = cabH - 0.24;
            const dStep = innerH / drawerCount;
            const specs = cabinetDrawerMap[cabIdx] || [];
            for (let d = 0; d < drawerCount; d++) {
              const dy = 0.14 + dStep * (d + 0.5);
              const spec = specs[d] || null;

              // Each drawer sits in its own Group so assigned drawers smoothly slide open on click
              const drawerGrp = new THREE.Group();
              drawerGrp.position.set(0, 0, 0);

              const dFace = new THREE.Mesh(new THREE.BoxGeometry(cabW - 0.16, dStep - 0.09, 0.07), cabDrawerMat);
              dFace.position.set(0, dy, cabD / 2 + 0.035);
              dFace.userData.lawStation = 'templates_shelf';
              if (spec) dFace.userData.motionDrawer = spec.id;
              drawerGrp.add(dFace);
              this.lawLibraryPickables.push(dFace);

              // Brass index card frame + readable archival card (larger when assigned to a stage)
              const frameW = spec ? 0.94 : 0.58;
              const frameH = spec ? 0.34 : 0.24;
              const frame = new THREE.Mesh(new THREE.BoxGeometry(frameW, frameH, 0.03), this.brassMat);
              frame.position.set(0, dy + 0.16, cabD / 2 + 0.078);
              frame.userData.lawStation = 'templates_shelf';
              if (spec) frame.userData.motionDrawer = spec.id;
              drawerGrp.add(frame);
              this.lawLibraryPickables.push(frame);

              const cardMesh = spec
                ? new THREE.Mesh(
                    new THREE.PlaneGeometry(frameW - 0.08, frameH - 0.06),
                    new THREE.MeshBasicMaterial({ map: makeDrawerIndexCardTexture(spec.code, spec.sub) }),
                  )
                : new THREE.Mesh(new THREE.BoxGeometry(frameW - 0.1, frameH - 0.08, 0.02), cabCardMat);
              cardMesh.position.set(0, dy + 0.16, cabD / 2 + (spec ? 0.096 : 0.088));
              cardMesh.userData.lawStation = 'templates_shelf';
              if (spec) cardMesh.userData.motionDrawer = spec.id;
              drawerGrp.add(cardMesh);
              this.lawLibraryPickables.push(cardMesh);

              // Brass drawer pull handle
              const handle = new THREE.Mesh(new THREE.BoxGeometry(0.54, 0.065, 0.11), this.brassMat);
              handle.position.set(0, dy - 0.18, cabD / 2 + 0.105);
              handle.userData.lawStation = 'templates_shelf';
              if (spec) handle.userData.motionDrawer = spec.id;
              drawerGrp.add(handle);
              this.lawLibraryPickables.push(handle);

              if (spec) {
                this.motionDrawerGroups.set(spec.id, drawerGrp);
              }
              cabGrp.add(drawerGrp);
            }

            // Brass lock cylinder on top-right corner
            const lockCyl = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.055, 0.05, 14), this.brassMat);
            lockCyl.rotation.x = Math.PI / 2;
            lockCyl.position.set(cabW / 2 - 0.22, cabH - 0.2, cabD / 2 + 0.06);
            cabGrp.add(lockCyl);

            wallGrp.add(cabGrp);
          });
          continue;
        }

        // Standard bookcase bay filled with law books (both flanking bays on East wall + all bays on West & South walls)
        const shelfFace = new THREE.Mesh(
          new THREE.PlaneGeometry(bayW - 0.34, bayH),
          bayMaterials[(i + wallSeedOffset) % bayMaterials.length],
        );
        shelfFace.position.set(bx, 0.62 + bayH / 2, backZ + 0.42);
        shelfFace.userData.lawStation = 'bookshelves';
        wallGrp.add(shelfFace);
        this.lawLibraryPickables.push(shelfFace);

        // Subtle 3D wooden horizontal shelf lips for tactile depth
        for (let r = 1; r <= 5; r++) {
          const ly = 0.62 + (bayH / 6) * r;
          const lip = new THREE.Mesh(new THREE.BoxGeometry(bayW - 0.28, 0.09, 0.26), walnutTrimMat);
          lip.position.set(bx, ly, backZ + 0.52);
          wallGrp.add(lip);
        }
      }

      // 4 vertical walnut pilasters dividing the bays cleanly from corner to corner
      for (let p = 0; p <= bayCount; p++) {
        const px = -usableW / 2 + bayW * p;
        const pilaster = new THREE.Mesh(new THREE.BoxGeometry(0.36, bayH + 0.1, 0.68), walnutTrimMat);
        pilaster.position.set(px, 0.62 + bayH / 2, backZ + 0.36);
        wallGrp.add(pilaster);
      }

      this.lawLibraryGroup.add(wallGrp);
    };

    // Left (West) wall: Research & General Neutral Options Catalog
    buildBookcaseWall(Math.PI * 0.5, 1, 'research', {
      title: 'RESEARCH & TEXAS OPTIONS',
      subtitle: 'PUBLIC RULES · GENERAL NEUTRAL FILINGS CATALOG',
      accent: '#7dd3fc',
    });
    // Back (South) wall: Reference Law Reporters
    buildBookcaseWall(Math.PI, 2, 'research');
    // Right (East) wall: Empty Bookshelf with Eye-Level Brass "Motion Templates" Plaque
    buildBookcaseWall(-Math.PI * 0.5, 3, 'templates', {
      title: 'Motion Templates',
      subtitle: '',
      accent: '#dcb25a',
    });

    // ── FRONT (NORTH) WALL: ARCHITECTURAL PROJECTION SCREEN FOR EDU VIDEOS ──
    const northBack = new THREE.Mesh(
      new THREE.BoxGeometry(half * 2 + 0.4, wallH, 0.35),
      new THREE.MeshStandardMaterial({ color: 0x181f2c, roughness: 0.85 }),
    );
    northBack.position.set(0, wallH / 2, -half - 0.18);
    this.lawLibraryGroup.add(northBack);

    // Wainscoting base + walnut crown matching the 3 bookcase walls
    const northWainscot = new THREE.Mesh(new THREE.BoxGeometry(half * 2, 1.45, 0.58), walnutMat);
    northWainscot.position.set(0, 0.725, -half + 0.28);
    this.lawLibraryGroup.add(northWainscot);
    const northRail = new THREE.Mesh(new THREE.BoxGeometry(half * 2, 0.12, 0.64), this.brassMat);
    northRail.position.set(0, 1.48, -half + 0.3);
    this.lawLibraryGroup.add(northRail);
    const northCrown = new THREE.Mesh(new THREE.BoxGeometry(half * 2, 0.56, 0.78), walnutTrimMat);
    northCrown.position.set(0, wallH - 0.28, -half + 0.36);
    this.lawLibraryGroup.add(northCrown);

    // Slim flanking bookcase columns on far left & right edges of the projection wall
    [-6.65, 6.65].forEach((fx, idx) => {
      const flankShelf = new THREE.Mesh(
        new THREE.PlaneGeometry(1.7, wallH - 2.1),
        bayMaterials[idx % bayMaterials.length],
      );
      flankShelf.position.set(fx, 1.52 + (wallH - 2.1) / 2, -half + 0.32);
      this.lawLibraryGroup.add(flankShelf);
      const flankPilaster = new THREE.Mesh(new THREE.BoxGeometry(0.32, wallH - 1.2, 0.64), walnutTrimMat);
      flankPilaster.position.set(fx + (fx < 0 ? 0.98 : -0.98), 0.62 + (wallH - 1.2) / 2, -half + 0.34);
      this.lawLibraryGroup.add(flankPilaster);
    });

    // Recessed Theater Bezel + Pull-Down Valence Housing + Clickable 16:9 Projection Screen
    const screenW = 10.2;
    const screenH = 5.74;
    const screenY = 4.92;
    const screenZ = -half + 0.44;

    const valenceBox = new THREE.Mesh(new THREE.BoxGeometry(screenW + 0.7, 0.36, 0.46), walnutTrimMat);
    valenceBox.position.set(0, screenY + screenH / 2 + 0.22, screenZ + 0.08);
    this.lawLibraryGroup.add(valenceBox);

    const screenBezel = new THREE.Mesh(
      new THREE.BoxGeometry(screenW + 0.34, screenH + 0.34, 0.14),
      new THREE.MeshStandardMaterial({ color: 0x0e131b, roughness: 0.45, metalness: 0.35 }),
    );
    screenBezel.position.set(0, screenY, screenZ - 0.04);
    screenBezel.userData.lawProjectionScreen = true;
    this.lawLibraryGroup.add(screenBezel);
    this.lawLibraryPickables.push(screenBezel);

    const screenBrassTrim = new THREE.Mesh(new THREE.BoxGeometry(screenW + 0.44, screenH + 0.44, 0.06), this.brassMat);
    screenBrassTrim.position.set(0, screenY, screenZ - 0.09);
    this.lawLibraryGroup.add(screenBrassTrim);

    const projectionCanvas = new THREE.Mesh(
      new THREE.PlaneGeometry(screenW, screenH),
      new THREE.MeshBasicMaterial({ map: makeLibraryProjectionScreenTexture() }),
    );
    projectionCanvas.position.set(0, screenY, screenZ + 0.04);
    projectionCanvas.userData.lawProjectionScreen = true;
    this.lawLibraryGroup.add(projectionCanvas);
    this.lawLibraryPickables.push(projectionCanvas);

    // Weighted brass bottom pull-bar under the projection screen
    const bottomBar = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, screenW + 0.3, 12), this.brassMat);
    bottomBar.rotation.z = Math.PI * 0.5;
    bottomBar.position.set(0, screenY - screenH / 2 - 0.2, screenZ + 0.06);
    this.lawLibraryGroup.add(bottomBar);

    // Sleek ceiling-mounted projector housing casting light toward the projection wall
    const projBody = new THREE.Mesh(
      new THREE.BoxGeometry(1.15, 0.34, 0.85),
      new THREE.MeshStandardMaterial({ color: 0x18202c, roughness: 0.35, metalness: 0.6 }),
    );
    projBody.position.set(0, wallH - 0.55, 2.2);
    this.lawLibraryGroup.add(projBody);
    const projMount = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 0.5, 10), this.brassMat);
    projMount.position.set(0, wallH - 0.22, 2.2);
    this.lawLibraryGroup.add(projMount);
    const projLens = new THREE.Mesh(
      new THREE.CylinderGeometry(0.11, 0.13, 0.12, 16),
      new THREE.MeshBasicMaterial({ color: 0xfff0c2 }),
    );
    projLens.rotation.x = Math.PI * 0.5;
    projLens.position.set(0, wallH - 0.55, 1.74);
    this.lawLibraryGroup.add(projLens);

    // ── CENTER LIBRARY READING TABLE (Pure 3D — No Text, No Actions, No Links) ──
    const tableW = 5.4;
    const tableD = 2.6;
    const tableH = 2.32;

    const tableTop = new THREE.Mesh(new THREE.BoxGeometry(tableW, 0.18, tableD), walnutTrimMat);
    tableTop.position.set(0, tableH, 0);
    this.lawLibraryGroup.add(tableTop);

    const tableInlay = new THREE.Mesh(new THREE.BoxGeometry(tableW - 0.55, 0.03, tableD - 0.55), leatherMat);
    tableInlay.position.set(0, tableH + 0.095, 0);
    this.lawLibraryGroup.add(tableInlay);

    const tableBrassEdge = new THREE.Mesh(new THREE.BoxGeometry(tableW - 0.48, 0.02, tableD - 0.48), this.brassMat);
    tableBrassEdge.position.set(0, tableH + 0.09, 0);
    this.lawLibraryGroup.add(tableBrassEdge);

    const tableApron = new THREE.Mesh(new THREE.BoxGeometry(tableW - 0.5, 0.28, tableD - 0.5), walnutMat);
    tableApron.position.set(0, tableH - 0.22, 0);
    this.lawLibraryGroup.add(tableApron);

    // 4 sturdy tapered legs + center stretcher rail
    [
      [-tableW / 2 + 0.4, -tableD / 2 + 0.38],
      [tableW / 2 - 0.4, -tableD / 2 + 0.38],
      [-tableW / 2 + 0.4, tableD / 2 - 0.38],
      [tableW / 2 - 0.4, tableD / 2 - 0.38],
    ].forEach(([lx, lz]) => {
      const leg = new THREE.Mesh(new THREE.BoxGeometry(0.22, tableH - 0.1, 0.22), walnutMat);
      leg.position.set(lx, (tableH - 0.1) / 2, lz);
      this.lawLibraryGroup.add(leg);
    });
    const stretcher = new THREE.Mesh(new THREE.BoxGeometry(tableW - 0.9, 0.12, 0.16), walnutMat);
    stretcher.position.set(0, 0.58, 0);
    this.lawLibraryGroup.add(stretcher);

    // 4 classic walnut library chairs tucked neatly around the center table
    [
      [-1.35, -1.65, 0],
      [1.35, -1.65, 0],
      [-1.35, 1.65, Math.PI],
      [1.35, 1.65, Math.PI],
    ].forEach(([cx, cz, ry]) => {
      const ch = new THREE.Group();
      ch.position.set(cx, 0, cz);
      ch.rotation.y = ry;
      const seat = new THREE.Mesh(new THREE.BoxGeometry(1.1, 0.12, 1.05), walnutTrimMat);
      seat.position.set(0, 1.25, 0);
      ch.add(seat);
      const back = new THREE.Mesh(new THREE.BoxGeometry(1.1, 1.35, 0.12), walnutMat);
      back.position.set(0, 1.95, -0.46);
      ch.add(back);
      [
        [-0.44, -0.42],
        [0.44, -0.42],
        [-0.44, 0.42],
        [0.44, 0.42],
      ].forEach(([lx, lz]) => {
        const leg = new THREE.Mesh(new THREE.BoxGeometry(0.1, 1.25, 0.1), walnutMat);
        leg.position.set(lx, 0.625, lz);
        ch.add(leg);
      });
      this.lawLibraryGroup.add(ch);
    });

    // Classic green-shaded brass banker's lamp centered on the reading table
    const lampBase = new THREE.Mesh(new THREE.CylinderGeometry(0.28, 0.34, 0.08, 16), this.brassMat);
    lampBase.position.set(0, tableH + 0.14, -0.35);
    this.lawLibraryGroup.add(lampBase);
    const lampStem = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.055, 0.82, 10), this.brassMat);
    lampStem.position.set(0, tableH + 0.58, -0.35);
    this.lawLibraryGroup.add(lampStem);
    const lampShade = new THREE.Mesh(new THREE.BoxGeometry(0.86, 0.24, 0.44), lampShadeMat);
    lampShade.position.set(0, tableH + 1.02, -0.35);
    this.lawLibraryGroup.add(lampShade);

    // ── TWO PHYSICAL TABLE NOTEBOOKS: LEFT = 📒 DRAFT · RIGHT = 📗 FINAL ──
    const pageMat = new THREE.MeshStandardMaterial({ color: 0xefe8d5, roughness: 0.85, metalness: 0.02 });
    const buildTableNotebook = (x: number, isFinal: boolean) => {
      const station: LawLibraryStationId = isFinal ? 'final_notebook' : 'draft_notebook';
      const nbW = 1.24;
      const nbD = 1.54;
      const nbH = 0.16;
      const grp = new THREE.Group();
      grp.position.set(x, tableH + 0.11 + nbH / 2, 0.28);
      grp.rotation.y = isFinal ? -0.14 : 0.14;

      const coverMat = new THREE.MeshStandardMaterial({
        color: isFinal ? 0x164a30 : 0x5d3518,
        roughness: 0.52,
        metalness: 0.16,
      });
      const bodyMesh = new THREE.Mesh(new THREE.BoxGeometry(nbW, nbH, nbD), coverMat);
      bodyMesh.userData.lawStation = station;
      grp.add(bodyMesh);
      this.lawLibraryPickables.push(bodyMesh);

      const pagesMesh = new THREE.Mesh(new THREE.BoxGeometry(nbW - 0.12, nbH - 0.04, nbD - 0.08), pageMat);
      pagesMesh.position.set(0.04, 0, 0);
      pagesMesh.userData.lawStation = station;
      grp.add(pagesMesh);
      this.lawLibraryPickables.push(pagesMesh);

      const spineTrim = new THREE.Mesh(new THREE.BoxGeometry(0.07, nbH + 0.015, nbD + 0.01), this.brassMat);
      spineTrim.position.set(-nbW / 2 + 0.03, 0, 0);
      spineTrim.userData.lawStation = station;
      grp.add(spineTrim);
      this.lawLibraryPickables.push(spineTrim);

      const topTexMat = new THREE.MeshBasicMaterial({
        map: makeLibraryNotebookCoverTexture(
          isFinal ? 'FINAL' : 'DRAFT',
          isFinal ? '0 EFILE-READY' : '0 WORKING',
          isFinal,
        ),
      });
      const topFace = new THREE.Mesh(new THREE.PlaneGeometry(nbW - 0.04, nbD - 0.04), topTexMat);
      topFace.rotation.x = -Math.PI / 2;
      topFace.position.set(0, nbH / 2 + 0.008, 0);
      topFace.userData.lawStation = station;
      grp.add(topFace);
      this.lawLibraryPickables.push(topFace);

      // Subtle glowing base edge strip so both notebooks pop immediately from the gallery camera
      const glowStrip = new THREE.Mesh(
        new THREE.BoxGeometry(nbW + 0.06, 0.025, 0.05),
        new THREE.MeshStandardMaterial({
          color: isFinal ? 0x4ade80 : 0xf0ca78,
          emissive: isFinal ? 0x22c55e : 0xd4a84f,
          emissiveIntensity: 0.55,
          roughness: 0.3,
        }),
      );
      glowStrip.position.set(0, -nbH / 2 + 0.015, nbD / 2 + 0.02);
      grp.add(glowStrip);

      if (isFinal) this.lawFinalCoverMat = topTexMat;
      else this.lawDraftCoverMat = topTexMat;

      this.lawLibraryGroup.add(grp);
    };

    buildTableNotebook(-1.55, false);
    buildTableNotebook(1.55, true);

    // Warm library lighting (overhead brass chandelier bar + gentle table lamp glow)
    const ceilingBar = new THREE.Mesh(new THREE.BoxGeometry(4.6, 0.14, 0.24), this.brassMat);
    ceilingBar.position.set(0, wallH - 0.75, 0);
    this.lawLibraryGroup.add(ceilingBar);
    const overheadGlow = new THREE.PointLight(0xffe6b8, 65, 28, 1.25);
    overheadGlow.position.set(0, wallH - 1.3, 0);
    this.lawLibraryGroup.add(overheadGlow);

    const lampGlow = new THREE.PointLight(0xffdf99, 26, 14, 1.5);
    lampGlow.position.set(0, tableH + 0.85, 0);
    this.lawLibraryGroup.add(lampGlow);
  }

  private buildCourtroomStaticShell(): void {
    const roomW = 19.0;
    const roomD = 20.0;
    const wallH = 9.2;
    const halfW = roomW / 2;
    const halfD = roomD / 2;

    const hardwoodMat = new THREE.MeshStandardMaterial({ color: 0x3b2a20, roughness: 0.6, metalness: 0.08 });
    const runnerMat = new THREE.MeshStandardMaterial({ color: 0x261722, roughness: 0.9, metalness: 0.04 });
    const plasterMat = new THREE.MeshStandardMaterial({ color: 0x171f2c, roughness: 0.84, metalness: 0.06 });
    const ceilingMat = new THREE.MeshStandardMaterial({ color: 0x121822, roughness: 0.9, metalness: 0.05 });
    const walnutMat = new THREE.MeshStandardMaterial({ color: 0x4b2f1d, roughness: 0.5, metalness: 0.12 });
    const walnutDarkMat = new THREE.MeshStandardMaterial({ color: 0x352014, roughness: 0.56, metalness: 0.1 });
    const leatherMat = new THREE.MeshStandardMaterial({ color: 0x1a1d24, roughness: 0.45, metalness: 0.18 });
    const chromeMat = new THREE.MeshStandardMaterial({ color: 0x7a8899, roughness: 0.3, metalness: 0.82 });
    const paperMat = new THREE.MeshStandardMaterial({ color: 0xe6e0d2, roughness: 0.88, metalness: 0.02 });

    const registerStation = (obj: THREE.Object3D, station: CourtroomStationId) => {
      obj.userData.courtStation = station;
      this.courtroomPickables.push(obj);
    };

    const makeChair = (
      x: number,
      y: number,
      z: number,
      rotY: number,
      highBack: boolean,
      station?: CourtroomStationId,
    ) => {
      const grp = new THREE.Group();
      grp.position.set(x, y, z);
      grp.rotation.y = rotY;

      const seat = new THREE.Mesh(new THREE.BoxGeometry(0.76, 0.12, 0.72), leatherMat);
      seat.position.set(0, 0.52, 0);
      grp.add(seat);

      const backH = highBack ? 1.05 : 0.66;
      const back = new THREE.Mesh(new THREE.BoxGeometry(0.76, backH, 0.12), leatherMat);
      back.position.set(0, 0.56 + backH / 2, -0.32);
      grp.add(back);

      for (const sx of [-0.36, 0.36]) {
        const arm = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.07, 0.62), walnutDarkMat);
        arm.position.set(sx, 0.74, -0.02);
        grp.add(arm);
        const legFront = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.5, 0.06), walnutDarkMat);
        legFront.position.set(sx * 0.88, 0.25, 0.28);
        grp.add(legFront);
        const legBack = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.5, 0.06), walnutDarkMat);
        legBack.position.set(sx * 0.88, 0.25, -0.28);
        grp.add(legBack);
      }

      if (station) {
        grp.traverse((child) => {
          if ((child as THREE.Mesh).isMesh) registerStation(child, station);
        });
      }
      this.courtroomGroup.add(grp);
    };

    // 1. Clean Floor, Center Aisle Runner, Walls & Ceiling
    const floor = new THREE.Mesh(new THREE.PlaneGeometry(roomW, roomD), hardwoodMat);
    floor.rotation.x = -Math.PI / 2;
    this.courtroomGroup.add(floor);

    const runner = new THREE.Mesh(new THREE.PlaneGeometry(2.35, 8.2), runnerMat);
    runner.rotation.x = -Math.PI / 2;
    runner.position.set(0, 0.015, 5.4);
    this.courtroomGroup.add(runner);
    for (const bx of [-1.14, 1.14]) {
      const runnerTrim = new THREE.Mesh(new THREE.PlaneGeometry(0.06, 8.2), this.brassMat);
      runnerTrim.rotation.x = -Math.PI / 2;
      runnerTrim.position.set(bx, 0.018, 5.4);
      this.courtroomGroup.add(runnerTrim);
    }

    const ceiling = new THREE.Mesh(new THREE.PlaneGeometry(roomW, roomD), ceilingMat);
    ceiling.rotation.x = Math.PI / 2;
    ceiling.position.y = wallH;
    this.courtroomGroup.add(ceiling);

    const addWall = (w: number, x: number, z: number, rotY: number) => {
      const grp = new THREE.Group();
      grp.position.set(x, 0, z);
      grp.rotation.y = rotY;
      const upper = new THREE.Mesh(new THREE.PlaneGeometry(w, wallH), plasterMat);
      upper.position.set(0, wallH / 2, 0);
      grp.add(upper);

      const wainscot = new THREE.Mesh(new THREE.BoxGeometry(w, 2.35, 0.12), walnutDarkMat);
      wainscot.position.set(0, 1.175, 0.06);
      grp.add(wainscot);

      const rail = new THREE.Mesh(new THREE.BoxGeometry(w, 0.08, 0.16), this.brassMat);
      rail.position.set(0, 2.38, 0.08);
      grp.add(rail);

      const crown = new THREE.Mesh(new THREE.BoxGeometry(w, 0.22, 0.16), walnutDarkMat);
      crown.position.set(0, wallH - 0.11, 0.08);
      grp.add(crown);

      this.courtroomGroup.add(grp);
    };

    addWall(roomW, 0, -halfD, 0);
    addWall(roomW, 0, halfD, Math.PI);
    addWall(roomD, -halfW, 0, Math.PI / 2);
    addWall(roomD, halfW, 0, -Math.PI / 2);

    // Subtle judicial walnut panel & brass medallion behind the Judge's Bench
    const rearPanel = new THREE.Mesh(new THREE.BoxGeometry(6.8, 5.8, 0.16), walnutMat);
    rearPanel.position.set(0, 5.0, -halfD + 0.1);
    this.courtroomGroup.add(rearPanel);
    const rearPanelTrim = new THREE.Mesh(new THREE.BoxGeometry(7.05, 6.02, 0.08), this.brassMat);
    rearPanelTrim.position.set(0, 5.0, -halfD + 0.05);
    this.courtroomGroup.add(rearPanelTrim);

    const sealRing = new THREE.Mesh(new THREE.TorusGeometry(0.62, 0.06, 12, 32), this.brassMat);
    sealRing.position.set(0, 6.15, -halfD + 0.21);
    this.courtroomGroup.add(sealRing);
    const sealDisc = new THREE.Mesh(
      new THREE.CylinderGeometry(0.56, 0.56, 0.05, 28),
      new THREE.MeshStandardMaterial({ color: 0x101c30, roughness: 0.45, metalness: 0.35 }),
    );
    sealDisc.rotation.x = Math.PI / 2;
    sealDisc.position.set(0, 6.15, -halfD + 0.2);
    this.courtroomGroup.add(sealDisc);
    const starAccent = new THREE.Mesh(new THREE.OctahedronGeometry(0.24, 0), this.brassMat);
    starAccent.position.set(0, 6.15, -halfD + 0.24);
    starAccent.scale.set(1, 1, 0.3);
    this.courtroomGroup.add(starAccent);

    // 2. JUDGE'S BENCH (Front center, raised 2-step dais)
    const daisBase = new THREE.Mesh(new THREE.BoxGeometry(7.8, 0.36, 3.6), walnutDarkMat);
    daisBase.position.set(0, 0.18, -6.7);
    this.courtroomGroup.add(daisBase);
    registerStation(daisBase, 'bench');

    const daisTop = new THREE.Mesh(new THREE.BoxGeometry(6.8, 0.36, 2.9), walnutMat);
    daisTop.position.set(0, 0.54, -6.95);
    this.courtroomGroup.add(daisTop);
    registerStation(daisTop, 'bench');

    const daisY = 0.72;
    const benchBody = new THREE.Mesh(new THREE.BoxGeometry(5.6, 1.46, 1.35), walnutMat);
    benchBody.position.set(0, daisY + 0.73, -6.3);
    this.courtroomGroup.add(benchBody);
    registerStation(benchBody, 'bench');

    const benchCap = new THREE.Mesh(new THREE.BoxGeometry(5.9, 0.12, 1.56), walnutDarkMat);
    benchCap.position.set(0, daisY + 1.5, -6.3);
    this.courtroomGroup.add(benchCap);
    registerStation(benchCap, 'bench');

    const benchBrassLine = new THREE.Mesh(new THREE.BoxGeometry(5.72, 0.05, 1.42), this.brassMat);
    benchBrassLine.position.set(0, daisY + 1.42, -6.3);
    this.courtroomGroup.add(benchBrassLine);

    // Wing returns on Judge's Bench
    for (const sx of [-2.85, 2.85]) {
      const wing = new THREE.Mesh(new THREE.BoxGeometry(0.26, 1.46, 1.5), walnutDarkMat);
      wing.position.set(sx, daisY + 0.73, -6.95);
      this.courtroomGroup.add(wing);
      registerStation(wing, 'bench');
    }

    // Dynamic Front Brass Bench Plaque (Texas Court Name / Cause # / Judge)
    this.courtBenchPlaqueMat = new THREE.MeshBasicMaterial({
      map: makeCourtroomBenchPlaqueTexture(null, this.lang),
    });
    const benchPlaque = new THREE.Mesh(new THREE.PlaneGeometry(3.2, 1.06), this.courtBenchPlaqueMat);
    benchPlaque.position.set(0, daisY + 0.76, -5.61);
    this.courtroomGroup.add(benchPlaque);
    registerStation(benchPlaque, 'bench');

    // Minimalist Gavel & Sound Block on Bench Top
    const soundBlock = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.2, 0.07, 20), walnutDarkMat);
    soundBlock.position.set(1.65, daisY + 1.59, -6.1);
    this.courtroomGroup.add(soundBlock);
    const gavelHandle = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.03, 0.42, 10), walnutMat);
    gavelHandle.rotation.z = Math.PI / 2;
    gavelHandle.rotation.y = 0.45;
    gavelHandle.position.set(1.5, daisY + 1.66, -6.12);
    this.courtroomGroup.add(gavelHandle);
    const gavelHead = new THREE.Mesh(new THREE.CylinderGeometry(0.065, 0.065, 0.2, 14), this.brassMat);
    gavelHead.rotation.x = Math.PI / 2;
    gavelHead.rotation.z = -0.45;
    gavelHead.position.set(1.66, daisY + 1.67, -6.05);
    this.courtroomGroup.add(gavelHead);

    // High-back Judge's Chair behind the bench (facing courtroom +z)
    makeChair(0, daisY, -7.45, 0, true, 'bench');

    // 3. WITNESS STAND (Front left beside Judge's Bench)
    const witX = -4.95;
    const witZ = -4.85;
    const witPlatform = new THREE.Mesh(new THREE.BoxGeometry(2.35, 0.36, 2.35), walnutDarkMat);
    witPlatform.position.set(witX, 0.18, witZ);
    this.courtroomGroup.add(witPlatform);
    registerStation(witPlatform, 'witness_stand');

    const witBaseY = 0.36;
    const witFront = new THREE.Mesh(new THREE.BoxGeometry(2.1, 1.12, 0.16), walnutMat);
    witFront.position.set(witX, witBaseY + 0.56, witZ + 0.96);
    this.courtroomGroup.add(witFront);
    registerStation(witFront, 'witness_stand');

    const witLeft = new THREE.Mesh(new THREE.BoxGeometry(0.16, 1.12, 2.02), walnutMat);
    witLeft.position.set(witX - 0.97, witBaseY + 0.56, witZ + 0.03);
    this.courtroomGroup.add(witLeft);
    registerStation(witLeft, 'witness_stand');

    const witRight = new THREE.Mesh(new THREE.BoxGeometry(0.16, 1.12, 1.2), walnutMat);
    witRight.position.set(witX + 0.97, witBaseY + 0.56, witZ + 0.44);
    this.courtroomGroup.add(witRight);
    registerStation(witRight, 'witness_stand');

    const witLedge = new THREE.Mesh(new THREE.BoxGeometry(2.22, 0.09, 0.34), walnutDarkMat);
    witLedge.position.set(witX, witBaseY + 1.15, witZ + 0.96);
    this.courtroomGroup.add(witLedge);
    registerStation(witLedge, 'witness_stand');

    const witSignMat = new THREE.MeshBasicMaterial({
      map: makeCourtroomTablePlacardTexture('WITNESS STAND', 'TESTIMONY & DIRECTORY', false),
    });
    const witSign = new THREE.Mesh(new THREE.PlaneGeometry(1.55, 0.44), witSignMat);
    witSign.position.set(witX, witBaseY + 0.66, witZ + 1.05);
    this.courtroomGroup.add(witSign);
    registerStation(witSign, 'witness_stand');

    // Gooseneck microphone on witness ledge
    const micBase = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.1, 0.04, 14), chromeMat);
    micBase.position.set(witX + 0.35, witBaseY + 1.21, witZ + 0.95);
    this.courtroomGroup.add(micBase);
    const micStem = new THREE.Mesh(new THREE.CylinderGeometry(0.016, 0.018, 0.46, 8), chromeMat);
    micStem.position.set(witX + 0.35, witBaseY + 1.43, witZ + 0.89);
    micStem.rotation.x = -0.28;
    this.courtroomGroup.add(micStem);
    const micHead = new THREE.Mesh(new THREE.SphereGeometry(0.048, 12, 12), leatherMat);
    micHead.position.set(witX + 0.35, witBaseY + 1.64, witZ + 0.81);
    this.courtroomGroup.add(micHead);

    // Witness Chair inside the stand
    makeChair(witX, witBaseY, witZ - 0.12, 0, false, 'witness_stand');

    // 4. PLAINTIFF & DEFENDANT COUNSEL TABLES (Center Well)
    const buildCounselTable = (
      x: number,
      z: number,
      station: 'plaintiff_table' | 'defendant_table',
      title: string,
    ) => {
      const tblW = 4.0;
      const tblD = 1.65;
      const tblH = 0.92;

      const top = new THREE.Mesh(new THREE.BoxGeometry(tblW, 0.1, tblD), walnutMat);
      top.position.set(x, tblH, z);
      this.courtroomGroup.add(top);
      registerStation(top, station);

      // Front modesty panel (facing the Judge's Bench -z)
      const modesty = new THREE.Mesh(new THREE.BoxGeometry(tblW - 0.24, tblH - 0.22, 0.09), walnutDarkMat);
      modesty.position.set(x, tblH / 2 + 0.06, z - tblD / 2 + 0.14);
      this.courtroomGroup.add(modesty);
      registerStation(modesty, station);

      // 4 clean legs
      for (const lx of [-tblW / 2 + 0.16, tblW / 2 - 0.16]) {
        for (const lz of [-tblD / 2 + 0.16, tblD / 2 - 0.16]) {
          const leg = new THREE.Mesh(new THREE.BoxGeometry(0.11, tblH - 0.04, 0.11), walnutDarkMat);
          leg.position.set(x + lx, (tblH - 0.04) / 2, z + lz);
          this.courtroomGroup.add(leg);
          registerStation(leg, station);
        }
      }

      // Highlight edge strip along gallery-facing rear lip (shows user's party_role side!)
      const edgeMat = new THREE.MeshStandardMaterial({
        color: 0xd4a84f,
        emissive: 0xd4a84f,
        emissiveIntensity: 0.25,
        roughness: 0.35,
        metalness: 0.65,
      });
      const edgeBar = new THREE.Mesh(new THREE.BoxGeometry(tblW - 0.1, 0.045, 0.06), edgeMat);
      edgeBar.position.set(x, tblH + 0.01, z + tblD / 2 + 0.01);
      this.courtroomGroup.add(edgeBar);

      // Angled Table Placard readable from gallery/camera (+z)
      const placardMat = new THREE.MeshBasicMaterial({
        map: makeCourtroomTablePlacardTexture(title, 'CLICK TO OPEN CHECKLIST', false),
      });
      const placardStand = new THREE.Mesh(new THREE.BoxGeometry(2.16, 0.62, 0.08), walnutDarkMat);
      placardStand.position.set(x, tblH + 0.32, z - 0.32);
      placardStand.rotation.x = -0.24;
      this.courtroomGroup.add(placardStand);
      registerStation(placardStand, station);

      const placardFace = new THREE.Mesh(new THREE.PlaneGeometry(2.06, 0.54), placardMat);
      placardFace.position.set(x, tblH + 0.33, z - 0.27);
      placardFace.rotation.x = -0.24;
      this.courtroomGroup.add(placardFace);
      registerStation(placardFace, station);

      if (station === 'plaintiff_table') {
        this.courtPlfPlacardMat = placardMat;
        this.courtPlfEdgeMat = edgeMat;
      } else {
        this.courtDefPlacardMat = placardMat;
        this.courtDefEdgeMat = edgeMat;
      }

      // Minimal closed case pad prop on table
      const pad = new THREE.Mesh(new THREE.BoxGeometry(0.62, 0.03, 0.8), paperMat);
      pad.position.set(x + (station === 'plaintiff_table' ? -1.15 : 1.15), tblH + 0.065, z + 0.18);
      this.courtroomGroup.add(pad);
      registerStation(pad, station);

      // 2 Counsel Chairs behind each table (facing Judge's Bench -z -> rotY = Math.PI)
      makeChair(x - 0.95, 0, z + 1.02, Math.PI, false, station);
      makeChair(x + 0.95, 0, z + 1.02, Math.PI, false, station);
    };

    buildCounselTable(-3.15, -0.45, 'plaintiff_table', 'PLAINTIFF');
    buildCounselTable(3.15, -0.45, 'defendant_table', 'DEFENDANT');

    // 5. THE BAR RAIL (Separating the Litigation Well from the Public Gallery)
    const barZ = 1.95;
    for (const side of [-1, 1]) {
      const startX = side < 0 ? -halfW + 0.2 : 1.35;
      const endX = side < 0 ? -1.35 : halfW - 0.2;
      const span = endX - startX;
      const midX = (startX + endX) / 2;

      const topRail = new THREE.Mesh(new THREE.BoxGeometry(span, 0.1, 0.16), walnutMat);
      topRail.position.set(midX, 1.05, barZ);
      this.courtroomGroup.add(topRail);

      const botRail = new THREE.Mesh(new THREE.BoxGeometry(span, 0.12, 0.14), walnutDarkMat);
      botRail.position.set(midX, 0.16, barZ);
      this.courtroomGroup.add(botRail);

      // Vertical balusters along the bar
      const steps = 11;
      for (let i = 0; i <= steps; i++) {
        const bx = startX + (span * i) / steps;
        const bal = new THREE.Mesh(new THREE.BoxGeometry(0.065, 0.88, 0.065), walnutDarkMat);
        bal.position.set(bx, 0.6, barZ);
        this.courtroomGroup.add(bal);
      }

      // Gate newel post with brass cap at the center aisle opening
      const gateX = side < 0 ? -1.35 : 1.35;
      const newel = new THREE.Mesh(new THREE.BoxGeometry(0.22, 1.18, 0.22), walnutMat);
      newel.position.set(gateX, 0.59, barZ);
      this.courtroomGroup.add(newel);
      const cap = new THREE.Mesh(new THREE.SphereGeometry(0.11, 12, 12), this.brassMat);
      cap.position.set(gateX, 1.24, barZ);
      this.courtroomGroup.add(cap);
    }

    // 6. GALLERY SEATING (3 clean minimalist rows split left & right across center aisle)
    const benchRowZs = [3.65, 5.65, 7.65];
    const benchW = 5.4;
    for (const rz of benchRowZs) {
      for (const sideX of [-4.25, 4.25]) {
        const seat = new THREE.Mesh(new THREE.BoxGeometry(benchW, 0.11, 0.68), walnutMat);
        seat.position.set(sideX, 0.54, rz);
        this.courtroomGroup.add(seat);

        const back = new THREE.Mesh(new THREE.BoxGeometry(benchW, 0.64, 0.09), walnutMat);
        back.position.set(sideX, 0.92, rz + 0.31);
        back.rotation.x = 0.14;
        this.courtroomGroup.add(back);

        const topTrim = new THREE.Mesh(new THREE.BoxGeometry(benchW + 0.04, 0.055, 0.12), walnutDarkMat);
        topTrim.position.set(sideX, 1.23, rz + 0.35);
        this.courtroomGroup.add(topTrim);

        // End arm/leg panels + center support
        for (const dx of [-benchW / 2 + 0.06, benchW / 2 - 0.06]) {
          const endLeg = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.92, 0.78), walnutDarkMat);
          endLeg.position.set(sideX + dx, 0.46, rz + 0.02);
          this.courtroomGroup.add(endLeg);
        }
        const midLeg = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.5, 0.6), walnutDarkMat);
        midLeg.position.set(sideX, 0.25, rz);
        this.courtroomGroup.add(midLeg);
      }
    }

    // 7. Clean Overhead Courtroom Lighting
    const lightBar = new THREE.Mesh(new THREE.BoxGeometry(6.8, 0.12, 0.24), this.brassMat);
    lightBar.position.set(0, wallH - 0.65, -2.0);
    this.courtroomGroup.add(lightBar);

    const benchLight = new THREE.PointLight(0xffebc2, 72, 26, 1.25);
    benchLight.position.set(0, wallH - 1.2, -4.8);
    this.courtroomGroup.add(benchLight);

    const galleryLight = new THREE.PointLight(0xdfeaff, 48, 28, 1.3);
    galleryLight.position.set(0, wallH - 1.2, 4.2);
    this.courtroomGroup.add(galleryLight);
  }

  public setCourtroomStationCallback(cb: (station: CourtroomStationId) => void): void {
    this.onSelectCourtroomStation = cb;
  }

  public setLawLibraryStationCallback(
    cb: (station: LawLibraryStationId, drawerId?: MotionCabinetDrawerId) => void,
  ): void {
    this.onSelectLawStation = cb;
  }

  public setOpenMotionDrawer(drawerId: MotionCabinetDrawerId | null): void {
    this.openMotionDrawerId = drawerId;
  }

  public refreshLawLibraryTemplateCount(count: number): void {
    this.lawTemplateCount = Math.max(0, count);
  }

  public refreshLawLibraryNotebooks(draftCount: number, finalCount: number): void {
    this.lawDraftCount = draftCount;
    this.lawFinalCount = finalCount;
    if (this.lawDraftCoverMat) {
      this.lawDraftCoverMat.map?.dispose();
      this.lawDraftCoverMat.map = makeLibraryNotebookCoverTexture(
        'DRAFT',
        `${draftCount} ${draftCount === 1 ? 'WORKING' : 'WORKING'}`,
        false,
      );
      this.lawDraftCoverMat.needsUpdate = true;
    }
    if (this.lawFinalCoverMat) {
      this.lawFinalCoverMat.map?.dispose();
      this.lawFinalCoverMat.map = makeLibraryNotebookCoverTexture(
        'FINAL',
        `${finalCount} EFILE-READY`,
        true,
      );
      this.lawFinalCoverMat.needsUpdate = true;
    }
  }

  public setSeatSelectionPending(pending: boolean): void {
    if (this.seatSelectionPending === pending) return;
    this.seatSelectionPending = pending;
    this.refreshCourtroomVisuals(this.lastCaseData);
  }

  public refreshCourtroomVisuals(caseData: CaseDetail | null): void {
    this.lastCaseData = caseData;
    const es = this.lang === 'es';
    if (this.courtBenchPlaqueMat) {
      this.courtBenchPlaqueMat.map?.dispose();
      this.courtBenchPlaqueMat.map = makeCourtroomBenchPlaqueTexture(caseData, this.lang);
      this.courtBenchPlaqueMat.needsUpdate = true;
    }

    const pickingSeat = this.seatSelectionPending;
    const isDef = !pickingSeat && caseData?.party_role === 'defendant';
    const isPlf = !pickingSeat && !isDef && Boolean(caseData);

    const cleanName = (val: string | undefined, fallback: string) =>
      val && !val.includes('[MISSING') ? val.trim() : fallback;

    const plfName = cleanName(caseData?.plaintiff_name, es ? 'CLIC PARA CAMBIAR' : 'CLICK TO SWITCH SEAT');
    const defName = cleanName(caseData?.defendant_name, es ? 'CLIC PARA CAMBIAR' : 'CLICK TO SWITCH SEAT');
    const plfSub = pickingSeat
      ? (es ? 'CLIC PARA ELEGIR ASIENTO' : 'CLICK TO TAKE SEAT')
      : isPlf
        ? `★ ${cleanName(caseData?.plaintiff_name, es ? 'TU ASIENTO' : 'YOUR SEAT')}`
        : plfName;
    const defSub = pickingSeat
      ? (es ? 'CLIC PARA ELEGIR ASIENTO' : 'CLICK TO TAKE SEAT')
      : isDef
        ? `★ ${cleanName(caseData?.defendant_name, es ? 'TU ASIENTO' : 'YOUR SEAT')}`
        : defName;

    if (this.courtPlfPlacardMat) {
      this.courtPlfPlacardMat.map?.dispose();
      this.courtPlfPlacardMat.map = makeCourtroomTablePlacardTexture(
        es ? 'DEMANDANTE' : 'PLAINTIFF',
        plfSub,
        isPlf,
      );
      this.courtPlfPlacardMat.needsUpdate = true;
    }
    if (this.courtDefPlacardMat) {
      this.courtDefPlacardMat.map?.dispose();
      this.courtDefPlacardMat.map = makeCourtroomTablePlacardTexture(
        es ? 'DEMANDADO' : 'DEFENDANT',
        defSub,
        isDef,
      );
      this.courtDefPlacardMat.needsUpdate = true;
    }
    if (this.courtPlfEdgeMat) {
      this.courtPlfEdgeMat.color.setHex(isPlf ? 0x4ade80 : pickingSeat ? 0xf0ca78 : 0xd4a84f);
      this.courtPlfEdgeMat.emissive.setHex(isPlf ? 0x22c55e : pickingSeat ? 0xd4a84f : 0xd4a84f);
      this.courtPlfEdgeMat.emissiveIntensity = isPlf ? 0.65 : pickingSeat ? 0.55 : 0.18;
    }
    if (this.courtDefEdgeMat) {
      this.courtDefEdgeMat.color.setHex(isDef ? 0x4ade80 : pickingSeat ? 0xf0ca78 : 0xd4a84f);
      this.courtDefEdgeMat.emissive.setHex(isDef ? 0x22c55e : pickingSeat ? 0xd4a84f : 0xd4a84f);
      this.courtDefEdgeMat.emissiveIntensity = isDef ? 0.65 : pickingSeat ? 0.55 : 0.18;
    }
  }

  public enterClerkOffice(caseData: CaseDetail | null): void {
    this.activeScene = 'clerk_office';
    this.lobbyGroup.visible = false;
    this.recessRoomGroup.visible = false;
    this.lawLibraryGroup.visible = false;
    this.courtroomGroup.visible = false;
    this.clerkRoomGroup.visible = true;
    this.controls.minDistance = 5.0;
    this.controls.maxDistance = 18.0;
    this.rebuildClerkInteriorForCase(caseData);
    this.camGoalPos = new THREE.Vector3(0, 5.2, 8.8);
    this.camGoalTarget = new THREE.Vector3(0, 3.6, -1.2);
  }

  public enterRecessOffice(caseData: CaseDetail | null): void {
    this.activeScene = 'recess_office';
    this.recessDragHover = false;
    this.lobbyGroup.visible = false;
    this.clerkRoomGroup.visible = false;
    this.lawLibraryGroup.visible = false;
    this.courtroomGroup.visible = false;
    this.recessRoomGroup.visible = true;
    this.controls.minDistance = 5.0;
    this.controls.maxDistance = 18.0;
    this.refreshRecessPcScreen(caseData);
    this.camGoalPos = new THREE.Vector3(0, 4.95, 7.6);
    this.camGoalTarget = new THREE.Vector3(0, 3.7, -0.35);
  }

  public enterLawLibrary(): void {
    this.activeScene = 'law_library';
    this.recessDragHover = false;
    this.lobbyGroup.visible = false;
    this.clerkRoomGroup.visible = false;
    this.recessRoomGroup.visible = false;
    this.courtroomGroup.visible = false;
    this.lawLibraryGroup.visible = true;
    // Keep camera strictly inside the 4 book-lined walls while allowing full 360° orbit!
    this.controls.minDistance = 2.4;
    this.controls.maxDistance = 6.4;
    this.camGoalPos = new THREE.Vector3(0, 4.5, 5.4);
    this.camGoalTarget = new THREE.Vector3(0, 2.8, -0.4);
  }

  public enterCourtroom(caseData: CaseDetail | null): void {
    this.activeScene = 'courtroom';
    this.recessDragHover = false;
    this.lobbyGroup.visible = false;
    this.clerkRoomGroup.visible = false;
    this.recessRoomGroup.visible = false;
    this.lawLibraryGroup.visible = false;
    this.courtroomGroup.visible = true;
    this.refreshCourtroomVisuals(caseData);
    this.controls.minDistance = 3.5;
    this.controls.maxDistance = 13.5;
    this.camGoalPos = new THREE.Vector3(0, 5.3, 9.6);
    this.camGoalTarget = new THREE.Vector3(0, 2.35, -2.0);
  }

  public exitToLobby(): void {
    this.activeScene = 'lobby';
    this.recessDragHover = false;
    this.clerkRoomGroup.visible = false;
    this.recessRoomGroup.visible = false;
    this.lawLibraryGroup.visible = false;
    this.courtroomGroup.visible = false;
    this.lobbyGroup.visible = true;
    this.controls.minDistance = 5.0;
    this.controls.maxDistance = 18.0;
    this.resetHeroView();
  }

  public setHoverCallback(cb: (payload: HoverIdPayload | null, x: number, y: number) => void): void {
    this.onHoverTarget = cb;
  }

  private describe3dHoverObject(obj: THREE.Object3D): HoverIdPayload | null {
    const es = this.lang === 'es';
    const sealed = this.lastCaseData?.truth?.counts?.evidence_sealed ?? 0;
    const gaps = this.lastCaseData?.matrix_summary?.counts?.referenced_evidence_gaps ?? 0;
    const openDl = this.lastCaseData?.truth?.counts?.deadlines_open ?? 0;

    if (this.activeScene === 'recess_office') {
      if (obj.userData.recessVault) {
        return {
          icon: '🔐',
          title: es ? 'Caja Fuerte de Pruebas' : 'Recessed Wall Evidence Safe (Vault)',
          detail: es
            ? `${sealed} archivo(s) sellados con Ref. de Carpeta · Solo pruebas firmes, mociones pre-presentadas, docs servidos o mociones listas para eFile.`
            : `${sealed} Vault-sealed item(s) (Sealed + Binder Cross-Ref) · Hard evidence, pre-filed motions, opposing served docs & eFile-ready filings only.`,
          actionCue: es ? 'Clic para abrir →' : 'Click to open Safe →',
        };
      }
      if (obj.userData.recessPc) {
        const needsIntake = Boolean(this.lastCaseData && !isDeskPcIntakeCompleted(this.lastCaseData.id, this.lastCaseData));
        return needsIntake
          ? {
              icon: '🎙️',
              title: es ? 'PC de Oficina · Entrevista Inicial' : 'Desk PC · One-Time Intake Interview',
              detail: es
                ? 'La entrevista pasa a tu Lista de Verificación en el Calendario (nunca entra a la Caja Fuerte).'
                : 'Interview facts go to your Wall Calendar Verification List (never into the Safe); PC becomes your Drop Hub after.',
              actionCue: es ? 'Clic · Iniciar Entrevista →' : 'Click · Start Intake →',
            }
          : {
              icon: '🖥️',
              title: es ? 'PC de Oficina · Centro de Archivos' : 'Desk PC · Permanent Drag-and-Drop Hub',
              detail: es
                ? 'Pruebas firmes, mociones pre-presentadas y docs servidos van directo a la Caja Fuerte sellados con Ref. de Carpeta.'
                : 'Hard evidence, pre-filed motions & opposing served docs seal directly into the Safe with a Binder Cross-Ref; built drafts require eFile-Ready gate.',
              actionCue: es ? 'Clic para subir →' : 'Click to browse files →',
            };
      }
      if (obj.userData.recessBinder) {
        return {
          icon: '📒',
          title: es ? 'Carpeta Matriz de Pruebas' : 'Case Matrix Binder',
          detail: es
            ? `7 pestañas Obsidian (Plan de Admisibilidad, ${gaps} faltantes, Estatutos, Conflictos).`
            : `7 Obsidian matrix tabs (Admissibility Plan, ${gaps} missing proof gap(s), Statutes, Conflicts).`,
          actionCue: es ? 'Clic para abrir →' : 'Click to open Binder →',
        };
      }
      if (obj.userData.recessCalendar) {
        return {
          icon: '📅',
          title: es ? 'Calendario, Grafo y Lista de Estándares TX' : 'Wall Calendar, Graph & TX Standards Checklist',
          detail: es
            ? `${openDl} plazo(s) abierto(s) · Calendario Mensual, Grafo Obsidian y Lista de Estándares auto-sellada.`
            : `${openDl} open deadline(s) · Month Calendar, Obsidian Graph & Vault Auto-Completing Standards Checklist.`,
          actionCue: es ? 'Clic para abrir →' : 'Click to open Calendar →',
        };
      }
      return null;
    }

    if (this.activeScene === 'clerk_office' && obj.userData.clerkStation) {
      const st = obj.userData.clerkStation as ClerkStationId;
      const map: Record<ClerkStationId, HoverIdPayload> = {
        clerk_filing: {
          icon: '📁',
          title: es ? '1. Presenta tu Respuesta / Escrito' : '1. File Your Reply / Petition',
          detail: es ? 'Guía visual en lenguaje claro para tu primer escrito en Texas.' : 'Plain-language visual guide to your Texas opening filing.',
          actionCue: es ? 'Clic · Guía Edu →' : 'Click · Edu Guide →',
        },
        clerk_pii: {
          icon: '🛡️',
          title: es ? '2. Oculta Datos Privados (TRCP 21c)' : '2. Hide Private Info (TRCP 21c)',
          detail: es ? 'Qué debes tachar antes de subir documentos públicos a eFileTexas.' : 'What to redact before uploading public filings to eFileTexas.gov.',
          actionCue: es ? 'Clic · Guía Edu →' : 'Click · Edu Guide →',
        },
        clerk_service: {
          icon: '✉️',
          title: es ? '3. Envía su Copia (TRCP 21a)' : '3. Send Their Copy (TRCP 21a)',
          detail: es ? 'Cómo entregar copia a la otra parte y llenar el Certificado de Entrega.' : 'How to serve the opposing party & complete your Certificate of Service.',
          actionCue: es ? 'Clic · Guía Edu →' : 'Click · Edu Guide →',
        },
        clerk_receipt: {
          icon: '🧾',
          title: es ? '4. Ayuda de Cuotas y Recibo' : '4. Fee Help & Clerk Receipt',
          detail: es ? 'Declaración TRCP 145 y cómo guardar tu recibo oficial sellado.' : 'TRCP 145 Statement of Inability & keeping official file-stamped proof.',
          actionCue: es ? 'Clic · Guía Edu →' : 'Click · Edu Guide →',
        },
        clerk_appeals: {
          icon: '⚡',
          title: es ? '5. Plazos de Apelación en Texas' : '5. Texas Appeal Windows',
          detail: es ? 'Plazos estrictos: 5d Desalojo, 21d Justicia, 30d Distrito/Condado.' : 'Strict cutoffs: 5d Eviction, 21d Justice Court, 30d District/County.',
          actionCue: es ? 'Clic · Guía Edu →' : 'Click · Edu Guide →',
        },
        peg_receipts: {
          icon: '🧾',
          title: es ? 'Registro de Recibos de Secretaría' : 'Clerk Receipt & Envelope Log',
          detail: es ? 'Guarda tu número de confirmación oficial de eFileTexas.' : 'Save your official eFileTexas confirmation envelope number.',
          actionCue: es ? 'Clic para abrir →' : 'Click to open →',
        },
        peg_rules: {
          icon: '📚',
          title: es ? 'Biblioteca Legal 3D' : '3D Law Library',
          detail: es ? 'Entra a la Biblioteca Legal con pantalla de videos educativos.' : 'Step straight into the 3D Law Library & Edu Video Theater.',
          actionCue: es ? 'Clic para entrar →' : 'Click to enter →',
        },
        peg_map: {
          icon: '🗺️',
          title: es ? 'Mapa del Tribunal' : 'Courthouse Floor Map',
          detail: es ? 'Abre el grafo interactivo de todas las salas del tribunal.' : 'Opens the interactive node-and-path Courthouse Map.',
          actionCue: es ? 'Clic para abrir →' : 'Click to open →',
        },
        peg_calendar: {
          icon: '📅',
          title: es ? 'Plazos del Tribunal' : 'Court Deadlines',
          detail: es ? 'Consulta los relojes procesales de Texas.' : 'View your Texas statutory court deadlines.',
          actionCue: es ? 'Clic para abrir →' : 'Click to open →',
        },
      };
      return map[st] || null;
    }

    if (this.activeScene === 'law_library' && (obj.userData.lawProjectionScreen || obj.userData.lawStation)) {
      const st = (obj.userData.lawStation as LawLibraryStationId) || 'projection_screen';
      if (st === 'draft_notebook') {
        return {
          icon: '📒',
          title: es ? `Cuaderno DRAFT (${this.lawDraftCount} en borrador)` : `DRAFT Notebook (${this.lawDraftCount} working)`,
          detail: es
            ? 'Borradores editables creados a partir de opciones que tú investigaste. No entran a la Caja Fuerte hasta pasar las 4 revisiones.'
            : 'Working drafts pulled from Texas options you researched — auto-filled from your case & held outside your Wall Safe until eFile-ready.',
          actionCue: es ? 'Clic · Abrir Cuaderno DRAFT →' : 'Click · Open DRAFT Notebook →',
        };
      }
      if (st === 'final_notebook') {
        return {
          icon: '📗',
          title: es ? `Cuaderno FINAL (${this.lawFinalCount} listos para eFile)` : `FINAL Notebook (${this.lawFinalCount} eFile-Ready)`,
          detail: es
            ? 'Escritos verificados (Portada, TRCP 57, TRCP 21c y PDFs separados) listos para exportar y llevar a Secretaría.'
            : 'Verified eFile-ready filings (Caption, TRCP 57, TRCP 21c & Separate-PDF checked) ready to export and walk to the Clerk.',
          actionCue: es ? 'Clic · Abrir Cuaderno FINAL →' : 'Click · Open FINAL Notebook →',
        };
      }
      if (st === 'templates_shelf') {
        const drawerId = obj.userData.motionDrawer as MotionCabinetDrawerId | undefined;
        const drawerMeta: Record<MotionCabinetDrawerId, { title: string; detail: string }> = {
          early_threshold: {
            title: 'Drawer 1 · Stage 1: Early & Threshold Motions',
            detail: 'Transfer Venue (TRCP 86) · Special Exceptions · Rule 91a Dismiss · Substituted Service · Default Judgment',
          },
          scheduling_case: {
            title: 'Drawer 2 · Stage 2: Deadlines & Case Management',
            detail: 'Continuance (TRCP 251/252) · Extension of Time (TRCP 5) · Remote Appearance (TRCP 21d) · Leave to Amend · Consolidate/Sever',
          },
          discovery_evidence: {
            title: 'Drawer 3 · Stage 3: Discovery & Evidence Motions',
            detail: 'Compel Discovery (TRCP 194/215.1) · Protective Order · Quash Subpoena/Deposition · Withdraw Deemed Admissions',
          },
          dispositive_trial: {
            title: 'Drawer 4 · Stage 4: Dispositive & Trial Motions',
            detail: 'Summary Judgment / Response (TRCP 166a) · Motion in Limine (TRE 103(d)) · Exclude Untimely Evidence (TRCP 193.6)',
          },
          post_judgment: {
            title: 'Drawer 5 · Stage 5: Post-Judgment & Relief Motions',
            detail: 'New Trial / Set Aside Default (TRCP 320/329b/505.3) · Modify Judgment (TRCP 329b(g)) · Verified Reinstate DWOP (TRCP 165a)',
          },
          companions: {
            title: 'Drawer 6 · Companions: Proposed Orders & Sworn Forms',
            detail: 'Proposed Order (Separate PDF) · Texas Unsworn Declaration (CPRC § 132.001) · Business Records Affidavit (TRE 902(10))',
          },
        };
        if (drawerId && drawerMeta[drawerId]) {
          return {
            icon: '🗄️',
            title: drawerMeta[drawerId].title,
            detail: drawerMeta[drawerId].detail,
            actionCue: es ? 'Clic · Abrir Cajón (PDF en Blanco → Acrobat) →' : 'Click · Open Drawer (Blank PDF → Acrobat) →',
          };
        }
        return {
          icon: '🗄️',
          title: es
            ? `Archiveros · Plantillas de Mociones (${this.lawTemplateCount} PDF)`
            : this.lawTemplateCount > 0
              ? `Motion Templates Filing Cabinets (${this.lawTemplateCount} PDF${this.lawTemplateCount === 1 ? '' : 's'})`
              : 'Motion Templates · All 6 Drawers',
          detail: es
            ? 'Haz clic en cualquier cajón etiquetado (Etapas 1–5 y Complementos) o abre todos los cajones para subir PDFs.'
            : 'Click any labeled drawer (Left: Stages 1–4 · Right: Stage 5 & Companions) to pick a motion and launch a blank fillable PDF in Adobe Acrobat.',
          actionCue: es ? 'Clic · Ver Todos los Cajones →' : 'Click · Browse All 6 Drawers →',
        };
      }
      if (st === 'bookshelves') {
        return {
          icon: '📚',
          title: es ? 'Estantes · Catálogo General de Opciones TX' : 'Bookshelves · General Neutral Texas Options',
          detail: es
            ? 'Lista general sin asesoría legal: abre e investiga cualquier opción y sus reglas antes de pasarla a tu Cuaderno DRAFT.'
            : 'General neutral list of Texas filings & motions — research any option’s public rule & requirements before choosing it for your DRAFT Notebook.',
          actionCue: es ? 'Clic · Investigar Opciones →' : 'Click · Research Options →',
        };
      }
      return {
        icon: '🎬',
        title: es ? 'Pantalla · Edu General · Reglas Relevantes · To-Dos' : 'Projection Screen · General Edu · Relevant Rules · To-Dos',
        detail: es
          ? '3 sub-pestañas: Videos Educativos Pro Se, Reglas Relevantes de Texas (texto exacto) y tu Lista Predefinida de Pendientes.'
          : '3 sub-tabs on screen: Pro Se Edu Videos, Relevant Texas Rules (verbatim single-rule viewer), and your Pre-Defined To-Do Checklist.',
        actionCue: es ? 'Clic · Abrir Pantalla →' : 'Click · Open Projection Screen →',
      };
    }

    if (this.activeScene === 'courtroom' && obj.userData.courtStation) {
      const st = obj.userData.courtStation as CourtroomStationId;
      const witCount = this.lastCaseData?.witnesses?.length ?? 0;
      const claimCount = this.lastCaseData?.claim_elements?.length ?? 0;
      const isDef = this.lastCaseData?.party_role === 'defendant';
      const cleanName = (v: string | undefined, fb: string) => (v && !v.includes('[MISSING') ? v.trim() : fb);
      const judgeName = cleanName(this.lastCaseData?.judge_name, es ? 'Juez no asignado' : 'Judge not entered yet');
      const plfName = cleanName(this.lastCaseData?.plaintiff_name, es ? 'Demandante' : 'Plaintiff');
      const defName = cleanName(this.lastCaseData?.defendant_name, es ? 'Demandado' : 'Defendant');

      if (st === 'bench') {
        return {
          icon: '⚖️',
          title: es ? 'Estrado del Juez' : "Judge's Bench",
          detail: es
            ? `${judgeName} · Perfil del tribunal de Texas, órdenes vigentes y registro de resoluciones.`
            : `${judgeName} · Texas court caption, standing orders & rulings log.`,
          actionCue: es ? 'Clic · Perfil Judicial →' : 'Click · Court & Judge Profile →',
        };
      }
      if (st === 'witness_stand') {
        return {
          icon: '🎙️',
          title: es ? 'Estrado de Testigos' : 'Witness Stand',
          detail: es
            ? `${witCount} testigo(s) registrado(s) · Directorio de testigos, pruebas vinculadas y citatorios.`
            : `${witCount} witness(es) listed · Witness directory, linked exhibits & subpoena status.`,
          actionCue: es ? 'Clic · Directorio de Testigos →' : 'Click · Witness Directory →',
        };
      }
      if (st === 'plaintiff_table') {
        if (this.seatSelectionPending) {
          return {
            icon: '⚖️',
            title: es ? 'Mesa del Demandante (Elige tu Asiento)' : 'Plaintiff Counsel Table (Choose Your Seat)',
            detail: es
              ? 'Presentas una reclamación ante un tribunal de Texas. Haz clic para elegir Demandante e iniciar el recorrido.'
              : 'Bringing a claim & asking a Texas court for relief. Click this seat to set your Plaintiff track & start orientation.',
            actionCue: es ? 'Clic · Elegir Asiento de Demandante →' : 'Click · Take Plaintiff Seat →',
          };
        }
        const isMySeat = !isDef;
        return {
          icon: '📋',
          title: `${es ? 'Mesa del Demandante' : 'Plaintiff Counsel Table'}${isMySeat ? (es ? ' (TU ASIENTO)' : ' (YOUR SEAT)') : ''}`,
          detail: isMySeat
            ? (es
                ? `${plfName} · ${claimCount} elemento(s) de prueba, paquete de exhibiciones TX y tarjetas de audiencia.`
                : `${plfName} · ${claimCount} claim-to-proof element(s), TX exhibit packet & foundation bench cards.`)
            : (es
                ? 'Haz clic en esta mesa para cambiar tu rol activo a Demandante en todas las salas del tribunal.'
                : 'Click this counsel table to switch your active role to Plaintiff across all courthouse rooms.'),
          actionCue: isMySeat
            ? (es ? '★ Tu Asiento · Lista de Pruebas →' : '★ Your Seat · Trial Checklist →')
            : (es ? 'Clic · Cambiar a Demandante →' : 'Click · Switch Seat to Plaintiff →'),
        };
      }
      if (st === 'defendant_table') {
        if (this.seatSelectionPending) {
          return {
            icon: '🛡️',
            title: es ? 'Mesa del Demandado (Elige tu Asiento)' : 'Defendant Counsel Table (Choose Your Seat)',
            detail: es
              ? 'Respondes a una demanda o citación en Texas. Haz clic para elegir Demandado e iniciar el recorrido.'
              : 'Responding to a claim or lawsuit filed against you in Texas. Click this seat to set your Defendant track & start orientation.',
            actionCue: es ? 'Clic · Elegir Asiento de Demandado →' : 'Click · Take Defendant Seat →',
          };
        }
        const isMySeat = isDef;
        return {
          icon: '🛡️',
          title: `${es ? 'Mesa del Demandado' : 'Defendant Counsel Table'}${isMySeat ? (es ? ' (TU ASIENTO)' : ' (YOUR SEAT)') : ''}`,
          detail: isMySeat
            ? (es
                ? `${defName} · ${claimCount} elemento(s) de defensa/prueba, auditoría de duplicados y tarjetas.`
                : `${defName} · ${claimCount} defense/proof element(s), duplicate audit & foundation bench cards.`)
            : (es
                ? 'Haz clic en esta mesa para cambiar tu rol activo a Demandado en todas las salas del tribunal.'
                : 'Click this counsel table to switch your active role to Defendant across all courthouse rooms.'),
          actionCue: isMySeat
            ? (es ? '★ Tu Asiento · Lista de Pruebas →' : '★ Your Seat · Trial Checklist →')
            : (es ? 'Clic · Cambiar a Demandado →' : 'Click · Switch Seat to Defendant →'),
        };
      }
      return null;
    }

    if (obj.userData.room) {
      const r = obj.userData.room as RoomId;
      const lobbyMap: Partial<Record<RoomId, HoverIdPayload>> = {
        binder: {
          icon: '🗺️',
          title: es ? 'Podio Central · Mapa del Tribunal' : 'Center Podium · Courthouse Map',
          detail: es
            ? 'Mapa interactivo, Compilar Carpeta PDF, Hoja de Ruta .gov y Configuración.'
            : 'Interactive Courthouse Map, Compile Trial Binder PDF, Quoted Roadmap & Setup.',
          actionCue: es ? 'Clic para abrir →' : 'Click to open Map →',
        },
        clerk: {
          icon: '🪟',
          title: es ? 'Ventanilla de Secretaría (3D)' : "Clerk's Window (3D Room)",
          detail: es
            ? 'Entra al mostrador 3D: guías visuales de e-filing sin rechazos y revisión TRCP 21c.'
            : 'Enter 3D Clerk Workstation: stepped visual e-filing guides, TRCP 21c preflight & audit.',
          actionCue: es ? 'Clic para entrar →' : 'Click to enter →',
        },
        library: {
          icon: '📚',
          title: es ? 'Biblioteca Legal (3D)' : 'Law Library (3D Room)',
          detail: es
            ? 'Entra a la biblioteca con pantalla de proyección de videos educativos Pro Se.'
            : 'Enter the 3D bookcase room with Pro Se Projection Screen Video Theater.',
          actionCue: es ? 'Clic para entrar →' : 'Click to enter →',
        },
        judge: {
          icon: '🖥️',
          title: es ? 'Oficina de Receso Privada (3D)' : 'User Recess Office (3D Room)',
          detail: es
            ? `Tu oficina privada: PC de carga, Caja Fuerte (${sealed} sellados), Carpeta Matriz y Calendario.`
            : `Your private 3D office: Desk PC file hub, Wall Safe (${sealed} sealed), Matrix Binder & Calendar.`,
          actionCue: es ? 'Clic para entrar →' : 'Click to enter →',
        },
        courtroom: {
          icon: '⚖️',
          title: es ? 'Sala de Audiencias (3D)' : 'Courtroom (3D Room)',
          detail: es
            ? 'Entra a la sala 3D: Estrado del Juez, Testigos, Mesas de Demandante/Demandado y galería.'
            : "Enter the 3D Hearing Hall: Judge's Bench, Witness Stand, Plaintiff & Defendant Tables, and gallery.",
          actionCue: es ? 'Clic para entrar →' : 'Click to enter →',
        },
      };
      return lobbyMap[r] || null;
    }

    return null;
  }

  public getActiveScene(): 'lobby' | 'clerk_office' | 'recess_office' | 'law_library' | 'courtroom' {
    return this.activeScene;
  }

  public setWizardFrameCallback(cb: (t: number) => void): void {
    this.onWizardFrame = cb;
  }

  private replaceSprite(
    parent: THREE.Group,
    oldSprite: THREE.Sprite,
    title: string,
    sub: string,
    accent: string,
    scale: number,
  ): THREE.Sprite {
    const pos = oldSprite.position.clone();
    parent.remove(oldSprite);
    oldSprite.material.map?.dispose();
    oldSprite.material.dispose();
    const next = makeLabelSprite(title, sub, accent, scale);
    next.position.copy(pos);
    parent.add(next);
    return next;
  }

  public setLanguage(lang: LanguageCode): void {
    this.lang = lang;
    if (this.lastCaseData) {
      this.syncCaseVisuals(this.lastCaseData);
    }
  }

  public syncCaseVisuals(caseData: CaseDetail): void {
    this.lastCaseData = caseData;
    const es = this.lang === 'es';

    const sealedCount = caseData.truth.counts.evidence_sealed;
    this.centerLabel = this.replaceSprite(
      this.podiumGrp,
      this.centerLabel,
      es ? 'MAPA DEL TRIBUNAL' : 'COURTHOUSE MAP',
      sealedCount > 0
        ? `${sealedCount} ${es ? 'ARCHIVOS' : 'FILES'} · ${es ? 'DIRECTORIO' : 'CASE DIRECTORY'}`
        : es ? 'DIRECTORIO Y CARPETA' : 'CASE DIRECTORY & BINDER',
      '#f0ca78',
      0.0072,
    );

    OUTER_STATIONS.forEach((d) => {
      const door = this.doors[d.id];
      if (!door) return;
      let col = d.color;
      let hex = d.hex;
      let sub = es ? d.subEs : d.sub;
      let intensity = 0.75;

      if (d.id === 'clerk') {
        if (caseData.judgment_entered) {
          col = 0x64748b;
          hex = '#94a3b8';
          sub = es ? 'POST-FALLO · ENTRAR' : 'POST-JUDGMENT · ENTER';
          intensity = 0.35;
        } else if (caseData.answer_filed) {
          col = 0x3fb950;
          hex = '#7ee787';
          sub = es ? 'PRESENTADO · ENTRAR' : 'FILED · CLICK TO ENTER';
          intensity = 0.95;
        } else {
          col = 0xd4a84f;
          hex = '#f0ca78';
          sub = es ? 'PASO ACTIVO · ENTRAR' : 'ACTIVE · CLICK TO ENTER';
          intensity = 1.35;
        }
      } else if (d.id === 'courtroom') {
        if (caseData.judgment_entered) {
          col = 0x64748b;
          hex = '#94a3b8';
          sub = es ? 'POST-FALLO · ENTRAR' : 'POST-JUDGMENT · ENTER';
          intensity = 0.35;
        } else if (!caseData.answer_filed) {
          col = 0x58a6ff;
          hex = '#8cc4ff';
          sub = es ? 'SALA 3D · CLIC PARA ENTRAR' : '3D HALL · CLICK TO ENTER';
          intensity = 0.72;
        } else {
          col = 0x3fb950;
          hex = '#7ee787';
          sub = es ? 'SALA LISTA · ENTRAR' : 'HEARING HALL · ENTER';
          intensity = 1.05;
        }
      } else if (d.id === 'appeals') {
        if (caseData.judgment_entered) {
          col = 0xf85149;
          hex = '#ff8c82';
          sub = es ? 'ÚNICA OPCIÓN · APELACIÓN' : 'ONLY OPTION · APPEAL CLOCK';
          intensity = 1.35;
        } else {
          col = 0x64748b;
          hex = '#94a3b8';
          sub = es ? 'BLOQUEADO · PRE-FALLO' : 'GATED · PRE-JUDGMENT';
          intensity = 0.25;
        }
      }

      door.glowMat.color.setHex(col);
      door.glowMat.emissive.setHex(col);
      door.glowMat.emissiveIntensity = intensity;
      door.label = this.replaceSprite(door.group, door.label, es ? d.titleEs : d.title, sub, hex, 0.0092);
    });

    // Keep active 3D interior visuals live!
    if (this.activeScene === 'clerk_office') {
      this.rebuildClerkInteriorForCase(caseData);
    } else if (this.activeScene === 'recess_office') {
      this.refreshRecessPcScreen(caseData);
    } else if (this.activeScene === 'courtroom') {
      this.refreshCourtroomVisuals(caseData);
    }
  }

  public focusRoom(roomId: RoomId): void {
    if (this.activeScene !== 'lobby') return;
    const d = this.doors[roomId];
    if (d) {
      const a = d.angle;
      this.camGoalPos = new THREE.Vector3(-Math.cos(a) * 11.8, 8.2, -Math.sin(a) * 11.8);
      this.camGoalTarget = new THREE.Vector3(Math.cos(a) * 14.8, 4.6, Math.sin(a) * 14.8);
      return;
    }
    this.camGoalPos = new THREE.Vector3(0, 8.6, 13.8);
    this.camGoalTarget = new THREE.Vector3(0, 3.1, 0);
  }

  public resetHeroView(): void {
    if (this.activeScene === 'clerk_office') {
      this.camGoalPos = new THREE.Vector3(0, 5.2, 8.8);
      this.camGoalTarget = new THREE.Vector3(0, 3.6, -1.2);
      return;
    }
    if (this.activeScene === 'recess_office') {
      this.camGoalPos = new THREE.Vector3(0, 4.95, 7.6);
      this.camGoalTarget = new THREE.Vector3(0, 3.7, -0.35);
      return;
    }
    if (this.activeScene === 'law_library') {
      this.camGoalPos = new THREE.Vector3(0, 4.5, 5.4);
      this.camGoalTarget = new THREE.Vector3(0, 2.8, -0.4);
      return;
    }
    if (this.activeScene === 'courtroom') {
      this.camGoalPos = new THREE.Vector3(0, 5.3, 9.6);
      this.camGoalTarget = new THREE.Vector3(0, 2.35, -2.0);
      return;
    }
    this.camGoalPos = new THREE.Vector3(0, 9.6, 16.4);
    this.camGoalTarget = new THREE.Vector3(0, 3.6, -2.5);
  }

  private animate = (): void => {
    requestAnimationFrame(this.animate);
    const t = this.clock.getElapsedTime();

    this.mapTableGrp.position.y = 3.05 + Math.sin(t * 0.9) * 0.04;
    this.halo.rotation.z = t * 0.25;

    if (document.body.classList.contains('wizard-open')) {
      if (this.onWizardFrame) this.onWizardFrame(t);
      if (this.activeScene === 'lobby') {
        this.camera.position.x = Math.sin(t * 0.14) * 16.2;
        this.camera.position.z = Math.cos(t * 0.14) * 16.2;
        this.camera.position.y = 9.4;
        this.controls.target.set(0, 3.6, 0);
      }
    } else if (this.camGoalPos && this.camGoalTarget) {
      this.camera.position.lerp(this.camGoalPos, 0.08);
      this.controls.target.lerp(this.camGoalTarget, 0.08);
      if (this.camera.position.distanceTo(this.camGoalPos) < 0.12) {
        this.camGoalPos = null;
        this.camGoalTarget = null;
      }
    }

    if (this.activeScene === 'lobby') {
      for (const g of this.floatingGems) {
        g.position.y = (g.userData.baseY as number) + Math.sin(t * 1.5 + (g.userData.phase as number)) * 0.14;
        g.rotation.y += 0.012;
      }
    } else {
      for (const b of this.clerkFloatingBadges) {
        b.position.y = (b.userData.baseY as number) + Math.sin(t * 1.6 + (b.userData.phase as number)) * 0.05;
      }
      if (this.activeScene === 'law_library' && this.motionDrawerGroups.size > 0) {
        this.motionDrawerGroups.forEach((grp, id) => {
          const targetZ = this.openMotionDrawerId === id ? 0.3 : 0;
          grp.position.z += (targetZ - grp.position.z) * 0.16;
        });
      }
    }

    this.controls.update();
    this.renderer.render(this.scene, this.camera);
  };
}
