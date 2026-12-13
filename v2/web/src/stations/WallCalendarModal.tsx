import { useEffect, useMemo, useState } from "react";
import { api, type ClockCard, type FactCard } from "../api";
import { useUi } from "../store";

const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MONTHS = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
];

function pad2(n: number) {
  return n < 10 ? `0${n}` : `${n}`;
}

function toIso(y: number, m: number, d: number) {
  return `${y}-${pad2(m + 1)}-${pad2(d)}`;
}

function loadNotes(caseId: string): Record<string, string> {
  try {
    const raw = localStorage.getItem(`cf2.calNotes.${caseId}`);
    return raw ? (JSON.parse(raw) as Record<string, string>) : {};
  } catch {
    return {};
  }
}

function saveNotes(caseId: string, notes: Record<string, string>) {
  try {
    localStorage.setItem(`cf2.calNotes.${caseId}`, JSON.stringify(notes));
  } catch {
    // ignore storage quota errors
  }
}

/**
 * Interactive Monthly Wall Calendar (Room 2 · S03).
 * Opens directly to the interactive calendar grid + daily notes only (zero lesson wall of text).
 */
export function WallCalendarModal(props: { onClose: () => void; onNextStep?: () => void }) {
  const { caseData } = useUi();
  const now = new Date();
  const todayIso = toIso(now.getFullYear(), now.getMonth(), now.getDate());

  const [year, setYear] = useState(now.getFullYear());
  const [month, setMonth] = useState(now.getMonth());
  const [selectedIso, setSelectedIso] = useState(todayIso);
  const [clocks, setClocks] = useState<ClockCard[]>([]);
  const [facts, setFacts] = useState<FactCard[]>([]);
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [draftNote, setDraftNote] = useState("");
  const [savedFlash, setSavedFlash] = useState(false);

  const id = caseData?.id ?? "";

  useEffect(() => {
    if (!id) return;
    const loaded = loadNotes(id);
    setNotes(loaded);
    setDraftNote(loaded[todayIso] ?? "");

    api.getS03(id).then((d3) => setClocks(d3.clocks || [])).catch(() => null);
    api.getS02(id).then((d2) => setFacts(d2.facts || [])).catch(() => null);
  }, [id, todayIso]);

  useEffect(() => {
    setDraftNote(notes[selectedIso] ?? "");
    setSavedFlash(false);
  }, [selectedIso, notes]);

  const byDate = useMemo(() => {
    const map: Record<string, { clocks: ClockCard[]; facts: FactCard[] }> = {};
    for (const c of clocks) {
      if (!c.due_date) continue;
      if (!map[c.due_date]) map[c.due_date] = { clocks: [], facts: [] };
      map[c.due_date].clocks.push(c);
    }
    for (const f of facts) {
      if (!f.occurred_on) continue;
      if (!map[f.occurred_on]) map[f.occurred_on] = { clocks: [], facts: [] };
      map[f.occurred_on].facts.push(f);
    }
    return map;
  }, [clocks, facts]);

  if (!caseData) return null;

  const firstDow = new Date(year, month, 1).getDay();
  const daysInMonth = new Date(year, month + 1, 0).getDate();
  const cells: (number | null)[] = [
    ...Array.from({ length: firstDow }, () => null),
    ...Array.from({ length: daysInMonth }, (_, i) => i + 1),
  ];
  while (cells.length % 7 !== 0) cells.push(null);

  const prevMonth = () => {
    if (month === 0) {
      setMonth(11);
      setYear((y) => y - 1);
    } else {
      setMonth((m) => m - 1);
    }
  };

  const nextMonth = () => {
    if (month === 11) {
      setMonth(0);
      setYear((y) => y + 1);
    } else {
      setMonth((m) => m + 1);
    }
  };

  const jumpToIso = (iso: string) => {
    const parts = iso.split("-").map(Number);
    if (parts.length === 3 && !Number.isNaN(parts[0])) {
      setYear(parts[0]);
      setMonth(parts[1] - 1);
      setSelectedIso(iso);
    }
  };

  const handleSaveNote = () => {
    const next = { ...notes };
    const clean = draftNote.trim();
    if (clean) next[selectedIso] = clean;
    else delete next[selectedIso];
    setNotes(next);
    saveNotes(id, next);
    setSavedFlash(true);
    setTimeout(() => setSavedFlash(false), 1600);
  };

  const dayItems = byDate[selectedIso] ?? { clocks: [], facts: [] };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Interactive Case Wall Calendar"
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 78,
        background: "rgba(10, 14, 22, 0.86)",
        backdropFilter: "blur(6px)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: 18,
      }}
    >
      <div
        style={{
          width: "min(860px, 95vw)",
          maxHeight: "90vh",
          overflowY: "auto",
          background: "#141a24",
          border: "2px solid #d4a843",
          borderRadius: 14,
          boxShadow: "0 24px 70px rgba(0,0,0,0.78)",
          color: "#f4efe4",
        }}
      >
        {/* Header */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            padding: "11px 16px",
            background: "linear-gradient(90deg, #1f3350, #2c2117)",
            borderBottom: "1px solid rgba(212,168,67,0.45)",
          }}
        >
          <span style={{ fontSize: 12.5, letterSpacing: 1.2, color: "#e8c46b", fontWeight: 700 }}>
            📅 CASE WALL CALENDAR
          </span>
          <button type="button" className="chip chip-mini" onClick={props.onClose}>
            ✕ Back to Room
          </button>
        </div>

        <div style={{ padding: "16px 20px", display: "flex", flexDirection: "column", gap: 14 }}>
          {/* Month Navigation + Quick Deadline Jumps */}
          <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", justifyContent: "space-between", gap: 10 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <button type="button" className="chip chip-mini" onClick={prevMonth} aria-label="Previous month">
                ‹
              </button>
              <b style={{ fontSize: 16, minWidth: 155, textAlign: "center", color: "#fff8e8" }}>
                {MONTHS[month]} {year}
              </b>
              <button type="button" className="chip chip-mini" onClick={nextMonth} aria-label="Next month">
                ›
              </button>
              <button type="button" className="chip chip-mini" onClick={() => jumpToIso(todayIso)}>
                Today
              </button>
            </div>

            {clocks.length > 0 ? (
              <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                {clocks.slice(0, 3).map((ck, i) => (
                  <button
                    key={`${ck.kind}-${i}`}
                    type="button"
                    className="chip chip-mini chip-on"
                    onClick={() => jumpToIso(ck.due_date)}
                  >
                    ⏰ {ck.due_display}
                  </button>
                ))}
              </div>
            ) : null}
          </div>

          {/* 7-Column Interactive Calendar Grid */}
          <div>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(7, minmax(0, 1fr))", gap: 6, marginBottom: 6 }}>
              {WEEKDAYS.map((w) => (
                <div
                  key={w}
                  style={{ textAlign: "center", fontSize: 11.5, fontWeight: 700, color: "#e8c46b", letterSpacing: 0.6 }}
                >
                  {w}
                </div>
              ))}
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "repeat(7, minmax(0, 1fr))", gap: 6 }}>
              {cells.map((day, idx) => {
                if (day === null) {
                  return <div key={`empty-${idx}`} style={{ minHeight: 58, borderRadius: 8, background: "rgba(255,255,255,0.02)" }} />;
                }
                const iso = toIso(year, month, day);
                const isSelected = iso === selectedIso;
                const isToday = iso === todayIso;
                const info = byDate[iso];
                const hasClock = Boolean(info?.clocks.length);
                const hasFact = Boolean(info?.facts.length);
                const hasNote = Boolean(notes[iso]);

                return (
                  <button
                    key={iso}
                    type="button"
                    onClick={() => setSelectedIso(iso)}
                    style={{
                      minHeight: 58,
                      padding: "6px 7px",
                      borderRadius: 8,
                      border: isSelected
                        ? "2px solid #f2c14e"
                        : isToday
                          ? "1px solid #60a5fa"
                          : "1px solid rgba(255,255,255,0.12)",
                      background: isSelected
                        ? "rgba(212,168,67,0.22)"
                        : hasClock
                          ? "rgba(239,68,68,0.14)"
                          : "rgba(31,58,95,0.24)",
                      color: "#f4efe4",
                      cursor: "pointer",
                      display: "flex",
                      flexDirection: "column",
                      alignItems: "flex-start",
                      justifyContent: "space-between",
                      textAlign: "left",
                    }}
                  >
                    <span style={{ fontSize: 13, fontWeight: isSelected || isToday ? 800 : 600 }}>{day}</span>
                    <div style={{ display: "flex", gap: 4, alignItems: "center", fontSize: 10.5 }}>
                      {hasClock ? <span title="Deadline" style={{ color: "#fca5a5" }}>●</span> : null}
                      {hasFact ? <span title="Case Event" style={{ color: "#93c5fd" }}>●</span> : null}
                      {hasNote ? <span title="Daily Note">📝</span> : null}
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Selected Day Daily Notes & Markers */}
          <div
            style={{
              padding: 14,
              borderRadius: 10,
              background: "rgba(18,25,38,0.92)",
              border: "1px solid rgba(212,168,67,0.4)",
              display: "flex",
              flexDirection: "column",
              gap: 10,
            }}
          >
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
              <b style={{ color: "#f2c14e", fontSize: 13.5 }}>📝 Daily Notes · {selectedIso}</b>
              {savedFlash ? <span style={{ fontSize: 12, color: "#86efac" }}>✓ Saved</span> : null}
            </div>

            {dayItems.clocks.map((ck, i) => (
              <div
                key={`ck-${i}`}
                style={{
                  padding: "6px 10px",
                  borderRadius: 7,
                  background: "rgba(239,68,68,0.16)",
                  border: "1px solid rgba(248,113,113,0.4)",
                  fontSize: 12.5,
                }}
              >
                ⏰ <b>{ck.label}</b> ({ck.rule_cite})
              </div>
            ))}

            {dayItems.facts.map((f) => (
              <div
                key={f.id}
                style={{
                  padding: "6px 10px",
                  borderRadius: 7,
                  background: "rgba(59,130,246,0.14)",
                  border: "1px solid rgba(96,165,250,0.35)",
                  fontSize: 12.5,
                }}
              >
                📌 {f.text}
              </div>
            ))}

            <textarea
              data-optional-edit
              rows={3}
              value={draftNote}
              onChange={(e) => setDraftNote(e.target.value)}
              placeholder={`Add a daily note for ${selectedIso}…`}
              style={{ width: "100%", borderRadius: 8, padding: 10, fontSize: 13.5 }}
            />
            <div style={{ display: "flex", justifyContent: "flex-end", gap: 8 }}>
              {notes[selectedIso] ? (
                <button
                  type="button"
                  className="chip chip-mini"
                  onClick={() => {
                    setDraftNote("");
                    const next = { ...notes };
                    delete next[selectedIso];
                    setNotes(next);
                    saveNotes(id, next);
                  }}
                >
                  Clear Note
                </button>
              ) : null}
              <button type="button" className="chip chip-mini chip-on" onClick={handleSaveNote}>
                💾 Save Note
              </button>
            </div>
          </div>

          {props.onNextStep ? (
            <div style={{ display: "flex", justifyContent: "flex-end" }}>
              <button type="button" className="tap tap-go" onClick={props.onNextStep}>
                Continue to Evidence Binder →
              </button>
            </div>
          ) : null}
        </div>
      </div>
    </div>
  );
}
