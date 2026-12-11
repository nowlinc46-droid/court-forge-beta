import { useEffect, useState } from "react";
import { api, ApiError, type ClockCard, type S03Data } from "../../api";
import { speak } from "../../edu/speak";
import { DateTap } from "../../input/DateTap";
import { PickList } from "../../input/primitives";
import { useUi } from "../../store";

function daysText(c: ClockCard) {
  if (c.status === "overdue") return `${Math.abs(c.days_left)} days ago`;
  if (c.status === "today") return "TODAY";
  return `${c.days_left} day${c.days_left === 1 ? "" : "s"} left`;
}

function ClockFace({ c }: { c: ClockCard }) {
  const say = () => speak(`${c.label}. ${c.due_display}. ${daysText(c)}. ${c.basis}`);
  return (
    <div className={"clock clock-" + c.status}>
      <div className="clock-top">
        <span className="clock-label">{c.label}</span>
        <button type="button" className="pencil" aria-label="Read this clock aloud" onClick={say}>🔊</button>
      </div>
      <div className="clock-due">{c.due_display}</div>
      <div className="clock-left">{daysText(c)}</div>
      <p className="clock-basis">{c.basis}</p>
      {c.roll_note ? <p className="clock-basis">Moved: {c.roll_note.replace(/[()]/g, "")}</p> : null}
      <span className="rule">{c.rule_cite}</span>
    </div>
  );
}

/** Station 3 actions: tap dates, the clock does the math (never the AI). */
export function S03Clock(props: { locked: boolean }) {
  const { caseData, bumpGate, setClockBadge } = useUi();
  const [d, setD] = useState<S03Data | null>(null);
  const [err, setErr] = useState("");

  const accept = (x: S03Data) => {
    setD(x);
    const first = x.clocks.find((c) => c.kind === "answer") ?? x.clocks[0];
    setClockBadge(first ? `${first.due_display} · ${daysText(first)}` : "");
  };

  useEffect(() => {
    if (caseData) api.getS03(caseData.id).then(accept).catch(() => setErr("Could not load the clock."));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [caseData?.id]);

  if (!caseData) return null;
  if (props.locked) return <p className="soon">The clock unlocks after Station 2. Its lesson is open now.</p>;
  if (!d) return <p className="soon">Loading the clock…</p>;

  const save = async (body: Parameters<typeof api.putS03>[1]) => {
    setErr("");
    try {
      accept(await api.putS03(caseData.id, body));
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Something went wrong.");
    }
  };

  const defendant = caseData.role === "defendant";
  const filedOrServed = caseData.posture !== "pre_suit";

  return (
    <div className="station-actions">
      {d.clocks.map((c) => (
        <ClockFace key={c.kind} c={c} />
      ))}

      {defendant ? (
        <>
          {filedOrServed ? (
            <DateTap label="When were you served with the lawsuit papers?" value={d.served_on} suggested={d.served_on_suggested} max={d.today} onPick={(v) => void save({ served_on: v })} />
          ) : (
            <p className="hint">You haven't been served, so no answer clock is running yet.</p>
          )}
          <DateTap
            label="Optional: if this is about a debt, when did you last pay or fall behind?"
            value={d.incident_on}
            max={d.today}
            onPick={(v) => void save({ incident_on: v })}
          />
        </>
      ) : (
        <>
          <PickList
            label="What kind of claim is this?"
            choices={d.claim_families.map((f) => ({ id: f.id, label: f.label, hint: `${f.years}-year general rule` }))}
            value={d.claim_family}
            onPick={(v) => void save({ claim_family: v })}
          />
          <DateTap label="When did it happen?" value={d.incident_on} max={d.today} onPick={(v) => void save({ incident_on: v })} />
          {d.claim_family === "dtpa" && !filedOrServed ? (
            <>
              <PickList
                label="Has a written DTPA notice letter been sent? (required 60 days before suing)"
                choices={[
                  { id: "sent", label: "Yes, it was sent" },
                  { id: "not_yet", label: "Not yet", hint: "The Notice box in this alcove will build it (M3)" },
                ]}
                value={d.dtpa_notice}
                onPick={(v) => void save({ dtpa_notice: v })}
              />
              {d.dtpa_notice === "sent" ? (
                <DateTap label="When was the notice letter sent?" value={d.dtpa_notice_on} max={d.today} onPick={(v) => void save({ dtpa_notice_on: v })} />
              ) : null}
            </>
          ) : null}
        </>
      )}
      <p className="hint">Dates are counted by fixed Texas rules, including weekend and court-holiday rollovers. Always compare with any date printed on your court papers.</p>
      {err ? <p className="error">{err}</p> : null}
    </div>
  );
}
