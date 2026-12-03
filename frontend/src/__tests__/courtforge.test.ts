import { describe, expect, it } from 'vitest';
import type { CaseDetail } from '../api/client';
import { I18N, ROOM_META } from '../i18n/translations';
import { renderRoomHtml } from '../ui/roomDrawer';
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

  it('defines metadata for all 11 courthouse rooms', () => {
    expect(COURTHOUSE_WIZARD_ORDER).toHaveLength(11);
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

  it('builds 11 lockstep wizard steps and renders both guide and charter views', () => {
    const mockCase = makeMockCase();
    const steps = buildWizardGuideSteps(mockCase);
    expect(steps).toHaveLength(11);

    const normalHtml = renderWizardBorderGuideHtml(mockCase, 'podium_vault', 'en', false, false, false);
    expect(normalHtml).toContain('STEP 1 OF 11');
    expect(normalHtml).toContain('TexasLawHelp.org');

    const charterHtml = renderWizardBorderGuideHtml(mockCase, 'podium_vault', 'en', false, false, true);
    expect(charterHtml).toContain('Pub. L. 111–274');
    expect(charterHtml).toContain('Cal. R. Ct. 10.960(b) &amp; (d)');

    const spoken = buildSpokenBriefingText(mockCase, 'podium_vault');
    expect(spoken).toContain('Step 1 of 11');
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

  it('hides civil Jury Demand .docx on criminal_defense and administrative tracks', () => {
    const base = makeMockCase();
    const crimCase = makeMockCase({
      proceeding_type: 'criminal_defense',
      proceeding_profile: { ...base.proceeding_profile, id: 'criminal_defense', jury_fee_applies: false },
    });
    const crimJuryHtml = renderRoomHtml(crimCase, 'jury', 'tool', 'en');
    expect(crimJuryHtml).not.toContain('data-draft="jury_demand"');
    expect(crimJuryHtml).toContain('Sixth Amendment');

    const adminCase = makeMockCase({
      proceeding_type: 'administrative',
      proceeding_profile: { ...base.proceeding_profile, id: 'administrative', jury_fee_applies: false },
    });
    const adminJuryHtml = renderRoomHtml(adminCase, 'jury', 'tool', 'en');
    expect(adminJuryHtml).not.toContain('data-draft="jury_demand"');
    expect(adminJuryHtml).toContain('Administrative Track');

    const civilCase = makeMockCase({ proceeding_type: 'civil_defense' });
    const civilJuryHtml = renderRoomHtml(civilCase, 'jury', 'tool', 'en');
    expect(civilJuryHtml).toContain('data-draft="jury_demand"');
  });

  it('renders live gate badges and full Spanish ES Wizard Border Guide across all 11 steps', () => {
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
});
