import { useEffect, useState } from "react";
import { api, ApiError, type S10Data } from "../../api";
import { DropZone } from "../../input/cards";
import { DateTap } from "../../input/DateTap";
import { PickList } from "../../input/primitives";
import { useUi } from "../../store";

/** Station 10 actions: Clerk Window 3 — Operable Fork A (Defendant's Answer) vs. Fork B (Default Judgment Packet) / Craddock Set-Aside. */
export function S10Default(props: { locked: boolean }) {
  const { caseData, setCase, bumpGate, view } = useUi();
  const [data, setData] = useState<S10Data | null>(null);
  const [answerDate, setAnswerDate] = useState<string | null>(null);
  const [defaultDate, setDefaultDate] = useState<string | null>(null);
  const [pendingCounterclaim, setPendingCounterclaim] = useState<"none" | "contained_in_answer" | "separate_upload">("none");
  const [pendingJury, setPendingJury] = useState<"none" | "in_pleading" | "separate_upload">("none");
  const [pendingCert, setPendingCert] = useState<"none" | "included_in_pleading" | "separate_upload">("none");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  useEffect(() => {
    if (caseData) api.getS10(caseData.id).then(setData).catch(() => setErr("Could not load Answer / Default Desk."));
  }, [caseData?.id]);

  if (!caseData) return null;
  if (props.locked) {
    return (
      <p className="soon">
        {caseData.role === "defendant"
          ? "Upload your served Citation (Stage 5) first to unlock the Answer / Default fork."
          : "Upload your Return of Service (Stage 5) first to unlock the Answer / Default fork."}
      </p>
    );
  }
  if (!data) return <p className="soon">Opening Clerk Window 3…</p>;

  const id = caseData.id;
  const isDef = data.role === "defendant";
  const fork = data.fork_status || "open";
  const answerFiled = fork === "answer_filed";
  const defaultFiled = fork === "default_filed";

  const save = async (body: Partial<S10Data["packet"]>) => {
    setErr("");
    setBusy(true);
    try {
      setData(await api.putS10(id, body));
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  };

  const handleAnswerDrop = async (file: File) => {
    setErr("");
    setBusy(true);
    try {
      const next = await api.parseS10AnswerPending(id, file);
      setData(next);
      const pa = next.answer_packet?.pending_answer;
      setPendingCounterclaim(pa?.detected_counterclaim ? "contained_in_answer" : "none");
      setPendingJury(pa?.detected_jury_demand ? "in_pleading" : "none");
      setPendingCert(pa?.detected_certificate_of_service ? "included_in_pleading" : "none");
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not parse Defendant's Answer.");
    } finally {
      setBusy(false);
    }
  };

  const handleConfirmPendingAnswer = async () => {
    setErr("");
    setBusy(true);
    try {
      const pa = data.answer_packet?.pending_answer;
      const next = await api.commitS10AnswerPending(id, {
        filed_on: answerDate || pa?.suggested_filed_on || undefined,
        cause_number: pa?.detected_cause_number || undefined,
        counterclaim_mode: pendingCounterclaim,
        jury_demand_mode: pendingJury,
        certificate_of_service_mode: pendingCert,
      });
      setData(next);
      const refreshed = await api.getCase(id).catch(() => null);
      if (refreshed) setCase(refreshed);
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not confirm Defendant's Answer.");
    } finally {
      setBusy(false);
    }
  };

  const handleDefaultDrop = async (file: File) => {
    setErr("");
    setBusy(true);
    try {
      const next = await api.uploadS10DefaultPacket(id, file, defaultDate);
      setData(next);
      const refreshed = await api.getCase(id).catch(() => null);
      if (refreshed) setCase(refreshed);
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not log Default Judgment packet.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="station-actions">
      {data.notice ? <p className="run-badge">{data.notice}</p> : null}

      {isDef ? (
        <>
          <h4 className="step">1 · The 3-part Craddock test to undo a default</h4>
          <div className="pick-row">
            <button
              type="button"
              className={"chip" + (data.packet.accident_mistake ? " chip-on" : "")}
              disabled={busy}
              onClick={() => void save({ accident_mistake: !data.packet.accident_mistake })}
            >
              <span>{data.packet.accident_mistake ? "✓ " : "+ "}Failure to answer was accident or mistake</span>
              <small>Not intentional or conscious indifference</small>
            </button>
            <button
              type="button"
              className={"chip" + (data.packet.meritorious_defense ? " chip-on" : "")}
              disabled={busy}
              onClick={() => void save({ meritorious_defense: !data.packet.meritorious_defense })}
            >
              <span>{data.packet.meritorious_defense ? "✓ " : "+ "}I have a meritorious defense</span>
              <small>Supported by facts or exhibits</small>
            </button>
            <button
              type="button"
              className={"chip" + (data.packet.no_delay ? " chip-on" : "")}
              disabled={busy}
              onClick={() => void save({ no_delay: !data.packet.no_delay })}
            >
              <span>{data.packet.no_delay ? "✓ " : "+ "}New trial will not cause undue delay or injury</span>
              <small>Third Craddock element</small>
            </button>
          </div>

          <DateTap
            label="Optional: date the Default Judgment was signed (computes your deadline)"
            value={data.packet.judgment_on}
            max={data.today}
            onPick={(judgment_on) => void save({ judgment_on })}
          />

          {data.set_aside_clock ? (
            <div className={"clock clock-" + data.set_aside_clock.status}>
              <div className="clock-label">{data.set_aside_clock.label}</div>
              <div className="clock-due">{data.set_aside_clock.due_display}</div>
              <span className="rule">{data.set_aside_clock.rule_cite}</span>
            </div>
          ) : null}

          {data.packet_ready ? (
            <a className="tap tap-go doc-link" href="/api/v2/library42/tx_25_set_aside_craddock/pdf" download>
              ⬇ Download Blank Fillable Motion to Set Aside Default (Craddock .pdf)
            </a>
          ) : null}
        </>
      ) : (
        <>
          {data.answer_deadline ? (
            <div
              style={{
                padding: "9px 12px",
                borderRadius: 9,
                background: "rgba(31,58,95,0.35)",
                border: "1px solid rgba(212,168,67,0.4)",
                fontSize: 12.5,
              }}
            >
              <b>Answer Deadline (from Return of Service):</b> {data.answer_deadline.due_display}
              {data.answer_deadline.rule_cite ? ` · ${data.answer_deadline.rule_cite}` : ""}
              {data.answer_deadline.passed ? (
                <span style={{ marginLeft: 8, color: "#fca5a5", fontWeight: 700 }}>· Deadline Passed</span>
              ) : (
                <span style={{ marginLeft: 8, color: "#f2c14e", fontWeight: 700 }}>· Clock Running</span>
              )}
            </div>
          ) : null}

          {/* ================= FORK A: DEFENDANT FILED AN ANSWER ================= */}
          <div
            style={{
              padding: 12,
              borderRadius: 10,
              background: answerFiled ? "rgba(34,197,94,0.12)" : "rgba(18,25,38,0.88)",
              border: answerFiled
                ? "1.5px solid #22c55e"
                : defaultFiled
                  ? "1px solid rgba(255,255,255,0.1)"
                  : "1px solid rgba(212,168,67,0.45)",
              opacity: defaultFiled ? 0.55 : 1,
              display: "flex",
              flexDirection: "column",
              gap: 8,
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
              <b style={{ fontSize: 13, color: answerFiled ? "#86efac" : "#f2c14e" }}>
                FORK A · Defendant Filed an Answer (TRCP 92 / 502.5)
              </b>
              {answerFiled ? (
                <span style={{ fontSize: 11, fontWeight: 800, color: "#86efac" }}>✓ ON FILE · STAGE 6 GREEN</span>
              ) : defaultFiled ? (
                <span style={{ fontSize: 11, color: "#94a3b8" }}>MOOT (Default on file)</span>
              ) : (
                <span style={{ fontSize: 11, color: "#93c5fd" }}>Moots Default · Unlocks Courtroom</span>
              )}
            </div>

            {answerFiled ? (
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                <div style={{ fontSize: 12.5, color: "#e2e8f0" }}>
                  ✓ Recorded: <b>{data.answer_filing?.filename}</b>
                  {data.answer_filing?.filed_on ? ` · filed ${data.answer_filing.filed_on}` : ""}
                </div>
                <button type="button" className="tap tap-go" onClick={() => view("S11")}>
                  ⚖️ Proceed to Stage 7 · Courtroom &amp; Discovery →
                </button>
                <div
                  style={{
                    marginTop: 4,
                    padding: "8px 10px",
                    borderRadius: 8,
                    background: "rgba(15,22,34,0.75)",
                    border: "1px solid rgba(148,163,184,0.22)",
                    display: "flex",
                    flexDirection: "column",
                    gap: 6,
                    fontSize: 12,
                  }}
                >
                  <b>Conditional Answer-Packet Items (Initial Disclosures spawns as S11 clock, not an attachment):</b>
                  <div className="pick-row">
                    {(["none", "contained_in_answer", "separate_upload"] as const).map((mode) => (
                      <button
                        key={mode}
                        type="button"
                        className={"chip chip-mini" + ((data.answer_packet?.counterclaim_mode || "none") === mode ? " chip-on" : "")}
                        disabled={busy}
                        onClick={() => void api.putS10AnswerPacket(id, { counterclaim_mode: mode }).then(setData)}
                      >
                        <span>
                          Counterclaim: {mode === "none" ? "None" : mode === "contained_in_answer" ? "In Answer" : "Separate"}
                        </span>
                      </button>
                    ))}
                  </div>
                  <div className="pick-row">
                    {(["none", "in_pleading", "separate_upload"] as const).map((mode) => (
                      <button
                        key={mode}
                        type="button"
                        className={"chip chip-mini" + ((data.answer_packet?.jury_demand_mode || "none") === mode ? " chip-on" : "")}
                        disabled={busy}
                        onClick={() => void api.putS10AnswerPacket(id, { jury_demand_mode: mode }).then(setData)}
                      >
                        <span>
                          Jury Demand: {mode === "none" ? "None" : mode === "in_pleading" ? "In Pleading" : "Separate"}
                        </span>
                      </button>
                    ))}
                  </div>
                  <div className="pick-row">
                    {(["none", "included_in_pleading", "separate_upload"] as const).map((mode) => (
                      <button
                        key={mode}
                        type="button"
                        className={"chip chip-mini" + ((data.answer_packet?.certificate_of_service_mode || "none") === mode ? " chip-on" : "")}
                        disabled={busy}
                        onClick={() => void api.putS10AnswerPacket(id, { certificate_of_service_mode: mode }).then(setData)}
                      >
                        <span>
                          Cert. of Service: {mode === "none" ? "None" : mode === "included_in_pleading" ? "In Pleading" : "Separate"}
                        </span>
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            ) : defaultFiled ? (
              <p className="hint" style={{ margin: 0 }}>
                Mooted because a Default Judgment Packet is already logged on this case record.
              </p>
            ) : (
              <>
                <DateTap
                  label="Date Defendant's Answer was file-stamped (optional — defaults to today)"
                  value={answerDate}
                  max={data.today}
                  onPick={setAnswerDate}
                />
                <DropZone
                  busy={busy}
                  label="📥 Drop Defendant's Filed Original Answer (PDF or photo)"
                  hint="Parses opposing Answer PENDING — Fork A greens only after you confirm below."
                  accept=".pdf,.txt,image/*"
                  onFile={(f) => void handleAnswerDrop(f)}
                />
                {data.answer_packet?.pending_answer ? (
                  <div
                    style={{
                      padding: 10,
                      borderRadius: 9,
                      background: "rgba(31,58,95,0.4)",
                      border: "1.5px solid #d4a843",
                      display: "flex",
                      flexDirection: "column",
                      gap: 7,
                      fontSize: 12,
                    }}
                  >
                    <b style={{ color: "#f2c14e" }}>
                      ⏳ PENDING REVIEW · {data.answer_packet.pending_answer.filename} (Fork A not green yet)
                    </b>
                    {data.answer_packet.pending_answer.detected_cause_number ? (
                      <div>Detected Cause No.: <b>{data.answer_packet.pending_answer.detected_cause_number}</b></div>
                    ) : null}
                    <div className="pick-row">
                      <button
                        type="button"
                        className={"chip chip-mini" + (pendingCounterclaim !== "none" ? " chip-on" : "")}
                        onClick={() => setPendingCounterclaim((v) => (v === "none" ? "contained_in_answer" : "none"))}
                      >
                        {pendingCounterclaim !== "none" ? "✓ Counterclaim in Answer" : "+ Contains Counterclaim?"}
                      </button>
                      <button
                        type="button"
                        className={"chip chip-mini" + (pendingJury !== "none" ? " chip-on" : "")}
                        onClick={() => setPendingJury((v) => (v === "none" ? "in_pleading" : "none"))}
                      >
                        {pendingJury !== "none" ? "✓ Jury Demand Included" : "+ Includes Jury Demand?"}
                      </button>
                      <button
                        type="button"
                        className={"chip chip-mini" + (pendingCert !== "none" ? " chip-on" : "")}
                        onClick={() => setPendingCert((v) => (v === "none" ? "included_in_pleading" : "none"))}
                      >
                        {pendingCert !== "none" ? "✓ Cert. of Service Included" : "+ Cert. of Service?"}
                      </button>
                    </div>
                    <button
                      type="button"
                      className="tap tap-go"
                      disabled={busy}
                      onClick={() => void handleConfirmPendingAnswer()}
                    >
                      ✓ Confirm Filed Answer (Greens Fork A &amp; Spawns S11 Disclosures Clock)
                    </button>
                  </div>
                ) : null}
              </>
            )}
          </div>

          {/* ================= FORK B: NO ANSWER BY DEADLINE (DEFAULT PACKET) ================= */}
          <div
            style={{
              padding: 12,
              borderRadius: 10,
              background: defaultFiled ? "rgba(34,197,94,0.12)" : "rgba(18,25,38,0.88)",
              border: defaultFiled
                ? "1.5px solid #22c55e"
                : answerFiled
                  ? "1px solid rgba(255,255,255,0.1)"
                  : "1px solid rgba(212,168,67,0.45)",
              opacity: answerFiled ? 0.55 : 1,
              display: "flex",
              flexDirection: "column",
              gap: 10,
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
              <b style={{ fontSize: 13, color: defaultFiled ? "#86efac" : "#f2c14e" }}>
                FORK B · No Answer by Deadline — Default Judgment Packet (TRCP 239)
              </b>
              {defaultFiled ? (
                <span style={{ fontSize: 11, fontWeight: 800, color: "#86efac" }}>✓ ON FILE · STAGE 6 GREEN</span>
              ) : answerFiled ? (
                <span style={{ fontSize: 11, color: "#94a3b8" }}>MOOT (Answer on file)</span>
              ) : (
                <span style={{ fontSize: 11, color: "#fca5a5" }}>After Answer Deadline</span>
              )}
            </div>

            {answerFiled ? (
              <p className="hint" style={{ margin: 0 }}>
                Mooted under TRCP 239 because Defendant&apos;s Answer was filed on {data.answer_filing?.filed_on || "record"}. Default judgment is no longer available.
              </p>
            ) : defaultFiled ? (
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                <div style={{ fontSize: 12.5, color: "#e2e8f0" }}>
                  ✓ Recorded: <b>{data.default_filing?.filename}</b>
                  {data.default_filing?.filed_on ? ` · filed ${data.default_filing.filed_on}` : ""}
                </div>
                <button type="button" className="tap tap-go" onClick={() => view("S15")}>
                  🏛️ Proceed to Stage 7 · Judgment &amp; Post-Judgment →
                </button>
              </div>
            ) : (
              <>
                {data.answer_deadline && !data.answer_deadline.passed ? (
                  <p className="hint" style={{ margin: 0, color: "#f2c14e" }}>
                    ⏳ Note: Answer deadline ({data.answer_deadline.due_display}) has not passed yet. Prepare your blank attachments now and file after the deadline expires.
                  </p>
                ) : null}

                <h4 className="step" style={{ margin: "4px 0 0" }}>
                  {(caseData?.jurisdiction || "TX").toUpperCase() === "BC"
                    ? "1 · Required BC Default Judgment attachments (BCSC Rule 3-8 / Small Claims Rule 6)"
                    : "1 · Required Texas Default Judgment attachments"}
                </h4>
                <div className="pick-row">
                  <button
                    type="button"
                    className={"chip" + (data.packet.scra_checked ? " chip-on" : "")}
                    disabled={busy}
                    onClick={() => void save({ scra_checked: !data.packet.scra_checked })}
                  >
                    <span>
                      {data.packet.scra_checked ? "✓ " : "+ "}
                      {(caseData?.jurisdiction || "TX").toUpperCase() === "BC"
                        ? "Affidavit of Personal Service (Form 15) on file"
                        : "SCRA Military Status Affidavit verified"}
                    </span>
                    <small>
                      {(caseData?.jurisdiction || "TX").toUpperCase() === "BC"
                        ? "Required by BCSC Rule 3-8(2)"
                        : "Required by federal law (50 U.S.C. § 3931)"}
                    </small>
                  </button>
                  <button
                    type="button"
                    className={"chip" + (data.packet.last_known_address ? " chip-on" : "")}
                    disabled={busy}
                    onClick={() => void save({ last_known_address: !data.packet.last_known_address })}
                  >
                    <span>
                      {data.packet.last_known_address ? "✓ " : "+ "}
                      {(caseData?.jurisdiction || "TX").toUpperCase() === "BC"
                        ? "Requisition for Default Judgment (Form 17)"
                        : "Certificate of Last Known Address"}
                    </span>
                    <small>
                      {(caseData?.jurisdiction || "TX").toUpperCase() === "BC"
                        ? "Filed at BC Court Registry"
                        : "Required by TRCP 239a"}
                    </small>
                  </button>
                </div>

                {(caseData?.jurisdiction || "TX").toUpperCase() !== "BC" ? (
                  <div
                    style={{
                      padding: "9px 11px",
                      borderRadius: 8,
                      background: "rgba(31,58,95,0.28)",
                      border: "1px solid rgba(96,165,250,0.38)",
                      display: "flex",
                      flexDirection: "column",
                      gap: 6,
                      fontSize: 12,
                    }}
                  >
                    <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", justifyContent: "space-between", gap: 6 }}>
                      <b style={{ color: "#93c5fd" }}>🎖️ Free DoD SCRA Military Status Check (50 U.S.C. § 3931)</b>
                      <a
                        className="chip chip-mini doc-link"
                        href="https://scra.dmdc.osd.mil/scra/#/single-record"
                        target="_blank"
                        rel="noopener noreferrer"
                      >
                        Open Official DoD DMDC Portal ↗
                      </a>
                    </div>
                    <DropZone
                      busy={busy}
                      label={
                        data.scra_affidavit_uploaded
                          ? `✓ SCRA Affidavit on file (${data.scra_affidavit_filename || "uploaded"}) — drop to replace`
                          : "📥 Drop DoD DMDC Military Status Certificate / SCRA Affidavit (.pdf / photo)"
                      }
                      accept=".pdf,.txt,image/*"
                      onFile={async (f) => {
                        setBusy(true);
                        setErr("");
                        try {
                          const next = await api.uploadS10ScraAffidavit(id, f);
                          setData(next);
                          bumpGate();
                        } catch (e) {
                          setErr(e instanceof ApiError ? e.message : "Could not upload SCRA Military Certificate.");
                        } finally {
                          setBusy(false);
                        }
                      }}
                    />
                  </div>
                ) : null}

                {data.trcp_107h ? (
                  <div
                    style={{
                      padding: "8px 10px",
                      borderRadius: 8,
                      background: data.trcp_107h.ready ? "rgba(16,185,129,0.14)" : "rgba(245,158,11,0.12)",
                      border: data.trcp_107h.ready ? "1px solid rgba(52,211,153,0.5)" : "1px solid rgba(251,191,36,0.5)",
                      fontSize: 12,
                      color: data.trcp_107h.ready ? "#86efac" : "#fde68a",
                    }}
                  >
                    <b>{data.trcp_107h.ready ? "✓ TRCP 107(h) Satisfied:" : "🔒 TRCP 107(h) 10-Day Wait:"}</b>{" "}
                    Return filed {data.trcp_107h.return_filed_on} · {data.trcp_107h.days_on_file} full day(s) on file ·{" "}
                    {data.trcp_107h.ready
                      ? "Eligible for default judgment."
                      : `Earliest default date: ${data.trcp_107h.earliest_default_display}.`}
                  </div>
                ) : null}

                {data.default_blockers && data.default_blockers.length > 0 ? (
                  <div
                    style={{
                      padding: "8px 10px",
                      borderRadius: 8,
                      background: "rgba(185,28,28,0.16)",
                      border: "1px solid rgba(248,113,113,0.45)",
                      fontSize: 12,
                      color: "#fecaca",
                    }}
                  >
                    <b>🔒 Required before Default Judgment can be filed:</b>
                    <ul style={{ margin: "4px 0 0 18px", padding: 0 }}>
                      {data.default_blockers.map((b) => (
                        <li key={b}>{b}</li>
                      ))}
                    </ul>
                  </div>
                ) : null}

                <PickList
                  label="2 · Are your damages liquidated or unliquidated?"
                  disabled={busy}
                  value={data.packet.damages_type}
                  choices={[
                    { id: "liquidated", label: "Liquidated (written contract / receipts)", hint: "Proved by written instrument (TRCP 241)" },
                    { id: "unliquidated", label: "Unliquidated (needs hearing)", hint: "Court hears testimony on amount (TRCP 243)" },
                  ]}
                  onPick={(damages_type) => void save({ damages_type: damages_type as "liquidated" | "unliquidated" })}
                />

                {data.packet_ready ? (
                  <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                    <a className="tap tap-go doc-link" href="/api/v2/library42/tx_24_default_judgment/pdf" download>
                      ⬇ Download Blank Fillable Motion for Default Judgment (.pdf)
                    </a>
                    <div className="pick-row">
                      <a className="chip chip-mini doc-link" href="/api/v2/library42/tx_10_military_status_affidavit/pdf" download>
                        ⬇ SCRA Military Affidavit (.pdf)
                      </a>
                      <a className="chip chip-mini doc-link" href="/api/v2/library42/tx_09_cert_last_known_address/pdf" download>
                        ⬇ Last Known Address Cert (.pdf)
                      </a>
                    </div>
                  </div>
                ) : null}

                <DateTap
                  label="Date Default Judgment Packet was file-stamped (optional — defaults to today)"
                  value={defaultDate}
                  max={data.today}
                  onPick={setDefaultDate}
                />
                <DropZone
                  busy={busy}
                  label="📥 Drop File-Stamped Default Judgment Motion Packet (PDF or photo)"
                  hint="Logs your filed Default Packet, turns Stage 6 green, and moots the Answer fork."
                  accept=".pdf,.txt,image/*"
                  onFile={(f) => void handleDefaultDrop(f)}
                />
              </>
            )}
          </div>
        </>
      )}

      {err ? <p className="error">{err}</p> : null}
    </div>
  );
}
