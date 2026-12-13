import { useState } from "react";
import { api } from "../../api";
import { speak } from "../../edu/speak";
import { useUi } from "../../store";

interface SupportStep {
  id: string;
  title: string;
  rule: string;
  what: string;
  why: string;
  missed: string;
  pdfUrl?: string;
  pdfLabel?: string;
  extraLinks?: { label: string; url: string }[];
  doneLabel: string;
  altLabel?: string;
  isFeeStep?: boolean;
}

function buildSteps(role: string, tier: string): SupportStep[] {
  const isJp = tier === "jp";
  if (role === "defendant") {
    return [
      {
        id: "cos",
        title: "Certificate of Service",
        rule: "TRCP 21a",
        what: "A short signed statement proving you sent a copy of your Original Answer to the Plaintiff (or their attorney).",
        why: "Texas law requires every party to receive a copy of every filing after the Original Petition.",
        missed: "The clerk or judge can strike your filing or delay your hearing until proper service is shown.",
        pdfUrl: "/api/v2/library42/tx_13_certificate_of_service/pdf",
        pdfLabel: "⬇ Download Blank Fillable Certificate of Service (Doc #13 .pdf)",
        doneLabel: "✓ Certificate of Service Ready",
      },
      {
        id: "due_order",
        title: "Due-Order & Verified-Denial Check",
        rule: "TRCP 120a · TRCP 86 · TRCP 93",
        what: "Check whether you must file a Special Appearance (no Texas jurisdiction), Motion to Transfer Venue (wrong county), or a Verified Denial (sworn account, signature, capacity).",
        why: "Special Appearance must be filed BEFORE your Answer, and Transfer Venue BEFORE OR WITH your Answer — otherwise those objections are legally waived.",
        missed: "Filing a plain Answer first permanently waives personal jurisdiction and venue objections.",
        extraLinks: [
          { label: "⬇ Special Appearance (#7 .pdf)", url: "/api/v2/library42/tx_07_special_appearance/pdf" },
          { label: "⬇ Transfer Venue (#22 .pdf)", url: "/api/v2/library42/tx_22_transfer_venue/pdf" },
          { label: "⬇ Verification (#11 .pdf)", url: "/api/v2/library42/tx_11_verification/pdf" },
        ],
        doneLabel: "✓ Reviewed — None Apply to My Case",
        altLabel: "✓ Triggered Form Downloaded & Ready",
      },
      {
        id: "fees_def",
        title: "Court Costs & Statement of Inability",
        rule: "TRCP 145",
        what: "A standalone Original Answer costs $0 to file in Texas. Fees apply ONLY if you add a Counterclaim/Cross-Claim or demand a Jury Trial ($22 JP / $40–$50 County or District).",
        why: "Knowing this upfront prevents surprise checkout charges at eFileTexas — and if you add a Counterclaim or Jury Demand you cannot afford, filing TRCP 145 waives those costs.",
        missed: "Submitting a Counterclaim without either the fee or a TRCP 145 waiver causes an automatic clerk rejection.",
        pdfUrl: "/api/v2/library42/tx_04_statement_of_inability/pdf",
        pdfLabel: "⬇ Download Blank Fillable TRCP 145 Statement (Doc #4 .pdf)",
        doneLabel: "✓ Standalone Answer ($0 Fee) / Will Pay",
        altLabel: "✓ Filing TRCP 145 Fee Waiver (#4)",
        isFeeStep: true,
      },
    ];
  }

  return [
    {
      id: "cis",
      title: "Civil Case Information Sheet",
      rule: "TRCP 78a",
      what: isJp
        ? "A 1-page clerk intake cover sheet used in County & District Courts — NOT required in Texas Justice Court (JP)."
        : "A 1-page cover sheet listing the parties, case type, and relief category for the District or County Clerk.",
      why: isJp
        ? "Justice Courts use a simplified docket and do not require a Civil Case Information Sheet."
        : "District and County Clerks use TRCP 78a to assign the proper court docket and eFileTexas case category.",
      missed: isJp
        ? "No penalty in Justice Court — you can safely skip this item."
        : "Clerks routinely reject County and District Original Petitions submitted without a Civil Case Information Sheet.",
      pdfUrl: "/api/v2/library42/tx_02_civil_case_info_sheet/pdf",
      pdfLabel: "⬇ Download Blank Fillable Civil Case Info Sheet (Doc #2 .pdf)",
      doneLabel: isJp ? "✓ Not Required in JP Court (Continue)" : "✓ Civil Case Info Sheet Ready",
      altLabel: isJp ? "✓ Downloaded Anyway" : undefined,
    },
    {
      id: "citation",
      title: "Request for Citation / Service Instructions",
      rule: "TRCP 99",
      what: "Your written instruction telling the clerk who to issue Citation to and the exact street or Registered Agent address for service.",
      why: "Filing your Petition starts the lawsuit, but the court has no power over the Defendant until Citation is issued and formally served.",
      missed: "Your case sits idle on the docket and can eventually be dismissed for want of prosecution (DWOP).",
      pdfUrl: "/api/v2/library42/tx_03_request_for_citation/pdf",
      pdfLabel: "⬇ Download Blank Fillable Citation Request (Doc #3 .pdf)",
      doneLabel: "✓ Citation Request Ready",
      altLabel: "✓ Defendant Signed Waiver (TRCP 119)",
    },
    {
      id: "fees_plt",
      title: "Court Costs: Pay Fee OR TRCP 145 Waiver",
      rule: "TRCP 145 · Tex. Gov't Code § 101",
      what: isJp
        ? "Paying the fee in Justice Court consists of: Base Filing Fee ($54) + Citation Issuance (~$8) + Constable/Sheriff Service (~$75–$100) + eFileTexas payment processing fee. OR attach a TRCP 145 Statement of Inability to waive all of them."
        : "Paying the fee in County/District Court consists of: Base Filing Fee (~$350) + Citation Issuance (~$8) + Constable/Sheriff or Private Server (~$75–$100) + eFileTexas card/eCheck fee. OR attach a TRCP 145 Statement of Inability to waive all court & constable costs.",
      why: "Every Plaintiff filing envelope must include EITHER payment authorization OR a signed TRCP 145 Statement of Inability.",
      missed: "eFileTexas will block submission or the clerk will reject the envelope for unpaid costs.",
      pdfUrl: "/api/v2/library42/tx_04_statement_of_inability/pdf",
      pdfLabel: "⬇ Download Blank Fillable TRCP 145 Statement (Doc #4 .pdf)",
      doneLabel: "✓ I Will Pay Court Costs at eFileTexas",
      altLabel: "✓ Filing TRCP 145 Fee Waiver (Doc #4)",
      isFeeStep: true,
    },
  ];
}

/** Gated 1-at-a-Time Supporting Documents & Court Costs Queue (folds former S07 Fee Station directly into both tracks). */
export function SupportingDocsQueue() {
  const { caseData, bumpGate, setFeeBadge, view } = useUi();
  const [done, setDone] = useState<Record<string, string>>({});
  const [idx, setIdx] = useState(0);
  const [busy, setBusy] = useState(false);

  if (!caseData) return null;
  const steps = buildSteps(caseData.role || "plaintiff", caseData.court_tier || "county");
  const cur = steps[Math.min(idx, steps.length - 1)];
  const allDone = steps.every((s) => Boolean(done[s.id]));

  const completeStep = async (choiceLabel: string, feePath?: "pay_fee" | "fee_waiver") => {
    setBusy(true);
    try {
      if (feePath) {
        await api.putS07(caseData.id, {
          fee_path: feePath,
          unable_to_afford: feePath === "fee_waiver" ? true : undefined,
        }).catch(() => null);
        setFeeBadge(feePath === "fee_waiver" ? "TRCP 145 Waiver" : "Standard Fee");
        bumpGate();
      }
      setDone((prev) => ({ ...prev, [cur.id]: choiceLabel }));
      if (idx < steps.length - 1) setIdx(idx + 1);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="final-box">
      <div className="edu-head">
        <h4 style={{ margin: 0 }}>Mandatory Supporting Filings (1 at a Time)</h4>
        <span className="chip chip-mini chip-on">
          {Object.keys(done).length} / {steps.length} Ready
        </span>
      </div>

      {/* Gated step progress pills — next step unlocks only after current step is confirmed */}
      <div className="pick-row" style={{ marginTop: 8, marginBottom: 10 }}>
        {steps.map((s, i) => {
          const unlocked = i === 0 || Boolean(done[steps[i - 1].id]);
          const finished = Boolean(done[s.id]);
          return (
            <button
              key={s.id}
              type="button"
              disabled={!unlocked}
              className={"chip chip-mini" + (i === idx ? " chip-on" : "")}
              onClick={() => unlocked && setIdx(i)}
            >
              {finished ? "✓ " : unlocked ? `${i + 1}. ` : "🔒 "}
              {s.title}
            </button>
          );
        })}
      </div>

      {/* Active Gated Step Card with Full Edu Coverage */}
      <div className="locker">
        <div className="edu-head">
          <div className="locker-title">
            Step {idx + 1} of {steps.length} · {cur.title} ({cur.rule})
          </div>
          <button
            type="button"
            className="pencil"
            aria-label="Read supporting document explanation aloud"
            onClick={() => speak(`${cur.title}. ${cur.what} ${cur.why} If missed: ${cur.missed}`)}
          >
            🔊
          </button>
        </div>

        <p className="hint" style={{ marginTop: 6 }}>
          <b>What it is:</b> {cur.what}
        </p>
        <p className="hint">
          <b>Why the clerk requires it:</b> {cur.why}
        </p>
        <p className="hint">
          <b>If missed:</b> {cur.missed}
        </p>

        {cur.pdfUrl ? (
          <a className="tap tap-go doc-link" href={cur.pdfUrl} download style={{ marginBottom: 8 }}>
            {cur.pdfLabel}
          </a>
        ) : null}

        {cur.extraLinks ? (
          <div className="pick-row" style={{ marginBottom: 8 }}>
            {cur.extraLinks.map((lnk) => (
              <a key={lnk.url} className="chip chip-mini" href={lnk.url} download>
                {lnk.label}
              </a>
            ))}
          </div>
        ) : null}

        <div className="pick-row">
          <button
            type="button"
            className={"chip" + (done[cur.id] === cur.doneLabel ? " chip-on" : "")}
            disabled={busy}
            onClick={() => void completeStep(cur.doneLabel, cur.isFeeStep ? "pay_fee" : undefined)}
          >
            {cur.doneLabel}
          </button>
          {cur.altLabel ? (
            <button
              type="button"
              className={"chip" + (done[cur.id] === cur.altLabel ? " chip-on" : "")}
              disabled={busy}
              onClick={() => void completeStep(cur.altLabel!, cur.isFeeStep ? "fee_waiver" : undefined)}
            >
              {cur.altLabel}
            </button>
          ) : null}
        </div>
      </div>

      {allDone ? (
        <div style={{ marginTop: 10 }}>
          <p className="run-badge">✓ All mandatory supporting filings &amp; court costs are ready for eFileTexas.</p>
          <button type="button" className="tap tap-go" onClick={() => view("S08")}>
            🏛️ Walk to Room 1 · Clerk&apos;s Office to File (S08)
          </button>
        </div>
      ) : null}
    </div>
  );
}
