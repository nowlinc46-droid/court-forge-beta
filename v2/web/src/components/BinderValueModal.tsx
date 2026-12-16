import { useEffect, useState } from "react";
import { api, ApiError, type BinderPreviewData } from "../api";

/**
 * The Value Moment Modal:
 * Shown right when the user clicks Compile Interactive Case Binder.
 * - Previews their exact earned record (caption, single-summed total, facts, exhibits, ~9 Bates pages)
 * - Enforces Pipeline-Earned Gate (Intake + Clocks + 6/6 Scanner) in beta_earned mode
 * - Captures 1-tap Willingness-to-Pay ($49 -> Beta Tester: Free) and unlocks unlimited recompiles for this case.
 */
export function BinderValueModal(props: {
  caseId: string;
  onClose: () => void;
}) {
  const [preview, setPreview] = useState<BinderPreviewData | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  useEffect(() => {
    api.getBinderPreview(props.caseId).then(setPreview).catch(() => setErr("Could not load Binder preview."));
  }, [props.caseId]);

  const triggerDownload = (url: string) => {
    const a = document.createElement("a");
    a.href = url;
    a.download = "";
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
  };

  const unlockAndDownload = async (answer: "yes_anchor" | "lower_29" | "only_free" | "skip") => {
    setBusy(true);
    setErr("");
    try {
      const res = await api.betaUnlockBinder(props.caseId, answer);
      triggerDownload(res.download_url);
      props.onClose();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not unlock Binder PDF.");
    } finally {
      setBusy(false);
    }
  };

  const paywallMode = preview?.paywall_mode || "off";
  const needsPipeline = paywallMode === "beta_earned" && preview && !preview.unlocked && !preview.pipeline_earned;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Compile Interactive Case Binder"
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 110,
        background: "rgba(8, 12, 20, 0.88)",
        backdropFilter: "blur(6px)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: 18,
      }}
    >
      <div
        style={{
          width: "min(540px, 95vw)",
          background: "#141a24",
          border: "2px solid #d4a843",
          borderRadius: 14,
          padding: "20px 22px",
          color: "#f4efe4",
          boxShadow: "0 24px 70px rgba(0,0,0,0.8)",
          display: "flex",
          flexDirection: "column",
          gap: 12,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <span style={{ fontSize: 12, fontWeight: 800, letterSpacing: 1.1, color: "#f2c14e" }}>
            📘 INTERACTIVE CASE &amp; TRIAL BINDER
          </span>
          <button type="button" className="chip chip-mini" onClick={props.onClose}>
            ✕ Close
          </button>
        </div>

        {!preview ? (
          <p className="hint" style={{ margin: 0 }}>Preparing your Binder preview…</p>
        ) : (
          <>
            <div
              style={{
                padding: "12px 14px",
                borderRadius: 10,
                background: "rgba(31,58,95,0.32)",
                border: "1px solid rgba(212,168,67,0.45)",
                display: "flex",
                flexDirection: "column",
                gap: 4,
                fontSize: 13,
              }}
            >
              <b style={{ color: "#fff8e8", fontSize: 14.5 }}>{preview.caption}</b>
              <div style={{ color: "#cbd5e1" }}>
                Cause No. <b>{preview.cause_number}</b> · Claimed Total:{" "}
                <b style={{ color: "#f2c14e" }}>
                  ${Number(preview.claimed_total || 0).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                </b>
              </div>
              <div style={{ fontSize: 12, color: "#94a3b8" }}>
                {preview.accepted_facts} accepted facts · {preview.exhibits_count} exhibits · ~{preview.estimated_pages} Bates-stamped, hyperlinked PDF pages
              </div>
            </div>

            {needsPipeline ? (
              <div
                style={{
                  padding: "12px 14px",
                  borderRadius: 10,
                  background: "rgba(239,68,68,0.14)",
                  border: "1px solid #ef4444",
                  fontSize: 12.5,
                  color: "#fecaca",
                }}
              >
                <b>Complete these steps to earn your Free Beta Binder (unlimited recompiles for this case):</b>
                <ul style={{ margin: "6px 0 0", paddingLeft: 18 }}>
                  {(preview.pipeline_missing ?? []).map((m) => (
                    <li key={m}>{m}</li>
                  ))}
                </ul>
              </div>
            ) : paywallMode === "whop" && !preview.unlocked ? (
              <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                <div
                  style={{
                    display: "flex",
                    alignItems: "baseline",
                    justifyContent: "space-between",
                    padding: "10px 12px",
                    borderRadius: 9,
                    background: "rgba(212,168,67,0.14)",
                    border: "1px solid rgba(212,168,67,0.55)",
                  }}
                >
                  <div>
                    <b style={{ color: "#f2c14e", fontSize: 16 }}>One-Time Artifact: {preview.price_display}</b>
                  </div>
                  <span style={{ fontSize: 11, color: "#cbd5e1" }}>Unlimited recompiles for this case</span>
                </div>
                <p className="hint" style={{ margin: 0, color: "#cbd5e1" }}>
                  Preparing your case, deadlines, and vault is always free. To download the compiled Bates-stamped Case
                  Binder PDF, complete your one-time {preview.price_display} checkout on Whop using the{" "}
                  <b>same email</b> as your CourtForge account to auto-unlock.
                </p>
                <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                  <button
                    type="button"
                    className="tap tap-go"
                    style={{ flex: 1 }}
                    disabled={busy || !preview.checkout_url}
                    onClick={() => {
                      if (preview.checkout_url) {
                        window.open(preview.checkout_url, "_blank", "noopener,noreferrer");
                      }
                    }}
                  >
                    🔓 Unlock Compiled Binder on Whop ({preview.price_display})
                  </button>
                  <button
                    type="button"
                    className="chip chip-mini"
                    disabled={busy}
                    onClick={() => {
                      setBusy(true);
                      setErr("");
                      api
                        .getBinderPreview(props.caseId)
                        .then(setPreview)
                        .catch(() => setErr("Could not refresh unlock status."))
                        .finally(() => setBusy(false));
                    }}
                  >
                    ↻ Refresh Status
                  </button>
                </div>
              </div>
            ) : preview.unlocked && paywallMode !== "off" ? (
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                <p className="run-badge" style={{ margin: 0 }}>
                  ✓ Unlocked for this case — unlimited edits &amp; Binder recompiles.
                </p>
                <button
                  type="button"
                  className="tap tap-go"
                  onClick={() => {
                    triggerDownload(preview.download_url);
                    props.onClose();
                  }}
                >
                  ⬇ Download Compiled Interactive Case Binder (.pdf)
                </button>
              </div>
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                <div
                  style={{
                    display: "flex",
                    alignItems: "baseline",
                    justifyContent: "space-between",
                    padding: "10px 12px",
                    borderRadius: 9,
                    background: "rgba(34,197,94,0.12)",
                    border: "1px solid rgba(74,222,128,0.45)",
                  }}
                >
                  <div>
                    <span style={{ textDecoration: "line-through", color: "#94a3b8", fontSize: 14, marginRight: 8 }}>
                      {preview.price_display}
                    </span>
                    <b style={{ color: "#86efac", fontSize: 16 }}>Beta Tester: Free ($0)</b>
                  </div>
                  <span style={{ fontSize: 11, color: "#cbd5e1" }}>Unlimited recompiles for this case</span>
                </div>

                <div style={{ fontSize: 13, fontWeight: 700, color: "#fff8e8" }}>
                  Quick 1-tap question before download: would you have paid {preview.price_display} for this compiled Binder?
                </div>

                <div style={{ display: "flex", flexDirection: "column", gap: 7 }}>
                  <button
                    type="button"
                    className="tap tap-go"
                    disabled={busy}
                    onClick={() => void unlockAndDownload("yes_anchor")}
                  >
                    ✓ Yes — worth {preview.price_display} (Download Binder PDF)
                  </button>
                  <button
                    type="button"
                    className="chip"
                    disabled={busy}
                    onClick={() => void unlockAndDownload("lower_29")}
                  >
                    ≈ Maybe — closer to $29 (Download Binder PDF)
                  </button>
                  <button
                    type="button"
                    className="chip"
                    disabled={busy}
                    onClick={() => void unlockAndDownload("only_free")}
                  >
                    ✕ No — I&apos;d only use it free (Download Binder PDF)
                  </button>
                </div>

                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void unlockAndDownload("skip")}
                  style={{
                    background: "none",
                    border: "none",
                    color: "#94a3b8",
                    fontSize: 12,
                    cursor: "pointer",
                    textDecoration: "underline",
                    alignSelf: "center",
                  }}
                >
                  Skip question &amp; download PDF
                </button>
              </div>
            )}
          </>
        )}

        {err ? <p className="error" style={{ margin: 0 }}>{err}</p> : null}
      </div>
    </div>
  );
}
