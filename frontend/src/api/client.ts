/** Strongly typed API client for CourtForge Online FastAPI backend. */

export type JurisdictionId = 'tx_trcp' | 'fed_frcp' | 'ca_ccp' | 'us_univ';
export type ProceedingType =
  | 'civil_defense'
  | 'civil_plaintiff'
  | 'business_litigation'
  | 'family'
  | 'criminal_defense'
  | 'administrative';
export type LanguageCode = 'en' | 'es';
export type ByobBotChoice = 'none' | 'chatgpt' | 'claude' | 'gemini' | 'ollama' | 'other';
export type RoomId =
  | 'binder'
  | 'podium_vault'
  | 'podium_discovery'
  | 'podium_timeline'
  | 'podium_deadlines'
  | 'clerk'
  | 'judge'
  | 'jury'
  | 'courtroom'
  | 'library'
  | 'appeals';
export type DraftTemplateId =
  | 'original_answer'
  | 'original_petition'
  | 'family_response'
  | 'criminal_discovery'
  | 'fee_waiver'
  | 'jury_demand'
  | 'exhibit_list'
  | 'notice_of_appeal';

export interface ProceedingProfile {
  id: ProceedingType;
  name: string;
  short: string;
  party_a_label: string;
  party_b_label: string;
  user_role_label: string;
  burden_of_proof: string;
  jury_note: string;
  jury_fee_applies: boolean;
  safety_banner: string;
  strict_minor_privacy: boolean;
  primary_action_id: string;
  primary_action_title: string;
  primary_template: DraftTemplateId;
  milestone_primary_label?: string;
  milestone_discovery_label?: string;
  milestone_judgment_label?: string;
  exhibit_example: string;
}

export interface ExhibitScanResult {
  bates_number: string;
  filename: string;
  mode: string;
  doc_kind?: string;
  suggested_source?: 'my_proof' | 'opposing_side' | 'court_clerk';
  case_number_hint?: string;
  court_hint?: string;
  extracted_dates: string[];
  extracted_amounts: string[];
  pii_counts: Record<string, number>;
  pii_total: number;
  excerpt: string;
  needs_vision_ocr: boolean;
  exif_captured_at?: string;
  exif_date_iso?: string;
  exif_device?: string;
  exif_source?: string;
  suggested_timeline: {
    event_date: string;
    title: string;
    description: string;
    linked_bates: string;
  } | null;
}

export interface IntakeAutoReadResponse {
  evidence: EvidenceItem;
  proposal: ExhibitScanResult;
  case: CaseDetail;
}

export interface IntakeZipResponse {
  archive_filename: string;
  separated_count: number;
  skipped_count: number;
  items: Array<{ evidence: EvidenceItem; proposal: ExhibitScanResult }>;
  skipped: Array<{ filename: string; reason: string }>;
  case: CaseDetail;
}

export interface RedactedBriefResult {
  brief_text: string;
  redactions_applied: number;
  privacy_rule: string;
  truth_hash: string;
  proceeding_type: string;
  jurisdiction_id: string;
  bot_choice: string;
  bot_label: string;
  release_version: string;
  release_accepted_at: string;
}

export interface MissingFieldsAudit {
  gap_count: number;
  proceeding_name: string;
  truth_hash: string;
  gaps: Array<{ room: string; field: string; action: string }>;
}

export interface RuleSpec {
  citation: string;
  text: string;
}

export interface CartridgeSpec {
  id: JurisdictionId;
  name: string;
  short: string;
  default_court: string;
  efiling_portal: string;
  rules: Record<string, RuleSpec>;
}

export interface EvidenceItem {
  id: string;
  bates_seq: number;
  bates_number: string;
  filename: string;
  mime_type: string;
  size_bytes: number;
  sha256_server: string;
  sha256_client: string | null;
  hash_verified: boolean;
  binder_tab: string;
  event_date: string;
  summary: string;
  doc_status: 'unclassified' | 'draft' | 'executed' | 'certified_copy';
  linked_transcript_bates: string;
  media_timestamps_json: string;
  created_at: string;
}

export interface MediaTimestampItem {
  time: string;
  note: string;
}

export interface WitnessEntry {
  id: string;
  name: string;
  role: string;
  linked_bates: string;
  subpoena_status: 'not_issued' | 'issued' | 'served' | 'voluntary' | 'testified';
  notes: string;
}

export interface ServiceProofEntry {
  id: string;
  recipient: string;
  method: string;
  tracking_number: string;
  date_mailed: string;
  date_served: string;
  linked_bates: string;
  notes: string;
}

export interface ObjectionLogEntry {
  id: string;
  hearing_date: string;
  motion_or_objection: string;
  ruling: 'sustained' | 'overruled' | 'granted' | 'denied' | 'pending';
  linked_bates: string;
  notes: string;
}

export interface LedgerEntry {
  id: string;
  entry_type: 'expense' | 'payment_credit' | 'demand' | 'offer';
  entry_date: string;
  description: string;
  amount_cents: number;
  linked_bates: string;
}

export interface TimelineEvent {
  id: string;
  event_date: string;
  title: string;
  description: string;
  linked_bates: string;
}

export interface ConflictEntry {
  id: string;
  category: string;
  opposing_claim: string;
  evidence_rebuttal: string;
  linked_bates: string;
  status: 'proposed' | 'accepted' | 'rejected';
  reason_text: string;
}

export interface DiscoveryItem {
  id: string;
  direction: string;
  item_title: string;
  category: string;
  reason_text: string;
  status: 'proposed' | 'accepted' | 'received' | 'rejected';
  linked_bates: string;
  source_bates: string;
  served_date_iso: string;
  response_due_iso: string;
}

export interface ClaimElement {
  id: string;
  claim_title: string;
  element_text: string;
  status: string;
  linked_bates: string;
  missing_note: string;
}

export interface JurorSeat {
  id: string;
  seat_number: number;
  label: string;
  notes: string;
  status: 'neutral' | 'kept' | 'struck';
  strike_type: 'none' | 'for_cause' | 'peremptory';
}

export interface DeadlineItem {
  id: string;
  title: string;
  jurisdiction_id: string;
  rule_citation: string;
  basis_label: string;
  served_date_iso: string | null;
  due_date_iso: string | null;
  due_date_display: string;
  days_remaining: number | null;
  adjusted_for_weekend: boolean;
  completed: boolean;
  is_overdue: boolean;
  status: 'SATISFIED' | 'OVERDUE' | 'DUE_SOON' | 'UPCOMING' | 'UNVERIFIED';
  display_label: string;
}

export interface CanonicalCounts {
  evidence_sealed: number;
  timeline_events: number;
  conflicts_logged: number;
  conflicts_pending: number;
  conflicts_summary_line: string;
  discovery_accepted: number;
  discovery_pending: number;
  claim_elements_proven: number;
  claim_elements_total: number;
  claim_elements_missing: number;
  jurors_total: number;
  jurors_kept: number;
  jurors_struck: number;
  jurors_neutral: number;
  deadlines_open: number;
  deadlines_overdue: number;
  deadlines_satisfied: number;
  filing_receipts_logged: number;
  readiness_score: number;
  free_binders_remaining: number;
}

export interface ConsistencyReport {
  passed: boolean;
  checks_run: number;
  as_of_date_iso: string;
  as_of_date_display: string;
  truth_hash: string;
  invariants: string[];
}

export interface CaseTruthRecord {
  case_id: string;
  case_number: string;
  jurisdiction_id: string;
  as_of_date_iso: string;
  as_of_date_display: string;
  served_date_iso: string | null;
  served_date_display: string;
  judgment_date_iso?: string | null;
  judgment_date_display?: string;
  counts: CanonicalCounts;
  deadlines: DeadlineItem[];
  primary_deadline: DeadlineItem | null;
  ripeness_actions: RipenessAction[];
  readiness: ReadinessSummary;
  consistency: ConsistencyReport;
}

export interface RipenessAction {
  id: string;
  title: string;
  status: 'REQUIRED' | 'ONLY OPTION' | 'AVAILABLE' | 'BLOCKED' | 'UNRESOLVED';
  reason: string;
  rule_citation: string;
  draft_template: string | null;
}

export interface ReadinessSummary {
  score: number;
  min_bound: number;
  max_bound: number;
  disclaimer: string;
  evidence_count: number;
  proven_elements: number;
  total_elements: number;
  free_binders_remaining: number;
}

export interface FilingReceipt {
  id: string;
  filing_title: string;
  portal_name: string;
  envelope_number: string;
  milestone_flag: string;
  notes: string;
  filed_at: string;
}

export interface EfilePreflightReport {
  verdict: 'CLERK_READY' | 'CLERK_WARNING' | 'CLERK_BLOCKED';
  jurisdiction_id: string;
  portal_name: string;
  portal_url: string;
  privacy_rule: string;
  max_file_mb: number;
  max_envelope_mb: number;
  total_envelope_mb: number;
  blocker_count: number;
  warning_count: number;
  total_pii_hits: number;
  issues: Array<{ severity: string; code: string; message: string }>;
  upload_checklist: string[];
}

export interface CourtListenerResult {
  case_name: string;
  citation: string;
  court: string;
  date_filed: string;
  snippet: string;
  url: string;
}

export interface CourtListenerResponse {
  status: string;
  query: string;
  jurisdiction_id: string;
  results: CourtListenerResult[];
  notice: string;
  manual_search_url?: string;
}

export interface CaseDetail {
  id: string;
  case_number: string;
  title: string;
  plaintiff_name: string;
  defendant_name: string;
  party_role: string;
  proceeding_type: ProceedingType;
  proceeding_profile: ProceedingProfile;
  jurisdiction_id: JurisdictionId;
  court_name: string;
  judge_name: string;
  courtroom_info: string;
  language: LanguageCode;
  answer_filed: boolean;
  fee_waiver_filed: boolean;
  discovery_open: boolean;
  jury_demand_filed: boolean;
  judgment_entered: boolean;
  judgment_date_iso: string | null;
  binders_compiled_this_month: number;
  intake_completed: boolean;
  byob_enabled: boolean;
  byob_bot_choice: string;
  byob_release_accepted: boolean;
  byob_release_accepted_at: string | null;
  byob_release_version: string;
  readiness: ReadinessSummary;
  cartridge: CartridgeSpec;
  ripeness_actions: RipenessAction[];
  evidence_items: EvidenceItem[];
  timeline_events: TimelineEvent[];
  conflicts: ConflictEntry[];
  claim_elements: ClaimElement[];
  jurors: JurorSeat[];
  deadlines: DeadlineItem[];
  filing_receipts: FilingReceipt[];
  discovery_items: DiscoveryItem[];
  witnesses: WitnessEntry[];
  service_proofs: ServiceProofEntry[];
  objection_logs: ObjectionLogEntry[];
  ledger_entries: LedgerEntry[];
  truth: CaseTruthRecord;
}

export interface AuthStatus {
  auth_enforced: boolean;
  authenticated: boolean;
  user_id: string;
  email: string;
  display_name: string;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  user: { id: string; email: string; display_name: string };
}

const API_BASE = (
  ((import.meta as unknown as { env?: Record<string, string> }).env?.VITE_API_BASE || '')
).replace(/\/$/, '');
const AUTH_TOKEN_KEY = 'courtforge_auth_token';

export function getAuthToken(): string | null {
  try {
    return typeof localStorage !== 'undefined' ? localStorage.getItem(AUTH_TOKEN_KEY) : null;
  } catch {
    return null;
  }
}

export function setAuthToken(token: string | null): void {
  try {
    if (typeof localStorage === 'undefined') return;
    if (token) localStorage.setItem(AUTH_TOKEN_KEY, token);
    else localStorage.removeItem(AUTH_TOKEN_KEY);
  } catch {
    // Ignore storage errors in restricted contexts
  }
}

function withAuthHeaders(init?: RequestInit): RequestInit {
  const token = getAuthToken();
  if (!token) return init ?? {};
  const headers = new Headers(init?.headers ?? {});
  if (!headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`);
  }
  return { ...init, headers };
}

async function apiFetch(url: string, init?: RequestInit): Promise<Response> {
  return fetch(`${API_BASE}${url}`, withAuthHeaders(init));
}

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await apiFetch(url, init);
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`API ${res.status}: ${body || res.statusText}`);
  }
  return (await res.json()) as T;
}

export async function fetchAuthStatus(): Promise<AuthStatus> {
  return requestJson<AuthStatus>('/api/auth/status');
}

export async function registerAccount(
  email: string,
  password: string,
  displayName = '',
): Promise<AuthTokenResponse> {
  const res = await requestJson<AuthTokenResponse>('/api/auth/register', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password, display_name: displayName }),
  });
  setAuthToken(res.access_token);
  return res;
}

export async function loginAccount(email: string, password: string): Promise<AuthTokenResponse> {
  const res = await requestJson<AuthTokenResponse>('/api/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
  });
  setAuthToken(res.access_token);
  return res;
}

export function logoutAccount(): void {
  setAuthToken(null);
}

export async function fetchDefaultCase(): Promise<CaseDetail> {
  return requestJson<CaseDetail>('/api/cases/default');
}

export async function patchCase(caseId: string, patch: Record<string, unknown>): Promise<CaseDetail> {
  return requestJson<CaseDetail>(`/api/cases/${encodeURIComponent(caseId)}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(patch),
  });
}

export async function sha256File(file: File): Promise<string | null> {
  // crypto.subtle exists only in secure contexts (HTTPS / localhost / 127.0.0.1).
  // Gracefully return null on plain-HTTP LAN hosts so server-side SHA-256 still seals cleanly.
  if (typeof crypto === 'undefined' || !crypto.subtle) {
    return null;
  }
  const buf = await file.arrayBuffer();
  const hashBuf = await crypto.subtle.digest('SHA-256', buf);
  return Array.from(new Uint8Array(hashBuf))
    .map((b) => b.toString(16).padStart(2, '0'))
    .join('');
}

export async function uploadEvidenceFile(caseId: string, file: File): Promise<EvidenceItem> {
  const clientHash = await sha256File(file);
  const fd = new FormData();
  fd.append('file', file);
  if (clientHash) fd.append('sha256_client', clientHash);
  return requestJson<EvidenceItem>(`/api/cases/${encodeURIComponent(caseId)}/evidence`, {
    method: 'POST',
    body: fd,
  });
}

export async function intakeAndAutoReadFile(
  caseId: string,
  file: File,
): Promise<{ duplicate: true; message: string } | { duplicate: false; data: IntakeAutoReadResponse }> {
  const clientHash = await sha256File(file);
  const fd = new FormData();
  fd.append('file', file);
  if (clientHash) fd.append('sha256_client', clientHash);
  const res = await apiFetch(`/api/cases/${encodeURIComponent(caseId)}/evidence/intake`, {
    method: 'POST',
    body: fd,
  });
  if (res.status === 409) {
    const err = await res.json().catch(() => ({ detail: { message: 'Exact duplicate already in vault.' } }));
    const msg = err?.detail?.message || 'Exact duplicate file already in your Case Vault.';
    return { duplicate: true, message: msg };
  }
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`Upload failed (${res.status}): ${body || res.statusText}`);
  }
  return { duplicate: false, data: (await res.json()) as IntakeAutoReadResponse };
}

export async function intakeZipArchive(caseId: string, file: File): Promise<IntakeZipResponse> {
  const fd = new FormData();
  fd.append('file', file);
  const res = await apiFetch(`/api/cases/${encodeURIComponent(caseId)}/evidence/intake-zip`, {
    method: 'POST',
    body: fd,
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`ZIP separation failed (${res.status}): ${body || res.statusText}`);
  }
  return (await res.json()) as IntakeZipResponse;
}

export interface IntakeEmailResponse {
  email_filename: string;
  email_subject: string;
  email_from: string;
  email_date_iso: string;
  extracted_attachments: number;
  skipped_count: number;
  items: Array<{ evidence: EvidenceItem; proposal: ExhibitScanResult }>;
  skipped: Array<{ filename: string; reason: string }>;
  case: CaseDetail;
}

export async function intakeEmailFile(caseId: string, file: File): Promise<IntakeEmailResponse> {
  const fd = new FormData();
  fd.append('file', file);
  const res = await apiFetch(`/api/cases/${encodeURIComponent(caseId)}/evidence/intake-email`, {
    method: 'POST',
    body: fd,
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`Email attachment extraction failed (${res.status}): ${body || res.statusText}`);
  }
  return (await res.json()) as IntakeEmailResponse;
}

export interface AttachTranscriptResponse {
  parent_bates: string;
  evidence: EvidenceItem;
  proposal: ExhibitScanResult;
  case: CaseDetail;
}

export async function attachAutoTranscript(
  caseId: string,
  evidenceId: string,
  payload: {
    transcript_text: string;
    source_kind: 'audio_video' | 'image_ocr';
    model_label: string;
    timestamps?: MediaTimestampItem[];
  },
): Promise<AttachTranscriptResponse> {
  return requestJson<AttachTranscriptResponse>(
    `/api/cases/${encodeURIComponent(caseId)}/evidence/${encodeURIComponent(evidenceId)}/attach-transcript`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    },
  );
}

export async function updateTranscriptTextExhibit(
  caseId: string,
  evidenceId: string,
  text: string,
  markReviewed = false,
): Promise<CaseDetail> {
  return requestJson<CaseDetail>(
    `/api/cases/${encodeURIComponent(caseId)}/evidence/${encodeURIComponent(evidenceId)}/text`,
    {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text, mark_reviewed: markReviewed }),
    },
  );
}

export async function fetchOriginalEvidenceBlob(caseId: string, evidenceId: string): Promise<Blob> {
  const res = await apiFetch(
    `/api/cases/${encodeURIComponent(caseId)}/evidence/${encodeURIComponent(evidenceId)}/original`,
  );
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`Could not load original file (${res.status}): ${body || res.statusText}`);
  }
  return res.blob();
}

export async function openOriginalEvidenceInNewTab(caseId: string, evidenceId: string): Promise<void> {
  const blob = await fetchOriginalEvidenceBlob(caseId, evidenceId);
  const url = URL.createObjectURL(blob);
  const win = window.open(url, '_blank', 'noopener');
  if (!win) {
    // Popup blocker fallback: trigger safe download/open via anchor
    const a = document.createElement('a');
    a.href = url;
    a.target = '_blank';
    a.rel = 'noopener noreferrer';
    document.body.appendChild(a);
    a.click();
    a.remove();
  }
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

export async function deleteEvidenceItem(caseId: string, evidenceId: string): Promise<CaseDetail> {
  return requestJson<CaseDetail>(
    `/api/cases/${encodeURIComponent(caseId)}/evidence/${encodeURIComponent(evidenceId)}`,
    { method: 'DELETE' },
  );
}

export async function resetBlankWorkspace(caseId: string): Promise<CaseDetail> {
  return requestJson<CaseDetail>(`/api/cases/${encodeURIComponent(caseId)}/reset-blank`, {
    method: 'POST',
  });
}

export async function patchJurorSeat(
  caseId: string,
  seatId: string,
  patch: Partial<Pick<JurorSeat, 'label' | 'notes' | 'status' | 'strike_type'>>,
): Promise<JurorSeat> {
  return requestJson<JurorSeat>(
    `/api/cases/${encodeURIComponent(caseId)}/jurors/${encodeURIComponent(seatId)}`,
    {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(patch),
    },
  );
}

export async function addConflictEntry(
  caseId: string,
  payload: { category: string; opposing_claim: string; evidence_rebuttal: string; linked_bates: string },
): Promise<ConflictEntry> {
  return requestJson<ConflictEntry>(`/api/cases/${encodeURIComponent(caseId)}/conflicts`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export async function decideConflictProposal(
  caseId: string,
  conflictId: string,
  decision: 'accept' | 'reject',
): Promise<CaseDetail> {
  return requestJson<CaseDetail>(
    `/api/cases/${encodeURIComponent(caseId)}/conflicts/${encodeURIComponent(conflictId)}/decide`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ decision }),
    },
  );
}

export async function decideDiscoveryProposal(
  caseId: string,
  itemId: string,
  decision: 'accept' | 'reject',
): Promise<CaseDetail> {
  return requestJson<CaseDetail>(
    `/api/cases/${encodeURIComponent(caseId)}/discovery/${encodeURIComponent(itemId)}/decide`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ decision }),
    },
  );
}

function triggerBlobDownload(blob: Blob, fallbackName: string, contentDisposition: string | null): string {
  let filename = fallbackName;
  if (contentDisposition) {
    const m = /filename="?([^"]+)"?/i.exec(contentDisposition);
    if (m && m[1]) filename = m[1];
  }
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1500);
  return filename;
}

export async function downloadDraftDocx(
  caseId: string,
  templateId: DraftTemplateId,
  includeSpanishSummary: boolean,
): Promise<string> {
  const res = await apiFetch(`/api/cases/${encodeURIComponent(caseId)}/drafts/docx`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      template_id: templateId,
      include_spanish_summary: includeSpanishSummary,
    }),
  });
  if (!res.ok) throw new Error(`Draft export failed (${res.status})`);
  const blob = await res.blob();
  return triggerBlobDownload(blob, `DRAFT_NOT_FILED_${templateId}.docx`, res.headers.get('Content-Disposition'));
}

export async function downloadClickableBinderPdf(
  caseId: string,
): Promise<{ filename: string; linkCount: number; sha256: string }> {
  const res = await apiFetch(`/api/cases/${encodeURIComponent(caseId)}/binder/pdf`, {
    method: 'POST',
  });
  if (!res.ok) throw new Error(`Binder compile failed (${res.status})`);
  const linkCount = Number(res.headers.get('X-CourtForge-Binder-Links') || '0');
  const sha256 = res.headers.get('X-CourtForge-Binder-SHA256') || '';
  const blob = await res.blob();
  const filename = triggerBlobDownload(blob, 'DRAFT_NOT_FILED_TrialBinder.pdf', res.headers.get('Content-Disposition'));
  return { filename, linkCount, sha256 };
}

export async function fetchEfilePreflight(caseId: string): Promise<EfilePreflightReport> {
  return requestJson<EfilePreflightReport>(`/api/cases/${encodeURIComponent(caseId)}/efile/preflight`);
}

export async function downloadEfileEnvelopeZip(
  caseId: string,
  templateId: DraftTemplateId,
  includeSpanishSummary: boolean,
): Promise<{ filename: string; verdict: string }> {
  const res = await apiFetch(`/api/cases/${encodeURIComponent(caseId)}/efile/envelope.zip`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      template_id: templateId,
      include_spanish_summary: includeSpanishSummary,
    }),
  });
  if (!res.ok) throw new Error(`E-File envelope build failed (${res.status})`);
  const verdict = res.headers.get('X-CourtForge-Efile-Verdict') || 'CHECKED';
  const blob = await res.blob();
  const filename = triggerBlobDownload(blob, 'EFILE_ENVELOPE.zip', res.headers.get('Content-Disposition'));
  return { filename, verdict };
}

export async function logFilingReceipt(
  caseId: string,
  payload: {
    filing_title: string;
    portal_name: string;
    envelope_number: string;
    milestone_flag: '' | 'answer_filed' | 'fee_waiver_filed' | 'jury_demand_filed';
    notes: string;
  },
): Promise<FilingReceipt> {
  return requestJson<FilingReceipt>(`/api/cases/${encodeURIComponent(caseId)}/efile/receipts`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export async function searchCourtListener(
  query: string,
  jurisdictionId: JurisdictionId,
): Promise<CourtListenerResponse> {
  const qs = new URLSearchParams({ q: query, jurisdiction: jurisdictionId, limit: '6' });
  return requestJson<CourtListenerResponse>(`/api/law-library/search?${qs.toString()}`);
}

export async function addTimelineEvent(
  caseId: string,
  payload: { event_date: string; title: string; description: string; linked_bates: string },
): Promise<TimelineEvent> {
  return requestJson<TimelineEvent>(`/api/cases/${encodeURIComponent(caseId)}/timeline`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export async function scanExhibitFacts(caseId: string, evidenceId: string): Promise<ExhibitScanResult> {
  return requestJson<ExhibitScanResult>(
    `/api/cases/${encodeURIComponent(caseId)}/evidence/${encodeURIComponent(evidenceId)}/scan`,
    { method: 'POST' },
  );
}

export async function fetchMissingFieldsAudit(caseId: string): Promise<MissingFieldsAudit> {
  return requestJson<MissingFieldsAudit>(`/api/cases/${encodeURIComponent(caseId)}/ai/audit`);
}

export async function sealLargeMediaReceipt(
  caseId: string,
  file: File,
): Promise<{ duplicate: true; message: string } | { duplicate: false; data: IntakeAutoReadResponse }> {
  const clientHash = await sha256File(file);
  if (!clientHash) {
    throw new Error(
      'Local browser SHA-256 sealing requires HTTPS or localhost. Open CourtForge over HTTPS/localhost to seal >25 MB media files locally.',
    );
  }
  const res = await apiFetch(`/api/cases/${encodeURIComponent(caseId)}/evidence/media-manifest`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      filename: file.name,
      mime_type: file.type || 'video/mp4',
      size_bytes: file.size,
      sha256_client: clientHash,
      event_date: '',
    }),
  });
  if (res.status === 409) {
    const err = await res.json().catch(() => ({ detail: { message: 'Exact duplicate already in vault.' } }));
    const msg = err?.detail?.message || 'Exact duplicate media receipt already in your Case Vault.';
    return { duplicate: true, message: msg };
  }
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`Media receipt sealing failed (${res.status}): ${body || res.statusText}`);
  }
  return { duplicate: false, data: (await res.json()) as IntakeAutoReadResponse };
}

export async function downloadDeadlinesIcs(caseId: string): Promise<string> {
  const res = await apiFetch(`/api/cases/${encodeURIComponent(caseId)}/deadlines.ics`);
  if (!res.ok) throw new Error(`Calendar export failed (${res.status})`);
  const blob = await res.blob();
  return triggerBlobDownload(blob, 'CourtForge_Deadlines.ics', res.headers.get('Content-Disposition'));
}

export async function downloadPortableArchiveZip(caseId: string): Promise<string> {
  const res = await apiFetch(`/api/cases/${encodeURIComponent(caseId)}/archive.zip`);
  if (!res.ok) throw new Error(`Portable archive export failed (${res.status})`);
  const blob = await res.blob();
  return triggerBlobDownload(blob, 'CourtForge_Case_Archive.zip', res.headers.get('Content-Disposition'));
}

export async function updateEvidenceMetadata(
  caseId: string,
  evidenceId: string,
  patch: {
    doc_status?: 'unclassified' | 'draft' | 'executed' | 'certified_copy';
    linked_transcript_bates?: string;
    event_date?: string;
    media_timestamps?: MediaTimestampItem[];
  },
): Promise<CaseDetail> {
  return requestJson<CaseDetail>(
    `/api/cases/${encodeURIComponent(caseId)}/evidence/${encodeURIComponent(evidenceId)}`,
    {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(patch),
    },
  );
}

export async function markDiscoveryServed(
  caseId: string,
  itemId: string,
  servedDateIso: string,
): Promise<CaseDetail> {
  return requestJson<CaseDetail>(
    `/api/cases/${encodeURIComponent(caseId)}/discovery/${encodeURIComponent(itemId)}/serve`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ served_date_iso: servedDateIso }),
    },
  );
}

export async function toggleDiscoveryReceived(caseId: string, itemId: string): Promise<CaseDetail> {
  return requestJson<CaseDetail>(
    `/api/cases/${encodeURIComponent(caseId)}/discovery/${encodeURIComponent(itemId)}/received`,
    { method: 'POST' },
  );
}

export async function addCustomDeadline(
  caseId: string,
  payload: { title: string; due_date_iso: string; source_bates: string; rule_citation?: string },
): Promise<CaseDetail> {
  return requestJson<CaseDetail>(`/api/cases/${encodeURIComponent(caseId)}/deadlines`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export async function toggleCustomDeadline(caseId: string, deadlineId: string): Promise<CaseDetail> {
  return requestJson<CaseDetail>(
    `/api/cases/${encodeURIComponent(caseId)}/deadlines/${encodeURIComponent(deadlineId)}/toggle`,
    { method: 'PATCH' },
  );
}

export async function deleteCustomDeadline(caseId: string, deadlineId: string): Promise<CaseDetail> {
  return requestJson<CaseDetail>(
    `/api/cases/${encodeURIComponent(caseId)}/deadlines/${encodeURIComponent(deadlineId)}`,
    { method: 'DELETE' },
  );
}

export async function addClaimElement(
  caseId: string,
  payload: { claim_title: string; element_text: string; linked_bates: string; status?: 'proven' | 'partial' | 'missing' },
): Promise<CaseDetail> {
  return requestJson<CaseDetail>(`/api/cases/${encodeURIComponent(caseId)}/claims`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export async function updateClaimElement(
  caseId: string,
  claimId: string,
  payload: { linked_bates?: string; status?: 'proven' | 'partial' | 'missing' },
): Promise<CaseDetail> {
  return requestJson<CaseDetail>(
    `/api/cases/${encodeURIComponent(caseId)}/claims/${encodeURIComponent(claimId)}`,
    {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    },
  );
}

export async function deleteClaimElement(caseId: string, claimId: string): Promise<CaseDetail> {
  return requestJson<CaseDetail>(
    `/api/cases/${encodeURIComponent(caseId)}/claims/${encodeURIComponent(claimId)}`,
    { method: 'DELETE' },
  );
}

export async function addWitness(
  caseId: string,
  payload: { name: string; role: string; linked_bates: string; subpoena_status: string; notes: string },
): Promise<CaseDetail> {
  return requestJson<CaseDetail>(`/api/cases/${encodeURIComponent(caseId)}/witnesses`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export async function updateWitness(
  caseId: string,
  witnessId: string,
  payload: { subpoena_status?: string; linked_bates?: string },
): Promise<CaseDetail> {
  return requestJson<CaseDetail>(
    `/api/cases/${encodeURIComponent(caseId)}/witnesses/${encodeURIComponent(witnessId)}`,
    {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    },
  );
}

export async function deleteWitness(caseId: string, witnessId: string): Promise<CaseDetail> {
  return requestJson<CaseDetail>(
    `/api/cases/${encodeURIComponent(caseId)}/witnesses/${encodeURIComponent(witnessId)}`,
    { method: 'DELETE' },
  );
}

export async function addServiceProof(
  caseId: string,
  payload: { recipient: string; method: string; tracking_number: string; date_mailed: string; date_served: string; linked_bates: string },
): Promise<CaseDetail> {
  return requestJson<CaseDetail>(`/api/cases/${encodeURIComponent(caseId)}/service-proofs`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export async function updateServiceProof(
  caseId: string,
  proofId: string,
  payload: { date_served?: string },
): Promise<CaseDetail> {
  return requestJson<CaseDetail>(
    `/api/cases/${encodeURIComponent(caseId)}/service-proofs/${encodeURIComponent(proofId)}`,
    {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    },
  );
}

export async function deleteServiceProof(caseId: string, proofId: string): Promise<CaseDetail> {
  return requestJson<CaseDetail>(
    `/api/cases/${encodeURIComponent(caseId)}/service-proofs/${encodeURIComponent(proofId)}`,
    { method: 'DELETE' },
  );
}

export async function addObjectionLog(
  caseId: string,
  payload: { hearing_date: string; motion_or_objection: string; ruling: string; linked_bates: string; notes: string },
): Promise<CaseDetail> {
  return requestJson<CaseDetail>(`/api/cases/${encodeURIComponent(caseId)}/objections`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export async function updateObjectionLog(
  caseId: string,
  logId: string,
  payload: { ruling?: string },
): Promise<CaseDetail> {
  return requestJson<CaseDetail>(
    `/api/cases/${encodeURIComponent(caseId)}/objections/${encodeURIComponent(logId)}`,
    {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    },
  );
}

export async function deleteObjectionLog(caseId: string, logId: string): Promise<CaseDetail> {
  return requestJson<CaseDetail>(
    `/api/cases/${encodeURIComponent(caseId)}/objections/${encodeURIComponent(logId)}`,
    { method: 'DELETE' },
  );
}

export async function addLedgerEntry(
  caseId: string,
  payload: { entry_type: 'expense' | 'payment_credit' | 'demand' | 'offer'; entry_date: string; description: string; amount_dollars: number; linked_bates: string },
): Promise<CaseDetail> {
  return requestJson<CaseDetail>(`/api/cases/${encodeURIComponent(caseId)}/ledger`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export async function deleteLedgerEntry(caseId: string, entryId: string): Promise<CaseDetail> {
  return requestJson<CaseDetail>(
    `/api/cases/${encodeURIComponent(caseId)}/ledger/${encodeURIComponent(entryId)}`,
    { method: 'DELETE' },
  );
}
