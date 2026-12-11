import { useMachine } from "@xstate/react";
import { useEffect, useState } from "react";
import { api } from "./api";
import { caseMachine } from "./machine/caseMachine";
import { CLOSED, MAP } from "./map";
import { StationPanel } from "./stations/StationPanel";
import { STATUS_COLOR, statusOf, useUi } from "./store";
import { Courthouse } from "./wings/Courthouse";

const CASE_KEY = "cf2.caseId";

export function App() {
  const { caseData, setCase, view, viewing } = useUi();
  const [snap, send] = useMachine(caseMachine);
  const [overview, setOverview] = useState(true);
  const [loadError, setLoadError] = useState("");

  // Load or create the case, then mirror server position into the machine.
  useEffect(() => {
    (async () => {
      try {
        const saved = localStorage.getItem(CASE_KEY);
        let c = saved ? await api.getCase(saved).catch(() => null) : null;
        if (!c) {
          c = await api.createCase();
          localStorage.setItem(CASE_KEY, c.id);
        }
        setCase(c);
        send({ type: "SYNC", station: c.current_station });
        if (c.current_station !== CLOSED) view(c.current_station);
      } catch {
        setLoadError("Cannot reach the CourtForge v2 server on port 8790.");
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (caseData?.posture) send({ type: "SET_POSTURE", posture: caseData.posture });
  }, [caseData?.posture, send]);

  useEffect(() => setOverview(false), [viewing]);

  const startOver = async () => {
    const c = await api.createCase();
    localStorage.setItem(CASE_KEY, c.id);
    setCase(c);
    send({ type: "SYNC", station: c.current_station });
    view("S01");
  };

  const canMove = (evt?: string) =>
    snap.can(evt ? { type: "BRANCH", event: evt } : { type: "NEXT" });

  return (
    <div className="app">
      <div className="stage">
        <Courthouse overview={overview} />
        <div className="float-tools">
          <button type="button" className="tool" onClick={() => setOverview(true)}>🏛️ Whole courthouse</button>
          <button type="button" className="tool" onClick={() => void startOver()}>↺ New case</button>
        </div>
        {loadError ? <div className="load-error">{loadError}</div> : null}
        <nav className="rail" aria-label="Case path">
          {MAP.stations.map((s) => {
            const st = statusOf(caseData, s.id);
            return (
              <button
                key={s.id}
                type="button"
                className={"dot" + (viewing === s.id ? " dot-sel" : "")}
                style={{ background: STATUS_COLOR[st] }}
                title={`${s.n}. ${s.stage}`}
                onClick={() => view(s.id)}
              >
                {s.n}
              </button>
            );
          })}
        </nav>
      </div>
      <StationPanel
        canMove={canMove}
        onGate={(passed) => send({ type: "GATE", passed })}
        onSynced={(station) => send({ type: "SYNC", station })}
      />
    </div>
  );
}
