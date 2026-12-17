import { useEffect, useState } from "react";
import { api, ApiError, type MotionAuditResult, type MotionStandard } from "../api";
import { speak } from "../edu/speak";
import { DropZone } from "../input/cards";

/**
 * Reusable Two-Pane Side-by-Side Foundational Motions Pre-Flight Studio (Top 10 · 1-to-1).
 * Lives inside the Law Library Filing Cabinets (S06) alongside the 42 Blank Fillable PDFs.
 * Strictly non-UPL (Tex. Gov't Code § 81.101(c)): user fills blank PDF, LLM + deterministic check verifies procedural points.
 */
export function MotionPreflightStudio(props: { caseId: string }) {
  const { caseId } = props;
  const [motions, setMotions] = useState<MotionStandard[]>([]);
  const [selectedMotionId, setSelectedMotionId] = useState<string>("tx_23_substituted_service");
  const [auditsByMotion, setAuditsByMotion] = useState<Record<string, MotionAuditResult>>({});
  const [auditBusy, setAuditBusy] = useState(false);
  const [err, setErr] = useState("");

  useEffect(() => {
    let alive = true;
    api.getS08MotionStandards(caseId)
      .then((res) => {
        if (!alive) return;
        if (Array.isArray(res?.motions) && res.motions.length) {
          setMotions(res.motions);
          setSelectedMotionId(res.motions[0].id);
        }
        if (res?.audits && typeof res.audits === "object") {
          setAuditsByMotion(res.audits);
        }
      })
      .catch(() => {});
    return () => {
      alive = false;
    };
  }, [caseId]);

  if (!motions.length) return <p className="hint">Loading Side-by-Side Motion Pre-Flight standards…</p>;

  const cur = motions.find((m) => m.id === selectedMotionId) ?? motions[0];
  const activeAudit = auditsByMotion[cur.id] ?? null;

  return (
    <div className="s08-sbs-wrap">
      <div className="edu-head">
        <h4 className="step" style={{ margin: 0 }}>Side-by-Side Motion Pre-Flight Studio (Top 10 · 1-to-1)</h4>
        <span className="rule">Saved to Case Record</span>
      </div>
      <p className="hint" style={{ margin: "2px 0 6px" }}>
        Pick a motion, download its blank fillable PDF to fill out yourself, then drop your finished PDF on the right to compare every critical Texas procedural point side-by-side before walking to the Clerk's Office.
      </p>
      <div className="s08-motion-index">
        {motions.map((m) => {
          const saved = auditsByMotion[m.id];
          return (
            <button
              key={m.id}
              type="button"
              className={"chip chip-mini" + (m.id === cur.id ? " chip-on" : "")}
              onClick={() => setSelectedMotionId(m.id)}
            >
              <span>
                {m.num}. {m.title}
                {saved ? (saved.ready ? " ✓" : ` (${saved.passed}/${saved.total})`) : ""}
              </span>
            </button>
          );
        })}
      </div>

      <div className="s08-sbs-grid">
        {/* LEFT PANE: Texas Reference Standard & Critical Points */}
        <div className="s08-pane s08-pane-left">
          <div className="edu-head">
            <b>{cur.num}. {cur.title}</b>
            <button
              type="button"
              className="pencil"
              aria-label={`Hear what ${cur.title} is`}
              onClick={() => speak(`${cur.title}. ${cur.rule}. ${cur.what_is_it}`)}
            >
              🔊
            </button>
          </div>
          <span className="rule">{cur.rule} · Code: {cur.filing_code}</span>
          <p className="s08-what">{cur.what_is_it}</p>
          <a className="tap tap-go doc-link" href={cur.pdf_url} download>
            ⬇ Blank Fillable PDF ({cur.title})
          </a>
          {cur.bundle_zip_url && (cur.companions?.length ?? 0) > 0 && (
            <a className="tap doc-link" href={cur.bundle_zip_url} download style={{ marginTop: 6 }}>
              📦 Motion + {cur.companions!.length} Required Judicial Companion{cur.companions!.length > 1 ? "s" : ""} (.zip)
            </a>
          )}
          <div className="locker-sec-label" style={{ marginTop: 8 }}>Critical Texas Procedural Points:</div>
          <ol className="s08-cp-list">
            {cur.critical_points.map((cp) => (
              <li key={cp.id}>
                <b>{cp.label}</b> <span className="rule">{cp.rule}</span>
                <div className="s08-cp-tip">{cp.edu_tip}</div>
              </li>
            ))}
          </ol>
        </div>

        {/* RIGHT PANE: User-Drafted PDF Drop & Live Side-by-Side Critical-Point Audit */}
        <div className="s08-pane s08-pane-right">
          <b>Your Drafted PDF · Side-by-Side Check</b>
          <DropZone
            busy={auditBusy}
            label={`Drop YOUR filled ${cur.title} (.pdf)`}
            hint="LLM + deterministic check verifies each critical procedural point & eFileTexas standard."
            accept=".pdf"
            onFile={async (f) => {
              setErr("");
              setAuditBusy(true);
              try {
                const res = await api.checkS08MotionPdf(caseId, cur.id, f);
                setAuditsByMotion((prev) => ({ ...prev, [cur.id]: res }));
              } catch (e) {
                setErr(e instanceof ApiError ? e.message : "Could not check PDF.");
              } finally {
                setAuditBusy(false);
              }
            }}
          />

          {activeAudit ? (
            <div className="s08-audit-box">
              <div className="edu-head">
                <b>Score: {activeAudit.passed} / {activeAudit.total}</b>
                <span className={"status " + (activeAudit.ready ? "status-done" : "status-current")}>
                  {activeAudit.ready ? "✓ Ready for Clerk's Office" : "○ Items to add"}
                </span>
              </div>
              <small className="hint">
                {activeAudit.filename} · {activeAudit.page_count} pg ·{" "}
                {activeAudit.provider === "google_gemini" ? "LLM + Deterministic Audit" : "Procedural Audit"}
              </small>
              <ul className="check-list" style={{ marginTop: 6 }}>
                {activeAudit.efile_checks.map((ec) => (
                  <li key={ec.id} className={ec.met ? "chk-ok" : "chk-no"}>
                    {ec.met ? "✓" : "✕"} <b>{ec.label}</b>
                  </li>
                ))}
                {activeAudit.critical_points.map((cp) => (
                  <li key={cp.id} className={cp.met ? "chk-ok" : "chk-no"}>
                    {cp.met ? "✓ Met" : "○ Missing"} · <b>{cp.label}</b>
                    <div className="s08-cp-tip">{cp.finding}</div>
                  </li>
                ))}
              </ul>
              <small className="hint">{activeAudit.disclaimer}</small>
            </div>
          ) : (
            <p className="hint" style={{ marginTop: 8 }}>
              Drop your completed PDF above to compare it 1-to-1 against every critical point on the left.
            </p>
          )}
          {err ? <p className="error">{err}</p> : null}
        </div>
      </div>
    </div>
  );
}
