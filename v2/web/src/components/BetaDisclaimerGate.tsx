import { useState } from "react";

const STORAGE_KEY = "cf2.betaDisclosureAccepted.v1";

/**
 * First-launch Non-UPL & AI-Generated Content Disclosure gate (Tex. Gov't Code § 81.101(c)).
 * Shown once per browser; 1-tap acceptance, links directly to /privacy, /terms, and /disclaimer.
 */
export function BetaDisclaimerGate() {
  const [accepted, setAccepted] = useState<boolean>(() => {
    try {
      return localStorage.getItem(STORAGE_KEY) === "1";
    } catch {
      return true;
    }
  });

  if (accepted) return null;

  const accept = () => {
    try {
      localStorage.setItem(STORAGE_KEY, "1");
    } catch {
      // ignore storage quota errors
    }
    setAccepted(true);
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="CourtForge TX Non-UPL & AI Disclosure"
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 120,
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
          width: "min(560px, 95vw)",
          background: "#141a24",
          border: "2px solid #d4a843",
          borderRadius: 14,
          padding: "22px 24px",
          color: "#f4efe4",
          boxShadow: "0 24px 70px rgba(0,0,0,0.8)",
          display: "flex",
          flexDirection: "column",
          gap: 12,
        }}
      >
        <div style={{ fontSize: 12, fontWeight: 800, letterSpacing: 1.1, color: "#f2c14e" }}>
          ⚖️ COURTFORGE TX · TEXAS BETA NOTICE
        </div>
        <h2 style={{ margin: 0, fontSize: 19, color: "#fff8e8" }}>
          Self-Represented Organizer — Not Legal Advice
        </h2>
        <p style={{ margin: 0, fontSize: 13.5, lineHeight: 1.55, color: "#dbe3f0" }}>
          <b>Not a Law Firm (Tex. Gov&apos;t Code § 81.101(c)):</b> CourtForge TX provides Texas procedural education,
          statutory deadline math, blank fillable court forms, and clerical organization only. It does not give legal
          advice or predict court outcomes.
        </p>
        <p style={{ margin: 0, fontSize: 13.5, lineHeight: 1.55, color: "#dbe3f0" }}>
          <b>AI Disclosure &amp; Your Control:</b> AI is used only to draft clerical index suggestions after sensitive
          numbers are redacted (TRCP 21c). Every extracted party, date, and dollar figure stays <b>PENDING</b> until
          you tap <b>✓ Accept</b> or <b>✕ Cut</b>.
        </p>
        <p style={{ margin: 0, fontSize: 12.5, color: "#94a3b8" }}>
          Free to prepare · Optional compiled Case Binder artifact price shown upfront before download · Delete your
          case &amp; Vault files anytime in 1 tap.
        </p>
        <div style={{ display: "flex", gap: 14, fontSize: 12, flexWrap: "wrap" }}>
          <a href="/privacy" target="_blank" rel="noreferrer" style={{ color: "#93c5fd" }}>
            Privacy Policy
          </a>
          <a href="/terms" target="_blank" rel="noreferrer" style={{ color: "#93c5fd" }}>
            Terms of Use
          </a>
          <a href="/disclaimer" target="_blank" rel="noreferrer" style={{ color: "#93c5fd" }}>
            Non-UPL &amp; AI Notice
          </a>
        </div>
        <button type="button" className="tap tap-go" onClick={accept} style={{ marginTop: 4 }}>
          ✓ I Understand — Enter Texas Courthouse
        </button>
      </div>
    </div>
  );
}
