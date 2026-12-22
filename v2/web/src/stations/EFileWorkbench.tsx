import { useEffect, useState } from "react";
import { api, ApiError, type CriminalSummaryData, type EvictionSummaryData, type PreflightScanResult, type S08Data } from "../api";
import { DropZone } from "../input/cards";
import { useUi } from "../store";
import { MunicipalTicketWorkbench } from "./MunicipalTicketWorkbench";

interface PacketDoc {
  tab: string;
  title: string;
  rule: string;
  pdfUrl: string;
  isLead?: boolean;
}

const FILING_CODES_PLAINTIFF = [
  "Original Petition — Civil (New Case)",
  "Small Claims Petition (Justice Court)",
  "Debt Claim Petition (Justice Court)",
];

const FILING_CODES_DEFENDANT = [
  "Answer / Original Answer",
  "Original Answer with Counterclaim",
];

const FILING_CODES_FAMILY_PLAINTIFF = [
  "Original Petition for Divorce",
  "Original Petition in SAPCR (Custody / Support)",
  "Application for TRO / Temporary Orders",
];

const FILING_CODES_FAMILY_DEFENDANT = [
  "Respondent's Original Answer — Family",
  "Original Answer & Counterpetition — Family",
];

const FILING_CODES_EVICTION_LANDLORD = [
  "Original Petition — Eviction (Forcible Detainer · TRCP 510)",
];

const FILING_CODES_EVICTION_TENANT = [
  "Tenant's Original Answer — Eviction (TRCP 510)",
  "5-Day Eviction Appeal Bond / Statement of Inability (TRCP 510.19)",
  "Repair & Remedy Petition (TRCP 509) / Writ of Reentry (§ 92.009)",
];

function resolveFilingCodeOptions(opts: {
  isBc: boolean;
  isFamily: boolean;
  isEviction: boolean;
  isDef: boolean;
  isJp: boolean;
  evictionSub: string;
  familySub: string;
}): string[] {
  if (opts.isBc) {
    return opts.isDef ? FILING_CODES_BC_DEFENDANT : FILING_CODES_BC_PLAINTIFF;
  }
  if (opts.isFamily) {
    if (opts.isDef) return FILING_CODES_FAMILY_DEFENDANT;
    if (opts.familySub === "sapcr") return [FILING_CODES_FAMILY_PLAINTIFF[1]];
    if (opts.familySub === "tro_po") return [FILING_CODES_FAMILY_PLAINTIFF[2]];
    return [FILING_CODES_FAMILY_PLAINTIFF[0]];
  }
  if (opts.isEviction) {
    if (opts.evictionSub === "landlord_eviction" || opts.evictionSub === "squatter") {
      return FILING_CODES_EVICTION_LANDLORD;
    }
    if (opts.evictionSub === "eviction_appeal") return [FILING_CODES_EVICTION_TENANT[1]];
    if (opts.evictionSub === "repair_lockout") return [FILING_CODES_EVICTION_TENANT[2]];
    return [FILING_CODES_EVICTION_TENANT[0]];
  }
  if (opts.isDef) return FILING_CODES_DEFENDANT;
  return opts.isJp ? [FILING_CODES_PLAINTIFF[1], FILING_CODES_PLAINTIFF[2]] : [FILING_CODES_PLAINTIFF[0]];
}

const FILING_CODES_BC_PLAINTIFF = [
  "Notice of Civil Claim (Form 1 — Rule 3-1)",
  "List of Documents (Form 22 — Rule 7-1)",
  "Notice of Application (Form 32 — Rule 8-1)",
];

const FILING_CODES_BC_DEFENDANT = [
  "Response to Civil Claim (Form 2 — Rule 3-3)",
  "Counterclaim (Form 3 — Rule 3-4)",
  "Application Response (Form 33 — Rule 8-1)",
];

/**
 * Room 2 Desk Computer — Literal Texas Clerk's Window & Live Scanner Inspection Counter.
 * - Left Side: Her filing packet stacked in Texas filing order with Bates-style tabs + live Scanner Bar.
 * - Right Side: Vertical eFileTexas rail (Filing Code -> Fee/Waiver -> Service -> Preflight -> Submit -> Receipt),
 *   pre-answered from SQLite and 1-tap editable, zero redundant typing.
 * - Strictly Non-UPL (Tex. Gov't Code § 81.101(c)): Blank fillable PDFs + real page/line recomputation.
 */
export function EFileWorkbench(props: {
  initialTab?: "preflight" | "support" | "submit";
  onOpenKiosk?: () => void;
  onNextStep?: () => void;
} = {}) {
  const { caseData, setCase, bumpGate, gateTick } = useUi();
  const [s08, setS08] = useState<S08Data | null>(null);
  const [ledgerTotal, setLedgerTotal] = useState<number | null>(null);
  const [plaintiffClaimCtx, setPlaintiffClaimCtx] = useState<number>(0);
  const [offersExcluded, setOffersExcluded] = useState<number>(0);
  const [totalMismatch, setTotalMismatch] = useState<boolean>(false);
  const [mismatchDetail, setMismatchDetail] = useState<string>("");
  const [feeMode, setFeeMode] = useState<"pay_fee" | "fee_waiver">("pay_fee");
  const [serviceMethod, setServiceMethod] = useState<"constable" | "process_server" | "eservice">("constable");
  const [filingCode, setFilingCode] = useState("");
  const [scan, setScan] = useState<PreflightScanResult | null>(null);
  const [scanStep, setScanStep] = useState<number>(0);
  const [scanning, setScanning] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [notice, setNotice] = useState("");
  const [criminalSummary, setCriminalSummary] = useState<CriminalSummaryData | null>(null);
  const [evictionSummary, setEvictionSummary] = useState<EvictionSummaryData | null>(null);
  const [packetListOpen, setPacketListOpen] = useState(false);
  const [guidedOpen, setGuidedOpen] = useState(false);
  const [guidedWindow, setGuidedWindow] = useState("Next Available");
  const [guidedEmail, setGuidedEmail] = useState("");
  const [guidedHasAcct, setGuidedHasAcct] = useState(false);
  const [guidedNote, setGuidedNote] = useState("");
  const [guidedBusy, setGuidedBusy] = useState(false);
  const [guidedRef, setGuidedRef] = useState("");

  const id = caseData?.id ?? "";
  const isDef = caseData?.role === "defendant";
  const tier = (caseData?.court_tier || "").toLowerCase();
  const isJp = tier === "jp";

  useEffect(() => {
    if (!id) return;
    api.getS08(id).then((d) => {
      setS08(d);
      if (d.has_waiver) setFeeMode("fee_waiver");
      if (d.preflight_scan && !scanning) {
        setScan(d.preflight_scan);
        setScanStep(d.preflight_scan.checks.length);
      }
    }).catch(() => null);
    if ((caseData?.track || "civil") === "criminal") {
      api.getCriminalSummary(id).then(setCriminalSummary).catch(() => null);
    } else if ((caseData?.track || "civil") === "eviction") {
      api.getEvictionSummary(id).then(setEvictionSummary).catch(() => null);
    }
    api.getTruth(id).then((t) => {
      if (t?.money) {
        setLedgerTotal(Number(t.money.claimed_total || 0));
        setPlaintiffClaimCtx(Number(t.money.plaintiff_claim_context || 0));
        setOffersExcluded(Number(t.money.offer_total_excluded || 0));
        setTotalMismatch(Boolean(t.money.total_mismatch));
        setMismatchDetail(t.money.mismatch_detail || "");
      }
    }).catch(() => null);
  }, [id, gateTick]);

  useEffect(() => {
    const trk = (caseData?.track || "civil").toLowerCase();
    const isBcJur = ((caseData as { jurisdiction?: string } | null)?.jurisdiction || "TX").toUpperCase() === "BC";
    const isEv = trk === "eviction";
    const isFam = trk === "family";
    const evSubRaw = (evictionSummary?.subtrack || (isDef ? "tenant_defense" : "landlord_eviction")).toLowerCase();
    const evSub = evSubRaw === "tenant_defense" && caseData?.posture === "judgment" ? "eviction_appeal" : evSubRaw;
    const famSub = (caseData?.family_subtrack || "divorce").toLowerCase();
    const validList = resolveFilingCodeOptions({
      isBc: isBcJur,
      isFamily: isFam,
      isEviction: isEv,
      isDef,
      isJp,
      evictionSub: evSub,
      familySub: famSub,
    });

    if (!filingCode || !validList.includes(filingCode)) {
      setFilingCode(validList[0]);
    }
    if (isDef) {
      setServiceMethod("eservice");
    } else if (isEv && !isBcJur) {
      setServiceMethod("constable");
    }
  }, [isDef, isJp, filingCode, caseData?.track, caseData?.family_subtrack, caseData, evictionSummary?.subtrack]);

  if (!caseData) return null;
  if ((caseData.track || "civil") === "municipal") {
    return <MunicipalTicketWorkbench />;
  }

  const isBc = ((caseData as { jurisdiction?: string })?.jurisdiction || "TX").toUpperCase() === "BC";
  const isFamilyTrack = (caseData.track || "civil") === "family";
  const isCriminalTrack = (caseData.track || "civil") === "criminal";
  const isEvictionTrack = (caseData.track || "civil") === "eviction";
  const familySub = (caseData.family_subtrack || "divorce").toLowerCase();
  const criminalSub = (criminalSummary?.subtrack || "expunction").toLowerCase();
  const evictionSub = (evictionSummary?.subtrack || "landlord_eviction").toLowerCase();

  const alreadyFiled =
    Boolean(caseData.cause_number) ||
    s08?.filing_status === "filed" ||
    ["filed", "served", "answered", "discovery", "mediation", "trial", "post_judgment"].includes(caseData.posture || "");

  const packetDocs: PacketDoc[] = isBc
    ? isDef
      ? [
          { tab: "PKT-01", title: "Form 2: Response to Civil Claim (Drafting Worksheet)", rule: "BCSC Rule 3-3 (21d)", pdfUrl: "/api/v2/library42/bc_02_response_to_civil_claim/pdf", isLead: true },
          { tab: "PKT-02", title: "Form 3: Counterclaim (Optional — if asserted)", rule: "BCSC Rule 3-4", pdfUrl: "/api/v2/library42/bc_03_counterclaim/pdf" },
        ]
      : [
          { tab: "PKT-01", title: "Form 1: Notice of Civil Claim (Drafting Worksheet)", rule: "BCSC Rule 3-1", pdfUrl: "/api/v2/library42/bc_01_notice_of_civil_claim/pdf", isLead: true },
          { tab: "PKT-02", title: "Form 15: Affidavit of Personal Service (After Service)", rule: "BCSC Rule 4-6", pdfUrl: "/api/v2/library42/bc_04_affidavit_personal_service/pdf" },
        ]
    : isFamilyTrack
      ? isDef
        ? [
            { tab: "PKT-01", title: "Respondent's Original Answer — Family (Lead)", rule: "TRCP 92; TRCP 194.2(c)", pdfUrl: "/api/v2/library42/tx_fam_04_respondents_original_answer_family/pdf", isLead: true },
            { tab: "PKT-02", title: "Financial Information Statement (30d Disclosures)", rule: "TRCP 194.2(c); § 154.062", pdfUrl: "/api/v2/library42/tx_fam_05_financial_info_statement/pdf" },
            { tab: "PKT-03", title: "Certificate of Service", rule: "TRCP 21a", pdfUrl: "/api/v2/library42/tx_13_certificate_of_service/pdf" },
            ...(feeMode === "fee_waiver"
              ? [{ tab: "PKT-04", title: "Statement of Inability to Afford Costs", rule: "TRCP 145", pdfUrl: "/api/v2/library42/tx_04_statement_of_inability/pdf" }]
              : []),
          ]
        : [
            familySub === "tro_po"
              ? { tab: "PKT-01", title: "Application for TRO & Temporary Orders (Lead)", rule: "TRCP 680; §§ 6.501, 105.001", pdfUrl: "/api/v2/library42/tx_fam_07_tro_application_affidavit/pdf", isLead: true }
              : familySub === "sapcr"
                ? { tab: "PKT-01", title: "Original Petition in SAPCR — Custody/Support (Lead)", rule: "Tex. Fam. Code §§ 102.008, 152.201", pdfUrl: "/api/v2/library42/tx_fam_02_original_petition_sapcr/pdf", isLead: true }
                : { tab: "PKT-01", title: "Original Petition for Divorce (Lead)", rule: "Tex. Fam. Code §§ 6.301, 6.402", pdfUrl: "/api/v2/library42/tx_fam_01_original_petition_divorce/pdf", isLead: true },
            ...(familySub === "tro_po"
              ? [{ tab: "PKT-02", title: "Proposed Ex Parte TRO & Order Setting Hearing", rule: "TRCP 680; §§ 6.501, 6.503", pdfUrl: "/api/v2/library42/tx_fam_12_proposed_tro_order/pdf" }]
              : []),
            { tab: familySub === "tro_po" ? "PKT-03" : "PKT-02", title: "Civil Case Information Sheet (CIS)", rule: "TRCP 78a", pdfUrl: "/api/v2/library42/tx_02_civil_case_info_sheet/pdf" },
            { tab: familySub === "tro_po" ? "PKT-04" : "PKT-03", title: "BVS Form VS-165, Standing Orders & IWO Checklist", rule: "§§ 108.008, 158.001", pdfUrl: "/api/v2/library42/tx_fam_08_bvs_vs165_checklist/pdf" },
            { tab: familySub === "tro_po" ? "PKT-05" : "PKT-04", title: "Waiver of Service (Sign ONLY After Filing)", rule: "Tex. Fam. Code § 6.4035", pdfUrl: "/api/v2/library42/tx_fam_03_waiver_of_service/pdf" },
            ...(familySub !== "tro_po"
              ? [{ tab: "PKT-05", title: "Proposed Final Decree / Order & Prove-Up Summary", rule: "Tex. Fam. Code §§ 6.702, 154.125", pdfUrl: "/api/v2/library42/tx_fam_06_final_decree_proveup_checklist/pdf" }]
              : []),
            ...(feeMode === "fee_waiver"
              ? [{ tab: "PKT-06", title: "Statement of Inability to Afford Costs", rule: "TRCP 145", pdfUrl: "/api/v2/library42/tx_04_statement_of_inability/pdf" }]
              : []),
          ]
    : isEvictionTrack
      ? evictionSub === "tenant_defense" && caseData.posture === "judgment"
        ? [
            { tab: "PKT-01", title: "5-Day Sworn Eviction Appeal & Rent Registry (Lead)", rule: "TRCP 510.19 (Strict 5 Days)", pdfUrl: "/api/v2/library42/tx_evict_04_eviction_appeal_5day/pdf", isLead: true },
            { tab: "PKT-02", title: "Statement of Inability (Pauper's Appeal Waiver)", rule: "TRCP 145 & TRCP 510.19", pdfUrl: "/api/v2/library42/tx_04_statement_of_inability/pdf" },
            { tab: "PKT-03", title: "Certificate of Service on Landlord", rule: "TRCP 21a", pdfUrl: "/api/v2/library42/tx_13_certificate_of_service/pdf" },
          ]
        : evictionSub === "tenant_defense"
          ? [
              { tab: "PKT-01", title: "Tenant's Eviction Answer & Statutory Defenses (Lead)", rule: "TRCP 510 (eff. Jan 1, 2026); Prop. Code §§ 24.005, 92.331", pdfUrl: "/api/v2/library42/tx_evict_03_tenant_eviction_answer/pdf", isLead: true },
              { tab: "PKT-02", title: "Certificate of Service on Landlord", rule: "TRCP 21a", pdfUrl: "/api/v2/library42/tx_13_certificate_of_service/pdf" },
              { tab: "PKT-03", title: "5-Day Eviction Appeal Bond / Statement of Inability (Backup)", rule: "TRCP 510.19 (Strict 5 Days)", pdfUrl: "/api/v2/library42/tx_evict_04_eviction_appeal_5day/pdf" },
              { tab: "PKT-04", title: "Statement of Inability (Fee Waiver)", rule: "TRCP 145", pdfUrl: "/api/v2/library42/tx_04_statement_of_inability/pdf" },
            ]
        : evictionSub === "repair_remedy"
          ? [
              { tab: "PKT-01", title: "Tenant's Petition for Repair & Remedy (Lead)", rule: "Tex. Prop. Code § 92.056; TRCP 509.2", pdfUrl: "/api/v2/library42/tx_evict_05_repair_remedy_petition/pdf", isLead: true },
              { tab: "PKT-02", title: "Request for Citation (Constable Service)", rule: "TRCP 509.4", pdfUrl: "/api/v2/library42/tx_03_request_for_citation/pdf" },
              { tab: "PKT-03", title: "Proposed Order for Repair & Remedy", rule: "Tex. Prop. Code § 92.0563", pdfUrl: "/api/v2/library42/tx_16_proposed_order/pdf" },
            ]
          : evictionSub === "lockout_deposit" && String(evictionSummary?.meta?.lockout_kind || "") === "deposit"
            ? [
                { tab: "PKT-01", title: "30-Day Security Deposit Demand & Forwarding Address (Pre-Suit)", rule: "Tex. Prop. Code §§ 92.103, 92.107, 92.109", pdfUrl: "/api/v2/library42/tx_evict_12_security_deposit_demand_92_103/pdf" },
                { tab: "PKT-02", title: "JP Small Claims Original Petition (Lead)", rule: "TRCP 502.2; Tex. Prop. Code § 92.109", pdfUrl: "/api/v2/library42/tx_01_original_petition/pdf", isLead: true },
                { tab: "PKT-03", title: "Request for Citation (Constable Service)", rule: "TRCP 501.1", pdfUrl: "/api/v2/library42/tx_03_request_for_citation/pdf" },
              ]
          : evictionSub === "lockout_deposit"
            ? [
                { tab: "PKT-01", title: "Sworn Application for Writ of Reentry (Lockout — Lead)", rule: "Tex. Prop. Code §§ 92.0081, 92.009", pdfUrl: "/api/v2/library42/tx_evict_06_writ_of_reentry_lockout/pdf", isLead: true },
                { tab: "PKT-02", title: "Proposed Ex Parte Writ of Reentry (Judge Signature)", rule: "Tex. Prop. Code § 92.009(c)-(e)", pdfUrl: "/api/v2/library42/tx_evict_07_proposed_writ_of_reentry/pdf" },
              ]
            : [
                { tab: "PKT-01", title: "Statutory 3-Day Notice to Vacate (Pre-Suit)", rule: "Tex. Prop. Code § 24.005", pdfUrl: "/api/v2/library42/tx_evict_01_notice_to_vacate_3day/pdf" },
                { tab: "PKT-02", title: "Original Petition for Eviction (Lead)", rule: "TRCP 510 (eff. Jan 1, 2026); 50 U.S.C. § 3931", pdfUrl: "/api/v2/library42/tx_evict_02_eviction_petition_510/pdf", isLead: true },
                { tab: "PKT-03", title: "SCRA Military Status Affidavit (Required Before Default)", rule: "50 U.S.C. § 3931", pdfUrl: "/api/v2/library42/tx_10_military_status_affidavit/pdf" },
                { tab: "PKT-04", title: "Certificate of Last Known Mailing Address (Required Before Default)", rule: "TRCP 239a & TRCP 503.1(d)", pdfUrl: "/api/v2/library42/tx_09_cert_last_known_address/pdf" },
                { tab: "PKT-05", title: "Request for Eviction Citation (Constable Service)", rule: "TRCP 510.8 (eff. Jan 1, 2026)", pdfUrl: "/api/v2/library42/tx_03_request_for_citation/pdf" },
                { tab: "PKT-06", title: "Proposed Eviction Judgment", rule: "TRCP 510 (eff. Jan 1, 2026)", pdfUrl: "/api/v2/library42/tx_17_proposed_judgment/pdf" },
              ]
    : isCriminalTrack
      ? criminalSub === "nondisclosure"
        ? [
            { tab: "PKT-01", title: "Petition for Order of Nondisclosure (Lead)", rule: "Tex. Gov't Code Ch. 411, Subch. E-1", pdfUrl: "/api/v2/library42/tx_crim_03_petition_for_nondisclosure/pdf", isLead: true },
            { tab: "PKT-02", title: "Proposed Order of Nondisclosure", rule: "Tex. Gov't Code § 411.075", pdfUrl: "/api/v2/library42/tx_crim_04_order_of_nondisclosure/pdf" },
            { tab: "PKT-03", title: "Notice of Hearing on Nondisclosure", rule: "Tex. Gov't Code § 411.0745(e)", pdfUrl: "/api/v2/library42/tx_15_notice_of_hearing/pdf" },
            ...(feeMode === "fee_waiver"
              ? [{ tab: "PKT-04", title: "Statement of Inability to Afford Costs", rule: "TRCP 145", pdfUrl: "/api/v2/library42/tx_04_statement_of_inability/pdf" }]
              : []),
          ]
        : criminalSub === "defense_prep"
          ? [
              { tab: "PKT-01", title: "Affidavit of Indigency & Request for Appointed Counsel (Lead)", rule: "U.S. Const. Amend. VI; CCP Art. 26.04", pdfUrl: "/api/v2/library42/tx_crim_05_affidavit_of_indigency_counsel/pdf", isLead: true },
              { tab: "PKT-02", title: "15-Day DWI ALR License Hearing Request (DPS)", rule: "Tex. Transp. Code §§ 724.041, 524.031", pdfUrl: "/api/v2/library42/tx_crim_06_alr_hearing_request/pdf" },
              { tab: "PKT-03", title: "Michael Morton Act Discovery Request", rule: "Tex. Code Crim. Proc. Art. 39.14", pdfUrl: "/api/v2/library42/tx_crim_07_discovery_request_3914/pdf" },
            ]
          : criminalSub === "code_cure"
            ? [
                { tab: "PKT-01", title: "Municipal Code Compliance Proof & Dismissal Request (Lead)", rule: "Tex. Code Crim. Proc. Ch. 45A", pdfUrl: "/api/v2/library42/tx_crim_08_code_compliance_dismissal/pdf", isLead: true },
              ]
            : [
                { tab: "PKT-01", title: "Petition for Expunction of Criminal Records (Lead)", rule: "Tex. Code Crim. Proc. Ch. 55A (District Court)", pdfUrl: "/api/v2/library42/tx_crim_01_petition_for_expunction/pdf", isLead: true },
                { tab: "PKT-02", title: "Proposed Order of Expunction", rule: "Tex. Code Crim. Proc. Art. 55A.254", pdfUrl: "/api/v2/library42/tx_crim_02_order_of_expunction/pdf" },
                { tab: "PKT-03", title: "Civil Case Information Sheet (CIS)", rule: "TRCP 78a", pdfUrl: "/api/v2/library42/tx_02_civil_case_info_sheet/pdf" },
                { tab: "PKT-04", title: "Notice of Hearing & Respondent Agency Service List (30d)", rule: "Tex. Code Crim. Proc. Art. 55A.253", pdfUrl: "/api/v2/library42/tx_crim_09_expunction_notice_agency_list/pdf" },
                ...(feeMode === "fee_waiver"
                  ? [{ tab: "PKT-05", title: "Statement of Inability to Afford Costs", rule: "TRCP 145", pdfUrl: "/api/v2/library42/tx_04_statement_of_inability/pdf" }]
                  : []),
              ]
    : isDef
    ? [
        { tab: "PKT-01", title: "Original Answer (Lead Document)", rule: "TRCP 92–94", pdfUrl: "/api/v2/library42/tx_05_original_answer/pdf", isLead: true },
        { tab: "PKT-02", title: "Certificate of Service", rule: "TRCP 21a", pdfUrl: "/api/v2/library42/tx_13_certificate_of_service/pdf" },
        ...(feeMode === "fee_waiver"
          ? [{ tab: "PKT-03", title: "Statement of Inability to Afford Costs", rule: "TRCP 145", pdfUrl: "/api/v2/library42/tx_04_statement_of_inability/pdf" }]
          : []),
      ]
    : [
        { tab: "PKT-01", title: "Original Petition (Lead Document)", rule: isJp ? "TRCP 502.2" : "TRCP 47 & 79", pdfUrl: "/api/v2/library42/tx_01_original_petition/pdf", isLead: true },
        ...(!isJp
          ? [{ tab: "PKT-02", title: "Civil Case Information Sheet (CIS)", rule: "TRCP 78a", pdfUrl: "/api/v2/library42/tx_02_civil_case_info_sheet/pdf" }]
          : []),
        { tab: isJp ? "PKT-02" : "PKT-03", title: "Request for Citation / Service", rule: isJp ? "TRCP 501.1" : "TRCP 99", pdfUrl: "/api/v2/library42/tx_03_request_for_citation/pdf" },
        ...(feeMode === "fee_waiver"
          ? [{ tab: isJp ? "PKT-03" : "PKT-04", title: "Statement of Inability to Afford Costs", rule: "TRCP 145", pdfUrl: "/api/v2/library42/tx_04_statement_of_inability/pdf" }]
          : []),
      ];

  const switchTier = async (nextTier: "jp" | "county" | "district" | "business" | "crt" | "small_claims" | "supreme") => {
    if (nextTier === tier) return;
    setBusy(true);
    setErr("");
    try {
      const updated = await api.saveS01(id, { court_tier: nextTier, unlock_prep: true });
      setCase(updated);
      if (!isDef && !isBc) {
        setFilingCode(nextTier === "jp" ? FILING_CODES_PLAINTIFF[1] : FILING_CODES_PLAINTIFF[0]);
      }
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not switch court tier.");
    } finally {
      setBusy(false);
    }
  };

  const toggleFeeMode = async (mode: "pay_fee" | "fee_waiver") => {
    setFeeMode(mode);
    try {
      await api.putS07(id, { fee_path: mode });
      bumpGate();
    } catch {
      // non-fatal if S07 not yet unlocked
    }
  };

  const runLiveScanner = async (file: File) => {
    setBusy(true);
    setScanning(true);
    setScanStep(0);
    setErr("");
    setNotice("");
    try {
      const result = await api.inspectPreflight(id, file, filingCode);
      setScan(result);
      // Step the physical scanner bar visibly through each real check, halting on the first failure
      for (let i = 0; i < result.checks.length; i++) {
        setScanStep(i + 1);
        await new Promise((r) => setTimeout(r, 170));
        if (!result.checks[i].passed) break;
      }
      bumpGate();
      if (result.ready) {
        setNotice(
          isBc
            ? "✓ EARNED STAMP — All BC Supreme Court / CSO checks passed real recomputation."
            : "✓ EARNED STAMP — All 6 Texas eFileTexas checks passed real recomputation.",
        );
      } else if (result.halted_on) {
        const h = result.halted_on;
        setNotice(
          `⛔ Scanner halted on "${h.label}"${h.page ? ` (Page ${h.page}${h.line ? `, Line ${h.line}` : ""})` : ""} — fix and re-scan.`,
        );
      }
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not inspect that PDF.");
    } finally {
      setScanning(false);
      setBusy(false);
    }
  };

  const handleReceiptUpload = async (file: File) => {
    setBusy(true);
    setErr("");
    setNotice("");
    try {
      const d8 = await api.uploadS08Receipt(id, file);
      setS08(d8);
      const refreshed = await api.getCase(id).catch(() => null);
      if (refreshed) setCase(refreshed);
      bumpGate();
      setNotice(d8.notice || "✓ File-stamped receipt recorded — Stage 4 is now green.");
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not upload file-stamped receipt.");
    } finally {
      setBusy(false);
    }
  };

  const docReady = Boolean(scan?.ready);
  const canProceedToService = (docReady || alreadyFiled) && caseData.unlocked.includes("S09");
  const codeOptions = resolveFilingCodeOptions({
    isBc,
    isFamily: isFamilyTrack,
    isEviction: isEvictionTrack,
    isDef,
    isJp,
    evictionSub: evictionSub === "tenant_defense" && caseData.posture === "judgment" ? "eviction_appeal" : evictionSub,
    familySub: (caseData.family_subtrack || "divorce").toLowerCase(),
  });

  const ledgerAmt = ledgerTotal ?? 0;
  const isFamily = (caseData.track || "civil") === "family";
  const jpLockedByFamily = !isBc && isFamily;
  const jpLockedByLedger = !isBc && !isDef && ledgerAmt > 20000;
  const jpLocked = jpLockedByFamily || jpLockedByLedger;
  const countyLockedByLedger = !isBc && !isDef && !isFamily && ledgerAmt > 250000;
  const countyOver250k = countyLockedByLedger && tier === "county";
  const crtLockedByLedger = isBc && !isDef && ledgerAmt > 5000;
  const smallClaimsLockedByLedger = isBc && !isDef && ledgerAmt > 35000;
  const hasTierChosen = Boolean((caseData.court_tier || "").trim());
  const tierInvalidForDeparture =
    !hasTierChosen ||
    (jpLocked && isJp) ||
    (countyLockedByLedger && tier === "county") ||
    (crtLockedByLedger && tier === "crt") ||
    (smallClaimsLockedByLedger && tier === "small_claims");
  const trcp47Band =
    !isBc && !isFamily && !isCriminalTrack && !isJp && ledgerAmt > 0
      ? ledgerAmt > 1_000_000
        ? "TRCP 47(c)(4) · Over $1,000,000 (Level 2/3 Discovery)"
        : ledgerAmt > 250_000
          ? "TRCP 47(c)(3) · Over $250,000 to $1,000,000 (Level 2 Discovery)"
          : "TRCP 47(c)(1) · $250,000 or less (Level 1 Expedited)"
      : null;

  const effectiveSvcParam = isBc && serviceMethod === "constable" ? "personal_service" : serviceMethod;
  const preFilledZipHref = `/api/v2/cases/${id}/stations/S08/departure-packet.zip?filing_code=${encodeURIComponent(
    filingCode,
  )}&fee_mode=${encodeURIComponent(feeMode)}&service_method=${encodeURIComponent(effectiveSvcParam)}`;
  const blankZipHref = `${preFilledZipHref}&blank=1`;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      {/* Clerk Window Counter Top Bar */}
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 10,
          padding: "10px 14px",
          borderRadius: 10,
          background: "linear-gradient(90deg, rgba(31,58,95,0.42), rgba(44,33,23,0.55))",
          border: "1px solid rgba(212,168,67,0.45)",
        }}
      >
        <div>
          <div style={{ fontSize: 13, fontWeight: 800, color: "#f2c14e", letterSpacing: 0.6 }}>
            🏛️ CLERK&apos;S WINDOW COUNTER ·{" "}
            {isBc
              ? isDef
                ? "DEFENDANT RESPONSE PACKET (FORM 2)"
                : "PLAINTIFF NOTICE OF CIVIL CLAIM PACKET (FORM 1)"
              : isFamily
                ? isDef
                  ? "RESPONDENT FAMILY ANSWER PACKET"
                  : "PETITIONER TEXAS FAMILY PACKET"
                : isCriminalTrack
                  ? `TEXAS CRIMINAL PACKET (${criminalSub.toUpperCase()})`
                  : isEvictionTrack
                    ? `TEXAS HOUSING & EVICTIONS PACKET (${evictionSub.replace("_", " ").toUpperCase()})`
                    : isDef
                    ? "DEFENDANT ANSWER PACKET"
                    : "PLAINTIFF PETITION PACKET"}
          </div>
          <div className="hint" style={{ margin: 0 }}>
            {isBc
              ? "Left: your BC drafting packet & live scanner bar · Right: BC CSO Checklist (tap any step to change)"
              : "Left: your stacked packet & live scanner bar · Right: eFileTexas Checklist (tap any step to change)"}
          </div>
        </div>
        <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
          {(isBc
            ? ([
                ["crt", "CRT (≤$5k CAD)", crtLockedByLedger, "Locked: ledger exceeds $5,000 CAD CRT cap"],
                ["small_claims", "Small Claims (≤$35k)", smallClaimsLockedByLedger, "Locked: ledger exceeds $35,000 CAD Small Claims cap"],
                ["supreme", "BCSC (Supreme)", false, ""],
              ] as const)
            : ([
                [
                  "jp",
                  jpLockedByFamily ? "🔒 JP (No Family Juris.)" : jpLockedByLedger ? "🔒 JP (≤$20k cap)" : "JP (≤$20k)",
                  jpLocked,
                  jpLockedByFamily
                    ? "Locked: Texas Justice Courts have zero Divorce/SAPCR jurisdiction (Tex. Gov't Code § 27.031(b))"
                    : `Locked: ledger ($${ledgerAmt.toLocaleString("en-US")}) exceeds Texas Justice Court $20,000 cap (Tex. Gov't Code § 27.031)`,
                ],
                [
                  "county",
                  countyLockedByLedger ? "🔒 County (≤$250k cap)" : "County Court",
                  countyLockedByLedger,
                  `Locked: ledger ($${ledgerAmt.toLocaleString("en-US")}) exceeds standard $250,000 Texas County Court at Law cap (Tex. Gov't Code § 25.0003) — select District Court or Texas Business Court`,
                ],
                ["district", "District Court", false, ""],
                ...(!isFamily && (ledgerAmt >= 1_000_000 || tier === "business")
                  ? ([["business", "Business Court (Ch. 25A)", false, ""]] as const)
                  : ([] as const)),
              ] as const)
          ).map(([t, lbl, locked, lockHint]) => (
            <button
              key={t}
              type="button"
              disabled={busy || locked}
              title={locked ? lockHint : undefined}
              className={tier === t ? "chip chip-mini chip-on" : "chip chip-mini"}
              style={locked ? { opacity: 0.45, cursor: "not-allowed" } : undefined}
              onClick={() => void switchTier(t)}
            >
              {lbl}
            </button>
          ))}
        </div>
      </div>

      {jpLockedByFamily && isJp ? (
        <p className="error" style={{ margin: 0 }}>
          ⛔ Texas Justice Courts have zero jurisdiction over Divorce or SAPCR Custody cases (Tex. Gov&apos;t Code § 27.031(b)). Select District Court or County Court at Law above.
        </p>
      ) : null}
      {isFamily && !isBc ? (
        <div
          style={{
            margin: 0,
            padding: "8px 12px",
            borderRadius: 8,
            background: "rgba(30, 58, 138, 0.28)",
            border: "1px solid rgba(96, 165, 250, 0.45)",
            color: "#dbeafe",
            fontSize: 12,
            display: "flex",
            flexWrap: "wrap",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 8,
          }}
        >
          <span>
            👨‍👩‍👧 <b>Texas Family Packet Guardrails ({familySub.toUpperCase()}):</b> Minor children use initials only (TRCP 21c) · Attach County Standing Orders ·{" "}
            {familySub === "tro_po"
              ? "TRO expires in 14 days (TRCP 680) and requires a sworn affidavit."
              : "Divorce requires a 60-day waiting period (Tex. Fam. Code § 6.702) & BVS Form VS-165."}
          </span>
          <button
            type="button"
            className="chip chip-mini"
            disabled={busy}
            onClick={async () => {
              setBusy(true);
              setErr("");
              try {
                const res = await api.startRonSession(
                  id,
                  familySub === "tro_po"
                    ? "TRO Sworn Affidavit (TRCP 680)"
                    : "Post-Filing Waiver of Service (§ 6.4035)",
                );
                window.open(res.session_url, "_blank", "noopener,noreferrer");
              } catch (e) {
                setErr(e instanceof ApiError ? e.message : "Could not open Remote Online Notary session.");
              } finally {
                setBusy(false);
              }
            }}
          >
            ✒️ Notarize {familySub === "tro_po" ? "TRO Affidavit" : "Waiver / Affidavit"} (RON) ↗
          </button>
        </div>
      ) : null}
      {jpLockedByLedger && isJp ? (
        <p className="error" style={{ margin: 0 }}>
          ⛔ Ledger total (${ledgerAmt.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}) exceeds the $20,000 Texas Justice Court cap (Tex. Gov&apos;t Code § 27.031). Select County Court or District Court above.
        </p>
      ) : null}
      {countyOver250k ? (
        <p
          style={{
            margin: 0,
            padding: "8px 12px",
            borderRadius: 8,
            background: "rgba(180, 83, 9, 0.34)",
            border: "1px solid #f59e0b",
            color: "#fef3c7",
            fontSize: 12.5,
            fontWeight: 600,
          }}
        >
          ⚠ Ledger total (${ledgerAmt.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}) exceeds the standard $250,000 County Court at Law cap (Tex. Gov&apos;t Code § 25.0003) — verify local statutory cap or select District Court above.
        </p>
      ) : null}

      {notice ? <p className="run-badge" style={{ margin: 0 }}>{notice}</p> : null}
      {err ? <p className="error" style={{ margin: 0 }}>{err}</p> : null}

      {/* LITERAL TWO-SIDE CLERK'S WINDOW: LEFT = STACKED PACKET + SCANNER | RIGHT = VERTICAL RAIL */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))", gap: 14, alignItems: "start" }}>
        {/* ================= LEFT SIDE: PACKET STACK + PHYSICAL SCANNER BAR ================= */}
        <div
          style={{
            display: "flex",
            flexDirection: "column",
            gap: 12,
            padding: 14,
            borderRadius: 12,
            background: "rgba(15, 22, 34, 0.92)",
            border: "1px solid rgba(212,168,67,0.38)",
          }}
        >
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <b style={{ fontSize: 12, letterSpacing: 0.9, color: "#e8c46b" }}>
              📚 {isBc ? "FILING PACKET (BC SUPREME COURT ORDER)" : "FILING PACKET (IN TEXAS FILING ORDER)"}
            </b>
            <span style={{ fontSize: 11, color: "#94a3b8" }}>{packetDocs.length} separate PDFs</span>
          </div>

          {/* One-Click Departure Packet (.zip + Printable Step Card PDF) */}
          {tierInvalidForDeparture ? (
            <button
              type="button"
              className="tap"
              disabled
              style={{ textAlign: "center", fontSize: 12.5, opacity: 0.6, cursor: "not-allowed" }}
              title="Select a valid court tier above before downloading your Attorney Handoff / Brief"
            >
              🔒 Select a Valid Court Tier Above to Unlock Attorney Handoff / Brief (.zip)
            </button>
          ) : s08?.kit_locked ? (
            <div
              style={{
                padding: "12px 14px",
                borderRadius: 10,
                background: "rgba(212, 168, 67, 0.14)",
                border: "1.5px solid #f2c14e",
                display: "flex",
                flexDirection: "column",
                gap: 8,
              }}
            >
              <div style={{ fontSize: 12.5, color: "#fef3c7", lineHeight: 1.4 }}>
                <b style={{ color: "#f2c14e" }}>🔓 Unlock Your Complete {s08.kit_track_label || "Texas"} eFile Kit ({s08.kit_price_display || "$49.00"} One-Time)</b>
                <br />
                Includes both <b>Pre-Filled</b> &amp; <b>Blank Fillable</b> court-formatted <code>§</code>-caption PDFs, required judicial companions, Portal Step Card, and Trial-Ready Case Binder.
              </div>
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                <a
                  className="tap tap-go doc-link"
                  href={s08.kit_checkout_url || "https://whop.com/courtforge-pro-se-courthouse/"}
                  target="_blank"
                  rel="noreferrer"
                  style={{ flex: 1, textAlign: "center", fontSize: 13 }}
                >
                  🔓 Buy Kit Now ({s08.kit_price_display || "$49.00"} One-Time) ↗
                </a>
                <button
                  type="button"
                  className="chip chip-mini"
                  disabled={busy}
                  onClick={async () => {
                    setBusy(true);
                    try {
                      setS08(await api.getS08(id));
                    } finally {
                      setBusy(false);
                    }
                  }}
                >
                  ↻ I Paid — Refresh Access
                </button>
              </div>
            </div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: 7 }}>
              <a
                className="tap tap-go doc-link"
                href={preFilledZipHref}
                download
                style={{ textAlign: "center", fontSize: 13 }}
              >
                📦 Download Pre-Filled eFile Kit (.zip · Ordered PDFs + Step Card)
              </a>
              <a
                className="chip chip-mini doc-link"
                href={blankZipHref}
                download
                style={{ textAlign: "center", fontSize: 12, padding: "8px 10px" }}
              >
                📄 Bulk Download All Blank Fillable PDFs (.zip)
              </a>
            </div>
          )}
          <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
            <button
              type="button"
              className="chip chip-mini"
              style={{ alignSelf: "flex-start" }}
              onClick={() => setPacketListOpen((v) => !v)}
            >
              {packetListOpen ? "▾" : "▸"} Inside this .zip ({packetDocs.length} ordered PDFs)
            </button>
            {packetListOpen ? (
              <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                {packetDocs.map((doc) => (
                  <div
                    key={doc.tab}
                    style={{
                      display: "flex",
                      alignItems: "center",
                      gap: 8,
                      padding: "6px 9px",
                      borderRadius: 7,
                      background: doc.isLead ? "rgba(31,58,95,0.4)" : "rgba(255,255,255,0.04)",
                      border: doc.isLead ? "1px solid rgba(212,168,67,0.55)" : "1px solid rgba(255,255,255,0.12)",
                    }}
                  >
                    <span
                      style={{
                        fontSize: 10,
                        fontWeight: 800,
                        padding: "2px 6px",
                        borderRadius: 4,
                        border: "1px solid #dc2626",
                        color: "#fca5a5",
                        background: "rgba(185,28,28,0.18)",
                        flexShrink: 0,
                      }}
                    >
                      {doc.tab}
                    </span>
                    <div style={{ minWidth: 0 }}>
                      <div style={{ fontSize: 12, fontWeight: 700, color: "#f8fafc" }}>{doc.title}</div>
                      <div style={{ fontSize: 10.5, color: "#94a3b8" }}>{doc.rule}</div>
                    </div>
                  </div>
                ))}
              </div>
            ) : null}
          </div>

          {/* Visible Case Ledger Total BEFORE the scanner judges (Civil Track Only) */}
          {!isFamilyTrack && !isCriminalTrack && !isEvictionTrack ? (
          <div
            style={{
              display: "flex",
              flexWrap: "wrap",
              alignItems: "center",
              justifyContent: "space-between",
              gap: 8,
              padding: "9px 12px",
              borderRadius: 9,
              background: totalMismatch ? "rgba(239,68,68,0.16)" : "rgba(212,168,67,0.12)",
              border: totalMismatch ? "1.5px solid #ef4444" : "1px solid rgba(212,168,67,0.45)",
            }}
          >
            <div>
              <div
                style={{
                  fontSize: 11,
                  fontWeight: 700,
                  letterSpacing: 0.6,
                  color: totalMismatch ? "#fca5a5" : "#e8c46b",
                  textTransform: "uppercase",
                }}
              >
                {totalMismatch
                  ? "⛔ Ledger Cross-Check Mismatch"
                  : isDef
                    ? "🛡️ Defendant Ledger (Counterclaim Damages)"
                    : "💰 Claimed Total"}
              </div>
              <div style={{ fontSize: 11, color: totalMismatch ? "#fecaca" : "#cbd5e1" }}>
                {totalMismatch
                  ? mismatchDetail
                  : isDef
                    ? `Counterclaim damages only${plaintiffClaimCtx > 0 ? ` · Plaintiff's claim ($${plaintiffClaimCtx.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}) held as context` : ""}${offersExcluded > 0 ? ` · TRE 408 offers excluded: $${offersExcluded.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}` : ""}`
                    : `Summed from DAMAGES items only (quotes, paid context & totals excluded)${offersExcluded > 0 ? ` · TRE 408 offers excluded: $${offersExcluded.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}` : ""}`}
              </div>
            </div>
            <div style={{ textAlign: "right" }}>
              <div style={{ fontSize: 17, fontWeight: 800, color: totalMismatch ? "#fca5a5" : "#f8fafc" }}>
                {ledgerTotal !== null
                  ? ledgerTotal === 0 && (isBc || ["defamation", "defamation_tx", "wrongful_dismissal", "personal_injury"].includes((caseData as { claim_family?: string }).claim_family || ""))
                    ? "Unliquidated / General Damages"
                    : `$${ledgerTotal.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
                  : "—"}
              </div>
              {trcp47Band ? (
                <div style={{ fontSize: 10.5, fontWeight: 700, color: "#93c5fd", marginTop: 2 }}>
                  {trcp47Band}
                </div>
              ) : null}
            </div>
          </div>
          ) : null}

          {/* Physical Inspection Scanner Counter */}
          <div
            style={{
              padding: 12,
              borderRadius: 10,
              background: "rgba(10, 14, 22, 0.92)",
              border: docReady
                ? "1.5px solid #22c55e"
                : scan?.halted_on
                  ? "1.5px solid #ef4444"
                  : "1px dashed rgba(212,168,67,0.5)",
              display: "flex",
              flexDirection: "column",
              gap: 10,
            }}
          >
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
              <b style={{ fontSize: 12, color: docReady ? "#86efac" : scan?.halted_on ? "#fca5a5" : "#f2c14e" }}>
                {scanning
                  ? "🔦 SCANNING PACKET…"
                  : docReady
                    ? (isBc ? "✓ STAMPED READY FOR BC CSO" : "✓ STAMPED READY FOR eFILETEXAS")
                    : scan?.halted_on
                      ? "⛔ SCANNER HALTED — FIX DEFECT"
                      : "🔦 PHYSICAL PRE-FLIGHT SCANNER"}
              </b>
              {scan ? (
                <span style={{ fontSize: 11, color: "#cbd5e1" }}>
                  {scan.passed}/{scan.total} · {scan.page_count}p
                </span>
              ) : null}
            </div>

            {/* Scanner Bar Progress Track */}
            <div style={{ height: 6, borderRadius: 99, background: "rgba(255,255,255,0.1)", overflow: "hidden" }}>
              <div
                style={{
                  height: "100%",
                  width: scan
                    ? `${Math.round((Math.min(scanStep || scan.total, scan.total) / Math.max(1, scan.total)) * 100)}%`
                    : "0%",
                  background: docReady ? "#22c55e" : scan?.halted_on ? "#ef4444" : "#38bdf8",
                  transition: "width 0.25s ease",
                }}
              />
            </div>

            <DropZone
              busy={busy}
              label="📄 Slide filled PDF under Scanner Bar for Inspection"
              hint={
                isBc
                  ? "Recomputes: 8.5×11 OCR PDF · Rule 22-3 Redaction · Official Prescribed BCSC Form (halts on Drafting Worksheets) · Caption · Signature · Ledger Total"
                  : isFamilyTrack
                    ? "Recomputes: 8.5×11 OCR PDF · TRCP 21c Minor Initials · Family Caption · TRCP 57 Signature · Filing Code"
                    : "Recomputes: 8.5×11 OCR PDF · TRCP 21c Redaction · Caption · TRCP 57 Signature · Ledger Total · Filing Code"
              }
              accept=".pdf"
              onFile={(f) => void runLiveScanner(f)}
            />

            {/* Live Check Rows — Lights Green Only on Real Recomputation; Halts with Exact Page & Line */}
            {scan && Array.isArray(scan.checks) && scan.checks.length > 0 ? (
              <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                {(scan.checks || []).map((chk, idx) => {
                  const revealed = idx < (scanStep || (scan.checks || []).length);
                  const isHalt = scan.halted_on?.id === chk.id;
                  return (
                    <div
                      key={chk.id}
                      style={{
                        padding: "7px 9px",
                        borderRadius: 7,
                        background: !revealed
                          ? "rgba(255,255,255,0.03)"
                          : chk.passed
                            ? "rgba(34,197,94,0.12)"
                            : "rgba(239,68,68,0.16)",
                        border: !revealed
                          ? "1px solid rgba(255,255,255,0.08)"
                          : chk.passed
                            ? "1px solid rgba(74,222,128,0.4)"
                            : "1px solid rgba(248,113,113,0.65)",
                        fontSize: 12,
                      }}
                    >
                      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6 }}>
                        <b>
                          {!revealed ? "○" : chk.passed ? "✓" : "✕"} {chk.label}
                        </b>
                        <span style={{ fontSize: 10.5, color: "#cbd5e1" }}>{chk.rule}</span>
                      </div>
                      {revealed ? (
                        <div style={{ fontSize: 11.5, color: chk.passed ? "#cbd5e1" : "#fecaca", marginTop: 2 }}>
                          {!chk.passed && chk.page ? (
                            <b>
                              Page {chk.page}
                              {chk.line ? `, Line ${chk.line}` : ""}:{" "}
                            </b>
                          ) : null}
                          {chk.detail}
                        </div>
                      ) : null}
                      {isHalt && chk.excerpt ? (
                        <div style={{ fontSize: 11, color: "#fde68a", marginTop: 2 }}>
                          Found: <code>{chk.excerpt}</code>
                        </div>
                      ) : null}
                    </div>
                  );
                })}
              </div>
            ) : null}
          </div>
        </div>

        {/* ================= RIGHT SIDE: VERTICAL eFILETEXAS RAIL ================= */}
        <div
          style={{
            display: "flex",
            flexDirection: "column",
            gap: 10,
            padding: 14,
            borderRadius: 12,
            background: "rgba(15, 22, 34, 0.92)",
            border: "1px solid rgba(212,168,67,0.38)",
          }}
        >
          <b style={{ fontSize: 12, letterSpacing: 0.9, color: "#e8c46b" }}>
            📋 {isBc ? "BC Court Services Online (CSO) Checklist" : "eFileTexas Checklist"}
          </b>

          {/* 1. Filing Code */}
          <div style={{ padding: "9px 10px", borderRadius: 8, background: "rgba(31,58,95,0.28)", border: "1px solid rgba(255,255,255,0.12)" }}>
            <div style={{ fontSize: 11, fontWeight: 700, color: "#93c5fd", marginBottom: 4 }}>
              {codeOptions.length === 1
                ? "1 · FILING CODE (AUTO-MATCHED FOR eFILETEXAS)"
                : "1 · FILING CODE (#1 REJECTION CAUSE)"}
            </div>
            {codeOptions.length === 1 ? (
              <div style={{ fontSize: 12, color: "#e2e8f0", lineHeight: 1.45 }}>
                <b style={{ color: "#f2c14e" }}>{codeOptions[0]}</b>
              </div>
            ) : (
              <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                {codeOptions.map((code) => (
                  <button
                    key={code}
                    type="button"
                    className={filingCode === code ? "chip chip-mini chip-on" : "chip chip-mini"}
                    onClick={() => setFilingCode(code)}
                  >
                    {code}
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* 2. Fee / Waiver */}
          <div style={{ padding: "9px 10px", borderRadius: 8, background: "rgba(31,58,95,0.28)", border: "1px solid rgba(255,255,255,0.12)" }}>
            <div style={{ fontSize: 11, fontWeight: 700, color: "#93c5fd", marginBottom: 4 }}>
              {isBc ? "2 · BCSC REGISTRY FEE OR INDIGENT STATUS (RULE 20-5)" : "2 · eFILETEXAS PAYMENT ACCOUNT"}
            </div>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
              <button
                type="button"
                className={feeMode === "pay_fee" ? "chip chip-mini chip-on" : "chip chip-mini"}
                onClick={() => void toggleFeeMode("pay_fee")}
              >
                {isBc
                  ? (isDef ? "Pay CSO Response Fee" : "Pay CSO Registry Fee")
                  : (isDef ? "Answer Filing (0 extra forms)" : "Pay at eFileTexas (0 extra forms)")}
              </button>
              <button
                type="button"
                className={feeMode === "fee_waiver" ? "chip chip-mini chip-on" : "chip chip-mini"}
                onClick={() => void toggleFeeMode("fee_waiver")}
              >
                {isBc ? "Indigent Status Order (Rule 20-5)" : "Fee Waiver · TRCP 145 (+1 form)"}
              </button>
            </div>
            {!isBc && feeMode === "fee_waiver" ? (
              <div style={{ fontSize: 11, color: "#cbd5e1", marginTop: 6, lineHeight: 1.4 }}>
                In eFileTexas, choose <b>Payment Account: Waiver</b> and attach your signed{" "}
                <b>Statement of Inability to Afford Costs</b> as a separate Lead Document in the same envelope.
              </div>
            ) : null}
          </div>

          {/* 3. Service */}
          <div style={{ padding: "9px 10px", borderRadius: 8, background: "rgba(31,58,95,0.28)", border: "1px solid rgba(255,255,255,0.12)" }}>
            <div style={{ fontSize: 11, fontWeight: 700, color: "#93c5fd", marginBottom: 4 }}>
              {isBc
                ? "3 · BC SERVICE METHOD (RULE 4-3 / 4-2)"
                : isDef
                  ? "3 · SERVICE METHOD (ANSWER · TRCP 21a)"
                  : isEvictionTrack
                    ? "3 · SERVICE METHOD (LOCKED BY TRCP 510.4(d)(1))"
                    : "3 · SERVICE METHOD (INITIAL CITATION · TRCP 103)"}
            </div>
            {isBc ? (
              <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                <button
                  type="button"
                  className={serviceMethod === "constable" ? "chip chip-mini chip-on" : "chip chip-mini"}
                  onClick={() => setServiceMethod("constable")}
                >
                  Personal Service (Rule 4-3 · Form 15)
                </button>
                <button
                  type="button"
                  className={serviceMethod === "process_server" ? "chip chip-mini chip-on" : "chip chip-mini"}
                  onClick={() => setServiceMethod("process_server")}
                >
                  BC Process Server
                </button>
                <button
                  type="button"
                  className={serviceMethod === "eservice" ? "chip chip-mini chip-on" : "chip chip-mini"}
                  onClick={() => setServiceMethod("eservice")}
                >
                  Ordinary Service (Rule 4-2)
                </button>
              </div>
            ) : isDef ? (
              <div style={{ fontSize: 11.5, color: "#e2e8f0", lineHeight: 1.45 }}>
                <b style={{ color: "#f2c14e" }}>eService (TRCP 21a)</b> — In eFileTexas, choose <b>eFileAndServe</b> and
                select the opposing party&apos;s Service Contact (no constable or process server needed for an Answer).
              </div>
            ) : isEvictionTrack ? (
              <div style={{ fontSize: 11.5, color: "#e2e8f0", lineHeight: 1.45 }}>
                <b style={{ color: "#f2c14e" }}>Constable / Sheriff Only</b> — In eFileTexas, choose <b>eFileOnly</b>{" "}
                → <b>Optional Services → Constable Service</b> (1 per defendant; private process servers &amp; eService
                cannot serve an initial eviction citation). Paid upfront by Plaintiff (or waived under{" "}
                <b>TRCP 145</b>); under <b>TRCP 131 &amp; TRCP 510.8(b)</b>, the losing party pays court costs &amp;
                constable fees in the final judgment.
              </div>
            ) : (
              <>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                  <button
                    type="button"
                    className={serviceMethod === "constable" ? "chip chip-mini chip-on" : "chip chip-mini"}
                    onClick={() => setServiceMethod("constable")}
                  >
                    Constable / Sheriff (TRCP 103)
                  </button>
                  <button
                    type="button"
                    className={serviceMethod === "process_server" ? "chip chip-mini chip-on" : "chip chip-mini"}
                    onClick={() => setServiceMethod("process_server")}
                  >
                    Certified Process Server (Issue Citation)
                  </button>
                </div>
                <div style={{ fontSize: 11, color: "#cbd5e1", marginTop: 6, lineHeight: 1.4 }}>
                  Choose <b>eFileOnly</b> in eFileTexas (eService cannot serve an initial petition). Paid upfront by{" "}
                  {isFamilyTrack ? "Petitioner" : "Plaintiff"} (Constable/Sheriff waived under <b>TRCP 145</b>); under <b>TRCP 131</b>, the losing party
                  pays court costs &amp; service fees in the final judgment.
                </div>
              </>
            )}
          </div>

          {/* 4. Preflight Status */}
          <div
            style={{
              padding: "9px 10px",
              borderRadius: 8,
              background: docReady ? "rgba(34,197,94,0.14)" : "rgba(31,58,95,0.28)",
              border: docReady ? "1px solid rgba(74,222,128,0.5)" : "1px solid rgba(255,255,255,0.12)",
            }}
          >
            <div style={{ fontSize: 11, fontWeight: 700, color: docReady ? "#86efac" : "#f2c14e" }}>
              4 · PRE-FLIGHT SCAN STAMP
            </div>
            <div style={{ fontSize: 12.5, marginTop: 3 }}>
              {docReady
                ? (isBc ? "✓ Earned Green Stamp — All BCSC pre-flight checks passed." : "✓ Earned Green Stamp — All 6 Texas checks passed.")
                : scan?.halted_on
                  ? `⛔ Halted on ${scan.halted_on.label} — fix & re-scan on the left.`
                  : "Drop your filled PDF under the Scanner Bar on the left to earn the stamp."}
            </div>
          </div>

          {/* 5. Submit on eFileTexas / BC CSO */}
          <div style={{ padding: "9px 10px", borderRadius: 8, background: "rgba(31,58,95,0.28)", border: "1px solid rgba(255,255,255,0.12)", display: "flex", flexDirection: "column", gap: 6 }}>
            <div style={{ fontSize: 11, fontWeight: 700, color: "#93c5fd" }}>
              5 · {isBc ? "OFFICIAL BCSC FORMS & CSO E-FILE" : "SUBMIT ENVELOPE"}
            </div>
            {isBc ? (
              <a
                className="chip chip-mini"
                href="https://www2.gov.bc.ca/gov/content/justice/courthouse-services/documents-forms-records/court-forms/sup-civil-forms"
                target="_blank"
                rel="noreferrer"
                style={{ textAlign: "center" }}
              >
                📄 Official Prescribed BCSC Forms (gov.bc.ca) ↗
              </a>
            ) : null}
            <a
              className="tap tap-go doc-link"
              href={isBc ? "https://justice.gov.bc.ca/cso/" : "https://www.efiletexas.gov/"}
              target="_blank"
              rel="noreferrer"
              style={{ textAlign: "center", opacity: docReady || alreadyFiled ? 1 : 0.65 }}
            >
              {isBc ? "↗ Open BC Court Services Online (CSO)" : `↗ Open eFileTexas.gov (${filingCode})`}
            </a>
          </div>

          {/* 5b. FREE Guided eFile Prep (Live By-Appointment Screen-Share · Non-UPL) */}
          {!isBc ? (
            <div
              style={{
                padding: "10px 11px",
                borderRadius: 9,
                background: "linear-gradient(135deg, rgba(16,185,129,0.14), rgba(31,58,95,0.36))",
                border: "1px solid rgba(52,211,153,0.45)",
                display: "flex",
                flexDirection: "column",
                gap: 6,
              }}
            >
              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 6, flexWrap: "wrap" }}>
                <b style={{ fontSize: 11.5, color: "#6ee7b7", letterSpacing: 0.4 }}>
                  🎥 FREE GUIDED eFILE PREP (LIVE SCREEN-SHARE)
                </b>
                <span className="rule" style={{ borderColor: "rgba(52,211,153,0.45)", color: "#a7f3d0" }}>
                  $0 · By Appointment
                </span>
              </div>
              <div style={{ fontSize: 11.5, color: "#e2e8f0", lineHeight: 1.4 }}>
                <b>Step-by-step with you — not done for you.</b> Meet live on screen-share while you upload in your own name on your own{" "}
                <code>eFileTexas.gov</code> account, with clerical follow-up if the clerk returns a formatting rejection.
              </div>
              <div style={{ fontSize: 10.5, color: "#fde68a", lineHeight: 1.35 }}>
                ⏰ Most sessions available within 24–72 hrs (subject to availability). <b>Court deadline under 72 hrs?</b> Don&apos;t wait — file directly on eFileTexas.gov using your Step Card right away.
              </div>
              {s08?.guided_efile_booking_url ? (
                <a
                  className="chip chip-mini chip-on doc-link"
                  href={s08.guided_efile_booking_url}
                  target="_blank"
                  rel="noreferrer"
                  style={{ textAlign: "center" }}
                >
                  📅 Book FREE Guided eFile Prep Session ↗
                </a>
              ) : (
                <>
                  <button
                    type="button"
                    className="chip chip-mini chip-on"
                    onClick={() => setGuidedOpen((v) => !v)}
                  >
                    {guidedOpen ? "▾ Hide Appointment Request" : "📅 Request FREE Live Screen-Share Session ($0)"}
                  </button>
                  {guidedOpen ? (
                    <div
                      style={{
                        display: "flex",
                        flexDirection: "column",
                        gap: 7,
                        padding: "8px 9px",
                        borderRadius: 8,
                        background: "rgba(10,16,29,0.75)",
                        border: "1px solid rgba(148,163,184,0.28)",
                      }}
                    >
                      <div style={{ fontSize: 11, fontWeight: 700, color: "#93c5fd" }}>Preferred Time Window (Central Time):</div>
                      <div style={{ display: "flex", flexWrap: "wrap", gap: 5 }}>
                        {["Next Available", "Morning (9 AM–12 PM CT)", "Afternoon (12–4 PM CT)", "Evening (4–7 PM CT)"].map((win) => (
                          <button
                            key={win}
                            type="button"
                            className={guidedWindow === win ? "chip chip-mini chip-on" : "chip chip-mini"}
                            onClick={() => setGuidedWindow(win)}
                          >
                            {win}
                          </button>
                        ))}
                      </div>
                      <button
                        type="button"
                        className={guidedHasAcct ? "chip chip-mini chip-on" : "chip chip-mini"}
                        onClick={() => setGuidedHasAcct((v) => !v)}
                        style={{ alignSelf: "flex-start" }}
                      >
                        {guidedHasAcct ? "✓ I already have an eFileTexas.gov account" : "☐ I already have an eFileTexas.gov account"}
                      </button>
                      <input
                        data-optional-edit
                        className="edit-box"
                        value={guidedEmail}
                        onChange={(e) => setGuidedEmail(e.target.value)}
                        placeholder="Best email for your Google Meet invite (optional if signed in)"
                        aria-label="Best email for Guided eFile Prep invite (optional)"
                      />
                      <input
                        data-optional-edit
                        className="edit-box"
                        value={guidedNote}
                        onChange={(e) => setGuidedNote(e.target.value)}
                        placeholder="Optional note (e.g., clerk rejection code or county — no SSNs)"
                        aria-label="Optional clerical note for Guided eFile Prep"
                      />
                      <button
                        type="button"
                        className="tap tap-go"
                        disabled={guidedBusy}
                        onClick={async () => {
                          setGuidedBusy(true);
                          setErr("");
                          try {
                            const res = await api.requestGuidedEFilePrep(id, {
                              preferred_window: guidedWindow,
                              contact_email: guidedEmail.trim(),
                              has_efile_account: guidedHasAcct,
                              note: guidedNote.trim(),
                            });
                            setGuidedRef(res.ref);
                            setNotice(`✓ ${res.notice}`);
                            setGuidedOpen(false);
                          } catch (ex) {
                            setErr(ex instanceof ApiError ? ex.message : "Could not log Guided eFile Prep request.");
                          } finally {
                            setGuidedBusy(false);
                          }
                        }}
                      >
                        {guidedBusy ? "Sending Request…" : "✓ Request Free Guided eFile Prep ($0)"}
                      </button>
                    </div>
                  ) : null}
                  {guidedRef ? (
                    <div style={{ fontSize: 11.5, color: "#86efac", fontWeight: 700 }}>
                      ✓ Request logged ({guidedRef}) · Watch your email for your screen-share invite.
                    </div>
                  ) : null}
                </>
              )}
              <div style={{ fontSize: 10, color: "#94a3b8", lineHeight: 1.35 }}>
                Clerical &amp; technical portal guidance only (Tex. Gov&apos;t Code § 81.101(c)). Not legal advice. No acceptance guarantee — the court clerk decides.
              </div>
            </div>
          ) : null}

          {/* 6. File-Stamped Receipt */}
          <div
            style={{
              padding: "9px 10px",
              borderRadius: 8,
              background: alreadyFiled ? "rgba(34,197,94,0.14)" : "rgba(31,58,95,0.28)",
              border: alreadyFiled ? "1px solid rgba(74,222,128,0.5)" : "1px solid rgba(255,255,255,0.12)",
            }}
          >
            <div style={{ fontSize: 11, fontWeight: 700, color: alreadyFiled ? "#86efac" : "#93c5fd", marginBottom: 4 }}>
              {isBc ? "6 · FILE-STAMPED RECEIPT & REGISTRY FILE #" : "6 · FILE-STAMPED RECEIPT & CAUSE #"}
            </div>
            {caseData.cause_number ? (
              <div style={{ fontSize: 12.5, color: "#86efac", marginBottom: 6 }}>
                ✓ {isBc ? "Registry File No." : "Cause No."} <b>{caseData.cause_number}</b> on record
              </div>
            ) : null}
            <DropZone
              busy={busy}
              label={isBc ? "📥 Drop File-Stamped Copy / BC CSO Filing Receipt" : "📥 Drop File-Stamped Copy / eFileTexas Receipt"}
              hint={isBc ? "Auto-captures Registry File Number and turns Stage 4 green." : "Auto-captures Cause Number and turns Stage 4 green."}
              accept=".pdf,.txt,image/*"
              onFile={(f) => void handleReceiptUpload(f)}
            />
          </div>
        </div>
      </div>

      {/* Bottom Footer Actions */}
      <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: 8, paddingTop: 2 }}>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
          {props.onOpenKiosk ? (
            <button type="button" className="chip chip-mini" onClick={props.onOpenKiosk}>
              🎙️ Open My Clerk Kiosk (Intake &amp; Redact)
            </button>
          ) : null}
          {s08?.kit_locked ? (
            <>
              <a
                className="chip chip-mini doc-link"
                href={s08.kit_checkout_url || "https://whop.com/courtforge-pro-se-courthouse/"}
                target="_blank"
                rel="noreferrer"
                title={`Unlock ${s08.kit_track_label || "Texas"} Kit (${s08.kit_price_display || "$49.00"} one-time) to download Case Binder`}
              >
                🔒 Case Binder (.pdf)
              </a>
              <a
                className="chip chip-mini doc-link"
                href={s08.kit_checkout_url || "https://whop.com/courtforge-pro-se-courthouse/"}
                target="_blank"
                rel="noreferrer"
                title={`Unlock ${s08.kit_track_label || "Texas"} Kit (${s08.kit_price_display || "$49.00"} one-time) to export Attorney Review Handoff`}
              >
                🔒 Attorney Review Handoff (.zip)
              </a>
            </>
          ) : (
            <>
              <button
                type="button"
                className="chip chip-mini chip-on"
                disabled={busy}
                onClick={async () => {
                  setBusy(true);
                  setErr("");
                  try {
                    const res = await fetch(`/api/v2/cases/${id}/binder.pdf`, { credentials: "include" });
                    if (res.status === 402) {
                      const j = await res.json().catch(() => ({ detail: "Compiled Case Binder requires your track kit unlock." }));
                      setErr(`🔒 ${j.detail || "Compiled Case Binder requires your track kit unlock."}`);
                      return;
                    }
                    if (!res.ok) throw new Error("Could not compile Case Binder PDF.");
                    const blob = await res.blob();
                    const url = URL.createObjectURL(blob);
                    const a = document.createElement("a");
                    a.href = url;
                    a.download = isBc ? `CourtForge_BC_Case_Binder_${id.slice(0, 8)}.pdf` : `CourtForge_TX_Case_Binder_${id.slice(0, 8)}.pdf`;
                    document.body.appendChild(a);
                    a.click();
                    a.remove();
                    URL.revokeObjectURL(url);
                    setNotice("✓ Interactive Bates-Stamped Case Binder (.pdf) downloaded.");
                  } catch (e) {
                    setErr(e instanceof Error ? e.message : "Could not compile Case Binder PDF.");
                  } finally {
                    setBusy(false);
                  }
                }}
              >
                📘 Compile Case Binder (.pdf)
              </button>
              <a
                className="chip chip-mini doc-link"
                href={`/api/v2/cases/${id}/services/attorney-handoff.zip`}
                download
                title="Exports Cover Memo (with TX Free/Low-Cost Attorney Directory) + Bates Case Binder + Portal Step Card"
              >
                🤝 Export Attorney Review Handoff (.zip)
              </a>
            </>
          )}
        </div>
        {isFamilyTrack && !isBc ? (
          <div
            style={{
              marginTop: 8,
              padding: "10px 12px",
              borderRadius: 9,
              background: "rgba(30,58,95,0.22)",
              border: "1px solid rgba(56,189,248,0.35)",
              display: "flex",
              flexDirection: "column",
              gap: 6,
            }}
          >
            <div style={{ fontSize: 11.5, fontWeight: 800, color: "#7dd3fc", letterSpacing: 0.4 }}>
              🏛️ OFFICIAL TEXAS SUPREME COURT FINAL DECREE &amp; STATE COMPANION FORMS
            </div>
            <div style={{ fontSize: 11.5, color: "#cbd5e1", lineHeight: 1.4 }}>
              For agreed divorces with children or real property, pair your CourtForge packet with the official Texas Supreme Court / TexasLawHelp long-form Final Decree and clerk-required Form VS-165:
            </div>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
              <a
                className="chip chip-mini"
                href="https://www.txcourts.gov/programs-services/self-help/self-represented-litigants/"
                target="_blank"
                rel="noreferrer"
              >
                ⚖️ TX Supreme Court Forms ↗
              </a>
              <a
                className="chip chip-mini"
                href="https://texaslawhelp.org/family-divorce-children/divorce"
                target="_blank"
                rel="noreferrer"
              >
                📄 Official Final Decree Sets (A/B/SAPCR) ↗
              </a>
              <a
                className="chip chip-mini"
                href="https://www.dshs.texas.gov/vital-statistics/vital-statistics-forms"
                target="_blank"
                rel="noreferrer"
              >
                📋 Official DSHS Form VS-165 ↗
              </a>
              <a
                className="chip chip-mini"
                href="https://www.texasattorneygeneral.gov/child-support"
                target="_blank"
                rel="noreferrer"
              >
                🧾 TX OAG Income Withholding (IWO) ↗
              </a>
            </div>
          </div>
        ) : null}
        {props.onNextStep ? (
          <button
            type="button"
            className="tap tap-go"
            disabled={!canProceedToService}
            title={
              canProceedToService
                ? "Proceed to Citation & Return of Service (S09)"
                : "Earn the Pre-Flight Stamp and record your filing to unlock Service (S09)"
            }
            onClick={props.onNextStep}
          >
            {canProceedToService ? "Continue to Service (S09) →" : "🔒 Earn Stamp & Record Filing to Unlock Service"}
          </button>
        ) : null}
      </div>

      {/* Floating Bottom-Right Feedback Toast (never hidden above the scroll fold) */}
      {notice || err ? (
        <div
          role="status"
          style={{
            position: "fixed",
            right: 20,
            bottom: 20,
            zIndex: 130,
            maxWidth: "min(440px, 90vw)",
            padding: "10px 14px",
            borderRadius: 10,
            background: err ? "rgba(127, 29, 29, 0.96)" : "rgba(20, 83, 45, 0.96)",
            border: err ? "1.5px solid #f87171" : "1.5px solid #4ade80",
            color: "#f8fafc",
            boxShadow: "0 14px 36px rgba(0,0,0,0.65)",
            display: "flex",
            alignItems: "flex-start",
            justifyContent: "space-between",
            gap: 10,
            fontSize: 12.5,
            fontWeight: 600,
          }}
        >
          <span>{err || notice}</span>
          <button
            type="button"
            aria-label="Dismiss message"
            onClick={() => { setErr(""); setNotice(""); }}
            style={{
              background: "transparent",
              border: "none",
              color: "#f8fafc",
              cursor: "pointer",
              fontSize: 14,
              lineHeight: 1,
              padding: 0,
            }}
          >
            ✕
          </button>
        </div>
      ) : null}
    </div>
  );
}
