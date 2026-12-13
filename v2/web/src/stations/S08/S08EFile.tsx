import { useEffect, useState } from "react";
import { api, ApiError, type S08Data } from "../../api";
import { speak } from "../../edu/speak";
import { DropZone } from "../../input/cards";
import { DateTap } from "../../input/DateTap";
import { PickList, TapButton } from "../../input/primitives";
import { VoiceCapture } from "../../input/VoiceCapture";
import { useUi } from "../../store";
import { MotionPreflightStudio } from "../MotionPreflightStudio";

/** Station 8: 12-Step Texas eFileTexas Pre-Flight & Clerk-Review Loop (TRCP 21(f)). */
export function S08EFile(props: { locked: boolean }) {
  const { caseData, bumpGate, setClerkBadge } = useUi();
  const [data, setData] = useState<S08Data | null>(null);
  const [showMotionCheck, setShowMotionCheck] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  const accept = (d: S08Data) => {
    setData(d);
    if (d.filing_status === "filed") {
      setClerkBadge(d.cause_number ? `Cause ${d.cause_number}` : "FILED");
    }
  };

  useEffect(() => {
    if (!caseData) return;
    api.getS08(caseData.id).then(accept).catch(() => setErr("Could not load Clerk Window 1."));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [caseData?.id]);

  if (!caseData) return null;
  if (props.locked) return <p className="soon">Clerk Window 1 unlocks after Station 7. Its lesson is open now.</p>;
  if (!data) return <p className="soon">Approaching Clerk Window 1…</p>;

  const id = caseData.id;
  const pf = data.preflight;

  const run = async (fn: () => Promise<S08Data>) => {
    setErr("");
    setBusy(true);
    try {
      accept(await fn());
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="station-actions">
      {/* ---------- STEPS [1]-[6]: PRE-FLIGHT CHECKLIST ---------- */}
      <h4 className="step">Steps 1–6 · eFileTexas Pre-Flight Check</h4>
      {pf ? (
        <ul className="check-list">
          <li className={pf.signed ? "chk-ok" : "chk-no"}>
            {pf.signed ? "✓" : "○"} <b>[1] Signed (TRCP 21 / 57):</b> Name, address, phone &amp; email verified
          </li>
          <li className="chk-ok">
            ✓ <b>[2] Redaction (TRCP 21c):</b> SSN, DL &amp; account numbers shielded
          </li>
          <li className={pf.format_pdf ? "chk-ok" : "chk-no"}>
            {pf.format_pdf ? "✓" : "○"} <b>[3] Format (TRCP 21(f)):</b> Searchable 8.5×11" Letter PDF ready
          </li>
          <li className={pf.court_cause ? "chk-ok" : "chk-no"}>
            {pf.court_cause ? "✓" : "○"} <b>[4] Court &amp; Cause #:</b> {pf.court_cause_note}
          </li>
          <li className={pf.fee_attached ? "chk-ok" : "chk-no"}>
            {pf.fee_attached ? "✓" : "○"} <b>[6] Fee or Waiver (TRCP 145):</b> {data.has_waiver ? "TRCP 145 Waiver attached" : "Standard filing fee"}
          </li>
        </ul>
      ) : null}

      {/* Step [3] Blank Fillable PDF Downloads (100% user-filled, strictly non-UPL § 81.101(c)) */}
      {data.has_final_draft ? (
        <div className="pick-row">
          <a
            className="tap tap-go doc-link"
            href={caseData.role === "defendant" ? "/api/v2/library42/tx_05_original_answer/pdf" : "/api/v2/library42/tx_01_original_petition/pdf"}
            download
            onClick={() => void run(() => api.putS08Checklist(id, { downloaded: true }))}
          >
            ⬇ Download Blank Fillable {data.doc_title} (Letter PDF)
          </a>
          {data.has_waiver ? (
            <a className="tap tap-plain doc-link" href="/api/v2/library42/tx_04_statement_of_inability/pdf" download>
              ⬇ Blank Fillable Statement of Inability (TRCP 145 PDF)
            </a>
          ) : null}
        </div>
      ) : (
        <p className="error">Your pleading is still in DRAFT. Return to Station 6 to promote it to FINAL, or tap "Filed outside app" below.</p>
      )}

      {/* Compact shortcut to the Side-by-Side Motion Pre-Flight Studio (homed in Law Library Filing Cabinets S06) */}
      <div style={{ margin: "8px 0" }}>
        <button type="button" className="btn-secondary" onClick={() => setShowMotionCheck((v) => !v)}>
          {showMotionCheck ? "Hide Side-by-Side Motion Pre-Flight" : "🔍 Quick-Check a Motion PDF Side-by-Side (Law Library Studio)"}
        </button>
        {showMotionCheck ? <MotionPreflightStudio caseId={id} /> : null}
      </div>

      {/* Step [5] Filing Code Guide (#1 rejection cause) */}
      {data.filing_code_guide ? (
        <div className="role-note" style={{ marginTop: 10 }}>
          <div className="edu-head">
            <b>[5] Filing Code Guide (#1 Rejection Cause)</b>
            <button
              type="button"
              className="pencil"
              aria-label="Hear filing code tip"
              onClick={() =>
                speak(
                  `Picking the wrong Filing Code in eFileTexas is the number one reason clerks reject filings. Choose ${data.filing_code_guide!.primary}.`,
                )
              }
            >
              🔊
            </button>
          </div>
          <p style={{ margin: "4px 0" }}>
            Select: <b>{data.filing_code_guide.primary}</b>
            {data.filing_code_guide.companion ? ` + Companion: ${data.filing_code_guide.companion}` : ""}
          </p>
          <button
            type="button"
            className={"chip chip-mini" + (data.checklist.filing_code_confirmed ? " chip-on" : "")}
            disabled={busy}
            onClick={() => void run(() => api.putS08Checklist(id, { filing_code_confirmed: !data.checklist.filing_code_confirmed }))}
          >
            <span>{data.checklist.filing_code_confirmed ? "✓ Filing code noted" : "○ Confirm I see my Filing Code"}</span>
          </button>
        </div>
      ) : null}

      {/* ---------- STEPS [7]-[9]: SUBMIT, ENVELOPE & CLERK REVIEW ---------- */}
      <h4 className="step">Steps 7–9 · Submit on eFileTexas &amp; Track Clerk Review</h4>
      <a className="tap tap-plain doc-link" href="https://efiletexas.gov" target="_blank" rel="noreferrer">
        ↗ Open eFileTexas.gov (Step 7 · Submit Envelope)
      </a>

      <PickList
        label="[8] Did eFileTexas accept your envelope?"
        disabled={busy}
        value={data.envelope_status ?? ""}
        choices={[
          { id: "accepted", label: "✓ Envelope Accepted", hint: "Sent to Clerk for review" },
          { id: "tech_rejected", label: "⚠ Technical Rejection", hint: "Fix & resubmit — clock risk!" },
        ]}
        onPick={(envelope_status) => {
          if (envelope_status === "tech_rejected") {
            speak("Warning: a technical rejection means your filing date becomes the resubmission date. Fix the file format or size and resubmit immediately.");
          }
          void run(() => api.putS08Checklist(id, { envelope_status }));
        }}
      />

      {data.envelope_status === "tech_rejected" ? (
        <p className="error">
          <b>Clock Risk:</b> Technical rejections do not hold your filing date — the filing date will be your resubmission date. Re-download the searchable Letter PDF above and resubmit now.
        </p>
      ) : null}

      {data.envelope_status === "accepted" ? (
        <PickList
          label="[9] Clerk Review Result"
          disabled={busy}
          value={data.clerk_status ?? ""}
          choices={[
            { id: "accepted", label: "✓ Clerk Accepted & Stamped", hint: "Proceed to bind record below" },
            { id: "clerk_rejected", label: "⚠ Clerk Rejected", hint: "TRCP 21(f)(6) cure & resubmit" },
          ]}
          onPick={(clerk_status) => {
            if (clerk_status === "clerk_rejected") {
              speak("Under TRCP 21(f)(6), if the clerk rejects your filing, promptly fixing the reason and refiling per clerk instructions can preserve your original submission date.");
            }
            void run(() => api.putS08Checklist(id, { clerk_status }));
          }}
        />
      ) : null}

      {data.clerk_status === "clerk_rejected" && data.rejection_options ? (
        <div className="role-note">
          <PickList
            label="Tap the clerk's rejection reason (TRCP 21(f)(6) Cure):"
            disabled={busy}
            value={data.rejection_reason ?? ""}
            choices={data.rejection_options}
            onPick={(rejection_reason) => void run(() => api.putS08Checklist(id, { rejection_reason }))}
          />
          {data.rejection_cure ? (
            <p style={{ margin: "6px 0 0" }}>
              <b>Fix &amp; Resubmit:</b> {data.rejection_cure.fix}
            </p>
          ) : null}
        </div>
      ) : null}

      {/* ---------- STEPS [10]-[12]: FILE MARK & BIND RECORD ---------- */}
      <h4 className="step">Steps 10–12 · File Mark, Stamped Copy &amp; Cause Number</h4>
      {data.notice ? <p className="run-badge">{data.notice}</p> : null}
      {data.filing_status === "filed" ? (
        <p className="run-badge">
          {data.receipt_uploaded
            ? `✓ Stamped receipt bound${data.cause_number ? ` · Cause No. ${data.cause_number}` : ""}`
            : `✓ Self-reported filed (no receipt uploaded yet)${data.cause_number ? ` · Cause No. ${data.cause_number}` : ""}`}
        </p>
      ) : null}

      <DropZone
        busy={busy}
        label="Drop your file-stamped copy / eFileTexas receipt (PDF, image, or text)"
        hint="Auto-captures Cause Number and binds your official stamped copy to the case record."
        accept=".pdf,.txt,image/*"
        onFile={(f) => void run(() => api.uploadS08Receipt(id, f))}
      />

      {data.today ? (
        <DateTap
          label="Optional: tap the Clerk's File-Stamp Date (your official filing date)"
          value={data.file_stamp_date ?? null}
          max={data.today}
          onPick={(file_stamp_date) => void run(() => api.putS08Checklist(id, { file_stamp_date }))}
        />
      ) : null}

      <VoiceCapture
        busy={busy}
        label="Or say your assigned Cause Number"
        prompt="Example: 26-JC2-01877"
        submitLabel="✓ Bind Cause No. & Mark Filed"
        onText={(t) => run(() => api.confirmS08Filed(id, { cause_number: t }))}
      />

      {data.filing_status !== "filed" ? (
        <div className="pick-row">
          <TapButton
            tone="plain"
            disabled={busy || !data.has_final_draft}
            onTap={() => void run(() => api.confirmS08Filed(id, {}))}
          >
            ✓ I filed it — stamped copy coming later
          </TapButton>
          {!data.has_final_draft ? (
            <TapButton tone="plain" disabled={busy} onTap={() => void run(() => api.confirmS08Filed(id, { filed_outside_app: true }))}>
              ✓ Filed outside this app
            </TapButton>
          ) : null}
        </div>
      ) : null}

      {err ? <p className="error">{err}</p> : null}
    </div>
  );
}
