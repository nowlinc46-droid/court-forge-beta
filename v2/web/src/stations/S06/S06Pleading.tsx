import { useEffect, useState } from "react";
import { api, ApiError, type S06Data } from "../../api";
import { TapButton } from "../../input/primitives";
import { VoiceCapture } from "../../input/VoiceCapture";
import { useUi } from "../../store";

/** Station 6 actions: Drafting Table (Twin DRAFT / FINAL notebooks) + 6-drawer Motion Filing Cabinets. */
export function S06Pleading(props: { locked: boolean }) {
  const { caseData, bumpGate, setDraftBadge } = useUi();
  const [data, setData] = useState<S06Data | null>(null);
  const [tab, setTab] = useState<"draft" | "final">("draft");
  const [openDrawer, setOpenDrawer] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  const accept = (d: S06Data) => {
    setData(d);
    if (d.status === "final" || d.status === "filed") {
      setTab("final");
      setDraftBadge(`FINAL · ${d.doc_type === "answer" ? "Answer" : "Petition"}`);
    } else {
      setDraftBadge(`DRAFT · ${d.doc_type === "answer" ? "Answer" : "Petition"}`);
    }
  };

  useEffect(() => {
    if (caseData) api.getS06(caseData.id).then(accept).catch(() => setErr("Could not load your Drafting Table."));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [caseData?.id]);

  if (!caseData) return null;
  if (props.locked) return <p className="soon">The Drafting Table unlocks after Station 5. Its lesson is open now.</p>;
  if (!data) return <p className="soon">Opening your notebooks…</p>;

  const id = caseData.id;
  const isDef = caseData.role === "defendant";

  const run = async (fn: () => Promise<S06Data>) => {
    setErr("");
    setBusy(true);
    try {
      accept(await fn());
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? [e.message, ...e.missing].join(" · ") : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="station-actions">
      <div className="nb-tabs" role="tablist" aria-label="Notebooks">
        <button type="button" role="tab" aria-selected={tab === "draft"} className={"nb-tab" + (tab === "draft" ? " nb-on" : "")} onClick={() => setTab("draft")}>
          📝 DRAFT Notebook
        </button>
        <button type="button" role="tab" aria-selected={tab === "final"} className={"nb-tab" + (tab === "final" ? " nb-on" : "")} onClick={() => setTab("final")}>
          📘 FINAL Notebook {data.status === "final" || data.status === "filed" ? "✓" : "🔒"}
        </button>
      </div>

      {data.notice ? <p className="run-badge">{data.notice}</p> : null}

      {tab === "draft" ? (
        <>
          <h4 className="step">
            1 · {isDef ? "Tap the defenses to include in your Original Answer" : "Tap the claims to include in your Original Petition"}
          </h4>
          <div className="pick-row">
            {data.catalog.map((c) => (
              <button
                key={c.code}
                type="button"
                className={"chip" + (c.selected ? " chip-on" : "")}
                aria-pressed={c.selected}
                disabled={busy}
                onClick={() => void run(() => api.toggleClaim(id, c.code))}
              >
                <span>{c.selected ? "✓ " : "+ "}{c.label}</span>
                <small>{c.rule_cite}</small>
              </button>
            ))}
          </div>

          <h4 className="step">2 · Facts &amp; exhibits pulled from Stations 2 &amp; 4</h4>
          {data.facts.length ? (
            <ul className="draft-list">
              {data.facts.map((f) => (
                <li key={f.id}>• {f.text}</li>
              ))}
            </ul>
          ) : (
            <p className="hint">No confirmed facts yet — add one by voice below.</p>
          )}
          <VoiceCapture
            busy={busy}
            label="Add another fact to this draft by voice (optional)"
            submitLabel="✓ Add to DRAFT"
            onText={(t) => run(() => api.addDraftFact(id, t))}
          />

          <h4 className="step">3 · Gate B Checklist (eFile-Ready Verification)</h4>
          <ul className="check-list">
            {data.checks.map((c) => (
              <li key={c.id} className={c.ok ? "chk-ok" : "chk-no"}>
                {c.ok ? "✓" : "○"} {c.label}
              </li>
            ))}
          </ul>

          <TapButton tone="go" disabled={busy || !data.gate_b_ready} onTap={() => void run(() => api.promoteS06(id))}>
            {data.status === "final" ? "✓ In FINAL Notebook (re-verify)" : "Promote DRAFT → FINAL Notebook"}
          </TapButton>
        </>
      ) : (
        <div className="final-box">
          <h4>{data.doc_title}</h4>
          {data.status === "final" || data.status === "filed" ? (
            <>
              <p className="run-badge">✓ Verified eFile-ready (TRCP 57 signature block &amp; TRCP 21c redaction applied).</p>
              <div className="sig-preview">
                <b>TRCP 57 Signature Block:</b>
                <div>/s/ {data.contact.name}</div>
                <div>{data.contact.address}</div>
                <div>{data.contact.phone} · {data.contact.email}</div>
              </div>
              <a className="tap tap-go doc-link" href={data.docx_url} download>
                ⬇ Download {data.doc_title} (.docx)
              </a>
            </>
          ) : (
            <p className="hint">Complete the Gate B checklist in the DRAFT notebook first to unlock your FINAL pleading.</p>
          )}
        </div>
      )}

      <div className="cabinets">
        <h4 className="step">Motion Templates · 2 Filing Cabinets (Blank Fillable PDFs)</h4>
        <p className="hint">Tap a drawer to open blank AcroForm PDFs for later motions (opens in Acrobat or your browser).</p>
        {data.drawers.map((dr) => {
          const isOpen = openDrawer === dr.id;
          return (
            <div key={dr.id} className="drawer">
              <button type="button" className="drawer-btn" onClick={() => setOpenDrawer(isOpen ? null : dr.id)}>
                <span>Cabinet {dr.cabinet} · {dr.label}</span>
                <span>{isOpen ? "▾" : "▸"} {dr.templates.length}</span>
              </button>
              {isOpen ? (
                <ul className="drawer-items">
                  {dr.templates.map((t) => (
                    <li key={t.id}>
                      <a href={t.pdf_url} target="_blank" rel="noreferrer">
                        📄 {t.title} <small>({t.rule_citation})</small>
                      </a>
                    </li>
                  ))}
                </ul>
              ) : null}
            </div>
          );
        })}
      </div>

      {err ? <p className="error">{err}</p> : null}
    </div>
  );
}
