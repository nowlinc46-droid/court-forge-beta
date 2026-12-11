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
