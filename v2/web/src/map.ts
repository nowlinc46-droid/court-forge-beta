import raw from "../../shared/stations.json";

export type InputKind = "PickList" | "Toggle" | "VoiceCapture" | "DropZone" | "TapConfirm" | "DateTap";

export interface Edu {
  what: string;
  why: string;
  missed: string;
  options: string;
}

export interface Station {
  id: string;
  n: number;
  wing: string;
  stage: string;
  element: string;
  rules: string[];
  inputs: InputKind[];
  edu: Edu;
  roleNotes?: { plaintiff?: string; defendant?: string };
}

export interface Wing {
  id: string;
  name: string;
  color: string;
}

export interface Branch {
  event: string;
  label: string;
  to: string;
}

export interface Posture {
  id: string;
  label: string;
  jumpTo: string;
}

export interface CourthouseMap {
  version: number;
  disclaimer: string;
  wings: Wing[];
  stations: Station[];
  transitions: Record<string, string[]>;
  branches: Record<string, Branch[]>;
  postures: Posture[];
}

export const MAP = raw as unknown as CourthouseMap;
export const CLOSED = "CLOSED";

export interface CourthouseRoom {
  id: "R1" | "R2" | "R3";
  name: string;
  subtitle: string;
  stationIds: string[];
}

/** The 3 iconic Courthouse Homes arranged off the Grand Marble Hall (Clerk Intake, Combined Workspace & Library, Courtroom). */
export const COURTHOUSE_ROOMS: CourthouseRoom[] = [
  {
    id: "R1",
    name: "Clerk's Office",
    subtitle: "My Clerk Kiosk · Petition & Answer Wall · Service · Default",
    stationIds: ["S09", "S10"],
  },
  {
    id: "R2",
    name: "Workspace & Library",
    subtitle: "eFile Workbench · Wall Calendar · Evidence Binder",
    stationIds: ["S02", "S03", "S04"],
  },
  {
    id: "R3",
    name: "The Courtroom",
    subtitle: "Discovery · Mediation/MSJ · Trial · Appeals",
    stationIds: ["S11", "S12", "S13", "S14", "S15"],
  },
];

export const roomForStation = (stationId: string): CourthouseRoom =>
  COURTHOUSE_ROOMS.find((r) => r.stationIds.includes(stationId)) ?? COURTHOUSE_ROOMS[0];

export const stationsInRoom = (roomId: CourthouseRoom["id"]): Station[] => {
  const r = COURTHOUSE_ROOMS.find((x) => x.id === roomId);
  return r ? r.stationIds.map((id) => stationById(id)).filter((s): s is Station => Boolean(s)) : [];
};

export const stationById = (id: string): Station | undefined => MAP.stations.find((s) => s.id === id);
export const wingById = (id: string): Wing | undefined => MAP.wings.find((w) => w.id === id);
export const stationsInWing = (wingId: string): Station[] => MAP.stations.filter((s) => s.wing === wingId);
export const branchesFor = (id: string): Branch[] => MAP.branches[id] ?? [];

export function eduScript(s: Station, role?: string): string {
  const note = role === "plaintiff" || role === "defendant" ? s.roleNotes?.[role] ?? "" : "";
  return [s.stage + ".", s.edu.what, s.edu.why, "If this is missed: " + s.edu.missed, note, s.edu.options]
    .filter(Boolean)
    .join(" ");
}
