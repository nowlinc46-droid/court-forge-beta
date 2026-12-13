import { useEffect, useState } from "react";
import { api, ApiError, type S06Data } from "../../api";
import { speak } from "../../edu/speak";
import { DropZone } from "../../input/cards";
import { TapButton } from "../../input/primitives";
import { VoiceCapture } from "../../input/VoiceCapture";
import { useUi } from "../../store";
import { MotionPreflightStudio } from "../MotionPreflightStudio";
import { SupportingDocsQueue } from "./SupportingDocsQueue";

/** Station 6 Workshop: 1 · Verified Texas Example -> 2 · Personalized Build Map -> 3 · Compare Your PDF (+ Motion Cabinets). */
export function S06Pleading(props: { locked: boolean }) {
  const { caseData, bumpGate, setDraftBadge } = useUi();
  const [data, setData] = useState<S06Data | null>(null);
  const [tab, setTab] = useState<"example" | "map" | "compare" | "support">("map");
  const [openDrawer, setOpenDrawer] = useState<string | null>(null);
  const [cabinetTab, setCabinetTab] = useState<"pdfs" | "preflight">("pdfs");
  const [signedTrcp57, setSignedTrcp57] = useState(false);
  const [copiedStep, setCopiedStep] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  const accept = (d: S06Data) => {
    setData(d);
    if (d.status === "final" || d.status === "filed") {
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
  if (!data) return <p className="soon">Opening your workshop…</p>;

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

  const copyText = (step: number, text: string) => {
    if (navigator.clipboard?.writeText) void navigator.clipboard.writeText(text);
    setCopiedStep(step);
    setTimeout(() => setCopiedStep(null), 2000);
  };

  return (
    <div className="station-actions">
      <div className="nb-tabs nb-tabs-3" role="tablist" aria-label="Drafting Workshop" style={{ gridTemplateColumns: "repeat(4, minmax(0, 1fr))" }}>
        <button type="button" role="tab" aria-selected={tab === "example"} className={"nb-tab" + (tab === "example" ? " nb-on" : "")} onClick={() => setTab("example")}>
          📖 1 · Example
        </button>
        <button type="button" role="tab" aria-selected={tab === "map"} className={"nb-tab" + (tab === "map" ? " nb-on" : "")} onClick={() => setTab("map")}>
          🗺️ 2 · Map
        </button>
        <button type="button" role="tab" aria-selected={tab === "compare"} className={"nb-tab" + (tab === "compare" ? " nb-on" : "")} onClick={() => setTab("compare")}>
          🔍 3 · Pre-Flight {data.status === "final" || data.status === "filed" ? "✓" : ""}
        </button>
        <button type="button" role="tab" aria-selected={tab === "support"} className={"nb-tab" + (tab === "support" ? " nb-on" : "")} onClick={() => setTab("support")}>
          📋 4 · Support Docs
        </button>
      </div>

      {data.notice ? <p className="run-badge">{data.notice}</p> : null}

      {/* ---------- TAB 1: VERIFIED TEXAS EXAMPLE ---------- */}
      {tab === "example" && data.verified_example ? (
        <div>
          <div className="edu-head">
            <h4>{data.verified_example.title}</h4>
            <button
              type="button"
              className="pencil"
              aria-label="Read example aloud"
              onClick={() =>
                speak(
                  `${data.verified_example!.title}. ` +
                    data.verified_example!.sections.map((sec) => `${sec.heading}. ${sec.why}`).join(" "),
                )
              }
            >
              🔊
            </button>
          </div>
          <p className="hint">Study how each section is structured ({data.verified_example.rule_basis}), then switch to <b>2 · Build Map</b>.</p>
          {data.verified_example.sections.map((sec) => (
            <div key={sec.heading} className="locker">
              <div className="locker-title">{sec.heading}</div>
              <pre className="sample-pre">{sec.sample}</pre>
              <p className="hint" style={{ marginBottom: 0 }}>
                <b>Why clerks check this:</b> {sec.why}
              </p>
            </div>
          ))}
        </div>
      ) : null}

      {/* ---------- TAB 2: PERSONALIZED BUILD MAP ---------- */}
      {tab === "map" ? (
        <>
          <h4 className="step">
            1 · {isDef ? "Tap the defenses to include in your Build Map" : "Tap the claims to include in your Build Map"}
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

          <h4 className="step">2 · Your Personalized Build Map (1-tap copy into your own PDF)</h4>
          {data.damages_summary && (data.damages_summary.claimed_total > 0 || data.damages_summary.offers_total > 0) ? (
            <div className="ledger-bar">
              <b>Claimed Damages:</b> ${data.damages_summary.claimed_total.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
              {data.damages_summary.offers_total > 0
                ? ` · Offers excluded: $${data.damages_summary.offers_total.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
                : ""}
            </div>
          ) : null}

          {(data.build_map ?? []).map((sec) => (
            <div key={sec.step} className={"locker" + (sec.ready ? " card-ok" : "")}>
              <div className="edu-head">
                <span className="locker-title">
                  {sec.ready ? "✓ " : "○ "}Step {sec.step} · {sec.heading}
                </span>
                <button type="button" className="chip chip-mini" onClick={() => copyText(sec.step, sec.copy_text)}>
                  {copiedStep === sec.step ? "✓ Copied" : "📋 Copy"}
                </button>
              </div>
              <pre className="sample-pre">{sec.copy_text}</pre>
            </div>
          ))}

          <VoiceCapture
            busy={busy}
            label="Add another fact to your Build Map by voice (optional)"
            submitLabel="✓ Add to Map"
            onText={(t) => run(() => api.addDraftFact(id, t))}
          />

          <h4 className="step">3 · Gate B Checklist &amp; Starter File</h4>
          <ul className="check-list">
            {data.checks.map((c) => (
              <li key={c.id} className={c.ok ? "chk-ok" : "chk-no"}>
                {c.ok ? "✓" : "○"} {c.label}
              </li>
            ))}
          </ul>

          <button
            type="button"
            className={"chip" + (signedTrcp57 ? " chip-on" : "")}
            aria-pressed={signedTrcp57}
            onClick={() => setSignedTrcp57((v) => !v)}
          >
            <span>{signedTrcp57 ? "✓ " : "○ "}I attest &amp; sign as /s/ {data.contact.name || "Pro Se Party"} (TRCP 57)</span>
            <small>Confirm your facts and contact block are accurate before finalizing</small>
          </button>

          <TapButton
            tone="go"
            disabled={busy || !data.gate_b_ready || !signedTrcp57}
            onTap={async () => {
              await run(() => api.promoteS06(id));
              setTab("compare");
            }}
          >
            {data.status === "final" ? "✓ In FINAL Notebook (re-verify)" : "Promote DRAFT → FINAL Notebook"}
          </TapButton>
        </>
      ) : null}

      {/* ---------- TAB 3: DROP & COMPARE YOUR PDF FOR READINESS ---------- */}
      {tab === "compare" ? (
        <div className="final-box">
          <h4>Compare Your Own PDF for eFile Readiness</h4>
          <p className="hint">
            Fill out the blank Texas fillable PDF using the Verified Example &amp; Build Map, then drop your finished PDF here to verify it against all 8 Texas clerk standards.
          </p>

          <DropZone
            busy={busy}
            label="Drop your finished PDF here to run the 8-point Readiness Check"
            hint="Checks searchable Letter PDF, TRCP 21c redaction, caption, TRCP 57 signature, and required sections."
            accept=".pdf"
            onFile={(f) => void run(() => api.compareS06Pdf(id, f))}
          />

          {data.pdf_compare ? (
            <div className="locker">
              <div className="edu-head">
                <b>Readiness Score: {data.pdf_compare.score}</b>
                <span className={"status " + (data.pdf_compare.ready ? "status-done" : "status-current")}>
                  {data.pdf_compare.ready ? "✓ Ready for eFileTexas" : "Fixes needed"}
                </span>
              </div>
              <ul className="check-list" style={{ marginTop: 8 }}>
                {data.pdf_compare.checks.map((c) => (
                  <li key={c.id} className={c.ok ? "chk-ok" : "chk-no"}>
                    {c.ok ? "✓" : "✕"} <b>{c.label}:</b> {c.detail}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}

          {data.status === "final" || data.status === "filed" ? (
            <>
              <p className="run-badge">✓ Checklist complete — review carefully before filing (TRCP 57 &amp; TRCP 21c).</p>
              <div className="sig-preview">
                <b>TRCP 57 Signature Block:</b>
                <div>/s/ {data.contact.name}</div>
                <div>{data.contact.address}</div>
                <div>{data.contact.phone} · {data.contact.email}</div>
              </div>
              <a
                className="tap tap-go doc-link"
                href={caseData.role === "defendant" ? "/api/v2/library42/tx_05_original_answer/pdf" : "/api/v2/library42/tx_01_original_petition/pdf"}
                download
              >
                ⬇ Download Blank Fillable {data.doc_title} (.pdf)
              </a>
            </>
          ) : null}
        </div>
      ) : null}

      {/* ---------- TAB 4: GATED 1-AT-A-TIME SUPPORTING DOCS & COURT COSTS ---------- */}
      {tab === "support" ? <SupportingDocsQueue /> : null}

      <div className="cabinets">
        <div className="edu-head">
          <h4 className="step" style={{ margin: 0 }}>Track Filing Forms &amp; Pre-Flight</h4>
        </div>
        <div className="pick-row" style={{ marginBottom: 6 }}>
          <button
            type="button"
            className={"chip chip-mini" + (cabinetTab === "pdfs" ? " chip-on" : "")}
            onClick={() => setCabinetTab("pdfs")}
          >
            📄 Core Track Fillable PDFs
          </button>
          <button
            type="button"
            className={"chip chip-mini" + (cabinetTab === "preflight" ? " chip-on" : "")}
            onClick={() => setCabinetTab("preflight")}
          >
            🔍 Side-by-Side Pre-Flight
          </button>
        </div>

        {cabinetTab === "preflight" ? (
          <MotionPreflightStudio caseId={id} />
        ) : (
          <>
            <p className="hint">Blank 1–2 page fillable Texas PDFs for your active track and its mandatory supporting filings (never app-drafted).</p>
            {data.drawers.map((dr) => {
              const CORE_DOCS = new Set([
                "tx_01_original_petition",
                "tx_02_civil_case_info_sheet",
                "tx_03_request_for_citation",
                "tx_04_statement_of_inability",
                "tx_05_original_answer",
                "tx_13_certificate_of_service",
              ]);
              const role = (caseData.role || "").toLowerCase();
              const tier = (caseData.court_tier || "").toLowerCase();
              const visible = dr.templates.filter(
                (t) =>
                  (!/^tx_\d+_/.test(t.id) || CORE_DOCS.has(t.id)) &&
                  (!role || t.party_tag.toLowerCase() === "both" || t.party_tag.toLowerCase() === role) &&
                  (!tier || !t.tiers || t.tiers.includes(tier)),
              );
              if (!visible.length) return null;
              const isOpen = openDrawer === dr.id;
              return (
                <div key={dr.id} className="drawer">
                  <button type="button" className="drawer-btn" onClick={() => setOpenDrawer(isOpen ? null : dr.id)}>
                    <span>Cabinet {dr.cabinet} · {dr.label}</span>
                    <span>{isOpen ? "▾" : "▸"} {visible.length}</span>
                  </button>
                  {isOpen ? (
                    <ul className="drawer-items">
                      {visible.map((t) => (
                        <li key={t.id}>
                          <a href={t.pdf_url} target="_blank" rel="noreferrer">
                            📄 {t.num ? `#${t.num} ` : ""}{t.title} <small>({t.rule_citation})</small>
                          </a>
                        </li>
                      ))}
                    </ul>
                  ) : null}
                </div>
              );
            })}
          </>
        )}
      </div>

      {err ? <p className="error">{err}</p> : null}
    </div>
  );
}
