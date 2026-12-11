import { useEffect, useState } from "react";
import { api, ApiError, type BackWingData, type ClockCard } from "../api";
import { speak } from "../edu/speak";
import { DateTap } from "../input/DateTap";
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

/** M5: Back-wing spoken education + deterministic statutory clocks for Stations 11-15 (document actions locked in v1). */
export function BackWingClocks(props: { stationId: "S11" | "S12" | "S13" | "S14" | "S15" }) {
  const { caseData, setAppealBadge } = useUi();
  const [data, setData] = useState<BackWingData | null>(null);
  const [openStep, setOpenStep] = useState<number | null>(null);
  const [err, setErr] = useState("");

  const accept = (d: BackWingData) => {
    setData(d);
    const app = d.clocks.S15.find((c) => c.kind === "appeal");
    if (app) setAppealBadge(`Appeal due ${app.due_display}`);
  };

  useEffect(() => {
    if (caseData) api.getBackWings(caseData.id).then(accept).catch(() => setErr("Could not load statutory clocks."));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [caseData?.id, props.stationId]);

  if (!caseData) return null;
  if (!data) return <p className="soon">Loading Texas statutory clocks…</p>;

  const save = async (body: Partial<BackWingData["dates"]>) => {
    setErr("");
    try {
      accept(await api.putBackWings(caseData.id, body));
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not compute clock.");
    }
  };

  const isJp = data.court_tier === "jp";

  return (
    <div className="station-actions">
      <p className="role-note">
        <b>v1 Education &amp; Statutory Clocks Active</b> · Full document-assembly actions for Wings 6–8 unlock in Milestone M6.
      </p>

      {props.stationId === "S11" ? (
        <>
          {isJp ? (
            <p className="hint">
              <b>TRCP 500.9 (Justice Court):</b> There is no automatic discovery in Justice Court — you must ask the judge in writing for permission first.
            </p>
          ) : (
            <DateTap
              label="County / District: tap the date the first Answer was filed (computes 30-day Initial Disclosures)"
              value={data.dates.answer_filed_on}
              defaultDate={data.today}
              onPick={(answer_filed_on) => void save({ answer_filed_on })}
            />
          )}
          <DateTap
            label="Tap the date discovery requests were served (computes 30-day response / Deemed Admissions clock)"
            value={data.dates.discovery_received_on}
            defaultDate={data.today}
            onPick={(discovery_received_on) => void save({ discovery_received_on })}
          />
          {data.clocks.S11.map((c) => <ClockMini key={c.kind} c={c} />)}
        </>
      ) : null}

      {props.stationId === "S12" ? (
        <>
          <DateTap
            label="Tap the Summary Judgment hearing date (computes strict 7-day response deadline)"
            value={data.dates.msj_hearing_on}
            defaultDate={data.today}
            onPick={(msj_hearing_on) => void save({ msj_hearing_on })}
          />
          {data.clocks.S12.map((c) => <ClockMini key={c.kind} c={c} />)}
        </>
      ) : null}

      {props.stationId === "S13" ? (
        <>
          <DateTap
            label={`Tap your trial date (computes ${isJp ? "14-day JP" : "30-day County/District"} Jury Demand deadline)`}
            value={data.dates.trial_on}
            defaultDate={data.today}
            onPick={(trial_on) => void save({ trial_on })}
          />
          {data.clocks.S13.map((c) => <ClockMini key={c.kind} c={c} />)}
        </>
      ) : null}

      {props.stationId === "S14" ? (
        <div className="shelf-list">
          <p className="hint">Tap any stage of a Texas civil trial to hear what happens at that station:</p>
          {data.trial_order.map((st) => (
            <button
              key={st.n}
              type="button"
              className={"rule-book" + (openStep === st.n ? " rule-book-open" : "")}
              onClick={() => {
                setOpenStep(st.n);
                speak(`Step ${st.n}. ${st.title}. ${st.detail}`);
              }}
            >
              <div className="rule-book-top">
                <span className="badge">{st.n}</span>
                <b>{st.title}</b>
                <span className="rule">{st.cite}</span>
              </div>
              {openStep === st.n ? <p className="rule-book-body">{st.detail}</p> : null}
            </button>
          ))}
        </div>
      ) : null}

      {props.stationId === "S15" ? (
        <>
          <DateTap
            label="Tap the date the Final Judgment was signed (computes all 3 Exit Door clocks)"
            value={data.dates.judgment_on}
            max={data.today}
            onPick={(judgment_on) => void save({ judgment_on })}
          />
          {data.clocks.S15.map((c) => <ClockMini key={c.kind} c={c} />)}
        </>
      ) : null}

      {err ? <p className="error">{err}</p> : null}
    </div>
  );
}
