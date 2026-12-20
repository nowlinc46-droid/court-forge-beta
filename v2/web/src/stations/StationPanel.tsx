import { useEffect, useState } from "react";
import { api, ApiError, type GateResult } from "../api";
import { canSpeak, speak, stopSpeaking } from "../edu/speak";
import { STATION_QA } from "../edu/stationQa";
import { TapButton } from "../input/primitives";
import { VoiceCapture } from "../input/VoiceCapture";
import { branchesFor, CLOSED, eduScript, MAP, roomForStation, stationById, stationsInRoom } from "../map";
import { STATUS_COLOR, statusOf, useUi } from "../store";
import { BackWingClocks } from "./BackWingClocks";
import { S01Role } from "./S01/S01Role";
import { S02Story } from "./S02/S02Story";
import { S03Clock } from "./S03/S03Clock";
import { S04Vault } from "./S04/S04Vault";
import { S05Rules } from "./S05/S05Rules";
import { S06Pleading } from "./S06/S06Pleading";
import { S07Fees } from "./S07/S07Fees";
import { S08EFile } from "./S08/S08EFile";
import { S09Service } from "./S09/S09Service";
import { S10Default } from "./S10/S10Default";

/** Which milestone delivers each station's actions (education is live everywhere now). */
const MILESTONE: Record<string, string> = {
  S01: "M0", S02: "M1", S03: "M1", S04: "M2", S05: "M3", S06: "M3", S07: "M3",
  S08: "M4", S09: "M4", S10: "M4", S11: "M6", S12: "M6", S13: "M6", S14: "M6", S15: "M6",
};

const STATUS_LABEL = { current: "You are here", done: "Completed", review: "Review (skipped by your posture)", locked: "Locked — lesson available" };

export function StationPanel(props: {
  onSynced: (station: string) => void;
  canMove: (evt?: string) => boolean;
  onGate: (passed: boolean) => void;
  onClose?: () => void;
  onOpenEduScreen?: (stationId: string) => void;
}) {
  const { caseData, viewing, setCase, view, gateTick, isDev } = useUi();
  const s = stationById(viewing);
  const status = statusOf(caseData, viewing);
  const heard = !!caseData?.edu_heard.includes(viewing);
  const [gate, setGate] = useState<GateResult | null>(null);
  const [error, setError] = useState<string>("");
  const [speaking, setSpeaking] = useState(false);
  const [guideOpen, setGuideOpen] = useState(false);
  const [guideAnswer, setGuideAnswer] = useState<{ text: string; provider: string } | null>(null);
  const [guideBusy, setGuideBusy] = useState(false);
  const [qaFilter, setQaFilter] = useState<"all" | "motions" | "efile">("all");
  const [qaIndex, setQaIndex] = useState(0);
  const [clerkScreenOpen, setClerkScreenOpen] = useState(false);

  const cutStationLesson =
    s?.id === "S02" || s?.id === "S06" || s?.id === "S08" || s?.id === "S09" || (s?.id === "S10" && status !== "locked");
  const hasClerkOrientationScreen = s?.id === "S08" || s?.id === "S09";

  const markHeard = async () => {
    if (!caseData || caseData.edu_heard.includes(viewing)) return;
    setCase(await api.hear(caseData.id, viewing));
  };

  const play = () => {
    // No speech engine: the lesson stays on screen and the user taps "I read" instead.
    if (!s || !canSpeak()) return;
    setSpeaking(true);
    speak(eduScript(s, caseData?.role), () => {
      setSpeaking(false);
      void markHeard();
    });
  };

  // Spoken automatically the first time a user opens a station (skip S02 after Room 2 Orientation, and cut S08/S09/S10 static lesson).
  useEffect(() => {
    setError("");
    setGuideAnswer(null);
    setQaFilter("all");
    setQaIndex(0);
    setClerkScreenOpen(false);
    if (!s || !caseData) return () => stopSpeaking();
    if (s.id === "S02" || s.id === "S06" || s.id === "S08" || s.id === "S09" || (s.id === "S10" && status !== "locked")) {
      if (!caseData.edu_heard.includes(s.id)) void markHeard();
      return () => stopSpeaking();
    }
    if (!caseData.edu_heard.includes(s.id)) play();
    return () => stopSpeaking();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [viewing, caseData?.id]);

  // Server gate preview for the current station.
  useEffect(() => {
    if (!caseData || status !== "current") {
      setGate(null);
      return;
    }
    api.gate(caseData.id, viewing).then((g) => {
      setGate(g);
      props.onGate(g.passed);
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [caseData, viewing, status, gateTick]);

  if (!s) {
    return (
      <aside className="panel">
        <h2>Case closed</h2>
        <p>This case has been settled or dismissed. Every room still teaches; tap any station to review.</p>
      </aside>
    );
  }

  const homeRoom = roomForStation(s.id);
  const roomStations = stationsInRoom(homeRoom.id);
  const branches = branchesFor(s.id);
  const nextId = MAP.transitions[s.id]?.[0];

  const move = async (evt?: string) => {
    if (!caseData) return;
    setError("");
    try {
      const c = await api.advance(caseData.id, evt);
      setCase(c);
      props.onSynced(c.current_station);
      if (c.current_station !== CLOSED) view(c.current_station);
    } catch (e) {
      setError(e instanceof ApiError ? [e.message, ...e.missing].join(" · ") : "Something went wrong.");
    }
  };

  const roleNote = caseData?.role === "plaintiff" || caseData?.role === "defendant" ? s.roleNotes?.[caseData.role] : undefined;
  const prevStationId = s.n > 1 ? `S${String(s.n - 1).padStart(2, "0")}` : null;

  return (
    <aside className="panel" aria-label={`Station ${s.n}`}>
      <div className="panel-top">
        {(import.meta.env.DEV || isDev) && prevStationId ? (
          <button
            type="button"
            className="chip chip-mini"
            title={`Dev: jump back to ${prevStationId}`}
            onClick={() => view(prevStationId)}
          >
            ← {prevStationId}
          </button>
        ) : null}
        <span className="badge">Station {s.n} of 15</span>
        <span className={"status status-" + status}>{STATUS_LABEL[status]}</span>
        {props.onClose ? (
          <button type="button" className="panel-close" aria-label="Hide station card" onClick={props.onClose}>
            ✕
          </button>
        ) : null}
      </div>
      <h2>{s.stage}</h2>
      <p className="where">
        {homeRoom.name} · <em>{s.element}</em>
      </p>
      <div className="room-substations" role="navigation" aria-label={`${homeRoom.name} stations`}>
        {roomStations.map((rs) => {
          const rst = statusOf(caseData, rs.id);
          return (
            <button
              key={rs.id}
              type="button"
              className={"sub-tab" + (rs.id === s.id ? " sub-tab-on" : "")}
              onClick={() => view(rs.id)}
            >
              <span className="room-dot" style={{ background: STATUS_COLOR[rst] }} />
              <span>{rs.n}. {rs.stage.split(" ")[0]}</span>
            </button>
          );
        })}
      </div>

      {hasClerkOrientationScreen ? (
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 10 }}>
          <span className="hint" style={{ margin: 0 }}>
            {s.id === "S08" ? "E-Filing & Cause Number Orientation" : "Citation & Service Orientation"}
          </span>
          <button
            type="button"
            className="chip chip-mini chip-on"
            onClick={() => {
              setClerkScreenOpen(true);
              play();
            }}
          >
            🎬 Orientation Screen
          </button>
        </div>
      ) : null}

      {clerkScreenOpen && hasClerkOrientationScreen ? (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={`${s.stage} Orientation Screen`}
          style={{
            position: "fixed",
            inset: 0,
            zIndex: 85,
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
              width: "min(780px, 94vw)",
              background: "#141a24",
              border: "2px solid #d4a843",
              borderRadius: 14,
              overflow: "hidden",
              color: "#f4efe4",
            }}
          >
            <div
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                padding: "10px 16px",
                background: "linear-gradient(90deg, #1f3350, #2c2117)",
                borderBottom: "1px solid rgba(212,168,67,0.45)",
              }}
            >
              <span style={{ fontSize: 12, letterSpacing: 1.2, color: "#e8c46b", fontWeight: 700 }}>
                ROOM 1 · {s.stage.toUpperCase()} ORIENTATION
              </span>
              <div style={{ display: "flex", gap: 8 }}>
                <button
                  type="button"
                  className="chip chip-mini"
                  onClick={() => (speaking ? (stopSpeaking(), setSpeaking(false)) : play())}
                >
                  {speaking ? "⏹ Stop Audio" : "🔊 Play Audio"}
                </button>
                <button
                  type="button"
                  className="chip chip-mini"
                  onClick={() => {
                    stopSpeaking();
                    setSpeaking(false);
                    setClerkScreenOpen(false);
                  }}
                >
                  ✕ Close
                </button>
              </div>
            </div>
            <div
              style={{
                padding: "28px 22px",
                background: "radial-gradient(circle at top right, rgba(42,74,120,0.34), rgba(11,15,24,0.98))",
                display: "grid",
                gridTemplateColumns: "repeat(3, minmax(0, 1fr))",
                gap: 12,
              }}
            >
              {(s.id === "S08"
                ? [
                    { icon: "🔍", title: "1 · Pre-Flight PDF", sub: "Signed · Redacted · Letter" },
                    { icon: "📤", title: "2 · Submit eFileTexas", sub: "Pay Fee or TRCP 145 (#4)" },
                    { icon: "🏛️", title: "3 · Bind File-Stamp", sub: "Cause No. + Receipt Stored" },
                  ]
                : [
                    { icon: "📜", title: "1 · Clerk Issues Citation", sub: "TRCP 99 Service Address" },
                    { icon: "📬", title: "2 · Formal Service", sub: "Constable · Sheriff · Server" },
                    { icon: "✓", title: "3 · Return of Service", sub: "TRCP 107 Anchors Answer Clock" },
                  ]
              ).map((tile) => (
                <div
                  key={tile.title}
                  style={{
                    background: "rgba(212,168,67,0.12)",
                    border: "1px solid rgba(212,168,67,0.45)",
                    borderRadius: 10,
                    padding: "20px 12px",
                    textAlign: "center",
                  }}
                >
                  <div style={{ fontSize: 32, marginBottom: 8 }}>{tile.icon}</div>
                  <div style={{ fontSize: 14, fontWeight: 700 }}>{tile.title}</div>
                  <div style={{ fontSize: 12, color: "#c9d4e3", marginTop: 4 }}>{tile.sub}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      ) : null}

      {!cutStationLesson ? (
        <section className="edu">
          <div className="edu-head">
            <h3>Lesson</h3>
            <TapButton onTap={speaking ? () => { stopSpeaking(); setSpeaking(false); } : play}>
              {speaking ? "■ Stop" : heard ? "🔊 Replay" : "🔊 Listen"}
            </TapButton>
          </div>
          <p><b>What:</b> {s.edu.what}</p>
          <p><b>Why:</b> {s.edu.why}</p>
          <p><b>If missed:</b> {s.edu.missed}</p>
          {roleNote ? <p className="role-note">{roleNote}</p> : null}
          <p><b>Your options:</b> {s.edu.options}</p>
          <div className="rules">
            {s.rules.map((r) => (
              <span key={r} className="rule">{r}</span>
            ))}
          </div>
          {props.onOpenEduScreen ? (
            <TapButton
              tone={heard ? "plain" : "go"}
              onTap={() => {
                if (!heard) void markHeard();
                props.onOpenEduScreen?.(s.id);
              }}
            >
              {heard ? "✓ Learned · Open Law Library Education Screen →" : "📺 Open Law Library Education Screen →"}
            </TapButton>
          ) : !heard ? (
            <TapButton onTap={() => void markHeard()}>✓ I read / heard this lesson</TapButton>
          ) : (
            <p className="heard">✓ Lesson heard</p>
          )}
        </section>
      ) : null}

      <section className="actions">
        <h3>Actions</h3>
        {s.id === "S01" ? (
          <S01Role locked={status !== "current"} />
        ) : s.id === "S02" ? (
          <S02Story locked={status === "locked"} />
        ) : s.id === "S03" ? (
          <S03Clock locked={!caseData?.unlocked.includes("S02") && status === "locked"} />
        ) : s.id === "S04" ? (
          <S04Vault locked={!caseData?.unlocked.includes("S02") && status === "locked"} />
        ) : s.id === "S05" ? (
          <S05Rules locked={!caseData?.unlocked.includes("S02") && status === "locked"} />
        ) : s.id === "S06" ? (
          <S06Pleading locked={!caseData?.unlocked.includes("S02") && status === "locked"} />
        ) : s.id === "S07" ? (
          <S07Fees locked={status === "locked"} />
        ) : s.id === "S08" ? (
          <S08EFile locked={status === "locked"} />
        ) : s.id === "S09" ? (
          <S09Service locked={status === "locked"} />
        ) : s.id === "S10" ? (
          <S10Default locked={status === "locked"} />
        ) : s.id === "S11" || s.id === "S12" || s.id === "S13" || s.id === "S14" || s.id === "S15" ? (
          <BackWingClocks stationId={s.id} locked={status === "locked"} />
        ) : (
          <p className="soon">
            Tap-and-voice actions for this station arrive in milestone {MILESTONE[s.id]}. Inputs planned: {s.inputs.join(", ")}.
          </p>
        )}
      </section>

      {status === "current" ? (
        <section className="gate">
          {gate && !gate.passed ? (
            <ul className="missing">
              {gate.missing.map((m) => (
                <li key={m}>○ {m}</li>
              ))}
            </ul>
          ) : null}
          {branches.length ? (
            <div className="branch-row">
              {branches.map((b) => (
                <TapButton key={b.event} tone="go" disabled={!gate?.passed || !props.canMove(b.event)} onTap={() => void move(b.event)}>
                  {b.label} →
                </TapButton>
              ))}
            </div>
          ) : nextId ? (
            <TapButton tone="go" disabled={!gate?.passed || !props.canMove()} onTap={() => void move()}>
              Continue → {s.id === "S01" ? "enter the courthouse" : `Station ${stationById(nextId)?.n}`}
            </TapButton>
          ) : (
            <TapButton
              tone="go"
              disabled={!gate?.passed}
              onTap={async () => {
                if (!caseData) return;
                await api.completeCase(caseData.id);
                const refreshed = await api.getCase(caseData.id);
                setCase(refreshed);
                props.onSynced(CLOSED);
              }}
            >
              ✓ Mark Case Complete
            </TapButton>
          )}
          {error ? <p className="error">{error}</p> : null}
        </section>
      ) : null}

      {!props.onOpenEduScreen ? (
      <section className="guide-box">
        <div className="edu-head">
          <h3>Texas Guide (AI)</h3>
          <TapButton onTap={() => setGuideOpen((v) => !v)}>{guideOpen ? "Hide" : "💬 Example Q&A & Ask"}</TapButton>
        </div>
        {guideOpen ? (() => {
          const activeTier = (caseData?.court_tier || "").toLowerCase();
          const isNonJpTier = activeTier === "district" || activeTier === "business" || activeTier === "county";
          const rawQa = STATION_QA[s.id] ?? [];
          const allQa = isNonJpTier
            ? rawQa.filter((x) => !/Justice Court|TRCP 506\.1|TRCP 500\.9/i.test(x.q))
            : rawQa;
          const hasGroups = allQa.some((x) => x.group);
          const filteredQa = hasGroups && qaFilter !== "all" ? allQa.filter((x) => x.group === qaFilter) : allQa;
          const safeIdx = filteredQa.length ? Math.min(qaIndex, filteredQa.length - 1) : 0;
          const activeQa = filteredQa[safeIdx];
          return (
            <>
              {filteredQa.length ? (
                <div className="qa-index-card">
                  <div className="edu-head">
                    <div className="locker-sec-label" style={{ margin: 0 }}>
                      Example Q&amp;A ({safeIdx + 1} of {filteredQa.length})
                    </div>
                    {hasGroups ? (
                      <div className="qa-filter-row">
                        <button type="button" className={qaFilter === "all" ? "pill pill-on" : "pill"} onClick={() => { setQaFilter("all"); setQaIndex(0); }}>All ({allQa.length})</button>
                        <button type="button" className={qaFilter === "motions" ? "pill pill-on" : "pill"} onClick={() => { setQaFilter("motions"); setQaIndex(0); }}>Top 10 Motions</button>
                        <button type="button" className={qaFilter === "efile" ? "pill pill-on" : "pill"} onClick={() => { setQaFilter("efile"); setQaIndex(0); }}>eFile Rejections</button>
                      </div>
                    ) : null}
                  </div>
                  <div className="qa-index-pills" aria-label="Q&A index">
                    {filteredQa.map((item, idx) => (
                      <button
                        key={item.q}
                        type="button"
                        className={"qa-idx-btn" + (idx === safeIdx ? " qa-idx-on" : "")}
                        onClick={() => setQaIndex(idx)}
                      >
                        {idx + 1}
                      </button>
                    ))}
                  </div>
                  {activeQa ? (
                    <div className="qa-single">
                      <div className="edu-head">
                        <b>❓ {activeQa.q}</b>
                        <button
                          type="button"
                          className="pencil"
                          aria-label="Read Q&A aloud"
                          onClick={() => speak(`${activeQa.q} ${activeQa.a}`)}
                        >
                          🔊
                        </button>
                      </div>
                      <p style={{ margin: "6px 0" }}>{activeQa.a}</p>
                      <div className="qa-index-nav">
                        <button
                          type="button"
                          className="btn-secondary"
                          disabled={safeIdx === 0}
                          onClick={() => setQaIndex((i) => Math.max(0, i - 1))}
                        >
                          ◀ Prev
                        </button>
                        <span className="hint" style={{ margin: 0 }}>{safeIdx + 1} / {filteredQa.length}</span>
                        <button
                          type="button"
                          className="btn-secondary"
                          disabled={safeIdx >= filteredQa.length - 1}
                          onClick={() => setQaIndex((i) => Math.min(filteredQa.length - 1, i + 1))}
                        >
                          Next ▶
                        </button>
                      </div>
                    </div>
                  ) : null}
                </div>
              ) : null}
              <VoiceCapture
                busy={guideBusy}
                label="Or ask your own question by voice (TRCP 21c redacted)"
                submitLabel="💬 Ask AI Guide"
                onText={async (q) => {
                  if (!caseData) return;
                  setGuideBusy(true);
                  try {
                    const res = await api.askAssistant(caseData.id, s.id, q);
                    setGuideAnswer({ text: res.answer, provider: res.provider });
                    speak(res.answer);
                  } finally {
                    setGuideBusy(false);
                  }
                }}
              />
              {guideAnswer ? (
                <div className="guide-reply">
                  <p>{guideAnswer.text}</p>
                  <small>
                    {guideAnswer.provider === "gemini"
                      ? "Answered by Gemini · Procedural education only"
                      : guideAnswer.provider === "curated"
                        ? "Texas procedural Q&A · Spoken aloud"
                        : "Offline procedural guide"}
                  </small>
                </div>
              ) : null}
            </>
          );
        })() : null}
      </section>
      ) : null}

      <p className="disclaimer">{MAP.disclaimer}</p>
    </aside>
  );
}
