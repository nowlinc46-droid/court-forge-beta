/**
 * Lightweight procedural CanvasTextures for the Grand Texas Courthouse Hall:
 * veined cream marble, walnut wood grain, limestone plaster, and hall runner carpet.
 * Zero external image requests — instant load, crisp repeat tiling.
 */
import * as THREE from "three";

function makeTex(
  size: number,
  draw: (ctx: CanvasRenderingContext2D, s: number) => void,
  rx = 1,
  ry = 1,
  isColor = true,
): THREE.CanvasTexture {
  const c = document.createElement("canvas");
  c.width = size;
  c.height = size;
  const ctx = c.getContext("2d")!;
  draw(ctx, size);
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(rx, ry);
  tex.anisotropy = 16;
  tex.colorSpace = isColor ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  return tex;
}

export interface HallTextures {
  marble: THREE.CanvasTexture;
  marbleBump: THREE.CanvasTexture;
  marbleRoughness: THREE.CanvasTexture;
  walnut: THREE.CanvasTexture;
  walnutBump: THREE.CanvasTexture;
  walnutRoughness: THREE.CanvasTexture;
  limestone: THREE.CanvasTexture;
  runner: THREE.CanvasTexture;
  coffered: THREE.CanvasTexture;
  carpet: THREE.CanvasTexture;
}

export function createHallTextures(): HallTextures {
  const marble = makeTex(
    1024,
    (ctx, s) => {
      // Warm Calacatta marble base gradient
      const g = ctx.createLinearGradient(0, 0, s, s);
      g.addColorStop(0, "#eee7da");
      g.addColorStop(0.5, "#e5dccb");
      g.addColorStop(1, "#ece5d7");
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, s, s);

      // Subtle mineral clouding
      for (let i = 0; i < 18; i++) {
        const cx = (i * 97 + 41) % s;
        const cy = (i * 131 + 23) % s;
        const rad = 45 + (i % 4) * 28;
        const rg = ctx.createRadialGradient(cx, cy, 4, cx, cy, rad);
        rg.addColorStop(0, i % 2 === 0 ? "rgba(196, 178, 146, 0.14)" : "rgba(255, 252, 245, 0.18)");
        rg.addColorStop(1, "rgba(235, 228, 215, 0)");
        ctx.fillStyle = rg;
        ctx.fillRect(0, 0, s, s);
      }

      // Layered organic marble veining (slate + subtle gold)
      for (let i = 0; i < 18; i++) {
        ctx.strokeStyle = i % 3 === 0 ? "rgba(176, 148, 102, 0.22)" : "rgba(138, 128, 114, 0.24)";
        ctx.lineWidth = 0.8 + (i % 3) * 0.9;
        ctx.beginPath();
        ctx.moveTo((i * 59) % s, 0);
        ctx.bezierCurveTo((i * 83 + 40) % s, s * 0.32, (i * 127 + 20) % s, s * 0.68, (i * 47 + 90) % s, s);
        ctx.stroke();
      }

      // Polished tile bevel + fine grout lines
      ctx.strokeStyle = "rgba(118, 106, 88, 0.34)";
      ctx.lineWidth = 2.5;
      ctx.strokeRect(1, 1, s - 2, s - 2);
      ctx.beginPath();
      ctx.moveTo(s / 2, 0);
      ctx.lineTo(s / 2, s);
      ctx.moveTo(0, s / 2);
      ctx.lineTo(s, s / 2);
      ctx.stroke();

      ctx.strokeStyle = "rgba(255, 252, 246, 0.45)";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(s / 2 + 2, 0);
      ctx.lineTo(s / 2 + 2, s);
      ctx.moveTo(0, s / 2 + 2);
      ctx.lineTo(s, s / 2 + 2);
      ctx.stroke();
    },
    10,
    30,
  );

  const marbleBump = makeTex(
    256,
    (ctx, s) => {
      ctx.fillStyle = "#d8d8d8";
      ctx.fillRect(0, 0, s, s);
      ctx.strokeStyle = "#606060";
      ctx.lineWidth = 3;
      ctx.strokeRect(1, 1, s - 2, s - 2);
      ctx.beginPath();
      ctx.moveTo(s / 2, 0);
      ctx.lineTo(s / 2, s);
      ctx.moveTo(0, s / 2);
      ctx.lineTo(s, s / 2);
      ctx.stroke();
    },
    10,
    30,
    false,
  );

  const marbleRoughness = makeTex(
    512,
    (ctx, s) => {
      // Glossy honed marble tiles (#242424 = roughness ~0.14) with matte grout & soft vein variation
      ctx.fillStyle = "#262626";
      ctx.fillRect(0, 0, s, s);
      for (let i = 0; i < 16; i++) {
        ctx.strokeStyle = "rgba(95, 95, 95, 0.35)";
        ctx.lineWidth = 1.5 + (i % 3);
        ctx.beginPath();
        ctx.moveTo((i * 67) % s, 0);
        ctx.bezierCurveTo((i * 91 + 40) % s, s * 0.35, (i * 131 + 20) % s, s * 0.65, (i * 53 + 80) % s, s);
        ctx.stroke();
      }
      ctx.strokeStyle = "#a8a8a8";
      ctx.lineWidth = 4;
      ctx.strokeRect(1, 1, s - 2, s - 2);
      ctx.beginPath();
      ctx.moveTo(s / 2, 0);
      ctx.lineTo(s / 2, s);
      ctx.moveTo(0, s / 2);
      ctx.lineTo(s, s / 2);
      ctx.stroke();
    },
    10,
    30,
    false,
  );

  const walnut = makeTex(
    1024,
    (ctx, s) => {
      const g = ctx.createLinearGradient(0, 0, s, 0);
      g.addColorStop(0, "#5c391f");
      g.addColorStop(0.5, "#6b4325");
      g.addColorStop(1, "#55331b");
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, s, s);

      // Fine organic walnut grain fibers
      for (let y = 0; y < s; y += 2) {
        const wave = Math.sin(y * 0.08) * 14;
        ctx.strokeStyle = y % 6 === 0 ? "rgba(32, 17, 7, 0.28)" : "rgba(155, 106, 62, 0.14)";
        ctx.lineWidth = y % 8 === 0 ? 1.8 : 1;
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.bezierCurveTo(s * 0.33, y + wave * 0.3, s * 0.66, y - wave * 0.3, s, y);
        ctx.stroke();
      }

      // Satin wood plank seams
      ctx.strokeStyle = "rgba(24, 12, 5, 0.55)";
      ctx.lineWidth = 2.5;
      for (let p = 0; p < 4; p++) {
        const py = (p * s) / 4;
        ctx.beginPath();
        ctx.moveTo(0, py);
        ctx.lineTo(s, py);
        ctx.stroke();
      }
    },
    4,
    4,
  );

  const walnutBump = makeTex(
    256,
    (ctx, s) => {
      ctx.fillStyle = "#c8c8c8";
      ctx.fillRect(0, 0, s, s);
      for (let y = 0; y < s; y += 3) {
        ctx.fillStyle = y % 6 === 0 ? "#a0a0a0" : "#dcdcdc";
        ctx.fillRect(0, y, s, 1.5);
      }
      ctx.strokeStyle = "#404040";
      ctx.lineWidth = 3;
      for (let p = 0; p < 4; p++) {
        const py = (p * s) / 4;
        ctx.beginPath();
        ctx.moveTo(0, py);
        ctx.lineTo(s, py);
        ctx.stroke();
      }
    },
    4,
    4,
    false,
  );

  const walnutRoughness = makeTex(
    512,
    (ctx, s) => {
      // Satin hand-rubbed walnut finish (#4d4d4d ~0.30 roughness) with darker glossy pores & matte seams
      ctx.fillStyle = "#4d4d4d";
      ctx.fillRect(0, 0, s, s);
      for (let y = 0; y < s; y += 3) {
        ctx.fillStyle = y % 6 === 0 ? "#383838" : "#5e5e5e";
        ctx.fillRect(0, y, s, 1.5);
      }
      ctx.strokeStyle = "#969696";
      ctx.lineWidth = 4;
      for (let p = 0; p < 4; p++) {
        const py = (p * s) / 4;
        ctx.beginPath();
        ctx.moveTo(0, py);
        ctx.lineTo(s, py);
        ctx.stroke();
      }
    },
    4,
    4,
    false,
  );

  const limestone = makeTex(
    512,
    (ctx, s) => {
      ctx.fillStyle = "#e8dfd0";
      ctx.fillRect(0, 0, s, s);
      // Architectural ashlar stone courses
      ctx.strokeStyle = "rgba(152, 138, 118, 0.22)";
      ctx.lineWidth = 1.5;
      for (let row = 0; row < 4; row++) {
        const ry = (row * s) / 4;
        ctx.beginPath();
        ctx.moveTo(0, ry);
        ctx.lineTo(s, ry);
        ctx.stroke();
        const offset = row % 2 === 0 ? 0 : s / 4;
        for (let col = 0; col < 2; col++) {
          const cx = (col * s) / 2 + offset;
          ctx.beginPath();
          ctx.moveTo(cx % s, ry);
          ctx.lineTo(cx % s, ry + s / 4);
          ctx.stroke();
        }
      }
      for (let i = 0; i < 900; i++) {
        const x = (i * 73) % s;
        const y = (i * 137) % s;
        ctx.fillStyle = i % 2 === 0 ? "rgba(170, 156, 136, 0.14)" : "rgba(255, 250, 240, 0.18)";
        ctx.fillRect(x, y, 3, 2);
      }
    },
    6,
    2,
  );

  const runner = makeTex(
    512,
    (ctx, s) => {
      ctx.fillStyle = "#182840"; // Rich courthouse navy velvet
      ctx.fillRect(0, 0, s, s);
      // Double burnished-gold woven borders
      ctx.fillStyle = "#d9af4a";
      ctx.fillRect(18, 0, 18, s);
      ctx.fillRect(s - 36, 0, 18, s);
      ctx.fillStyle = "#916d22";
      ctx.fillRect(44, 0, 7, s);
      ctx.fillRect(s - 51, 0, 7, s);
      // Subtle plush weave texture
      ctx.fillStyle = "rgba(255, 255, 255, 0.035)";
      for (let y = 0; y < s; y += 6) ctx.fillRect(56, y, s - 112, 2);
    },
    1,
    18,
  );

  const coffered = makeTex(
    512,
    (ctx, s) => {
      // Architectural recessed plaster ceiling coffers with warm bevel shadows & subtle gold inner trim
      ctx.fillStyle = "#e6ded0";
      ctx.fillRect(0, 0, s, s);
      const pad = 26;
      ctx.fillStyle = "#d9cfbe";
      ctx.fillRect(pad, pad, s - pad * 2, s - pad * 2);
      ctx.strokeStyle = "#b3a48e";
      ctx.lineWidth = 8;
      ctx.strokeRect(pad, pad, s - pad * 2, s - pad * 2);
      ctx.fillStyle = "#eee7da";
      ctx.fillRect(pad + 18, pad + 18, s - (pad + 18) * 2, s - (pad + 18) * 2);
      ctx.strokeStyle = "rgba(196, 158, 78, 0.45)";
      ctx.lineWidth = 2.5;
      ctx.strokeRect(pad + 22, pad + 22, s - (pad + 22) * 2, s - (pad + 22) * 2);
    },
    4,
    12,
  );

  const carpet = makeTex(
    512,
    (ctx, s) => {
      // Woven courthouse wool rug texture with double burnished-gold border frame
      ctx.fillStyle = "#ffffff";
      ctx.fillRect(0, 0, s, s);
      ctx.fillStyle = "rgba(0, 0, 0, 0.08)";
      for (let y = 0; y < s; y += 4) {
        ctx.fillRect(0, y, s, 1.5);
      }
      for (let x = 0; x < s; x += 4) {
        ctx.fillRect(x, 0, 1.5, s);
      }
      ctx.strokeStyle = "rgba(217, 175, 74, 0.65)";
      ctx.lineWidth = 14;
      ctx.strokeRect(22, 22, s - 44, s - 44);
      ctx.strokeStyle = "rgba(217, 175, 74, 0.38)";
      ctx.lineWidth = 4;
      ctx.strokeRect(42, 42, s - 84, s - 84);
    },
    1,
    1,
  );

  return {
    marble,
    marbleBump,
    marbleRoughness,
    walnut,
    walnutBump,
    walnutRoughness,
    limestone,
    runner,
    coffered,
    carpet,
  };
}

/** High-resolution crisp 512x512 readable 2-page Texas filing card texture for Clerk's Office rear wall. */
export function createPetitionBoardTexture(kind: "petition" | "answer"): THREE.CanvasTexture {
  const c = document.createElement("canvas");
  c.width = 640;
  c.height = 540;
  const ctx = c.getContext("2d")!;

  // Pure white archival paper background
  ctx.fillStyle = "#fcfbf7";
  ctx.fillRect(0, 0, c.width, c.height);

  // Subtle double hairline border
  ctx.strokeStyle = "#2b2520";
  ctx.lineWidth = 4;
  ctx.strokeRect(14, 14, c.width - 28, c.height - 28);
  ctx.strokeStyle = "#c9a24b";
  ctx.lineWidth = 2;
  ctx.strokeRect(22, 22, c.width - 44, c.height - 44);

  // Top dark header band
  const accent = kind === "petition" ? "#1f3a5f" : "#6e2323";
  ctx.fillStyle = accent;
  ctx.fillRect(26, 26, c.width - 52, 66);

  ctx.fillStyle = "#f9f4e8";
  ctx.font = "bold 24px Georgia, serif";
  ctx.textAlign = "center";
  ctx.fillText(
    kind === "petition" ? "PLAINTIFF · ORIGINAL PETITION" : "DEFENDANT · ORIGINAL ANSWER",
    c.width / 2,
    60,
  );
  ctx.font = "15px Georgia, serif";
  ctx.fillStyle = "#e6d2a2";
  ctx.fillText(
    kind === "petition" ? "TX Civil Track 1 · 2-Page Fillable Form (Doc #1)" : "TX Civil Track 2 · 2-Page Fillable Form (Doc #5)",
    c.width / 2,
    82,
  );

  // Court caption block
  ctx.textAlign = "left";
  ctx.fillStyle = "#1a1815";
  ctx.font = "bold 17px Georgia, serif";
  ctx.fillText("IN THE [JUSTICE / COUNTY / DISTRICT] COURT", 44, 124);
  ctx.font = "15px Georgia, serif";
  ctx.fillText("OF ________________ COUNTY, TEXAS   |   CAUSE NO. ________", 44, 148);

  // Divider rule
  ctx.strokeStyle = "#8a7d68";
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.moveTo(44, 162);
  ctx.lineTo(c.width - 44, 162);
  ctx.stroke();

  // Readable checklist rows matching the 2-page Texas filing standard
  const rows =
    kind === "petition"
      ? [
          "☑  1. Parties & Service of Citation (TRCP 99 / 106)",
          "☑  2. Discovery & Relief Level (TRCP 47 & 190.2)",
          "☑  3. Grounds for Claim & Core Facts (No Offers)",
          "☑  4. Pre-Suit Notice & Limitations Anchors",
          "☑  5. Relief Requested & Exhibits Referenced",
          "☑  6. Email Service & CPRC § 132.001 Declaration",
        ]
      : [
          "☑  1. Caption, Cause No. & Appearance (TRCP 121)",
          "☑  2. General Denial (TRCP 92 — Puts All at Issue)",
          "☑  3. Affirmative Defenses Checklist (TRCP 94)",
          "☑  4. Verified Denials if Applicable (TRCP 93)",
          "☑  5. Optional Counterclaim / Offset Notice",
          "☑  6. Certificate of Service (TRCP 21a) & Signature",
        ];

  ctx.font = "18px Georgia, serif";
  rows.forEach((line, i) => {
    const y = 198 + i * 44;
    ctx.fillStyle = "#1c1a17";
    ctx.fillText(line, 46, y);
    ctx.strokeStyle = "#e2dacb";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(46, y + 12);
    ctx.lineTo(c.width - 46, y + 12);
    ctx.stroke();
  });

  // Bottom clickable callout strip
  ctx.fillStyle = "#efe7d6";
  ctx.fillRect(36, c.height - 76, c.width - 72, 42);
  ctx.strokeStyle = accent;
  ctx.lineWidth = 1.5;
  ctx.strokeRect(36, c.height - 76, c.width - 72, 42);
  ctx.fillStyle = accent;
  ctx.font = "bold 17px Georgia, serif";
  ctx.textAlign = "center";
  ctx.fillText(
    kind === "petition" ? "CLICK TO OPEN eFILE & PETITION DESK (S08)" : "CLICK TO OPEN ANSWER & DEFAULT WATCH (S10)",
    c.width / 2,
    c.height - 49,
  );

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 8;
  return tex;
}
