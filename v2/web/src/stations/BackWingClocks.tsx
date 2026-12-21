import { useEffect, useState } from "react";
import {
  api,
  ApiError,
  type BackWingData,
  type BinderPreviewData,
  type ClockCard,
  type ExitDoorsData,
  type PendingParseResult,
  type TranscriptParseResult,
} from "../api";
import { speak } from "../edu/speak";
import { BinderValueModal } from "../components/BinderValueModal";
import { DropZone } from "../input/cards";
import { DateTap, prettyDate } from "../input/DateTap";
import { PickList } from "../input/primitives";
import { VoiceCapture } from "../input/VoiceCapture";
import { useUi } from "../store";

function ClockMini({ c }: { c: ClockCard }) {
  return (
    <div className={"clock clock-" + c.status}>
      <div className="clock-top">
        <span className="clock-label">{c.label}</span>
        <button type="button" className="pencil" aria-label="Read deadline aloud" onClick={() => speak(`${c.label}. ${c.due_display}. ${c.basis}`)}>
          🔊
        </button>
      </div>
      <div className="clock-due">{c.due_display}</div>
      <p className="clock-basis">{c.basis}</p>
      {c.roll_note ? <p className="clock-basis">Moved: {c.roll_note.replace(/[()]/g, "")}</p> : null}
      <span className="rule">{c.rule_cite}</span>
    </div>
  );
}

/** M6: Full interactive back-wing stations (Stations 11-15) — clocks, tap actions, and clerk-acceptable .docx downloads. */
export function BackWingClocks(props: { stationId: "S11" | "S12" | "S13" | "S14" | "S15"; locked?: boolean }) {
  const { caseData, setCase, bumpGate, setAppealBadge } = useUi();
  const [data, setData] = useState<BackWingData | null>(null);
  const [exitDoors, setExitDoors] = useState<ExitDoorsData | null>(null);
  const [binderPreview, setBinderPreview] = useState<BinderPreviewData | null>(null);
  const [pendingParse, setPendingParse] = useState<PendingParseResult | null>(null);
  const [acceptedMap, setAcceptedMap] = useState<Record<string, boolean>>({});
  const [trParse, setTrParse] = useState<TranscriptParseResult | null>(null);
  const [trTab, setTrTab] = useState<"admissions" | "requests" | "objections" | "exhibits" | "conflicts">("admissions");
  const [trPicked, setTrPicked] = useState<Record<string, boolean>>({});
  const [openStep, setOpenStep] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [notice, setNotice] = useState("");
  const [binderModalOpen, setBinderModalOpen] = useState(false);

  const accept = (d: BackWingData) => {
    setData(d);
    const app = d.clocks.S15.find((c) => c.kind === "appeal");
    if (app) setAppealBadge(`Appeal due ${app.due_display}`);
  };

  useEffect(() => {
    if (!caseData) return;
    api.getBackWings(caseData.id).then(accept).catch(() => setErr("Could not load station data."));
    if (props.stationId === "S15") {
      api.getExitDoors(caseData.id).then(setExitDoors).catch(() => null);
      api.getBinderPreview(caseData.id).then(setBinderPreview).catch(() => null);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [caseData?.id, props.stationId]);

  if (!caseData) return null;
  const courtroomUnlocked =
    !props.locked ||
    caseData.unlocked.includes("S11") ||
    (props.stationId === "S15" && caseData.unlocked.includes("S15"));
  if (!courtroomUnlocked) return <p className="soon">Actions unlock once the Answer or Default fork (Stage 6) is on file. Its spoken lesson is open above.</p>;
  if (!data) return <p className="soon">Loading station…</p>;

  const id = caseData.id;
  const isBc = ((caseData as { jurisdiction?: string })?.jurisdiction || "TX").toUpperCase() === "BC";
  const isJp = !isBc && data.court_tier === "jp";
  const st = data.state ?? { discovery_mode: "", mediation_status: "", msj_status: "", trial_mode: "", rehearsed_steps: [], post_door: "" };
  const docs = data.documents ?? {};
  const settledDoc = docs.settlement_nonsuit;
  const mediationOrderDoc = docs.mediation_order;
  const trialSettingDoc = docs.trial_setting;
  const finalJudgmentDoc = docs.final_judgment;
  const pdfUrl = (docId: string) => `/api/v2/library42/${docId}/pdf`;

  const run = async (fn: () => Promise<BackWingData>, okMsg?: string) => {
    setErr("");
    setNotice("");
    setBusy(true);
    try {
      accept(await fn());
      if (props.stationId === "S15") {
        api.getExitDoors(id).then(setExitDoors).catch(() => null);
        api.getBinderPreview(id).then(setBinderPreview).catch(() => null);
      }
      const refreshed = await api.getCase(id).catch(() => null);
      if (refreshed) setCase(refreshed);
      bumpGate();
      if (okMsg) setNotice(okMsg);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  };

  const saveDate = (body: Partial<BackWingData["dates"]>) =>
    void run(async () => {
      await api.putBackWings(id, body);
      return api.getBackWings(id);
    });

  return (
    <div className="station-actions">
      {/* ---------- STATION 11: DISCOVERY ---------- */}
      {props.stationId === "S11" ? (
        <>
          {isJp ? (
            <>
              <p className="role-note">
                <b>TRCP 500.9 (Justice Court):</b> Discovery requires the judge's written permission first.
              </p>
              <PickList
                label="1 · Justice Court discovery path"
                disabled={busy}
                value={st.discovery_mode}
                choices={[
                  { id: "jp_leave", label: "Request Judge's Permission (Motion for Leave)", hint: "Builds TRCP 500.9 motion" },
                  { id: "jp_none", label: "No pretrial discovery needed", hint: "Proceed straight to trial/mediation" },
                ]}
                onPick={(discovery_mode) => void run(() => api.putM6State(id, { discovery_mode }))}
              />
              {st.discovery_mode === "jp_leave" ? (
                <a className="tap tap-go doc-link" href={pdfUrl("tx_26_motion_to_compel")} download>
                  ⬇ Download Blank Fillable Discovery Motion (TRCP 500.9 .pdf)
                </a>
              ) : null}
            </>
          ) : (
            <>
              <PickList
                label={isBc ? "1 · Form 22 List of Documents (BCSC Rule 7-1(1) · 35 Days)" : "1 · Required Initial Disclosures (TRCP 194.2)"}
                disabled={busy}
                value={st.discovery_mode}
                choices={[
                  {
                    id: "disclosures_ready",
                    label: isBc ? "Assemble Form 22 Document List" : "Assemble Initial Disclosures Packet",
                    hint: isBc ? "Lists documents in possession/control (Rule 7-1)" : "Pulls parties, witnesses & exhibits",
                  },
                ]}
                onPick={(discovery_mode) => void run(() => api.putM6State(id, { discovery_mode }))}
              />
              {st.discovery_mode === "disclosures_ready" ? (
                <a className="tap tap-go doc-link" href={pdfUrl(isBc ? "bc_06_list_of_documents" : "tx_13_certificate_of_service")} download>
                  {isBc
                    ? "⬇ Download Form 22 List of Documents Drafting Worksheet (Rule 7-1 .pdf)"
                    : "⬇ Download Blank Fillable Certificate of Service for Disclosures (TRCP 194.2 .pdf)"}
                </a>
              ) : null}
              <DateTap
                label={isBc ? "Tap the end of pleading period date (35-day Form 22 clock)" : "Tap the date the first Answer was filed (30-day Disclosures clock)"}
                value={data.dates.answer_filed_on}
                defaultDate={data.today}
                onPick={(answer_filed_on) => saveDate({ answer_filed_on })}
              />
            </>
          )}

          <h4 className="step">
            {((caseData as { jurisdiction?: string })?.jurisdiction || "TX") === "BC"
              ? "2 · BC Discovery Log (Form 22 List of Documents · 35 Days · Rule 7-2 Examination — 7-Hr Limit)"
              : "2 · Log Discovery Sent or Received (30-Day Clocks)"}
          </h4>
          <div className="pick-row">
            <button type="button" className="chip chip-mini" disabled={busy} onClick={() => void run(() => api.addDiscovery(id, { direction: "received", kind: "admissions" }))}>
              <span>{isBc ? "+ Notice to Admit (Rule 7-7)" : "+ Received Admissions (TRCP 198)"}</span>
            </button>
            <button type="button" className="chip chip-mini" disabled={busy} onClick={() => void run(() => api.addDiscovery(id, { direction: "sent", kind: "production" }))}>
              <span>{isBc ? "+ Third-Party Production (Rule 7-1(18))" : "+ Sent Production (TRCP 196)"}</span>
            </button>
            <button type="button" className="chip chip-mini" disabled={busy} onClick={() => void run(() => api.addDiscovery(id, { direction: "sent", kind: "interrogatories" }))}>
              <span>{isBc ? "+ Interrogatories (Rule 7-3)" : "+ Sent Interrogatories (TRCP 197)"}</span>
            </button>
          </div>
          {(data.discovery_items ?? []).length ? (
            <ul className="decl-list">
              {(data.discovery_items ?? []).map((it) => (
                <li key={it.id} className="decl-item">
                  <span className="decl-text">
                    <b>{it.direction.toUpperCase()}</b> · {it.kind} {it.due_on ? `(Due ${prettyDate(it.due_on)})` : ""}
                  </span>
                  <button type="button" className="no" aria-label="Remove discovery item" onClick={() => void run(() => api.deleteDiscovery(id, it.id))}>✕</button>
                </li>
              ))}
            </ul>
          ) : null}

          <DateTap
            label="Tap discovery served date (30-day response / Deemed Admissions clock)"
            value={data.dates.discovery_received_on}
            defaultDate={data.today}
            onPick={(discovery_received_on) => saveDate({ discovery_received_on })}
          />
          {data.clocks.S11.map((c) => <ClockMini key={c.kind} c={c} />)}

          {/* Deposition / Examination for Discovery Transcript Processor (TX & BC) */}
          <div
            style={{
              marginTop: 10,
              padding: 10,
              borderRadius: 9,
              background: "rgba(18,25,38,0.88)",
              border: "1px solid rgba(212,168,67,0.45)",
              display: "flex",
              flexDirection: "column",
              gap: 8,
            }}
          >
            <b style={{ fontSize: 12.5, color: "#f2c14e" }}>
              🎙️ Deposition / Examination for Discovery Transcript Processor
            </b>
            <p className="hint" style={{ margin: 0 }}>
              Drop any transcript PDF to extract exact <b>Page:Line</b> sworn admissions, open requests, objection log, exhibit gaps, and side-by-side conflicts. Every item stays <b>PENDING</b> until you tap Accept.
            </p>
            <DropZone
              busy={busy}
              label="Drop Deposition / Examination for Discovery Transcript (.pdf)"
              accept=".pdf"
              onFile={async (f) => {
                setBusy(true);
                setErr("");
                try {
                  const res = await api.parseTranscript(id, f);
                  setTrParse(res);
                  const init: Record<string, boolean> = {};
                  res.admissions.forEach((a) => (init[a.id] = true));
                  res.open_requests.forEach((r) => (init[r.id] = true));
                  res.objections.forEach((o) => (init[o.id] = true));
                  res.conflicts.forEach((c) => (init[c.id] = true));
                  setTrPicked(init);
                  setNotice(res.notice);
                } catch (e) {
                  setErr(e instanceof ApiError ? e.message : "Could not parse transcript PDF.");
                } finally {
                  setBusy(false);
                }
              }}
            />
            {trParse ? (
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                <div style={{ fontSize: 12, color: "#cbd5e1" }}>
                  <b>{trParse.witness}</b> · {trParse.body_pages_parsed} pages parsed ({trParse.concordance_pages_stripped.length} concordance index pages stripped) · {trParse.total_questions_parsed} Q&amp;A turns
                </div>
                <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                  <button type="button" className={trTab === "admissions" ? "chip chip-mini chip-on" : "chip chip-mini"} onClick={() => setTrTab("admissions")}>
                    Admissions ({trParse.admissions.length})
                  </button>
                  <button type="button" className={trTab === "requests" ? "chip chip-mini chip-on" : "chip chip-mini"} onClick={() => setTrTab("requests")}>
                    Requests ({trParse.open_requests.length})
                  </button>
                  <button type="button" className={trTab === "objections" ? "chip chip-mini chip-on" : "chip chip-mini"} onClick={() => setTrTab("objections")}>
                    Objections ({trParse.objections.length})
                  </button>
                  <button type="button" className={trTab === "exhibits" ? "chip chip-mini chip-on" : "chip chip-mini"} onClick={() => setTrTab("exhibits")}>
                    Exhibits ({trParse.exhibits.length})
                  </button>
                  <button type="button" className={trTab === "conflicts" ? "chip chip-mini chip-on" : "chip chip-mini"} onClick={() => setTrTab("conflicts")}>
                    Conflicts ({trParse.conflicts.length})
                  </button>
                </div>
                <div style={{ maxHeight: 220, overflowY: "auto", display: "flex", flexDirection: "column", gap: 6 }}>
                  {trTab === "admissions" &&
                    trParse.admissions.map((a) => (
                      <label key={a.id} style={{ display: "flex", gap: 8, fontSize: 12, padding: "6px 8px", borderRadius: 6, background: "rgba(255,255,255,0.04)" }}>
                        <input type="checkbox" checked={!!trPicked[a.id]} onChange={(e) => setTrPicked((p) => ({ ...p, [a.id]: e.target.checked }))} />
                        <span><b>[{a.cite}]</b> {a.quote}</span>
                      </label>
                    ))}
                  {trTab === "requests" &&
                    trParse.open_requests.map((r) => (
                      <label key={r.id} style={{ display: "flex", gap: 8, fontSize: 12, padding: "6px 8px", borderRadius: 6, background: "rgba(255,255,255,0.04)" }}>
                        <input type="checkbox" checked={!!trPicked[r.id]} onChange={(e) => setTrPicked((p) => ({ ...p, [r.id]: e.target.checked }))} />
                        <span><b>[{r.cite}]</b> {r.title}</span>
                      </label>
                    ))}
                  {trTab === "objections" &&
                    trParse.objections.map((o) => (
                      <label key={o.id} style={{ display: "flex", gap: 8, fontSize: 12, padding: "6px 8px", borderRadius: 6, background: "rgba(255,255,255,0.04)" }}>
                        <input type="checkbox" checked={!!trPicked[o.id]} onChange={(e) => setTrPicked((p) => ({ ...p, [o.id]: e.target.checked }))} />
                        <span><b>[{o.cite}]</b> ({o.ground}) {o.question || o.excerpt}</span>
                      </label>
                    ))}
                  {trTab === "exhibits" &&
                    trParse.exhibits.map((ex) => (
                      <div key={ex.code} style={{ fontSize: 12, padding: "6px 8px", borderRadius: 6, background: "rgba(255,255,255,0.04)" }}>
                        <b>Doc {ex.code}</b> · pp. {ex.pages.join(", ")} {ex.flags.length ? `· ⚠ ${ex.flags.join(", ")}` : ""}
                      </div>
                    ))}
                  {trTab === "conflicts" &&
                    trParse.conflicts.map((c) => (
                      <label key={c.id} style={{ display: "flex", gap: 8, fontSize: 12, padding: "6px 8px", borderRadius: 6, background: "rgba(255,255,255,0.04)" }}>
                        <input type="checkbox" checked={!!trPicked[c.id]} onChange={(e) => setTrPicked((p) => ({ ...p, [c.id]: e.target.checked }))} />
                        <span><b>{c.topic}:</b> {c.record_a} <b>vs.</b> {c.record_b}</span>
                      </label>
                    ))}
                </div>
                <button
                  type="button"
                  className="tap tap-go"
                  disabled={busy}
                  onClick={async () => {
                    setBusy(true);
                    setErr("");
                    try {
                      const res = await api.commitTranscript(id, {
                        order_id: trParse.order_id,
                        accepted_admission_ids: trParse.admissions.filter((a) => trPicked[a.id]).map((a) => a.id),
                        accepted_request_ids: trParse.open_requests.filter((r) => trPicked[r.id]).map((r) => r.id),
                        accepted_objection_ids: trParse.objections.filter((o) => trPicked[o.id]).map((o) => o.id),
                        accepted_conflict_ids: trParse.conflicts.filter((c) => trPicked[c.id]).map((c) => c.id),
                      });
                      setNotice(
                        `✓ Committed to Case Record & Binder: ${res.committed.admissions} admissions, ${res.committed.open_requests} requests, ${res.committed.objections} objections, ${res.committed.conflicts} conflicts.`,
                      );
                      setTrParse(null);
                    } catch (e) {
                      setErr(e instanceof ApiError ? e.message : "Could not commit transcript items.");
                    } finally {
                      setBusy(false);
                    }
                  }}
                >
                  ✓ Accept Selected Items into Case Record &amp; Binder
                </button>
              </div>
            ) : null}
          </div>
        </>
      ) : null}

      {/* ---------- STATION 12: DISPOSITIVE & MEDIATION ---------- */}
      {props.stationId === "S12" ? (
        <>
          {notice ? <p className="run-badge">{notice}</p> : null}
          <PickList
            label={isBc ? "1 · Mediation & Settlement (BC Notice to Mediate / Rule 9-1)" : "1 · Mediation & Settlement Round Table (CPRC Ch. 154)"}
            disabled={busy}
            value={st.mediation_status}
            choices={[
              { id: "scheduled", label: "Mediation scheduled" },
              {
                id: "settled",
                label: isBc ? "Case Settled (Consent Dismissal Order · Rule 9-8)" : "Case Settled (TRCP 162 Nonsuit)",
                hint: "Generates dismissal packet",
              },
              { id: "no_settlement", label: "No settlement — going to trial" },
            ]}
            onPick={(mediation_status) => void run(() => api.putM6State(id, { mediation_status }))}
          />
          {st.mediation_status === "settled" ? (
            <a className="tap tap-go doc-link" href={pdfUrl("tx_16_proposed_order")} download>
              {isBc ? "⬇ Download Proposed Dismissal Order Worksheet (.pdf)" : "⬇ Download Blank Fillable Proposed Order / Dismissal (TRCP 162 .pdf)"}
            </a>
          ) : null}

          {!isBc ? (
            <div
              style={{
                padding: 12,
                borderRadius: 10,
                background: "rgba(18, 28, 44, 0.9)",
                border: "1px solid rgba(212, 168, 67, 0.36)",
                display: "flex",
                flexDirection: "column",
                gap: 8,
              }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                <b style={{ fontSize: 12, color: "#f6df9d" }}>
                  🤝 Civil Mediation &amp; TRCP 11 Settlement Readiness (CPRC Ch. 154 · TRE 408)
                </b>
                <span style={{ fontSize: 11, color: "#94a3b8" }}>
                  {(st.mediation_checklist ?? []).length}/4 checked
                </span>
              </div>
              <span style={{ fontSize: 11.5, color: "#cbd5e1", lineHeight: 1.45 }}>
                Under <b>TRE 408</b> and <b>CPRC § 154.073</b>, confidential mediation offers cannot be used to prove liability at trial. Under <b>TRCP 11</b>, a civil settlement is enforceable only when in writing, signed, and filed with the court record (or made on the record in open court).
              </span>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: 6 }}>
                {[
                  { id: "authority_set", label: "Full settlement authority & walk-away range reviewed privately" },
                  { id: "exhibits_tabbed", label: "Top 3–5 key exhibits & verified damages ledger tabbed" },
                  { id: "rule11_terms", label: "Payment amount, due dates, release scope & dismissal deadline written" },
                  { id: "rule11_signed", label: "TRCP 11 agreement signed by all parties & ready to file" },
                ].map((item) => {
                  const checked = (st.mediation_checklist ?? []).includes(item.id);
                  return (
                    <button
                      key={item.id}
                      type="button"
                      disabled={busy}
                      className={checked ? "tap tap-on" : "tap"}
                      style={{ textAlign: "left", fontSize: 11.5, padding: "7px 10px", lineHeight: 1.35 }}
                      onClick={() => {
                        const cur = st.mediation_checklist ?? [];
                        const next = checked ? cur.filter((x) => x !== item.id) : [...cur, item.id];
                        void run(() => api.putM6State(id, { mediation_checklist: next }));
                      }}
                    >
                      {checked ? "✓ " : "☐ "}
                      {item.label}
                    </button>
                  );
                })}
              </div>
              <a
                className="tap tap-go doc-link"
                href={`/api/v2/cases/${id}/mediation/worksheet.pdf`}
                download
                style={{ marginTop: 2 }}
              >
                ⬇ Download Confidential Mediation &amp; TRCP 11 Worksheet (.pdf)
              </a>
            </div>
          ) : null}

          <div
            style={{
              padding: 10,
              borderRadius: 9,
              background: settledDoc ? "rgba(34,197,94,0.12)" : "rgba(18,25,38,0.85)",
              border: settledDoc ? "1.5px solid #22c55e" : "1px solid rgba(212,168,67,0.38)",
              display: "flex",
              flexDirection: "column",
              gap: 8,
            }}
          >
            <b style={{ fontSize: 12, color: settledDoc ? "#86efac" : "#f2c14e" }}>
              {settledDoc
                ? `✓ Settlement / Nonsuit on file (${settledDoc.filename}) — Stage 7 Green · Trial Mooted`
                : mediationOrderDoc
                  ? `✓ Mediation Order on file (${mediationOrderDoc.filename})`
                  : "📥 Mediation Order or Signed Settlement / Nonsuit Drop"}
            </b>
            <DropZone
              busy={busy}
              label={
                st.mediation_status === "settled"
                  ? "Drop Signed Rule 11 Settlement / Nonsuit Order (greens Stage 7 & moots Trial)"
                  : "Drop Court Mediation Order (or Rule 11 Settlement / Nonsuit)"
              }
              accept=".pdf,.txt,image/*"
              onFile={(f) =>
                void run(
                  () =>
                    api.uploadM6Document(
                      id,
                      "S12",
                      st.mediation_status === "settled" ? "settlement_nonsuit" : "mediation_order",
                      f,
                    ),
                  st.mediation_status === "settled"
                    ? "✓ Settlement / Nonsuit logged — Stage 7 green & Trial mooted."
                    : "✓ Mediation Order logged in your case record.",
                )
              }
            />
          </div>

          <PickList
            label={isBc ? "2 · Summary Judgment / Summary Trial (BCSC Rule 9-6 / 9-7)" : "2 · Summary Judgment Stand (TRCP 166a / TRCP 503.2)"}
            disabled={busy}
            value={st.msj_status}
            choices={
              isBc
                ? [
                    { id: "none", label: "No Summary Application" },
                    { id: "traditional", label: "Summary Judgment (BCSC Rule 9-6)" },
                    { id: "no_evidence", label: "Summary Trial (BCSC Rule 9-7)" },
                  ]
                : [
                    { id: "none", label: "No Summary Judgment motion" },
                    { id: "traditional", label: "Traditional MSJ (TRCP 166a(c))" },
                    { id: "no_evidence", label: "No-Evidence MSJ (TRCP 166a(i))" },
                    { id: "jp_summary", label: "JP Summary Disposition (TRCP 503.2)" },
                  ]
            }
            onPick={(msj_status) => void run(() => api.putM6State(id, { msj_status }))}
          />
          {st.msj_status && st.msj_status !== "none" ? (
            <>
              <DateTap
                label="Tap the Summary Judgment motion filing date (21-day response deadline · TRCP 166a)"
                value={data.dates.msj_hearing_on}
                defaultDate={data.today}
                onPick={(msj_hearing_on) => saveDate({ msj_hearing_on })}
              />
              {data.clocks.S12.map((c) => <ClockMini key={c.kind} c={c} />)}
              <a
                className="tap tap-go doc-link"
                href={pdfUrl(
                  st.msj_status === "no_evidence"
                    ? "tx_30_no_evidence_msj"
                    : st.msj_status === "jp_summary"
                      ? "tx_31_jp_summary_disposition"
                      : "tx_29_traditional_msj",
                )}
                download
              >
                ⬇ Download Blank Fillable Summary Judgment Form (TRCP 166a .pdf)
              </a>
            </>
          ) : null}
        </>
      ) : null}

      {/* ---------- STATION 13: TRIAL PREP & JURY DEMAND ---------- */}
      {props.stationId === "S13" ? (
        <>
          {notice ? <p className="run-badge">{notice}</p> : null}
          {settledDoc ? (
            <p className="run-badge">
              ✓ MOOT — Case settled / nonsuited on record ({settledDoc.filename}). Trial setting is no longer required.
            </p>
          ) : null}
          <PickList
            label="1 · Bench Trial (Judge) vs. Jury Trial"
            disabled={busy}
            value={st.trial_mode}
            choices={[
              { id: "bench", label: "Bench Trial (Judge decides)", hint: "No jury fee required" },
              { id: "jury", label: "Jury Trial Demand", hint: isJp ? "Due 14 days before trial (TRCP 504.1)" : "Due 30 days before trial (TRCP 216)" },
            ]}
            onPick={(trial_mode) => void run(() => api.putM6State(id, { trial_mode }))}
          />
          <DateTap
            label={`2 · Tap your trial date (${isJp ? "14-day JP" : "30-day County/District"} Jury Demand clock)`}
            value={data.dates.trial_on}
            defaultDate={data.today}
            onPick={(trial_on) => saveDate({ trial_on })}
          />
          {data.clocks.S13.map((c) => <ClockMini key={c.kind} c={c} />)}
          {trialSettingDoc ? (
            <p className="run-badge">
              ✓ Trial Setting / Scheduling Order on file: <b>{trialSettingDoc.filename}</b>
              {trialSettingDoc.doc_date ? ` (${trialSettingDoc.doc_date})` : ""}
            </p>
          ) : null}
          <DropZone
            busy={busy}
            label="📥 Drop Notice of Trial Setting / Scheduling Order (PDF or photo)"
            hint="Extracts dates for your review (PENDING) — nothing is written until you tap ✓ Accept."
            accept=".pdf,.txt,image/*"
            onFile={async (f) => {
              setErr("");
              setNotice("");
              setBusy(true);
              try {
                const parsed = await api.parseTrialSetting(id, f);
                setPendingParse(parsed);
                const initMap: Record<string, boolean> = {};
                parsed.pending_fields.forEach((pf) => {
                  initMap[pf.field] = false;
                });
                setAcceptedMap(initMap);
                setNotice(parsed.notice);
              } catch (e) {
                setErr(e instanceof ApiError ? e.message : "Could not parse Trial Setting notice.");
              } finally {
                setBusy(false);
              }
            }}
          />
          {pendingParse ? (
            <div
              style={{
                padding: 12,
                borderRadius: 10,
                background: "rgba(31,58,95,0.35)",
                border: "1.5px solid #d4a843",
                display: "flex",
                flexDirection: "column",
                gap: 8,
              }}
            >
              <b style={{ fontSize: 12.5, color: "#f2c14e" }}>
                ⏳ PENDING REVIEW · {pendingParse.filename} (Nothing written yet)
              </b>
              {pendingParse.pending_fields.length > 0 ? (
                pendingParse.pending_fields.map((pf) => {
                  const keep = Boolean(acceptedMap[pf.field]);
                  return (
                    <div
                      key={pf.field}
                      style={{
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "space-between",
                        gap: 8,
                        padding: "7px 10px",
                        borderRadius: 8,
                        background: "rgba(15,22,34,0.85)",
                        border: keep ? "1px solid rgba(74,222,128,0.5)" : "1px solid rgba(255,255,255,0.12)",
                      }}
                    >
                      <div style={{ fontSize: 12.5 }}>
                        <b>{pf.label}:</b> {pf.value}
                        <div style={{ fontSize: 11, color: "#94a3b8" }}>
                          Page {pf.page}, Line {pf.line} · &ldquo;{pf.excerpt}&rdquo;
                        </div>
                      </div>
                      <button
                        type="button"
                        className={keep ? "chip chip-mini chip-on" : "chip chip-mini"}
                        onClick={() => setAcceptedMap((m) => ({ ...m, [pf.field]: !keep }))}
                      >
                        {keep ? "✓ Accepted" : "☐ Tap to Accept"}
                      </button>
                    </div>
                  );
                })
              ) : (
                <p className="hint" style={{ margin: 0 }}>
                  No dates auto-detected in this file. Tap Confirm to file the notice in your record.
                </p>
              )}
              <div style={{ display: "flex", gap: 8 }}>
                <button
                  type="button"
                  className="tap tap-go"
                  disabled={busy}
                  onClick={async () => {
                    const accepted = pendingParse.pending_fields
                      .filter((pf) => acceptedMap[pf.field])
                      .map((pf) => ({ field: pf.field, value: pf.value }));
                    await run(async () => {
                      const res = await api.commitTrialSetting(id, pendingParse.order_id, accepted);
                      setPendingParse(null);
                      setNotice(res.notice);
                      return api.getBackWings(id);
                    });
                  }}
                >
                  ✓ Confirm &amp; Write to Record
                </button>
                <button
                  type="button"
                  className="chip chip-mini"
                  disabled={busy}
                  onClick={() => setPendingParse(null)}
                >
                  ✕ Cancel
                </button>
              </div>
            </div>
          ) : null}
          {st.trial_mode === "jury" ? (
            <a className="tap tap-go doc-link" href={pdfUrl("tx_15_notice_of_hearing")} download>
              ⬇ Download Blank Fillable Jury Demand / Hearing Notice (.pdf)
            </a>
          ) : null}

          <h4 className="step">3 · Interactive Case &amp; Trial Binder ({(data.exhibits ?? []).length} exhibits · {(data.witnesses ?? []).length} witnesses)</h4>
          <button type="button" className="tap tap-go" onClick={() => setBinderModalOpen(true)}>
            📘 Compile Interactive Case Binder (.pdf)
          </button>
        </>
      ) : null}

      {/* ---------- STATION 14: TRIAL FLOOR (EXHIBIT/WITNESS LIST DROP + ORDER OF PROOF) ---------- */}
      {props.stationId === "S14" ? (
        <div className="shelf-list">
          {notice ? <p className="run-badge">{notice}</p> : null}
          {settledDoc ? (
            <p className="run-badge">
              ✓ MOOT — Case settled / nonsuited on record ({settledDoc.filename}). Trial is no longer required.
            </p>
          ) : null}
          <div
            style={{
              padding: 10,
              borderRadius: 9,
              background: docs.exhibit_witness_list ? "rgba(34,197,94,0.12)" : "rgba(18,25,38,0.85)",
              border: docs.exhibit_witness_list ? "1.5px solid #22c55e" : "1px solid rgba(212,168,67,0.38)",
              display: "flex",
              flexDirection: "column",
              gap: 8,
            }}
          >
            <b style={{ fontSize: 12, color: docs.exhibit_witness_list ? "#86efac" : "#f2c14e" }}>
              {docs.exhibit_witness_list
                ? `✓ Filed Exhibit & Witness List on record (${docs.exhibit_witness_list.filename})`
                : "📋 Exhibit & Witness List (TRCP 194.4 Pretrial Exchange)"}
            </b>
            <a className="chip chip-mini doc-link" href={pdfUrl("tx_17_exhibit_witness_list")} download>
              ⬇ Download Blank Fillable Exhibit &amp; Witness List (.pdf)
            </a>
            <DropZone
              busy={busy}
              label="📥 Drop Filed Exhibit & Witness List (PDF or photo)"
              accept=".pdf,.txt,image/*"
              onFile={(f) =>
                void run(
                  () => api.uploadM6Document(id, "S14", "exhibit_witness_list", f, data.dates.trial_on),
                  "✓ Filed Exhibit & Witness List logged in your case record.",
                )
              }
            />
          </div>
          <p className="hint">
            Tap at least 2 trial stations to rehearse the Order of Proof ({st.rehearsed_steps.length} of {data.trial_order.length} rehearsed):
          </p>
          {data.trial_order.map((step) => {
            const done = st.rehearsed_steps.includes(step.n);
            return (
              <button
                key={step.n}
                type="button"
                className={"rule-book" + (done ? " rule-book-done" : "") + (openStep === step.n ? " rule-book-open" : "")}
                onClick={() => {
                  setOpenStep(step.n);
                  speak(`Step ${step.n}. ${step.title}. ${step.detail}`);
                  if (!done) void run(() => api.putM6State(id, { rehearse_step: step.n }));
                }}
              >
                <div className="rule-book-top">
                  <span className="badge">{step.n}</span>
                  <b>{step.title}</b>
                  <span className="rule">{done ? "✓" : step.cite}</span>
                </div>
                {openStep === step.n ? (
                  <div className="rule-book-body">
                    <p>{step.detail}</p>
                    {(step.n === 3 || step.n === 5) && (data.exhibits ?? []).length ? (
                      <div className="hint" style={{ marginTop: 6 }}>
                        <b>Your Vault Exhibits ready to offer:</b>
                        <ul className="check-list" style={{ marginTop: 4 }}>
                          {(data.exhibits ?? []).map((e) => (
                            <li key={e.id} className="chk-ok">
                              <b>{e.code}</b> — {e.label}
                              {e.claims && e.claims.length ? ` · Supports: ${e.claims.join(", ")}` : ""}
                              {e.proof_note ? ` · Proves: ${e.proof_note}` : ""}
                            </li>
                          ))}
                        </ul>
                      </div>
                    ) : null}
                  </div>
                ) : null}
              </button>
            );
          })}
        </div>
      ) : null}

      {/* ---------- STATION 15: POST-JUDGMENT & 3 EXIT DOORS ---------- */}
      {props.stationId === "S15" ? (
        <>
          {notice ? <p className="run-badge">{notice}</p> : null}
          <div
            style={{
              padding: 12,
              borderRadius: 10,
              background: finalJudgmentDoc ? "rgba(34,197,94,0.12)" : "rgba(18,25,38,0.88)",
              border: finalJudgmentDoc ? "1.5px solid #22c55e" : "1px solid rgba(212,168,67,0.45)",
              display: "flex",
              flexDirection: "column",
              gap: 8,
            }}
          >
            <b style={{ fontSize: 12.5, color: finalJudgmentDoc ? "#86efac" : "#f2c14e" }}>
              {finalJudgmentDoc
                ? `✓ Signed Final Judgment on file (${finalJudgmentDoc.filename}${finalJudgmentDoc.doc_date ? ` · ${finalJudgmentDoc.doc_date}` : ""}) — Stage 7 Green`
                : "📥 Drop Signed Final Judgment (Greens Stage 7 & Lights Up Exit Doors)"}
            </b>
            <DropZone
              busy={busy}
              label="📥 Drop Signed Final Judgment / Default Judgment / Agreed Judgment (PDF or photo)"
              hint="Logs the signed judgment in SQLite, turns Stage 7 green, and computes all 3 Texas Post-Judgment Exit Door clocks."
              accept=".pdf,.txt,image/*"
              onFile={(f) =>
                void run(
                  () => api.uploadM6Document(id, "S15", "final_judgment", f, data.dates.judgment_on),
                  "✓ Signed Final Judgment logged — Stage 7 is now green and Post-Judgment Exit Doors are live.",
                )
              }
            />
            {finalJudgmentDoc || binderPreview ? (
              <div
                style={{
                  padding: "9px 10px",
                  borderRadius: 8,
                  background: "rgba(15,22,34,0.88)",
                  border: "1px solid rgba(212,168,67,0.4)",
                  display: "flex",
                  flexDirection: "column",
                  gap: 6,
                }}
              >
                {binderPreview && typeof binderPreview.claimed_total === "number" ? (
                  <div style={{ fontSize: 12, color: "#cbd5e1" }}>
                    <b style={{ color: "#f2c14e" }}>📘 Interactive Case Binder Preview:</b>{" "}
                    {binderPreview.caption} · Claimed Total:{" "}
                    <b>${Number(binderPreview.claimed_total || 0).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</b>{" "}
                    · {binderPreview.accepted_facts} facts · {binderPreview.exhibits_count} exhibits · ~{binderPreview.estimated_pages} pages
                    {" · "}
                    <span style={{ color: "#86efac", fontWeight: 700 }}>
                      {binderPreview.unlocked ? `Artifact ready (Price: ${binderPreview.price_display} · local dev unlocked)` : `Price: ${binderPreview.price_display}`}
                    </span>
                  </div>
                ) : null}
                <button type="button" className="tap tap-go" onClick={() => setBinderModalOpen(true)}>
                  📘 Compile Final Interactive Case Binder (.pdf)
                </button>
              </div>
            ) : null}
          </div>

          <PickList
            label="1 · Record the Judgment Outcome"
            disabled={busy}
            value={st.judgment_outcome ?? ""}
            choices={[
              { id: "plaintiff_won", label: "Judgment for Plaintiff" },
              { id: "defendant_won", label: "Take-Nothing Judgment (Defendant won)" },
              { id: "agreed", label: "Agreed Judgment" },
            ]}
            onPick={(judgment_outcome) => void run(() => api.putM6State(id, { judgment_outcome }))}
          />
          {st.judgment_amount != null ? (
            <div className="ledger-bar">
              <b>Judgment Amount Recorded:</b>{" "}
              ${st.judgment_amount.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
            </div>
          ) : null}
          <VoiceCapture
            busy={busy}
            label="Say the Judgment dollar amount (optional — carried into Abstract of Judgment)"
            prompt="Example: 4800 or 3412.60"
            submitLabel="✓ Save Judgment Amount"
            onText={async (spoken) => {
              const num = Number(spoken.replace(/[^0-9.]/g, ""));
              if (!Number.isFinite(num)) {
                setErr("I didn't catch a dollar number. Try saying a number like 4800.");
                return;
              }
              await run(() => api.putM6State(id, { judgment_amount: num }));
            }}
          />

          <DateTap
            label="2 · Tap the date the Final Judgment was signed (lights up all 3 Exit Doors)"
            value={data.dates.judgment_on}
            max={data.today}
            onPick={(judgment_on) => saveDate({ judgment_on })}
          />
          {data.clocks.S15.map((c) => <ClockMini key={c.kind} c={c} />)}

          <PickList
            label="3 · Choose your Exit Door packet"
            disabled={busy}
            value={st.post_door}
            choices={
              isBc
                ? [
                    { id: "new_trial", label: "Door A · Reconsideration / Variation", hint: "BCSC Rule 13-1(17) (before order entered)" },
                    { id: "appeal", label: "Door B · Notice of Appeal (BC Court of Appeal)", hint: "BC Court of Appeal Act, s. 14 (30 days)" },
                    { id: "enforcement", label: "Door C · Judgment Enforcement", hint: "BCSC Rule 13-2 (Writ of Seizure & Sale)" },
                  ]
                : [
                    { id: "new_trial", label: "Door A · Motion for New Trial", hint: isJp ? "TRCP 505.3 (14 days)" : "TRCP 329b (30 days)" },
                    { id: "appeal", label: "Door B · Notice of Appeal", hint: isJp ? "TRCP 506.1 (21d Trial De Novo)" : "TRAP 26.1 (30d / 90d)" },
                    { id: "enforcement", label: "Door C · Judgment Enforcement", hint: "Abstract of Judgment & Writ of Execution" },
                  ]
            }
            onPick={(post_door) => void run(() => api.putM6State(id, { post_door }))}
          />

          {st.post_door === "new_trial" ? (
            <a className="tap tap-go doc-link" href={pdfUrl("tx_36_new_trial")} download>
              ⬇ Download Blank Fillable Motion for New Trial (.pdf)
            </a>
          ) : st.post_door === "appeal" ? (
            <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
              {exitDoors?.door_b_appeal ? (
                <div
                  style={{
                    padding: "9px 11px",
                    borderRadius: 8,
                    background: "rgba(31,58,95,0.32)",
                    border: "1px solid rgba(212,168,67,0.4)",
                    fontSize: 12.5,
                  }}
                >
                  <div>
                    <b style={{ color: "#f2c14e" }}>Door B · Appeal Bond Calculator ({exitDoors.door_b_appeal.rule}):</b>{" "}
                    <b>${Number(exitDoors.door_b_appeal.bond_amount || 0).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</b>
                    {exitDoors.door_b_appeal.due_date ? ` · Due ${exitDoors.door_b_appeal.due_date}` : ""}
                  </div>
                  <div style={{ fontSize: 11.5, color: "#cbd5e1", marginTop: 3 }}>{exitDoors.door_b_appeal.bond_formula}</div>
                  <div style={{ fontSize: 11, color: "#93c5fd", marginTop: 2 }}>{exitDoors.door_b_appeal.indigent_option}</div>
                </div>
              ) : null}
              <a className="tap tap-go doc-link" href={pdfUrl(isJp ? "tx_40_jp_appeal_bond" : "tx_38_modify_judgment")} download>
                ⬇ Download Blank Fillable {isJp ? "JP Appeal Bond (Trial De Novo .pdf)" : "Post-Judgment Motion / Appeal Form (.pdf)"}
              </a>
              {docs.notice_of_appeal ? (
                <p className="run-badge">✓ Filed Notice of Appeal / Bond on record: {docs.notice_of_appeal.filename}</p>
              ) : null}
              <DropZone
                busy={busy}
                label="📥 Drop File-Stamped Notice of Appeal / Appeal Bond"
                accept=".pdf,.txt,image/*"
                onFile={(f) =>
                  void run(
                    () => api.uploadM6Document(id, "S15", "notice_of_appeal", f, data.dates.judgment_on),
                    "✓ Filed Notice of Appeal / Bond logged in your case record.",
                  )
                }
              />
            </div>
          ) : st.post_door === "enforcement" ? (
            <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
              {exitDoors?.door_c_enforcement ? (
                <div
                  style={{
                    padding: "9px 11px",
                    borderRadius: 8,
                    background: "rgba(31,58,95,0.32)",
                    border: "1px solid rgba(212,168,67,0.4)",
                    fontSize: 12.5,
                  }}
                >
                  <div>
                    <b style={{ color: "#f2c14e" }}>Door C · Enforcement Eligibility:</b>{" "}
                    {exitDoors.door_c_enforcement.abstract_ready ? "✓ Abstract of Judgment available now" : "Sign/date Final Judgment above first"}
                    {exitDoors.door_c_enforcement.writ_eligible_on
                      ? ` · Writ of Execution (TRCP 627) eligible ${exitDoors.door_c_enforcement.writ_eligible_on}${exitDoors.door_c_enforcement.writ_eligible_now ? " (ELIGIBLE NOW)" : ""}`
                      : ""}
                  </div>
                  <div style={{ fontSize: 11.5, color: "#cbd5e1", marginTop: 3 }}>{exitDoors.door_c_enforcement.writ_rule}</div>
                </div>
              ) : null}
              <a className="tap tap-go doc-link" href={`/api/v2/cases/${id}/services/collection-pack.zip`} download>
                {isBc
                  ? "💰 Download BC Post-Judgment Enforcement Pack (.zip · Garnishing Order + Payment Hearing + Step Card)"
                  : "💰 Download Post-Judgment Collection Pack (.zip · Abstract + TRCP 621a Interrogatories + 30d Writ Guide)"}
              </a>
              {!isBc ? (
                <>
                  <a className="chip chip-mini doc-link" href={pdfUrl("tx_18_abstract_of_judgment")} download>
                    ⬇ Download Blank Fillable Abstract of Judgment (.pdf)
                  </a>
                  <a className="chip chip-mini doc-link" href={pdfUrl("tx_42_writ_execution_garnishment")} download>
                    ⬇ Blank Fillable Writ of Execution / Garnishment (.pdf)
                  </a>
                </>
              ) : null}
              {docs.abstract_of_judgment ? (
                <p className="run-badge">✓ Recorded Enforcement Order on record: {docs.abstract_of_judgment.filename}</p>
              ) : null}
              <DropZone
                busy={busy}
                label={
                  isBc
                    ? "📥 Drop Filed Garnishing Order, Payment Order, or Writ of Seizure & Sale"
                    : "📥 Drop Recorded Abstract of Judgment or Writ of Execution"
                }
                accept=".pdf,.txt,image/*"
                onFile={(f) =>
                  void run(
                    () => api.uploadM6Document(id, "S15", "abstract_of_judgment", f, data.dates.judgment_on),
                    "✓ Recorded Abstract / Writ logged in your case record.",
                  )
                }
              />
            </div>
          ) : null}
        </>
      ) : null}

      {err ? <p className="error">{err}</p> : null}
      {binderModalOpen ? <BinderValueModal caseId={id} onClose={() => setBinderModalOpen(false)} /> : null}
    </div>
  );
}
