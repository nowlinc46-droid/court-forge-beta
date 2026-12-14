import { useMachine } from "@xstate/react";
import { useEffect, useState } from "react";
import { api, type AuthMeData } from "./api";
import { caseMachine } from "./machine/caseMachine";
import { CLOSED, COURTHOUSE_ROOMS, stationsInRoom } from "./map";
import { AuthGateModal } from "./components/AuthGateModal";
import { BetaDisclaimerGate } from "./components/BetaDisclaimerGate";
import { BinderValueModal } from "./components/BinderValueModal";
import { CasePipelineBar } from "./stations/CasePipelineBar";
import { EFileWorkbench } from "./stations/EFileWorkbench";
import { MyClerkKiosk } from "./stations/MyClerkKiosk";
import { Room2Orientation } from "./stations/Room2Orientation";
import { S04Vault } from "./stations/S04/S04Vault";
import { StationPanel } from "./stations/StationPanel";
import { WallCalendarModal } from "./stations/WallCalendarModal";
import { STATUS_COLOR, statusOf, useUi } from "./store";
import { Courthouse } from "./wings/Courthouse";

const CASE_KEY = "cf2.caseId";

export function App() {
  const { caseData, setCase, view, viewing, bumpGate, resetBadges, matrixOverlay, matrixS02, setMatrixOverlay, setDeskTabReq } = useUi();
  const [snap, send] = useMachine(caseMachine);
  const [hallView, setHallView] = useState(true);
  const [panelOpen, setPanelOpen] = useState(false);
  const [focusScreen, setFocusScreen] = useState(false);
  const [orientationOpen, setOrientationOpen] = useState(false);
  const [kioskOpen, setKioskOpen] = useState(false);
  const [confirmReset, setConfirmReset] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [auth, setAuth] = useState<AuthMeData | null>(null);
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [binderModalOpen, setBinderModalOpen] = useState(false);
  const [loadError, setLoadError] = useState("");

  const orientKey = caseData ? `cf2.r2orient.${caseData.id}` : "";
  const orientDone = orientKey ? localStorage.getItem(orientKey) === "1" : false;

  // Orientation is triggered explicitly via onLaunchTrack (Room 1 Wall Plaques) or clicking the Wall Screen,
  // never hijacking direct "Continue to Wall Calendar" or Case Pipeline Bar handoffs.

  // Load or create the case, then mirror server position into the machine.
  useEffect(() => {
    (async () => {
      try {
        const qsCase = new URLSearchParams(window.location.search).get("case");
        const saved = qsCase || localStorage.getItem(CASE_KEY);
        let c = saved ? await api.getCase(saved).catch(() => null) : null;
        if (!c) {
          c = await api.createCase();
        }
        localStorage.setItem(CASE_KEY, c.id);
        if (qsCase) window.history.replaceState({}, "", window.location.pathname);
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
    const params = new URLSearchParams(window.location.search);
    const mtok = params.get("magic_token");
    const initAuth = async () => {
      if (mtok) {
        try {
          const verified = await api.verifyMagicLink({ token: mtok });
          window.history.replaceState({}, "", window.location.pathname);
          if (verified.active_case_id) {
            localStorage.setItem(CASE_KEY, verified.active_case_id);
            const c = await api.getCase(verified.active_case_id).catch(() => null);
            if (c) setCase(c);
          }
        } catch {
          // invalid/expired token
        }
      }
      const me = await api.getAuthMe().catch(() => null);
      if (me) {
        setAuth(me);
        if (me.authenticated && me.active_case_id) {
          localStorage.setItem(CASE_KEY, me.active_case_id);
          const c = await api.getCase(me.active_case_id).catch(() => null);
          if (c) setCase(c);
        }
      }
    };
    void initAuth();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (caseData?.posture) send({ type: "SET_POSTURE", posture: caseData.posture });
  }, [caseData?.posture, send]);

  useEffect(() => setHallView(false), [viewing]);

  const startOver = async () => {
    if (!confirmReset) {
      setConfirmReset(true);
      setTimeout(() => setConfirmReset(false), 5000);
      return;
    }
    setConfirmReset(false);
    const c = await api.createCase();
    localStorage.setItem(CASE_KEY, c.id);
    resetBadges();
    setCase(c);
    send({ type: "SET_POSTURE", posture: "" });
    send({ type: "SYNC", station: c.current_station });
    view("S01");
    setPanelOpen(false);
    bumpGate();
  };

  const canMove = (evt?: string) =>
    snap.can(evt ? { type: "BRANCH", event: evt } : { type: "NEXT" });

  return (
    <div className="app">
      <div className="stage">
        <Courthouse
          overview={hallView}
          panelOpen={panelOpen}
          focusScreen={focusScreen}
          onOpenPanel={() => {
            if (viewing === "S02" && !orientDone) {
              setPanelOpen(false);
              setFocusScreen(true);
              setOrientationOpen(true);
              return;
            }
            setPanelOpen(true);
          }}
          onEnterRoom={() => setHallView(false)}
          onOpenOrientation={() => {
            setPanelOpen(false);
            setKioskOpen(false);
            setFocusScreen(true);
            setTimeout(() => setOrientationOpen(true), 900);
          }}
          onOpenKiosk={() => {
            setPanelOpen(false);
            setKioskOpen(true);
          }}
          onLaunchTrack={() => {
            view("S03");
            setHallView(false);
            if (!orientDone) {
              setPanelOpen(false);
              setFocusScreen(true);
              setTimeout(() => setOrientationOpen(true), 900);
            } else {
              setPanelOpen(true);
            }
          }}
        />
        <div className="float-tools">
          <button type="button" className="tool" onClick={() => setHallView((v) => !v)}>
            {hallView ? "🚪 Enter room" : "🏛️ Step into Hall"}
          </button>
          <button
            type="button"
            className="tool"
            onClick={() => {
              if (viewing === "S02" && !orientDone) {
                setPanelOpen(false);
                setFocusScreen(true);
                setOrientationOpen(true);
                return;
              }
              setPanelOpen((v) => !v);
            }}
          >
            {panelOpen ? "✕ Hide card" : "📋 Open station card"}
          </button>
          <button type="button" className={"tool" + (confirmReset ? " tool-warn" : "")} onClick={() => void startOver()}>
            {confirmReset ? "⚠ Tap again to start new case" : "↺ New case"}
          </button>
          {auth ? (
            <button
              type="button"
              className="tool"
              onClick={async () => {
                if (auth.authenticated) {
                  await api.logout().catch(() => null);
                  const me = await api.getAuthMe().catch(() => null);
                  setAuth(me);
                } else {
                  setAuthModalOpen(true);
                }
              }}
            >
              {auth.authenticated ? `👤 ${auth.user?.email} · Sign out` : "🔑 Sign in"}
            </button>
          ) : null}
          {caseData ? (
            <button
              type="button"
              className={"tool" + (confirmDelete ? " tool-warn" : "")}
              onClick={async () => {
                if (!confirmDelete) {
                  setConfirmDelete(true);
                  window.setTimeout(() => setConfirmDelete(false), 4000);
                  return;
                }
                setConfirmDelete(false);
                await api.deleteCase(caseData.id).catch(() => null);
                localStorage.removeItem(CASE_KEY);
                const fresh = await api.createCase();
                localStorage.setItem(CASE_KEY, fresh.id);
                setCase(fresh);
                view("S01");
                setPanelOpen(false);
                setKioskOpen(false);
              }}
            >
              {confirmDelete ? "⚠ Tap again to wipe case & vault" : "🗑️ Delete data"}
            </button>
          ) : null}
        </div>
        {caseData && (caseData.role || caseData.caption) ? (
          <div className="nameplate" aria-label="Active case nameplate">
            {caseData.caption ? <b>{caseData.caption}</b> : <b>New Texas Case</b>}
            {caseData.role ? <span>· {caseData.role === "plaintiff" ? "Plaintiff" : "Defendant"}</span> : null}
            {caseData.court_tier ? (
              <span>· {caseData.court_tier === "jp" ? "Justice Court" : caseData.court_tier === "county" ? "County Court" : "District Court"}</span>
            ) : null}
            {caseData.posture ? <span>· {caseData.posture.replace("_", " ")}</span> : null}
          </div>
        ) : null}
        {/* Bottom 4-Room Iconic Courthouse Homes Dock */}
        <nav className="room-dock" aria-label="Courthouse Rooms">
          {COURTHOUSE_ROOMS.map((room, idx) => {
            const list = stationsInRoom(room.id);
            const active = list.some((s) => s.id === viewing) || (room.id === "R1" && viewing === "S01");
            const statuses = list.map((s) => statusOf(caseData, s.id));
            const st = statuses.includes("current")
              ? "current"
              : statuses.every((x) => x === "done")
                ? "done"
                : statuses.includes("review") || statuses.includes("done")
                  ? "review"
                  : "locked";
            const target = list.find((s) => statusOf(caseData, s.id) === "current") ?? list[0];
            return (
              <button
                key={room.id}
                type="button"
                className={"room-tab" + (active ? " room-tab-on" : "")}
                onClick={() => {
                  if (!target) return;
                  view(target.id);
                  setHallView(false);
                  setPanelOpen(false);
                }}
              >
                <span className="room-dot" style={{ background: STATUS_COLOR[st] }} />
                <span className="room-num">{idx + 1}</span>
                <span className="room-name">{room.name}</span>
              </button>
            );
          })}
        </nav>

        <CasePipelineBar
          onSelectStage={(st) => {
            setHallView(false);
            if (st.target === "kiosk") {
              setPanelOpen(false);
              view("S01");
              setKioskOpen(true);
              return;
            }
            setKioskOpen(false);
            view(st.target);
            if (st.target === "S02" && !orientDone) {
              setPanelOpen(false);
              setFocusScreen(true);
              setOrientationOpen(true);
            } else {
              setPanelOpen(true);
            }
          }}
        />
        {loadError ? <div className="load-error">{loadError}</div> : null}
      </div>
      {panelOpen && !orientationOpen && matrixOverlay === "closed" && viewing !== "S01" && viewing !== "S05" && viewing !== "S06" ? (
        viewing === "S02" || viewing === "S08" ? (
          (
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Desk Computer Workstation"
            style={{
              position: "fixed",
              inset: 0,
              zIndex: 75,
              background: "rgba(10, 14, 22, 0.82)",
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
                background: "#141a24",
                border: "2px solid #d4a843",
                borderRadius: 14,
                boxShadow: "0 24px 70px rgba(0,0,0,0.72)",
                overflowY: "auto",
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
                  position: "sticky",
                  top: 0,
                  zIndex: 5,
                }}
              >
                <span style={{ fontSize: 12, letterSpacing: 1.2, color: "#e8c46b", fontWeight: 700 }}>
                  🖥️ DESK COMPUTER · eFILE WORKBENCH
                </span>
                <button type="button" className="chip chip-mini" onClick={() => setPanelOpen(false)}>
                  ✕ Back to Room
                </button>
              </div>
              <div style={{ padding: "16px 20px" }}>
                <EFileWorkbench
                  initialTab={viewing === "S08" ? "submit" : "preflight"}
                  onOpenKiosk={() => {
                    setPanelOpen(false);
                    setHallView(false);
                    view("S01");
                    setKioskOpen(true);
                  }}
                  onNextStep={() => {
                    view("S09");
                    setHallView(false);
                    setPanelOpen(true);
                  }}
                />
              </div>
            </div>
          </div>
          )
        ) : viewing === "S03" ? (
          <WallCalendarModal
            onClose={() => setPanelOpen(false)}
            onNextStep={() => {
              view("S04");
              setPanelOpen(true);
            }}
          />
        ) : viewing === "S04" ? (
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Case Evidence Binder"
            style={{
              position: "fixed",
              inset: 0,
              zIndex: 76,
              background: "rgba(10, 14, 22, 0.84)",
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
                background: "#141a24",
                border: "2px solid #d4a843",
                borderRadius: 14,
                boxShadow: "0 24px 70px rgba(0,0,0,0.75)",
                overflowY: "auto",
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
                  position: "sticky",
                  top: 0,
                  zIndex: 5,
                }}
              >
                <span style={{ fontSize: 12, letterSpacing: 1.2, color: "#e8c46b", fontWeight: 700 }}>
                  📂 CASE EVIDENCE BINDER · 500 MB VAULT
                </span>
                <button type="button" className="chip chip-mini" onClick={() => setPanelOpen(false)}>
                  ✕ Back to Room
                </button>
              </div>
              <div style={{ padding: "16px 20px", display: "flex", flexDirection: "column", gap: 14 }}>
                <S04Vault locked={false} />
                <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                  {caseData ? (
                    <button
                      type="button"
                      className="chip chip-mini chip-on"
                      onClick={() => setBinderModalOpen(true)}
                    >
                      📘 Compile Interactive Case Binder (.pdf)
                    </button>
                  ) : <span />}
                  <button
                    type="button"
                    className="tap tap-go"
                    onClick={() => {
                      view("S02");
                      setPanelOpen(true);
                    }}
                  >
                    Continue to eFile Workbench →
                  </button>
                </div>
              </div>
            </div>
          </div>
        ) : (
          <StationPanel
            canMove={canMove}
            onClose={() => setPanelOpen(false)}
            onGate={(passed) => send({ type: "GATE", passed })}
            onSynced={(station) => send({ type: "SYNC", station })}
          />
        )
      ) : null}
      {orientationOpen ? (
        <Room2Orientation
          mode="slideshow"
          alreadyDone={orientDone}
          onDismiss={() => {
            setOrientationOpen(false);
            setFocusScreen(false);
          }}
          onComplete={() => {
            if (orientKey) localStorage.setItem(orientKey, "1");
            if (caseData && !caseData.edu_heard.includes("S02")) {
              void api.hear(caseData.id, "S02").then(setCase).catch(() => null);
            }
            setOrientationOpen(false);
            setFocusScreen(false);
            view("S03");
            setHallView(false);
            // Follow the 7-stage track: Orientation opens the Wall Calendar (2 · Clocks) next
            setTimeout(() => setPanelOpen(true), 450);
          }}
        />
      ) : matrixOverlay !== "closed" ? (
        <Room2Orientation
          mode="matrix"
          matrixStatus={matrixOverlay === "loading" ? "loading" : "ready"}
          matrixData={matrixS02}
          onDismiss={() => setMatrixOverlay("closed")}
          onComplete={() => setMatrixOverlay("closed")}
          onJumpDeskTab={(tab) => {
            setMatrixOverlay("closed");
            setDeskTabReq(tab);
            view("S02");
            setPanelOpen(true);
          }}
          onJumpStation={(sid) => {
            setMatrixOverlay("closed");
            view(sid);
            setPanelOpen(true);
          }}
        />
      ) : null}
      {kioskOpen ? (
        <MyClerkKiosk
          onClose={() => setKioskOpen(false)}
          onNextStep={() => {
            setKioskOpen(false);
            setHallView(false);
            view("S03");
            setPanelOpen(true);
          }}
          onJumpStation={(sid) => {
            setKioskOpen(false);
            view(sid);
            setHallView(false);
            if (sid === "S02" && !orientDone) {
              setFocusScreen(true);
              setOrientationOpen(true);
            } else {
              setPanelOpen(true);
            }
          }}
        />
      ) : null}
      {binderModalOpen && caseData ? (
        <BinderValueModal caseId={caseData.id} onClose={() => setBinderModalOpen(false)} />
      ) : null}
      {auth && (authModalOpen || (auth.auth_required && !auth.authenticated)) ? (
        <AuthGateModal
          auth={auth}
          forced={auth.auth_required && !auth.authenticated}
          onClose={() => setAuthModalOpen(false)}
          onAuthenticated={async (activeCaseId) => {
            setAuthModalOpen(false);
            const me = await api.getAuthMe().catch(() => null);
            if (me) setAuth(me);
            if (activeCaseId) {
              localStorage.setItem(CASE_KEY, activeCaseId);
              const c = await api.getCase(activeCaseId).catch(() => null);
              if (c) setCase(c);
            }
          }}
        />
      ) : null}
      <BetaDisclaimerGate />
    </div>
  );
}
