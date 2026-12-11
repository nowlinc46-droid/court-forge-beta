export interface CaseData {
  id: string;
  role: string;
  court_tier: string;
  county: string;
  posture: string;
  cause_number: string;
  current_station: string;
  unlocked: string[];
  review_stations: string[];
  edu_heard: string[];
}

export interface GateResult {
  station_id: string;
  passed: boolean;
  missing: string[];
}

export interface PartyCard {
  id: string;
  side: "plaintiff" | "defendant" | "witness" | "opposing_counsel";
  name: string;
  is_user: boolean;
  confirmed: boolean;
  address: string;
  phone: string;
  email: string;
  source: string;
}

export interface FactCard {
  id: string;
  kind: "event" | "money" | "evidence";
  text: string;
  quote: string;
  occurred_on: string | null;
  amount: number | null;
  money_role: string;
  confirmed: boolean;
  source: string;
}

export interface StoryRun {
  status: string;
  provider: string;
  pii_masked?: number;
  added: number;
  vault_locker?: number;
  missing_questions?: string[];
}

export interface S02Data {
  run: StoryRun | null;
  story_runs: number;
  court_name: string;
  county: string;
  cause_number: string;
  served_on_suggested: string | null;
  parties: PartyCard[];
  facts: FactCard[];
}

export interface ClockCard {
  kind: string;
  label: string;
  trigger_date: string;
  due_date: string;
  due_display: string;
  days_left: number;
  status: "overdue" | "today" | "soon" | "open";
  rule_cite: string;
  basis: string;
  roll_note: string;
}

export interface S03Data {
  served_on: string | null;
  served_on_suggested: string | null;
  incident_on: string | null;
  claim_family: string;
  dtpa_notice: string;
  dtpa_notice_on: string | null;
  claim_families: { id: string; label: string; years: number }[];
  today: string;
  clocks: ClockCard[];
}

export interface ExhibitCard {
  id: string;
  locker_no: number;
  exhibit_code: string;
  label: string;
  filename: string;
  mime: string;
  size_bytes: number;
  is_image: boolean;
  file_url: string;
  linked_fact_ids: string[];
  matched_evidence_fact_id: string;
  affidavit: boolean;
  affidavit_type: "" | "business_records" | "personal_knowledge";
  origin: string;
}

export interface VaultFact {
  id: string;
  kind: "event" | "money";
  text: string;
  occurred_on: string | null;
  amount: number | null;
}

export interface DeclaredEvidenceItem {
  id: string;
  text: string;
  sealed_by_exhibit_id: string | null;
}

export interface S04Data {
  notice: string;
  vault_deferred: boolean;
  exhibits: ExhibitCard[];
  facts: VaultFact[];
  declared_evidence: DeclaredEvidenceItem[];
}

export interface RuleBook {
  id: string;
  cite: string;
  title: string;
  summary: string;
  reviewed: boolean;
}

export interface S05Data {
  books: RuleBook[];
  reviewed_count: number;
  required_count: number;
}

export interface ClaimOption {
  code: string;
  kind: "claim" | "defense" | "counterclaim";
  label: string;
  rule_cite: string;
  selected: boolean;
}

export interface MotionDrawer {
  id: string;
  cabinet: number;
  drawer: number;
  label: string;
  templates: { id: string; title: string; rule_citation: string; party_tag: string; pdf_url: string }[];
}

export interface S06Data {
  notice: string;
  doc_type: string;
  doc_title: string;
  status: "draft" | "final" | "filed";
  docx_url: string;
  catalog: ClaimOption[];
  facts: VaultFact[];
  exhibits: { id: string; code: string; label: string; affidavit: boolean }[];
  contact: { name: string; address: string; phone: string; email: string };
  checks: { id: string; label: string; ok: boolean }[];
  gate_b_ready: boolean;
  drawers: MotionDrawer[];
}

export interface S07Data {
  fee_path: "" | "pay_fee" | "fee_waiver";
  estimated_fee: string;
  waiver: { public_benefits: boolean; legal_aid: boolean; unable_to_afford: boolean; household_size: string };
  waiver_eligible: boolean;
  docx_url: string;
}

export interface S08Data {
  notice: string;
  doc_title: string;
  filing_status: string;
  has_final_draft: boolean;
  docx_url: string;
  has_waiver: boolean;
  waiver_docx_url: string;
  cause_number: string;
  receipt_uploaded: boolean;
  filed_outside_app: boolean;
  checklist: { downloaded: boolean; redacted: boolean; submitted: boolean };
}

export interface S09Data {
  notice: string;
  role: string;
  methods: { id: string; label: string; hint: string }[];
  today: string;
  event: { method: string; served_on: string | null; return_uploaded: boolean } | null;
  answer_clock: ClockCard | null;
}

export interface S10Data {
  role: string;
  today: string;
  packet: {
    scra_checked: boolean;
    last_known_address: boolean;
    damages_type: "liquidated" | "unliquidated";
    accident_mistake: boolean;
    meritorious_defense: boolean;
    no_delay: boolean;
    judgment_on: string | null;
  };
  packet_ready: boolean;
  set_aside_clock: ClockCard | null;
  docx_url: string;
}

export interface BackWingData {
  court_tier: string;
  today: string;
  dates: {
    answer_filed_on: string | null;
    discovery_received_on: string | null;
    msj_hearing_on: string | null;
    trial_on: string | null;
    judgment_on: string | null;
  };
  clocks: { S11: ClockCard[]; S12: ClockCard[]; S13: ClockCard[]; S15: ClockCard[] };
  trial_order: { n: number; title: string; cite: string; detail: string }[];
}

export class ApiError extends Error {
  constructor(
    public code: string,
    message: string,
    public missing: string[] = [],
  ) {
    super(message);
  }
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const isForm = typeof FormData !== "undefined" && init?.body instanceof FormData;
  const res = await fetch(`/api/v2${path}`, {
    ...init,
    headers: isForm ? undefined : { "Content-Type": "application/json" },
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const d = body?.detail;
    if (d && typeof d === "object" && !Array.isArray(d))
      throw new ApiError(d.code ?? "ERROR", d.detail ?? "Request failed", d.missing ?? []);
    throw new ApiError("ERROR", typeof d === "string" ? d : `Request failed (${res.status})`);
  }
  return body as T;
}

const json = (method: string, body: unknown): RequestInit => ({ method, body: JSON.stringify(body) });

export const api = {
  createCase: () => call<CaseData>("/cases", { method: "POST" }),
  getCase: (id: string) => call<CaseData>(`/cases/${id}`),
  hear: (id: string, sid: string) => call<CaseData>(`/cases/${id}/edu/${sid}`, { method: "POST" }),
  saveS01: (id: string, body: Partial<Pick<CaseData, "role" | "court_tier" | "posture" | "county">>) =>
    call<CaseData>(`/cases/${id}/stations/S01`, json("PUT", body)),
  gate: (id: string, sid: string) => call<GateResult>(`/cases/${id}/gate/${sid}`),
  advance: (id: string, event?: string) => call<CaseData>(`/cases/${id}/advance`, json("POST", { event: event ?? null })),

  // Station 2
  getS02: (id: string) => call<S02Data>(`/cases/${id}/stations/S02`),
  story: (id: string, text: string) => call<S02Data>(`/cases/${id}/stations/S02/story`, json("POST", { text })),
  document: (id: string, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return call<S02Data>(`/cases/${id}/stations/S02/document`, { method: "POST", body: fd });
  },
  confirmFact: (id: string, fid: string, text?: string) =>
    call<S02Data>(`/cases/${id}/facts/${fid}`, json("PATCH", { confirmed: true, text: text ?? null })),
  rejectFact: (id: string, fid: string) => call<S02Data>(`/cases/${id}/facts/${fid}`, { method: "DELETE" }),
  addParty: (id: string, side: string, spoken: string) => call<S02Data>(`/cases/${id}/parties`, json("POST", { side, spoken })),
  confirmParty: (id: string, pid: string, text?: string) =>
    call<S02Data>(`/cases/${id}/parties/${pid}`, json("PATCH", { confirmed: true, text: text ?? null })),
  rejectParty: (id: string, pid: string) => call<S02Data>(`/cases/${id}/parties/${pid}`, { method: "DELETE" }),
  contact: (id: string, field: "address" | "phone" | "email", spoken: string) =>
    call<S02Data>(`/cases/${id}/stations/S02/contact`, json("PUT", { field, spoken })),

  // Station 3
  getS03: (id: string) => call<S03Data>(`/cases/${id}/stations/S03`),
  putS03: (id: string, body: Partial<Pick<S03Data, "served_on" | "incident_on" | "claim_family" | "dtpa_notice" | "dtpa_notice_on">>) =>
    call<S03Data>(`/cases/${id}/stations/S03`, json("PUT", body)),

  // Station 4 (Evidence Vault)
  getS04: (id: string) => call<S04Data>(`/cases/${id}/stations/S04`),
  uploadExhibit: (id: string, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return call<S04Data>(`/cases/${id}/stations/S04/exhibits`, { method: "POST", body: fd });
  },
  patchExhibit: (
    id: string,
    exId: string,
    body: Partial<{ linked_fact_ids: string[]; affidavit_type: string; matched_evidence_fact_id: string; label: string }>,
  ) => call<S04Data>(`/cases/${id}/exhibits/${exId}`, json("PATCH", body)),
  deleteExhibit: (id: string, exId: string) => call<S04Data>(`/cases/${id}/exhibits/${exId}`, { method: "DELETE" }),
  deferVault: (id: string, deferred: boolean) => call<S04Data>(`/cases/${id}/stations/S04/defer`, json("PUT", { deferred })),

  // Station 5 (Rules)
  getS05: (id: string) => call<S05Data>(`/cases/${id}/stations/S05`),
  reviewRule: (id: string, ruleId: string) => call<S05Data>(`/cases/${id}/stations/S05/rules/${ruleId}`, { method: "POST" }),

  // Station 6 (Drafting Table + Motion Cabinets)
  getS06: (id: string) => call<S06Data>(`/cases/${id}/stations/S06`),
  toggleClaim: (id: string, code: string) => call<S06Data>(`/cases/${id}/stations/S06/claims`, json("POST", { code })),
  addDraftFact: (id: string, text: string) => call<S06Data>(`/cases/${id}/stations/S06/facts`, json("POST", { text })),
  promoteS06: (id: string) => call<S06Data>(`/cases/${id}/stations/S06/promote`, { method: "POST" }),

  // Station 7 (TRCP 145 Fee Scale)
  getS07: (id: string) => call<S07Data>(`/cases/${id}/stations/S07`),
  putS07: (id: string, body: Partial<{ fee_path: string; public_benefits: boolean; legal_aid: boolean; unable_to_afford: boolean; household_size: string }>) =>
    call<S07Data>(`/cases/${id}/stations/S07`, json("PUT", body)),

  // Station 8 (Clerk Window 1 — E-Filing & Cause Number)
  getS08: (id: string) => call<S08Data>(`/cases/${id}/stations/S08`),
  putS08Checklist: (id: string, body: Partial<{ downloaded: boolean; redacted: boolean; submitted: boolean }>) =>
    call<S08Data>(`/cases/${id}/stations/S08/checklist`, json("PUT", body)),
  uploadS08Receipt: (id: string, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return call<S08Data>(`/cases/${id}/stations/S08/receipt`, { method: "POST", body: fd });
  },
  confirmS08Filed: (id: string, body: { cause_number?: string; filed_outside_app?: boolean }) =>
    call<S08Data>(`/cases/${id}/stations/S08/confirm-filed`, json("POST", body)),

  // Station 9 (Clerk Window 2 — Service of Process)
  getS09: (id: string) => call<S09Data>(`/cases/${id}/stations/S09`),
  putS09: (id: string, body: Partial<{ method: string; served_on: string }>) =>
    call<S09Data>(`/cases/${id}/stations/S09`, json("PUT", body)),
  uploadS09Return: (id: string, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return call<S09Data>(`/cases/${id}/stations/S09/return`, { method: "POST", body: fd });
  },

  // Station 10 (Clerk Window 3 — Default & Set-Aside)
  getS10: (id: string) => call<S10Data>(`/cases/${id}/stations/S10`),
  putS10: (id: string, body: Partial<S10Data["packet"]>) =>
    call<S10Data>(`/cases/${id}/stations/S10`, json("PUT", body)),

  // Stations 11-15 (M5 Back-Wing Education & Statutory Clocks)
  getBackWings: (id: string) => call<BackWingData>(`/cases/${id}/back-wings`),
  putBackWings: (id: string, body: Partial<BackWingData["dates"]>) =>
    call<BackWingData>(`/cases/${id}/back-wings`, json("PUT", body)),
};
