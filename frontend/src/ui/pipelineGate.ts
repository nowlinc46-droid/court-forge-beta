/** Phase 4 — Canonical Server-Driven One-Way Gated Pipeline & Free-Roam Unlock.
 *
 * Driven strictly from server CaseDetail fields (pipeline_stage, party_role, caption,
 * evidence_items, draft_filings, filing_receipts) — zero localStorage split-brain.
 *
 * Stages:
 *   1. seat      -> 3D Courtroom (pick Plaintiff or Defendant)
 *   2. intake    -> User Recess Office Desk PC (one-time story + Gate A confirmation)
 *   3. vault     -> User Recess Office Wall Safe (seal hard evidence)
 *   4. library   -> 3D Law Library (research, DRAFT -> Gate B -> FINAL)
 *   5. clerk     -> 3D Clerk's Office (eFile preflight, export FINAL, log receipt -> Gate C)
 *   6. free_roam -> All rooms permanently unlocked for free traversal
 */
import type { CaseDetail } from '../api/client';

export type CanonicalPipelineStage = 'seat' | 'intake' | 'vault' | 'library' | 'clerk' | 'free_roam';
export type PipelineRoomTarget = 'courtroom' | 'recess_office' | 'law_library' | 'clerk_office';

export interface PipelineGateDecision {
  allowed: boolean;
  currentStage: CanonicalPipelineStage;
  requiredRoom: PipelineRoomTarget;
  message: string;
}

export interface PipelineStepMeta {
  id: Exclude<CanonicalPipelineStage, 'free_roam'>;
  shortLabel: string;
  room: PipelineRoomTarget;
  ctaLabel: string;
}

export const PIPELINE_STEPS: PipelineStepMeta[] = [
  { id: 'seat', shortLabel: '1. Seat', room: 'courtroom', ctaLabel: 'Pick Seat in Courtroom' },
  { id: 'intake', shortLabel: '2. Intake', room: 'recess_office', ctaLabel: 'Complete Intake & Gate A' },
  { id: 'vault', shortLabel: '3. Vault', room: 'recess_office', ctaLabel: 'Seal Evidence in Safe' },
  { id: 'library', shortLabel: '4. Library', room: 'law_library', ctaLabel: 'Build FINAL Filing' },
  { id: 'clerk', shortLabel: '5. Clerk', room: 'clerk_office', ctaLabel: 'eFile & Log Receipt' },
];

const STAGE_ORDER: Record<CanonicalPipelineStage, number> = {
  seat: 0,
  intake: 1,
  vault: 2,
  library: 3,
  clerk: 4,
  free_roam: 5,
};

function hasConfirmedParties(c: CaseDetail): boolean {
  const pl = (c.plaintiff_name || '').trim();
  const df = (c.defendant_name || '').trim();
  return Boolean(pl && !pl.includes('[MISSING:') && df && !df.includes('[MISSING:'));
}

export function deriveCanonicalStage(caseData: CaseDetail | null | undefined): CanonicalPipelineStage {
  if (!caseData) return 'seat';
  const raw = String(caseData.pipeline_stage || 'seat').toLowerCase();
  const hasReceipt = (caseData.filing_receipts || []).length > 0;
  if (raw === 'free_roam' || hasReceipt) return 'free_roam';

  const hasFinalDraft = (caseData.draft_filings || []).some(
    (d) => d.status === 'final' || d.status === 'filed',
  );
  if (raw === 'clerk' || hasFinalDraft) return 'clerk';

  const hasEvidenceOrDraft =
    (caseData.evidence_items || []).length > 0 || (caseData.draft_filings || []).length > 0;
  if (raw === 'library' || hasEvidenceOrDraft) return 'library';

  if (raw === 'vault' || hasConfirmedParties(caseData)) return 'vault';
  if (raw === 'intake' || raw === 'confirm' || caseData.intake_completed) return 'intake';
  return 'seat';
}

export function checkRoomGate(
  caseData: CaseDetail | null | undefined,
  targetRoom: PipelineRoomTarget,
): PipelineGateDecision {
  const currentStage = deriveCanonicalStage(caseData);

  // Free-roam unlocks everything once the first full pass (Gate C receipt) completes
  if (currentStage === 'free_roam') {
    return {
      allowed: true,
      currentStage,
      requiredRoom: targetRoom,
      message: '',
    };
  }

  // Courtroom (Stage 1) is always reachable
  if (targetRoom === 'courtroom') {
    return { allowed: true, currentStage, requiredRoom: 'courtroom', message: '' };
  }

  // Stage 1 hard gate: must pick seat before entering other rooms
  if (currentStage === 'seat') {
    return {
      allowed: false,
      currentStage,
      requiredRoom: 'courtroom',
      message: 'Step 1 Gate: Click the PLAINTIFF or DEFENDANT seat in the 3D Courtroom first to set your Texas track.',
    };
  }

  // Recess Office (Stages 2 & 3) is open anytime after Seat
  if (targetRoom === 'recess_office') {
    return { allowed: true, currentStage, requiredRoom: 'recess_office', message: '' };
  }

  // Law Library (Stage 4): requires Gate A (confirmed parties/case) first
  if (targetRoom === 'law_library') {
    if (STAGE_ORDER[currentStage] >= STAGE_ORDER.vault) {
      return { allowed: true, currentStage, requiredRoom: 'law_library', message: '' };
    }
    return {
      allowed: false,
      currentStage,
      requiredRoom: 'recess_office',
      message: 'Gate A Required: Complete your Desk PC Intake & confirm your parties/court first before drafting in the Law Library.',
    };
  }

  // Clerk's Office (Stage 5): requires Gate A confirmed (and encourages Law Library FINAL filing)
  if (targetRoom === 'clerk_office') {
    if (STAGE_ORDER[currentStage] >= STAGE_ORDER.vault) {
      return { allowed: true, currentStage, requiredRoom: 'clerk_office', message: '' };
    }
    return {
      allowed: false,
      currentStage,
      requiredRoom: 'recess_office',
      message: 'Gate A Required: Confirm your case in the User Recess Office Desk PC before heading to the Clerk’s Office.',
    };
  }

  return { allowed: true, currentStage, requiredRoom: targetRoom, message: '' };
}

export function renderPipelinePillHtml(caseData: CaseDetail | null | undefined): string {
  if (!caseData) return '';
  const stage = deriveCanonicalStage(caseData);
  const rank = STAGE_ORDER[stage];

  if (stage === 'free_roam') {
    return `<div style="display:flex;align-items:center;gap:8px;padding:6px 12px;border-radius:999px;background:rgba(12,24,20,.92);border:1px solid rgba(74,222,128,.45);box-shadow:0 6px 20px rgba(0,0,0,.45);font-size:11px;color:#86efac;font-weight:700">
      <span>✓ Free-Roam Unlocked</span>
      <span style="color:var(--muted);font-weight:500">All courthouse rooms open</span>
    </div>`;
  }

  const currentStep = PIPELINE_STEPS[Math.min(rank, PIPELINE_STEPS.length - 1)];
  const dots = PIPELINE_STEPS.map((st, idx) => {
    const done = idx < rank;
    const active = idx === rank;
    const color = done ? '#86efac' : active ? '#f6dfb0' : 'rgba(148,163,184,.55)';
    const weight = active ? '800' : '600';
    return `<span style="color:${color};font-weight:${weight};font-size:10.5px;white-space:nowrap">${done ? '✓ ' : ''}${st.shortLabel}</span>`;
  }).join(`<span style="color:rgba(148,163,184,.35);font-size:10px">→</span>`);

  return `<div style="display:flex;align-items:center;gap:8px;padding:6px 11px;border-radius:999px;background:rgba(13,19,29,.92);border:1px solid rgba(212,168,79,.45);box-shadow:0 8px 24px rgba(0,0,0,.5);flex-wrap:wrap">
    <div style="display:flex;align-items:center;gap:5px">${dots}</div>
    <button type="button" class="btn-brass" data-pipeline-next-room="${currentStep.room}" style="padding:3px 10px;font-size:10.5px;font-weight:800;border-radius:999px">
      ${currentStep.ctaLabel} →
    </button>
  </div>`;
}
