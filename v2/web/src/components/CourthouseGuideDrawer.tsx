import { useEffect, useRef, useState } from "react";
import { api, ApiError, type GuideNavAction, type PipelineData, type PipelineStage } from "../api";
import { speak, stopSpeaking } from "../edu/speak";
import { COURTHOUSE_ROOMS } from "../map";
import { useUi } from "../store";

interface SpeechRecInstance {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  onresult: ((ev: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

interface GuideGateInfo {
  id: string;
  station_id: string;
  title: string;
  guide_says: string;
  hint: string;
  passed: boolean;
  missing: string;
  handoff_line: string;
  deliverables: string[];
}

interface GuideStatus {
  station_id: string;
  greeting: string;
  primary_action: { label: string; station_id: string; hint: string };
  guided_questions: string[];
  municipal_step?: number;
  current_gate?: GuideGateInfo;
  next_gate?: { id: string; station_id: string; title: string; handoff_line: string } | null;
  current_gate_passed?: boolean;
  missing_for_gate?: string;
  viewed_ahead?: boolean;
  step_index?: number;
  step_total?: number;
  counts: { pending_cards: number; accepted_facts: number; exhibits: number; unindexed_media: number };
  progress_summary: string;
}

type GuidePropKind = "folio" | "clock" | "magnifier" | "book" | "packet" | "citation" | "gavel";

interface StationGuidePersona {
  title: string;
  icon: string;
  accent: string;
  prop: GuidePropKind;
  pageTip: string;
}

function getStationPersona(stationId: string, isBc: boolean, track: string, inHall = false): StationGuidePersona {
  if (inHall) {
    return {
      title: isBc ? "BC COURTHOUSE GUIDE" : "TEXAS COURTHOUSE GUIDE",
      icon: "🧭",
      accent: "#f2c14e",
      prop: "folio",
      pageTip: "Walk through any wing door (Civil, Family, Free City Ticket) or ask me which Texas court track fits your case.",
    };
  }
  const trk = (track || "civil").toLowerCase();
  if (trk === "municipal") {
    return {
      title: "TRAFFIC TICKET GUIDE",
      icon: "🚦",
      accent: "#34d399",
      prop: "clock",
      pageTip: "Ticket Intake -> Accept/Edit/Reject PENDING cards -> Law Library Due Process -> Free Resolution.",
    };
  }
  const s = (stationId || "S01").toUpperCase();
  if (trk === "criminal" && (s === "S01" || s === "S02")) {
    return {
      title: "TEXAS CRIMINAL & RECORD-CLEARING GUIDE",
      icon: "⚖️",
      accent: "#f87171",
      prop: "folio",
      pageTip: "5th/6th Amendment Guardrails Active — pick Expunction (Ch. 55A), Nondisclosure (Ch. 411), Defense Prep, or Code Cure.",
    };
  }
  if (trk === "eviction" && (s === "S01" || s === "S02")) {
    return {
      title: "TEXAS HOUSING & EVICTIONS GUIDE",
      icon: "🏠",
      accent: "#34d399",
      prop: "folio",
      pageTip: "TRCP 510 & Prop. Code Ch. 24/92 — Landlord Eviction, Tenant Defense & 5-Day Appeal, Repair & Remedy, or Writ of Reentry.",
    };
  }
  if (trk === "family" && (s === "S01" || s === "S02")) {
    return {
      title: "TEXAS FAMILY & CUSTODY GUIDE",
      icon: "👨‍👩‍👧",
      accent: "#38bdf8",
      prop: "folio",
      pageTip: "Choose Divorce, SAPCR Custody, or TRO — minor children are automatically redacted to initials (TRCP 21c).",
    };
  }
  if (s === "S01" || s === "S02") {
    return {
      title: "TEXAS CIVIL INTAKE GUIDE",
      icon: "🧭",
      accent: "#f2c14e",
      prop: "folio",
      pageTip: "Choose Plaintiff or Defendant, drop papers, and tap ✓ Accept / ✕ Cut on PENDING cards.",
    };
  }
  if (s === "S03") {
    return {
      title: "DEADLINE CLOCKS GUIDE",
      icon: "⏱️",
      accent: "#38bdf8",
      prop: "clock",
      pageTip: isBc
        ? "Lock in your BC Limitation Act & Response dates and export to your calendar."
        : "Lock in your Texas statutory dates and export them to your phone calendar.",
    };
  }
  if (s === "S04") {
    return {
      title: "EVIDENCE VAULT GUIDE",
      icon: "🔍",
      accent: "#34d399",
      prop: "magnifier",
      pageTip: "Run Vision Batch OCR on all photos/PDFs & Cross-Compare for contradictions.",
    };
  }
  if (s === "S05") {
    return {
      title: "LAW LIBRARY GUIDE",
      icon: "📚",
      accent: "#a78bfa",
      prop: "book",
      pageTip: isBc
        ? "Tap any glowing BC rule book or search real court decisions on CanLII."
        : "Tap any glowing Texas rule book or search real appellate opinions.",
    };
  }
  if (s === "S08") {
    return {
      title: isBc ? "FILING WORKBENCH GUIDE" : "EFILE WORKBENCH GUIDE",
      icon: "📦",
      accent: "#fbbf24",
      prop: "packet",
      pageTip: isBc
        ? "Pick CRT, Small Claims, or Supreme Court, polish facts & grab your Attorney Handoff / Brief."
        : "Pick your court tier, polish your facts, and grab your Attorney Handoff / Brief (.zip).",
    };
  }
  if (s === "S09" || s === "S10") {
    return {
      title: isBc ? "SERVICE & RESPONSE GUIDE" : "SERVICE & ANSWER GUIDE",
      icon: "📮",
      accent: "#fb923c",
      prop: "citation",
      pageTip: isBc
        ? "Search BC Corporate Registry, track Affidavit of Service & Response clocks."
        : "Find Registered Agents, track Return of Service (TRCP 107), and check SCRA.",
    };
  }
  return {
    title: "COURTROOM PREP GUIDE",
    icon: "⚖️",
    accent: "#f472b6",
    prop: "gavel",
    pageTip: isBc
      ? "Track Disclosure, Chambers Applications, Pretrial & your Bates-stamped Trial Binder."
      : "Track Discovery, Motions, Pretrial, and compile your Bates-stamped Trial Binder.",
  };
}

/**
 * Forefront Courthouse Guide character illustration matching the 3D Room 1 Guide.
 * Travels with every page/station and dynamically swaps its hand prop & accent aura
 * to match the open station (Clipboard, Stopwatch, Magnifier, Law Book, Packet, Scroll, Gavel).
 */
function CourthouseGuideAvatar({
  size = 96,
  talking = false,
  prop = "folio",
  accent = "#f2c14e",
}: {
  size?: number;
  talking?: boolean;
  prop?: GuidePropKind;
  accent?: string;
}) {
  const height = Math.round(size * 1.88);
  return (
    <svg
      width={size}
      height={height}
      viewBox="0 0 120 228"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
      style={{
        display: "block",
        filter: "drop-shadow(0 12px 20px rgba(0, 0, 0, 0.6))",
        overflow: "visible",
      }}
    >
      <defs>
        <linearGradient id="cfBlazer" x1="30" y1="62" x2="90" y2="146" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#264a78" />
          <stop offset="100%" stopColor="#13253e" />
        </linearGradient>
        <linearGradient id="cfSlacks" x1="36" y1="138" x2="84" y2="212" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#182f4d" />
          <stop offset="100%" stopColor="#0d1b2e" />
        </linearGradient>
        <linearGradient id="cfShoe" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#523018" />
          <stop offset="100%" stopColor="#261408" />
        </linearGradient>
        <linearGradient id="cfBrass" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#fde68a" />
          <stop offset="50%" stopColor="#f2c14e" />
          <stop offset="100%" stopColor="#b88628" />
        </linearGradient>
        <linearGradient id="cfFolio" x1="74" y1="90" x2="108" y2="132" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#7a4422" />
          <stop offset="100%" stopColor="#462410" />
        </linearGradient>
        <radialGradient id="cfSkin" cx="45%" cy="38%" r="60%">
          <stop offset="0%" stopColor="#f2cfa9" />
          <stop offset="100%" stopColor="#d9a679" />
        </radialGradient>
      </defs>

      {/* Station-accented welcome floor ring beneath the Full-Body Guide's shoes */}
      <ellipse
        cx="60"
        cy="218"
        rx="42"
        ry="7.5"
        stroke={accent}
        strokeWidth="2.5"
        fill="rgba(242, 193, 78, 0.14)"
        className="cf-guide-aura"
      />

      <g className={talking ? "cf-guide-talk" : "cf-guide-breathe"}>
        {/* Full-Length Tailored Navy Courthouse Trousers / Legs */}
        <path
          d="M36 136 L58 136 L56 207 L40 207 Z"
          fill="url(#cfSlacks)"
          stroke="#27476e"
          strokeWidth="1.2"
        />
        <path
          d="M62 136 L84 136 L80 207 L64 207 Z"
          fill="url(#cfSlacks)"
          stroke="#27476e"
          strokeWidth="1.2"
        />
        {/* Tailored Center Trouser Creases */}
        <line x1="48" y1="145" x2="47.5" y2="204" stroke="rgba(147, 197, 253, 0.22)" strokeWidth="1" />
        <line x1="72" y1="145" x2="72.5" y2="204" stroke="rgba(147, 197, 253, 0.22)" strokeWidth="1" />

        {/* Polished Leather Courthouse Dress Shoes */}
        <path
          d="M35 213 C35 207, 41 205, 55 206 L56 215 C50 217, 38 217, 35 213 Z"
          fill="url(#cfShoe)"
          stroke="#784825"
          strokeWidth="1"
        />
        <path
          d="M64 206 C78 205, 85 207, 85 213 C82 217, 70 217, 64 215 Z"
          fill="url(#cfShoe)"
          stroke="#784825"
          strokeWidth="1"
        />

        {/* Navy Courthouse Blazer Torso with Tailored Hem & Brass Belt Buckle */}
        <path
          d="M29 142 C28 106, 33 78, 46 72 L74 72 C87 78, 92 106, 91 142 L63 142 L60 135 L57 142 Z"
          fill="url(#cfBlazer)"
          stroke="#3b6496"
          strokeWidth="1.5"
        />
        <rect x="55.5" y="133" width="9" height="5.5" rx="1.2" fill="url(#cfBrass)" />

        {/* Crisp White Shirt & Collar */}
        <path d="M49 72 L60 98 L71 72 Z" fill="#f8fafc" />
        {/* Brass Tie / Courthouse Emblem */}
        <path d="M57.5 76 L62.5 76 L61.5 96 L60 99 L58.5 96 Z" fill="url(#cfBrass)" />

        {/* Blazer Lapels */}
        <path d="M46 72 L56 97 L43 92 Z" fill="#1b3557" stroke="#335b8a" strokeWidth="1" />
        <path d="M74 72 L64 97 L77 92 Z" fill="#1b3557" stroke="#335b8a" strokeWidth="1" />

        {/* Brass Guide Badge on Left Lapel */}
        <circle cx="77" cy="95" r="6" fill="url(#cfBrass)" stroke="#fef3c7" strokeWidth="1" />
        <path d="M77 91.5 L78.2 94.1 L81 94.4 L78.8 96.2 L79.5 99 L77 97.5 L74.5 99 L75.2 96.2 L73 94.4 L75.8 94.1 Z" fill="#1e293b" />

        {/* Left Arm (gentle welcoming gesture) */}
        <path
          d="M32 84 C20 96, 17 112, 23 126 C26 131, 33 130, 35 124 L38 102"
          fill="url(#cfBlazer)"
          stroke="#3b6496"
          strokeWidth="1.3"
        />
        <circle cx="27" cy="126" r="5.5" fill="url(#cfSkin)" />

        {/* Right Arm */}
        <path
          d="M88 84 C98 94, 100 109, 92 121 L81 116 L84 98"
          fill="url(#cfBlazer)"
          stroke="#3b6496"
          strokeWidth="1.3"
        />

        {/* Station-Tailored Hand Prop */}
        {prop === "folio" ? (
          <g>
            <rect x="74" y="102" width="29" height="34" rx="4" transform="rotate(-8 88 119)" fill="url(#cfFolio)" stroke="#d4a843" strokeWidth="1.4" />
            <line x1="80" y1="112" x2="97" y2="110" stroke="#f2c14e" strokeWidth="1.4" strokeLinecap="round" />
            <line x1="81" y1="119" x2="95" y2="117" stroke="rgba(254,243,199,0.55)" strokeWidth="1.2" strokeLinecap="round" />
          </g>
        ) : prop === "clock" ? (
          <g>
            <rect x="86" y="96" width="6" height="5" rx="1.5" fill="#f2c14e" />
            <circle cx="89" cy="115" r="14" fill="#0f172a" stroke="#38bdf8" strokeWidth="2.4" />
            <circle cx="89" cy="115" r="10.5" fill="#e0f2fe" />
            <line x1="89" y1="115" x2="89" y2="108" stroke="#0f172a" strokeWidth="2" strokeLinecap="round" />
            <line x1="89" y1="115" x2="95" y2="117" stroke="#dc2626" strokeWidth="1.8" strokeLinecap="round" />
          </g>
        ) : prop === "magnifier" ? (
          <g>
            <line x1="94" y1="122" x2="104" y2="134" stroke="#7a4422" strokeWidth="4.2" strokeLinecap="round" />
            <circle cx="86" cy="112" r="12.5" fill="rgba(52, 211, 153, 0.25)" stroke="#34d399" strokeWidth="2.8" />
            <path d="M80 107 Q84 103 90 106" stroke="#ecfdf5" strokeWidth="1.6" strokeLinecap="round" />
          </g>
        ) : prop === "book" ? (
          <g>
            <rect x="74" y="103" width="31" height="27" rx="3" transform="rotate(-6 89 116)" fill="#4c1d95" stroke="#a78bfa" strokeWidth="1.6" />
            <line x1="89" y1="103" x2="89" y2="130" stroke="#fde68a" strokeWidth="1.6" />
            <line x1="78" y1="111" x2="86" y2="110" stroke="#e9d5ff" strokeWidth="1.3" />
            <line x1="92" y1="110" x2="101" y2="109" stroke="#e9d5ff" strokeWidth="1.3" />
          </g>
        ) : prop === "packet" ? (
          <g>
            <rect x="73" y="103" width="33" height="26" rx="4" transform="rotate(-5 89 116)" fill="#fef3c7" stroke="#f59e0b" strokeWidth="1.8" />
            <path d="M74 106 L89 117 L105 104" stroke="#d97706" strokeWidth="1.6" fill="none" />
            <circle cx="89" cy="117" r="4" fill="#dc2626" />
          </g>
        ) : prop === "citation" ? (
          <g>
            <rect x="75" y="101" width="27" height="32" rx="4" transform="rotate(-7 88 117)" fill="#fffbeb" stroke="#fb923c" strokeWidth="1.8" />
            <line x1="80" y1="109" x2="97" y2="107" stroke="#9a3412" strokeWidth="1.5" />
            <line x1="81" y1="115" x2="96" y2="113" stroke="#9a3412" strokeWidth="1.3" />
            <circle cx="93" cy="124" r="4.2" fill="#f97316" stroke="#fde68a" strokeWidth="1.1" />
          </g>
        ) : (
          <g>
            <line x1="78" y1="128" x2="96" y2="106" stroke="#7a4422" strokeWidth="3.8" strokeLinecap="round" />
            <rect x="85" y="96" width="20" height="9.5" rx="3" transform="rotate(38 95 101)" fill="#92400e" stroke="#f2c14e" strokeWidth="1.5" />
          </g>
        )}

        {/* Right Hand clasping prop */}
        <circle cx="88" cy="120" r="5.2" fill="url(#cfSkin)" />

        {/* Neck */}
        <rect x="53" y="61" width="14" height="14" rx="5" fill="#d9a679" />

        {/* Head */}
        <g className="cf-guide-head">
          {/* Ears */}
          <circle cx="38.5" cy="45" r="4.5" fill="#dfa97c" />
          <circle cx="81.5" cy="45" r="4.5" fill="#dfa97c" />

          {/* Face */}
          <ellipse cx="60" cy="44" rx="21.5" ry="23" fill="url(#cfSkin)" />

          {/* Neat Dark Hair Cap */}
          <path
            d="M38 41 C37 22, 48 16, 60 16 C73 16, 83 23, 82 41 C78 31, 70 27, 60 27 C49 27, 42 32, 38 41 Z"
            fill="#2b211b"
          />
          <path d="M43 27 C51 21, 67 21, 76 28" stroke="#47382f" strokeWidth="2" strokeLinecap="round" />

          {/* Eyes (subtle blink) */}
          <g className="cf-guide-eyes">
            <circle cx="52" cy="44" r="2.5" fill="#1e293b" />
            <circle cx="68" cy="44" r="2.5" fill="#1e293b" />
            <circle cx="52.8" cy="43.1" r="0.8" fill="#ffffff" />
            <circle cx="68.8" cy="43.1" r="0.8" fill="#ffffff" />
          </g>

          {/* Warm Eyebrows */}
          <path d="M47 38.5 Q52 36.5 56 38.5" stroke="#2b211b" strokeWidth="1.7" strokeLinecap="round" />
          <path d="M64 38.5 Q68 36.5 73 38.5" stroke="#2b211b" strokeWidth="1.7" strokeLinecap="round" />

          {/* Friendly Welcoming Smile */}
          <path
            d={talking ? "M53 53 Q60 59.5 67 53" : "M53 53 Q60 58 67 53"}
            stroke="#6b3e26"
            strokeWidth="2.1"
            strokeLinecap="round"
            fill={talking ? "rgba(107, 62, 38, 0.28)" : "none"}
          />
        </g>
      </g>
    </svg>
  );
}

const GUIDE_KEYFRAMES = `
@keyframes cfGuideBreathe {
  0%, 100% { transform: translateY(0px); }
  50% { transform: translateY(-3px); }
}
@keyframes cfGuideTalk {
  0%, 100% { transform: translateY(0px) rotate(0deg); }
  25% { transform: translateY(-3.5px) rotate(-1.2deg); }
  75% { transform: translateY(-2px) rotate(1.2deg); }
}
@keyframes cfGuideEyes {
  0%, 92%, 100% { transform: scaleY(1); }
  96% { transform: scaleY(0.12); }
}
@keyframes cfGuideAura {
  0%, 100% { opacity: 0.72; }
  50% { opacity: 1; }
}
@keyframes cfGuideTravel {
  0% { opacity: 0.65; transform: translateY(10px) scale(0.95); }
  100% { opacity: 1; transform: translateY(0px) scale(1); }
}
.cf-guide-breathe { animation: cfGuideBreathe 3.4s ease-in-out infinite; transform-origin: 60px 212px; }
.cf-guide-talk { animation: cfGuideTalk 0.9s ease-in-out infinite; transform-origin: 60px 212px; }
.cf-guide-eyes { animation: cfGuideEyes 5.2s ease-in-out infinite; transform-origin: 60px 44px; }
.cf-guide-aura { animation: cfGuideAura 3.4s ease-in-out infinite; }
.cf-guide-travel { animation: cfGuideTravel 0.28s ease-out; }
`;

/**
 * Always-With-You Forefront Courthouse Guide Character & Companion Drawer.
 * Travels with the user across EVERY 3D room and open station modal, dynamically
 * tailoring its hand prop, accent ring, title, page tip, and guided questions.
 */
interface DemoTourBeat {
  title: string;
  narration: string;
  action: GuideNavAction;
}

const DEMO_TOUR_BEATS: DemoTourBeat[] = [
  {
    title: "1/6 · Grand Texas Courthouse Hall",
    narration:
      "Welcome! Sit back — zero clicking or typing required. I'm taking you on a hands-free tour of Tamara Ellis's $4,340 Texas moving-damage case.",
    action: { kind: "hall", station_id: "S01", label: "Grand Hall", auto_navigate: true },
  },
  {
    title: "2/6 · Texas Civil Intake & Law Library (TRCP 21c)",
    narration:
      "At Civil Intake, Tamara chose Plaintiff and spoke her story. TRCP 21c redacted private numbers, PENDING cards captured $4,340 in damages, and the Law Library Projection Screen walked through Due Process.",
    action: { kind: "kiosk", station_id: "S01", label: "Texas Civil Intake", auto_navigate: true },
  },
  {
    title: "3/6 · Statutory Wall Calendar (TRCP 4 Clocks)",
    narration:
      "Next, deterministic Texas clocks computed her 2-year DTPA limitations deadline and 60-day pre-suit notice with automatic TRCP 4 weekend and state-holiday rollovers.",
    action: { kind: "station", station_id: "S03", label: "Wall Calendar", auto_navigate: true },
  },
  {
    title: "4/6 · Evidence Vault (TRE 901 / 902(10))",
    narration:
      "In the Evidence Vault, photos and moving contracts sit in numbered lockers linked 1-to-1 to confirmed facts and stamped for Business Records authentication.",
    action: { kind: "station", station_id: "S04", label: "Evidence Vault", auto_navigate: true },
  },
  {
    title: "5/6 · Wide 3-Bay Clerk's Window & 6-Gate Scanner",
    narration:
      "At the Wide Clerk's Window, our 6-Gate PyMuPDF Pre-Flight Scanner checks her Petition PDF line-by-line before eFileTexas filing, Citation Service, and Answer/Default tracking.",
    action: { kind: "station", station_id: "S08", label: "Clerk's Window", auto_navigate: true },
  },
  {
    title: "6/6 · Grand Courtroom, Civil Mediation & Case Binder",
    narration:
      "Finally, in the Courtroom Wing, Civil Mediation (CPRC Ch. 154 & Rule 11), Trial Prep, Exit Doors, and the 9-page hyperlinked Bates Case Binder complete the record!",
    action: { kind: "station", station_id: "S12", label: "Courtroom & Mediation", auto_navigate: true },
  },
];

export function CourthouseGuideDrawer(props: {
  open: boolean;
  compact?: boolean;
  inHall?: boolean;
  demoMode?: boolean;
  demoTourSignal?: number;
  onRequestDemoTour?: () => void;
  onExitDemoToSignIn?: () => void;
  onToggle: (next: boolean) => void;
  onJumpStation: (stationId: string) => void;
  onNavigateAction?: (action: GuideNavAction) => void;
  onSelectStage?: (stage: PipelineStage) => void;
  onSelectRoom?: (roomId: string) => void;
  onOpenBinder?: () => void;
}) {
  const { caseData, viewing, gateTick, isDev, bumpGate, setCase } = useUi();
  const [status, setStatus] = useState<GuideStatus | null>(null);
  const [devMode, setDevMode] = useState(false);
  const [devNotice, setDevNotice] = useState("");
  const [showDevNotes, setShowDevNotes] = useState(false);
  const [devNotes, setDevNotes] = useState<{ id: string; station_id: string; track: string; note: string; created_at: string }[]>([]);
  const [pipeline, setPipeline] = useState<PipelineData | null>(null);
  const [showMap, setShowMap] = useState(true);
  const [showIdeas, setShowIdeas] = useState(false);
  const [demoAuto, setDemoAuto] = useState(false);
  const [demoBeatIdx, setDemoBeatIdx] = useState(0);
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState<{ role: "user" | "model"; text: string; tier?: string; nav?: GuideNavAction | null }[]>([]);
  const [modelTier, setModelTier] = useState<"flash" | "pro">("flash");
  const [listening, setListening] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [readAloud, setReadAloud] = useState(false);
  const [minimized, setMinimized] = useState(false);
  const guideLeading = !props.demoMode;
  const [autoWalkTarget, setAutoWalkTarget] = useState<{ stationId: string; line: string } | null>(null);
  const recRef = useRef<SpeechRecInstance | null>(null);
  const prevCaseGateRef = useRef<{ caseId: string; gateId: string; stationId: string; handoff: string }>({
    caseId: "",
    gateId: "",
    stationId: "",
    handoff: "",
  });

  const id = caseData?.id ?? "";
  const activeStation = viewing || "S01";
  const isBc = (caseData?.jurisdiction || "TX").toUpperCase() === "BC";
  const activeTrack = (caseData?.track || "civil").toLowerCase();
  const isMunicipal = activeTrack === "municipal";
  const persona = getStationPersona(activeStation, isBc, activeTrack, Boolean(props.inHall));

  useEffect(() => {
    if (!id) return;
    let alive = true;
    api.getGuideStatus(id, activeStation).then((res) => {
      if (!alive) return;
      setStatus(res);
      const nextGateId = res.current_gate?.id || "";
      const nextStation = res.current_gate?.station_id || res.primary_action?.station_id || "";
      const prev = prevCaseGateRef.current;
      if (
        guideLeading &&
        !props.demoMode &&
        prev.caseId === id &&
        prev.gateId &&
        nextGateId &&
        prev.gateId !== nextGateId &&
        prev.gateId !== "cold_start_track" &&
        prev.stationId !== "S02" &&
        nextStation &&
        nextStation !== activeStation
      ) {
        const line = prev.handoff || `Gate cleared! Walking you to ${nextStation}.`;
        setAutoWalkTarget({ stationId: nextStation, line });
        if (readAloud) speak(line);
      }
      prevCaseGateRef.current = {
        caseId: id,
        gateId: nextGateId,
        stationId: nextStation,
        handoff: res.current_gate?.handoff_line || "",
      };
    }).catch(() => null);
    if (!isMunicipal) {
      api.getPipeline(id).then(setPipeline).catch(() => null);
    }
    return () => {
      alive = false;
    };
  }, [id, activeStation, gateTick, caseData?.court_tier, caseData?.role, caseData?.posture, caseData?.cause_number, activeTrack, isMunicipal, props.open, guideLeading, props.demoMode, readAloud]);

  // 2-second auto-walk beat when a gate clears and Guide Leading is ON
  useEffect(() => {
    if (!autoWalkTarget) return;
    const t = window.setTimeout(() => {
      const target = autoWalkTarget.stationId;
      setAutoWalkTarget(null);
      props.onJumpStation(target);
    }, 2000);
    return () => window.clearTimeout(t);
  }, [autoWalkTarget, props]);

  // Clear only error banner when traveling to a new station; keep conversation memory intact
  useEffect(() => {
    setErr("");
  }, [activeStation]);

  // Free-Roam Demo by default: 6-Beat Guided Tour is opt-in via button / demoTourSignal
  const navRef = useRef(props.onNavigateAction);
  navRef.current = props.onNavigateAction;

  useEffect(() => {
    setDemoBeatIdx(0);
    setDemoAuto(false);
  }, [props.demoMode]);

  useEffect(() => {
    if (props.demoMode && props.demoTourSignal && props.demoTourSignal > 0) {
      setDemoBeatIdx(0);
      setDemoAuto(true);
      setMinimized(false);
    }
  }, [props.demoMode, props.demoTourSignal]);

  useEffect(() => {
    if (!props.demoMode || !demoAuto) return;
    const beat = DEMO_TOUR_BEATS[demoBeatIdx];
    if (!beat) return;
    navRef.current?.(beat.action);
    if (readAloud) speak(beat.narration);
    if (demoBeatIdx >= DEMO_TOUR_BEATS.length - 1) return;
    const timer = window.setTimeout(() => {
      setDemoBeatIdx((i) => Math.min(DEMO_TOUR_BEATS.length - 1, i + 1));
    }, 6800);
    return () => window.clearTimeout(timer);
  }, [props.demoMode, demoAuto, demoBeatIdx, readAloud]);

  if (!caseData) return null;

  const toggleVoiceMic = () => {
    if (listening && recRef.current) {
      recRef.current.stop();
      setListening(false);
      return;
    }
    const w = window as unknown as {
      SpeechRecognition?: new () => SpeechRecInstance;
      webkitSpeechRecognition?: new () => SpeechRecInstance;
    };
    const Ctor = w.SpeechRecognition || w.webkitSpeechRecognition;
    if (!Ctor) {
      setErr("Voice dictation is not supported in this browser — type your question below.");
      return;
    }
    try {
      const rec = new Ctor();
      rec.continuous = false;
      rec.interimResults = false;
      rec.lang = "en-US";
      rec.onresult = (ev) => {
        const transcript = ev.results?.[0]?.[0]?.transcript || "";
        if (transcript) setQuestion((prev) => (prev ? `${prev} ${transcript}` : transcript));
      };
      rec.onerror = () => setListening(false);
      rec.onend = () => setListening(false);
      recRef.current = rec;
      setErr("");
      setListening(true);
      rec.start();
    } catch {
      setListening(false);
    }
  };

  const ask = async (q: string) => {
    const clean = q.trim();
    if (!clean || busy) return;
    const prior = messages.slice(-10).map(({ role, text }) => ({ role, text }));
    const chosenTier = modelTier;
    setBusy(true);
    setErr("");
    setMessages((prev) => [...prev, { role: "user", text: clean }]);
    setQuestion("");
    try {
      const res = await api.askAssistant(
        id,
        activeStation,
        clean,
        prior,
        chosenTier,
        isDev && devMode,
        typeof window !== "undefined" ? window.location.href : "",
      );
      setMessages((prev) => [
        ...prev,
        { role: "model", text: res.answer, tier: res.model_tier || chosenTier, nav: res.nav_action || null },
      ]);
      if (readAloud) speak(res.answer);
      if (res.nav_action?.auto_navigate) {
        if (props.onNavigateAction) {
          props.onNavigateAction(res.nav_action);
        } else {
          props.onJumpStation(res.nav_action.station_id);
        }
      }
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not reach your Courthouse Guide right now.");
    } finally {
      setBusy(false);
    }
  };

  // Closed state: actual Guide character traveling with the open page
  if (!props.open) {
    return (
      <>
        <style>{GUIDE_KEYFRAMES}</style>
        <div
          key={activeStation}
          className="cf-guide-travel"
          style={{
            position: "fixed",
            right: 14,
            bottom: 92,
            zIndex: 125,
            display: "flex",
            alignItems: "flex-end",
            gap: 8,
            pointerEvents: "none",
          }}
        >
          {/* Compact station-tailored speech bubble beside the character (always stays visible during 0-input Demo Autopilot!) */}
          {props.demoMode && demoAuto ? (
            <div
              style={{
                pointerEvents: "auto",
                marginBottom: 28,
                width: "min(335px, 74vw)",
                borderRadius: "16px 16px 4px 16px",
                background: "linear-gradient(135deg, rgba(13, 21, 36, 0.98), rgba(26, 48, 79, 0.98))",
                border: "2px solid #f2c14e",
                boxShadow: "0 18px 44px rgba(0,0,0,0.8)",
                padding: "11px 13px",
                color: "#f8fafc",
                display: "flex",
                flexDirection: "column",
                gap: 7,
              }}
            >
              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 6 }}>
                <span style={{ fontSize: 10.5, fontWeight: 900, color: "#f2c14e", letterSpacing: 0.6 }}>
                  🎬 HANDS-FREE GUIDE TOUR · {DEMO_TOUR_BEATS[demoBeatIdx]?.title}
                </span>
                <button
                  type="button"
                  className="chip chip-mini"
                  onClick={() => {
                    stopSpeaking();
                    setDemoAuto(false);
                  }}
                >
                  ⏸ Explore
                </button>
              </div>
              <div style={{ fontSize: 12, lineHeight: 1.44, color: "#f1f5f9" }}>
                {DEMO_TOUR_BEATS[demoBeatIdx]?.narration}
              </div>
              {/* Progress bar across the 6 demo beats */}
              <div style={{ height: 4, borderRadius: 99, background: "rgba(255,255,255,0.14)", overflow: "hidden" }}>
                <div
                  style={{
                    width: `${Math.round(((demoBeatIdx + 1) / DEMO_TOUR_BEATS.length) * 100)}%`,
                    height: "100%",
                    background: "linear-gradient(90deg, #f2c14e, #34d399)",
                    transition: "width 0.4s ease",
                  }}
                />
              </div>
              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 6 }}>
                <button
                  type="button"
                  className="chip chip-mini"
                  onClick={() => setReadAloud((v) => { const n = !v; if (!n) stopSpeaking(); return n; })}
                >
                  {readAloud ? "🔊 Voice On" : "🔇 Voice Off"}
                </button>
                {props.onExitDemoToSignIn ? (
                  <button
                    type="button"
                    className="tap tap-go"
                    style={{ padding: "5px 10px", fontSize: 11.5 }}
                    onClick={() => {
                      stopSpeaking();
                      setDemoAuto(false);
                      props.onExitDemoToSignIn?.();
                    }}
                  >
                    ✨ Start My Free Case →
                  </button>
                ) : null}
              </div>
            </div>
          ) : !minimized && !props.compact ? (
            <div
              style={{
                pointerEvents: "auto",
                marginBottom: 22,
                maxWidth: "min(265px, 62vw)",
                borderRadius: "14px 14px 4px 14px",
                background: "linear-gradient(135deg, rgba(16, 25, 42, 0.96), rgba(31, 58, 95, 0.96))",
                border: `1.5px solid ${persona.accent}`,
                boxShadow: "0 12px 30px rgba(0,0,0,0.65)",
                padding: "8px 11px",
                color: "#f8fafc",
                display: "flex",
                flexDirection: "column",
                gap: 4,
              }}
            >
              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 6 }}>
                <button
                  type="button"
                  onClick={() => props.onToggle(true)}
                  style={{
                    background: "none",
                    border: "none",
                    padding: 0,
                    color: persona.accent,
                    fontSize: 10.5,
                    fontWeight: 800,
                    letterSpacing: 0.5,
                    cursor: "pointer",
                    textAlign: "left",
                  }}
                >
                  {persona.icon} {persona.title}
                </button>
                <button
                  type="button"
                  aria-label="Hide Guide bubble"
                  title="Tuck bubble aside (character stays ready)"
                  onClick={() => setMinimized(true)}
                  style={{
                    background: "rgba(255,255,255,0.08)",
                    border: "1px solid rgba(148,163,184,0.3)",
                    borderRadius: 999,
                    color: "#cbd5e1",
                    fontSize: 10,
                    lineHeight: 1,
                    padding: "2px 6px",
                    cursor: "pointer",
                  }}
                >
                  —
                </button>
              </div>
              <button
                type="button"
                aria-label="Open Courthouse Guide"
                onClick={() => props.onToggle(true)}
                style={{
                  background: "none",
                  border: "none",
                  padding: 0,
                  color: "#f8fafc",
                  fontSize: 11.5,
                  fontWeight: 600,
                  lineHeight: 1.32,
                  cursor: "pointer",
                  textAlign: "left",
                }}
              >
                {status?.greeting || persona.pageTip}
              </button>
              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8, marginTop: 2 }}>
                {isMunicipal ? (
                  <span style={{ fontSize: 10, fontWeight: 800, color: "#34d399" }}>
                    🚦 Step {status?.municipal_step || 1}/4
                  </span>
                ) : !isMunicipal && pipeline ? (
                  <span style={{ fontSize: 10, fontWeight: 800, color: "#f2c14e" }}>
                    📍 {pipeline.stages.filter((s) => s.status === "done").length}/{pipeline.stages.length} Ready
                  </span>
                ) : (
                  <span style={{ fontSize: 10, color: "#94a3b8" }}>Tap to talk</span>
                )}
                {props.demoMode ? (
                  <button
                    type="button"
                    onClick={() => {
                      if (props.onRequestDemoTour) {
                        props.onRequestDemoTour();
                      } else {
                        setDemoBeatIdx(0);
                        setDemoAuto(true);
                      }
                    }}
                    style={{
                      background: "none",
                      border: "none",
                      padding: 0,
                      color: "#f2c14e",
                      fontSize: 10.5,
                      fontWeight: 800,
                      cursor: "pointer",
                    }}
                  >
                    ▶ 6-Beat Tour
                  </button>
                ) : !isMunicipal && status?.primary_action ? (
                  <button
                    type="button"
                    onClick={() => props.onJumpStation(status.primary_action.station_id)}
                    style={{
                      background: "none",
                      border: "none",
                      padding: 0,
                      color: "#86efac",
                      fontSize: 10.5,
                      fontWeight: 800,
                      cursor: "pointer",
                    }}
                  >
                    Walk Me There →
                  </button>
                ) : isMunicipal ? (
                  <button
                    type="button"
                    onClick={() => props.onToggle(true)}
                    style={{
                      background: "none",
                      border: "none",
                      padding: 0,
                      color: "#6ee7b7",
                      fontSize: 10.5,
                      fontWeight: 800,
                      cursor: "pointer",
                    }}
                  >
                    Open Guide →
                  </button>
                ) : null}
              </div>
            </div>
          ) : null}

          {/* Actual Forefront Character Button */}
          <button
            type="button"
            aria-label="Open Courthouse Guide"
            title={`Tap your ${persona.title} for step-by-step help on ${activeStation}`}
            onClick={() => {
              setMinimized(false);
              props.onToggle(true);
            }}
            style={{
              pointerEvents: "auto",
              background: "transparent",
              border: "none",
              padding: 0,
              cursor: "pointer",
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              transition: "transform 0.18s ease",
            }}
          >
            <CourthouseGuideAvatar
              size={minimized ? 58 : 78}
              talking={Boolean(props.demoMode && demoAuto)}
              prop={persona.prop}
              accent={persona.accent}
            />
          </button>
        </div>
      </>
    );
  }

  // Open state: Forefront character stays right beside the open Companion Drawer
  return (
    <>
      <style>{GUIDE_KEYFRAMES}</style>
      <div
        style={{
          position: "fixed",
          right: 14,
          bottom: 92,
          zIndex: 126,
          display: "flex",
          alignItems: "flex-end",
          gap: 10,
          pointerEvents: "none",
          maxWidth: "96vw",
        }}
      >
        <aside
          aria-label="Courthouse Guide Companion"
          style={{
            pointerEvents: "auto",
            width: "min(370px, 84vw)",
            maxHeight: "76vh",
            overflowY: "auto",
            borderRadius: 14,
            background: "rgba(15, 22, 36, 0.97)",
            border: `1.5px solid ${persona.accent}`,
            boxShadow: "0 22px 60px rgba(0,0,0,0.78)",
            color: "#f4efe4",
            display: "flex",
            flexDirection: "column",
          }}
        >
          {/* Header */}
          <div
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              padding: "10px 14px",
              background: isMunicipal
                ? "linear-gradient(90deg, #14362a, #1f3350)"
                : props.demoMode
                  ? "linear-gradient(90deg, #162e4d, #1e293b)"
                  : "linear-gradient(90deg, #1f3350, #2c2117)",
              borderBottom: `1px solid ${persona.accent}66`,
            }}
          >
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <span style={{ fontSize: 18 }}>{props.demoMode ? "🎬" : persona.icon}</span>
              <div>
                <div style={{ fontSize: 12.5, fontWeight: 800, color: props.demoMode ? "#38bdf8" : persona.accent }}>
                  {props.demoMode ? "HANDS-FREE DEMO GUIDE" : persona.title}
                </div>
                <div style={{ fontSize: 10.5, color: "#cbd5e1" }}>{status?.progress_summary || "Step-by-step procedural companion"}</div>
              </div>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: 5 }}>
              {isDev ? (
                <button
                  type="button"
                  title="Developer Runtime Mode (Hydrate & Log Change Orders)"
                  onClick={() => setDevMode((v) => !v)}
                  style={{
                    padding: "3px 8px",
                    borderRadius: 999,
                    fontSize: 10.5,
                    fontWeight: 800,
                    cursor: "pointer",
                    background: devMode ? "rgba(250,204,21,0.28)" : "rgba(255,255,255,0.08)",
                    border: "1px solid rgba(250,204,21,0.6)",
                    color: "#fde047",
                  }}
                >
                  {devMode ? "🛠️ Dev ON" : "🛠️ Dev"}
                </button>
              ) : null}
              {isMunicipal ? (
                <button
                  type="button"
                  title="View 4-Step Ticket Flow"
                  onClick={() => setShowMap((v) => !v)}
                  style={{
                    padding: "3px 8px",
                    borderRadius: 999,
                    fontSize: 10.5,
                    fontWeight: 800,
                    cursor: "pointer",
                    background: showMap ? "rgba(52,211,153,0.25)" : "rgba(255,255,255,0.08)",
                    border: "1px solid rgba(52,211,153,0.55)",
                    color: "#6ee7b7",
                  }}
                >
                  🚦 {status?.municipal_step || 1}/4 Steps {showMap ? "▴" : "▾"}
                </button>
              ) : !isMunicipal && pipeline ? (
                <button
                  type="button"
                  title="Open 7-Stage Courthouse Map & Rooms"
                  onClick={() => setShowMap((v) => !v)}
                  style={{
                    padding: "3px 8px",
                    borderRadius: 999,
                    fontSize: 10.5,
                    fontWeight: 800,
                    cursor: "pointer",
                    background: showMap ? "rgba(242,193,78,0.25)" : "rgba(255,255,255,0.08)",
                    border: "1px solid rgba(242,193,78,0.55)",
                    color: "#fde68a",
                  }}
                >
                  📍 {pipeline.stages.filter((s) => s.status === "done").length}/{pipeline.stages.length} Map {showMap ? "▴" : "▾"}
                </button>
              ) : null}
              <button
                type="button"
                className={readAloud ? "chip chip-mini chip-on" : "chip chip-mini"}
                title="Toggle Read Aloud"
                onClick={() => {
                  const next = !readAloud;
                  setReadAloud(next);
                  if (!next) stopSpeaking();
                }}
              >
                {readAloud ? "🔊" : "🔇"}
              </button>
              <button type="button" className="chip chip-mini" onClick={() => props.onToggle(false)}>
                ✕
              </button>
            </div>
          </div>

          {/* Body */}
          <div style={{ padding: 14, display: "flex", flexDirection: "column", gap: 10, fontSize: 12.5 }}>
            {/* Expandable Inline Ticket 4-Step Tracker (Strictly 1 Step at a Time) */}
            {showMap && isMunicipal ? (
              <div
                style={{
                  padding: "10px 11px",
                  borderRadius: 10,
                  background: "rgba(10, 15, 26, 0.88)",
                  border: "1px solid rgba(52, 211, 153, 0.45)",
                  display: "flex",
                  flexDirection: "column",
                  gap: 6,
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <span style={{ fontSize: 10.5, fontWeight: 800, color: "#6ee7b7", letterSpacing: 0.5 }}>
                    FREE CITY TICKET · 1 STEP AT A TIME
                  </span>
                  <button
                    type="button"
                    onClick={() => setShowMap(false)}
                    style={{ background: "none", border: "none", color: "#94a3b8", fontSize: 10.5, cursor: "pointer" }}
                  >
                    Hide
                  </button>
                </div>
                {[
                  { n: 1, title: "1. Ticket Intake (Photo / PDF or Manual)" },
                  { n: 2, title: "2. Review PENDING Cards (Accept / Edit / Reject)" },
                  { n: 3, title: "3. Law Library Due Process Projection Screen" },
                  { n: 4, title: "4. 100% Free Ticket Resolution Kit ($0)" },
                ].map((step) => {
                  const cur = status?.municipal_step || 1;
                  const done = step.n < cur;
                  const active = step.n === cur;
                  return (
                    <div
                      key={step.n}
                      style={{
                        padding: "5px 8px",
                        borderRadius: 6,
                        fontSize: 11,
                        fontWeight: active ? 800 : 600,
                        background: active ? "rgba(52,211,153,0.16)" : "transparent",
                        border: active ? "1px solid rgba(52,211,153,0.5)" : "1px solid transparent",
                        color: done ? "#86efac" : active ? "#fef3c7" : "#64748b",
                      }}
                    >
                      {done ? "✓ " : active ? "● " : "○ "}
                      {step.title}
                    </div>
                  );
                })}
              </div>
            ) : null}

            {/* End-to-End Station Stepper (Every Station Presented Start to Finish) */}
            {showMap && !isMunicipal && pipeline ? (
              <div
                style={{
                  padding: "10px 11px",
                  borderRadius: 10,
                  background: "rgba(10, 15, 26, 0.88)",
                  border: "1px solid rgba(242, 193, 78, 0.45)",
                  display: "flex",
                  flexDirection: "column",
                  gap: 6,
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <span style={{ fontSize: 10.5, fontWeight: 800, color: "#f2c14e", letterSpacing: 0.5 }}>
                    END-TO-END CASE ROADMAP ({pipeline.completed_count}/{pipeline.total_stages} DONE)
                  </span>
                  <button
                    type="button"
                    onClick={() => setShowMap(false)}
                    style={{ background: "none", border: "none", color: "#94a3b8", fontSize: 10.5, cursor: "pointer" }}
                  >
                    Collapse
                  </button>
                </div>
                <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                  {pipeline.stages.map((st) => {
                    const icon = st.status === "done" ? "✓" : st.status === "current" ? "●" : "○";
                    const col = st.status === "done" ? "#4ade80" : st.status === "current" ? "#f2c14e" : "#94a3b8";
                    return (
                      <button
                        key={st.id}
                        type="button"
                        onClick={() => {
                          setShowMap(false);
                          if (props.onSelectStage) {
                            props.onSelectStage(st);
                          } else {
                            props.onJumpStation(st.target === "kiosk" ? "S01" : st.target);
                          }
                          props.onToggle(false);
                        }}
                        style={{
                          display: "flex",
                          alignItems: "center",
                          justifyContent: "space-between",
                          padding: "5px 8px",
                          borderRadius: 7,
                          background: st.status === "current" ? "rgba(242,193,78,0.12)" : "rgba(255,255,255,0.03)",
                          border: "1px solid rgba(148,163,184,0.18)",
                          color: "#f8fafc",
                          fontSize: 11.5,
                          cursor: "pointer",
                          textAlign: "left",
                        }}
                      >
                        <span>
                          <b style={{ color: col, marginRight: 6 }}>{icon}</b>
                          {st.num}. {st.label}
                        </span>
                        <span style={{ fontSize: 10, color: "#94a3b8" }}>Go →</span>
                      </button>
                    );
                  })}
                </div>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 6, paddingTop: 4, borderTop: "1px solid rgba(148,163,184,0.16)" }}>
                  {COURTHOUSE_ROOMS.map((rm, idx) => (
                    <button
                      key={rm.id}
                      type="button"
                      onClick={() => {
                        setShowMap(false);
                        props.onSelectRoom?.(rm.id);
                        props.onToggle(false);
                      }}
                      style={{
                        background: "none",
                        border: "none",
                        color: "#93c5fd",
                        fontSize: 11,
                        fontWeight: 700,
                        cursor: "pointer",
                        padding: 0,
                        textDecoration: "underline",
                      }}
                    >
                      Room {idx + 1}: {rm.name}
                    </button>
                  ))}
                  <button
                    type="button"
                    onClick={() => {
                      setShowMap(false);
                      props.onJumpStation("S05");
                      props.onToggle(false);
                    }}
                    style={{ background: "none", border: "none", color: "#c4b5fd", fontSize: 11, fontWeight: 700, cursor: "pointer", padding: 0, textDecoration: "underline" }}
                  >
                    Law Library
                  </button>
                  {props.onOpenBinder ? (
                    <button
                      type="button"
                      onClick={() => {
                        setShowMap(false);
                        props.onOpenBinder?.();
                        props.onToggle(false);
                      }}
                      style={{ background: "none", border: "none", color: "#fde68a", fontSize: 11, fontWeight: 700, cursor: "pointer", padding: 0, textDecoration: "underline" }}
                    >
                      Case Binder (.pdf)
                    </button>
                  ) : null}
                </div>
                {pipeline.motion_triggers.some((m) => m.status === "triggered") ? (
                  <div style={{ fontSize: 10.5, color: "#86efac", paddingTop: 2 }}>
                    ⚖️ Active stage triggers:{" "}
                    {pipeline.motion_triggers
                      .filter((m) => m.status === "triggered")
                      .map((m) => m.title)
                      .join(" · ")}
                  </div>
                ) : null}
              </div>
            ) : null}

            {/* Developer-Only Runtime Iteration Panel (Hidden for Non-Dev Users) */}
            {isDev && devMode ? (
              <div
                style={{
                  padding: "10px 11px",
                  borderRadius: 10,
                  background: "rgba(30, 27, 16, 0.92)",
                  border: "1.5px solid rgba(250, 204, 21, 0.65)",
                  display: "flex",
                  flexDirection: "column",
                  gap: 8,
                  fontSize: 11.5,
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <b style={{ color: "#fde047" }}>🛠️ DEV RUNTIME · {caseData.track?.toUpperCase()} · {activeStation}</b>
                  <button
                    type="button"
                    className="chip chip-mini"
                    onClick={async () => {
                      const next = !showDevNotes;
                      setShowDevNotes(next);
                      if (next) {
                        const r = await api.devListNotes().catch(() => ({ notes: [] }));
                        setDevNotes(r.notes || []);
                      }
                    }}
                  >
                    {showDevNotes ? "Hide Notes" : "📋 View Notes"}
                  </button>
                </div>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 5 }}>
                  {(
                    [
                      ["civil_dtpa_ready", "⚡ Civil DTPA"],
                      ["civil_post_service_default", "⚡ Civil Default"],
                      ["eviction_tenant_5day_appeal", "⚡ Eviction 5d"],
                      ["family_divorce_60day", "⚡ Family 60d"],
                      ["municipal_speeding", "⚡ Ticket"],
                    ] as const
                  ).map(([preset, label]) => (
                    <button
                      key={preset}
                      type="button"
                      className="chip chip-mini"
                      disabled={busy}
                      onClick={async () => {
                        setBusy(true);
                        setDevNotice("");
                        try {
                          const h = await api.devHydrateCase(id, preset);
                          const updated = await api.getCase(id);
                          setCase(updated);
                          bumpGate();
                          setDevNotice(`✓ ${h.notice}`);
                        } catch (e) {
                          setDevNotice(e instanceof ApiError ? e.message : "Hydrate failed.");
                        } finally {
                          setBusy(false);
                        }
                      }}
                    >
                      {label}
                    </button>
                  ))}
                  <button
                    type="button"
                    className="chip chip-mini chip-on"
                    disabled={busy}
                    onClick={async () => {
                      const lastModel = [...messages].reverse().find((m) => m.role === "model")?.text || "";
                      const draft = question.trim() || lastModel.slice(0, 400);
                      if (!draft) {
                        setDevNotice("Type a note in the input box or ask Dev Co-Pilot first.");
                        return;
                      }
                      const saved = await api.devSaveNote(id, {
                        station_id: activeStation,
                        note: draft,
                        ui_url: typeof window !== "undefined" ? window.location.href : "",
                      }).catch(() => null);
                      if (saved) {
                        setDevNotice(`📌 Saved Change Order (${saved.station_id})`);
                        if (showDevNotes) {
                          const r = await api.devListNotes().catch(() => ({ notes: [] }));
                          setDevNotes(r.notes || []);
                        }
                      }
                    }}
                  >
                    📌 Log Change Order
                  </button>
                </div>
                {devNotice ? <div style={{ color: "#86efac", fontSize: 11 }}>{devNotice}</div> : null}
                {showDevNotes ? (
                  <div style={{ display: "flex", flexDirection: "column", gap: 4, maxHeight: 150, overflowY: "auto" }}>
                    {devNotes.length === 0 ? (
                      <div style={{ color: "#94a3b8", fontSize: 11 }}>No open dev notes logged yet.</div>
                    ) : (
                      devNotes.map((n) => (
                        <div key={n.id} style={{ padding: "5px 7px", borderRadius: 6, background: "rgba(15,23,42,0.7)", display: "flex", justifyContent: "space-between", gap: 6 }}>
                          <span style={{ fontSize: 11, color: "#f8fafc" }}>
                            <b>[{n.track}/{n.station_id}]</b> {n.note}
                          </span>
                          <button
                            type="button"
                            onClick={async () => {
                              await api.devDeleteNote(n.id).catch(() => null);
                              setDevNotes((prev) => prev.filter((x) => x.id !== n.id));
                            }}
                            style={{ background: "none", border: "none", color: "#fca5a5", cursor: "pointer", fontSize: 11 }}
                          >
                            ✕
                          </button>
                        </div>
                      ))
                    )}
                  </div>
                ) : null}
              </div>
            ) : null}

            {/* 0 · Auto-Walk Beat Banner OR Read-Only Locked-Station Intercept */}
            {autoWalkTarget ? (
              <div
                data-testid="guide-autowalk-banner"
                style={{
                  padding: "9px 11px",
                  borderRadius: 10,
                  background: "rgba(21, 128, 61, 0.25)",
                  border: "1.5px solid #4ade80",
                  display: "flex",
                  flexDirection: "column",
                  gap: 6,
                }}
              >
                <div style={{ fontSize: 11, fontWeight: 800, color: "#86efac" }}>
                  ✓ GATE CLEARED · AUTO-WALKING TO {autoWalkTarget.stationId} IN 2s…
                </div>
                <div style={{ fontSize: 12, color: "#f8fafc" }}>{autoWalkTarget.line}</div>
                <div style={{ display: "flex", gap: 8 }}>
                  <button
                    type="button"
                    className="tap tap-go"
                    style={{ fontSize: 11.5, padding: "5px 10px" }}
                    onClick={() => {
                      const target = autoWalkTarget.stationId;
                      setAutoWalkTarget(null);
                      props.onJumpStation(target);
                    }}
                  >
                    Walk Now ({autoWalkTarget.stationId}) →
                  </button>
                  <button
                    type="button"
                    className="chip chip-mini"
                    onClick={() => setAutoWalkTarget(null)}
                  >
                    Stay Here
                  </button>
                </div>
              </div>
            ) : status?.viewed_ahead && status?.missing_for_gate ? (
              <div
                data-testid="guide-readonly-intercept"
                style={{
                  padding: "9px 11px",
                  borderRadius: 10,
                  background: "rgba(180, 83, 9, 0.22)",
                  border: "1px solid rgba(251, 191, 36, 0.65)",
                  display: "flex",
                  flexDirection: "column",
                  gap: 6,
                }}
              >
                <div style={{ fontSize: 11, fontWeight: 800, color: "#fde68a" }}>
                  🔒 READ-ONLY PREVIEW · GATE {status.current_gate?.station_id || "PREV"} REQUIRED FIRST
                </div>
                <div style={{ fontSize: 12, color: "#fef3c7" }}>
                  This station unlocks after: <b>{status.missing_for_gate}</b>
                </div>
                {status.current_gate?.station_id ? (
                  <button
                    type="button"
                    className="tap tap-go"
                    style={{ fontSize: 11.5, padding: "5px 10px", alignSelf: "flex-start" }}
                    onClick={() => {
                      props.onJumpStation(status.current_gate!.station_id);
                      props.onToggle(false);
                    }}
                  >
                    Go to Blocking Gate ({status.current_gate.station_id}) →
                  </button>
                ) : null}
              </div>
            ) : null}

            {/* 1 · ONE Clear Next Step */}
            <div
              style={{
                padding: "10px 12px",
                borderRadius: 10,
                background: "rgba(31,58,95,0.42)",
                border: `1px solid ${persona.accent}77`,
                display: "flex",
                flexDirection: "column",
                gap: 8,
              }}
            >
              <div style={{ fontSize: 11, fontWeight: 800, color: persona.accent, letterSpacing: 0.6 }}>
                YOUR 1 NEXT STEP RIGHT NOW
              </div>
              <div style={{ lineHeight: 1.45, color: "#f8fafc" }}>
                {status?.greeting || persona.pageTip}
              </div>
              {status?.primary_action?.hint === "Ticket · Family · Housing · Civil" && props.onNavigateAction ? (
                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 6, marginTop: 4 }}>
                  {(
                    [
                      { kind: "ticket", label: "🚦 Traffic Ticket" },
                      { kind: "eviction", label: "🏠 Housing & Eviction" },
                      { kind: "family", label: "👨‍👩‍👧 Family & Custody" },
                      { kind: "kiosk", label: "⚖️ Civil Lawsuit" },
                    ] as const
                  ).map((t) => (
                    <button
                      key={t.kind}
                      type="button"
                      className="tap tap-go"
                      style={{ fontSize: 11.5, padding: "7px 8px" }}
                      onClick={() => {
                        props.onNavigateAction?.({ kind: t.kind, station_id: "S01", label: t.label, auto_navigate: true });
                        props.onToggle(false);
                      }}
                    >
                      {t.label} →
                    </button>
                  ))}
                </div>
              ) : status?.primary_action ? (
                <button
                  type="button"
                  className="tap tap-go"
                  style={{ fontSize: 12.5, padding: "8px 10px" }}
                  onClick={() => {
                    props.onJumpStation(status.primary_action.station_id);
                    props.onToggle(false);
                  }}
                >
                  {status.primary_action.label}
                </button>
              ) : null}
            </div>

            {/* 2 · De-Pilled Question Ideas (Collapsed by Default) */}
            {messages.length === 0 ? (
              <div style={{ display: "flex", flexDirection: "column", gap: 5 }}>
                <button
                  type="button"
                  onClick={() => setShowIdeas((v) => !v)}
                  style={{
                    background: "none",
                    border: "none",
                    padding: 0,
                    color: "#93c5fd",
                    fontSize: 11,
                    fontWeight: 700,
                    cursor: "pointer",
                    textAlign: "left",
                  }}
                >
                  {showIdeas ? "▾ Hide example questions" : "▸ Need a prompt? Show 3 example questions"}
                </button>
                {showIdeas ? (
                  <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                    {(status?.guided_questions || []).map((q) => (
                      <button
                        key={q}
                        type="button"
                        disabled={busy}
                        onClick={() => {
                          setShowIdeas(false);
                          void ask(q);
                        }}
                        style={{
                          background: "rgba(255,255,255,0.04)",
                          border: "1px solid rgba(148,163,184,0.22)",
                          borderRadius: 7,
                          padding: "6px 9px",
                          color: "#e2e8f0",
                          fontSize: 11.5,
                          textAlign: "left",
                          cursor: "pointer",
                        }}
                      >
                        {q}
                      </button>
                    ))}
                  </div>
                ) : null}
              </div>
            ) : null}

            {/* 3 · Multi-Turn Guide Chat Thread */}
            {messages.length > 0 ? (
              <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <span style={{ fontSize: 10.5, fontWeight: 700, color: "#94a3b8", letterSpacing: 0.4 }}>
                    CONVERSATION ({Math.ceil(messages.length / 2)})
                  </span>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => setMessages([])}
                    style={{
                      background: "none",
                      border: "none",
                      color: "#94a3b8",
                      fontSize: 10.5,
                      cursor: "pointer",
                      textDecoration: "underline",
                      padding: 0,
                    }}
                  >
                    Clear chat
                  </button>
                </div>
                <div
                  style={{
                    display: "flex",
                    flexDirection: "column",
                    gap: 6,
                    maxHeight: 260,
                    overflowY: "auto",
                    paddingRight: 2,
                  }}
                >
                  {messages.map((m, idx) => (
                    <div
                      key={idx}
                      style={{
                        padding: "8px 10px",
                        borderRadius: 8,
                        background:
                          m.role === "user"
                            ? "rgba(30, 58, 138, 0.28)"
                            : "rgba(20, 83, 45, 0.25)",
                        border:
                          m.role === "user"
                            ? "1px solid rgba(147, 197, 253, 0.35)"
                            : "1px solid rgba(74, 222, 128, 0.4)",
                        color: m.role === "user" ? "#dbeafe" : "#e2e8f0",
                        fontSize: 12,
                        lineHeight: 1.48,
                        whiteSpace: "pre-wrap",
                      }}
                    >
                      <div style={{ fontSize: 10, fontWeight: 800, color: m.role === "user" ? "#93c5fd" : "#86efac", marginBottom: 2 }}>
                        {m.role === "user" ? "You" : `${persona.icon} ${persona.title}`}
                      </div>
                      {m.text}
                      {m.role === "model" && m.nav ? (
                        <div style={{ marginTop: 6 }}>
                          <button
                            type="button"
                            onClick={() => {
                              if (!m.nav) return;
                              if (props.onNavigateAction) {
                                props.onNavigateAction(m.nav);
                              } else {
                                props.onJumpStation(m.nav.station_id);
                              }
                              props.onToggle(false);
                            }}
                            style={{
                              background: "rgba(52, 211, 153, 0.18)",
                              border: "1px solid rgba(52, 211, 153, 0.55)",
                              borderRadius: 7,
                              padding: "4px 9px",
                              color: "#a7f3d0",
                              fontSize: 11,
                              fontWeight: 800,
                              cursor: "pointer",
                            }}
                          >
                            ▶ {m.nav.label}
                          </button>
                        </div>
                      ) : null}
                    </div>
                  ))}
                </div>
              </div>
            ) : null}
            {busy ? (
              <div
                style={{
                  padding: "9px 11px",
                  borderRadius: 8,
                  background: "rgba(30, 58, 138, 0.22)",
                  border: "1px solid rgba(147, 197, 253, 0.35)",
                  color: "#bfdbfe",
                  fontSize: 12,
                }}
              >
                {persona.icon} Looking up the {isBc ? "BC" : "Texas"} procedure &amp; CourtForge step for {activeStation}…
              </div>
            ) : null}
            {err ? <p className="error" style={{ margin: 0 }}>{err}</p> : null}

            {/* 4 · Rounded Prompt Composer + Bottom Flash/Pro Model Pill & Voice Mic */}
            <div
              style={{
                borderRadius: 12,
                background: "rgba(15, 23, 42, 0.92)",
                border: `1px solid ${listening ? "#34d399" : "rgba(148, 163, 184, 0.35)"}`,
                padding: "7px 9px 6px",
                display: "flex",
                flexDirection: "column",
                gap: 6,
              }}
            >
              <textarea
                rows={2}
                value={question}
                disabled={busy}
                placeholder={
                  listening
                    ? "Listening… speak your question now"
                    : `Ask your ${persona.title.toLowerCase()}… (Enter to send)`
                }
                onChange={(e) => setQuestion(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    void ask(question);
                  }
                }}
                style={{
                  width: "100%",
                  resize: "none",
                  border: "none",
                  outline: "none",
                  background: "transparent",
                  color: "#f8fafc",
                  fontSize: 12,
                  lineHeight: 1.4,
                  fontFamily: "inherit",
                }}
              />
              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 6 }}>
                <div style={{ display: "flex", alignItems: "center", gap: 5 }}>
                  <button
                    type="button"
                    disabled={busy}
                    title="Switch between Fast Guide (Gemini Flash) and Deep Rule Walkthrough (Gemini Pro)"
                    onClick={() => setModelTier((t) => (t === "flash" ? "pro" : "flash"))}
                    style={{
                      display: "inline-flex",
                      alignItems: "center",
                      gap: 4,
                      padding: "2.5px 8px",
                      borderRadius: 999,
                      fontSize: 10.5,
                      fontWeight: 700,
                      cursor: "pointer",
                      background: modelTier === "pro" ? "rgba(167, 139, 250, 0.2)" : "rgba(56, 189, 248, 0.14)",
                      border:
                        modelTier === "pro"
                          ? "1px solid rgba(167, 139, 250, 0.55)"
                          : "1px solid rgba(56, 189, 248, 0.4)",
                      color: modelTier === "pro" ? "#ddd6fe" : "#bae6fd",
                    }}
                  >
                    {modelTier === "pro" ? "🧠 Pro · Deep" : "⚡ Flash · Fast"} ▾
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    aria-label="Dictate question by voice"
                    title={listening ? "Stop voice dictation" : "Speak your question"}
                    onClick={toggleVoiceMic}
                    style={{
                      display: "inline-flex",
                      alignItems: "center",
                      justifyContent: "center",
                      padding: "2.5px 7px",
                      borderRadius: 999,
                      fontSize: 11,
                      cursor: "pointer",
                      background: listening ? "rgba(52, 211, 153, 0.25)" : "rgba(255, 255, 255, 0.06)",
                      border: listening ? "1px solid #34d399" : "1px solid rgba(148, 163, 184, 0.28)",
                      color: listening ? "#6ee7b7" : "#cbd5e1",
                    }}
                  >
                    {listening ? "🎙️ On" : "🎙️"}
                  </button>
                </div>
                <button
                  type="button"
                  aria-label="Send message to Courthouse Guide"
                  disabled={busy || question.trim().length < 2}
                  onClick={() => void ask(question)}
                  style={{
                    width: 26,
                    height: 26,
                    borderRadius: "50%",
                    border: "none",
                    display: "inline-flex",
                    alignItems: "center",
                    justifyContent: "center",
                    fontSize: 13.5,
                    fontWeight: 900,
                    cursor: busy || question.trim().length < 2 ? "not-allowed" : "pointer",
                    background: busy || question.trim().length < 2 ? "rgba(148, 163, 184, 0.2)" : persona.accent,
                    color: busy || question.trim().length < 2 ? "#64748b" : "#0f172a",
                  }}
                >
                  {busy ? "…" : "↑"}
                </button>
              </div>
            </div>

            <div style={{ fontSize: 10.5, color: "#94a3b8", lineHeight: 1.35 }}>
              Procedural guide &amp; clerical organization only — not legal advice.
            </div>
          </div>
        </aside>

        {/* Character remains right beside the open drawer, holding that page's prop */}
        <button
          type="button"
          aria-label="Close Courthouse Guide"
          title="Tap to close the Guide drawer"
          onClick={() => props.onToggle(false)}
          style={{
            pointerEvents: "auto",
            background: "transparent",
            border: "none",
            padding: 0,
            cursor: "pointer",
            flexShrink: 0,
          }}
        >
          <CourthouseGuideAvatar size={76} talking={busy || readAloud || listening} prop={persona.prop} accent={persona.accent} />
        </button>
      </div>
    </>
  );
}
