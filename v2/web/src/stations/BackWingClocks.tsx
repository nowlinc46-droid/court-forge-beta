import { useEffect, useState } from "react";
import { api, ApiError, type BackWingData, type ClockCard } from "../api";
import { speak } from "../edu/speak";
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
  const { caseData, bumpGate, setAppealBadge } = useUi();
  const [data, setData] = useState<BackWingData | null>(null);
  const [openStep, setOpenStep] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  const accept = (d: BackWingData) => {
    setData(d);
    const app = d.clocks.S15.find((c) => c.kind === "appeal");
    if (app) setAppealBadge(`Appeal due ${app.due_display}`);
  };

  useEffect(() => {
    if (caseData) api.getBackWings(caseData.id).then(accept).catch(() => setErr("Could not load station data."));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [caseData?.id, props.stationId]);

  if (!caseData) return null;
  if (props.locked) return <p className="soon">Actions unlock when you reach this station. Its spoken lesson is open above.</p>;
  if (!data) return <p className="soon">Loading station…</p>;

  const id = caseData.id;
  const isJp = data.court_tier === "jp";
  const st = data.state ?? { discovery_mode: "", mediation_status: "", msj_status: "", trial_mode: "", rehearsed_steps: [], post_door: "" };
  const pdfUrl = (docId: string) => `/api/v2/library42/${docId}/pdf`;

  const run = async (fn: () => Promise<BackWingData>) => {
    setErr("");
    setBusy(true);
    try {
      accept(await fn());
      bumpGate();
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
                label="1 · Required Initial Disclosures (TRCP 194.2)"
                disabled={busy}
                value={st.discovery_mode}
                choices={[
                  { id: "disclosures_ready", label: "Assemble Initial Disclosures Packet", hint: "Pulls parties, witnesses & exhibits" },
                ]}
                onPick={(discovery_mode) => void run(() => api.putM6State(id, { discovery_mode }))}
              />
              {st.discovery_mode === "disclosures_ready" ? (
                <a className="tap tap-go doc-link" href={pdfUrl("tx_13_certificate_of_service")} download>
                  ⬇ Download Blank Fillable Certificate of Service for Disclosures (TRCP 194.2 .pdf)
                </a>
              ) : null}
              <DateTap
                label="Tap the date the first Answer was filed (30-day Disclosures clock)"
                value={data.dates.answer_filed_on}
                defaultDate={data.today}
                onPick={(answer_filed_on) => saveDate({ answer_filed_on })}
              />
            </>
          )}

          <h4 className="step">2 · Log Discovery Sent or Received (30-Day Clocks)</h4>
          <div className="pick-row">
            <button type="button" className="chip chip-mini" disabled={busy} onClick={() => void run(() => api.addDiscovery(id, { direction: "received", kind: "admissions" }))}>
              <span>+ Received Admissions (TRCP 198)</span>
            </button>
            <button type="button" className="chip chip-mini" disabled={busy} onClick={() => void run(() => api.addDiscovery(id, { direction: "sent", kind: "production" }))}>
              <span>+ Sent Production (TRCP 196)</span>
            </button>
            <button type="button" className="chip chip-mini" disabled={busy} onClick={() => void run(() => api.addDiscovery(id, { direction: "sent", kind: "interrogatories" }))}>
              <span>+ Sent Interrogatories (TRCP 197)</span>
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
        </>
      ) : null}

      {/* ---------- STATION 12: DISPOSITIVE & MEDIATION ---------- */}
      {props.stationId === "S12" ? (
        <>
          <PickList
            label="1 · Mediation & Settlement Round Table (CPRC Ch. 154)"
            disabled={busy}
            value={st.mediation_status}
            choices={[
              { id: "scheduled", label: "Mediation scheduled" },
              { id: "settled", label: "Case Settled (TRCP 162 Nonsuit)", hint: "Generates dismissal packet" },
              { id: "no_settlement", label: "No settlement — going to trial" },
            ]}
            onPick={(mediation_status) => void run(() => api.putM6State(id, { mediation_status }))}
          />
          {st.mediation_status === "settled" ? (
            <a className="tap tap-go doc-link" href={pdfUrl("tx_16_proposed_order")} download>
              ⬇ Download Blank Fillable Proposed Order / Dismissal (TRCP 162 .pdf)
            </a>
          ) : null}

          <PickList
            label="2 · Summary Judgment Stand (TRCP 166a / TRCP 503.2)"
            disabled={busy}
            value={st.msj_status}
            choices={[
              { id: "none", label: "No Summary Judgment motion" },
              { id: "traditional", label: "Traditional MSJ (TRCP 166a(c))" },
              { id: "no_evidence", label: "No-Evidence MSJ (TRCP 166a(i))" },
              { id: "jp_summary", label: "JP Summary Disposition (TRCP 503.2)" },
            ]}
            onPick={(msj_status) => void run(() => api.putM6State(id, { msj_status }))}
          />
          {st.msj_status && st.msj_status !== "none" ? (
            <>
              <DateTap
                label="Tap the Summary Judgment hearing date (strict 7-day response deadline)"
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
          {st.trial_mode === "jury" ? (
            <a className="tap tap-go doc-link" href={pdfUrl("tx_15_notice_of_hearing")} download>
              ⬇ Download Blank Fillable Jury Demand / Hearing Notice (.pdf)
            </a>
          ) : null}

          <h4 className="step">3 · Interactive Case &amp; Trial Binder ({(data.exhibits ?? []).length} exhibits · {(data.witnesses ?? []).length} witnesses)</h4>
          <a className="tap tap-go doc-link" href={`/api/v2/cases/${id}/binder.pdf`} download>
            📘 Compile Interactive Case Binder (.pdf)
          </a>
        </>
      ) : null}

      {/* ---------- STATION 14: TRIAL FLOOR (ORDER OF PROOF + CUE CARDS) ---------- */}
      {props.stationId === "S14" ? (
        <div className="shelf-list">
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
            choices={[
              { id: "new_trial", label: "Door A · Motion for New Trial", hint: isJp ? "TRCP 505.3 (14 days)" : "TRCP 329b (30 days)" },
              { id: "appeal", label: "Door B · Notice of Appeal", hint: isJp ? "TRCP 506.1 (21d Trial De Novo)" : "TRAP 26.1 (30d / 90d)" },
              { id: "enforcement", label: "Door C · Judgment Enforcement", hint: "Abstract of Judgment & Writ of Execution" },
            ]}
            onPick={(post_door) => void run(() => api.putM6State(id, { post_door }))}
          />

          {st.post_door === "new_trial" ? (
            <a className="tap tap-go doc-link" href={pdfUrl("tx_36_new_trial")} download>
              ⬇ Download Blank Fillable Motion for New Trial (.pdf)
            </a>
          ) : st.post_door === "appeal" ? (
            <a className="tap tap-go doc-link" href={pdfUrl(isJp ? "tx_40_jp_appeal_bond" : "tx_38_modify_judgment")} download>
              ⬇ Download Blank Fillable {isJp ? "JP Appeal Bond (Trial De Novo .pdf)" : "Post-Judgment Motion / Appeal Form (.pdf)"}
            </a>
          ) : st.post_door === "enforcement" ? (
            <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
              <a className="tap tap-go doc-link" href={pdfUrl("tx_18_abstract_of_judgment")} download>
                ⬇ Download Blank Fillable Abstract of Judgment (.pdf)
              </a>
              <a className="chip chip-mini doc-link" href={pdfUrl("tx_42_writ_execution_garnishment")} download>
                ⬇ Blank Fillable Writ of Execution / Garnishment (.pdf)
              </a>
            </div>
          ) : null}
        </>
      ) : null}

      {err ? <p className="error">{err}</p> : null}
    </div>
  );
}
