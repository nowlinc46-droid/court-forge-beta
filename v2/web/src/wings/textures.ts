/**
 * Lightweight procedural CanvasTextures for the Grand Texas Courthouse Hall:
 * veined cream marble, walnut wood grain, limestone plaster, and hall runner carpet.
 * Zero external image requests — instant load, crisp repeat tiling.
 */
import * as THREE from "three";

function makeTex(size: number, draw: (ctx: CanvasRenderingContext2D, s: number) => void, rx = 1, ry = 1): THREE.CanvasTexture {
  const c = document.createElement("canvas");
  c.width = size;
  c.height = size;
  const ctx = c.getContext("2d")!;
  draw(ctx, size);
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(rx, ry);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

export interface HallTextures {
  marble: THREE.CanvasTexture;
  walnut: THREE.CanvasTexture;
  limestone: THREE.CanvasTexture;
  runner: THREE.CanvasTexture;
}

export function createHallTextures(): HallTextures {
  const marble = makeTex(
    256,
    (ctx, s) => {
      ctx.fillStyle = "#e8e0d0";
      ctx.fillRect(0, 0, s, s);
      // Soft diagonal marble veining
      ctx.strokeStyle = "rgba(165, 152, 132, 0.28)";
      for (let i = 0; i < 12; i++) {
        ctx.lineWidth = 1 + (i % 3);
        ctx.beginPath();
        ctx.moveTo((i * 37) % s, 0);
        ctx.bezierCurveTo((i * 53) % s, s * 0.35, (i * 89) % s, s * 0.7, (i * 29 + 60) % s, s);
        ctx.stroke();
      }
      // Tile grout lines
      ctx.strokeStyle = "rgba(130, 120, 104, 0.35)";
      ctx.lineWidth = 2;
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
  );

  const walnut = makeTex(
    256,
    (ctx, s) => {
      ctx.fillStyle = "#6c4628";
      ctx.fillRect(0, 0, s, s);
      for (let y = 0; y < s; y += 3) {
        ctx.fillStyle = y % 6 === 0 ? "rgba(42, 24, 12, 0.22)" : "rgba(135, 92, 54, 0.14)";
        ctx.fillRect(0, y, s, 2);
      }
      // Plank seams
      ctx.strokeStyle = "rgba(32, 18, 9, 0.45)";
      ctx.lineWidth = 2;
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

  const limestone = makeTex(
    256,
    (ctx, s) => {
      ctx.fillStyle = "#ebe4d6";
      ctx.fillRect(0, 0, s, s);
      for (let i = 0; i < 650; i++) {
        const x = (i * 73) % s;
        const y = (i * 137) % s;
        ctx.fillStyle = i % 2 === 0 ? "rgba(180, 168, 148, 0.18)" : "rgba(255, 250, 242, 0.2)";
        ctx.fillRect(x, y, 3, 2);
      }
    },
    6,
    2,
  );

  const runner = makeTex(
    256,
    (ctx, s) => {
      ctx.fillStyle = "#1f324d"; // Deep Texas courthouse navy
      ctx.fillRect(0, 0, s, s);
      // Gold woven borders along left & right edges
      ctx.fillStyle = "#d4a843";
      ctx.fillRect(10, 0, 10, s);
      ctx.fillRect(s - 20, 0, 10, s);
      ctx.fillStyle = "#8a6820";
      ctx.fillRect(24, 0, 4, s);
      ctx.fillRect(s - 28, 0, 4, s);
      // Subtle carpet weave
      ctx.fillStyle = "rgba(255, 255, 255, 0.04)";
      for (let y = 0; y < s; y += 6) ctx.fillRect(30, y, s - 60, 2);
    },
    1,
    18,
  );

  return { marble, walnut, limestone, runner };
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
