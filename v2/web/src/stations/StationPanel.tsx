import { useEffect, useState } from "react";
import { api, ApiError, type GateResult } from "../api";
import { canSpeak, speak, stopSpeaking } from "../edu/speak";
import { TapButton } from "../input/primitives";
import { branchesFor, CLOSED, eduScript, MAP, stationById, wingById } from "../map";
import { statusOf, useUi } from "../store";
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

export function StationPanel(props: { onSynced: (station: string) => void; canMove: (evt?: string) => boolean; onGate: (passed: boolean) => void }) {
  const { caseData, viewing, setCase, view, gateTick } = useUi();
  const s = stationById(viewing);
  const status = statusOf(caseData, viewing);
  const heard = !!caseData?.edu_heard.includes(viewing);
  const [gate, setGate] = useState<GateResult | null>(null);
  const [error, setError] = useState<string>("");
  const [speaking, setSpeaking] = useState(false);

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

  // Spoken automatically the first time a user opens a station.
  useEffect(() => {
    setError("");
    if (s && caseData && !caseData.edu_heard.includes(s.id)) play();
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

  const wing = wingById(s.wing);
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

  return (
    <aside className="panel" aria-label={`Station ${s.n}`}>
      <div className="panel-top">
        <span className="badge">Station {s.n} of 15</span>
        <span className={"status status-" + status}>{STATUS_LABEL[status]}</span>
      </div>
      <h2>{s.stage}</h2>
      <p className="where">
        {wing?.name} · <em>{s.element}</em>
      </p>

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
        {!heard ? (
          <TapButton onTap={() => void markHeard()}>✓ I read / heard this lesson</TapButton>
        ) : (
          <p className="heard">✓ Lesson heard</p>
        )}
      </section>

      <section className="actions">
        <h3>Actions</h3>
        {s.id === "S01" ? (
          <S01Role locked={status !== "current"} />
        ) : s.id === "S02" ? (
          <S02Story locked={status === "locked"} />
        ) : s.id === "S03" ? (
          <S03Clock locked={status === "locked"} />
        ) : s.id === "S04" ? (
          <S04Vault locked={status === "locked"} />
        ) : s.id === "S05" ? (
          <S05Rules locked={status === "locked"} />
        ) : s.id === "S06" ? (
          <S06Pleading locked={status === "locked"} />
        ) : s.id === "S07" ? (
          <S07Fees locked={status === "locked"} />
        ) : s.id === "S08" ? (
          <S08EFile locked={status === "locked"} />
        ) : s.id === "S09" ? (
          <S09Service locked={status === "locked"} />
        ) : s.id === "S10" ? (
          <S10Default locked={status === "locked"} />
        ) : s.id === "S11" || s.id === "S12" || s.id === "S13" || s.id === "S14" || s.id === "S15" ? (
          <BackWingClocks stationId={s.id} />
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
            <p>End of the map for this case.</p>
          )}
          {error ? <p className="error">{error}</p> : null}
        </section>
      ) : null}

      <p className="disclaimer">{MAP.disclaimer}</p>
    </aside>
  );
}
