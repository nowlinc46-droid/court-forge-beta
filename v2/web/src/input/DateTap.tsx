/** Tap a day on a calendar. No typing. */
import { useState } from "react";

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const DOW = ["Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"];

const iso = (y: number, m: number, d: number) => `${y}-${String(m + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
export const prettyDate = (v: string) => {
  const [y, m, d] = v.split("-").map(Number);
  return new Date(y, m - 1, d).toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric", year: "numeric" });
};

export function DateTap(props: {
  label: string;
  value?: string | null;
  suggested?: string | null;
  max?: string; // ISO; when set, dates after max are disabled
  defaultDate?: string;
  onPick: (isoDate: string) => void;
}) {
  const start = props.value || props.suggested || props.defaultDate || props.max || new Date().toISOString().slice(0, 10);
  const [y0, m0] = start.split("-").map(Number);
  const [year, setYear] = useState(y0);
  const [month, setMonth] = useState(m0 - 1);

  const shift = (months: number) => {
    const t = new Date(year, month + months, 1);
    setYear(t.getFullYear());
    setMonth(t.getMonth());
  };
  const first = new Date(year, month, 1).getDay();
  const days = new Date(year, month + 1, 0).getDate();
  const cells: (number | null)[] = [...Array(first).fill(null), ...Array.from({ length: days }, (_, i) => i + 1)];

  return (
    <div className="datetap">
      <div className="voice-label">{props.label}</div>
      {props.suggested && props.suggested !== props.value ? (
        <button type="button" className="chip chip-suggest" onClick={() => props.onPick(props.suggested!)}>
          <span>✓ {prettyDate(props.suggested)}</span>
          <small>Heard in your story — tap if right</small>
        </button>
      ) : null}
      {props.value ? <p className="picked">Selected: <b>{prettyDate(props.value)}</b></p> : null}
      <div className="cal-head">
        <button type="button" aria-label="Previous year" onClick={() => shift(-12)}>«</button>
        <button type="button" aria-label="Previous month" onClick={() => shift(-1)}>‹</button>
        <span>{MONTHS[month]} {year}</span>
        <button type="button" aria-label="Next month" onClick={() => shift(1)}>›</button>
        <button type="button" aria-label="Next year" onClick={() => shift(12)}>»</button>
      </div>
      <div className="cal-grid">
        {DOW.map((d) => (
          <span key={d} className="cal-dow">{d}</span>
        ))}
        {cells.map((d, i) => {
          if (d === null) return <span key={`e${i}`} />;
          const v = iso(year, month, d);
          const future = props.max ? v > props.max : false;
          return (
            <button
              key={v}
              type="button"
              className={"cal-day" + (v === props.value ? " cal-on" : "") + (v === props.suggested ? " cal-sug" : "")}
              disabled={future}
              aria-label={v}
              onClick={() => props.onPick(v)}
            >
              {d}
            </button>
          );
        })}
      </div>
    </div>
  );
}
