import { useEffect, useState } from "react";
import { api, ApiError, type S08Data } from "../../api";
import { DropZone } from "../../input/cards";
import { TapButton } from "../../input/primitives";
import { VoiceCapture } from "../../input/VoiceCapture";
import { useUi } from "../../store";

/** Station 8 actions: Clerk Window 1 — eFileTexas preflight, receipt drop (auto cause number), and Gate C confirmation. */
export function S08EFile(props: { locked: boolean }) {
  const { caseData, bumpGate, setClerkBadge } = useUi();
  const [data, setData] = useState<S08Data | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  const accept = (d: S08Data) => {
    setData(d);
    if (d.filing_status === "filed") {
      setClerkBadge(d.cause_number ? `Cause ${d.cause_number}` : "FILED");
    }
  };

  useEffect(() => {
    if (caseData) api.getS08(caseData.id).then(accept).catch(() => setErr("Could not load Clerk Window 1."));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [caseData?.id]);

  if (!caseData) return null;
  if (props.locked) return <p className="soon">Clerk Window 1 unlocks after Station 7. Its lesson is open now.</p>;
  if (!data) return <p className="soon">Approaching Clerk Window 1…</p>;

  const id = caseData.id;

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
      <h4 className="step">1 · Download your verified eFile packet</h4>
      {data.has_final_draft ? (
        <div className="pick-row">
          <a className="tap tap-go doc-link" href={data.docx_url} download onClick={() => void run(() => api.putS08Checklist(id, { downloaded: true }))}>
            ⬇ {data.doc_title} (.docx)
          </a>
          {data.has_waiver ? (
            <a className="tap tap-plain doc-link" href={data.waiver_docx_url} download>
              ⬇ Statement of Inability (TRCP 145 .docx)
            </a>
          ) : null}
        </div>
      ) : (
        <p className="error">Your pleading is still in DRAFT. Return to Station 6 to promote it to FINAL, or tap "Filed outside app" below.</p>
      )}

      <h4 className="step">2 · One-tap eFileTexas checklist</h4>
      <div className="pick-row">
        <button
          type="button"
          className={"chip chip-mini" + (data.checklist.downloaded ? " chip-on" : "")}
          onClick={() => void run(() => api.putS08Checklist(id, { downloaded: !data.checklist.downloaded }))}
        >
          <span>{data.checklist.downloaded ? "✓ " : "○ "}Packet downloaded</span>
        </button>
        <button
          type="button"
          className={"chip chip-mini" + (data.checklist.redacted ? " chip-on" : "")}
          onClick={() => void run(() => api.putS08Checklist(id, { redacted: !data.checklist.redacted }))}
        >
          <span>{data.checklist.redacted ? "✓ " : "○ "}Private numbers hidden (TRCP 21c)</span>
        </button>
      </div>

      <h4 className="step">3 · Log your filing receipt &amp; Cause Number</h4>
      {data.notice ? <p className="run-badge">{data.notice}</p> : null}
      {data.filing_status === "filed" ? (
        <p className="run-badge">
          ✓ Marked FILED {data.cause_number ? `· Cause No. ${data.cause_number}` : ""}
        </p>
      ) : null}

      <DropZone
        busy={busy}
        label="Drop your eFileTexas stamped receipt (PDF, image, or text)"
        hint="We automatically scan the receipt for your Cause Number."
        accept=".pdf,.txt,image/*"
        onFile={(f) => void run(() => api.uploadS08Receipt(id, f))}
      />

      <VoiceCapture
        busy={busy}
        label="Or say your Cause Number (optional)"
        prompt="Example: 26-JC2-01877"
        submitLabel="✓ Confirm Filed with Cause No."
        onText={(t) => run(() => api.confirmS08Filed(id, { cause_number: t }))}
      />

      {data.filing_status !== "filed" ? (
        <div className="pick-row">
          <TapButton
            tone="plain"
            disabled={busy || !data.has_final_draft}
            onTap={() => void run(() => api.confirmS08Filed(id, {}))}
          >
            ✓ I filed it — receipt coming later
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
