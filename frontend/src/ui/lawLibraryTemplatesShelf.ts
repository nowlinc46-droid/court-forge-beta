/** 3D Law Library — Motion Templates Filing Cabinets (6 Individual Drawers · Option B).
 *
 * Left Cabinet (All 4 Drawers): Stages 1-4 of Texas Civil Motions
 * Right Cabinet (Top 2 Drawers): Stage 5 (Post-Judgment) + Companions (Proposed Order & Sworn Forms)
 *
 * Clicking any 3D drawer opens ONLY that drawer's motion list. Clicking any motion launches a
 * fresh, BLANK interactive AcroForm PDF directly in Adobe Acrobat (without altering any master).
 * Each drawer also accepts custom click-to-upload / drag-and-drop fillable .pdf files.
 *
 * Strictly non-UPL (Tex. Gov't Code § 81.101(c)): neutral blank forms & PDF tools only.
 */
import type {
  CaseDetail,
  LanguageCode,
  LibraryTemplateCategory,
  LibraryTemplateItem,
  LibraryTemplatesListResponse,
} from '../api/client';
import {
  deleteLibraryTemplatePdf,
  downloadBlankMotionPdf,
  downloadLibraryTemplatePdf,
  listLibraryTemplates,
  openBlankMotionInAcrobat,
  openLibraryTemplateInAcrobat,
  uploadLibraryTemplatePdf,
} from '../api/client';
import { speakEduTextNow, speakOnceOnFirstEncounter, stopEduVoice } from './eduVoiceNarrator';

export type MotionShelfCategoryId =
  | 'early_threshold'
  | 'scheduling_case'
  | 'discovery_evidence'
  | 'dispositive_trial'
  | 'post_judgment'
  | 'companions';

export interface DrawerMotionEntry {
  id: string;
  title: string;
  ruleCitation: string;
  partyTag: 'Plaintiff' | 'Defendant' | 'Both';
  plainNote: string;
  filename: string;
  requiresVerification?: boolean;
  requiresConference?: boolean;
  requiresSeparateOrder?: boolean;
}

export interface MotionShelfCategorySpec {
  id: MotionShelfCategoryId;
  cabinetSlotLabel: string;
  stageBadge: string;
  title: string;
  ruleSummary: string;
  motions: DrawerMotionEntry[];
}

export const TEXAS_MOTION_SHELF_CATEGORIES: MotionShelfCategorySpec[] = [
  {
    id: 'early_threshold',
    cabinetSlotLabel: 'Left Cabinet · Drawer 1',
    stageBadge: 'STAGE 1',
    title: 'Early & Threshold Motions',
    ruleSummary: 'TRCP 86 · 90/91 · 91a · 106(b) · 239 / 503.1',
    motions: [
      {
        id: 'tx_transfer_venue',
        title: 'Motion to Transfer Venue',
        ruleCitation: 'TRCP 86',
        partyTag: 'Defendant',
        plainNote: 'Filed before or with Original Answer to request transfer to a proper Texas county.',
        filename: 'TX_Motion_to_Transfer_Venue_TRCP86_Blank.pdf',
        requiresSeparateOrder: true,
      },
      {
        id: 'tx_special_exceptions',
        title: 'Special Exceptions',
        ruleCitation: 'TRCP 90 & 91',
        partyTag: 'Both',
        plainNote: 'Points out vague, missing, or defective pleading allegations and requests repleading.',
        filename: 'TX_Special_Exceptions_TRCP90_91_Blank.pdf',
        requiresConference: true,
        requiresSeparateOrder: true,
      },
      {
        id: 'tx_rule_91a_dismiss',
        title: 'Rule 91a Motion to Dismiss Baseless Cause of Action',
        ruleCitation: 'TRCP 91a',
        partyTag: 'Defendant',
        plainNote: 'Requests early dismissal of a claim with no basis in law or fact (60-day window; fee-shifting applies).',
        filename: 'TX_Rule_91a_Motion_to_Dismiss_Blank.pdf',
        requiresSeparateOrder: true,
      },
      {
        id: 'tx_substituted_service',
        title: 'Motion for Substituted Service',
        ruleCitation: 'TRCP 106(b)',
        partyTag: 'Plaintiff',
        plainNote: 'Requests court permission for door posting, email, or alternative service after failed personal attempts.',
        filename: 'TX_Motion_Substituted_Service_TRCP106b_Blank.pdf',
        requiresVerification: true,
        requiresSeparateOrder: true,
      },
      {
        id: 'tx_default_judgment',
        title: 'Motion for Default Judgment',
        ruleCitation: 'TRCP 239 & 503.1 (JP)',
        partyTag: 'Plaintiff',
        plainNote: 'Requests judgment when a served Defendant has not filed an Answer by the Texas deadline.',
        filename: 'TX_Motion_for_Default_Judgment_TRCP239_Blank.pdf',
        requiresVerification: true,
        requiresSeparateOrder: true,
      },
    ],
  },
  {
    id: 'scheduling_case',
    cabinetSlotLabel: 'Left Cabinet · Drawer 2',
    stageBadge: 'STAGE 2',
    title: 'Deadlines & Case Management',
    ruleSummary: 'TRCP 5 · 21d · 41 · 63 · 174 · 251/252',
    motions: [
      {
        id: 'tx_continuance',
        title: 'Motion for Continuance',
        ruleCitation: 'TRCP 251 & 252',
        partyTag: 'Both',
        plainNote: 'Requests resetting a scheduled hearing or trial date for sufficient cause (requires sworn verification).',
        filename: 'TX_Motion_for_Continuance_TRCP251_252_Blank.pdf',
        requiresVerification: true,
        requiresConference: true,
        requiresSeparateOrder: true,
      },
      {
        id: 'tx_extension_time',
        title: 'Motion for Extension of Time / Leave to File Late',
        ruleCitation: 'TRCP 5',
        partyTag: 'Both',
        plainNote: 'Requests extra time to meet a Texas procedural deadline for good cause.',
        filename: 'TX_Motion_Extension_of_Time_TRCP5_Blank.pdf',
        requiresConference: true,
        requiresSeparateOrder: true,
      },
      {
        id: 'tx_remote_appearance',
        title: 'Motion to Appear Remotely (Zoom / Phone)',
        ruleCitation: 'TRCP 21d',
        partyTag: 'Both',
        plainNote: 'Requests permission to appear electronically at a non-jury court proceeding.',
        filename: 'TX_Motion_Remote_Appearance_TRCP21d_Blank.pdf',
        requiresConference: true,
        requiresSeparateOrder: true,
      },
      {
        id: 'tx_leave_amend',
        title: 'Motion for Leave to Amend Pleadings',
        ruleCitation: 'TRCP 63',
        partyTag: 'Both',
        plainNote: 'Requests permission to amend a Petition or Answer within 7 days of trial or past a scheduling cutoff.',
        filename: 'TX_Motion_Leave_to_Amend_TRCP63_Blank.pdf',
        requiresConference: true,
        requiresSeparateOrder: true,
      },
      {
        id: 'tx_consolidate_sever',
        title: 'Motion to Consolidate / Sever',
        ruleCitation: 'TRCP 41 & 174',
        partyTag: 'Both',
        plainNote: 'Requests combining related Texas cases or severing separate claims/parties.',
        filename: 'TX_Motion_Consolidate_Sever_TRCP41_174_Blank.pdf',
        requiresConference: true,
        requiresSeparateOrder: true,
      },
    ],
  },
  {
    id: 'discovery_evidence',
    cabinetSlotLabel: 'Left Cabinet · Drawer 3',
    stageBadge: 'STAGE 3',
    title: 'Discovery & Evidence Motions',
    ruleSummary: 'TRCP 176.6 · 192.6 · 194 · 198.3 · 199.4 · 215.1',
    motions: [
      {
        id: 'tx_compel_discovery',
        title: 'Motion to Compel Disclosures / Discovery',
        ruleCitation: 'TRCP 194, 196, 197 & 215.1',
        partyTag: 'Both',
        plainNote: 'Asks the court to order overdue TRCP 194 Initial Disclosures or written discovery responses.',
        filename: 'TX_Motion_to_Compel_Discovery_TRCP215_Blank.pdf',
        requiresConference: true,
        requiresSeparateOrder: true,
      },
      {
        id: 'tx_protective_order',
        title: 'Motion for Protective Order',
        ruleCitation: 'TRCP 192.6',
        partyTag: 'Both',
        plainNote: 'Requests protection from harassing, unduly burdensome, or overbroad discovery demands.',
        filename: 'TX_Motion_Protective_Order_TRCP192_6_Blank.pdf',
        requiresConference: true,
        requiresSeparateOrder: true,
      },
      {
        id: 'tx_quash_subpoena',
        title: 'Motion to Quash Subpoena / Deposition Notice',
        ruleCitation: 'TRCP 176.6 & 199.4',
        partyTag: 'Both',
        plainNote: 'Objects to an improper subpoena or deposition notice (filing within 3 business days stays deposition time/place).',
        filename: 'TX_Motion_to_Quash_TRCP176_199_Blank.pdf',
        requiresConference: true,
        requiresSeparateOrder: true,
      },
      {
        id: 'tx_withdraw_admissions',
        title: 'Motion to Withdraw or Amend Deemed Admissions',
        ruleCitation: 'TRCP 198.3',
        partyTag: 'Both',
        plainNote: 'Requests relief from missed 30-day Request for Admissions deadlines based on good cause and no undue prejudice.',
        filename: 'TX_Motion_Withdraw_Deemed_Admissions_TRCP198_3_Blank.pdf',
        requiresVerification: true,
        requiresConference: true,
        requiresSeparateOrder: true,
      },
    ],
  },
  {
    id: 'dispositive_trial',
    cabinetSlotLabel: 'Left Cabinet · Drawer 4',
    stageBadge: 'STAGE 4',
    title: 'Dispositive & Trial Motions',
    ruleSummary: 'TRCP 166a(c)/(i) · TRCP 193.6 · TRE 103(d)',
    motions: [
      {
        id: 'tx_summary_judgment',
        title: 'Traditional / No-Evidence Summary Judgment (or Response)',
        ruleCitation: 'TRCP 166a(c) & 166a(i)',
        partyTag: 'Both',
        plainNote: 'Pretrial motion or written response decided strictly on sworn written evidence (21-day notice / 7-day response).',
        filename: 'TX_Summary_Judgment_TRCP166a_Blank.pdf',
        requiresSeparateOrder: true,
      },
      {
        id: 'tx_motion_in_limine',
        title: 'Motion in Limine',
        ruleCitation: 'TRE 103(d)',
        partyTag: 'Both',
        plainNote: 'Pretrial request forbidding mention of prejudicial or inadmissible topics before a jury without bench approval.',
        filename: 'TX_Motion_in_Limine_TRE103d_Blank.pdf',
        requiresConference: true,
        requiresSeparateOrder: true,
      },
      {
        id: 'tx_exclude_untimely',
        title: 'Motion to Exclude / Strike Untimely Witness or Exhibit',
        ruleCitation: 'TRCP 193.6',
        partyTag: 'Both',
        plainNote: 'Requests exclusion of witnesses or documents not timely disclosed during discovery.',
        filename: 'TX_Motion_Exclude_Evidence_TRCP193_6_Blank.pdf',
        requiresConference: true,
        requiresSeparateOrder: true,
      },
    ],
  },
  {
    id: 'post_judgment',
    cabinetSlotLabel: 'Right Cabinet · Drawer 1',
    stageBadge: 'STAGE 5',
    title: 'Post-Judgment & Relief Motions',
    ruleSummary: 'TRCP 165a(3) · 320 · 329b · 505.3',
    motions: [
      {
        id: 'tx_new_trial_craddock',
        title: 'Motion for New Trial / Set Aside Default (Craddock)',
        ruleCitation: 'TRCP 320, 329b & 505.3 (JP)',
        partyTag: 'Both',
        plainNote: 'Strict post-judgment window (30 days District/County · 14 days JP) to vacate judgment or default.',
        filename: 'TX_Motion_New_Trial_Set_Aside_Default_TRCP329b_Blank.pdf',
        requiresVerification: true,
        requiresSeparateOrder: true,
      },
      {
        id: 'tx_modify_judgment',
        title: 'Motion to Modify, Correct, or Reform Judgment',
        ruleCitation: 'TRCP 329b(g)',
        partyTag: 'Both',
        plainNote: 'Requests correcting calculation, party name, interest, or substantive errors within 30 days of judgment.',
        filename: 'TX_Motion_Modify_Judgment_TRCP329bg_Blank.pdf',
        requiresConference: true,
        requiresSeparateOrder: true,
      },
      {
        id: 'tx_reinstate_dwop',
        title: 'Verified Motion to Reinstate (After DWOP Dismissal)',
        ruleCitation: 'TRCP 165a(3)',
        partyTag: 'Plaintiff',
        plainNote: 'Verified motion due within 30 days of a Dismissal for Want of Prosecution order.',
        filename: 'TX_Verified_Motion_to_Reinstate_TRCP165a_Blank.pdf',
        requiresVerification: true,
        requiresSeparateOrder: true,
      },
    ],
  },
  {
    id: 'companions',
    cabinetSlotLabel: 'Right Cabinet · Drawer 2',
    stageBadge: 'COMPANIONS',
    title: 'Proposed Orders & Sworn Forms',
    ruleSummary: 'CPRC § 132.001 · TRE 902(10) · Separate Proposed Order PDF',
    motions: [
      {
        id: 'tx_companion_proposed_order',
        title: 'Proposed Order (Separate PDF for Judge Signature)',
        ruleCitation: 'eFileTexas Separate-PDF Standard',
        partyTag: 'Both',
        plainNote: 'Always upload a Proposed Order as its own separate PDF — never merged inside a motion.',
        filename: 'TX_Proposed_Order_Blank_Fillable.pdf',
      },
      {
        id: 'tx_companion_unsworn_decl',
        title: 'Texas Unsworn Declaration (No-Notary Sworn Statement)',
        ruleCitation: 'Tex. Civ. Prac. & Rem. Code § 132.001',
        partyTag: 'Both',
        plainNote: 'Statutory sworn statement signed under penalty of perjury that substitutes for notarization in Texas.',
        filename: 'TX_Unsworn_Declaration_CPRC_132_001_Blank.pdf',
        requiresVerification: true,
      },
      {
        id: 'tx_companion_business_records',
        title: 'Business Records Affidavit (Self-Authentication)',
        ruleCitation: 'Tex. R. Evid. 902(10) & 803(6)',
        partyTag: 'Both',
        plainNote: 'Custodian declaration authenticating invoices, receipts, or ledgers (serve at least 14 days before trial).',
        filename: 'TX_Business_Records_Affidavit_TRE_902_10_Blank.pdf',
        requiresVerification: true,
      },
    ],
  },
];

function esc(s: string): string {
  return String(s || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function fmtSize(bytes: number): string {
  if (!bytes || bytes < 1024) return `${bytes || 0} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function normalizeToMotionCategory(cat: LibraryTemplateCategory): MotionShelfCategoryId {
  if (
    cat === 'early_threshold' ||
    cat === 'scheduling_case' ||
    cat === 'discovery_evidence' ||
    cat === 'dispositive_trial' ||
    cat === 'post_judgment' ||
    cat === 'companions'
  ) {
    return cat;
  }
  if (cat === 'affidavit' || cat === 'order') return 'companions';
  return 'early_threshold';
}

export interface TemplatesShelfState {
  data: LibraryTemplatesListResponse | null;
  loading: boolean;
  error: string;
  activeDrawer: MotionShelfCategoryId | null;
  pendingUploadCategory: MotionShelfCategoryId;
  uploadingCategory: MotionShelfCategoryId | null;
}

export function createInitialTemplatesShelfState(): TemplatesShelfState {
  return {
    data: null,
    loading: false,
    error: '',
    activeDrawer: null,
    pendingUploadCategory: 'early_threshold',
    uploadingCategory: null,
  };
}

export function getMotionDrawerTitle(drawerId: MotionShelfCategoryId | null): { kicker: string; title: string } {
  if (!drawerId) {
    return {
      kicker: 'LAW LIBRARY · MOTION TEMPLATES FILING CABINETS',
      title: 'Motion Templates · 6 Filing Cabinet Drawers (Blank PDF → Acrobat)',
    };
  }
  const spec = TEXAS_MOTION_SHELF_CATEGORIES.find((c) => c.id === drawerId);
  if (!spec) {
    return {
      kicker: 'LAW LIBRARY · MOTION TEMPLATES',
      title: 'Motion Templates Drawer',
    };
  }
  return {
    kicker: `${spec.cabinetSlotLabel.toUpperCase()} · ${spec.stageBadge}`,
    title: `${spec.title} (Blank Fillable PDFs → Acrobat)`,
  };
}

function renderUploadedPdfRowHtml(tpl: LibraryTemplateItem): string {
  const fillablePill = tpl.is_fillable
    ? `<span style="padding:2px 7px;border-radius:999px;font-size:10px;font-weight:800;background:rgba(34,197,94,.16);color:#86efac;border:1px solid rgba(34,197,94,.36)">✓ ${tpl.fillable_field_count} Acrobat Fields</span>`
    : `<span style="padding:2px 7px;border-radius:999px;font-size:10px;font-weight:700;background:rgba(245,158,11,.15);color:#fde68a;border:1px solid rgba(245,158,11,.35)">Flat PDF</span>`;

  return `<div style="padding:9px 11px;border-radius:8px;border:1px solid rgba(125,211,252,.28);background:rgba(10,15,24,.92);display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap">
    <div style="min-width:200px;flex:1">
      <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
        <strong style="font-size:12.5px;color:var(--ink)">📄 ${esc(tpl.title)}</strong>
        <span style="padding:2px 6px;border-radius:999px;font-size:9.5px;font-weight:800;background:rgba(125,211,252,.16);color:#bae6fd">Uploaded</span>
        ${fillablePill}
      </div>
      <div style="font-size:10.5px;color:var(--muted);margin-top:2px">${esc(tpl.filename)} · ${tpl.page_count} page(s) · ${fmtSize(tpl.size_bytes)}</div>
    </div>
    <div style="display:flex;gap:5px;flex-wrap:wrap;align-items:center">
      <button type="button" class="btn-brass" data-tpl-open-acrobat="${esc(tpl.id)}" style="padding:5px 10px;font-size:11px;font-weight:800">📕 Open Blank in Acrobat</button>
      <button type="button" class="btn-ghost" data-tpl-download="${esc(tpl.id)}" data-tpl-fname="${esc(tpl.filename)}" style="padding:4px 8px;font-size:10.5px">⬇ PDF</button>
      <button type="button" class="btn-ghost" data-tpl-preview="${esc(tpl.id)}" data-tpl-fname="${esc(tpl.filename)}" style="padding:4px 8px;font-size:10.5px">👁</button>
      <button type="button" class="btn-ghost" data-tpl-delete="${esc(tpl.id)}" style="padding:4px 7px;font-size:10.5px;color:#fca5a5" title="Remove uploaded template">🗑</button>
    </div>
  </div>`;
}

function renderSingleDrawerHtml(
  spec: MotionShelfCategorySpec,
  uploadedInDrawer: LibraryTemplateItem[],
  state: TemplatesShelfState,
  acrobatBadge: string,
): string {
  const isUploadingHere = state.uploadingCategory === spec.id;

  const motionCards = spec.motions
    .map((m) => {
      const tags: string[] = [];
      if (m.requiresVerification) {
        tags.push(
          `<span style="padding:2px 6px;border-radius:999px;font-size:9.5px;font-weight:700;background:rgba(245,158,11,.15);color:#fde68a;border:1px solid rgba(245,158,11,.35)">Verification Included (§ 132.001)</span>`,
        );
      }
      if (m.requiresConference) {
        tags.push(
          `<span style="padding:2px 6px;border-radius:999px;font-size:9.5px;font-weight:700;background:rgba(125,211,252,.13);color:#bae6fd;border:1px solid rgba(125,211,252,.3)">Cert. of Conference</span>`,
        );
      }
      if (m.requiresSeparateOrder) {
        tags.push(
          `<span style="padding:2px 6px;border-radius:999px;font-size:9.5px;font-weight:700;background:rgba(212,168,79,.15);color:var(--brass-hi);border:1px solid rgba(212,168,79,.32)">Pair w/ Separate Order PDF</span>`,
        );
      }
      return `<div style="padding:12px 14px;border-radius:10px;border:1px solid rgba(255,255,255,.11);background:rgba(15,21,32,.94);display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap">
        <div style="flex:1;min-width:250px">
          <div style="display:flex;align-items:center;gap:7px;flex-wrap:wrap">
            <strong style="font-size:13.5px;color:var(--ink)">${esc(m.title)}</strong>
            <span style="padding:2px 7px;border-radius:999px;font-size:10px;font-weight:800;background:rgba(212,168,79,.18);color:var(--brass-hi)">${esc(m.ruleCitation)}</span>
            <span style="padding:2px 7px;border-radius:999px;font-size:10px;font-weight:700;background:rgba(255,255,255,.07);color:#cbd5e1">${esc(m.partyTag)}</span>
          </div>
          <div style="font-size:11.5px;color:#cbd5e1;line-height:1.42;margin-top:4px">${esc(m.plainNote)}</div>
          ${tags.length ? `<div style="display:flex;gap:5px;flex-wrap:wrap;margin-top:6px">${tags.join('')}</div>` : ''}
        </div>
        <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center">
          <button type="button" class="btn-brass" data-motion-open-acrobat="${esc(m.id)}" data-motion-fname="${esc(m.filename)}" style="padding:7px 13px;font-size:11.5px;font-weight:800">📕 Open Blank PDF in Acrobat</button>
          <button type="button" class="btn-ghost" data-motion-download="${esc(m.id)}" data-motion-fname="${esc(m.filename)}" style="padding:6px 10px;font-size:11px">⬇ Blank PDF</button>
        </div>
      </div>`;
    })
    .join('');

  return `<div style="display:flex;flex-direction:column;gap:11px">
    <input id="tpl-cat-file-input" type="file" accept=".pdf,application/pdf" multiple style="display:none" />

    <div style="padding:10px 13px;border-radius:10px;border:1px solid rgba(212,168,79,.34);background:rgba(20,27,38,.88);display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap">
      <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
        <button type="button" class="btn-ghost" data-tpl-open-drawer="" style="padding:4px 10px;font-size:11px">← All 6 Drawers</button>
        ${acrobatBadge}
        <span style="font-size:11px;color:var(--muted)">${esc(spec.ruleSummary)}</span>
      </div>
      <div style="display:flex;align-items:center;gap:6px">
        <button type="button" class="btn-ghost" data-tpl-voice-play="1" style="padding:3px 9px;font-size:11px">🔊 Replay Voice</button>
        <button type="button" class="btn-ghost" data-tpl-voice-stop="1" style="padding:3px 8px;font-size:11px">⏹ Stop</button>
      </div>
    </div>

    <div style="display:flex;flex-direction:column;gap:8px">
      ${motionCards}
    </div>

    <!-- Custom Uploaded Blank PDFs in this Drawer -->
    <div data-tpl-cat-drop="${spec.id}" style="padding:11px 13px;border-radius:10px;border:1px dashed rgba(212,168,79,.45);background:rgba(14,20,30,.75);display:flex;flex-direction:column;gap:8px">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap">
        <div style="font-size:11.5px;color:#cbd5e1">
          <strong style="color:var(--brass-hi)">Custom Fillable PDFs in ${esc(spec.stageBadge)} (${uploadedInDrawer.length}):</strong>
          Drop or click to store your own official court / custom fillable PDF in this drawer.
        </div>
        <button type="button" class="btn-ghost" data-tpl-cat-upload="${spec.id}" style="padding:5px 11px;font-size:11px;font-weight:700" ${isUploadingHere ? 'disabled' : ''}>
          ${isUploadingHere ? '⏳ Uploading…' : '📤 Upload Custom Fillable PDF'}
        </button>
      </div>
      ${uploadedInDrawer.length ? uploadedInDrawer.map(renderUploadedPdfRowHtml).join('') : ''}
    </div>
  </div>`;
}

export function renderTemplatesShelfHtml(
  _caseData: CaseDetail,
  state: TemplatesShelfState,
): string {
  const templates = state.data?.templates || [];
  const grouped = new Map<MotionShelfCategoryId, LibraryTemplateItem[]>();
  for (const cat of TEXAS_MOTION_SHELF_CATEGORIES) grouped.set(cat.id, []);
  for (const tpl of templates) {
    const cid = normalizeToMotionCategory(tpl.category);
    grouped.get(cid)?.push(tpl);
  }

  const acrobatDetected = state.data?.acrobat_detected ?? false;
  const acrobatBadge = acrobatDetected
    ? `<span style="padding:3px 9px;border-radius:999px;font-size:10.5px;font-weight:800;background:rgba(34,197,94,.16);color:#86efac;border:1px solid rgba(34,197,94,.38)">📕 Adobe Acrobat Ready</span>`
    : `<span style="padding:3px 9px;border-radius:999px;font-size:10.5px;font-weight:800;background:rgba(212,168,79,.16);color:var(--brass-hi);border:1px solid rgba(212,168,79,.36)">📕 Opens Blank PDF in Acrobat</span>`;

  // OPTION B: When a specific 3D drawer was clicked, open ONLY that drawer's motion list
  if (state.activeDrawer) {
    const spec = TEXAS_MOTION_SHELF_CATEGORIES.find((c) => c.id === state.activeDrawer);
    if (spec) {
      return renderSingleDrawerHtml(spec, grouped.get(spec.id) || [], state, acrobatBadge);
    }
  }

  // Plaque Overview: All 6 Drawers (Left Cabinet: Drawers 1-4, Right Cabinet: Drawers 5-6)
  const overviewGrid = state.loading && !state.data
    ? `<div style="padding:26px;text-align:center;color:var(--muted);font-size:12.5px">Loading Filing Cabinets…</div>`
    : state.error
      ? `<div style="padding:14px;border-radius:10px;border:1px solid rgba(248,113,113,.45);background:rgba(248,113,113,.1);color:#fecaca;font-size:12px">${esc(state.error)}</div>`
      : `<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(420px,1fr));gap:11px">
          ${TEXAS_MOTION_SHELF_CATEGORIES.map((cat) => {
            const customCount = (grouped.get(cat.id) || []).length;
            return `<div data-tpl-open-drawer="${cat.id}" style="padding:13px 15px;border-radius:11px;border:1px solid rgba(212,168,79,.35);background:rgba(15,21,32,.94);cursor:pointer;display:flex;flex-direction:column;gap:8px;transition:border-color .15s">
              <div style="display:flex;align-items:center;justify-content:space-between;gap:8px">
                <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
                  <span style="padding:2px 8px;border-radius:999px;font-size:10px;font-weight:800;background:rgba(212,168,79,.2);color:var(--brass-hi);border:1px solid rgba(212,168,79,.42)">${esc(cat.stageBadge)}</span>
                  <span style="font-size:10.5px;color:var(--muted);font-weight:700">🗄️ ${esc(cat.cabinetSlotLabel)}</span>
                </div>
                <span style="font-size:11px;color:var(--brass-hi);font-weight:800">Open Drawer (${cat.motions.length}${customCount ? ` + ${customCount}` : ''}) →</span>
              </div>
              <div style="font-size:14.5px;font-weight:800;color:var(--ink)">${esc(cat.title)}</div>
              <div style="font-size:10.5px;color:var(--brass-hi)">${esc(cat.ruleSummary)}</div>
              <div style="display:flex;flex-wrap:wrap;gap:5px">
                ${cat.motions
                  .map(
                    (m) => `<span style="padding:2px 8px;border-radius:6px;font-size:10.5px;color:#cbd5e1;background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.08)">${esc(m.title)}</span>`,
                  )
                  .join('')}
              </div>
            </div>`;
          }).join('')}
        </div>`;

  return `<div style="display:flex;flex-direction:column;gap:12px">
    <div style="padding:10px 14px;border-radius:10px;border:1px solid rgba(212,168,79,.32);background:rgba(20,27,38,.86);display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap">
      <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
        ${acrobatBadge}
        <span style="font-size:11.5px;color:#cbd5e1">Left Cabinet: <strong>Stages 1–4</strong> · Right Cabinet: <strong>Stage 5 &amp; Companions</strong> · Click any drawer to pick a motion and open a blank PDF in Acrobat.</span>
      </div>
      <div style="display:flex;align-items:center;gap:6px">
        <button type="button" class="btn-ghost" data-tpl-voice-play="1" style="padding:3px 9px;font-size:11px">🔊 Replay Voice</button>
        <button type="button" class="btn-ghost" data-tpl-voice-stop="1" style="padding:3px 8px;font-size:11px">⏹ Stop</button>
      </div>
    </div>
    ${overviewGrid}
  </div>`;
}

export function wireTemplatesShelfHandlers(
  host: HTMLElement,
  caseData: CaseDetail,
  state: TemplatesShelfState,
  lang: LanguageCode,
  callbacks: {
    rerender: () => void;
    onDrawerChanged: (drawerId: MotionShelfCategoryId | null) => void;
    onCountChanged: (count: number) => void;
    toast: (msg: string) => void;
  },
): void {
  const activeSpec = state.activeDrawer
    ? TEXAS_MOTION_SHELF_CATEGORIES.find((c) => c.id === state.activeDrawer)
    : null;
  const shelfSpeech = activeSpec
    ? `${activeSpec.title}. Click Open Blank PDF in Acrobat next to any motion in this drawer to launch a fresh blank fillable Texas form directly in Adobe Acrobat.`
    : 'Motion Templates Filing Cabinets. All four drawers on the left cabinet hold Stages 1 through 4, and the top two drawers on the right cabinet hold Stage 5 and Companion Orders and Declarations. Click any drawer to choose a motion and open a blank fillable PDF in Adobe Acrobat.';

  host.querySelector<HTMLElement>('[data-tpl-voice-play]')?.addEventListener('click', () => {
    speakEduTextNow(shelfSpeech, lang);
  });
  host.querySelector<HTMLElement>('[data-tpl-voice-stop]')?.addEventListener('click', () => {
    stopEduVoice();
  });

  speakOnceOnFirstEncounter(
    caseData.id,
    state.activeDrawer ? `law_drawer:${state.activeDrawer}` : 'law_templates_shelf',
    shelfSpeech,
    lang,
  );

  if (!state.data && !state.loading) {
    state.loading = true;
    state.error = '';
    void listLibraryTemplates()
      .then((res) => {
        state.data = res;
        state.loading = false;
        callbacks.onCountChanged(res.templates.length);
        callbacks.rerender();
      })
      .catch((err) => {
        state.loading = false;
        state.error = err instanceof Error ? err.message : 'Could not load Filing Cabinets.';
        callbacks.rerender();
      });
  }

  // Switch between individual drawer view and all-6 overview
  host.querySelectorAll<HTMLElement>('[data-tpl-open-drawer]').forEach((el) => {
    el.addEventListener('click', () => {
      const target = (el.dataset.tplOpenDrawer || '') as MotionShelfCategoryId | '';
      state.activeDrawer = target || null;
      callbacks.onDrawerChanged(state.activeDrawer);
      callbacks.rerender();
    });
  });

  // Launch a fresh BLANK fillable PDF for any of the 23 Texas motions straight into Adobe Acrobat
  host.querySelectorAll<HTMLButtonElement>('[data-motion-open-acrobat]').forEach((btn) => {
    btn.onclick = async () => {
      const mid = btn.dataset.motionOpenAcrobat || '';
      const fname = btn.dataset.motionFname || 'TX_Blank_Motion.pdf';
      if (!mid) return;
      const orig = btn.textContent || '📕 Open Blank PDF in Acrobat';
      btn.disabled = true;
      btn.textContent = '⏳ Opening Acrobat…';
      try {
        const res = await openBlankMotionInAcrobat(mid);
        if (res.opened) {
          callbacks.toast(`Opened blank fillable PDF in ${res.launcher_label}.`);
        } else {
          await downloadBlankMotionPdf(mid, res.filename || fname);
          callbacks.toast('Downloaded blank fillable PDF — double-click to fill in Adobe Acrobat.');
        }
      } catch (err) {
        callbacks.toast(err instanceof Error ? err.message : 'Could not launch blank PDF in Acrobat.');
      } finally {
        btn.disabled = false;
        btn.textContent = orig;
      }
    };
  });

  host.querySelectorAll<HTMLButtonElement>('[data-motion-download]').forEach((btn) => {
    btn.onclick = async () => {
      const mid = btn.dataset.motionDownload || '';
      const fname = btn.dataset.motionFname || 'TX_Blank_Motion.pdf';
      if (!mid) return;
      try {
        const saved = await downloadBlankMotionPdf(mid, fname);
        callbacks.toast(`Downloaded blank fillable PDF: ${saved}`);
      } catch (err) {
        callbacks.toast(err instanceof Error ? err.message : 'Download failed.');
      }
    };
  });

  // Custom PDF uploads inside a drawer
  const fileInput = host.querySelector<HTMLInputElement>('#tpl-cat-file-input');

  const uploadFilesToCategory = async (files: FileList | File[], category: MotionShelfCategoryId) => {
    const arr = Array.from(files || []).filter(
      (f) => f.name.toLowerCase().endsWith('.pdf') || f.type === 'application/pdf',
    );
    if (arr.length === 0) {
      callbacks.toast('Please choose one or more fillable .pdf files.');
      return;
    }
    state.uploadingCategory = category;
    callbacks.rerender();
    let okCount = 0;
    let fillableTotal = 0;
    try {
      for (const f of arr) {
        const res = await uploadLibraryTemplatePdf(f, { category });
        okCount += 1;
        fillableTotal += res.template.fillable_field_count || 0;
      }
      const fresh = await listLibraryTemplates();
      state.data = fresh;
      callbacks.onCountChanged(fresh.templates.length);
      callbacks.toast(
        okCount === 1
          ? `Filed custom PDF into drawer (${fillableTotal} interactive Acrobat fields detected).`
          : `Filed ${okCount} PDFs into drawer (${fillableTotal} total Acrobat fields detected).`,
      );
    } catch (err) {
      callbacks.toast(err instanceof Error ? err.message : 'PDF upload failed.');
    } finally {
      state.uploadingCategory = null;
      callbacks.rerender();
    }
  };

  host.querySelectorAll<HTMLElement>('[data-tpl-cat-upload]').forEach((el) => {
    el.addEventListener('click', (e) => {
      e.stopPropagation();
      state.pendingUploadCategory = (el.dataset.tplCatUpload as MotionShelfCategoryId) || 'early_threshold';
      fileInput?.click();
    });
  });

  host.querySelectorAll<HTMLElement>('[data-tpl-cat-drop]').forEach((box) => {
    const catId = (box.dataset.tplCatDrop as MotionShelfCategoryId) || 'early_threshold';
    box.addEventListener('dragover', (e) => {
      e.preventDefault();
      box.style.borderColor = '#4ade80';
    });
    box.addEventListener('dragleave', () => {
      box.style.borderColor = 'rgba(212,168,79,.45)';
    });
    box.addEventListener('drop', (e) => {
      e.preventDefault();
      box.style.borderColor = 'rgba(212,168,79,.45)';
      if (e.dataTransfer?.files?.length) {
        void uploadFilesToCategory(e.dataTransfer.files, catId);
      }
    });
  });

  fileInput?.addEventListener('change', () => {
    if (fileInput.files?.length) {
      void uploadFilesToCategory(fileInput.files, state.pendingUploadCategory);
      fileInput.value = '';
    }
  });

  host.querySelectorAll<HTMLButtonElement>('[data-tpl-open-acrobat]').forEach((btn) => {
    btn.onclick = async () => {
      const tid = btn.dataset.tplOpenAcrobat || '';
      if (!tid) return;
      const orig = btn.textContent || '📕 Open Blank in Acrobat';
      btn.disabled = true;
      btn.textContent = '⏳ Opening Acrobat…';
      try {
        const res = await openLibraryTemplateInAcrobat(tid, {
          caseId: caseData.id,
          prefillFromCase: false,
        });
        if (res.opened) {
          callbacks.toast(`Opened blank copy in ${res.launcher_label}.`);
        } else {
          await downloadLibraryTemplatePdf(tid, `${tid}.pdf`, { prefill: false });
          callbacks.toast('Downloaded blank PDF — double-click to fill in Adobe Acrobat.');
        }
      } catch (err) {
        callbacks.toast(err instanceof Error ? err.message : 'Could not launch PDF in Acrobat.');
      } finally {
        btn.disabled = false;
        btn.textContent = orig;
      }
    };
  });

  host.querySelectorAll<HTMLButtonElement>('[data-tpl-download]').forEach((btn) => {
    btn.onclick = async () => {
      const tid = btn.dataset.tplDownload || '';
      const fname = btn.dataset.tplFname || 'template.pdf';
      if (!tid) return;
      try {
        const saved = await downloadLibraryTemplatePdf(tid, fname, { prefill: false });
        callbacks.toast(`Downloaded ${saved} for Adobe Acrobat.`);
      } catch (err) {
        callbacks.toast(err instanceof Error ? err.message : 'Download failed.');
      }
    };
  });

  host.querySelectorAll<HTMLButtonElement>('[data-tpl-preview]').forEach((btn) => {
    btn.onclick = async () => {
      const tid = btn.dataset.tplPreview || '';
      const fname = btn.dataset.tplFname || 'template.pdf';
      if (!tid) return;
      try {
        await downloadLibraryTemplatePdf(tid, fname, { prefill: false, inline: true });
      } catch (err) {
        callbacks.toast(err instanceof Error ? err.message : 'Could not preview PDF.');
      }
    };
  });

  host.querySelectorAll<HTMLButtonElement>('[data-tpl-delete]').forEach((btn) => {
    btn.onclick = async () => {
      const tid = btn.dataset.tplDelete || '';
      if (!tid) return;
      try {
        await deleteLibraryTemplatePdf(tid);
        const fresh = await listLibraryTemplates();
        state.data = fresh;
        callbacks.onCountChanged(fresh.templates.length);
        callbacks.toast('Removed custom PDF from drawer.');
        callbacks.rerender();
      } catch (err) {
        callbacks.toast(err instanceof Error ? err.message : 'Could not delete template.');
      }
    };
  });
}
