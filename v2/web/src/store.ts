import { create } from "zustand";
import type { CaseData, S02Data } from "./api";
import { CLOSED } from "./map";

export type StationStatus = "current" | "done" | "review" | "locked";

interface UiState {
  caseData: CaseData | null;
  viewing: string; // station the user clicked (may differ from progress frontier)
  gateTick: number; // bump after any station action so the gate re-checks
  clockBadge: string; // shown on the 3D wall clock
  clockTone: "open" | "soon" | "urgent"; // color of 3D wall clock badge
  vaultBadge: string; // shown on the 3D evidence lockers
  draftBadge: string; // shown on the 3D drafting table
  feeBadge: string; // shown on the 3D court costs scale
  clerkBadge: string; // shown on Clerk Window 1
  serviceBadge: string; // shown on Clerk Window 2
  appealBadge: string; // shown on Station 15 Judgment Pedestal
  matrixOverlay: "closed" | "loading" | "ready";
  matrixS02: S02Data | null;
  deskTabReq: "story" | "preflight" | "support" | null;
  isDev: boolean;
  setCase: (c: CaseData) => void;
  view: (sid: string) => void;
  bumpGate: () => void;
  setClockBadge: (s: string, tone?: "open" | "soon" | "urgent") => void;
  setVaultBadge: (s: string) => void;
  setDraftBadge: (s: string) => void;
  setFeeBadge: (s: string) => void;
  setClerkBadge: (s: string) => void;
  setServiceBadge: (s: string) => void;
  setAppealBadge: (s: string) => void;
  setMatrixOverlay: (mode: "closed" | "loading" | "ready", data?: S02Data | null) => void;
  setDeskTabReq: (tab: "story" | "preflight" | "support" | null) => void;
  setIsDev: (v: boolean) => void;
  resetBadges: () => void;
}

export const useUi = create<UiState>((set) => ({
  caseData: null,
  viewing: "S01",
  gateTick: 0,
  clockBadge: "",
  clockTone: "open",
  vaultBadge: "",
  draftBadge: "",
  feeBadge: "",
  clerkBadge: "",
  serviceBadge: "",
  appealBadge: "",
  matrixOverlay: "closed",
  matrixS02: null,
  deskTabReq: null,
  isDev: false,
  setCase: (c) => set({ caseData: c }),
  view: (sid) => set({ viewing: sid }),
  bumpGate: () => set((s) => ({ gateTick: s.gateTick + 1 })),
  setClockBadge: (clockBadge, clockTone = "open") => set({ clockBadge, clockTone }),
  setVaultBadge: (vaultBadge) => set({ vaultBadge }),
  setDraftBadge: (draftBadge) => set({ draftBadge }),
  setFeeBadge: (feeBadge) => set({ feeBadge }),
  setClerkBadge: (clerkBadge) => set({ clerkBadge }),
  setServiceBadge: (serviceBadge) => set({ serviceBadge }),
  setIsDev: (isDev) => set({ isDev }),
  setAppealBadge: (appealBadge) => set({ appealBadge }),
  setMatrixOverlay: (matrixOverlay, data) =>
    set((s) => ({ matrixOverlay, matrixS02: data !== undefined ? data : s.matrixS02 })),
  setDeskTabReq: (deskTabReq) => set({ deskTabReq }),
  resetBadges: () =>
    set({
      clockBadge: "",
      clockTone: "open",
      vaultBadge: "",
      draftBadge: "",
      feeBadge: "",
      clerkBadge: "",
      serviceBadge: "",
      appealBadge: "",
      matrixOverlay: "closed",
      matrixS02: null,
      deskTabReq: null,
    }),
}));

export function statusOf(c: CaseData | null, sid: string): StationStatus {
  if (!c) return sid === "S01" ? "current" : "locked";
  if (c.current_station === sid) return "current";
  if (!c.unlocked.includes(sid)) return "locked";
  if (c.review_stations.includes(sid)) return "review";
  return c.current_station === CLOSED || c.unlocked.includes(sid) ? "done" : "locked";
}

export const STATUS_COLOR: Record<StationStatus, string> = {
  current: "#f2c14e",
  done: "#5fae6e",
  review: "#5b8fd9",
  locked: "#6b6b6b",
};
