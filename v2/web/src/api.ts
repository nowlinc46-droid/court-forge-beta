export interface MunicipalDoor {
  id: string;
  title: string;
  rule: string;
  plea: string;
  eligible: boolean;
  needs_confirmation?: boolean;
  disqualifiers: string[];
  badge: string;
  summary: string;
  free_roadmap_steps: string[];
  pdf_ids: string[];
}

export interface MunicipalSummary {
  track: string;
  tagline: string;
  meta: Record<string, unknown>;
  subtracks: { id: string; label: string; desc: string }[];
  anti_trap_warning: string;
  appearance_date: string | null;
  days_to_appearance: number | null;
  doors: MunicipalDoor[];
  clocks: { id: string; label: string; due_date: string; days_remaining: number | null; rule: string; tier: string }[];
  partner_services?: {
    id: string;
    door_ids: string[];
    icon: string;
    label: string;
    hint: string;
    url: string;
    badge: string;
    is_affiliate?: boolean;
  }[];
  kit_unlocked: boolean;
  kit_price_cents: number;
  kit_price_display: string;
  kit_benefits: string[];
  docs?: {
    t08_filing_receipt?: { exhibit_id: string; exhibit_code: string; filename: string; uploaded_at: string } | null;
    t09_completion_proof?: { exhibit_id: string; exhibit_code: string; filename: string; uploaded_at: string } | null;
    t10_dismissal_order?: { exhibit_id: string; exhibit_code: string; filename: string; uploaded_at: string } | null;
  };
}

export interface CriminalClockItem {
  kind: string;
  label: string;
  start_date: string;
  due_date: string;
  due_display: string;
  days_left?: number;
  expired?: boolean;
  eligible_now?: boolean;
  rule_cite: string;
  basis: string;
}

export interface EvictionClockItem {
  kind: string;
  label: string;
  trigger_date: string;
  due_date: string;
  due_display: string;
  days_left: number;
  status: string;
  severity: string;
  rule_cite: string;
  basis: string;
  roll_note: string;
}

export interface KitSpecChoice {
  id: string;
  icon?: string;
  label: string;
  sublabel?: string;
  active?: boolean;
  s01_patch?: Record<string, unknown>;
  eviction_patch?: Record<string, unknown>;
  family_patch?: Record<string, unknown>;
  next_step?: number;
}

export interface KitSpecStep {
  step: number;
  title: string;
  note?: string;
  mode: "pick_advance" | "toggles_then_next";
  choices?: KitSpecChoice[];
  groups?: { label: string; choices: KitSpecChoice[] }[];
  next_label?: string;
}

export interface KitSpecData {
  kit_id: string;
  track: string;
  subtrack: string;
  wing_badge: string;
  header_label: string;
  label: string;
  initial_step: number;
  steps: KitSpecStep[];
  step4_prompt: string;
  drop_zone_label?: string;
  next_station?: string;
  next_cta_label?: string;
  summary_pills: string[];
  calendar_actions: { key: string; label: string; field: string }[];
  packet_docs: { zip_name: string; doc_id: string; role_tag: string; portal_code: string; rule: string }[];
  show_safety_hotline?: boolean;
}

export interface EvictionSummaryData {
  track: string;
  subtrack: string;
  subtrack_info: { code: string; label: string; side: string; cite: string; summary: string };
  subtracks: { code: string; label: string; side: string; cite: string; summary: string }[];
  meta: Record<string, unknown>;
  clocks: EvictionClockItem[];
  has_defect: boolean;
  squatter_blocked?: boolean;
  pre_2026?: boolean;
  court_tier: string;
  court_tier_note: string;
  portals: { id: string; label: string; url: string; badge: string; note: string }[];
  unlocked: boolean;
  non_upl_notice: string;
}

export interface CriminalSummaryData {
  subtrack: string;
  subtrack_info: { label: string; court_requirement: string; cite: string; summary: string };
  offense_level: string;
  disposition: string;
  carries_jail_risk: boolean;
  sixth_amendment_notice: string;
  fifth_amendment_notice: string;
  clocks: CriminalClockItem[];
  nondisclosure_disqualifiers_flagged: string[];
  nondisclosure_disqualifiers_catalog: { id: string; label: string; cite: string }[];
  meta: Record<string, unknown>;
}

export interface FamilySummaryData {
  track: string;
  family_subtrack: string;
  minor_initials: string[];
  has_children: boolean;
  family_violence_flag: boolean;
  residency_confirmed: boolean;
  agreed_mode?: boolean;
  missing_spouse?: boolean;
  qdro_or_real_estate?: boolean;
  other_household_children?: number;
  clocks: {
    kind: string;
    station_id: string;
    label: string;
    trigger_date: string;
    due_date: string;
    rule_cite: string;
    basis: string;
    severity?: string;
    waiver_eligible?: boolean;
  }[];
  guideline_support: {
    num_children: number;
    other_household_children?: number;
    net_monthly_resources: number;
    capped_resources: number;
    statutory_cap?: number;
    cap_effective_date?: string;
    low_income_table_applied?: boolean;
    rate_pct: number;
    estimated_monthly_support: number;
    medical_reasonable_cost_cap?: number;
    dental_reasonable_cost_cap?: number;
    iwo_required_note?: string;
    cap_applied: boolean;
    rule_cite: string;
    disclaimer: string;
  };
  spo_reference: {
    rule_cite: string;
    under_50_miles_espo?: string[];
    under_100_miles: string[];
    over_100_miles: string[];
    disclaimer: string;
  };
  portal_links?: { id: string; label: string; url: string; badge: string; note: string }[];
  safety_hotlines?: { label: string; phone: string; note: string }[];
}

export interface FamilyMeta {
  has_children?: boolean;
  minor_initials?: string[];
  family_violence_flag?: boolean;
  residency_confirmed?: boolean;
  agreed_mode?: boolean;
  missing_spouse?: boolean;
  qdro_or_real_estate?: boolean;
  net_monthly_resources?: number | null;
  num_children?: number | null;
  other_household_children?: number | null;
}

export interface CaseData {
  id: string;
  jurisdiction?: string;
  track?: "civil" | "family" | string;
  family_subtrack?: "divorce" | "sapcr" | "tro_po" | "" | string;
  family_meta?: FamilyMeta;
  caption?: string;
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
  service_agent?: string;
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
  people_added?: number;
  facts_added?: number;
  vault_locker?: number;
  missing_questions?: string[];
}

export interface TenantIntakeCandidate {
  id: string;
  text: string;
  quote: string;
  occurred_on: string | null;
  source_document_id: string | null;
  source_filename: string | null;
  source_page: number | null;
  confirmed: false;
}

export interface TenantIntakePreview {
  status: string;
  provider: string;
  pii_masked: number;
  candidates: TenantIntakeCandidate[];
  missing_questions: string[];
  document_id: string | null;
  document_filename: string | null;
}

export interface S02Matrix {
  track: string;
  recommended_form: string;
  parties_count: number;
  facts_count: number;
  offers_isolated: number;
  claimed_total: number;
  candidate_claims: { id: string; label: string; decision: string }[];
  candidate_notices: { id: string; label: string; decision: string }[];
  binder_slots: { id: string; label: string; uploaded: boolean }[];
  uploaded_exhibits: number;
  preflight_checks: {
    has_parties: boolean;
    has_facts: boolean;
    has_binder_slots: boolean;
    has_contact: boolean;
  };
}

export interface RearAssessment {
  court_label: string;
  track: string;
  claimed_total: number;
  provider?: string;
  gaps: { id: string; category: string; question: string }[];
  court_expectations: string[];
  tailored_rules: { cite: string; summary: string }[];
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
  matrix?: S02Matrix;
  pending_jurisdiction?: { code: string; label: string; signals: string[] } | null;
}

export interface ClockCard {
  kind: string;
  label: string;
  trigger_date: string;
  due_date: string;
  due_display: string;
  days_left: number;
  status: "overdue" | "today" | "soon" | "open" | "satisfied";
  rule_cite: string;
  basis: string;
  roll_note: string;
}

export interface S03ClaimElement {
  name: string;
  status: "mentioned" | "not_yet_in_facts";
  evidence: string;
}

export interface S03ClaimOption {
  id: string;
  domain?: string;
  label: string;
  years: number;
  cite: string;
  elements_cite?: string;
  elements?: S03ClaimElement[];
  elements_matched?: number;
  elements_total?: number;
  matched_quotes?: string[];
  missing_facts?: string[];
  missing_prompts?: string[];
  preview_deadline?: ClockCard | null;
  reason: string;
  suggested_date: string | null;
  decision: "undecided" | "applies" | "not_applicable";
  trigger_date: string | null;
  source: string;
}

export interface S03NoticeOption {
  id: string;
  label: string;
  wait_days: number;
  mode: "wait_before_filing" | "deadline_after_incident";
  cite: string;
  date_prompt: string;
  reason: string;
  suggested_date: string | null;
  decision: "undecided" | "applies" | "not_applicable";
  status: "" | "sent" | "not_yet";
  trigger_date: string | null;
  source: string;
}

export interface S03Data {
  served_on: string | null;
  served_on_suggested: string | null;
  incident_on: string | null;
  claim_family: string;
  dtpa_notice: string;
  dtpa_notice_on: string | null;
  claim_families: { id: string; domain?: string; label: string; years: number; cite?: string }[];
  domain_buckets?: { id: string; label: string; summary: string }[];
  triaged_domains?: string[];
  alternative_flags?: { pair: [string, string]; labels: [string, string]; cite: string; note: string }[];
  all_notices?: { id: string; label: string; wait_days: number; mode: "wait_before_filing" | "deadline_after_incident"; cite: string; date_prompt: string; basis: string }[];
  claim_options?: S03ClaimOption[];
  notice_options?: S03NoticeOption[];
  analyzer_provider?: string;
  today: string;
  clocks: ClockCard[];
}

export interface S03PutBody {
  served_on?: string | null;
  incident_on?: string | null;
  claim_family?: string;
  dtpa_notice?: string;
  dtpa_notice_on?: string | null;
  claim_decision?: { id: string; decision: "applies" | "not_applicable" | "undecided"; trigger_date?: string | null };
  notice_decision?: { id: string; decision: "applies" | "not_applicable" | "undecided"; status?: "sent" | "not_yet"; trigger_date?: string | null };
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
  is_video?: boolean;
  is_audio?: boolean;
  file_url: string;
  linked_fact_ids: string[];
  linked_claim_ids?: string[];
  proof_note?: string;
  ocr_text?: string;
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

export interface ExhibitOcrResult {
  exhibit_id: string;
  ocr_status: string;
  ocr_text: string;
  pii_masked: number;
  statement_id: string;
  notice: string;
}

export interface MissedLinkSuggestion {
  id: string;
  exhibit_id: string;
  exhibit_code: string;
  exhibit_label: string;
  target_type: "claim" | "fact";
  target_id: string;
  target_label: string;
  quote: string;
  reason: string;
}

export interface NextClericalQuestion {
  done: boolean;
  field: string;
  question: string;
  hint: string;
  rule: string;
  quick_prompts: string[];
}

export interface ScreenshotsTimelineResult {
  provider: string;
  model: string;
  exhibits_added: number;
  pending_facts_added: number;
  pending_statements_added: number;
  notice: string;
}

export interface OpposingDiffResult {
  provider: string;
  model: string;
  exhibit_id: string;
  pending_conflicts_added: number;
  pending_statements_added: number;
  notice: string;
}

export interface GuidedEFilePrepState {
  booking_url: string;
  mode: "external_calendar" | "in_app_request";
  windows: string[];
  availability_note: string;
  deadline_warning: string;
  disclaimer: string;
  existing_requests: {
    id: string;
    status: string;
    preferred_window: string;
    has_efile_account: boolean;
    created_at: string;
  }[];
}

export interface GuidedEFilePrepRequestResult {
  order_id: string;
  ref: string;
  status: string;
  preferred_window: string;
  emailed: boolean;
  notice: string;
}

export interface MissedLinksResult {
  provider: string;
  untranscribed_images: number;
  suggestions: MissedLinkSuggestion[];
  notice: string;
}

export interface S04Data {
  notice: string;
  vault_deferred: boolean;
  claims?: { id: string; label: string; cite: string }[];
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
  templates: { num?: number; id: string; title: string; rule_citation: string; party_tag: string; station?: string; tiers?: string[]; pdf_url: string }[];
}

export interface S06Data {
  notice: string;
  doc_type: string;
  doc_title: string;
  status: "draft" | "final" | "filed";
  docx_url: string;
  catalog: ClaimOption[];
  facts: VaultFact[];
  damages_summary?: { claimed_total: number; offers_total: number };
  verified_example?: { title: string; rule_basis: string; sections: { heading: string; sample: string; why: string }[] };
  build_map?: { step: number; heading: string; rule: string; copy_text: string; ready: boolean }[];
  pdf_compare?: { ready: boolean; page_count: number; score: string; checks: { id: string; label: string; ok: boolean; detail: string }[] } | null;
  user_pdf_uploaded?: boolean;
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

export interface PacketGateRow {
  id: string;
  packet: "petition" | "service" | "answer";
  title: string;
  requiredness: string;
  direction: string;
  map_node: string;
  user_action: string;
  proof: string;
  does_not_prove?: string;
  clock_or_fork: string;
  upload_treatment: string;
  rule_cite: string;
  citation_status: string;
  satisfied: boolean;
  status: "OPERATED" | "CLAIMED" | "DEFECT" | "UNTESTED" | "PLAN" | "STALE";
  state_detail: string;
}

export interface S08Data {
  notice: string;
  doc_title: string;
  filing_status: string;
  has_final_draft: boolean;
  docx_url: string;
  pdf_url?: string;
  departure_zip_url?: string;
  kit_locked?: boolean;
  kit_price_display?: string;
  kit_checkout_url?: string;
  kit_track_label?: string;
  guided_efile_booking_url?: string;
  has_waiver: boolean;
  waiver_docx_url: string;
  cause_number: string;
  file_stamp_date?: string | null;
  today?: string;
  receipt_uploaded: boolean;
  filed_outside_app: boolean;
  filing_code_guide?: { primary: string; companion: string };
  preflight_scan?: PreflightScanResult | null;
  preflight?: {
    signed: boolean;
    redacted: boolean;
    format_pdf: boolean;
    court_cause: boolean;
    court_cause_note: string;
    filing_code_confirmed: boolean;
    fee_attached: boolean;
  };
  envelope_status?: "" | "accepted" | "tech_rejected";
  clerk_status?: "" | "accepted" | "clerk_rejected";
  rejection_reason?: string;
  rejection_cure?: { label: string; fix: string } | null;
  rejection_options?: { id: string; label: string }[];
  checklist: { downloaded: boolean; redacted: boolean; submitted: boolean; filing_code_confirmed?: boolean };
  packet_docs?: Record<string, unknown>;
  packet_gates?: PacketGateRow[];
}

export interface S09Data {
  notice: string;
  role: string;
  methods: { id: string; label: string; hint: string }[];
  today: string;
  event: { method: string; served_on: string | null; return_uploaded: boolean; return_filed_on?: string | null } | null;
  service_chain?: {
    citation_requested_on?: string | null;
    issued_citation?: { filename: string; direction: string; parsed_cause_number?: string; confirmed?: boolean } | null;
    return_uploaded?: boolean;
    return_filed_on?: string | null;
  };
  packet_gates?: PacketGateRow[];
  answer_clock: ClockCard | null;
}

export interface S10Data {
  notice?: string;
  role: string;
  today: string;
  fork_status?: "open" | "answer_filed" | "default_filed";
  answer_filing?: { filed_on: string | null; filename: string } | null;
  default_filing?: { filed_on: string | null; filename: string } | null;
  answer_deadline?: { due_date: string; due_display: string; passed: boolean; rule_cite: string } | null;
  trcp_107h?: {
    return_filed_on: string;
    earliest_default_date: string;
    earliest_default_display: string;
    days_on_file: number;
    days_remaining: number;
    ready: boolean;
    rule_cite: string;
  } | null;
  scra_affidavit_uploaded?: boolean;
  scra_affidavit_filename?: string;
  default_eligible?: boolean;
  default_blockers?: string[];
  answer_packet?: {
    counterclaim_mode?: "none" | "contained_in_answer" | "separate_upload";
    counterclaim_amount?: number;
    jury_demand_mode?: "none" | "in_pleading" | "separate_upload";
    certificate_of_service_mode?: "none" | "included_in_pleading" | "separate_upload";
    pending_answer?: {
      filename: string;
      detected_cause_number?: string;
      detected_counterclaim?: boolean;
      detected_jury_demand?: boolean;
      detected_certificate_of_service?: boolean;
      suggested_filed_on?: string;
    } | null;
  };
  packet_gates?: PacketGateRow[];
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
  state?: {
    discovery_mode: string;
    mediation_status: string;
    msj_status: string;
    trial_mode: string;
    rehearsed_steps: number[];
    post_door: string;
    judgment_outcome?: string;
    judgment_amount?: number | null;
    mediation_checklist?: string[];
  };
  discovery_items?: { id: string; direction: string; kind: string; served_on: string | null; due_on: string | null }[];
  exhibits?: { id: string; code: string; label: string; affidavit: boolean; claims?: string[]; proof_note?: string }[];
  facts?: { id: string; kind: string; text: string }[];
  witnesses?: { id: string; name: string }[];
  documents?: Record<string, { filename: string; doc_date: string | null; station_id: string }>;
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
  const headers: Record<string, string> = isForm ? {} : { "Content-Type": "application/json" };
  if (path.startsWith("/auth/") && typeof window !== "undefined") {
    const activeCid = window.localStorage?.getItem("cf2.caseId") || "";
    if (activeCid) headers["x-cf2-case-id"] = activeCid;
  }
  const res = await fetch(`/api/v2${path}`, {
    ...init,
    headers: Object.keys(headers).length ? headers : undefined,
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    if (res.status === 401 && body?.auth_required_for_download && typeof window !== "undefined") {
      window.dispatchEvent(new CustomEvent("cf2:auth-required-download", { detail: body?.detail }));
    }
    const d = body?.detail;
    if (d && typeof d === "object" && !Array.isArray(d))
      throw new ApiError(d.code ?? "ERROR", d.detail ?? "Request failed", d.missing ?? []);
    throw new ApiError("ERROR", typeof d === "string" ? d : `Request failed (${res.status})`);
  }
  return body as T;
}

const json = (method: string, body: unknown): RequestInit => ({ method, body: JSON.stringify(body) });

export interface GuideNavAction {
  kind: "station" | "kiosk" | "binder" | "hall" | "ticket" | "family" | "eviction";
  station_id: string;
  label: string;
  auto_navigate: boolean;
}

export const api = {
  createCase: (track?: "civil" | "family" | "municipal" | "criminal") =>
    call<CaseData>(track ? `/cases?track=${encodeURIComponent(track)}` : "/cases", { method: "POST" }),
  openTrackCase: (track: "civil" | "family" | "municipal" | "criminal" | "eviction", existingCaseId?: string | null) =>
    call<CaseData>(
      `/cases/open-track?track=${encodeURIComponent(track)}${existingCaseId ? `&existing_case_id=${encodeURIComponent(existingCaseId)}` : ""}`,
      { method: "POST" },
    ),
  getCase: (id: string) => call<CaseData>(`/cases/${id}`),
  deleteCase: (id: string) => call<{ deleted: boolean; case_id: string }>(`/cases/${id}`, { method: "DELETE" }),
  flagAiOutput: (id: string, category = "extraction_error", note = "") =>
    call<{ flag_id: string; notice: string }>(`/cases/${id}/services/ai-flag`, json("POST", { category, note })),
  startBinderCheckout: (id: string) =>
    call<{ order_id: string; status: string; unlocked: boolean; price_display: string; checkout_url?: string; download_url?: string }>(
      `/cases/${id}/billing/checkout`,
      { method: "POST" },
    ),
  betaUnlockBinder: (id: string, wtp_answer: "yes_anchor" | "lower_29" | "only_free" | "skip") =>
    call<{ unlocked: boolean; unlimited_recompiles: boolean; wtp_recorded: string; download_url: string }>(
      `/cases/${id}/billing/beta-unlock`,
      json("POST", { wtp_answer }),
    ),
  getAuthMe: () => call<AuthMeData>("/auth/me"),
  searchTxEntities: (q: string) =>
    call<{
      query: string;
      portal_url: string;
      results: { name: string; taxpayer_number: string; sos_file_number: string; address: string; status: string; comptroller_url: string }[];
    }>(`/public/tx-entity-search?q=${encodeURIComponent(q)}`),
  deleteAllAccountData: () => call<{ deleted: boolean; cases_deleted: number }>("/auth/me", { method: "DELETE" }),
  startGuestSession: (track: "civil" | "family" | "municipal" | "eviction" = "civil") =>
    call<{ authenticated: boolean; guest: boolean; user: null; active_case_id: string; track: string }>(
      `/auth/guest?track=${encodeURIComponent(track)}`,
      { method: "POST" },
    ),
  getJurisdictions: () => call<{ enabled: { code: string; name: string; short_label: string; currency: string; efiling_portal: string; official_forms_url: string }[]; tracks?: string[] }>("/jurisdictions"),
  getDemoCase: (track: "civil" | "family" | "municipal" | "eviction" = "civil") =>
    call<CaseData>(`/demo/case?track=${encodeURIComponent(track)}`),
  requestMagicLink: (email: string, invite_code = "") =>
    call<{ sent: boolean; emailed: boolean; email: string; expires_minutes: number; notice: string; dev_code?: string; dev_magic_url?: string }>(
      "/auth/request-link",
      json("POST", { email, invite_code }),
    ),
  verifyMagicLink: (body: { email?: string; code?: string; token?: string }) =>
    call<{ authenticated: boolean; user: { id: string; email: string }; active_case_id: string }>(
      "/auth/verify",
      json("POST", body),
    ),
  registerWithPassword: (email: string, password: string, invite_code = "") =>
    call<{ authenticated: boolean; user: { id: string; email: string }; active_case_id: string }>(
      "/auth/register",
      json("POST", { email, password, invite_code }),
    ),
  loginWithPassword: (email: string, password: string) =>
    call<{ authenticated: boolean; user: { id: string; email: string }; active_case_id: string }>(
      "/auth/login",
      json("POST", { email, password }),
    ),
  loginWithGoogle: (credential: string, invite_code = "") =>
    call<{ authenticated: boolean; user: { id: string; email: string }; active_case_id: string }>(
      "/auth/google",
      json("POST", { credential, invite_code }),
    ),
  logout: () => call<{ authenticated: boolean }>("/auth/logout", { method: "POST" }),
  deleteAccount: () => call<{ deleted: boolean }>("/auth/account", { method: "DELETE" }),
  hear: (id: string, sid: string) => call<CaseData>(`/cases/${id}/edu/${sid}`, { method: "POST" }),
  saveS01: (
    id: string,
    body: Partial<Pick<CaseData, "role" | "court_tier" | "posture" | "county" | "track" | "family_subtrack" | "family_meta">> & {
      jurisdiction?: string;
      unlock_prep?: boolean;
    },
  ) => call<CaseData>(`/cases/${id}/stations/S01`, json("PUT", body)),
  gate: (id: string, sid: string) => call<GateResult>(`/cases/${id}/gate/${sid}`),
  advance: (id: string, event?: string) => call<CaseData>(`/cases/${id}/advance`, json("POST", { event: event ?? null })),

  // Station 2
  getS02: (id: string) => call<S02Data>(`/cases/${id}/stations/S02`),
  getS02NextQuestion: (id: string) => call<NextClericalQuestion>(`/cases/${id}/stations/S02/next-question`),
  story: (id: string, text: string) => call<S02Data>(`/cases/${id}/stations/S02/story`, json("POST", { text })),
  tenantStoryPreview: (id: string, text: string) =>
    call<TenantIntakePreview>(`/cases/${id}/stations/S02/tenant-intake/story-preview`, json("POST", { text })),
  tenantDocumentPreview: (id: string, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return call<TenantIntakePreview>(`/cases/${id}/stations/S02/tenant-intake/document-preview`, { method: "POST", body: fd });
  },
  document: (id: string, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return call<S02Data>(`/cases/${id}/stations/S02/document`, { method: "POST", body: fd });
  },
  confirmFact: (id: string, fid: string, text?: string, money_role?: string) =>
    call<S02Data>(`/cases/${id}/facts/${fid}`, json("PATCH", { confirmed: true, text: text ?? null, money_role: money_role ?? null })),
  rejectFact: (id: string, fid: string) => call<S02Data>(`/cases/${id}/facts/${fid}`, { method: "DELETE" }),
  addParty: (id: string, side: string, spoken: string) => call<S02Data>(`/cases/${id}/parties`, json("POST", { side, spoken })),
  confirmParty: (id: string, pid: string, text?: string) =>
    call<S02Data>(`/cases/${id}/parties/${pid}`, json("PATCH", { confirmed: true, text: text ?? null })),
  rejectParty: (id: string, pid: string) => call<S02Data>(`/cases/${id}/parties/${pid}`, { method: "DELETE" }),
  contact: (id: string, field: "address" | "phone" | "email", spoken: string) =>
    call<S02Data>(`/cases/${id}/stations/S02/contact`, json("PUT", { field, spoken })),

  // Station 3
  getS03: (id: string) => call<S03Data>(`/cases/${id}/stations/S03`),
  analyzeS03: (id: string) => call<S03Data>(`/cases/${id}/stations/S03/analyze`, { method: "POST" }),
  putS03: (id: string, body: S03PutBody) =>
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
    body: Partial<{ linked_fact_ids: string[]; linked_claim_ids: string[]; proof_note: string; affidavit_type: string; matched_evidence_fact_id: string; label: string }>,
  ) => call<S04Data>(`/cases/${id}/exhibits/${exId}`, json("PATCH", body)),
  deleteExhibit: (id: string, exId: string) => call<S04Data>(`/cases/${id}/exhibits/${exId}`, { method: "DELETE" }),
  ocrExhibit: (id: string, exId: string) => call<ExhibitOcrResult>(`/cases/${id}/exhibits/${exId}/ocr`, { method: "POST" }),
  checkMissedLinks: (id: string) => call<MissedLinksResult>(`/cases/${id}/stations/S04/check-missed-links`, { method: "POST" }),
  deferVault: (id: string, deferred: boolean) => call<S04Data>(`/cases/${id}/stations/S04/defer`, json("PUT", { deferred })),

  // Station 5 (Rules)
  getS05: (id: string) => call<S05Data>(`/cases/${id}/stations/S05`),
  reviewRule: (id: string, ruleId: string) => call<S05Data>(`/cases/${id}/stations/S05/rules/${ruleId}`, { method: "POST" }),

  // Station 6 (Drafting Table + Motion Cabinets)
  getS06: (id: string) => call<S06Data>(`/cases/${id}/stations/S06`),
  toggleClaim: (id: string, code: string) => call<S06Data>(`/cases/${id}/stations/S06/claims`, json("POST", { code })),
  addDraftFact: (id: string, text: string) => call<S06Data>(`/cases/${id}/stations/S06/facts`, json("POST", { text })),
  promoteS06: (id: string) => call<S06Data>(`/cases/${id}/stations/S06/promote`, { method: "POST" }),
  compareS06Pdf: (id: string, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return call<S06Data>(`/cases/${id}/stations/S06/compare-pdf`, { method: "POST", body: fd });
  },

  // Station 7 (TRCP 145 Fee Scale)
  getS07: (id: string) => call<S07Data>(`/cases/${id}/stations/S07`),
  putS07: (id: string, body: Partial<{ fee_path: string; public_benefits: boolean; legal_aid: boolean; unable_to_afford: boolean; household_size: string }>) =>
    call<S07Data>(`/cases/${id}/stations/S07`, json("PUT", body)),

  // Station 8 (Clerk Window 1 — E-Filing & Cause Number)
  getS08: (id: string) => call<S08Data>(`/cases/${id}/stations/S08`),
  putS08Checklist: (
    id: string,
    body: Partial<{
      downloaded: boolean;
      redacted: boolean;
      submitted: boolean;
      filing_code_confirmed: boolean;
      envelope_status: string;
      clerk_status: string;
      rejection_reason: string;
      file_stamp_date: string;
    }>,
  ) => call<S08Data>(`/cases/${id}/stations/S08/checklist`, json("PUT", body)),
  uploadS08Receipt: (id: string, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return call<S08Data>(`/cases/${id}/stations/S08/receipt`, { method: "POST", body: fd });
  },
  uploadS08Companion: (id: string, docKind: string, file: File) => {
    const fd = new FormData();
    fd.append("doc_kind", docKind);
    fd.append("file", file);
    return call<S08Data>(`/cases/${id}/stations/S08/companion`, { method: "POST", body: fd });
  },
  confirmS08Filed: (id: string, body: { cause_number?: string; filed_outside_app?: boolean }) =>
    call<S08Data>(`/cases/${id}/stations/S08/confirm-filed`, json("POST", body)),
  getS08MotionStandards: (id: string) =>
    call<{ motions: MotionStandard[]; audits?: Record<string, MotionAuditResult> }>(`/cases/${id}/stations/S08/motion-standards`),
  checkS08MotionPdf: (id: string, motionId: string, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return call<MotionAuditResult>(`/cases/${id}/stations/S08/motion-check/${motionId}`, { method: "POST", body: fd });
  },

  // Station 9 (Clerk Window 2 — Service of Process)
  getS09: (id: string) => call<S09Data>(`/cases/${id}/stations/S09`),
  putS09: (id: string, body: Partial<{ method: string; served_on: string; return_filed_on: string }>) =>
    call<S09Data>(`/cases/${id}/stations/S09`, json("PUT", body)),
  uploadS09Return: (id: string, file: File, returnFiledOn?: string | null) => {
    const fd = new FormData();
    fd.append("file", file);
    if (returnFiledOn) fd.append("return_filed_on", returnFiledOn);
    return call<S09Data>(`/cases/${id}/stations/S09/return`, { method: "POST", body: fd });
  },
  logS09CitationRequest: (id: string, requestedOn?: string) =>
    call<S09Data>(`/cases/${id}/stations/S09/citation-request`, json("POST", requestedOn ? { requested_on: requestedOn } : {})),
  uploadS09IssuedCitation: (id: string, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return call<S09Data>(`/cases/${id}/stations/S09/issued-citation`, { method: "POST", body: fd });
  },
  confirmS09IssuedCitation: (id: string, body: { cause_number?: string; served_on?: string }) =>
    call<S09Data>(`/cases/${id}/stations/S09/issued-citation/confirm`, json("POST", body)),

  // Station 10 (Clerk Window 3 — Default & Set-Aside)
  getS10: (id: string) => call<S10Data>(`/cases/${id}/stations/S10`),
  putS10: (id: string, body: Partial<S10Data["packet"]>) =>
    call<S10Data>(`/cases/${id}/stations/S10`, json("PUT", body)),
  uploadS10Answer: (id: string, file: File, filedOn?: string | null) => {
    const fd = new FormData();
    fd.append("file", file);
    if (filedOn) fd.append("filed_on", filedOn);
    return call<S10Data>(`/cases/${id}/stations/S10/answer`, { method: "POST", body: fd });
  },
  parseS10AnswerPending: (id: string, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return call<S10Data>(`/cases/${id}/stations/S10/answer/parse`, { method: "POST", body: fd });
  },
  commitS10AnswerPending: (
    id: string,
    body: Partial<{
      filed_on: string;
      cause_number: string;
      counterclaim_mode: "none" | "contained_in_answer" | "separate_upload";
      counterclaim_amount: number;
      jury_demand_mode: "none" | "in_pleading" | "separate_upload";
      certificate_of_service_mode: "none" | "included_in_pleading" | "separate_upload";
    }>,
  ) => call<S10Data>(`/cases/${id}/stations/S10/answer/commit`, json("POST", body)),
  putS10AnswerPacket: (
    id: string,
    body: Partial<{
      counterclaim_mode: "none" | "contained_in_answer" | "separate_upload";
      counterclaim_amount: number;
      jury_demand_mode: "none" | "in_pleading" | "separate_upload";
      certificate_of_service_mode: "none" | "included_in_pleading" | "separate_upload";
    }>,
  ) => call<S10Data>(`/cases/${id}/stations/S10/answer-packet`, json("PUT", body)),
  uploadS10ScraAffidavit: (id: string, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return call<S10Data>(`/cases/${id}/stations/S10/scra-affidavit`, { method: "POST", body: fd });
  },
  uploadS10DefaultPacket: (id: string, file: File, filedOn?: string | null) => {
    const fd = new FormData();
    fd.append("file", file);
    if (filedOn) fd.append("filed_on", filedOn);
    return call<S10Data>(`/cases/${id}/stations/S10/default-packet`, { method: "POST", body: fd });
  },

  // Stations 11-15 (M5/M6 Back-Wing Education, Clocks & Interactive Actions)
  getBackWings: (id: string) => call<BackWingData>(`/cases/${id}/m6`),
  putBackWings: (id: string, body: Partial<BackWingData["dates"]>) =>
    call<BackWingData>(`/cases/${id}/back-wings`, json("PUT", body)),
  putM6State: (
    id: string,
    body: Partial<{
      discovery_mode: string;
      mediation_status: string;
      msj_status: string;
      trial_mode: string;
      rehearse_step: number;
      post_door: string;
      judgment_outcome: string;
      judgment_amount: number;
      mediation_checklist: string[];
    }>,
  ) => call<BackWingData>(`/cases/${id}/m6/state`, json("PUT", body)),
  addDiscovery: (id: string, body: { direction: "sent" | "received"; kind: "production" | "interrogatories" | "admissions"; served_on?: string }) =>
    call<BackWingData>(`/cases/${id}/m6/discovery`, json("POST", body)),
  deleteDiscovery: (id: string, itemId: string) => call<BackWingData>(`/cases/${id}/m6/discovery/${itemId}`, { method: "DELETE" }),
  uploadM6Document: (
    id: string,
    stationId: "S12" | "S13" | "S14" | "S15",
    docType:
      | "mediation_order"
      | "settlement_nonsuit"
      | "trial_setting"
      | "exhibit_witness_list"
      | "final_judgment"
      | "notice_of_appeal"
      | "abstract_of_judgment"
      | "writ_of_execution",
    file: File,
    docDate?: string | null,
  ) => {
    const fd = new FormData();
    fd.append("station_id", stationId);
    fd.append("doc_type", docType);
    if (docDate) fd.append("doc_date", docDate);
    fd.append("file", file);
    return call<BackWingData>(`/cases/${id}/m6/document`, { method: "POST", body: fd });
  },
  getExitDoors: (id: string) => call<ExitDoorsData>(`/cases/${id}/services/exit-doors`),
  getBinderPreview: (id: string) => call<BinderPreviewData>(`/cases/${id}/binder/preview`),
  getCertifiedMail: (id: string) => call<CertifiedMailState>(`/cases/${id}/services/certified-mail`),
  sendCertifiedMail: (
    id: string,
    body: { notice_kind: string; recipient_name: string; recipient_address: string; sender_name: string; sender_address: string; summary_note?: string },
  ) => call<CertifiedMailOrderResult>(`/cases/${id}/services/certified-mail`, json("POST", body)),
  getAlerts: (id: string) => call<DeadlineAlertState>(`/cases/${id}/services/alerts`),
  getFamilySummary: (id: string) => call<FamilySummaryData>(`/cases/${id}/family/summary`),
  getCriminalSummary: (id: string) => call<CriminalSummaryData>(`/cases/${id}/criminal/summary`),
  getKitSpec: (id: string) => call<KitSpecData>(`/cases/${id}/kit-spec`),
  getEvictionSummary: (id: string) => call<EvictionSummaryData>(`/cases/${id}/eviction/summary`),
  saveEvictionMeta: (id: string, body: Record<string, unknown>) =>
    call<EvictionSummaryData>(`/cases/${id}/eviction/meta`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  saveCriminalMeta: (id: string, body: Record<string, unknown>) =>
    call<CriminalSummaryData>(`/cases/${id}/criminal/meta`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  saveFamilyMeta: (
    id: string,
    body: FamilyMeta & { family_subtrack?: string },
  ) =>
    call<FamilySummaryData>(`/cases/${id}/family/meta`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  generateExhibitTranscript: (id: string, exId: string) =>
    call<{ exhibit_id: string; exhibit_code: string; filename: string; line_count: number; pii_redacted: number; notice: string }>(
      `/cases/${id}/exhibits/${exId}/transcript`,
      { method: "POST" },
    ),
  uploadScraProof: (id: string, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return call<{ scra_verified: boolean; exhibit_code: string; filename: string; notice: string }>(
      `/cases/${id}/stations/S10/scra-proof`,
      { method: "POST", body: fd },
    );
  },
  getRegisteredAgents: (id: string) =>
    call<{ cards: { party_id: string; name: string; is_business_entity: boolean; service_agent: string; address: string; lookup_url: string; guidance: string }[]; portal_url: string }>(
      `/cases/${id}/services/registered-agents`,
    ),
  dispatchProcessServer: (id: string, target_name = "", target_address = "") =>
    call<{ order_id: string; order_ref: string; mode: string; vault_exhibit_code: string; notice: string }>(
      `/cases/${id}/services/process-server`,
      json("POST", { target_name, target_address }),
    ),
  orderPrintBinders: (id: string, copies = 3) =>
    call<{ order_id: string; order_ref: string; mode: string; quote: { copies: number; page_count: number; total_display: string }; spec_pdf_url: string; notice: string }>(
      `/cases/${id}/services/print-binders`,
      json("POST", { copies }),
    ),
  startRonSession: (id: string, doc_label = "Sworn Affidavit / Verification") =>
    call<{ order_id: string; order_ref: string; mode: string; session_url: string; cprc_132_note: string; next_step: string }>(
      `/cases/${id}/services/ron-session`,
      json("POST", { doc_label }),
    ),
  runVaultVisionBatch: (id: string) =>
    call<{ processed: number; skipped: number; exhibits_updated: number; statements_added: number; provider: string; notice: string }>(
      `/cases/${id}/stations/S04/vision-batch`,
      { method: "POST" },
    ),
  runCrossCompare: (id: string) =>
    call<{ added: number; conflicts: { id: string; code: string; topic: string; record_a: string; record_b: string }[]; provider: string; notice: string }>(
      `/cases/${id}/services/cross-compare`,
      { method: "POST" },
    ),
  uploadScreenshotsToTimeline: (id: string, files: File[]) => {
    const fd = new FormData();
    files.forEach((f) => fd.append("files", f));
    return call<ScreenshotsTimelineResult>(`/cases/${id}/stations/S04/screenshots-to-timeline`, { method: "POST", body: fd });
  },
  runOpposingDiff: (id: string, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return call<OpposingDiffResult>(`/cases/${id}/stations/S04/opposing-diff`, { method: "POST", body: fd });
  },
  getGuidedEFilePrep: (id: string) =>
    call<GuidedEFilePrepState>(`/cases/${id}/services/guided-efile-prep`),
  requestGuidedEFilePrep: (
    id: string,
    body: {
      preferred_window: string;
      contact_email?: string;
      contact_phone?: string;
      has_efile_account?: boolean;
      note?: string;
    },
  ) =>
    call<GuidedEFilePrepRequestResult>(`/cases/${id}/services/guided-efile-prep`, json("POST", body)),
  polishStatementOfFacts: (id: string) =>
    call<{ narrative: string; paragraphs: string[]; fact_count: number; provider: string; notice: string }>(
      `/cases/${id}/services/polish-facts`,
      { method: "POST" },
    ),
  getMunicipalSummary: (id: string) => call<MunicipalSummary>(`/cases/${id}/municipal/summary`),
  putMunicipalMeta: (id: string, body: Record<string, unknown>) =>
    call<MunicipalSummary>(`/cases/${id}/municipal/meta`, json("PUT", body)),
  scanMunicipalTicket: (id: string, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return call<{ fields_found: number; notice: string; summary: MunicipalSummary }>(
      `/cases/${id}/municipal/scan-ticket`,
      { method: "POST", body: fd },
    );
  },
  uploadMunicipalProof: (id: string, stage: "t08_filing_receipt" | "t09_completion_proof" | "t10_dismissal_order", file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return call<{ stage: string; exhibit_code: string; notice: string; summary: MunicipalSummary }>(
      `/cases/${id}/municipal/proof/${stage}`,
      { method: "POST", body: fd },
    );
  },
  unlockMunicipalKit: (id: string) =>
    call<{ unlocked: boolean; mode: string; checkout_url?: string; price_display: string; notice?: string }>(
      `/cases/${id}/municipal/unlock`,
      { method: "POST" },
    ),
  trackEvent: (event_name: string, target = "", jurisdiction = "TX") => {
    void fetch("/api/v2/events", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ event_name, target, jurisdiction }),
    }).catch(() => null);
  },
  saveAlerts: (
    id: string,
    body: { email?: string; phone?: string; email_opt_in?: boolean; sms_opt_in?: boolean; cadence_days?: number[] },
  ) => call<DeadlineAlertState>(`/cases/${id}/services/alerts`, json("PUT", body)),
  sendTestAlert: (id: string) => call<{ sent_count: number; state: DeadlineAlertState }>(`/cases/${id}/services/alerts/send-test`, { method: "POST" }),
  runPublicCalculator: (body: {
    mode: "limitations" | "answer";
    jurisdiction: string;
    claim_family?: string;
    incident_date?: string;
    amount?: number;
    court_tier?: string;
    served_date?: string;
  }) => call<PublicCalcResult>("/public/calculator", json("POST", body)),
  getS05Research: (id: string, q?: string) =>
    call<S05ResearchData>(`/cases/${id}/stations/S05/research${q?.trim() ? `?q=${encodeURIComponent(q.trim())}` : ""}`),
  parseTrialSetting: (id: string, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return call<PendingParseResult>(`/cases/${id}/services/trial-setting/parse`, { method: "POST", body: fd });
  },
  commitTrialSetting: (id: string, order_id: string, accepted_fields: { field: string; value: string }[]) =>
    call<{ order_id: string; status: string; written: string[]; notice: string }>(
      `/cases/${id}/services/trial-setting/commit`,
      json("POST", { order_id, accepted_fields }),
    ),
  parseServedPetition: (id: string, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return call<PendingParseResult>(`/cases/${id}/services/served-petition/parse`, { method: "POST", body: fd });
  },
  getPendingServedPetition: (id: string) =>
    call<{ pending: PendingParseResult | null }>(`/cases/${id}/services/served-petition/pending`),
  dismissServedPetition: (id: string, order_id: string) =>
    call<{ ok: boolean }>(`/cases/${id}/services/served-petition/dismiss`, json("POST", { order_id })),
  commitServedPetition: (id: string, order_id: string, accepted_fields: { field: string; value: string }[]) =>
    call<{ order_id: string; status: string; written: string[]; notice: string }>(
      `/cases/${id}/services/served-petition/commit`,
      json("POST", { order_id, accepted_fields }),
    ),
  parseTranscript: (id: string, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return call<TranscriptParseResult>(`/cases/${id}/m6/transcript/parse`, { method: "POST", body: fd });
  },
  commitTranscript: (
    id: string,
    body: {
      order_id: string;
      accepted_admission_ids: string[];
      accepted_request_ids: string[];
      accepted_objection_ids: string[];
      accepted_conflict_ids: string[];
    },
  ) => call<{ order_id: string; status: string; committed: { admissions: number; open_requests: number; objections: number; conflicts: number } }>(`/cases/${id}/m6/transcript/commit`, json("POST", body)),
  completeCase: (id: string) => call<{ id: string; current_station: string }>(`/cases/${id}/m6/complete`, { method: "POST" }),
  askAssistant: (
    id: string,
    station_id: string,
    question: string,
    history: { role: "user" | "model"; text: string }[] = [],
    model_tier: "flash" | "pro" = "flash",
    dev_mode = false,
    ui_url = "",
  ) =>
    call<{ answer: string; provider: string; model: string; model_tier?: string; pii_masked: number; nav_action?: GuideNavAction | null; dev_mode?: boolean }>(
      `/cases/${id}/assistant`,
      json("POST", { station_id, question, history, model_tier, dev_mode, ui_url }),
    ),
  devHydrateCase: (id: string, preset: string) =>
    call<{ preset: string; station: string; notice: string }>(`/dev/cases/${id}/hydrate`, json("POST", { preset })),
  devSaveNote: (id: string, body: { station_id: string; note: string; ui_url?: string }) =>
    call<{ id: string; station_id: string; track: string; note: string; created_at: string }>(
      `/dev/cases/${id}/notes`,
      json("POST", body),
    ),
  devListNotes: () =>
    call<{ notes: { id: string; case_id: string; station_id: string; track: string; note: string; ui_url: string; created_at: string }[] }>("/dev/notes"),
  devDeleteNote: (noteId: string) => call<{ deleted: boolean }>(`/dev/notes/${noteId}`, { method: "DELETE" }),
  getGuideStatus: (id: string, station_id: string) =>
    call<{
      station_id: string;
      greeting: string;
      primary_action: { label: string; station_id: string; hint: string };
      guided_questions: string[];
      municipal_step?: number;
      current_gate?: {
        id: string;
        station_id: string;
        title: string;
        guide_says: string;
        hint: string;
        passed: boolean;
        missing: string;
        handoff_line: string;
        deliverables: string[];
      };
      next_gate?: {
        id: string;
        station_id: string;
        title: string;
        handoff_line: string;
      } | null;
      current_gate_passed?: boolean;
      missing_for_gate?: string;
      viewed_ahead?: boolean;
      step_index?: number;
      step_total?: number;
      counts: { pending_cards: number; accepted_facts: number; exhibits: number; unindexed_media: number };
      progress_summary: string;
    }>(`/cases/${id}/guide/status?station_id=${encodeURIComponent(station_id)}`),

  // Review Pins (Keep / Edit / Cut + Note bar across all 15 stations)
  listPins: (id: string) => call<{ pins: ReviewPin[] }>(`/cases/${id}/pins`),
  createPin: (id: string, body: { station_id: string; target_text: string; action: "keep" | "edit" | "cut"; note: string }) =>
    call<{ pin: ReviewPin; pins: ReviewPin[] }>(`/cases/${id}/pins`, json("POST", body)),
  updatePin: (id: string, pinId: string, body: Partial<{ action: "keep" | "edit" | "cut"; note: string; target_text: string }>) =>
    call<{ pin: ReviewPin; pins: ReviewPin[] }>(`/cases/${id}/pins/${pinId}`, json("PATCH", body)),
  deletePin: (id: string, pinId: string) => call<{ pins: ReviewPin[] }>(`/cases/${id}/pins/${pinId}`, { method: "DELETE" }),
  getRearAssessment: (id: string) => call<RearAssessment>(`/cases/${id}/rear-assessment`),
  getPipeline: (id: string) => call<PipelineData>(`/cases/${id}/pipeline`),
  getTruth: (id: string) =>
    call<{
      money?: {
        role?: string;
        claimed_total: number;
        plaintiff_claim_context?: number;
        stated_total?: number | null;
        total_mismatch?: boolean;
        mismatch_detail?: string;
        offer_total_excluded: number;
        quote_total_context?: number;
        paid_total_context?: number;
      };
    }>(`/cases/${id}/truth`),
  getGraph: (id: string) => call<CaseGraphData>(`/cases/${id}/graph`),
  confirmStatement: (id: string, sid: string) => call<CaseGraphData>(`/cases/${id}/statements/${sid}`, { method: "PATCH" }),
  deleteStatement: (id: string, sid: string) => call<CaseGraphData>(`/cases/${id}/statements/${sid}`, { method: "DELETE" }),
  confirmConflict: (id: string, cid: string) => call<CaseGraphData>(`/cases/${id}/conflicts/${cid}`, { method: "PATCH" }),
  deleteConflict: (id: string, cid: string) => call<CaseGraphData>(`/cases/${id}/conflicts/${cid}`, { method: "DELETE" }),
  inspectPreflight: (id: string, file: File, filingCode: string, docId?: string) => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("filing_code", filingCode);
    if (docId) fd.append("doc_id", docId);
    return call<PreflightScanResult>(`/cases/${id}/preflight/inspect`, { method: "POST", body: fd });
  },
};

export interface ExitDoorsData {
  court_tier: string;
  is_jp: boolean;
  judgment_amount: number;
  judgment_on: string | null;
  door_b_appeal: {
    rule: string;
    deadline_days: number;
    due_date: string | null;
    roll_note: string;
    bond_amount: number;
    bond_formula: string;
    indigent_option: string;
  };
  door_c_enforcement: {
    abstract_rule: string;
    abstract_ready: boolean;
    writ_rule: string;
    writ_eligible_on: string | null;
    writ_eligible_now: boolean;
  };
}

export interface AuthMeData {
  authenticated: boolean;
  guest?: boolean;
  auth_required: boolean;
  invite_required: boolean;
  google_client_id?: string;
  user: { id: string; email: string } | null;
  is_dev?: boolean;
  active_case_id: string;
  enabled_tracks?: string[];
}

export interface BinderPreviewData {
  caption: string;
  cause_number: string;
  claimed_total: number;
  offer_total_excluded: number;
  accepted_facts: number;
  exhibits_count: number;
  estimated_pages: number;
  price_cents: number;
  price_display: string;
  paywall_mode: string;
  unlocked: boolean;
  checkout_url?: string;
  pipeline_earned?: boolean;
  pipeline_missing?: string[];
  download_url: string;
}

export interface PendingParseField {
  field: string;
  label: string;
  value: string;
  page: number;
  line: number;
  excerpt: string;
}

export interface PendingParseResult {
  order_id: string;
  status: string;
  filename: string;
  pending_fields: PendingParseField[];
  notice: string;
}

export interface PreflightCheckItem {
  id: string;
  label: string;
  rule: string;
  passed: boolean;
  page: number | null;
  line: number | null;
  excerpt: string;
  detail: string;
}

export interface PreflightScanResult {
  filename: string;
  page_count: number;
  passed: number;
  total: number;
  ready: boolean;
  halted_on: PreflightCheckItem | null;
  checks: PreflightCheckItem[];
}

export interface CaseStatementCard {
  id: string;
  code: string;
  speaker: string;
  quote: string;
  occurred_on: string | null;
  source_type: string;
  exhibit_id: string;
  confirmed: boolean;
}

export interface CaseConflictCard {
  id: string;
  code: string;
  topic: string;
  record_a: string;
  record_b: string;
  statement_id: string;
  exhibit_id: string;
  confirmed: boolean;
}

export interface CaseGraphData {
  statements: CaseStatementCard[];
  conflicts: CaseConflictCard[];
}

export interface PipelineStage {
  id: string;
  num: number;
  label: string;
  room: "R1" | "R2" | "R3";
  target: string;
  status: "done" | "current" | "ready";
  truth_doc: string;
  next_hint: string;
}

export interface MotionTrigger {
  id: string;
  title: string;
  rule: string;
  status: "triggered" | "not_triggered";
  reason: string;
}

export interface PipelineData {
  case_id: string;
  track: string;
  role: string;
  court_tier: string;
  is_jp: boolean;
  active_stage: string;
  completed_count: number;
  total_stages: number;
  stages: PipelineStage[];
  motion_triggers: MotionTrigger[];
}

export interface ReviewPin {
  id: string;
  station_id: string;
  target_text: string;
  action: "keep" | "edit" | "cut";
  note: string;
  created_at: string;
}

export interface TranscriptParseResult {
  order_id: string;
  exhibit_id: string;
  filename: string;
  witness: string;
  exam_date: string;
  location: string;
  total_pdf_pages: number;
  body_pages_parsed: number;
  concordance_pages_stripped: number[];
  total_questions_parsed: number;
  admissions: { id: string; q_num: number; page: number; line: number; cite: string; speaker: string; question: string; answer: string; quote: string }[];
  open_requests: { id: string; kind: string; page: number; line: number; cite: string; title: string; detail: string }[];
  objections: { id: string; page: number; line: number; cite: string; q_num: number | null; question: string; counsel: string; ground: string; excerpt: string }[];
  exhibits: { code: string; pages: number[]; flags: string[]; sample_context: string }[];
  conflicts: { id: string; topic: string; record_a: string; record_b: string }[];
  notice: string;
}

export interface MotionCriticalPoint {
  id: string;
  label: string;
  rule: string;
  edu_tip: string;
  met?: boolean;
  finding?: string;
}

export interface MotionStandard {
  num: number;
  id: string;
  title: string;
  rule: string;
  filing_code: string;
  what_is_it: string;
  pdf_url: string;
  companions?: string[];
  bundle_zip_url?: string;
  critical_points: MotionCriticalPoint[];
}

export interface MotionAuditResult {
  motion_id: string;
  motion_title: string;
  rule: string;
  filename: string;
  page_count: number;
  provider: string;
  passed: number;
  total: number;
  ready: boolean;
  efile_checks: { id: string; label: string; met: boolean }[];
  critical_points: MotionCriticalPoint[];
  disclaimer: string;
}

export interface CertifiedMailOrderResult {
  order_id: string;
  exhibit_id?: string;
  exhibit_code?: string;
  receipt_file_url?: string;
  mode: string;
  notice_kind: string;
  notice_label: string;
  rule: string;
  provider_id: string;
  tracking_number: string;
  recipient_name: string;
  recipient_address: string;
  sender_name: string;
  sender_address: string;
  dispatched_at: string;
  expected_delivery_date: string;
  status: string;
}

export interface CertifiedMailState {
  mode: string;
  price_cents: number;
  price_display: string;
  notice_types: { id: string; label: string; rule: string }[];
  defaults: { sender_name: string; sender_address: string; recipient_name: string; recipient_address: string };
  orders: CertifiedMailOrderResult[];
}

export interface DeadlineAlertState {
  channels: { email: string; sms: string };
  email: string;
  phone: string;
  email_opt_in: boolean;
  sms_opt_in: boolean;
  cadence_days: number[];
  upcoming: { key: string; label: string; due_date: string; days_until: number; rule_cite: string }[];
  recent_deliveries: { channel: string; mode: string; to: string; status: string; sent_at?: string }[];
}

export interface PublicCalcResult {
  mode: string;
  jurisdiction: string;
  label: string;
  due_date: string;
  rule_cite: string;
  roll_note: string;
  tier_summary: string;
  disclaimer: string;
}

export interface S05ResearchData {
  jurisdiction: string;
  provider: string;
  portal_url: string;
  results: {
    family: string;
    case_name: string;
    citation: string;
    court: string;
    year: string;
    summary: string;
    url: string;
    source: string;
  }[];
  disclaimer: string;
}
