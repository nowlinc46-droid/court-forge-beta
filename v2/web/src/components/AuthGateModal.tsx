import { useEffect, useState } from "react";
import { api, ApiError, type AuthMeData } from "../api";

/**
 * Clean Beta Entry Gate:
 * - Tab 1: Passwordless Magic-Link / 6-Digit Code Sign-In (+ Beta Invite Code) -> 1 real case, unlimited edits & compiles.
 * - Tab 2: Read-Only Interactive Demo Preview (synthetic Texas JP sample — zero DB writes, zero PII, zero AI burn).
 */
export function AuthGateModal(props: {
  auth: AuthMeData;
  forced?: boolean;
  onClose: () => void;
  onAuthenticated: (activeCaseId: string) => void;
  onEnterDemo?: () => void;
}) {
  const [mode, setMode] = useState<"signin" | "demo">("signin");
  const [step, setStep] = useState<"email" | "code">("email");
  const [email, setEmail] = useState("");
  const [inviteCode, setInviteCode] = useState(() => {
    try {
      return new URLSearchParams(window.location.search).get("invite")?.trim() || "";
    } catch {
      return "";
    }
  });
  const [code, setCode] = useState("");
  const [devCode, setDevCode] = useState("");
  const [notice, setNotice] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [enabledJurs, setEnabledJurs] = useState<string[]>(["TX"]);

  useEffect(() => {
    void api
      .getJurisdictions()
      .then((r) => {
        const codes = (r.enabled || []).map((j) => j.code);
        if (codes.length) setEnabledJurs(codes);
      })
      .catch(() => null);
  }, []);

  const isMultiJur = enabledJurs.length > 1;
  const headerBrand = isMultiJur
    ? `⚖️ COURTFORGE · BETA (${enabledJurs.join(" · ")})`
    : "⚖️ COURTFORGE TX · TEXAS BETA";

  const requestCode = async () => {
    setErr("");
    setNotice("");
    setBusy(true);
    try {
      const res = await api.requestMagicLink(email.trim(), inviteCode.trim());
      setNotice(res.notice);
      if (res.dev_code) {
        setDevCode(res.dev_code);
        setCode(res.dev_code);
      }
      setStep("code");
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not send sign-in code.");
    } finally {
      setBusy(false);
    }
  };

  const verifyCode = async () => {
    setErr("");
    setBusy(true);
    try {
      const res = await api.verifyMagicLink({ email: email.trim(), code: code.trim() });
      props.onAuthenticated(res.active_case_id);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Invalid or expired code.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="CourtForge TX Sign In or Demo Preview"
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 115,
        background: "rgba(8, 12, 20, 0.9)",
        backdropFilter: "blur(6px)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: 18,
      }}
    >
      <div
        style={{
          width: "min(520px, 95vw)",
          maxHeight: "90vh",
          overflowY: "auto",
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
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
          <span style={{ fontSize: 12, fontWeight: 800, letterSpacing: 1.1, color: "#f2c14e" }}>
            {headerBrand}
          </span>
          {!props.forced ? (
            <button type="button" className="chip chip-mini" onClick={props.onClose}>
              ✕ Close
            </button>
          ) : null}
        </div>

        {/* Mode Switcher: Real Case Sign-In vs Zero-Data Demo Preview */}
        <div style={{ display: "flex", gap: 8 }}>
          <button
            type="button"
            className={mode === "signin" ? "chip chip-mini chip-on" : "chip chip-mini"}
            style={{ flex: 1 }}
            onClick={() => setMode("signin")}
          >
            🔑 Sign In (Your Real Case)
          </button>
          <button
            type="button"
            className={mode === "demo" ? "chip chip-mini chip-on" : "chip chip-mini"}
            style={{ flex: 1 }}
            onClick={() => setMode("demo")}
          >
            🎬 Explore Sample Demo
          </button>
        </div>

        {mode === "demo" ? (
          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            <p style={{ margin: 0, fontSize: 13, color: "#cbd5e1", lineHeight: 1.5 }}>
              <b>Sample Case (Read-Only Demo · Zero Data Saved):</b> See how CourtForge TX takes a plain-English
              Texas dispute from Intake to a Bates-stamped Case Binder without legal advice.
            </p>
            <div
              style={{
                padding: "11px 13px",
                borderRadius: 10,
                background: "rgba(31,58,95,0.34)",
                border: "1px solid rgba(212,168,67,0.45)",
                display: "flex",
                flexDirection: "column",
                gap: 6,
                fontSize: 12.5,
              }}
            >
              <b style={{ color: "#fff8e8" }}>Tamara Ellis v. Lone Star Movers LLC · Travis County JP Precinct 2</b>
              <div>• <b>Stage 1 (Intake):</b> Role tapped (Plaintiff), TRCP 21c PII redacted, 5-type money ledger separates <code>DAMAGES ($4,340.00)</code> from <code>QUOTE</code>, <code>PAID</code>, and <code>OFFER (TRE 408)</code>.</div>
              <div>• <b>Stage 2 (Clocks):</b> Deterministic Texas limitations &amp; 60-day DTPA notice computed with TRCP 4 weekend/holiday rollovers + <code>.ics</code> calendar export.</div>
              <div>• <b>Stage 4 (Clerk&apos;s Window):</b> Blank fillable Texas PDFs + live 6-gate PyMuPDF Scanner bar (halts on exact Page/Line mismatch; green stamp only when recomputed true).</div>
              <div>• <b>Stages 5–7 (Service → Answer/Default → Courtroom):</b> Return of Service starts Answer Clock; operable Fork A (Answer) &amp; Fork B (Default); Signed Judgment &amp; 9-page hyperlinked Bates Case Binder.</div>
            </div>
            {props.onEnterDemo ? (
              <button type="button" className="tap tap-go" onClick={props.onEnterDemo}>
                ▶ Enter Live Sample Courthouse (Read-Only)
              </button>
            ) : null}
            <button type="button" className="chip chip-mini" onClick={() => setMode("signin")}>
              🔑 Ready for Your Real Case? Sign In with Beta Invite →
            </button>
          </div>
        ) : (
          <>
            <p style={{ margin: 0, fontSize: 13, color: "#cbd5e1", lineHeight: 1.5 }}>
              Sign in <b>before</b> entering real case facts — zero passwords, zero lost work. Your account includes{" "}
              <b>1 full Texas case</b> with unlimited edits, Pre-Flight scans, and Binder recompiles.
            </p>

            {step === "email" ? (
              <>
                <input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                  style={{ width: "100%", padding: "10px 12px", borderRadius: 8, fontSize: 14 }}
                />
                {props.auth.invite_required ? (
                  <input
                    type="text"
                    value={inviteCode}
                    onChange={(e) => setInviteCode(e.target.value)}
                    placeholder="Texas Beta Invite Code (required for new accounts)"
                    style={{ width: "100%", padding: "10px 12px", borderRadius: 8, fontSize: 14 }}
                  />
                ) : null}
                <button
                  type="button"
                  className="tap tap-go"
                  disabled={busy || !email.includes("@")}
                  onClick={() => void requestCode()}
                >
                  {busy ? "Sending…" : "✉ Send Magic Link & 6-Digit Code"}
                </button>
              </>
            ) : (
              <>
                {notice ? <p className="run-badge" style={{ margin: 0 }}>{notice}</p> : null}
                {devCode ? (
                  <p className="hint" style={{ margin: 0, color: "#86efac" }}>
                    Local dev code pre-filled: <b>{devCode}</b>
                  </p>
                ) : null}
                <input
                  type="text"
                  value={code}
                  onChange={(e) => setCode(e.target.value)}
                  placeholder="Enter 6-digit code"
                  style={{ width: "100%", padding: "10px 12px", borderRadius: 8, fontSize: 16, letterSpacing: 3, textAlign: "center" }}
                />
                <div style={{ display: "flex", gap: 8 }}>
                  <button
                    type="button"
                    className="tap tap-go"
                    style={{ flex: 1 }}
                    disabled={busy || code.trim().length < 6}
                    onClick={() => void verifyCode()}
                  >
                    {busy ? "Verifying…" : "✓ Verify & Open My Case"}
                  </button>
                  <button type="button" className="chip chip-mini" onClick={() => setStep("email")}>
                    ← Back
                  </button>
                </div>
              </>
            )}
          </>
        )}

        {err ? <p className="error" style={{ margin: 0 }}>{err}</p> : null}
      </div>
    </div>
  );
}
