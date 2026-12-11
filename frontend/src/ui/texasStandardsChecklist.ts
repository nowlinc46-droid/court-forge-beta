/** Texas Procedural Standards, Interview Verification List & 3-Rule Vault Admittance Gate.
 * Strictly Non-UPL (Tex. Gov't Code § 81.101(c)):
 *  - Rule 1 (Direct to Wall Safe -> SHA-256 + Binder Cross-Ref EX-XXXX):
 *      Hard evidence, pre-filed motions/court records, and opposing-party served documents.
 *  - Rule 2 (Gated Vault Admittance):
 *      Motions/filings built inside CourtForge must be verified Complete, TRCP 21c redacted,
 *      and eFile-Ready before Vault admittance.
 *  - Rule 3 (Never Enters Wall Safe):
 *      Raw items gathered from the Desk PC Intake Interview live on this Wall Calendar
 *      Verification & Filing Prep List until the user verifies and prepares them.
 */
import type { CaseDetail, EvidenceItem, LanguageCode } from '../api/client';

export type StandardsRoomTarget = 'recess_office' | 'law_library' | 'clerk_office' | 'courtroom';

export interface InterviewPrepItem {
  id: string;
  kind: 'fact' | 'date' | 'amount' | 'party' | 'filing_prep';
  label: string;
  detail: string;
  roomTarget: StandardsRoomTarget;
  roomAction: string;
  verified: boolean;
}

export interface BuiltMotionGateResult {
  admitted: boolean;
  completeOk: boolean;
  privacyOk: boolean;
  efileReadyOk: boolean;
  missingReasons: string[];
}

export interface TexasStandardCheckResult {
  id: string;
  section: 'baseline' | 'role_option';
  title: string;
  ruleCitation: string;
  plainSummary: string;
  roomTarget: StandardsRoomTarget;
  roomBadge: string;
  roomPurpose: string;
  optional: boolean;
  status: 'sealed' | 'draft_blocked' | 'open' | 'na';
  proofBadge: string;
  matchedBates?: string;
  matchedEvidenceId?: string;
  matchedShaShort?: string;
}

export interface SuggestedStartCue {
  roomTarget: StandardsRoomTarget;
  roomName: string;
  headline: string;
  reason: string;
  shortMonitorLine: string;
}

const NA_STORAGE_PREFIX = 'cf_tx_std_na_v1:';
const PREP_STORAGE_PREFIX = 'cf_tx_interview_prep_v1:';

function getStorage(): Storage | null {
  try {
    return typeof window !== 'undefined' && window.localStorage ? window.localStorage : null;
  } catch {
    return null;
  }
}

export function loadInterviewPrepItems(caseId: string): InterviewPrepItem[] {
  const store = getStorage();
  if (!store || !caseId) return [];
  try {
    const raw = store.getItem(`${PREP_STORAGE_PREFIX}${caseId}`);
    if (!raw) return [];
    const arr = JSON.parse(raw);
    return Array.isArray(arr) ? arr : [];
  } catch {
    return [];
  }
}

export function saveInterviewPrepItems(caseId: string, items: InterviewPrepItem[]): void {
  const store = getStorage();
  if (!store || !caseId) return;
  try {
    store.setItem(`${PREP_STORAGE_PREFIX}${caseId}`, JSON.stringify(items));
  } catch {
    // ignore storage quota errors
  }
}

export function toggleInterviewPrepVerified(caseId: string, itemId: string): boolean {
  const list = loadInterviewPrepItems(caseId);
  let nextVal = false;
  const updated = list.map((it) => {
    if (it.id === itemId) {
      nextVal = !it.verified;
      return { ...it, verified: nextVal };
    }
    return it;
  });
  saveInterviewPrepItems(caseId, updated);
  return nextVal;
}

export function loadSkippedStandardIds(caseId: string): Set<string> {
  const store = getStorage();
  if (!store || !caseId) return new Set();
  try {
    const raw = store.getItem(`${NA_STORAGE_PREFIX}${caseId}`);
    if (!raw) return new Set();
    const arr = JSON.parse(raw);
    return Array.isArray(arr) ? new Set(arr.map(String)) : new Set();
  } catch {
    return new Set();
  }
}

export function toggleStandardNotApplicable(caseId: string, itemId: string): boolean {
  const store = getStorage();
  if (!store || !caseId) return false;
  const set = loadSkippedStandardIds(caseId);
  let nextVal = false;
  if (set.has(itemId)) {
    set.delete(itemId);
    nextVal = false;
  } else {
    set.add(itemId);
    nextVal = true;
  }
  try {
    store.setItem(`${NA_STORAGE_PREFIX}${caseId}`, JSON.stringify(Array.from(set)));
  } catch {
    // ignore storage quota errors
  }
  return nextVal;
}

function esc(s: string): string {
  return String(s || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

/** Checks whether an exhibit is a built/unfinished motion draft (blocked from Vault admittance until Complete & eFile-Ready). */
export function isBuiltDraftMotion(item: EvidenceItem): boolean {
  const hay = `${item.filename || ''} ${item.summary || ''} ${item.binder_tab || ''}`;
  const isPleadingOrMotion = /\b(motion|petition|answer|general\s*denial|continuance|summary\s*judgment|dismiss|compel|inability|trcp\s*145)\b/i.test(
    hay,
  );
  if (!isPleadingOrMotion) return false;
  // Pre-filed motions, certified copies, court clerk copies, or opposing-party served docs ALWAYS enter Vault directly!
  if (item.source_origin === 'opposing_side' || item.source_origin === 'court_clerk') return false;
  if (item.doc_status === 'executed' || item.doc_status === 'certified_copy') return false;
  if (/\b(pre[\s-]*filed|file[\s-]*stamp|filed|served|order|citation|opposing)\b/i.test(hay)) return false;
  return item.doc_status === 'draft' || /\b(draft|wip|working|unsigned|unfinished)\b/i.test(hay);
}

/** 3-Check Gate for built motions before Vault admittance (Complete + TRCP 21c Redacted + eFile-Ready). */
export function evaluateBuiltMotionVaultGate(caseData: CaseDetail, item: EvidenceItem): BuiltMotionGateResult {
  const completeOk =
    Boolean(caseData.court_name && !caseData.court_name.includes('[MISSING')) &&
    Boolean(caseData.plaintiff_name && !caseData.plaintiff_name.includes('[MISSING')) &&
    Boolean(caseData.defendant_name && !caseData.defendant_name.includes('[MISSING')) &&
    item.doc_status !== 'draft';
  const privacyOk = (item.pii_flag_count || 0) === 0;
  const efileReadyOk =
    (caseData.service_proofs?.length ?? 0) > 0 ||
    (caseData.filing_receipts?.length ?? 0) > 0 ||
    item.doc_status === 'executed' ||
    item.doc_status === 'certified_copy';

  const missingReasons: string[] = [];
  if (!completeOk) missingReasons.push('Complete caption/signature & finalize draft');
  if (!privacyOk) missingReasons.push('Clear TRCP 21c sensitive-data flags');
  if (!efileReadyOk) missingReasons.push('Verify eFileTexas & TRCP 21a service readiness');

  return {
    admitted: completeOk && privacyOk && efileReadyOk,
    completeOk,
    privacyOk,
    efileReadyOk,
    missingReasons,
  };
}

function matchExhibits(items: EvidenceItem[], pattern: RegExp): { admitted: EvidenceItem | null; draftBlocked: EvidenceItem | null } {
  let draftBlocked: EvidenceItem | null = null;
  for (const item of items) {
    const hay = `${item.filename || ''} ${item.binder_tab || ''} ${item.summary || ''} ${item.trial_exhibit_label || ''}`;
    if (!pattern.test(hay)) continue;
    if (isBuiltDraftMotion(item)) {
      if (!draftBlocked) draftBlocked = item;
      continue;
    }
    return { admitted: item, draftBlocked: null };
  }
  return { admitted: null, draftBlocked };
}

function formatVaultSealBadge(item: EvidenceItem): string {
  return `✓ Vault Sealed · Ref ${item.bates_number}`;
}

/** Deterministic, strictly Non-UPL procedural cue for the Desk PC monitor & post-intake card. */
export function computeSuggestedStartRoom(caseData: CaseDetail | null): SuggestedStartCue {
  if (!caseData) {
    return {
      roomTarget: 'recess_office',
      roomName: 'User Recess Office',
      headline: 'Seal Your First Hard Evidence or Served Papers',
      reason: 'Drop hard evidence, pre-filed motions, or opposing-party served papers onto your Desk PC so they seal in the Wall Safe with a Binder Cross-Ref (EX-XXXX).',
      shortMonitorLine: 'NEXT: SEAL HARD EVIDENCE ON PC',
    };
  }

  const isDefendant = caseData.party_role === 'defendant';
  const vaultItems = (caseData.evidence_items || []).filter((e) => !isBuiltDraftMotion(e));
  const sealedCount = vaultItems.length;

  if (isDefendant && !caseData.answer_filed) {
    return {
      roomTarget: 'law_library',
      roomName: 'Law Library',
      headline: 'Review Texas Answer Standards & Deadlines First',
      reason: 'Defendants face strict Texas Answer cutoffs to avoid default judgment. Review TRCP 92 guides & forms in the Law Library, then verify TRCP 21c/21a eFile readiness at the Clerk Window before admitting a built Answer to the Safe.',
      shortMonitorLine: 'START: LAW LIBRARY (ANSWER & RULES)',
    };
  }

  if (sealedCount === 0) {
    return {
      roomTarget: 'recess_office',
      roomName: 'User Recess Office',
      headline: 'Drop Hard Evidence & Served Papers on the Desk PC',
      reason: 'Hard evidence, pre-filed motions, and opposing-party served docs enter your Wall Safe directly with a Binder Cross-Ref (EX-XXXX) and check off your Calendar list.',
      shortMonitorLine: 'START: DROP HARD EVIDENCE ON PC',
    };
  }

  if (!caseData.answer_filed && !isDefendant) {
    return {
      roomTarget: 'law_library',
      roomName: 'Law Library',
      headline: 'Prepare & Verify Your Texas Petition / Motion',
      reason: 'Your Wall Safe holds sealed hard evidence. Draft & compare Texas Petition/Motion templates in the Law Library, then verify Complete & eFile-Ready at the Clerk Window before Vault admittance.',
      shortMonitorLine: 'START: LAW LIBRARY (DRAFT & VERIFY)',
    };
  }

  const piiFlagged = (caseData.evidence_items || []).some((e) => (e.pii_flag_count || 0) > 0);
  if (piiFlagged || (caseData.filing_receipts?.length ?? 0) === 0) {
    return {
      roomTarget: 'clerk_office',
      roomName: "Clerk's Office",
      headline: 'Verify TRCP 21c Redaction & eFileTexas Readiness',
      reason: 'Verify sensitive-data redaction, confirm Certificate of Service (TRCP 21a) for built motions before Vault admittance, and seal your official file-stamped receipt.',
      shortMonitorLine: "START: CLERK'S OFFICE (EFILE GATE)",
    };
  }

  return {
    roomTarget: 'courtroom',
    roomName: 'Courtroom',
    headline: 'Organize Witnesses, Proof Checklist & Bench Cards',
    reason: 'Your sealed evidence and filings are underway. Visit the Courtroom to organize witnesses at the Witness Stand and review your Counsel Table proof checklist.',
    shortMonitorLine: 'NEXT: COURTROOM (HEARING PREP)',
  };
}

/** Evaluates all Texas standards & role-filtered open options directly against Vault-admitted items. */
export function evaluateTexasStandardsChecklist(caseData: CaseDetail): TexasStandardCheckResult[] {
  const isDefendant = caseData.party_role === 'defendant';
  const items = caseData.evidence_items || [];
  const naSet = loadSkippedStandardIds(caseData.id);
  const trackShort = caseData.proceeding_profile?.short || 'TX Civil';

  const makeItem = (
    cfg: Omit<TexasStandardCheckResult, 'status' | 'proofBadge' | 'matchedBates' | 'matchedEvidenceId' | 'matchedShaShort'>,
    sealedMatch: {
      done: boolean;
      proofBadge: string;
      matchedBates?: string;
      matchedEvidenceId?: string;
      matchedShaShort?: string;
      draftBlockedItem?: EvidenceItem | null;
    },
  ): TexasStandardCheckResult => {
    if (sealedMatch.done) {
      return {
        ...cfg,
        status: 'sealed',
        proofBadge: sealedMatch.proofBadge,
        matchedBates: sealedMatch.matchedBates,
        matchedEvidenceId: sealedMatch.matchedEvidenceId,
        matchedShaShort: sealedMatch.matchedShaShort,
      };
    }
    if (sealedMatch.draftBlockedItem) {
      const gate = evaluateBuiltMotionVaultGate(caseData, sealedMatch.draftBlockedItem);
      return {
        ...cfg,
        status: 'draft_blocked',
        proofBadge: `🔒 Draft Blocked from Safe · ${gate.missingReasons[0] || 'Verify Complete & eFile-Ready'}`,
        matchedBates: sealedMatch.draftBlockedItem.bates_number,
        matchedEvidenceId: sealedMatch.draftBlockedItem.id,
      };
    }
    if (cfg.optional && naSet.has(cfg.id)) {
      return {
        ...cfg,
        status: 'na',
        proofBadge: 'Marked N/A by you',
      };
    }
    return {
      ...cfg,
      status: 'open',
      proofBadge: cfg.optional ? 'Open Standard Option · User Chooses' : 'Pending · Vault Admittance Required',
    };
  };

  // Match Vault-admitted exhibits vs. built drafts blocked by the eFile-Ready gate
  const mCitation = matchExhibits(items, /\b(citation|summons|petition|complaint|eviction|notice\s*to\s*vacate|lawsuit)\b/i);
  const mAnswer = matchExhibits(items, /\b(answer|general\s*denial|special\s*appearance|plea\s*to\s*jurisdiction)\b/i);
  const mPetition = matchExhibits(items, /\b(original\s*petition|petition|statement\s*of\s*claim|small\s*claims\s*petition|complaint)\b/i);
  const mService = matchExhibits(items, /\b(service|return\s*of\s*citation|certificate\s*of\s*service|certified\s*mail|green\s*card|constable|process\s*server)\b/i);
  const mFeeWaiver = matchExhibits(items, /\b(inability|trcp\s*145|fee\s*waiver|pauper|indigen|filing\s*fee\s*receipt)\b/i);
  const mDisclosure = matchExhibits(items, /\b(disclosure|trcp\s*194|interrogator|production|admission|discovery)\b/i);
  const mMotion = matchExhibits(items, /\b(motion|continuance|summary\s*judgment|dismiss|compel|mediate|mediation)\b/i);
  const mReceipt = matchExhibits(items, /\b(efile|envelope|file[\s-]*stamp|clerk[\s-]*receipt|confirmation)\b/i);

  const hardEvidenceItems = items.filter((e) => !isBuiltDraftMotion(e));
  const exProof =
    hardEvidenceItems.find(
      (e) =>
        e.source_origin === 'my_proof' ||
        /\b(contract|lease|receipt|invoice|email|text|sms|photo|screenshot|bank|statement|video|audio|letter)\b/i.test(
          `${e.filename} ${e.summary} ${e.binder_tab}`,
        ),
    ) ||
    hardEvidenceItems[0] ||
    null;

  const hasCaptionAndCourt = Boolean(
    caseData.court_name &&
      !caseData.court_name.includes('[MISSING') &&
      (caseData.pre_suit || (caseData.case_number && !caseData.case_number.includes('[MISSING'))),
  );
  const hasAnyDeadlineAnchor = Boolean(
    caseData.truth?.served_date_iso ||
      (caseData.deadlines && caseData.deadlines.length > 0) ||
      (caseData.timeline_events && caseData.timeline_events.length > 0),
  );
  const totalPiiFlags = items.reduce((acc, e) => acc + (e.pii_flag_count || 0), 0);
  const clerkReceiptCount = caseData.filing_receipts?.length ?? 0;
  const serviceProofCount = caseData.service_proofs?.length ?? 0;
  const discoveryReceivedCount = (caseData.discovery_items || []).filter((d) => d.status === 'received').length;

  const list: TexasStandardCheckResult[] = [
    // === SECTION 1: UNIVERSAL TEXAS BASELINE STANDARDS ===
    makeItem(
      {
        id: 'tx_confirm_court_dates',
        section: 'baseline',
        title: `Confirm Texas Court, Cause # & Key Dates (${trackShort})`,
        ruleCitation: 'TX · TRCP 4 / TRCP 99',
        plainSummary: 'Verify your court name, cause number, and served/filing dates; opposing-party served citations enter the Wall Safe directly with a Binder Cross-Ref.',
        roomTarget: 'recess_office',
        roomBadge: '🖥️ User Recess Office',
        roomPurpose: 'Drop Served Court Papers on PC',
        optional: false,
      },
      hasCaptionAndCourt && hasAnyDeadlineAnchor
        ? {
            done: true,
            proofBadge: mCitation.admitted ? formatVaultSealBadge(mCitation.admitted) : '✓ Caption & Dates Confirmed',
            matchedBates: mCitation.admitted?.bates_number,
            matchedEvidenceId: mCitation.admitted?.id,
            matchedShaShort: mCitation.admitted?.sha256_server?.slice(0, 8).toUpperCase(),
          }
        : { done: false, proofBadge: '' },
    ),
    makeItem(
      {
        id: 'tx_seal_core_evidence',
        section: 'baseline',
        title: 'Seal Hard Evidence Items in Wall Safe (Binder Ref EX-XXXX)',
        ruleCitation: 'TRE 401 / TRE 901',
        plainSummary: 'Drop hard evidence (contracts, texts, photos, receipts, audio/video) on your Desk PC. Each file is sealed in your Safe with a Binder Cross-Ref (EX-XXXX) to locate the original.',
        roomTarget: 'recess_office',
        roomBadge: '🖥️ User Recess Office',
        roomPurpose: 'Drop Hard Evidence on PC',
        optional: false,
      },
      exProof
        ? {
            done: true,
            proofBadge: `✓ ${hardEvidenceItems.length} Vault-Sealed · Ref ${exProof.bates_number}`,
            matchedBates: exProof.bates_number,
            matchedEvidenceId: exProof.id,
            matchedShaShort: exProof.sha256_server?.slice(0, 8).toUpperCase(),
          }
        : { done: false, proofBadge: '' },
    ),
    makeItem(
      {
        id: 'tx_privacy_redaction',
        section: 'baseline',
        title: 'Sensitive Data Privacy Check & eFile-Ready Gate',
        ruleCitation: 'TRCP 21c',
        plainSummary: 'Required before filing and before any built motion can enter the Wall Safe: confirm 0 unredacted SSNs, DOBs, bank numbers, or minor names.',
        roomTarget: 'clerk_office',
        roomBadge: "🪟 Clerk's Office",
        roomPurpose: 'TRCP 21c Redaction & eFile Gate',
        optional: false,
      },
      hardEvidenceItems.length > 0 && totalPiiFlags === 0
        ? {
            done: true,
            proofBadge: '✓ 0 Sensitive Data Flags Verified',
          }
        : { done: false, proofBadge: '' },
    ),
    makeItem(
      {
        id: 'tx_service_proof',
        section: 'baseline',
        title: 'Serve Opposing Party & Seal Proof of Service',
        ruleCitation: 'TRCP 21a / TRCP 106',
        plainSummary: 'Serve copies to the opposing party and drop the signed Certificate of Service or officer return onto your Desk PC for direct Vault sealing.',
        roomTarget: 'clerk_office',
        roomBadge: "🪟 Clerk's Office",
        roomPurpose: 'Service Guide & Proof Log',
        optional: false,
      },
      mService.admitted || serviceProofCount > 0
        ? {
            done: true,
            proofBadge: mService.admitted
              ? formatVaultSealBadge(mService.admitted)
              : `✓ ${serviceProofCount} Service Proof Logged`,
            matchedBates: mService.admitted?.bates_number,
            matchedEvidenceId: mService.admitted?.id,
            matchedShaShort: mService.admitted?.sha256_server?.slice(0, 8).toUpperCase(),
          }
        : { done: false, proofBadge: '' },
    ),
    makeItem(
      {
        id: 'tx_clerk_receipt',
        section: 'baseline',
        title: 'Seal Official eFileTexas File-Stamped Receipt',
        ruleCitation: 'TRCP 21(f)',
        plainSummary: 'After submitting through eFileTexas.gov or the court clerk, seal your file-stamped copy and envelope receipt in the Wall Safe.',
        roomTarget: 'clerk_office',
        roomBadge: "🪟 Clerk's Office",
        roomPurpose: 'eFile & Receipt Verification',
        optional: false,
      },
      mReceipt.admitted || clerkReceiptCount > 0
        ? {
            done: true,
            proofBadge: mReceipt.admitted
              ? formatVaultSealBadge(mReceipt.admitted)
              : `✓ ${clerkReceiptCount} Clerk Receipt Logged`,
            matchedBates: mReceipt.admitted?.bates_number,
            matchedEvidenceId: mReceipt.admitted?.id,
            matchedShaShort: mReceipt.admitted?.sha256_server?.slice(0, 8).toUpperCase(),
          }
        : { done: false, proofBadge: '' },
    ),

    // === SECTION 2: ROLE-SPECIFIC OPEN TEXAS PROCEDURAL OPTIONS (USER CHOOSES) ===
    ...(isDefendant
      ? [
          makeItem(
            {
              id: 'tx_def_answer',
              section: 'role_option',
              title: 'Original Answer / General Denial Option',
              ruleCitation: 'TRCP 92 / TRCP 99',
              plainSummary: 'Pre-filed Answers enter the Safe directly. Answers built in the Law Library must be verified Complete & eFile-Ready before Vault admittance.',
              roomTarget: 'law_library',
              roomBadge: '📚 Law Library',
              roomPurpose: 'Research Rules & Draft Answer',
              optional: false,
            },
            mAnswer.admitted || caseData.answer_filed
              ? {
                  done: true,
                  proofBadge: mAnswer.admitted ? formatVaultSealBadge(mAnswer.admitted) : '✓ Answer Verified Filed',
                  matchedBates: mAnswer.admitted?.bates_number,
                  matchedEvidenceId: mAnswer.admitted?.id,
                  matchedShaShort: mAnswer.admitted?.sha256_server?.slice(0, 8).toUpperCase(),
                }
              : { done: false, proofBadge: '', draftBlockedItem: mAnswer.draftBlocked },
          ),
        ]
      : [
          makeItem(
            {
              id: 'tx_plf_petition',
              section: 'role_option',
              title: 'Original Petition / Statement of Claim Option',
              ruleCitation: 'TRCP 47 / TRCP 502.2',
              plainSummary: 'Pre-filed Petitions enter the Safe directly. Petitions built in the Law Library must pass Complete & eFile-Ready verification before Vault admittance.',
              roomTarget: 'law_library',
              roomBadge: '📚 Law Library',
              roomPurpose: 'Draft & Compare Petition Forms',
              optional: false,
            },
            mPetition.admitted || caseData.answer_filed
              ? {
                  done: true,
                  proofBadge: mPetition.admitted ? formatVaultSealBadge(mPetition.admitted) : '✓ Petition Verified Filed',
                  matchedBates: mPetition.admitted?.bates_number,
                  matchedEvidenceId: mPetition.admitted?.id,
                  matchedShaShort: mPetition.admitted?.sha256_server?.slice(0, 8).toUpperCase(),
                }
              : { done: false, proofBadge: '', draftBlockedItem: mPetition.draftBlocked },
          ),
        ]),
    makeItem(
      {
        id: 'tx_opt_fee_waiver',
        section: 'role_option',
        title: 'Fee Waiver — Statement of Inability to Afford Court Costs',
        ruleCitation: 'TRCP 145',
        plainSummary: 'Optional Texas Supreme Court form to request a fee waiver. Must be Complete & eFile-Ready before Vault admittance (or mark N/A if paying fees).',
        roomTarget: 'law_library',
        roomBadge: '📚 Law Library',
        roomPurpose: 'Draft & Compare TRCP 145 Form',
        optional: true,
      },
      mFeeWaiver.admitted || caseData.fee_waiver_filed
        ? {
            done: true,
            proofBadge: mFeeWaiver.admitted ? formatVaultSealBadge(mFeeWaiver.admitted) : '✓ Fee Waiver Logged',
            matchedBates: mFeeWaiver.admitted?.bates_number,
            matchedEvidenceId: mFeeWaiver.admitted?.id,
            matchedShaShort: mFeeWaiver.admitted?.sha256_server?.slice(0, 8).toUpperCase(),
          }
        : { done: false, proofBadge: '', draftBlockedItem: mFeeWaiver.draftBlocked },
    ),
    makeItem(
      {
        id: 'tx_opt_disclosures',
        section: 'role_option',
        title: 'Initial Disclosures & Discovery Exchange',
        ruleCitation: 'TRCP 194 / TRCP 500.9',
        plainSummary: 'Opposing-party served discovery enters the Safe directly; review Texas disclosure rules in the Law Library before preparing responses.',
        roomTarget: 'law_library',
        roomBadge: '📚 Law Library',
        roomPurpose: 'Research Discovery Rules',
        optional: true,
      },
      mDisclosure.admitted || discoveryReceivedCount > 0
        ? {
            done: true,
            proofBadge: mDisclosure.admitted
              ? formatVaultSealBadge(mDisclosure.admitted)
              : `✓ ${discoveryReceivedCount} Discovery Item(s) Received`,
            matchedBates: mDisclosure.admitted?.bates_number,
            matchedEvidenceId: mDisclosure.admitted?.id,
            matchedShaShort: mDisclosure.admitted?.sha256_server?.slice(0, 8).toUpperCase(),
          }
        : { done: false, proofBadge: '' },
    ),
    makeItem(
      {
        id: 'tx_opt_motions',
        section: 'role_option',
        title: 'Motions — Pre-Filed (Direct to Safe) vs. Built Drafts (eFile-Ready Gate)',
        ruleCitation: 'TRCP 21 / TRCP 251',
        plainSummary: 'Any pre-filed or opposing-served motion seals straight into the Wall Safe. Motions built here must be verified Complete & eFile-Ready before Vault admittance.',
        roomTarget: 'law_library',
        roomBadge: '📚 Law Library',
        roomPurpose: 'Draft & Compare Motion Forms',
        optional: true,
      },
      mMotion.admitted
        ? {
            done: true,
            proofBadge: formatVaultSealBadge(mMotion.admitted),
            matchedBates: mMotion.admitted.bates_number,
            matchedEvidenceId: mMotion.admitted.id,
            matchedShaShort: mMotion.admitted.sha256_server?.slice(0, 8).toUpperCase(),
          }
        : { done: false, proofBadge: '', draftBlockedItem: mMotion.draftBlocked },
    ),
    makeItem(
      {
        id: 'tx_opt_hearing_prep',
        section: 'role_option',
        title: 'Witness Directory, Claim-to-Proof Checklist & Bench Cards',
        ruleCitation: 'TRE 602 / TRE 901',
        plainSummary: 'Prepare your witness list at the Witness Stand and map Binder Cross-Refs (EX-XXXX) to your Counsel Table proof checklist before hearing day.',
        roomTarget: 'courtroom',
        roomBadge: '⚖️ Courtroom',
        roomPurpose: 'Hearing, Witness & Table Prep',
        optional: true,
      },
      (caseData.witnesses?.length ?? 0) > 0 && (caseData.claim_elements?.length ?? 0) > 0
        ? {
            done: true,
            proofBadge: `✓ ${caseData.witnesses.length} Witness · ${caseData.claim_elements.length} Proof Items`,
          }
        : { done: false, proofBadge: '' },
    ),
  ];

  return list;
}

export function renderTexasStandardsChecklistHtml(caseData: CaseDetail, lang: LanguageCode): string {
  const es = lang === 'es';
  const rows = evaluateTexasStandardsChecklist(caseData);
  const prepItems = loadInterviewPrepItems(caseData.id);
  const sealedCount = rows.filter((r) => r.status === 'sealed').length;
  const activeTotal = rows.filter((r) => r.status !== 'na').length;
  const pct = activeTotal > 0 ? Math.round((sealedCount / activeTotal) * 100) : 0;
  const roleLabel =
    caseData.party_role === 'defendant'
      ? es
        ? 'DEMANDADO'
        : 'DEFENDANT'
      : es
        ? 'DEMANDANTE'
        : 'PLAINTIFF';

  const baselineRows = rows.filter((r) => r.section === 'baseline');
  const optionRows = rows.filter((r) => r.section === 'role_option');

  const renderPrepSection = () => {
    if (!prepItems.length) return '';
    const donePrep = prepItems.filter((p) => p.verified).length;
    const isDefendant = caseData.party_role === 'defendant';
    const rawOppName = isDefendant ? caseData.plaintiff_name : caseData.defendant_name;
    const liveOppName = rawOppName && !rawOppName.includes('[MISSING:') ? rawOppName.trim() : '';
    const noticeMatchRe = /(dtpa|60[\s-]*day|demand|notice|certified|green[\s-]*card|pre[\s-]*suit|return\s*receipt)/i;
    const sealedNoticeEv = (caseData.evidence_items || []).find(
      (ev) => !isBuiltDraftMotion(ev) && noticeMatchRe.test(`${ev.filename} ${ev.summary} ${ev.binder_tab}`),
    );

    return `
      <div class="txstd-section-head">
        0. From Your Intake Interview — Verify &amp; Prepare for Filing (Not in Wall Safe · ${donePrep}/${prepItems.length} Verified)
      </div>
      <div class="txstd-list">
        ${prepItems
          .map((p) => {
            const claimMatch = /^Verify Claim Element:\s*(.+)$/i.exec(p.label);
            const claimSubject = claimMatch ? claimMatch[1].trim() : '';
            const isStatNotice =
              !claimMatch &&
              /statutory notice|pre[\s-]*suit notice|notice clock|60[\s-]*day|demand letter/i.test(p.label);
            const isOpposingRow = /opposing party/i.test(p.label);
            const rowIcon = isStatNotice && sealedNoticeEv ? '✅' : p.verified ? '☑️' : '📝';
            const rowSealedCls = p.verified || (isStatNotice && sealedNoticeEv) ? 'txstd-sealed' : '';

            return `
          <div class="txstd-row ${rowSealedCls}">
            <div class="txstd-main">
              <div class="txstd-title-line">
                <span class="txstd-check" aria-hidden="true">${rowIcon}</span>
                <strong class="txstd-title">${esc(p.label)}</strong>
                <span class="txstd-rule">${
                  isStatNotice && sealedNoticeEv ? `NOTICE SEALED · ${esc(sealedNoticeEv.bates_number)}` : 'INTERVIEW PREP · NOT IN SAFE'
                }</span>
              </div>
              <div class="txstd-desc">${
                isOpposingRow && liveOppName
                  ? `Current saved opposing party: <strong>${esc(liveOppName)}</strong> — verify exact registered legal spelling against Texas Comptroller / contract before filing.`
                  : esc(p.detail)
              }</div>
              <div class="txstd-meta">
                <button type="button" class="btn-ghost txstd-na-btn" data-prep-toggle-id="${esc(p.id)}">
                  ${p.verified ? '✓ Verified by You (Undo)' : '✓ Mark Verified'}
                </button>
                <button type="button" class="txstd-room-pill" data-std-jump-room="${p.roomTarget}">
                  ${esc(p.roomAction)} →
                </button>
                ${
                  claimSubject
                    ? `<button type="button" class="btn-brass txstd-na-btn" data-open-subject-edu="${esc(claimSubject)}" title="Plain-language Texas elements &amp; proof overview (Non-UPL)">📖 Learn: ${esc(claimSubject.slice(0, 24))}</button>`
                    : ''
                }
                ${
                  isStatNotice
                    ? sealedNoticeEv
                      ? `<button type="button" class="btn-ghost txstd-na-btn" data-std-open-ev="${esc(sealedNoticeEv.id)}" title="Open sealed notice proof in Safe">🔍 Locate Notice (${esc(sealedNoticeEv.bates_number)})</button>`
                      : `<button type="button" class="btn-brass txstd-na-btn" data-std-submit-doc="notice" title="Submit &amp; seal your written notice letter or certified mail receipt directly into the Safe">📄 Submit / Drop Notice Doc</button>`
                    : ''
                }
                ${
                  isOpposingRow
                    ? `<button type="button" class="btn-brass txstd-na-btn" data-std-edit-opposing="1" title="Permanent option to update exact legal name of opposing party across all rooms">✎ Edit Opposing Party</button>`
                    : ''
                }
              </div>
              ${
                isOpposingRow
                  ? `<div id="txstd-opposing-editor" style="display:none;margin-top:8px;padding:8px 10px;border-radius:7px;background:rgba(13,21,34,0.88);border:1px solid rgba(212,168,79,0.42)">
                      <div style="font-size:11px;color:var(--muted);margin-bottom:5px">Update the exact legal name (or co-defendants) — syncs immediately across your Caption, Courtroom, Drafts &amp; Binder:</div>
                      <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center">
                        <input type="text" class="field" id="txstd-opposing-input" style="margin:0;flex:1;min-width:210px;font-size:12px" value="${esc(liveOppName)}" placeholder="Exact legal name (e.g., Acme Services LLC)" />
                        <button type="button" class="btn-ghost" id="txstd-opposing-mic" style="padding:5px 9px;font-size:11px">🎙️ Speak</button>
                        <button type="button" class="btn-brass" id="txstd-opposing-save" style="padding:5px 11px;font-size:11.5px">✓ Save Name</button>
                      </div>
                    </div>`
                  : ''
              }
            </div>
          </div>`;
          })
          .join('')}
      </div>`;
  };

  const renderRow = (r: TexasStandardCheckResult) => {
    const icon = r.status === 'sealed' ? '✅' : r.status === 'draft_blocked' ? '🔒' : r.status === 'na' ? '➖' : '⬜';
    const rowCls =
      r.status === 'sealed'
        ? 'txstd-row txstd-sealed'
        : r.status === 'draft_blocked'
          ? 'txstd-row txstd-blocked'
          : r.status === 'na'
            ? 'txstd-row txstd-na'
            : 'txstd-row';
    const badgeCls =
      r.status === 'sealed'
        ? 'txstd-proof txstd-proof-ok'
        : r.status === 'draft_blocked'
          ? 'txstd-proof txstd-proof-warn'
          : r.status === 'na'
            ? 'txstd-proof txstd-proof-na'
            : 'txstd-proof';

    return `
      <div class="${rowCls}">
        <div class="txstd-main">
          <div class="txstd-title-line">
            <span class="txstd-check" aria-hidden="true">${icon}</span>
            <strong class="txstd-title">${esc(r.title)}</strong>
            <span class="txstd-rule">${esc(r.ruleCitation)}</span>
          </div>
          <div class="txstd-desc">${esc(r.plainSummary)}</div>
          <div class="txstd-meta">
            <span class="${badgeCls}">${esc(r.proofBadge)}</span>
            ${
              r.status === 'sealed' && r.matchedEvidenceId && r.matchedBates
                ? `<button type="button" class="btn-ghost txstd-na-btn" data-std-open-ev="${esc(r.matchedEvidenceId)}" title="Open original in Binder via Cross-Ref ${esc(r.matchedBates)}">🔍 Locate Original (${esc(r.matchedBates)})</button>`
                : ''
            }
            <button type="button" class="txstd-room-pill" data-std-jump-room="${r.status === 'draft_blocked' ? 'clerk_office' : r.roomTarget}" title="Walk straight into ${esc(r.roomBadge)}">
              ${r.status === 'draft_blocked' ? "🪟 Clerk's Office · Verify Complete & eFile-Ready →" : `${esc(r.roomBadge)} · ${esc(r.roomPurpose)} →`}
            </button>
            ${
              r.optional && r.status !== 'sealed'
                ? `<button type="button" class="btn-ghost txstd-na-btn" data-std-toggle-na="${r.id}">${
                    r.status === 'na' ? 'Restore Option' : 'Mark N/A'
                  }</button>`
                : ''
            }
          </div>
        </div>
      </div>`;
  };

  const vaultSealedTotal = (caseData.evidence_items || []).filter((e) => !isBuiltDraftMotion(e)).length;
  const prepDoneTotal = prepItems.filter((p) => p.verified).length;

  return `
    <div class="txstd-wrap">
      <div class="txstd-hero">
        <div style="flex:1;min-width:240px">
          <div style="font-size:10px;font-weight:700;letter-spacing:0.8px;text-transform:uppercase;color:var(--brass-bright)">
            TX · TRCP WORKSPACE STATUS · ${roleLabel} · RECORD INVENTORY (NON-UPL)
          </div>
          <h3 style="margin:3px 0 4px;font-family:var(--font-serif);font-size:16px;color:#fff">
            ${vaultSealedTotal} ${vaultSealedTotal === 1 ? 'File' : 'Files'} Sealed in Safe · ${sealedCount}/${activeTotal} Standards Tracked${prepItems.length ? ` · ${prepDoneTotal}/${prepItems.length} Notes Verified` : ''}
          </h3>
          <div style="font-size:11.5px;color:#cbd5e1;line-height:1.45">
            Objective count of records currently in your Wall Safe and Texas procedural items below. CourtForge does not advise which steps to take — choose any room when you are ready:
          </div>
          <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:8px">
            <button type="button" class="btn-ghost" data-std-jump-room="recess_office" style="padding:4px 9px;font-size:11px">🖥️ Office &amp; PC</button>
            <button type="button" class="btn-ghost" data-std-jump-room="law_library" style="padding:4px 9px;font-size:11px">📚 Law Library</button>
            <button type="button" class="btn-ghost" data-std-jump-room="clerk_office" style="padding:4px 9px;font-size:11px">🪟 Clerk's Office</button>
            <button type="button" class="btn-ghost" data-std-jump-room="courtroom" style="padding:4px 9px;font-size:11px">⚖️ Courtroom</button>
          </div>
        </div>
        <div class="txstd-hero-right">
          <div class="txstd-meter">
            <strong style="font-size:20px;color:#7ee787">${sealedCount}/${activeTotal}</strong>
            <span style="font-size:10.5px;color:var(--muted)">Sealed (${pct}%)</span>
          </div>
        </div>
      </div>

      ${renderPrepSection()}

      <div class="txstd-section-head">1. Standard Texas Procedural Baseline</div>
      <div class="txstd-list">${baselineRows.map(renderRow).join('')}</div>

      <div class="txstd-section-head">2. Open Texas Options for Your Seat (${roleLabel} — User Chooses)</div>
      <div class="txstd-list">${optionRows.map(renderRow).join('')}</div>

      <div class="txstd-rights">
        <div style="font-size:10.5px;font-weight:700;letter-spacing:0.6px;text-transform:uppercase;color:#93c5fd;margin-bottom:4px">
          Texas Pro Se Rights &amp; Official Public Resources (Non-UPL · Tex. Gov't Code § 81.101(c))
        </div>
        <div style="font-size:11.5px;color:#cbd5e1;line-height:1.5">
          • <strong>Right to Represent Yourself:</strong> TRCP 7 &nbsp;·&nbsp;
          <strong>Fee Waiver Option:</strong> TRCP 145 Statement of Inability &nbsp;·&nbsp;
          <strong>Court Interpreter:</strong> Tex. Gov't Code § 57<br/>
          • <strong>Free Texas Legal Info &amp; Forms:</strong>
          <a href="https://texaslawhelp.org/" target="_blank" rel="noopener noreferrer" style="color:#7dd3fc">TexasLawHelp.org</a> &nbsp;·&nbsp;
          <a href="https://www.txcourts.gov/programs-services/self-help/" target="_blank" rel="noopener noreferrer" style="color:#7dd3fc">Texas Courts Self-Help</a> &nbsp;·&nbsp;
          <a href="https://www.texasbar.com/AM/Template.cfm?Section=Lawyer_Referral_Service_LRIS_" target="_blank" rel="noopener noreferrer" style="color:#7dd3fc">State Bar of Texas Referral</a>
        </div>
      </div>
    </div>`;
}
