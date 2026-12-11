/** Original NCSC / SRLN-aligned Animated Pro Se Educational Video Theater.
 * 100% original procedural 16:9 motion-graphics player with Play/Pause, timeline scrubber,
 * synchronized Closed Captions (EN/ES), chapter jumps, and optional browser voice narration.
 * Zero external video dependencies · Legal Information Only (Non-UPL).
 */
import type { LanguageCode } from '../api/client';

export interface VideoSceneBeat {
  id: string;
  durationSec: number;
  label: string;
  labelEs: string;
  captionEn: string;
  captionEs: string;
  visualKind:
    | 'summons_clock'
    | 'answer_callout'
    | 'sign_and_stamp'
    | 'redact_before_after'
    | 'redact_checklist'
    | 'service_two_paths'
    | 'cert_of_service'
    | 'fee_waiver_flow'
    | 'receipt_stamp'
    | 'outro_non_upl';
}

export interface EduVideoModule {
  id: string;
  num: string;
  titleEn: string;
  titleEs: string;
  ruleBadge: string;
  summaryEn: string;
  summaryEs: string;
  scenes: VideoSceneBeat[];
}

export const EDU_VIDEO_MODULES: EduVideoModule[] = [
  {
    id: 'file_reply',
    num: '01',
    titleEn: 'How to Prepare & File Your Pleading (Petition or Answer)',
    titleEs: 'Cómo Preparar y Presentar tu Escrito (Demanda o Respuesta)',
    ruleBadge: 'Filing Basics · Deadlines',
    summaryEn: 'The 4 essential parts of a clean Texas filing — whether starting a claim as Plaintiff or answering on time as Defendant.',
    summaryEs: 'Las 4 partes esenciales de un escrito claro en Texas, ya sea al iniciar una demanda o al responder a tiempo.',
    scenes: [
      {
        id: 'clock',
        durationSec: 11,
        label: '1. The Deadline Clock',
        labelEs: '1. El Reloj de Plazo',
        captionEn: 'When you receive court papers, a strict countdown starts. Filing a written Answer before the deadline keeps your right to tell your side.',
        captionEs: 'Al recibir papeles del tribunal, empieza un reloj estricto. Presentar tu respuesta escrita a tiempo protege tu derecho a ser escuchado.',
        visualKind: 'summons_clock',
      },
      {
        id: 'answer',
        durationSec: 12,
        label: '2. Anatomy of an Answer',
        labelEs: '2. Partes de la Respuesta',
        captionEn: 'Match four key fields from your summons: the Court Name, the Cause Number, the Party Names, and your clear statement denying or explaining the claim.',
        captionEs: 'Copia cuatro datos exactos de tu citatorio: el Tribunal, el Número de Caso, las Partes y tu respuesta clara.',
        visualKind: 'answer_callout',
      },
      {
        id: 'stamp',
        durationSec: 11,
        label: '3. Sign & File with Clerk',
        labelEs: '3. Firma y Sello del Secretario',
        captionEn: 'Sign and date the bottom, submit through the court e-filing portal or clerk window, and save your file-stamped confirmation copy.',
        captionEs: 'Firma y fecha al final, envíalo por el portal oficial o ventanilla y guarda tu copia con sello de recibido.',
        visualKind: 'sign_and_stamp',
      },
      {
        id: 'outro',
        durationSec: 8,
        label: '4. Reminder',
        labelEs: '4. Recordatorio',
        captionEn: 'Educational overview only — not legal advice. Always verify your exact local deadline printed on your court summons.',
        captionEs: 'Guía educativa solamente — no es asesoría legal. Verifica siempre la fecha límite exacta impresa en tu citatorio.',
        visualKind: 'outro_non_upl',
      },
    ],
  },
  {
    id: 'hide_pii',
    num: '02',
    titleEn: 'Hide Private Info Before e-Filing',
    titleEs: 'Oculta Datos Privados Antes de Presentar',
    ruleBadge: 'Privacy & Redaction',
    summaryEn: 'How to mask Social Security numbers, bank accounts, and children’s names so the court clerk does not reject your PDF.',
    summaryEs: 'Cómo ocultar números de Seguro Social, cuentas bancarias y nombres de menores para evitar rechazos.',
    scenes: [
      {
        id: 'mask',
        durationSec: 12,
        label: '1. What Must Be Hidden',
        labelEs: '1. Qué Debes Ocultar',
        captionEn: 'Court files are usually public records. Before uploading any exhibit, permanently black out SSNs, bank or card numbers, and a minor child’s full name.',
        captionEs: 'Los expedientes suelen ser públicos. Antes de subir pruebas, tapa permanentemente el SSN, cuentas bancarias y nombres de menores.',
        visualKind: 'redact_before_after',
      },
      {
        id: 'check',
        durationSec: 12,
        label: '2. Clerk Rejection Check',
        labelEs: '2. Revisión Anti-Rechazo',
        captionEn: 'Leave only the last 4 digits of account numbers and initials for minors. Never use a semi-transparent highlighter — use solid permanent redaction.',
        captionEs: 'Deja solo los últimos 4 dígitos de cuentas y las iniciales de menores. Usa siempre censura negra sólida, nunca resaltador transparente.',
        visualKind: 'redact_checklist',
      },
      {
        id: 'outro',
        durationSec: 8,
        label: '3. Reminder',
        labelEs: '3. Recordatorio',
        captionEn: 'Clean redaction protects your family’s identity and prevents automatic clerk filing rejections.',
        captionEs: 'Una buena censura protege la identidad de tu familia y evita rechazos automáticos en la secretaría.',
        visualKind: 'outro_non_upl',
      },
    ],
  },
  {
    id: 'send_copy',
    num: '03',
    titleEn: 'Send a Copy to the Other Side',
    titleEs: 'Envía una Copia a la Otra Parte',
    ruleBadge: 'Service of Copies',
    summaryEn: 'Why filing with the court clerk is only half the job — and how a Certificate of Service proves you delivered a copy.',
    summaryEs: 'Por qué entregar al tribunal es solo la mitad y cómo el Certificado de Notificación prueba el envío.',
    scenes: [
      {
        id: 'twopaths',
        durationSec: 12,
        label: '1. Court + Other Party',
        labelEs: '1. Tribunal + Otra Parte',
        captionEn: 'Every time you file a paper with the court, the other side must also receive a copy — via e-service, certified mail, or an approved delivery method.',
        captionEs: 'Cada vez que presentas un escrito al tribunal, la otra parte también debe recibir copia por correo certificado o envío electrónico.',
        visualKind: 'service_two_paths',
      },
      {
        id: 'cert',
        durationSec: 12,
        label: '2. Certificate of Service',
        labelEs: '2. Certificado de Notificación',
        captionEn: 'At the bottom of your last page, complete the Certificate of Service with the exact date, delivery method, recipient address, and your signature.',
        captionEs: 'Al final de tu última página, llena el Certificado de Notificación con la fecha exacta, método de entrega, dirección y tu firma.',
        visualKind: 'cert_of_service',
      },
      {
        id: 'outro',
        durationSec: 8,
        label: '3. Reminder',
        labelEs: '3. Recordatorio',
        captionEn: 'Save your mailing receipt or e-service confirmation so you can prove delivery if asked at your hearing.',
        captionEs: 'Guarda tu recibo postal o confirmación electrónica para demostrar la entrega si el juez lo pregunta.',
        visualKind: 'outro_non_upl',
      },
    ],
  },
  {
    id: 'fee_receipt',
    num: '04',
    titleEn: 'Fee Help & Saving Your Clerk Receipt',
    titleEs: 'Ayuda de Cuotas y Tu Recibo Oficial',
    ruleBadge: 'Fee Waivers · Proof',
    summaryEn: 'How to ask the court to waive filing fees if you cannot afford them, and what to check on your accepted clerk receipt.',
    summaryEs: 'Cómo pedir exención de cuotas si no puedes pagarlas y qué verificar en tu recibo oficial.',
    scenes: [
      {
        id: 'waiver',
        durationSec: 12,
        label: '1. Requesting a Fee Waiver',
        labelEs: '1. Pedir Exención de Cuotas',
        captionEn: 'If court filing fees create financial hardship, you can file a sworn Statement of Inability to Pay (Fee Waiver) alongside your paperwork.',
        captionEs: 'Si las cuotas judiciales causan dificultad económica, puedes presentar una Declaración de Incapacidad de Pago junto con tu escrito.',
        visualKind: 'fee_waiver_flow',
      },
      {
        id: 'receipt',
        durationSec: 12,
        label: '2. Your Accepted Receipt',
        labelEs: '2. Tu Recibo Aceptado',
        captionEn: 'A submitted envelope is not final until the clerk marks it Accepted. Save the official file-stamped PDF showing your envelope ID and filing timestamp.',
        captionEs: 'Un envío no es definitivo hasta que la secretaría lo marca Aceptado. Guarda el PDF sellado con el número de sobre y hora exacta.',
        visualKind: 'receipt_stamp',
      },
      {
        id: 'outro',
        durationSec: 8,
        label: '3. Reminder',
        labelEs: '3. Recordatorio',
        captionEn: 'Keep every accepted filing receipt organized in your case binder as permanent proof that you met your court deadline.',
        captionEs: 'Guarda cada recibo aceptado en tu carpeta del caso como prueba permanente de que cumpliste a tiempo.',
        visualKind: 'outro_non_upl',
      },
    ],
  },
];

function easeOutCubic(t: number): number {
  const c = Math.max(0, Math.min(1, t));
  return 1 - Math.pow(1 - c, 3);
}

function drawRoundedRect(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  r: number,
): void {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.lineTo(x + w - r, y);
  ctx.quadraticCurveTo(x + w, y, x + w, y + r);
  ctx.lineTo(x + w, y + h - r);
  ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
  ctx.lineTo(x + r, y + h);
  ctx.quadraticCurveTo(x, y + h, x, y + h - r);
  ctx.lineTo(x, y + r);
  ctx.quadraticCurveTo(x, y, x + r, y);
  ctx.closePath();
}

/** Draw one crisp animated motion-graphics frame for the active educational video beat. */
export function drawVideoFrame(
  ctx: CanvasRenderingContext2D,
  mod: EduVideoModule,
  beat: VideoSceneBeat,
  beatProgress: number, // 0..1 inside active scene
  lang: LanguageCode,
): void {
  const W = ctx.canvas.width;
  const H = ctx.canvas.height;
  const es = lang === 'es';
  const p = Math.max(0, Math.min(1, beatProgress));
  const enter = easeOutCubic(Math.min(1, p * 3.2));

  // Rich theater backdrop gradient
  const bg = ctx.createLinearGradient(0, 0, W, H);
  bg.addColorStop(0, '#0b1220');
  bg.addColorStop(1, '#142034');
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, W, H);

  // Subtle architectural grid dots
  ctx.fillStyle = 'rgba(212, 168, 79, 0.08)';
  for (let gx = 40; gx < W; gx += 48) {
    for (let gy = 40; gy < H; gy += 48) {
      ctx.fillRect(gx, gy, 2, 2);
    }
  }

  // Top header bar inside video frame
  ctx.fillStyle = 'rgba(10, 15, 24, 0.72)';
  ctx.fillRect(0, 0, W, 56);
  ctx.fillStyle = '#d4a84f';
  ctx.fillRect(0, 54, W, 2);

  ctx.textAlign = 'left';
  ctx.fillStyle = '#f0ca78';
  ctx.font = 'bold 14px monospace';
  ctx.fillText(`MODULE ${mod.num} · ${(es ? beat.labelEs : beat.label).toUpperCase()}`, 26, 34);

  ctx.textAlign = 'right';
  ctx.fillStyle = '#7ee787';
  ctx.font = 'bold 13px sans-serif';
  ctx.fillText(es ? 'SOLO INFORMACIÓN LEGAL · NON-UPL' : 'LEGAL INFO ONLY · NON-UPL', W - 26, 34);

  // ── SCENE VISUALS ──
  ctx.save();
  ctx.globalAlpha = 0.2 + 0.8 * enter;

  if (beat.visualKind === 'summons_clock') {
    // Left: Court Summons Document Card
    const docX = 110 - (1 - enter) * 40;
    drawRoundedRect(ctx, docX, 115, 290, 320, 12);
    ctx.fillStyle = '#f5f2ea';
    ctx.fill();
    ctx.fillStyle = '#1b2432';
    ctx.textAlign = 'center';
    ctx.font = 'bold 18px Georgia, serif';
    ctx.fillText(es ? 'CITATORIO JUDICIAL' : 'COURT SUMMONS', docX + 145, 162);
    ctx.fillStyle = '#64748b';
    ctx.fillRect(docX + 35, 182, 220, 4);
    for (let i = 0; i < 6; i++) {
      ctx.fillStyle = '#cbd5e1';
      ctx.fillRect(docX + 35, 206 + i * 24, i === 5 ? 140 : 220, 10);
    }
    // Highlighted service date strip
    const pulse = 0.55 + 0.45 * Math.sin(p * Math.PI * 5);
    drawRoundedRect(ctx, docX + 26, 358, 238, 48, 8);
    ctx.fillStyle = `rgba(245, 158, 11, ${0.18 + pulse * 0.22})`;
    ctx.fill();
    ctx.strokeStyle = '#f59e0b';
    ctx.lineWidth = 2.5;
    ctx.stroke();
    ctx.fillStyle = '#78350f';
    ctx.font = 'bold 15px monospace';
    ctx.fillText(es ? 'FECHA RECIBIDA = DÍA 0' : 'DATE SERVED = DAY 0', docX + 145, 388);

    // Connecting arrow
    ctx.strokeStyle = '#f0ca78';
    ctx.lineWidth = 5;
    ctx.beginPath();
    ctx.moveTo(430, 275);
    ctx.lineTo(430 + 95 * enter, 275);
    ctx.stroke();

    // Right: Animated Countdown Clock Dial
    const cx = 695;
    const cy = 275;
    ctx.beginPath();
    ctx.arc(cx, cy, 124, 0, Math.PI * 2);
    ctx.fillStyle = '#101a2a';
    ctx.fill();
    ctx.lineWidth = 8;
    ctx.strokeStyle = '#25354c';
    ctx.stroke();

    // Sweeping deadline arc
    ctx.beginPath();
    ctx.arc(cx, cy, 124, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * Math.min(1, p * 1.15));
    ctx.strokeStyle = p > 0.72 ? '#f59e0b' : '#58a6ff';
    ctx.lineWidth = 10;
    ctx.stroke();

    ctx.textAlign = 'center';
    ctx.fillStyle = '#ffffff';
    ctx.font = 'bold 34px Georgia, serif';
    ctx.fillText(es ? 'A TIEMPO' : 'ON TIME', cx, cy - 6);
    ctx.fillStyle = '#7ee787';
    ctx.font = 'bold 17px sans-serif';
    ctx.fillText(es ? 'Evita Fallo Automático' : 'Stops Default Loss', cx, cy + 30);
  } else if (beat.visualKind === 'answer_callout') {
    // Annotated Written Answer Sheet with animated numbered callout arrows
    const fx = 240;
    const fy = 84;
    drawRoundedRect(ctx, fx, fy, 460, 410, 12);
    ctx.fillStyle = '#f8f6f0';
    ctx.fill();

    ctx.textAlign = 'center';
    ctx.fillStyle = '#111827';
    ctx.font = 'bold 17px Georgia, serif';
    ctx.fillText(es ? 'RESPUESTA ESCRITA DEL DEMANDADO' : "DEFENDANT'S WRITTEN ANSWER", fx + 230, fy + 38);

    const callouts = [
      { y: fy + 58, h: 42, lbl: es ? '1. Tribunal y Número de Caso' : '1. Exact Court Name & Cause No.', side: 'left' },
      { y: fy + 114, h: 48, lbl: es ? '2. Nombres de las Partes' : '2. Plaintiff v. Defendant Names', side: 'right' },
      { y: fy + 178, h: 96, lbl: es ? '3. Negación General / Hechos' : '3. Clear Denial & Defenses', side: 'left' },
      { y: fy + 304, h: 52, lbl: es ? '4. Tu Firma y Contacto' : '4. Signature & Contact Block', side: 'right' },
    ];

    callouts.forEach((c, idx) => {
      const activeAt = idx * 0.22;
      const revealed = p >= activeAt;
      const isFocus = p >= activeAt && p < activeAt + 0.25;
      drawRoundedRect(ctx, fx + 26, c.y, 408, c.h, 6);
      ctx.fillStyle = isFocus ? 'rgba(212, 168, 79, 0.34)' : revealed ? 'rgba(88, 166, 255, 0.14)' : '#e5e7eb';
      ctx.fill();
      ctx.strokeStyle = isFocus ? '#d4a84f' : revealed ? '#3b82f6' : '#cbd5e1';
      ctx.lineWidth = isFocus ? 3 : 1.5;
      ctx.stroke();

      if (revealed) {
        ctx.fillStyle = '#0f172a';
        ctx.textAlign = 'left';
        ctx.font = 'bold 14px sans-serif';
        ctx.fillText(c.lbl, fx + 40, c.y + c.h / 2 + 5);
      }
    });
  } else if (beat.visualKind === 'sign_and_stamp') {
    const cx = W / 2;
    drawRoundedRect(ctx, cx - 220, 102, 440, 356, 14);
    ctx.fillStyle = '#f8f6f0';
    ctx.fill();
    ctx.fillStyle = '#1f2937';
    ctx.textAlign = 'center';
    ctx.font = 'bold 20px Georgia, serif';
    ctx.fillText(es ? 'LISTO PARA PRESENTAR' : 'READY FOR COURT CLERK', cx, 152);
    for (let i = 0; i < 4; i++) {
      ctx.fillStyle = '#cbd5e1';
      ctx.fillRect(cx - 165, 182 + i * 24, 330, 10);
    }
    // Animated signature line
    ctx.strokeStyle = '#1e3a8a';
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(cx - 140, 344);
    ctx.bezierCurveTo(cx - 80, 316, cx - 20, 364, cx - 140 + 240 * Math.min(1, p * 2.2), 336);
    ctx.stroke();
    ctx.fillStyle = '#475569';
    ctx.font = '13px monospace';
    ctx.fillText(es ? 'Firma + Fecha' : 'Signed & Dated', cx, 376);

    // Animated green FILED stamp slamming in at p > 0.45
    if (p > 0.42) {
      const sp = easeOutCubic((p - 0.42) / 0.25);
      ctx.save();
      ctx.translate(cx + 85, 250);
      ctx.rotate(-0.22);
      ctx.scale(1.6 - 0.6 * sp, 1.6 - 0.6 * sp);
      ctx.strokeStyle = '#15803d';
      ctx.lineWidth = 5;
      ctx.strokeRect(-110, -34, 220, 68);
      ctx.fillStyle = 'rgba(22, 163, 74, 0.14)';
      ctx.fillRect(-110, -34, 220, 68);
      ctx.fillStyle = '#15803d';
      ctx.font = 'bold 26px monospace';
      ctx.fillText(es ? 'SELLADO ✓' : 'FILED ✓', 0, 8);
      ctx.restore();
    }
  } else if (beat.visualKind === 'redact_before_after') {
    // Document with animated solid black redaction bars sliding across sensitive data
    const dx = 180;
    const dy = 96;
    drawRoundedRect(ctx, dx, dy, 600, 370, 12);
    ctx.fillStyle = '#f8f6f0';
    ctx.fill();
    ctx.fillStyle = '#111827';
    ctx.textAlign = 'left';
    ctx.font = 'bold 19px Georgia, serif';
    ctx.fillText(es ? 'EJEMPLO DE ANEXO ANTES DE SUBIR' : 'SAMPLE EXHIBIT BEFORE UPLOADING', dx + 36, dy + 46);

    const rows = [
      { label: 'SSN:', raw: '123-45-6789', safe: 'XXX-XX-6789', y: dy + 115 },
      { label: es ? 'Cuenta:' : 'Bank Acct:', raw: '8890-1234-5678', safe: 'XXXX-XXXX-5678', y: dy + 195 },
      { label: es ? 'Menor:' : 'Minor Child:', raw: 'Jordan Vance Jr.', safe: 'J.V. (Initials)', y: dy + 275 },
    ];

    const barProgress = easeOutCubic(Math.max(0, (p - 0.2) * 1.8));
    rows.forEach((r) => {
      ctx.fillStyle = '#334155';
      ctx.font = 'bold 18px sans-serif';
      ctx.fillText(r.label, dx + 38, r.y);
      ctx.fillStyle = '#b91c1c';
      ctx.font = 'bold 20px monospace';
      ctx.fillText(r.raw, dx + 175, r.y);

      // Solid black redaction bar covering sensitive portion
      if (barProgress > 0.02) {
        const bw = 200 * barProgress;
        ctx.fillStyle = '#090d14';
        ctx.fillRect(dx + 170, r.y - 22, bw, 30);
      }
      if (barProgress > 0.85) {
        ctx.fillStyle = '#15803d';
        ctx.font = 'bold 16px monospace';
        ctx.fillText(`→ ${r.safe} ✓`, dx + 392, r.y);
      }
    });
  } else if (beat.visualKind === 'redact_checklist') {
    const cards = [
      { icon: '⬛', title: es ? 'Censura Negra Sólida' : 'Solid Black Redaction', sub: es ? 'Nunca uses resaltador translúcido' : 'Never use transparent marker tools', ok: true },
      { icon: '🔢', title: es ? 'Solo Últimos 4 Dígitos' : 'Keep Only Last 4 Digits', sub: es ? 'SSN, cuentas bancarias y tarjetas' : 'Applies to SSNs, bank & card numbers', ok: true },
      { icon: '🧒', title: es ? 'Solo Iniciales de Menores' : 'Initials Only for Minors', sub: es ? 'Protege la identidad de niños' : 'Protects children in public records', ok: true },
    ];
    cards.forEach((c, idx) => {
      const cy = 110 + idx * 124;
      const show = easeOutCubic(Math.max(0, (p - idx * 0.18) * 2.5));
      ctx.save();
      ctx.globalAlpha = show;
      drawRoundedRect(ctx, 170, cy, 620, 96, 12);
      ctx.fillStyle = '#162336';
      ctx.fill();
      ctx.strokeStyle = '#3fb950';
      ctx.lineWidth = 2.5;
      ctx.stroke();
      ctx.textAlign = 'left';
      ctx.font = '32px sans-serif';
      ctx.fillText(c.icon, 200, cy + 58);
      ctx.fillStyle = '#ffffff';
      ctx.font = 'bold 22px Georgia, serif';
      ctx.fillText(c.title, 260, cy + 44);
      ctx.fillStyle = '#9fb0c6';
      ctx.font = '16px sans-serif';
      ctx.fillText(c.sub, 260, cy + 72);
      ctx.restore();
    });
  } else if (beat.visualKind === 'service_two_paths') {
    // Center You -> Top-Right Court Clerk + Bottom-Right Other Party
    drawRoundedRect(ctx, 84, 214, 190, 120, 14);
    ctx.fillStyle = '#1c2b42';
    ctx.fill();
    ctx.strokeStyle = '#f0ca78';
    ctx.lineWidth = 3;
    ctx.stroke();
    ctx.textAlign = 'center';
    ctx.fillStyle = '#fff';
    ctx.font = 'bold 22px Georgia, serif';
    ctx.fillText(es ? 'TÚ' : 'YOU', 179, 268);
    ctx.fillStyle = '#f0ca78';
    ctx.font = '14px sans-serif';
    ctx.fillText(es ? 'Documento Firmado' : 'Signed Filing', 179, 298);

    const lineP = easeOutCubic(Math.min(1, p * 2.1));
    ctx.strokeStyle = '#58a6ff';
    ctx.lineWidth = 5;
    ctx.beginPath();
    ctx.moveTo(274, 248);
    ctx.lineTo(274 + 270 * lineP, 172);
    ctx.stroke();

    ctx.strokeStyle = '#3fb950';
    ctx.beginPath();
    ctx.moveTo(274, 300);
    ctx.lineTo(274 + 270 * lineP, 376);
    ctx.stroke();

    // Box 1: Court Clerk
    drawRoundedRect(ctx, 550, 114, 310, 118, 14);
    ctx.fillStyle = '#15273d';
    ctx.fill();
    ctx.strokeStyle = '#58a6ff';
    ctx.lineWidth = 3;
    ctx.stroke();
    ctx.fillStyle = '#ffffff';
    ctx.font = 'bold 21px Georgia, serif';
    ctx.fillText(es ? '1. SECRETARÍA (COURT)' : '1. COURT CLERK', 705, 165);
    ctx.fillStyle = '#93c5fd';
    ctx.font = '15px sans-serif';
    ctx.fillText(es ? 'Portal e-File o Ventanilla' : 'e-File Portal or Clerk Window', 705, 198);

    // Box 2: Other Side
    drawRoundedRect(ctx, 550, 318, 310, 118, 14);
    ctx.fillStyle = '#122920';
    ctx.fill();
    ctx.strokeStyle = '#3fb950';
    ctx.lineWidth = 3;
    ctx.stroke();
    ctx.fillStyle = '#ffffff';
    ctx.font = 'bold 21px Georgia, serif';
    ctx.fillText(es ? '2. LA OTRA PARTE' : '2. OTHER SIDE', 705, 369);
    ctx.fillStyle = '#86efac';
    ctx.font = '15px sans-serif';
    ctx.fillText(es ? 'Correo Certificado / e-Service' : 'Certified Mail / e-Service Copy', 705, 402);
  } else if (beat.visualKind === 'cert_of_service') {
    const cx = W / 2;
    drawRoundedRect(ctx, cx - 280, 108, 560, 350, 14);
    ctx.fillStyle = '#f8f6f0';
    ctx.fill();
    ctx.textAlign = 'center';
    ctx.fillStyle = '#111827';
    ctx.font = 'bold 20px Georgia, serif';
    ctx.fillText(es ? 'CERTIFICADO DE NOTIFICACIÓN' : 'CERTIFICATE OF SERVICE', cx, 156);
    const items = [
      es ? '✓ Fecha exacta de envío' : '✓ Exact date copy was sent',
      es ? '✓ Método (e-Service, Correo Certificado, en persona)' : '✓ Delivery method (e-Service, Certified Mail, Hand)',
      es ? '✓ Nombre y dirección/correo del destinatario' : '✓ Recipient full name & email/address',
      es ? '✓ Tu firma al pie de la página' : '✓ Your signature at the bottom of the page',
    ];
    ctx.textAlign = 'left';
    items.forEach((line, idx) => {
      if (p < idx * 0.18) return;
      drawRoundedRect(ctx, cx - 242, 184 + idx * 62, 484, 48, 8);
      ctx.fillStyle = 'rgba(22, 163, 74, 0.12)';
      ctx.fill();
      ctx.strokeStyle = '#16a34a';
      ctx.lineWidth = 1.5;
      ctx.stroke();
      ctx.fillStyle = '#0f172a';
      ctx.font = 'bold 16px sans-serif';
      ctx.fillText(line, cx - 224, 214 + idx * 62);
    });
  } else if (beat.visualKind === 'fee_waiver_flow') {
    const steps = [
      { n: '1', t: es ? 'Declaración Jurada' : 'Sworn Fee Waiver Form', s: es ? 'Muestra ingresos o ayuda pública' : 'Shows income or public benefits' },
      { n: '2', t: es ? 'Preséntala Junto al Escrito' : 'File With Your Paperwork', s: es ? 'No necesitas pagar para entregarla' : 'No upfront fee required to submit' },
      { n: '3', t: es ? 'Guarda la Copia Sellada' : 'Keep Your Stamped Copy', s: es ? 'Cubre cuotas de secretaría' : 'Covers standard clerk filing fees' },
    ];
    steps.forEach((st, idx) => {
      const sx = 92 + idx * 274;
      const show = easeOutCubic(Math.max(0, (p - idx * 0.2) * 2.5));
      ctx.save();
      ctx.globalAlpha = show;
      drawRoundedRect(ctx, sx, 148, 240, 260, 14);
      ctx.fillStyle = '#162235';
      ctx.fill();
      ctx.strokeStyle = '#d4a84f';
      ctx.lineWidth = 2.5;
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(sx + 120, 214, 34, 0, Math.PI * 2);
      ctx.fillStyle = '#d4a84f';
      ctx.fill();
      ctx.textAlign = 'center';
      ctx.fillStyle = '#0f172a';
      ctx.font = 'bold 28px Georgia, serif';
      ctx.fillText(st.n, sx + 120, 224);
      ctx.fillStyle = '#ffffff';
      ctx.font = 'bold 18px Georgia, serif';
      ctx.fillText(st.t, sx + 120, 290);
      ctx.fillStyle = '#9fb0c6';
      ctx.font = '14px sans-serif';
      ctx.fillText(st.s, sx + 120, 326);
      ctx.restore();
    });
  } else if (beat.visualKind === 'receipt_stamp') {
    const cx = W / 2;
    drawRoundedRect(ctx, cx - 270, 108, 540, 348, 14);
    ctx.fillStyle = '#0f1b2c';
    ctx.fill();
    ctx.strokeStyle = '#3fb950';
    ctx.lineWidth = 3;
    ctx.stroke();

    ctx.textAlign = 'center';
    ctx.fillStyle = '#7ee787';
    ctx.font = 'bold 24px monospace';
    ctx.fillText(es ? '✓ SOBRE ACEPTADO POR SECRETARÍA' : '✓ CLERK ENVELOPE ACCEPTED', cx, 162);

    const fields = [
      { k: es ? 'ID DE SOBRE' : 'ENVELOPE ID', v: '#94827104' },
      { k: es ? 'FECHA Y HORA OFICIAL' : 'OFFICIAL TIMESTAMP', v: '2026-03-27 · 02:14 PM' },
      { k: es ? 'ESTADO' : 'STATUS', v: es ? 'ACEPTADO Y ARCHIVADO' : 'ACCEPTED · FILE-STAMPED PDF' },
    ];
    fields.forEach((f, idx) => {
      const fy = 204 + idx * 72;
      drawRoundedRect(ctx, cx - 225, fy, 450, 56, 8);
      ctx.fillStyle = 'rgba(255,255,255,0.05)';
      ctx.fill();
      ctx.textAlign = 'left';
      ctx.fillStyle = '#9fb0c6';
      ctx.font = 'bold 12px monospace';
      ctx.fillText(f.k, cx - 208, fy + 22);
      ctx.fillStyle = '#ffffff';
      ctx.font = 'bold 17px monospace';
      ctx.fillText(f.v, cx - 208, fy + 44);
    });
  } else {
    // Calm Non-UPL Educational Outro Card
    const cx = W / 2;
    drawRoundedRect(ctx, cx - 300, 134, 600, 276, 16);
    ctx.fillStyle = 'rgba(18, 28, 44, 0.92)';
    ctx.fill();
    ctx.strokeStyle = '#d4a84f';
    ctx.lineWidth = 3;
    ctx.stroke();
    ctx.textAlign = 'center';
    ctx.font = '52px sans-serif';
    ctx.fillText('⚖️', cx, 214);
    ctx.fillStyle = '#f0ca78';
    ctx.font = 'bold 26px Georgia, serif';
    ctx.fillText(es ? 'Guía Educativa en Lenguaje Claro' : 'Plain-Language Process Guide', cx, 266);
    ctx.fillStyle = '#cbd5e1';
    ctx.font = '17px sans-serif';
    ctx.fillText(
      es ? 'Información procesal únicamente — no es asesoría legal.' : 'Procedural information only — not legal advice.',
      cx,
      308,
    );
    ctx.fillStyle = '#7ee787';
    ctx.font = 'bold 15px monospace';
    ctx.fillText(es ? 'NCSC / SRLN · ESTÁNDAR PRO SE' : 'NCSC / SRLN · PLAIN-LANGUAGE STANDARD', cx, 356);
  }

  ctx.restore();
}

export class LibraryVideoTheater {
  private readonly hostEl: HTMLElement;
  private lang: LanguageCode;
  private activeModuleIdx = 0;
  private elapsedSec = 0;
  private playing = false;
  private ccEnabled = true;
  private voiceEnabled = false;
  private lastSpokenBeatKey = '';
  private rafId: number | null = null;
  private lastTickMs = 0;

  constructor(hostEl: HTMLElement, lang: LanguageCode) {
    this.hostEl = hostEl;
    this.lang = lang;
    this.renderShell();
    this.drawCurrent();
  }

  public setLanguage(lang: LanguageCode): void {
    this.lang = lang;
    this.stopSpeech();
    this.renderShell();
    this.drawCurrent();
  }

  public startAutoPlay(): void {
    this.elapsedSec = 0;
    this.playing = true;
    this.lastTickMs = performance.now();
    this.syncControlsUi();
    this.loop();
  }

  public destroy(): void {
    this.playing = false;
    if (this.rafId !== null) {
      cancelAnimationFrame(this.rafId);
      this.rafId = null;
    }
    this.stopSpeech();
  }

  private getModule(): EduVideoModule {
    return EDU_VIDEO_MODULES[this.activeModuleIdx] || EDU_VIDEO_MODULES[0];
  }

  private getTotalDuration(mod: EduVideoModule): number {
    return mod.scenes.reduce((acc, s) => acc + s.durationSec, 0);
  }

  private resolveBeat(mod: EduVideoModule, sec: number): { beat: VideoSceneBeat; beatIdx: number; progress: number } {
    let acc = 0;
    for (let i = 0; i < mod.scenes.length; i++) {
      const s = mod.scenes[i];
      if (sec < acc + s.durationSec || i === mod.scenes.length - 1) {
        return {
          beat: s,
          beatIdx: i,
          progress: Math.max(0, Math.min(1, (sec - acc) / s.durationSec)),
        };
      }
      acc += s.durationSec;
    }
    return { beat: mod.scenes[0], beatIdx: 0, progress: 0 };
  }

  private stopSpeech(): void {
    this.lastSpokenBeatKey = '';
    try {
      window.speechSynthesis?.cancel();
    } catch {
      // ignore
    }
  }

  private maybeSpeak(mod: EduVideoModule, beat: VideoSceneBeat): void {
    if (!this.voiceEnabled || !this.playing) return;
    const key = `${mod.id}:${beat.id}:${this.lang}`;
    if (key === this.lastSpokenBeatKey) return;
    this.lastSpokenBeatKey = key;
    try {
      if (!('speechSynthesis' in window)) return;
      window.speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(this.lang === 'es' ? beat.captionEs : beat.captionEn);
      u.lang = this.lang === 'es' ? 'es-US' : 'en-US';
      u.rate = 0.96;
      window.speechSynthesis.speak(u);
    } catch {
      // ignore TTS failures cleanly
    }
  }

  private renderShell(): void {
    const es = this.lang === 'es';
    const mod = this.getModule();
    const total = this.getTotalDuration(mod);

    this.hostEl.innerHTML = `
      <div class="lvt-layout">
        <div class="lvt-stage">
          <div class="lvt-screen-wrap">
            <canvas id="lvt-canvas" width="960" height="540"></canvas>
            <div class="lvt-cc ${this.ccEnabled ? '' : 'hidden'}" id="lvt-cc-box"></div>
          </div>
          <div class="lvt-controls">
            <button type="button" class="btn-brass" id="lvt-play-btn" style="padding:5px 14px;min-width:86px">${this.playing ? '⏸ Pause' : '▶ Play'}</button>
            <input type="range" id="lvt-scrub" min="0" max="${total}" step="0.1" value="${this.elapsedSec.toFixed(1)}" style="flex:1;accent-color:var(--brass-bright);cursor:pointer" aria-label="Video timeline scrubber" />
            <span id="lvt-time" style="font-family:var(--font-mono);font-size:11.5px;color:var(--muted);min-width:74px;text-align:right">0:00 / 0:${String(total).padStart(2, '0')}</span>
            <button type="button" class="chip ${this.ccEnabled ? 'active' : ''}" id="lvt-cc-btn" title="Toggle Closed Captions">CC</button>
            <button type="button" class="chip ${this.voiceEnabled ? 'active' : ''}" id="lvt-voice-btn" title="Toggle Spoken Narration">${this.voiceEnabled ? '🔊 Voice' : '🔇 Voice'}</button>
          </div>
          <div class="lvt-chapters" id="lvt-chapters">
            ${mod.scenes
              .map(
                (sc, idx) =>
                  `<button type="button" class="chip" data-lvt-scene="${idx}">${es ? sc.labelEs : sc.label}</button>`,
              )
              .join('')}
          </div>
        </div>

        <aside class="lvt-playlist">
          <div style="font-size:10.5px;font-weight:700;letter-spacing:0.8px;text-transform:uppercase;color:var(--brass-bright);margin-bottom:8px">
            🎬 ${es ? 'VIDEOS EDUCATIVOS PRO SE' : 'PRO SE EDU VIDEO LIBRARY'}
          </div>
          ${EDU_VIDEO_MODULES.map((m, idx) => {
            const dur = this.getTotalDuration(m);
            const active = idx === this.activeModuleIdx;
            return `
              <button type="button" class="lvt-mod-btn ${active ? 'active' : ''}" data-lvt-mod="${idx}">
                <div style="display:flex;justify-content:space-between;align-items:center;gap:6px">
                  <span style="font-family:var(--font-mono);font-size:10.5px;color:var(--brass-bright);font-weight:700">VIDEO ${m.num}</span>
                  <span class="tag info" style="font-size:9.5px">0:${String(dur).padStart(2, '0')}</span>
                </div>
                <div style="font-weight:700;font-size:12.5px;margin-top:3px;color:#fff">${es ? m.titleEs : m.titleEn}</div>
                <div style="font-size:11px;color:var(--muted);margin-top:2px;line-height:1.35">${es ? m.summaryEs : m.summaryEn}</div>
              </button>
            `;
          }).join('')}
          <div style="margin-top:auto;padding-top:10px;border-top:1px solid var(--border);font-size:10.5px;color:var(--muted);line-height:1.4">
            🛡 <strong>${es ? 'Original y Libre de Derechos:' : '100% Original · Non-UPL:'}</strong> ${es ? 'Guías visuales en lenguaje claro inspiradas en estándares NCSC/SRLN. Solo información procesal.' : 'Plain-language visual guides aligned with NCSC/SRLN & ADA captioning standards. Procedural information only.'}
          </div>
        </aside>
      </div>
    `;

    // Wire controls
    const playBtn = this.hostEl.querySelector<HTMLButtonElement>('#lvt-play-btn');
    if (playBtn) {
      playBtn.onclick = () => {
        const totalDur = this.getTotalDuration(this.getModule());
        if (!this.playing && this.elapsedSec >= totalDur - 0.1) {
          this.elapsedSec = 0;
        }
        this.playing = !this.playing;
        if (this.playing) {
          this.lastTickMs = performance.now();
          this.loop();
        } else {
          this.stopSpeech();
        }
        this.syncControlsUi();
      };
    }

    const scrub = this.hostEl.querySelector<HTMLInputElement>('#lvt-scrub');
    if (scrub) {
      scrub.oninput = () => {
        this.elapsedSec = Number(scrub.value) || 0;
        this.lastSpokenBeatKey = '';
        this.drawCurrent();
      };
    }

    const ccBtn = this.hostEl.querySelector<HTMLButtonElement>('#lvt-cc-btn');
    if (ccBtn) {
      ccBtn.onclick = () => {
        this.ccEnabled = !this.ccEnabled;
        ccBtn.classList.toggle('active', this.ccEnabled);
        this.hostEl.querySelector('#lvt-cc-box')?.classList.toggle('hidden', !this.ccEnabled);
      };
    }

    const voiceBtn = this.hostEl.querySelector<HTMLButtonElement>('#lvt-voice-btn');
    if (voiceBtn) {
      voiceBtn.onclick = () => {
        this.voiceEnabled = !this.voiceEnabled;
        voiceBtn.classList.toggle('active', this.voiceEnabled);
        voiceBtn.textContent = this.voiceEnabled ? '🔊 Voice' : '🔇 Voice';
        if (!this.voiceEnabled) {
          this.stopSpeech();
        } else {
          this.lastSpokenBeatKey = '';
          this.drawCurrent();
        }
      };
    }

    this.hostEl.querySelectorAll<HTMLElement>('[data-lvt-scene]').forEach((btn) => {
      btn.onclick = () => {
        const idx = Number(btn.dataset.lvtScene || 0);
        const curMod = this.getModule();
        let targetSec = 0;
        for (let i = 0; i < idx && i < curMod.scenes.length; i++) {
          targetSec += curMod.scenes[i].durationSec;
        }
        this.elapsedSec = targetSec;
        this.lastSpokenBeatKey = '';
        this.drawCurrent();
      };
    });

    this.hostEl.querySelectorAll<HTMLElement>('[data-lvt-mod]').forEach((btn) => {
      btn.onclick = () => {
        this.activeModuleIdx = Number(btn.dataset.lvtMod || 0);
        this.elapsedSec = 0;
        this.stopSpeech();
        this.playing = true;
        this.lastTickMs = performance.now();
        this.renderShell();
        this.drawCurrent();
        this.loop();
      };
    });
  }

  private syncControlsUi(): void {
    const playBtn = this.hostEl.querySelector<HTMLButtonElement>('#lvt-play-btn');
    if (playBtn) playBtn.textContent = this.playing ? '⏸ Pause' : '▶ Play';
  }

  private drawCurrent(): void {
    const canvas = this.hostEl.querySelector<HTMLCanvasElement>('#lvt-canvas');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const mod = this.getModule();
    const total = this.getTotalDuration(mod);
    const { beat, beatIdx, progress } = this.resolveBeat(mod, this.elapsedSec);

    drawVideoFrame(ctx, mod, beat, progress, this.lang);

    const ccEl = this.hostEl.querySelector<HTMLElement>('#lvt-cc-box');
    if (ccEl) {
      ccEl.textContent = this.lang === 'es' ? beat.captionEs : beat.captionEn;
    }

    const scrub = this.hostEl.querySelector<HTMLInputElement>('#lvt-scrub');
    if (scrub) scrub.value = this.elapsedSec.toFixed(1);

    const timeEl = this.hostEl.querySelector<HTMLElement>('#lvt-time');
    if (timeEl) {
      const curS = Math.floor(this.elapsedSec);
      const totS = Math.floor(total);
      timeEl.textContent = `${Math.floor(curS / 60)}:${String(curS % 60).padStart(2, '0')} / ${Math.floor(totS / 60)}:${String(totS % 60).padStart(2, '0')}`;
    }

    this.hostEl.querySelectorAll<HTMLElement>('[data-lvt-scene]').forEach((btn, idx) => {
      btn.classList.toggle('active', idx === beatIdx);
    });

    this.maybeSpeak(mod, beat);
  }

  private loop = (): void => {
    if (!this.playing) return;
    const now = performance.now();
    const dt = Math.min(0.1, (now - this.lastTickMs) / 1000);
    this.lastTickMs = now;
    const total = this.getTotalDuration(this.getModule());
    this.elapsedSec += dt;
    if (this.elapsedSec >= total) {
      this.elapsedSec = total;
      this.playing = false;
      this.syncControlsUi();
      this.drawCurrent();
      return;
    }
    this.drawCurrent();
    this.rafId = requestAnimationFrame(this.loop);
  };
}
