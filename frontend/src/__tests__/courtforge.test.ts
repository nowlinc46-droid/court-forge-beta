import { describe, expect, it } from 'vitest';
import { checkRoomGate, deriveCanonicalStage, renderPipelinePillHtml } from '../ui/pipelineGate';
import type { CaseDetail } from '../api/client';
import { I18N, ROOM_META } from '../i18n/translations';
import { renderRoomHtml } from '../ui/roomDrawer';
import { renderTxRuleChip } from '../ui/texasRuleChips';
import {
  classifyEvidenceCategory,
  evaluateEvidenceIntakePlan,
  parseRawEvidenceLines,
  renderEvidenceIntakePlanHtml,
} from '../ui/evidenceIntakePlan';
import {
  computeSuggestedStartRoom,
  evaluateBuiltMotionVaultGate,
  evaluateTexasStandardsChecklist,
  isBuiltDraftMotion,
  renderTexasStandardsChecklistHtml,
} from '../ui/texasStandardsChecklist';
import { extractInterviewPrepItems } from '../ui/deskPcIntake';
import { buildCourthouseTourStops } from '../ui/courthouseTour';
import {
  COURTHOUSE_WIZARD_ORDER,
  THREE_OFFICIAL_STANDARDS,
  buildSpokenBriefingText,
  buildWizardGuideSteps,
  getStepGateBadge,
  renderWizardBorderGuideHtml,
} from '../ui/wizardBorderGuide';

function makeMockCase(overrides: Partial<CaseDetail> = {}): CaseDetail {
  const readiness = {
    score: 52,
    min_bound: 40,
    max_bound: 90,
    disclaimer: 'Display-only clerical checklist score — never predicts legal outcomes.',
    evidence_count: 1,
    proven_elements: 0,
    total_elements: 0,
    free_binders_remaining: 9999,
  };
  return {
    id: 'case-1',
    case_number: '2026-CV-001',
    title: 'Sample <script>alert(1)</script> Case',
    plaintiff_name: 'Alice <img src=x onerror=alert(1)>',
    defendant_name: 'Bob Corp',
    party_role: 'defendant',
    proceeding_type: 'civil_defense',
    proceeding_profile: {
      id: 'civil_defense',
      name: 'Civil Defense (Being Sued)',
      short: 'Civil Defense',
      party_a_label: 'Plaintiff',
      party_b_label: 'Defendant',
      user_role_label: 'Defendant (Pro Se)',
      burden_of_proof: 'Preponderance of the Evidence',
      jury_note: 'Written jury demand required before statutory deadline.',
      jury_fee_applies: true,
      safety_banner: '',
      strict_minor_privacy: false,
      primary_action_id: 'answer',
      primary_action_title: 'File Written Answer',
      primary_template: 'original_answer',
      exhibit_example: 'Citation, Contract, Invoice',
    },
    jurisdiction_id: 'tx_trcp',
    court_name: 'District Court of Harris County, Texas',
    judge_name: '[MISSING: ASSIGNED_JUDGE_NAME]',
    courtroom_info: '[MISSING: COURTROOM_OR_ZOOM]',
    language: 'en',
    answer_filed: false,
    fee_waiver_filed: false,
    discovery_open: false,
    jury_demand_filed: false,
    judgment_entered: false,
    judgment_date_iso: null,
    binders_compiled_this_month: 0,
    intake_completed: true,
    byob_enabled: false,
    byob_bot_choice: 'none',
    byob_release_accepted: false,
    byob_release_accepted_at: null,
    byob_release_version: '',
    readiness,
    cartridge: {
      id: 'tx_trcp',
      name: 'Texas Civil Courts (TRCP)',
      short: 'TX · TRCP',
      default_court: 'Texas District Court',
      efiling_portal: 'eFileTexas.gov',
      rules: {
        answer_deadline: { citation: 'Tex. R. Civ. P. 99(b)', text: 'Monday after 20 days.' },
        local_standing_orders: { citation: '[NOT SOURCED]', text: '[NOT SOURCED] — verify locally.' },
      },
    },
    ripeness_actions: [
      {
        id: 'answer',
        title: 'File Written Answer',
        status: 'REQUIRED',
        rule_citation: 'TRCP 99(b)',
        reason: 'Served.',
        draft_template: 'original_answer',
      },
    ],
    evidence_items: [
      {
        id: 'ev-1',
        bates_seq: 1,
        bates_number: 'EX-001',
        filename: '<b>citation.pdf</b>',
        mime_type: 'application/pdf',
        size_bytes: 1024,
        sha256_server: 'a'.repeat(64),
        sha256_client: 'a'.repeat(64),
        hash_verified: true,
        binder_tab: 'Tab 1 · Pleadings',
        event_date: '2026-01-10',
        summary: 'Citation served',
        doc_status: 'executed',
        linked_transcript_bates: '',
        media_timestamps_json: '[]',
        created_at: '2026-01-10T00:00:00Z',
      },
    ],
    timeline_events: [],
    conflicts: [],
    claim_elements: [],
    jurors: [],
    deadlines: [],
    filing_receipts: [],
    discovery_items: [],
    witnesses: [],
    service_proofs: [],
    objection_logs: [],
    ledger_entries: [],
    truth: {
      case_id: 'case-1',
      case_number: '2026-CV-001',
      jurisdiction_id: 'tx_trcp',
      as_of_date_iso: '2026-01-15',
      as_of_date_display: 'Jan 15, 2026',
      served_date_iso: '2026-01-10',
      served_date_display: 'Jan 10, 2026',
      judgment_date_iso: null,
      judgment_date_display: undefined,
      counts: {
        evidence_sealed: 1,
        timeline_events: 0,
        conflicts_logged: 0,
        conflicts_pending: 0,
        conflicts_summary_line: '0 conflicts logged',
        discovery_accepted: 0,
        discovery_pending: 0,
        claim_elements_proven: 0,
        claim_elements_total: 0,
        claim_elements_missing: 0,
        jurors_total: 6,
        jurors_kept: 0,
        jurors_struck: 0,
        jurors_neutral: 6,
        deadlines_open: 0,
        deadlines_overdue: 0,
        deadlines_satisfied: 0,
        filing_receipts_logged: 0,
        readiness_score: 52,
        free_binders_remaining: 9999,
      },
      primary_deadline: null,
      deadlines: [],
      ripeness_actions: [],
      readiness,
      consistency: {
        passed: true,
        checks_run: 8,
        as_of_date_iso: '2026-01-15',
        as_of_date_display: 'Jan 15, 2026',
        truth_hash: 'abc12345',
        invariants: [],
      },
    },
    ...overrides,
  };
}

describe('i18n and room metadata integrity', () => {
  it('keeps EN and ES translation keys in 1-to-1 parity', () => {
    const enKeys = Object.keys(I18N.en).sort();
    const esKeys = Object.keys(I18N.es).sort();
    expect(esKeys).toEqual(enKeys);
  });

  it('defines metadata for all 10 courthouse rooms', () => {
    expect(COURTHOUSE_WIZARD_ORDER).toHaveLength(10);
    for (const roomId of COURTHOUSE_WIZARD_ORDER) {
      expect(ROOM_META[roomId]).toBeDefined();
      expect(ROOM_META[roomId].name_en.length).toBeGreaterThan(2);
      expect(ROOM_META[roomId].name_es.length).toBeGreaterThan(2);
    }
  });
});

describe('1-to-1 Wizard Border Guide & 3 Official Self-Help Standards', () => {
  it('anchors verbatim to all 3 official court self-help standards', () => {
    expect(THREE_OFFICIAL_STANDARDS).toHaveLength(3);
    const joined = THREE_OFFICIAL_STANDARDS.map((s) => `${s.citation} ${s.verbatim}`).join(' ');
    expect(joined).toContain('NCSC');
    expect(joined).toContain('Pub. L. 111–274');
    expect(joined).toContain('Cal. R. Ct. 10.960(b) & (d)');
  });

  it('builds 10 lockstep wizard steps and renders both guide and charter views', () => {
    const mockCase = makeMockCase();
    const steps = buildWizardGuideSteps(mockCase);
    expect(steps).toHaveLength(10);

    const normalHtml = renderWizardBorderGuideHtml(mockCase, 'podium_vault', 'en', false, false, false);
    expect(normalHtml).toContain('STEP 1 OF 10');
    expect(normalHtml).toContain('TexasLawHelp.org');

    const charterHtml = renderWizardBorderGuideHtml(mockCase, 'podium_vault', 'en', false, false, true);
    expect(charterHtml).toContain('Pub. L. 111–274');
    expect(charterHtml).toContain('Cal. R. Ct. 10.960(b) &amp; (d)');

    const spoken = buildSpokenBriefingText(mockCase, 'podium_vault');
    expect(spoken).toContain('Step 1 of 10');
  });
});

describe('roomDrawer HTML rendering and security escaping', () => {
  it('HTML-escapes untrusted party names and exhibit filenames to prevent XSS', () => {
    const mockCase = makeMockCase();
    const vaultHtml = renderRoomHtml(mockCase, 'podium_vault', 'tool', 'en');
    expect(vaultHtml).not.toContain('<script>alert(1)</script>');
    expect(vaultHtml).not.toContain('<img src=x');
    expect(vaultHtml).not.toContain('<b>citation.pdf</b>');
    expect(vaultHtml).toContain('&lt;b&gt;citation.pdf&lt;/b&gt;');
  });

  it('renders live gate badges and full Spanish ES Wizard Border Guide across all active steps', () => {
    const preCase = makeMockCase({ discovery_open: false, answer_filed: false, judgment_entered: false });
    expect(getStepGateBadge(preCase, 'podium_discovery')?.label).toBe('🔒 GATED');
    expect(getStepGateBadge(preCase, 'clerk')?.label).toBe('REQUIRED');
    expect(getStepGateBadge(preCase, 'appeals')?.label).toBe('🔒 GATED');

    const postCase = makeMockCase({ judgment_entered: true });
    expect(getStepGateBadge(postCase, 'podium_discovery')?.label).toBe('CLOSED · POST-JUDGMENT');
    expect(getStepGateBadge(postCase, 'appeals')?.label).toBe('🔴 ONLY OPTION');

    for (const roomId of COURTHOUSE_WIZARD_ORDER) {
      const esHtml = renderWizardBorderGuideHtml(preCase, roomId, 'es', false, false, false);
      expect(esHtml).toContain('GUÍA 1-A-1 EN LENGUAJE CLARO');
      expect(esHtml).toContain('¿Necesitas un abogado o asesoría legal?');
    }
  });

  it('keeps Texas 2026 rule chips 100% unseen until LLM presents relevant verbatim context', () => {
    const cleanCase = makeMockCase({ id: 'case-unseen', evidence_items: [], conflicts: [] });
    // Before LLM debrief or document analysis: completely unseen
    expect(renderTxRuleChip(cleanCase, 'clerk_filing')).toBe('');
    expect(renderTxRuleChip(cleanCase, 'deadlines')).toBe('');
    expect(renderTxRuleChip(cleanCase, 'vault_auth')).toBe('');

    // Simulate LLM-analyzed document in matrix_summary with matched .gov rule
    const llmCase = makeMockCase({
      id: 'case-llm-ready',
      conflicts: [],
      matrix_summary: {
        counts: {
          exhibits_sealed: 1,
          fts_pages_indexed: 3,
          proposed_dates: 1,
          proposed_amounts: 0,
          clashes_detected: 0,
          pii_flags_total: 1,
          matched_gov_rules: 1,
          unlocked_templates: 0,
          near_duplicates: 0,
          word_group_clusters: 1,
        },
        doc_profiles: {
          'EX-001': { document_type: 'Eviction Citation', model: 'gemini-3.5-flash-lite' },
        },
        matched_gov_rules: [
          {
            id: 'tx_trcp_92_99b',
            title: 'Texas Written Answer & General Denial',
            citation: 'Tex. R. Civ. P. 92, 94, 99(b), 502.5',
            arena: 'debt_defense',
            verbatim_text: 'A general denial of matters pleaded by the adverse party shall be sufficient.',
            source_url: 'https://www.txcourts.gov/media/1463426/texas-rules-of-civil-procedure.pdf',
            source_location: 'TRCP Rule 92',
            guardrail_note: 'File timely answer.',
            example_structure: 'Caption -> Denial',
            unlock_template_id: 'original_answer',
            form_id: 'TX Answer',
            match_score: 0.9,
            fts_matched: true,
          },
        ],
        proposed_dates: [],
        proposed_amounts: [],
        word_group_clusters: [],
        detected_clashes: [],
        keyphrases_by_bates: {},
        unlocked_templates: [],
        binder_audit: { near_duplicates: [], unproven_elements: [], foundation_cards: [] },
      },
    });
    const chipHtml = renderTxRuleChip(llmCase, 'clerk_filing');
    // Must be an in-app button to ONLY the single relevant rule — never an external redirect or full PDF link!
    expect(chipHtml).not.toContain('<a ');
    expect(chipHtml).not.toContain('.pdf');
    expect(chipHtml).toContain('data-open-rule-viewer="case-llm-ready_clerk_filing"');
    expect(chipHtml).toContain('Read Rule Alone');
    expect(chipHtml).toContain('not legal advice (Non-UPL)');
    // Conflicts chip MUST remain unseen when 0 conflicts exist
    expect(renderTxRuleChip(llmCase, 'conflicts')).toBe('');
  });

  it('parses raw-text evidence intake and generates Non-UPL admissibility preparation plan', () => {
    const raw = `
      - Dashcam video recording from 2025-11-12
      2. Text message screenshots with opposing party
      • Gmail email thread showing written notice
      Repair invoice and Zelle payment receipt
    `;
    const lines = parseRawEvidenceLines(raw);
    expect(lines).toHaveLength(4);
    expect(classifyEvidenceCategory(lines[0]).id).toBe('audio_video');
    expect(classifyEvidenceCategory(lines[1]).id).toBe('text_chat');
    expect(classifyEvidenceCategory(lines[2]).id).toBe('email');
    expect(classifyEvidenceCategory(lines[3]).id).toBe('business_record');

    // Also supports single-line comma-separated plain English lists
    const commaLines = parseRawEvidenceLines('I have a dashcam video, text screenshots, and a signed lease agreement.');
    expect(commaLines).toHaveLength(3);

    const mockCase = makeMockCase({
      jurisdiction_id: 'tx_trcp',
      evidence_items: [
        {
          id: 'ev-vid-1',
          bates_seq: 3,
          bates_number: 'EX-003',
          filename: 'dashcam_2025_11_12.mp4',
          mime_type: 'video/mp4',
          size_bytes: 2048000,
          page_count: 1,
          sha256_client: 'abc',
          sha256_server: 'abc',
          hash_verified: true,
          binder_tab: 'Tab 2 · Media',
          event_date: '2025-11-12',
          doc_status: 'unclassified',
          linked_transcript_bates: '',
          media_timestamps_json: '[]',
          pii_flag_count: 0,
          summary: 'Dashcam video recording from November 12',
          created_at: '2026-01-01T00:00:00Z',
        },
      ],
    });

    const plan = evaluateEvidenceIntakePlan(raw, mockCase);
    expect(plan).toHaveLength(4);

    // Dashcam video should match EX-003, have raw_file + date present, and transcript + witness missing
    const vidPlan = plan[0];
    expect(vidPlan.matchedExhibit?.batesNumber).toBe('EX-003');
    expect(vidPlan.presentCount).toBe(2);
    expect(vidPlan.missingCount).toBe(2);
    expect(vidPlan.requirements.some((r) => r.ruleCitation.includes('Tex. R. Evid.'))).toBe(true);

    // Unuploaded email item should flag NOT ON PC YET / missing raw_file
    const emailPlan = plan[2];
    expect(emailPlan.matchedExhibit).toBeNull();
    expect(emailPlan.requirements[0].status).toBe('missing');

    // Strict Non-UPL & 1-at-a-time Accept/Reject verification on rendered HTML
    const htmlCard0 = renderEvidenceIntakePlanHtml(plan, 'en', mockCase.id, 0);
    expect(htmlCard0).toContain('Item 1 / 4');
    expect(htmlCard0).toContain('EX-003');
    expect(htmlCard0).toContain('Accept & Keep');
    expect(htmlCard0).toContain('Reject & Remove');
    expect(htmlCard0).toContain('Final admissibility is always decided by the Judge');
    expect(htmlCard0.toLowerCase()).not.toContain('is admissible');
    expect(htmlCard0.toLowerCase()).not.toContain('will be admitted');

    const htmlCard2 = renderEvidenceIntakePlanHtml(plan, 'en', mockCase.id, 2);
    expect(htmlCard2).toContain('Item 3 / 4');
    expect(htmlCard2).toContain('NOT ON PC YET');
  });

  it('auto-completes Texas Standards Checklist from Wall Safe seals and builds 4-stop one-way tour', () => {
    const defCase = makeMockCase({
      party_role: 'defendant',
      answer_filed: false,
      evidence_items: [
        {
          id: 'ev-ans-1',
          bates_seq: 1,
          bates_number: 'EX-001',
          filename: 'Original_Answer_General_Denial.pdf',
          mime_type: 'application/pdf',
          size_bytes: 12000,
          sha256_client: 'h1',
          sha256_server: 'h1',
          hash_verified: true,
          binder_tab: 'Tab 1 · Pleadings',
          event_date: '2026-03-10',
          doc_status: 'executed',
          linked_transcript_bates: '',
          media_timestamps_json: '[]',
          pii_flag_count: 0,
          summary: 'Original Answer filed in Dallas County',
          created_at: '2026-03-10T00:00:00Z',
        },
        {
          id: 'ev-srv-2',
          bates_seq: 2,
          bates_number: 'EX-002',
          filename: 'Certificate_of_Service_TRCP21a.pdf',
          mime_type: 'application/pdf',
          size_bytes: 8000,
          sha256_client: 'h2',
          sha256_server: 'h2',
          hash_verified: true,
          binder_tab: 'Tab 1 · Service',
          event_date: '2026-03-10',
          doc_status: 'executed',
          linked_transcript_bates: '',
          media_timestamps_json: '[]',
          pii_flag_count: 0,
          summary: 'Certificate of Service copy delivered',
          created_at: '2026-03-10T00:00:00Z',
        },
      ],
    });

    const defCue = computeSuggestedStartRoom(defCase);
    expect(defCue.roomTarget).toBe('law_library');

    const rows = evaluateTexasStandardsChecklist(defCase);
    const ansRow = rows.find((r) => r.id === 'tx_def_answer');
    const srvRow = rows.find((r) => r.id === 'tx_service_proof');
    const piiRow = rows.find((r) => r.id === 'tx_privacy_redaction');
    expect(ansRow?.status).toBe('sealed');
    expect(ansRow?.matchedBates).toBe('EX-001');
    expect(ansRow?.roomTarget).toBe('law_library');
    expect(srvRow?.status).toBe('sealed');
    expect(srvRow?.matchedBates).toBe('EX-002');
    expect(piiRow?.status).toBe('sealed');

    const html = renderTexasStandardsChecklistHtml(defCase, 'en');
    expect(html).toContain('data-std-jump-room="law_library"');
    expect(html).toContain('data-std-jump-room="clerk_office"');
    expect(html).toContain('data-std-jump-room="recess_office"');
    expect(html).toContain('EX-001');

    // Plaintiff with 0 exhibits should route to User Recess Office PC first
    const plfCase = makeMockCase({ party_role: 'plaintiff', evidence_items: [] });
    expect(computeSuggestedStartRoom(plfCase).roomTarget).toBe('recess_office');
    const plfRows = evaluateTexasStandardsChecklist(plfCase);
    expect(plfRows.some((r) => r.id === 'tx_plf_petition')).toBe(true);

    // One-way 4-stop courthouse orientation order
    const stops = buildCourthouseTourStops('plaintiff');
    expect(stops.map((s) => s.room)).toEqual(['courtroom', 'recess_office', 'law_library', 'clerk_office']);

    // 3-Rule Vault Admittance Gate: built draft motion is blocked; pre-filed / opposing motion enters directly
    const draftMotion = {
      id: 'ev-draft-mot',
      bates_seq: 9,
      bates_number: 'EX-009',
      filename: 'Draft_Motion_for_Continuance.pdf',
      mime_type: 'application/pdf',
      size_bytes: 9000,
      sha256_client: 'hdraft',
      sha256_server: 'hdraft123456',
      hash_verified: true,
      binder_tab: 'Tab 1 · Motions',
      event_date: '2026-03-14',
      doc_status: 'draft' as const,
      linked_transcript_bates: '',
      media_timestamps_json: '[]',
      pii_flag_count: 1,
      summary: 'Unfinished draft motion built locally',
      created_at: '2026-03-14T00:00:00Z',
    };
    expect(isBuiltDraftMotion(draftMotion)).toBe(true);

    const draftCase = makeMockCase({
      party_role: 'plaintiff',
      evidence_items: [draftMotion],
    });
    const gate = evaluateBuiltMotionVaultGate(draftCase, draftMotion);
    expect(gate.admitted).toBe(false);
    expect(gate.privacyOk).toBe(false);

    const draftRows = evaluateTexasStandardsChecklist(draftCase);
    const motRow = draftRows.find((r) => r.id === 'tx_opt_motions');
    expect(motRow?.status).toBe('draft_blocked');

    // Pre-filed / opposing-served motion enters Vault directly with SHA + Binder Cross-Ref
    const preFiledMotion = {
      ...draftMotion,
      id: 'ev-pre-mot',
      bates_number: 'EX-010',
      filename: 'Opposing_PreFiled_Motion_to_Dismiss.pdf',
      source_origin: 'opposing_side' as const,
      doc_status: 'executed' as const,
      pii_flag_count: 0,
    };
    expect(isBuiltDraftMotion(preFiledMotion)).toBe(false);
    const preFiledRows = evaluateTexasStandardsChecklist(
      makeMockCase({ party_role: 'plaintiff', evidence_items: [preFiledMotion] }),
    );
    const preMotRow = preFiledRows.find((r) => r.id === 'tx_opt_motions');
    expect(preMotRow?.status).toBe('sealed');
    expect(preMotRow?.proofBadge).toContain('Ref EX-010');
    expect(preMotRow?.proofBadge).not.toContain('SHA');

    // Interview facts stay on Calendar Prep List (never Vault-sealed)
    const prepList = extractInterviewPrepItems(
      {
        state_or_jurisdiction: 'TX',
        county_or_city: 'Dallas County',
        detected_rule_pack: 'tx_trcp',
        detected_rule_pack_label: 'TX TRCP',
        court_name: 'Dallas County District Court',
        case_number: 'DC-26-00999',
        other_party_name: 'Acme Holdings LLC',
        user_role: 'defendant',
        language: 'en',
        case_arena_label: 'Civil',
        date_served_iso: '2026-03-01',
        date_served_quote: 'served on March 1, 2026',
        timeline_events: [{ date_iso: '2026-03-01', title: 'Served with citation', exact_quote: 'served March 1' }],
        money_amounts: [{ amount_usd: 14500, description: 'Disputed invoice', exact_quote: '$14,500' }],
        plain_summary: 'Civil dispute',
        missing_basic_questions: [],
        filter_stats: { accepted_items: 3, rejected_ungrounded: 0, blocked_upl: 0 },
      },
      'I was served March 1',
      'defendant',
    );
    expect(prepList.length).toBeGreaterThanOrEqual(4);
    expect(prepList.every((p) => p.verified === false)).toBe(true);
  });

  it('enforces one-way gated traversal from seat -> intake -> vault -> library -> clerk -> free_roam', () => {
    const blankCase = makeMockCase({
      pipeline_stage: 'seat',
      plaintiff_name: '[MISSING: PLAINTIFF_NAME]',
      defendant_name: '[MISSING: DEFENDANT_NAME]',
      intake_completed: false,
      evidence_items: [],
      draft_filings: [],
      filing_receipts: [],
    });
    expect(deriveCanonicalStage(blankCase)).toBe('seat');
    expect(checkRoomGate(blankCase, 'courtroom').allowed).toBe(true);
    expect(checkRoomGate(blankCase, 'law_library').allowed).toBe(false);
    expect(checkRoomGate(blankCase, 'clerk_office').allowed).toBe(false);

    // After Seat pick -> intake stage opens Recess Office but still gates Law Library until Gate A confirms parties
    const afterSeat = makeMockCase({
      ...blankCase,
      pipeline_stage: 'intake',
      party_role: 'plaintiff',
    });
    expect(deriveCanonicalStage(afterSeat)).toBe('intake');
    expect(checkRoomGate(afterSeat, 'recess_office').allowed).toBe(true);
    expect(checkRoomGate(afterSeat, 'law_library').allowed).toBe(false);

    // After Gate A confirms parties -> vault stage unlocks Law Library & Clerk
    const afterGateA = makeMockCase({
      ...afterSeat,
      pipeline_stage: 'vault',
      plaintiff_name: 'Maria Delgado',
      defendant_name: 'Lone Star Roofing LLC',
    });
    expect(deriveCanonicalStage(afterGateA)).toBe('vault');
    expect(checkRoomGate(afterGateA, 'law_library').allowed).toBe(true);
    expect(renderPipelinePillHtml(afterGateA)).toContain('Seal Evidence in Safe');

    // After Gate C filing receipt logged -> Free-Roam unlocked permanently
    const afterReceipt = makeMockCase({
      ...afterGateA,
      pipeline_stage: 'free_roam',
      filing_receipts: [
        {
          id: 'rcpt-1',
          filing_title: 'Original Petition',
          portal_name: 'eFileTexas.gov',
          envelope_number: 'ENV-9001',
          milestone_flag: '',
          notes: '',
          filed_at: '2026-12-11T00:00:00Z',
        },
      ],
    });
    expect(deriveCanonicalStage(afterReceipt)).toBe('free_roam');
    expect(checkRoomGate(afterReceipt, 'clerk_office').allowed).toBe(true);
    expect(renderPipelinePillHtml(afterReceipt)).toContain('Free-Roam Unlocked');
  });
});
