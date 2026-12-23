import { useMachine } from "@xstate/react";
import { useEffect, useState } from "react";
import { api, type AuthMeData } from "./api";
import { caseMachine } from "./machine/caseMachine";
import { canSpeak, speak } from "./edu/speak";
import { setReviewHighlighterVisible } from "./edu/reviewHighlighter";
import { CLOSED, COURTHOUSE_ROOMS, stationsInRoom } from "./map";
import { AuthGateModal } from "./components/AuthGateModal";
import { BetaDisclaimerGate } from "./components/BetaDisclaimerGate";
import { BinderValueModal } from "./components/BinderValueModal";
import { CourthouseGuideDrawer } from "./components/CourthouseGuideDrawer";
import { EFileWorkbench } from "./stations/EFileWorkbench";
import { MunicipalTicketWorkbench } from "./stations/MunicipalTicketWorkbench";
import { MyClerkKiosk } from "./stations/MyClerkKiosk";
import { Room2Orientation, type EduScreenTab } from "./stations/Room2Orientation";
import { S04Vault } from "./stations/S04/S04Vault";
import { StationPanel } from "./stations/StationPanel";
import { WallCalendarModal } from "./stations/WallCalendarModal";
import { statusOf, useUi } from "./store";
import { Courthouse } from "./wings/Courthouse";

const CASE_KEY = "cf2.caseId";

export function App() {
  const { caseData, setCase, view, viewing, bumpGate, resetBadges, matrixOverlay, matrixS02, setMatrixOverlay, setDeskTabReq } = useUi();
  const [snap, send] = useMachine(caseMachine);
  const [hallView, setHallView] = useState(true);
  const [panelOpen, setPanelOpen] = useState(false);
  const [focusScreen, setFocusScreen] = useState(false);
  const [orientationOpen, setOrientationOpen] = useState(false);
  const [eduScreenTab, setEduScreenTab] = useState<EduScreenTab>("briefing");
  const [eduScreenStationId, setEduScreenStationId] = useState<string | undefined>(undefined);
  const [kioskOpen, setKioskOpen] = useState(false);
  const [guideOpen, setGuideOpen] = useState(false);
  const [trafficWindowOpen, setTrafficWindowOpen] = useState(false);
  const [lockedWing, setLockedWing] = useState<"family" | "criminal" | "eviction" | "probate" | null>(null);
  const [confirmReset, setConfirmReset] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [confirmDeleteAccount, setConfirmDeleteAccount] = useState(false);
  const [auth, setAuth] = useState<AuthMeData | null>(null);
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [demoMode, setDemoMode] = useState(false);
  const [demoTourSignal, setDemoTourSignal] = useState(0);
  const [intendedTrack, setIntendedTrack] = useState<"civil" | "municipal" | "family" | "eviction" | null>(() => {
    try {
      const qsTrack = new URLSearchParams(window.location.search).get("track")?.trim().toLowerCase();
      if (qsTrack === "municipal" || qsTrack === "civil" || qsTrack === "family" || qsTrack === "eviction") {
        sessionStorage.setItem("cf2.intendedTrack", qsTrack);
        return qsTrack;
      }
      const stored = sessionStorage.getItem("cf2.intendedTrack");
      return stored === "municipal" || stored === "civil" || stored === "family" || stored === "eviction" ? stored : null;
    } catch {
      return null;
    }
  });
  const [jurisdictions, setJurisdictions] = useState<{ code: string; short_label: string }[]>([]);
  const [binderModalOpen, setBinderModalOpen] = useState(false);
  const [settingsMenuOpen, setSettingsMenuOpen] = useState(false);
  const [showStudyBar, setShowStudyBar] = useState(false);
  const [loadError, setLoadError] = useState("");

  const orientKey = caseData ? `cf2.r2orient.${caseData.id}` : "";
  const orientDone = orientKey ? localStorage.getItem(orientKey) === "1" : false;

  // Orientation is triggered explicitly via onLaunchTrack (Room 1 Wall Plaques) or clicking the Wall Screen,
  // never hijacking direct "Continue to Wall Calendar" or Case Pipeline Bar handoffs.

  // Unified Auth-First + Case Loader (no unauthenticated guest cases created when CF2_AUTH_REQUIRED=on)
  useEffect(() => {
    (async () => {
      try {
        const params = new URLSearchParams(window.location.search);
        const mtok = params.get("magic_token");
        const qsCase = params.get("case");
        const qsTrack = params.get("track")?.trim().toLowerCase();
        const qsMode = params.get("mode")?.trim().toLowerCase();
        const qsAuth = params.get("auth")?.trim().toLowerCase();
        if (qsTrack === "municipal" || qsTrack === "civil" || qsTrack === "family" || qsTrack === "eviction") {
          try {
            sessionStorage.setItem("cf2.intendedTrack", qsTrack);
          } catch {
            // ignore
          }
          setIntendedTrack(qsTrack);
        }

        if (mtok) {
          try {
            const verified = await api.verifyMagicLink({ token: mtok });
            window.history.replaceState({}, "", window.location.pathname);
            if (verified.active_case_id) {
              localStorage.setItem(CASE_KEY, verified.active_case_id);
            }
          } catch {
            // invalid/expired token
          }
        }

        let me = await api.getAuthMe().catch(() => null);
        if (me) setAuth(me);
        const jurs = await api.getJurisdictions().catch(() => null);
        if (jurs?.enabled) setJurisdictions(jurs.enabled);

        // Start Free Guest Flow: when CF2_AUTH_REQUIRED=on and visitor is not signed in yet,
        // automatically start an isolated working guest session in their chosen track (gated only at download).
        if (me?.auth_required && !me.authenticated && !me.guest && qsMode !== "demo") {
          const guestTrack: "civil" | "family" | "municipal" | "eviction" =
            qsTrack === "family" || qsTrack === "municipal" || qsTrack === "eviction" ? qsTrack : "civil";
          const gs = await api.startGuestSession(guestTrack).catch(() => null);
          if (gs?.active_case_id) {
            localStorage.setItem(CASE_KEY, gs.active_case_id);
            const refreshed = await api.getAuthMe().catch(() => null);
            if (refreshed) {
              me = refreshed;
              setAuth(refreshed);
            }
          }
        }

        if (qsAuth && !me?.authenticated && (qsAuth === "login" || qsAuth === "signin" || qsAuth === "register" || qsAuth === "magic")) {
          setAuthModalOpen(true);
        }

        if (qsMode === "demo") {
          window.history.replaceState({}, "", window.location.pathname);
          const initialDemoTrack: "civil" | "family" | "municipal" | "eviction" =
            qsTrack === "family" || qsTrack === "municipal" || qsTrack === "eviction" ? qsTrack : "civil";
          const demoCase = await api.getDemoCase(initialDemoTrack).catch(() => null);
          if (demoCase) {
            setDemoMode(true);
            setCase(demoCase);
            send({ type: "SYNC", station: demoCase.current_station });
            view("S01");
            if (initialDemoTrack === "family" || initialDemoTrack === "eviction") {
              setHallView(false);
              setKioskOpen(true);
            } else {
              setHallView(true);
            }
            return;
          }
        }

        const saved = ((me?.authenticated || me?.guest) && me.active_case_id) || qsCase || localStorage.getItem(CASE_KEY);
        let c = saved ? await api.getCase(saved).catch(() => null) : null;
        if (!c) {
          c = await api.createCase();
        }
        const activeIntent =
          qsTrack === "municipal" || qsTrack === "civil" || qsTrack === "family" || qsTrack === "eviction"
            ? qsTrack
            : (() => {
                try {
                  const s = sessionStorage.getItem("cf2.intendedTrack");
                  return s === "municipal" || s === "civil" || s === "family" || s === "eviction" ? s : null;
                } catch {
                  return null;
                }
              })();
        if (activeIntent) {
          const trackKey = `cf2.caseId.${activeIntent}`;
          const savedTrackId = localStorage.getItem(trackKey);
          const isolated = await api.openTrackCase(activeIntent, savedTrackId).catch(() => null);
          if (isolated) {
            c = isolated;
            localStorage.setItem(trackKey, isolated.id);
          }
          try {
            sessionStorage.removeItem("cf2.intendedTrack");
          } catch {
            // ignore
          }
          setIntendedTrack(null);
          if (activeIntent === "family" || activeIntent === "eviction" || activeIntent === "civil") {
            setHallView(false);
            setTrafficWindowOpen(false);
            setKioskOpen(true);
            setGuideOpen(false);
          } else if (activeIntent === "municipal") {
            setHallView(true);
            setKioskOpen(false);
            setTrafficWindowOpen(true);
            setGuideOpen(false);
          } else {
            setGuideOpen(true);
          }
        }
        localStorage.setItem(CASE_KEY, c.id);
        if (qsCase || qsTrack) window.history.replaceState({}, "", window.location.pathname);
        setCase(c);
        send({ type: "SYNC", station: c.current_station });
        if (activeIntent && activeIntent !== "municipal") {
          view("S01");
        } else if (c.current_station !== CLOSED) {
          view(c.current_station);
        }
      } catch {
        setLoadError("Cannot reach the CourtForge v2 server on port 8790.");
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const onAuthDownload = () => setAuthModalOpen(true);
    window.addEventListener("cf2:auth-required-download", onAuthDownload);
    const onDocClick = (e: MouseEvent) => {
      if (!auth?.auth_required || auth.authenticated) return;
      const target = e.target as HTMLElement | null;
      const link = target?.closest?.("a[href]") as HTMLAnchorElement | null;
      if (!link) return;
      const href = (link.getAttribute("href") || "").toLowerCase();
      const isCaseDownload =
        href.includes("/api/v2/cases/") &&
        (link.hasAttribute("download") ||
          href.includes("/binder.pdf") ||
          href.includes("/packet.zip") ||
          href.includes("/departure-packet.zip") ||
          href.includes("/kit.zip") ||
          href.includes("/brief.zip") ||
          href.endsWith("/ics") ||
          href.includes("/download"));
      if (isCaseDownload) {
        e.preventDefault();
        e.stopPropagation();
        setAuthModalOpen(true);
      }
    };
    document.addEventListener("click", onDocClick, true);
    return () => {
      window.removeEventListener("cf2:auth-required-download", onAuthDownload);
      document.removeEventListener("click", onDocClick, true);
    };
  }, [auth?.auth_required, auth?.authenticated]);

  useEffect(() => {
    if (caseData?.posture) send({ type: "SET_POSTURE", posture: caseData.posture });
  }, [caseData?.posture, send]);

  useEffect(() => {
    document.title = "CourtForge TX · Texas Courthouse";
  }, [caseData]);

  useEffect(() => {
    useUi.getState().setIsDev(Boolean(auth?.is_dev));
  }, [auth?.is_dev]);

  // App always opens in the Grand Marble Hall; explicit room/stage clicks call setHallView(false).

  const startOver = async () => {
    setConfirmReset(false);
    setSettingsMenuOpen(false);
    try {
      const c = await api.createCase();
      localStorage.setItem(CASE_KEY, c.id);
      resetBadges();
      setCase(c);
      send({ type: "SET_POSTURE", posture: "" });
      send({ type: "SYNC", station: c.current_station });
      view("S01");
      setPanelOpen(false);
      setHallView(true);
      bumpGate();
    } catch (e) {
      setLoadError(e instanceof Error ? e.message : "Could not start a new case (beta account limit reached — sign out or delete current case first).");
    }
  };

  const loadDemoTrack = async (
    track: "civil" | "family" | "municipal" | "eviction",
    opts?: { openKiosk?: boolean; openHall?: boolean },
  ) => {
    const c = await api.getDemoCase(track).catch(() => null);
    if (!c) return null;
    setDemoMode(true);
    setTrafficWindowOpen(false);
    setLockedWing(null);
    setPanelOpen(false);
    setCase(c);
    send({ type: "SYNC", station: c.current_station });
    bumpGate();
    view("S01");
    if (track === "municipal") {
      setKioskOpen(false);
      setHallView(true);
    } else if (track === "family") {
      setHallView(Boolean(opts?.openHall));
      setKioskOpen(opts?.openKiosk ?? true);
    } else {
      setKioskOpen(Boolean(opts?.openKiosk));
      setHallView(opts?.openHall ?? true);
    }
    return c;
  };

  const startGuidedDemoTour = async () => {
    if ((caseData?.track || "civil") !== "civil") {
      await loadDemoTrack("civil", { openHall: true, openKiosk: false });
    }
    setDemoTourSignal((n) => n + 1);
  };

  const openIsolatedTrack = async (track: "civil" | "family" | "municipal" | "criminal" | "eviction") => {
    const trackKey = `cf2.caseId.${track}`;
    const savedTrackId = localStorage.getItem(trackKey);
    const c = await api.openTrackCase(track, savedTrackId).catch(() => null);
    if (!c) return null;
    localStorage.setItem(CASE_KEY, c.id);
    localStorage.setItem(trackKey, c.id);
    resetBadges();
    setCase(c);
    send({ type: "SET_POSTURE", posture: c.posture || "" });
    send({ type: "SYNC", station: c.current_station });
    view(c.current_station !== CLOSED ? c.current_station : "S01");
    bumpGate();
    return c;
  };

  const canMove = (evt?: string) =>
    snap.can(evt ? { type: "BRANCH", event: evt } : { type: "NEXT" });

  const isMunicipalTrack = (caseData?.track || "civil") === "municipal";

  // Dedicated isolated Traffic Ticket shell: zero Civil Courthouse, zero Civil 7-stage pipeline, zero Civil Binder UI
  if (isMunicipalTrack && caseData && !(auth && auth.auth_required && !auth.authenticated && !auth.guest && !demoMode)) {
    return (
      <div
        key="municipal-shell"
        className="app ticket-shell"
        style={{
          height: "100vh",
          overflowY: "auto",
          overflowX: "hidden",
          WebkitOverflowScrolling: "touch",
          background: "linear-gradient(180deg, #0b1220 0%, #111b2e 100%)",
          color: "#f4efe4",
          display: "flex",
          flexDirection: "column",
        }}
      >
        <header
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            flexWrap: "wrap",
            gap: 10,
            padding: "10px 18px",
            background: "rgba(15, 23, 42, 0.94)",
            borderBottom: "1px solid rgba(52, 211, 153, 0.4)",
            position: "sticky",
            top: 0,
            zIndex: 40,
          }}
        >
          <span style={{ fontSize: 13, fontWeight: 900, letterSpacing: 0.7, color: "#6ee7b7" }}>
            🚦 COURTFORGE TX · FREE CITY TICKET RESOLUTION
          </span>
          <div style={{ position: "relative" }}>
            <button
              type="button"
              className="tool"
              onClick={() => setSettingsMenuOpen((v) => !v)}
              aria-expanded={settingsMenuOpen}
            >
              {auth?.authenticated ? "👤 Account ▾" : "🔑 Account ▾"}
            </button>
            {settingsMenuOpen ? (
              <div
                style={{
                  position: "absolute",
                  right: 0,
                  top: "calc(100% + 6px)",
                  minWidth: 230,
                  padding: 8,
                  borderRadius: 10,
                  background: "rgba(15, 23, 42, 0.98)",
                  border: "1px solid rgba(242, 193, 78, 0.4)",
                  boxShadow: "0 14px 36px rgba(0, 0, 0, 0.55)",
                  display: "flex",
                  flexDirection: "column",
                  gap: 6,
                  zIndex: 95,
                }}
              >
                {auth?.authenticated && auth.user?.email ? (
                  <div style={{ fontSize: 11.5, color: "#94a3b8", padding: "2px 6px", wordBreak: "break-all" }}>
                    {auth.user.email}
                  </div>
                ) : null}
                {auth ? (
                  <button
                    type="button"
                    className="tool"
                    style={{ width: "100%", textAlign: "left" }}
                    onClick={async () => {
                      setSettingsMenuOpen(false);
                      if (auth.authenticated) {
                        await api.logout().catch(() => null);
                        const me = await api.getAuthMe().catch(() => null);
                        setAuth(me);
                        setAuthModalOpen(true);
                      } else {
                        setAuthModalOpen(true);
                      }
                    }}
                  >
                    {auth.authenticated ? "🚪 Sign out" : "🔑 Sign in"}
                  </button>
                ) : null}
                {!demoMode ? (
                  <button
                    type="button"
                    className="tool"
                    style={{ width: "100%", textAlign: "left" }}
                    onClick={async () => {
                      setSettingsMenuOpen(false);
                      await openIsolatedTrack("civil");
                      setHallView(true);
                      setKioskOpen(false);
                    }}
                  >
                    🏛️ Switch Wing (Courthouse)
                  </button>
                ) : (
                  <button
                    type="button"
                    className="tool"
                    style={{ width: "100%", textAlign: "left" }}
                    onClick={() => {
                      setSettingsMenuOpen(false);
                      void loadDemoTrack("civil", { openHall: true, openKiosk: false });
                    }}
                  >
                    🏛️ 3D Grand Hall (Civil Demo)
                  </button>
                )}
                {!demoMode ? (
                  <button
                    type="button"
                    className={"tool" + (confirmDelete ? " tool-warn" : "")}
                    style={{ width: "100%", textAlign: "left" }}
                    onClick={async () => {
                      if (!confirmDelete) {
                        setConfirmDelete(true);
                        window.setTimeout(() => setConfirmDelete(false), 4000);
                        return;
                      }
                      setConfirmDelete(false);
                      setSettingsMenuOpen(false);
                      if (auth?.authenticated || auth?.guest) {
                        await api.deleteAllAccountData().catch(() => null);
                      } else {
                        await api.deleteCase(caseData.id).catch(() => null);
                      }
                      localStorage.removeItem(CASE_KEY);
                      for (const trk of ["civil", "family", "municipal", "eviction"]) {
                        localStorage.removeItem(`cf2.caseId.${trk}`);
                      }
                      const fresh = auth?.auth_required
                        ? await api.startGuestSession("civil").then((g) => api.getCase(g.active_case_id))
                        : await api.createCase();
                      if (auth?.auth_required) {
                        const refreshedMe = await api.getAuthMe().catch(() => null);
                        if (refreshedMe) setAuth(refreshedMe);
                      }
                      localStorage.setItem(CASE_KEY, fresh.id);
                      resetBadges();
                      setCase(fresh);
                      send({ type: "SET_POSTURE", posture: "" });
                      send({ type: "SYNC", station: fresh.current_station });
                      view("S01");
                      setHallView(true);
                      bumpGate();
                    }}
                  >
                    {confirmDelete ? "⚠ Tap again to wipe data" : "🗑️ Delete My Data"}
                  </button>
                ) : null}
              </div>
            ) : null}
          </div>
        </header>
        <main style={{ width: "min(920px, 95vw)", margin: "18px auto 136px", flex: "0 0 auto" }}>
          {demoMode ? (
            <div
              role="status"
              style={{
                display: "flex",
                flexWrap: "wrap",
                alignItems: "center",
                justifyContent: "space-between",
                gap: 10,
                padding: "10px 14px",
                marginBottom: 14,
                borderRadius: 12,
                background: "rgba(16, 185, 129, 0.14)",
                border: "1px solid rgba(52, 211, 153, 0.55)",
                color: "#ecfdf5",
                fontSize: 12.5,
              }}
            >
              <span>
                🎬 <b>LIVE DEMO (Read-Only)</b> · Sample City Municipal Citation #TX-0001234 (Speeding 48 in 35)
              </span>
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
                <button
                  type="button"
                  className="chip chip-mini"
                  onClick={() => void loadDemoTrack("family", { openKiosk: true, openHall: false })}
                >
                  👨‍👩‍👧 Family Demo
                </button>
                <button
                  type="button"
                  className="chip chip-mini chip-on"
                  onClick={() => setAuthModalOpen(true)}
                >
                  🔑 Sign In Free for Your Own Ticket
                </button>
              </div>
            </div>
          ) : null}
          <MunicipalTicketWorkbench key={caseData.id} />
        </main>
        <CourthouseGuideDrawer
          open={guideOpen}
          demoMode={demoMode}
          onRequestDemoTour={() => void startGuidedDemoTour()}
          onExitDemoToSignIn={() => {
            setDemoMode(false);
            setAuthModalOpen(true);
          }}
          onToggle={(o) => setGuideOpen(o)}
          onJumpStation={() => setGuideOpen(false)}
          compact={false}
        />
        {auth && authModalOpen ? (
          <AuthGateModal
            auth={auth}
            forced={false}
            intendedTrack={intendedTrack}
            onClose={() => setAuthModalOpen(false)}
            onAuthenticated={async (activeCaseId) => {
              setDemoMode(false);
              setAuthModalOpen(false);
              const me = await api.getAuthMe().catch(() => null);
              if (me) setAuth(me);
              if (activeCaseId) {
                localStorage.setItem(CASE_KEY, activeCaseId);
                const c = await api.getCase(activeCaseId).catch(() => null);
                if (c) {
                  setCase(c);
                  send({ type: "SYNC", station: c.current_station });
                }
              }
            }}
          />
        ) : null}
        <BetaDisclaimerGate />
      </div>
    );
  }

  return (
    <div key="courthouse-shell" className="app">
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
          onEnterRoom={() => {
            setHallView(false);
            if (canSpeak()) {
              speak(
                "Entering courthouse chamber. Tap the Law Library Projection Screen for Due Process and Procedural briefings, or select any station.",
              );
            }
          }}
          onOpenOrientation={() => {
            setPanelOpen(false);
            setKioskOpen(false);
            setFocusScreen(true);
            setTimeout(() => setOrientationOpen(true), 900);
          }}
          onOpenKiosk={async () => {
            setPanelOpen(false);
            if (demoMode && hallView && (caseData?.track || "civil") !== "civil") {
              await loadDemoTrack("civil", { openKiosk: true, openHall: false });
            } else if (!demoMode && hallView && (caseData?.track || "civil") !== "civil") {
              await openIsolatedTrack("civil");
              setKioskOpen(true);
            } else {
              setKioskOpen(true);
            }
            if (canSpeak()) {
              speak(
                "Welcome to Texas Civil Intake. Choose Plaintiff or Defendant, then tell your story or drop papers. Nothing saves until you tap Accept.",
              );
            }
          }}
          onOpenGuide={() => setGuideOpen(true)}
          onOpenTrafficWindow={async () => {
            setPanelOpen(false);
            setKioskOpen(false);
            setLockedWing(null);
            if (demoMode) {
              await loadDemoTrack("municipal");
            } else {
              const isolated = await openIsolatedTrack("municipal");
              if (!isolated) {
                setTrafficWindowOpen(true);
              }
            }
            api.trackEvent("ticket_window_open", "hall_booth", ((caseData as { jurisdiction?: string } | null)?.jurisdiction || "TX"));
          }}
          familyEnabled={(auth?.enabled_tracks ?? ["civil", "municipal", "family", "eviction"]).includes("family")}
          criminalEnabled={(auth?.enabled_tracks ?? ["civil", "municipal", "family", "eviction"]).includes("criminal")}
          evictionEnabled={(auth?.enabled_tracks ?? ["civil", "municipal", "family", "eviction"]).includes("eviction")}
          onOpenLockedWing={async (w) => {
            setPanelOpen(false);
            setKioskOpen(false);
            setTrafficWindowOpen(false);
            const familyEnabled = (auth?.enabled_tracks ?? ["civil", "municipal", "family", "eviction"]).includes("family");
            const criminalEnabled = (auth?.enabled_tracks ?? ["civil", "municipal", "family", "eviction"]).includes("criminal");
            const evictionEnabled = (auth?.enabled_tracks ?? ["civil", "municipal", "family", "eviction"]).includes("eviction");
            if (w === "eviction" && evictionEnabled) {
              setLockedWing(null);
              if (!demoMode) {
                await openIsolatedTrack("eviction");
              } else if (caseData && demoMode) {
                setCase({ ...caseData, track: "eviction", court_tier: "jp" });
              }
              setHallView(false);
              view("S01");
              setKioskOpen(true);
              return;
            }
            if (w === "criminal" && criminalEnabled) {
              setLockedWing(null);
              if (!demoMode) {
                await openIsolatedTrack("criminal");
              } else if (caseData && demoMode) {
                setCase({ ...caseData, track: "criminal", court_tier: "district" });
              }
              setHallView(false);
              view("S01");
              setKioskOpen(true);
              return;
            }
            if (w === "family" && familyEnabled) {
              setLockedWing(null);
              if (!demoMode) {
                await openIsolatedTrack("family");
              } else if (demoMode) {
                await loadDemoTrack("family", { openKiosk: true, openHall: false });
                api.trackEvent("family_wing_open", "hall_wing", ((caseData as { jurisdiction?: string } | null)?.jurisdiction || "TX"));
                return;
              }
              setHallView(false);
              setKioskOpen(true);
              api.trackEvent("family_wing_open", "hall_wing", ((caseData as { jurisdiction?: string } | null)?.jurisdiction || "TX"));
              return;
            }
            setLockedWing(w);
            api.trackEvent("wing_gate_click", w, ((caseData as { jurisdiction?: string } | null)?.jurisdiction || "TX"));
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
        {/* Contextual Top-Left Crumb: completely hidden in the Grand Hall; shows only a quiet ← Grand Hall link inside a room */}
        {!hallView ? (
          <div className="float-tools">
            <button type="button" className="tool" onClick={() => { setPanelOpen(false); setHallView(true); }}>
              ← Grand Hall
            </button>
            {!panelOpen ? (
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
                  setPanelOpen(true);
                }}
              >
                Open Desk
              </button>
            ) : null}
          </div>
        ) : null}

        {/* Quiet Top-Right ⚙️ Account & Case Menu (replaces 5 permanent floating pills) */}
        <div style={{ position: "fixed", top: 12, right: 14, zIndex: 95 }}>
          <button
            type="button"
            aria-label="Account and case settings"
            title="Account & Case Menu"
            className="tool"
            onClick={() => setSettingsMenuOpen((v) => !v)}
            style={{ padding: "6px 10px", fontSize: 13 }}
          >
            ⚙️
          </button>
          {settingsMenuOpen ? (
            <div
              style={{
                position: "absolute",
                top: 38,
                right: 0,
                minWidth: 230,
                padding: 10,
                borderRadius: 12,
                background: "rgba(15, 22, 36, 0.98)",
                border: "1px solid rgba(212, 168, 67, 0.45)",
                boxShadow: "0 18px 45px rgba(0,0,0,0.75)",
                display: "flex",
                flexDirection: "column",
                gap: 7,
              }}
            >
              {auth?.authenticated && auth.user?.email ? (
                <div style={{ fontSize: 11, color: "#94a3b8", padding: "2px 4px", borderBottom: "1px solid rgba(148,163,184,0.18)" }}>
                  Signed in: <b style={{ color: "#e2e8f0" }}>{auth.user.email}</b>
                </div>
              ) : null}
              {!demoMode && caseData && jurisdictions.length > 1 ? (
                <select
                  aria-label="Jurisdiction Cartridge"
                  className="tool"
                  value={(caseData as { jurisdiction?: string }).jurisdiction || "TX"}
                  onChange={async (e) => {
                    const jur = e.target.value;
                    const updated = await api
                      .saveS01(caseData.id, { jurisdiction: jur, court_tier: jur === "BC" ? "supreme" : "jp" })
                      .catch(() => null);
                    if (updated) {
                      setCase(updated);
                      bumpGate();
                    }
                    setSettingsMenuOpen(false);
                  }}
                >
                  {jurisdictions.map((j) => (
                    <option key={j.code} value={j.code}>
                      {j.short_label}
                    </option>
                  ))}
                </select>
              ) : null}
              {!demoMode ? (
                <button
                  type="button"
                  className={"tool" + (confirmReset ? " tool-warn" : "")}
                  style={{ textAlign: "left" }}
                  onClick={() => void startOver()}
                >
                  {confirmReset ? "⚠ Tap again to start new case" : "↺ Start new case"}
                </button>
              ) : null}
              {auth ? (
                <button
                  type="button"
                  className="tool"
                  style={{ textAlign: "left" }}
                  onClick={async () => {
                    setSettingsMenuOpen(false);
                    if (auth.authenticated) {
                      await api.logout().catch(() => null);
                      const me = await api.getAuthMe().catch(() => null);
                      setAuth(me);
                      setAuthModalOpen(true);
                    } else {
                      setAuthModalOpen(true);
                    }
                  }}
                >
                  {auth.authenticated ? "🚪 Sign out" : demoMode ? "🔑 Exit Demo & Sign in" : "🔑 Sign in"}
                </button>
              ) : null}
              {caseData && !demoMode ? (
                <button
                  type="button"
                  className={"tool" + (confirmDelete ? " tool-warn" : "")}
                  style={{ textAlign: "left" }}
                  onClick={async () => {
                    if (!confirmDelete) {
                      setConfirmDelete(true);
                      window.setTimeout(() => setConfirmDelete(false), 6000);
                      return;
                    }
                    setConfirmDelete(false);
                    setSettingsMenuOpen(false);
                    if (auth?.authenticated || auth?.guest) {
                      await api.deleteAllAccountData().catch(() => null);
                    } else {
                      await api.deleteCase(caseData.id).catch(() => null);
                    }
                    localStorage.removeItem(CASE_KEY);
                    for (const trk of ["civil", "family", "municipal", "eviction"]) {
                      localStorage.removeItem(`cf2.caseId.${trk}`);
                    }
                    const fresh = auth?.auth_required
                      ? await api.startGuestSession("civil").then((g) => api.getCase(g.active_case_id))
                      : await api.createCase();
                    if (auth?.auth_required) {
                      const refreshedMe = await api.getAuthMe().catch(() => null);
                      if (refreshedMe) setAuth(refreshedMe);
                    }
                    localStorage.setItem(CASE_KEY, fresh.id);
                    resetBadges();
                    setCase(fresh);
                    send({ type: "SET_POSTURE", posture: "" });
                    send({ type: "SYNC", station: fresh.current_station });
                    view("S01");
                    setPanelOpen(false);
                    setKioskOpen(false);
                    setHallView(true);
                    bumpGate();
                  }}
                >
                  {confirmDelete ? "⚠ Tap again to wipe case & vault" : "🗑️ Delete my data"}
                </button>
              ) : null}
              <button
                type="button"
                className="tool"
                style={{ textAlign: "left" }}
                onClick={() => {
                  const next = !showStudyBar;
                  setShowStudyBar(next);
                  setReviewHighlighterVisible(next);
                  setSettingsMenuOpen(false);
                }}
              >
                {showStudyBar ? "✓ Hide Study & Highlight Bar" : "📌 Show Study & Highlight Bar"}
              </button>
              {auth?.authenticated && !demoMode ? (
                <button
                  type="button"
                  className={"tool" + (confirmDeleteAccount ? " tool-warn" : "")}
                  style={{ textAlign: "left" }}
                  onClick={async () => {
                    if (!confirmDeleteAccount) {
                      setConfirmDeleteAccount(true);
                      window.setTimeout(() => setConfirmDeleteAccount(false), 4500);
                      return;
                    }
                    setConfirmDeleteAccount(false);
                    setSettingsMenuOpen(false);
                    await api.deleteAccount().catch(() => null);
                    localStorage.removeItem(CASE_KEY);
                    const me = await api.getAuthMe().catch(() => null);
                    setAuth(me);
                    useUi.setState({ caseData: null });
                    setPanelOpen(false);
                    setKioskOpen(false);
                    setTrafficWindowOpen(false);
                    setHallView(true);
                    setAuthModalOpen(true);
                  }}
                >
                  {confirmDeleteAccount ? "⚠ Tap again to permanently delete account" : "🧨 Delete account"}
                </button>
              ) : null}
            </div>
          ) : null}
        </div>

        {/* Clean Single-Line Architectural Nameplate (Zero Pill Bubbles) */}
        {!authModalOpen && caseData && (caseData.role || caseData.caption) ? (
          <div className="nameplate" aria-label="Active case nameplate">
            <b>
              {caseData.caption ||
                (((caseData as { jurisdiction?: string }).jurisdiction || "TX") === "BC"
                  ? "New BC Case"
                  : (caseData.track || "civil") === "criminal"
                    ? "Texas Criminal & Record-Clearing"
                    : (caseData.track || "civil") === "eviction"
                      ? "Texas Housing & Evictions (TRCP 510)"
                      : (caseData.track || "civil") === "family"
                        ? "Texas Family & Custody"
                        : "Texas Civil Case")}
            </b>
            {caseData.role || caseData.court_tier ? (
              <span style={{ fontSize: 11.5, color: "#cbd5e1", marginLeft: 6 }}>
                {[
                  caseData.role
                    ? (caseData.track || "civil") === "family"
                      ? caseData.role === "plaintiff"
                        ? "Petitioner"
                        : "Respondent"
                      : caseData.role === "plaintiff"
                        ? "Plaintiff"
                        : "Defendant"
                    : "",
                  ((caseData as { court_name?: string }).court_name || "").toLowerCase().includes("county court at law")
                    ? "County Court at Law"
                    : ((caseData as { court_name?: string }).court_name || "").toLowerCase().includes("justice court")
                      ? "Justice Court"
                      : caseData.court_tier === "jp"
                        ? "Justice Court"
                        : caseData.court_tier === "county"
                          ? "County Court"
                          : caseData.court_tier === "district"
                            ? "District Court"
                            : "",
                ]
                  .filter(Boolean)
                  .join(" · ")}
              </span>
            ) : null}
          </div>
        ) : null}
        {loadError ? <div className="load-error">{loadError}</div> : null}
      </div>
      {panelOpen && !orientationOpen && matrixOverlay === "closed" && viewing !== "S01" && viewing !== "S06" ? (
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
                <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
                  <button
                    type="button"
                    className="chip chip-mini"
                    onClick={() => {
                      view("S04");
                      setPanelOpen(true);
                    }}
                  >
                    ← Evidence Vault
                  </button>
                  <button
                    type="button"
                    className="chip chip-mini"
                    onClick={() => {
                      setPanelOpen(false);
                      setHallView(true);
                    }}
                  >
                    🏛️ Grand Hall
                  </button>
                </div>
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
            onClose={() => {
              setPanelOpen(false);
              setHallView(true);
            }}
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
                <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
                  <button
                    type="button"
                    className="chip chip-mini"
                    onClick={() => {
                      view("S03");
                      setPanelOpen(true);
                    }}
                  >
                    ← Clocks (S03)
                  </button>
                  <button
                    type="button"
                    className="chip chip-mini"
                    onClick={() => {
                      setPanelOpen(false);
                      setHallView(true);
                    }}
                  >
                    🏛️ Grand Hall
                  </button>
                </div>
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
            onOpenEduScreen={(sid) => {
              setPanelOpen(false);
              setEduScreenStationId(sid);
              setEduScreenTab("map");
              setFocusScreen(true);
              setOrientationOpen(true);
            }}
          />
        )
      ) : null}
      {orientationOpen ? (
        <Room2Orientation
          mode="slideshow"
          initialTab={eduScreenTab}
          initialStationId={eduScreenStationId}
          alreadyDone={orientDone}
          onDismiss={() => {
            setOrientationOpen(false);
            setFocusScreen(false);
            setEduScreenTab("briefing");
          }}
          onJumpStation={(sid) => {
            setOrientationOpen(false);
            setFocusScreen(false);
            setEduScreenTab("briefing");
            setHallView(false);
            if (sid === "S01" || sid === "S02") {
              setPanelOpen(false);
              view("S01");
              setKioskOpen(true);
            } else {
              view(sid);
              setPanelOpen(true);
            }
          }}
          onComplete={() => {
            if (orientKey) localStorage.setItem(orientKey, "1");
            if (caseData && !caseData.edu_heard.includes("S02")) {
              void api.hear(caseData.id, "S02").then(setCase).catch(() => null);
            }
            setOrientationOpen(false);
            setFocusScreen(false);
            setEduScreenTab("briefing");
            if (!viewing || viewing === "S01" || viewing === "S02") {
              view("S03");
            }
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
      {demoMode ? (
        <div role="status" className="demo-banner">
          <span>
            🎬 <b>LIVE DEMO (Read-Only)</b> · Free-Roam all 3 live Texas tracks
          </span>
          <div style={{ display: "flex", gap: 6, flexWrap: "wrap", alignItems: "center" }}>
            <button
              type="button"
              className={"chip chip-mini" + ((caseData?.track || "civil") === "civil" ? " chip-on" : "")}
              onClick={() => void loadDemoTrack("civil", { openHall: true, openKiosk: false })}
            >
              ⚖️ Civil
            </button>
            <button
              type="button"
              className={"chip chip-mini" + ((caseData?.track || "civil") === "family" ? " chip-on" : "")}
              onClick={() => void loadDemoTrack("family", { openKiosk: true, openHall: false })}
            >
              👨‍👩‍👧 Family
            </button>
            <button
              type="button"
              className="chip chip-mini"
              onClick={() => void loadDemoTrack("municipal")}
            >
              🚦 Ticket
            </button>
            <button
              type="button"
              className="chip chip-mini"
              onClick={() => void startGuidedDemoTour()}
            >
              ▶ 6-Beat Tour
            </button>
            <button
              type="button"
              className="chip chip-mini chip-on"
              onClick={() => setAuthModalOpen(true)}
            >
              🔑 Sign In Free
            </button>
          </div>
        </div>
      ) : null}
      {auth && authModalOpen ? (
        <AuthGateModal
          auth={auth}
          forced={false}
          intendedTrack={intendedTrack}
          onClose={() => setAuthModalOpen(false)}
          onAuthenticated={async (activeCaseId) => {
            setDemoMode(false);
            setAuthModalOpen(false);
            const me = await api.getAuthMe().catch(() => null);
            if (me) setAuth(me);
            if (activeCaseId) {
              localStorage.setItem(CASE_KEY, activeCaseId);
              let c = await api.getCase(activeCaseId).catch(() => null);
              if (intendedTrack) {
                const isolated = await openIsolatedTrack(intendedTrack);
                if (isolated) c = isolated;
                try {
                  sessionStorage.removeItem("cf2.intendedTrack");
                } catch {
                  // ignore
                }
                setIntendedTrack(null);
                if (intendedTrack === "family" || intendedTrack === "eviction" || intendedTrack === "civil") {
                  setHallView(false);
                  setTrafficWindowOpen(false);
                  setKioskOpen(true);
                  setGuideOpen(false);
                } else if (intendedTrack === "municipal") {
                  setHallView(true);
                  setKioskOpen(false);
                  setTrafficWindowOpen(true);
                  setGuideOpen(false);
                } else {
                  setGuideOpen(true);
                }
              }
              if (c) {
                setCase(c);
                send({ type: "SYNC", station: c.current_station });
                if (intendedTrack && intendedTrack !== "municipal") {
                  view("S01");
                } else if (c.current_station !== CLOSED) {
                  view(c.current_station);
                }
              }
            }
          }}
        />
      ) : null}
      {trafficWindowOpen && caseData ? (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Walk-Up Free City Ticket Window"
          style={{
            position: "fixed",
            inset: 0,
            zIndex: 88,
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
              border: "2px solid #34d399",
              borderRadius: 14,
              boxShadow: "0 24px 70px rgba(0,0,0,0.78)",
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
                background: "linear-gradient(90deg, #14362a, #1f3350)",
                borderBottom: "1px solid rgba(52,211,153,0.45)",
                position: "sticky",
                top: 0,
                zIndex: 5,
              }}
            >
              <span style={{ fontSize: 12, letterSpacing: 1.1, color: "#6ee7b7", fontWeight: 800 }}>
                🚦 MAIN HALL WALK-UP WINDOW · FREE CITY TICKET RESOLUTION
              </span>
              <button type="button" className="chip chip-mini" onClick={() => setTrafficWindowOpen(false)}>
                ✕ Step Back to Hall
              </button>
            </div>
            <div style={{ padding: "16px 20px" }}>
              <MunicipalTicketWorkbench key={caseData.id} />
            </div>
          </div>
        </div>
      ) : null}
      {lockedWing ? (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Upcoming Courthouse Wing Preview"
          style={{
            position: "fixed",
            inset: 0,
            zIndex: 89,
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
              width: "min(540px, 94vw)",
              background: "#141a24",
              border: "2px solid #d4a843",
              borderRadius: 14,
              boxShadow: "0 24px 70px rgba(0,0,0,0.8)",
              color: "#f4efe4",
              overflow: "hidden",
            }}
          >
            <div
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                padding: "11px 16px",
                background: "linear-gradient(90deg, #2c2117, #1f3350)",
                borderBottom: "1px solid rgba(212,168,67,0.45)",
              }}
            >
              <span style={{ fontSize: 12.5, fontWeight: 800, color: "#f2c14e", letterSpacing: 0.9 }}>
                {lockedWing === "family"
                  ? "🔒 FAMILY & CUSTODY WING · OPENING NEXT"
                  : lockedWing === "criminal"
                    ? "🔒 CRIMINAL & CODE ENFORCEMENT WING · COMING SOON"
                    : "🔒 PROBATE & ESTATES WING · COMING SOON"}
              </span>
              <button type="button" className="chip chip-mini" onClick={() => setLockedWing(null)}>
                ✕ Close
              </button>
            </div>
            <div style={{ padding: "18px 20px", display: "flex", flexDirection: "column", gap: 12, fontSize: 13 }}>
              <p style={{ margin: 0, color: "#e2e8f0", lineHeight: 1.55 }}>
                {lockedWing === "family"
                  ? "Built on the same verified CourtForge spine: Texas Divorce & SAPCR Custody petitions, automatic TRCP 21c minor-initials redaction, 60-day waiting clocks, County Standing Orders, and a zero-typing § 154.125 Child Support Estimator."
                  : lockedWing === "criminal"
                    ? "Dedicated guidance for Class B/A misdemeanors and city code enforcement compliance (dated Before/After yard clean-up cure sheets, re-inspection requests, and abatement schedules)."
                    : "Guided clerical preparation for Small Estate Affidavits, Muniment of Title, and Texas probate checklists — keeping every statutory notice and heirship document organized."}
              </p>
              <div style={{ fontSize: 11.5, color: "#fde68a", background: "rgba(242,193,78,0.12)", padding: "8px 10px", borderRadius: 8, border: "1px solid rgba(242,193,78,0.35)" }}>
                This wing is coming next while <b>Texas Civil</b>, <b>Texas Family &amp; Custody</b>, and the <b>Main Hall Free City Ticket Window</b> are live in beta.
              </div>
              <div style={{ display: "flex", flexWrap: "wrap", gap: 8, marginTop: 4 }}>
                <button
                  type="button"
                  className="tap tap-go"
                  onClick={() => {
                    setLockedWing(null);
                    setTrafficWindowOpen(true);
                  }}
                >
                  🚦 Visit Free City Ticket Window →
                </button>
                <button
                  type="button"
                  className="chip chip-mini chip-on"
                  onClick={() => {
                    setLockedWing(null);
                    setHallView(false);
                    view("S01");
                    setKioskOpen(true);
                  }}
                >
                  ⚖️ Enter Live Civil Wing
                </button>
              </div>
            </div>
          </div>
        </div>
      ) : null}

      {!authModalOpen && caseData ? (
        <CourthouseGuideDrawer
          open={guideOpen}
          inHall={hallView}
          demoMode={demoMode}
          demoTourSignal={demoTourSignal}
          onRequestDemoTour={() => void startGuidedDemoTour()}
          onExitDemoToSignIn={() => {
            setDemoMode(false);
            setPanelOpen(false);
            setKioskOpen(false);
            setHallView(true);
            setAuthModalOpen(true);
          }}
          compact={trafficWindowOpen || panelOpen || kioskOpen || Boolean(lockedWing)}
          onToggle={setGuideOpen}
          onOpenBinder={() => setBinderModalOpen(true)}
          onSelectRoom={(roomId) => {
            const room = COURTHOUSE_ROOMS.find((r) => r.id === roomId);
            if (!room) return;
            const list = stationsInRoom(room.id);
            const target = list.find((s) => statusOf(caseData, s.id) === "current") ?? list[0];
            if (!target) return;
            view(target.id);
            setHallView(false);
            setPanelOpen(false);
          }}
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
          onNavigateAction={async (act) => {
            if (act.kind === "hall") {
              setPanelOpen(false);
              setKioskOpen(false);
              setHallView(true);
              return;
            }
            if (act.kind === "binder") {
              setBinderModalOpen(true);
              return;
            }
            if (act.kind === "eviction") {
              if (demoMode) {
                await loadDemoTrack("eviction", { openKiosk: true, openHall: false });
                return;
              }
              await openIsolatedTrack("eviction");
              setHallView(false);
              setPanelOpen(false);
              setTrafficWindowOpen(false);
              view("S01");
              setKioskOpen(true);
              return;
            }
            if (act.kind === "family") {
              if (demoMode) {
                await loadDemoTrack("family", { openKiosk: true, openHall: false });
                return;
              }
              await openIsolatedTrack("family");
              setHallView(false);
              setPanelOpen(false);
              setTrafficWindowOpen(false);
              view("S01");
              setKioskOpen(true);
              return;
            }
            if (act.kind === "ticket") {
              if (demoMode) {
                await loadDemoTrack("municipal");
                return;
              }
              const isolated = await openIsolatedTrack("municipal");
              if (!isolated) {
                setTrafficWindowOpen(true);
              }
              return;
            }
            if (act.kind === "kiosk" || act.station_id === "S01" || act.station_id === "S02") {
              if (act.kind === "kiosk" && (caseData.track || "civil") !== "civil") {
                if (demoMode) {
                  await loadDemoTrack("civil", { openKiosk: true, openHall: false });
                  return;
                }
                await openIsolatedTrack("civil");
              }
              setHallView(false);
              setPanelOpen(false);
              view("S01");
              setKioskOpen(true);
              return;
            }
            setHallView(false);
            setKioskOpen(false);
            view(act.station_id);
            setPanelOpen(true);
          }}
          onJumpStation={(sid) => {
            setHallView(false);
            if (sid === "S01" || sid === "S02") {
              setPanelOpen(false);
              view("S01");
              setKioskOpen(true);
            } else {
              setKioskOpen(false);
              view(sid);
              setPanelOpen(true);
            }
          }}
        />
      ) : null}
      <BetaDisclaimerGate />
    </div>
  );
}
