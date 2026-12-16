import { useEffect, useRef, useState } from "react";
import { api, ApiError, type AuthMeData, type PublicCalcResult } from "../api";

declare global {
  interface Window {
    google?: {
      accounts?: {
        id?: {
          initialize: (cfg: {
            client_id: string;
            callback: (resp: { credential?: string }) => void;
          }) => void;
          renderButton: (el: HTMLElement, opts: Record<string, unknown>) => void;
        };
      };
    };
  }
}

/**
 * Clean Beta Entry Gate:
 * - Tab 1: Google 1-Tap Sign-In + Email & Password (zero email-server dependency) + optional Magic Code.
 * - Tab 2: Free Public Texas Limitations & Answer Deadline Calculator.
 * - Tab 3: Read-Only Interactive Demo Preview (synthetic Texas JP sample — zero DB writes, zero PII, zero AI burn).
 */
export function AuthGateModal(props: {
  auth: AuthMeData;
  forced?: boolean;
  intendedTrack?: "civil" | "municipal" | null;
  onClose: () => void;
  onAuthenticated: (activeCaseId: string) => void;
  onEnterDemo?: () => void;
}) {
  const [mode, setMode] = useState<"signin" | "demo" | "calc">("signin");
  const [calcKind, setCalcKind] = useState<"limitations" | "answer">("limitations");
  const [calcFam, setCalcFam] = useState("debt_contract");
  const [calcDate, setCalcDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [calcAmt, setCalcAmt] = useState("15000");
  const [calcTier, setCalcTier] = useState("county");
  const [calcRes, setCalcRes] = useState<PublicCalcResult | null>(null);
  const [step, setStep] = useState<"email" | "code">("email");
  const [authMethod, setAuthMethod] = useState<"register" | "login" | "magic">("register");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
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
  const googleBtnRef = useRef<HTMLDivElement | null>(null);
  const inviteCodeRef = useRef(inviteCode);
  inviteCodeRef.current = inviteCode;
  const googleClientId = (props.auth.google_client_id || "").trim();

  useEffect(() => {
    if (mode !== "signin" || !googleClientId) return;
    let cancelled = false;
    const renderGoogle = () => {
      if (cancelled || !googleBtnRef.current || !window.google?.accounts?.id) return;
      googleBtnRef.current.innerHTML = "";
      window.google.accounts.id.initialize({
        client_id: googleClientId,
        callback: async (resp: { credential?: string }) => {
          const cred = (resp.credential || "").trim();
          if (!cred) return;
          setErr("");
          setBusy(true);
          try {
            const res = await api.loginWithGoogle(cred, inviteCodeRef.current.trim());
            props.onAuthenticated(res.active_case_id);
          } catch (e) {
            setErr(e instanceof ApiError ? e.message : "Google sign-in failed. Please try again.");
          } finally {
            setBusy(false);
          }
        },
      });
      window.google.accounts.id.renderButton(googleBtnRef.current, {
        theme: "filled_black",
        size: "large",
        shape: "pill",
        width: 320,
        text: "continue_with",
      });
    };

    if (window.google?.accounts?.id) {
      renderGoogle();
      return () => { cancelled = true; };
    }

    const scriptId = "cf2-google-gsi-script";
    let script = document.getElementById(scriptId) as HTMLScriptElement | null;
    if (!script) {
      script = document.createElement("script");
      script.id = scriptId;
      script.src = "https://accounts.google.com/gsi/client";
      script.async = true;
      script.defer = true;
      document.head.appendChild(script);
    }
    const onLoad = () => renderGoogle();
    script.addEventListener("load", onLoad);
    return () => {
      cancelled = true;
      script?.removeEventListener("load", onLoad);
    };
  }, [mode, googleClientId]);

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
  const headerBrand =
    props.intendedTrack === "municipal"
      ? "🚦 SIGN IN FOR FREE CITY TICKET"
      : props.intendedTrack === "civil"
        ? "⚖️ SIGN IN FOR TEXAS CIVIL COURTHOUSE"
        : isMultiJur
          ? `⚖️ COURTFORGE · BETA (${enabledJurs.join(" · ")})`
          : "⚖️ COURTFORGE TX · TEXAS BETA";

  const submitPasswordAuth = async () => {
    setErr("");
    setNotice("");
    setBusy(true);
    try {
      const res =
        authMethod === "register"
          ? await api.registerWithPassword(email.trim(), password, inviteCode.trim())
          : await api.loginWithPassword(email.trim(), password);
      props.onAuthenticated(res.active_case_id);
    } catch (e) {
      setErr(
        e instanceof ApiError
          ? e.message
          : authMethod === "register"
            ? "Could not create account."
            : "Invalid email or password.",
      );
    } finally {
      setBusy(false);
    }
  };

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

        {/* Mode Switcher: Real Case Sign-In vs Free Public Calculator vs Demo Preview */}
        <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
          <button
            type="button"
            className={mode === "signin" ? "chip chip-mini chip-on" : "chip chip-mini"}
            style={{ flex: 1 }}
            onClick={() => setMode("signin")}
          >
            🔑 Sign In
          </button>
          <button
            type="button"
            className={mode === "calc" ? "chip chip-mini chip-on" : "chip chip-mini"}
            style={{ flex: 1 }}
            onClick={() => setMode("calc")}
          >
            🧮 Free Calculator
          </button>
          <button
            type="button"
            className={mode === "demo" ? "chip chip-mini chip-on" : "chip chip-mini"}
            style={{ flex: 1 }}
            onClick={() => setMode("demo")}
          >
            🎬 Demo
          </button>
        </div>

        {mode === "calc" ? (
          <div style={{ display: "flex", flexDirection: "column", gap: 9, fontSize: 12.5 }}>
            <div style={{ display: "flex", gap: 6 }}>
              <button
                type="button"
                className={calcKind === "limitations" ? "chip chip-mini chip-on" : "chip chip-mini"}
                style={{ flex: 1 }}
                onClick={() => { setCalcKind("limitations"); setCalcRes(null); }}
              >
                ⚖️ Court Tier &amp; Limitations
              </button>
              <button
                type="button"
                className={calcKind === "answer" ? "chip chip-mini chip-on" : "chip chip-mini"}
                style={{ flex: 1 }}
                onClick={() => { setCalcKind("answer"); setCalcRes(null); }}
              >
                🛡️ Served Answer Deadline
              </button>
            </div>
            {calcKind === "limitations" ? (
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8 }}>
                <select
                  aria-label="Claim family"
                  value={calcFam}
                  onChange={(e) => setCalcFam(e.target.value)}
                  style={{ gridColumn: "1 / -1", padding: "7px 9px", borderRadius: 7, background: "#0f172a", color: "#f8fafc", border: "1px solid rgba(148,163,184,0.35)" }}
                >
                  <option value="debt_contract">Breach of Contract / Unpaid Debt (4 yr)</option>
                  <option value="dtpa">Deceptive Trade Practices — DTPA (2 yr)</option>
                  <option value="personal_injury">Personal Injury / Premises Liability (2 yr)</option>
                  <option value="security_deposit">Security Deposit Bad Faith (4 yr)</option>
                  <option value="defamation_tx">Defamation / Libel (1 yr)</option>
                </select>
                <input
                  type="date"
                  aria-label="Incident date"
                  value={calcDate}
                  onChange={(e) => setCalcDate(e.target.value)}
                  style={{ padding: "7px 9px", borderRadius: 7, background: "#0f172a", color: "#f8fafc", border: "1px solid rgba(148,163,184,0.35)" }}
                />
                <input
                  type="number"
                  aria-label="Claimed amount in dollars"
                  placeholder="Amount ($)"
                  value={calcAmt}
                  onChange={(e) => setCalcAmt(e.target.value)}
                  style={{ padding: "7px 9px", borderRadius: 7, background: "#0f172a", color: "#f8fafc", border: "1px solid rgba(148,163,184,0.35)" }}
                />
              </div>
            ) : (
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8 }}>
                <select
                  aria-label="Court tier"
                  value={calcTier}
                  onChange={(e) => setCalcTier(e.target.value)}
                  style={{ padding: "7px 9px", borderRadius: 7, background: "#0f172a", color: "#f8fafc", border: "1px solid rgba(148,163,184,0.35)" }}
                >
                  <option value="jp">Justice Court (JP · 14 days)</option>
                  <option value="county">County Court at Law (Mon after 20d)</option>
                  <option value="district">District Court (Mon after 20d)</option>
                </select>
                <input
                  type="date"
                  aria-label="Date served"
                  value={calcDate}
                  onChange={(e) => setCalcDate(e.target.value)}
                  style={{ padding: "7px 9px", borderRadius: 7, background: "#0f172a", color: "#f8fafc", border: "1px solid rgba(148,163,184,0.35)" }}
                />
              </div>
            )}
            <button
              type="button"
              className="tap tap-go"
              disabled={busy}
              onClick={async () => {
                setBusy(true);
                setErr("");
                try {
                  const res = await api.runPublicCalculator({
                    mode: calcKind,
                    jurisdiction: "TX",
                    claim_family: calcFam,
                    incident_date: calcDate,
                    amount: Number(calcAmt || 0),
                    court_tier: calcTier,
                    served_date: calcDate,
                  });
                  setCalcRes(res);
                } catch (e) {
                  setErr(e instanceof ApiError ? e.message : "Could not calculate deadline.");
                } finally {
                  setBusy(false);
                }
              }}
            >
              ⏰ Calculate Exact Court Deadline (Free)
            </button>
            {calcRes ? (
              <div style={{ padding: "10px 12px", borderRadius: 9, background: "rgba(34,197,94,0.12)", border: "1px solid rgba(74,222,128,0.45)", display: "flex", flexDirection: "column", gap: 4 }}>
                <b style={{ color: "#86efac" }}>{calcRes.label}: {calcRes.due_date}</b>
                <div style={{ color: "#e2e8f0" }}><b>Court Tier:</b> {calcRes.tier_summary}</div>
                <div style={{ fontSize: 11.5, color: "#cbd5e1" }}><b>Rule:</b> {calcRes.rule_cite}{calcRes.roll_note ? ` · ${calcRes.roll_note}` : ""}</div>
                <div style={{ fontSize: 10.5, color: "#94a3b8" }}>{calcRes.disclaimer}</div>
                <button type="button" className="chip chip-mini chip-on" style={{ marginTop: 4 }} onClick={() => setMode("signin")}>
                  Start My Case in CourtForge →
                </button>
              </div>
            ) : null}
          </div>
        ) : mode === "demo" ? (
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
              {props.auth.invite_required
                ? "🔑 Ready for Your Real Case? Sign In with Beta Invite →"
                : "🔑 Ready for Your Real Case? Sign In to Start Free →"}
            </button>
          </div>
        ) : (
          <>
            <p style={{ margin: 0, fontSize: 13, color: "#cbd5e1", lineHeight: 1.5 }}>
              Start <b>free</b> — includes the <b>Free City Ticket Resolution Roadmap</b> and{" "}
              <b>Texas Civil Court Prep</b> (unlimited edits, Pre-Flight scans, and 1-tap Delete My Data anytime).
            </p>

            {googleClientId ? (
              <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 8 }}>
                <div ref={googleBtnRef} style={{ minHeight: 42 }} />
                <div style={{ fontSize: 11.5, color: "#94a3b8" }}>— or continue with email &amp; password —</div>
              </div>
            ) : null}

            <div style={{ display: "flex", gap: 6 }}>
              <button
                type="button"
                className={authMethod === "register" ? "chip chip-mini chip-on" : "chip chip-mini"}
                style={{ flex: 1 }}
                onClick={() => { setAuthMethod("register"); setErr(""); }}
              >
                ✨ Create Free Account
              </button>
              <button
                type="button"
                className={authMethod === "login" ? "chip chip-mini chip-on" : "chip chip-mini"}
                style={{ flex: 1 }}
                onClick={() => { setAuthMethod("login"); setErr(""); }}
              >
                🔑 Sign In
              </button>
            </div>

            {authMethod !== "magic" ? (
              <>
                <input
                  type="email"
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                  style={{ width: "100%", padding: "10px 12px", borderRadius: 8, fontSize: 14 }}
                />
                <input
                  type="password"
                  autoComplete={authMethod === "register" ? "new-password" : "current-password"}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder={authMethod === "register" ? "Create password (8+ characters)" : "Your password"}
                  style={{ width: "100%", padding: "10px 12px", borderRadius: 8, fontSize: 14 }}
                />
                {authMethod === "register" && props.auth.invite_required ? (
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
                  disabled={busy || !email.includes("@") || password.length < (authMethod === "register" ? 8 : 1)}
                  onClick={() => void submitPasswordAuth()}
                >
                  {busy
                    ? "Working…"
                    : authMethod === "register"
                      ? "✓ Create Free Account & Enter Courthouse"
                      : "✓ Sign In & Open My Case"}
                </button>
              </>
            ) : step === "email" ? (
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
