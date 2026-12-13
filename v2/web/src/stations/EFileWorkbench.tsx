import { useEffect, useState } from "react";
import { api, ApiError, type S06Data } from "../api";
import { DropZone } from "../input/cards";
import { useUi } from "../store";
import { SupportingDocsQueue } from "./S06/SupportingDocsQueue";
import { S08EFile } from "./S08/S08EFile";

/**
 * Room 2 Desk Computer — Pure Texas eFile Workbench (Non-UPL, Tex. Gov't Code § 81.101(c)).
 * Raw case intake & redaction live in Room 1's My Clerk Kiosk; this workstation is 100% eFile-focused:
 *  1) PDF Pre-Flight & Doc Ready Gate (blank 2-page PDF + 8-point eFileTexas rejection check)
 *  2) Supporting Docs & Court Costs Queue (1-at-a-time gated packet)
 *  3) eFileTexas Submit, Filing Code Guide, Cause Number & File-Stamped Receipt
 */
export function EFileWorkbench(props: {
  initialTab?: "preflight" | "support" | "submit";
  onOpenKiosk?: () => void;
  onNextStep?: () => void;
} = {}) {
  const { caseData, setCase, bumpGate, deskTabReq, setDeskTabReq } = useUi();
  const [tab, setTab] = useState<"preflight" | "support" | "submit">(props.initialTab ?? "preflight");
  const [s06, setS06] = useState<S06Data | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    if (!caseData) return;
    api.getS06(caseData.id).then(setS06).catch(() => null);
  }, [caseData?.id]);

  useEffect(() => {
    if (deskTabReq === "preflight") {
      setTab("preflight");
      setDeskTabReq(null);
    } else if (deskTabReq === "support") {
      setTab("support");
      setDeskTabReq(null);
    }
  }, [deskTabReq, setDeskTabReq]);

  if (!caseData) return null;
  const id = caseData.id;
  const isDef = caseData.role === "defendant";
  const blankPdfUrl = isDef
    ? "/api/v2/library42/tx_05_original_answer/pdf"
    : "/api/v2/library42/tx_01_original_petition/pdf";
  const blankPdfLabel = isDef
    ? "⬇ Download Blank 2-Page Original Answer (Doc #5 .pdf)"
    : "⬇ Download Blank 2-Page Original Petition (Doc #1 .pdf)";

  const alreadyFiled =
    Boolean(caseData.cause_number) ||
    ["filed", "served", "answered", "discovery", "mediation", "trial", "post_judgment"].includes(caseData.posture || "");

  const switchTier = async (tier: "jp" | "county" | "district") => {
    if (tier === caseData.court_tier) return;
    setBusy(true);
    setErr("");
    try {
      const updated = await api.saveS01(id, { court_tier: tier, unlock_prep: true });
      setCase(updated);
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not switch court tier.");
    } finally {
      setBusy(false);
    }
  };

  const handlePreflightPdf = async (file: File) => {
    setBusy(true);
    setErr("");
    setNotice("");
    try {
      const d6 = await api.compareS06Pdf(id, file);
      setS06(d6);
      bumpGate();
      if (d6.pdf_compare?.ready) {
        setNotice("✓ PDF passed eFileTexas Rejection Pre-Flight! Doc Ready Gate is now unlocked.");
      } else {
        setNotice("Pre-Flight check completed — fix any flagged items below before submitting.");
      }
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not run eFile pre-flight on that PDF.");
    } finally {
      setBusy(false);
    }
  };

  const pdfCheck = s06?.pdf_compare ?? null;
  const docReady = Boolean(pdfCheck?.ready);
  const canProceedToService = (docReady || alreadyFiled) && caseData.unlocked.includes("S09");

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      {/* Compact Court Tier + Track Header */}
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 10,
          padding: "10px 12px",
          borderRadius: 10,
          background: "rgba(31,58,95,0.28)",
          border: "1px solid rgba(212,168,67,0.4)",
        }}
      >
        <div>
          <div style={{ fontSize: 13, fontWeight: 700, color: "#f2c14e" }}>
            {isDef ? "Defendant Track · Original Answer (Doc #5)" : "Plaintiff Track · Original Petition (Doc #1)"}
          </div>
          <div className="hint" style={{ margin: 0 }}>
            Texas eFile Workbench · Blank fillable PDFs, 8-point rejection check, supporting packet &amp; eFileTexas gate
          </div>
        </div>
        <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
          {(
            [
              ["jp", "JP (≤$20k)"],
              ["county", "County Court"],
              ["district", "District Court"],
            ] as const
          ).map(([tier, label]) => (
            <button
              key={tier}
              type="button"
              disabled={busy}
              className={caseData.court_tier === tier ? "chip chip-mini chip-on" : "chip chip-mini"}
              onClick={() => void switchTier(tier)}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {alreadyFiled ? (
        <div
          style={{
            padding: "10px 12px",
            borderRadius: 10,
            background: "rgba(212,168,67,0.14)",
            border: "1px solid rgba(212,168,67,0.5)",
            fontSize: 12.5,
            color: "#f7e7c0",
          }}
        >
          <b>📌 Already-Filed Case Detected</b>
          {caseData.cause_number ? ` (Cause No. ${caseData.cause_number})` : ""} — You can jump straight to{" "}
          <b>3 · eFileTexas Submit &amp; Cause #</b> or pre-flight any motion/response PDF below.
        </div>
      ) : null}

      {/* 3 Pure eFile Workbench Tabs */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(3, minmax(0, 1fr))", gap: 8 }}>
        <button
          type="button"
          className={tab === "preflight" ? "chip chip-on" : "chip"}
          onClick={() => setTab("preflight")}
        >
          🔍 1 · PDF Pre-Flight
        </button>
        <button
          type="button"
          className={tab === "support" ? "chip chip-on" : "chip"}
          onClick={() => setTab("support")}
        >
          📋 2 · Support Docs
        </button>
        <button
          type="button"
          className={tab === "submit" ? "chip chip-on" : "chip"}
          onClick={() => setTab("submit")}
        >
          📤 3 · eFileTexas Gate
        </button>
      </div>

      {notice ? <p className="run-badge" style={{ margin: 0 }}>{notice}</p> : null}
      {err ? <p className="error" style={{ margin: 0 }}>{err}</p> : null}

      {tab === "preflight" ? (
        <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <div style={{ fontSize: 13.5, lineHeight: 1.5, color: "#e2e8f0" }}>
            Download your blank 2-page fillable Texas PDF, fill &amp; sign it using your organized case index, then drop your finished PDF below to verify every Texas eFileTexas rejection standard.
          </div>

          <a className="tap tap-go doc-link" href={blankPdfUrl} download style={{ textAlign: "center" }}>
            {blankPdfLabel}
          </a>

          <DropZone
            busy={busy}
            label="📄 Drop your finished PDF here for 8-Point eFile Rejection Pre-Flight"
            hint="Checks 8.5×11 Letter PDF, searchable text, TRCP 21c redaction, caption, TRCP 57 signature, and required sections."
            accept=".pdf"
            onFile={(f) => void handlePreflightPdf(f)}
          />

          {pdfCheck ? (
            <div
              style={{
                padding: 12,
                borderRadius: 10,
                background: "rgba(18,25,38,0.92)",
                border: pdfCheck.ready ? "1px solid rgba(74,222,128,0.55)" : "1px solid rgba(248,113,113,0.5)",
              }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
                <b style={{ color: pdfCheck.ready ? "#86efac" : "#fca5a5" }}>
                  {pdfCheck.ready ? "✓ eFile Pre-Flight PASSED" : "⚠ eFile Pre-Flight Needs Fixes"} ({pdfCheck.score})
                </b>
                <span style={{ fontSize: 12, color: "#cbd5e1" }}>{pdfCheck.page_count} page(s)</span>
              </div>
              <ul className="check-list" style={{ margin: 0 }}>
                {pdfCheck.checks.map((c) => (
                  <li key={c.id} className={c.ok ? "chk-ok" : "chk-no"}>
                    {c.ok ? "✓" : "✕"} <b>{c.label}:</b> {c.detail}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}

          {/* Doc Ready Gate */}
          <div
            style={{
              padding: 12,
              borderRadius: 10,
              background: docReady ? "rgba(34,197,94,0.14)" : "rgba(44,33,23,0.45)",
              border: docReady ? "1px solid rgba(74,222,128,0.55)" : "1px solid rgba(212,168,67,0.4)",
              display: "flex",
              flexDirection: "column",
              gap: 8,
            }}
          >
            <div style={{ fontSize: 13, fontWeight: 700, color: docReady ? "#86efac" : "#f2c14e" }}>
              {docReady
                ? "🔓 DOC READY GATE UNLOCKED — Primary PDF Passed Pre-Flight"
                : "🔒 DOC READY GATE — Drop your filled PDF above to pass eFile Pre-Flight"}
            </div>
            <button
              type="button"
              className="tap tap-go"
              disabled={!docReady && !alreadyFiled}
              onClick={() => setTab("support")}
            >
              {docReady || alreadyFiled ? "Continue to Supporting Docs Queue →" : "🔒 Pass Pre-Flight First"}
            </button>
          </div>
        </div>
      ) : tab === "support" ? (
        <SupportingDocsQueue />
      ) : (
        <S08EFile locked={false} />
      )}

      <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: 8, paddingTop: 4 }}>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
          {props.onOpenKiosk ? (
            <button type="button" className="chip chip-mini" onClick={props.onOpenKiosk}>
              🎙️ Open My Clerk Kiosk (Intake &amp; Redact)
            </button>
          ) : null}
          <a className="chip chip-mini chip-on doc-link" href={`/api/v2/cases/${id}/binder.pdf`} download>
            📘 Compile Case Binder (.pdf)
          </a>
        </div>
        {props.onNextStep ? (
          <button
            type="button"
            className="tap tap-go"
            disabled={!canProceedToService}
            title={
              canProceedToService
                ? "Proceed to Citation & Return of Service (S09)"
                : "Pass PDF Pre-Flight and record your filing/Cause # to unlock Service (S09)"
            }
            onClick={props.onNextStep}
          >
            {canProceedToService ? "Continue to Service (S09) →" : "🔒 Finish eFile Gate to Unlock Service"}
          </button>
        ) : null}
      </div>
    </div>
  );
}
