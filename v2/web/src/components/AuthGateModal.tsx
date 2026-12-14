import { useState } from "react";
import { api, ApiError, type AuthMeData } from "../api";

/**
 * Passwordless Magic-Link / 6-Digit Code Sign-In & Texas Beta Invite Gate.
 * Zero passwords (no reset lockouts) · 1 Free Beta Case with unlimited edits, scans, and Binder recompiles.
 */
export function AuthGateModal(props: {
  auth: AuthMeData;
  forced?: boolean;
  onClose: () => void;
  onAuthenticated: (activeCaseId: string) => void;
}) {
  const [step, setStep] = useState<"email" | "code">("email");
  const [email, setEmail] = useState("");
  const [inviteCode, setInviteCode] = useState("");
  const [code, setCode] = useState("");
  const [devCode, setDevCode] = useState("");
  const [notice, setNotice] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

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
      aria-label="CourtForge TX Magic Link Sign In"
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 115,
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
          width: "min(460px, 95vw)",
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
            🔑 PASSWORDLESS SIGN IN · TEXAS BETA
          </span>
          {!props.forced ? (
            <button type="button" className="chip chip-mini" onClick={props.onClose}>
              ✕ Close
            </button>
          ) : null}
        </div>

        <p style={{ margin: 0, fontSize: 13, color: "#cbd5e1", lineHeight: 1.5 }}>
          No passwords to forget. Enter your email for a 15-minute sign-in link &amp; 6-digit code — your{" "}
          <b>1 free beta case</b> syncs across phone and laptop with unlimited edits and Binder recompiles.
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

        {err ? <p className="error" style={{ margin: 0 }}>{err}</p> : null}
      </div>
    </div>
  );
}
