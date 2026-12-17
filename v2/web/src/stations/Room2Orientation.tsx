import { useEffect, useMemo, useRef, useState } from "react";
import { api, type ExhibitCard, type S02Data } from "../api";
import {
  buildRehearsalScenarios,
  STATION_TRAPS,
  TEXAS_EDU_VIDEOS,
  TEXAS_RULE_GLOSSARY,
} from "../edu/lawLibraryTheater";
import { canSpeak, speak, stopSpeaking } from "../edu/speak";
import { MAP, stationById } from "../map";
import { useUi } from "../store";

export type EduScreenTab = "briefing" | "map" | "rehearsal" | "videos";

const SLIDE_SAFETY_MS = 32000;

const fmtMoney = (n: number) =>
  n.toLocaleString("en-US", { style: "currency", currency: "USD", minimumFractionDigits: 2, maximumFractionDigits: 2 });

/**
 * Room 2 Dual-Mode 16:9 Interactive Projection Screen:
 * - Act 1 (mode="slideshow"): Auto-playing 4-slide visual diagram slideshow (By-the-Book Flow, Raw Story Input,
 *   What's Provided ✓, What's NOT Provided ✕) -> auto-opens the Desk Computer with zero block between.
 * - Act 2 (mode="matrix"): Displays live backend mapping progress while the LLM extracts the raw story,
 *   then renders the full widescreen Core Matrix Output (Parties · Typed Facts · Ledger · Clocks · Binder Slots).
 */
export function Room2Orientation(props: {
  mode: "slideshow" | "matrix";
  variant?: "civil" | "due_process";
  initialTab?: EduScreenTab;
  initialStationId?: string;
  matrixStatus?: "loading" | "ready";
  matrixData?: S02Data | null;
  onComplete: () => void;
  onDismiss?: () => void;
  onJumpDeskTab?: (tab: "story" | "preflight" | "support") => void;
  onJumpStation?: (sid: string) => void;
  alreadyDone?: boolean;
}) {
  const { caseData } = useUi();
  const isDueProcess = props.variant === "due_process" || (!props.variant && caseData?.track === "municipal");
  const isFamily = !isDueProcess && caseData?.track === "family";
  const isCriminal = !isDueProcess && caseData?.track === "criminal";
  const isEviction = !isDueProcess && caseData?.track === "eviction";
  const [eduTab, setEduTab] = useState<EduScreenTab>(props.initialTab ?? "briefing");
  const [mapStationId, setMapStationId] = useState<string>(props.initialStationId || caseData?.current_station || "S01");
  const [activeRuleKey, setActiveRuleKey] = useState<string | null>(null);
  const [vaultExhibits, setVaultExhibits] = useState<ExhibitCard[]>([]);
  const [rehearsalIdx, setRehearsalIdx] = useState(0);
  const [rehearsalPick, setRehearsalPick] = useState<number | null>(null);
  const [activeVideoId, setActiveVideoId] = useState<string | null>(null);
  const [slide, setSlide] = useState(0);
  const [paused, setPaused] = useState(Boolean(props.initialTab && props.initialTab !== "briefing"));
  const [speaking, setSpeaking] = useState(false);
  const [pulseStep, setPulseStep] = useState(0);
  const [rolledIn, setRolledIn] = useState(false);
  const doneRef = useRef(false);

  useEffect(() => {
    if (props.initialTab) {
      setEduTab(props.initialTab);
      if (props.initialTab !== "briefing") setPaused(true);
    }
    if (props.initialStationId) {
      setMapStationId(props.initialStationId);
    }
  }, [props.initialTab, props.initialStationId]);

  useEffect(() => {
    if (props.mode !== "slideshow" || !caseData?.id) return;
    api.getS04(caseData.id).then((d) => setVaultExhibits(d.exhibits || [])).catch(() => null);
  }, [props.mode, caseData?.id]);

  const rehearsalScenarios = useMemo(
    () => buildRehearsalScenarios(vaultExhibits),
    [vaultExhibits],
  );

  // Smooth motorized projection-screen roll-down entrance (no abrupt jump)
  useEffect(() => {
    const t = setTimeout(() => setRolledIn(true), 60);
    return () => clearTimeout(t);
  }, []);

  const isDef = caseData?.role === "defendant";
  const trackLabel = isDueProcess
    ? "TEXAS DUE PROCESS · MUNICIPAL & CIVIL"
    : isFamily
      ? isDef
        ? "TEXAS FAMILY · RESPONDENT BRIEFING"
        : "TEXAS FAMILY · PETITIONER BRIEFING"
      : isCriminal
        ? "TEXAS CRIMINAL & RECORD-CLEARING BRIEFING"
        : isEviction
          ? "TEXAS HOUSING & EVICTIONS BRIEFING (TRCP 510)"
          : isDef
          ? "DEFENDANT · ORIGINAL ANSWER"
          : "PLAINTIFF · ORIGINAL PETITION";

  const finishSlideshow = () => {
    if (doneRef.current) return;
    doneRef.current = true;
    stopSpeaking();
    setRolledIn(false);
    setTimeout(() => props.onComplete(), 520);
  };

  const slideScripts = isDueProcess
    ? [
        "Law Library Due Process Briefing, Slide One: Notice and Opportunity to Be Heard. Under the Fourteenth Amendment and Texas Constitution Article One, Section Nineteen, you cannot be convicted, fined, or jailed without formal notice of the exact charge and a real chance to respond by your Appearance Date.",
        "Slide Two: Presumption of Innocence, Plea, and Trial. Under Texas Constitution Article One, Sections Ten and Fifteen, and Code of Criminal Procedure Article 45A point 151, every citation carries the presumption of innocence, the right to plead Not Guilty, and the right to a trial by judge or jury where the city prosecutor must prove the charge beyond a reasonable doubt.",
        "Slide Three: Right to Evidence and Discovery. Under the Michael Morton Act, Texas Code of Criminal Procedure Article 39 point 14, if you contest a citation you have the statutory right to inspect and receive copies of the officer's notes, dash-cam or body-cam video, and radar calibration logs.",
        "Slide Four: Right to an Ability-to-Pay Review versus Dismissal. Under Code of Criminal Procedure Articles 45A point 251 through 258 and Article 1 point 053, a judge must evaluate your present ability to pay and can order payment plans, community service, or an indigency waiver. Remember: Ability-to-Pay resolves payment only — to keep a ticket off your driving record, request Deferred Disposition, Driving Safety Course, or Contest.",
      ]
    : isFamily
      ? [
          "Texas Family Law Library Briefing, Slide One: Jurisdiction and Residency. Under Texas Government Code Section 27 point 031, Justice Courts cannot hear Divorce or Custody cases — file in District Court or County Court at Law. Divorce requires six months in Texas and ninety days in the county under Family Code Section 6 point 301; Custody requires six months Texas home-state residency under Section 152 point 201.",
          "Slide Two: Minor Child Privacy under Texas Rule of Civil Procedure 21c. Never put a minor child's full name, date of birth, or Social Security number in public court filings. CourtForge automatically converts detected minor names into initials like A point B point for your review.",
          "Slide Three: The Sixty-Day Wait and Waiver of Service Trap. Texas Family Code Section 6 point 702 prohibits granting a Divorce before day sixty-one unless a family-violence exception applies. Under Section 6 point 4035, a Waiver of Service MUST be notarized and signed AFTER the Petition is filed — signing earlier makes it void.",
          "Slide Four: Financial Disclosures, Expanded Possession, and Support Math. Filing an Answer triggers mandatory thirty-day financial disclosures under Rule 194 point 2 c. When parents live fifty miles or less apart, Expanded Standard Possession under Section 153 point 3171 is the Texas default, and guideline child support uses the eleven-thousand-seven-hundred-dollar monthly cap effective September 2025.",
        ]
      : isCriminal
        ? [
            "Texas Criminal Due Process, Slide One: Fifth and Sixth Amendment Rights. Under the Fifth Amendment you have the right to remain silent and never incriminate yourself. Under the Sixth Amendment and Texas Code of Criminal Procedure Articles 1 point 051 and 26 point 04, if you face potential jail or prison time, do not waive counsel — request a court-appointed attorney with an Affidavit of Indigency.",
            "Slide Two: The First Fifteen Days and Bond Clocks. In a DWI arrest, Texas Transportation Code Section 724 point 041 gives you strictly fifteen calendar days from notice to request an ALR driver's license hearing. Under Article 17 point 151, defendants held in custody without the State ready for trial have mandatory personal-bond or bail-reduction timelines.",
            "Slide Three: Right to Evidence under the Michael Morton Act. Under Code of Criminal Procedure Article 39 point 14, the defense has the statutory right to inspect offense reports, dash-cam and body-cam video, lab records, and any exculpatory evidence. Preserve your timeline and exhibits in the Vault for your defense attorney.",
            "Slide Four: Clearing Your Texas Record. Expunction under Chapter 55A destroys arrest records after dismissal, acquittal, or no-bill. Order of Nondisclosure under Government Code Chapter 411 Subchapter E-1 seals eligible deferred adjudication or first-time misdemeanor records from public background checks.",
          ]
      : [
        isDef
          ? "Texas Civil Due Process, Slide One: Burden of Proof and Due Order of Pleading. As a Defendant, the Plaintiff must prove every legal element of their claim. Before filing a plain Answer, check whether you need a Special Appearance under Rule 120a or a Motion to Transfer Venue under Rule 86, because filing an Answer first waives both."
          : "Texas Civil Due Process, Slide One: Elements and Court Jurisdiction. Every Texas civil claim has strict statutory elements and dollar caps: Justice Court up to twenty thousand dollars, County Court at Law up to two hundred fifty thousand dollars, District Court above that, and Texas Business Court for major governance or commercial disputes under Chapter 25A.",
        "Slide Two: Statutory Clocks and Limitations Traps. Under Civil Practice and Remedies Code Chapter 16, most tort claims carry a two-year window and contract, fraud, or fiduciary claims carry four years. Defendants in County or District Court must answer by ten a.m. on the Monday after twenty days from service under Rule 99 b.",
        "Slide Three: Evidence Admissibility and Privacy. Documents in your binder are not trial evidence until formally offered and admitted. Settlement offers are isolated under Rule 408, sensitive data must be redacted under Rule 21c, and business records should be paired with a fourteen-day Rule 902 ten affidavit.",
        "Slide Four: Service, Discovery Traps, and Summary Judgment. You cannot serve your own citation under Rule 103. After an Answer, thirty-day Initial Disclosures apply under Rule 194 point 2, unanswered Requests for Admission are deemed admitted under Rule 198, and Summary Judgment responses are due at least seven days before the hearing under Rule 166a c.",
      ];

  // Auto-narrate each slide & advance smoothly to the next slide (only when on the Briefing tab)
  useEffect(() => {
    if (props.mode !== "slideshow" || eduTab !== "briefing" || paused) return;
    let advanced = false;
    const goNext = () => {
      if (advanced) return;
      advanced = true;
      if (slide < 3) {
        setSlide((s) => s + 1);
      } else if (!props.alreadyDone) {
        finishSlideshow();
      } else {
        setSlide(0);
      }
    };

    let nextTimer: ReturnType<typeof setTimeout> | null = null;
    if (canSpeak()) {
      setSpeaking(true);
      speak(slideScripts[slide], () => {
        setSpeaking(false);
        // Voice is the master clock: wait a calm 1.2s beat after the voice finishes, then advance
        nextTimer = setTimeout(goNext, 1200);
      });
    }
    // Long safety failsafe only if audio never fires onended/onerror (never cuts off speech mid-sentence)
    const fallback = setTimeout(goNext, SLIDE_SAFETY_MS);
    return () => {
      clearTimeout(fallback);
      if (nextTimer) clearTimeout(nextTimer);
      stopSpeaking();
      setSpeaking(false);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [props.mode, eduTab, slide, paused, props.alreadyDone]);

  // Pulse indicator while LLM maps the backend matrix in Act 2
  useEffect(() => {
    if (props.mode !== "matrix" || props.matrixStatus !== "loading") return;
    const iv = setInterval(() => setPulseStep((n) => (n + 1) % 4), 650);
    return () => clearInterval(iv);
  }, [props.mode, props.matrixStatus]);

  useEffect(() => () => stopSpeaking(), []);

  const narrateSlides = () => {
    if (!canSpeak()) return;
    if (speaking) {
      stopSpeaking();
      setSpeaking(false);
      return;
    }
    setSpeaking(true);
    const script = isDef
      ? "Defendant Track. Step one: tell your raw story or drop the petition you were served with at the Desk Computer. Step two: your case matrix, answer clock, and evidence binder organize automatically. Provided: blank two-page fillable forms, deadline math, binder slots, and eFile rejection pre-flight. Not provided: legal advice or app-drafted legal arguments."
      : "Plaintiff Track. Step one: tell your raw story at the Desk Computer. Step two: your case matrix, wall clock, and evidence binder organize automatically. Provided: blank two-page fillable forms, deadline math, binder slots, and eFile rejection pre-flight. Not provided: legal advice or app-drafted legal arguments.";
    speak(script, () => setSpeaking(false));
  };

  const matrix = props.matrixData?.matrix;
  const parties = (props.matrixData?.parties ?? []).filter((p) => p.name);

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={props.mode === "matrix" ? "Core Case Matrix Screen" : "Room 2 Orientation Slideshow"}
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 80,
        background: rolledIn ? "rgba(10, 14, 22, 0.94)" : "rgba(10, 14, 22, 0)",
        backdropFilter: rolledIn ? "blur(6px)" : "blur(0px)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: props.mode === "slideshow" ? 0 : 18,
        transition: "background 0.65s ease, backdrop-filter 0.65s ease",
      }}
    >
      <div
        style={{
          width: props.mode === "slideshow" ? "100vw" : "min(880px, 95vw)",
          height: props.mode === "slideshow" ? "100vh" : "auto",
          background: "#141a24",
          border: props.mode === "slideshow" ? "none" : "2px solid #d4a843",
          borderRadius: props.mode === "slideshow" ? 0 : 14,
          boxShadow: "0 24px 70px rgba(0,0,0,0.72)",
          overflow: "hidden",
          color: "#f4efe4",
          display: "flex",
          flexDirection: "column",
          transform: rolledIn ? "scale(1)" : "scale(0.62)",
          opacity: rolledIn ? 1 : 0,
          transformOrigin: "center center",
          transition: "transform 0.72s cubic-bezier(0.22, 1, 0.36, 1), opacity 0.5s ease",
        }}
      >
        {/* Top Bar */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            flexWrap: "wrap",
            gap: 8,
            padding: "10px 16px",
            background: "linear-gradient(90deg, #1f3350, #2c2117)",
            borderBottom: "1px solid rgba(212,168,67,0.45)",
          }}
        >
          <span style={{ fontSize: 12, letterSpacing: 1.1, color: "#e8c46b", fontWeight: 800 }}>
            {props.mode === "matrix"
              ? `CORE MATRIX OUTPUT · ${trackLabel}`
              : `📺 LAW LIBRARY EDUCATION SCREEN · ${trackLabel}`}
          </span>
          {props.mode === "slideshow" ? (
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }} role="tablist" aria-label="Law Library Education Tabs">
              {(
                [
                  ["briefing", "📺 Briefing"],
                  ["map", "🗺️ Courthouse Map"],
                  ["rehearsal", `🎙️ Rehearsal (${vaultExhibits.length} EX)`],
                  ["videos", "🎬 Texas Videos"],
                ] as [EduScreenTab, string][]
              ).map(([tabKey, tabLbl]) => (
                <button
                  key={tabKey}
                  type="button"
                  role="tab"
                  aria-selected={eduTab === tabKey}
                  className={eduTab === tabKey ? "chip chip-mini chip-on" : "chip chip-mini"}
                  onClick={() => {
                    stopSpeaking();
                    setSpeaking(false);
                    setEduTab(tabKey);
                    if (tabKey !== "briefing") setPaused(true);
                  }}
                >
                  {tabLbl}
                </button>
              ))}
            </div>
          ) : null}
          <div style={{ display: "flex", gap: 8 }}>
            {props.mode === "slideshow" && eduTab === "briefing" ? (
              <>
                <button type="button" className="chip chip-mini" onClick={() => setPaused((p) => !p)}>
                  {paused ? "▶ Play" : "⏸ Pause"}
                </button>
                <button type="button" className="chip chip-mini" onClick={narrateSlides}>
                  {speaking ? "⏹ Mute" : "🔊 Audio"}
                </button>
              </>
            ) : null}
            {props.mode === "slideshow" ? (
              <button type="button" className="chip chip-mini chip-on" onClick={finishSlideshow}>
                Continue →
              </button>
            ) : null}
            {props.onDismiss ? (
              <button
                type="button"
                className="chip chip-mini"
                onClick={() => {
                  stopSpeaking();
                  props.onDismiss?.();
                }}
              >
                ✕ Close
              </button>
            ) : null}
          </div>
        </div>

        {/* ==================== TAB 2: INTERACTIVE COURTHOUSE MAP (LINKED TO 3D STATIONS) ==================== */}
        {props.mode === "slideshow" && eduTab === "map" ? (() => {
          const selStation = stationById(mapStationId) ?? MAP.stations[0];
          const trapInfo = STATION_TRAPS[selStation.id];
          const unlockedSet = new Set(caseData?.unlocked ?? ["S01"]);
          const heardSet = new Set(caseData?.edu_heard ?? []);
          const wings: { title: string; ids: string[] }[] = [
            { title: "1 · Front Door & Intake", ids: ["S01", "S02", "S03"] },
            { title: "2 · Evidence & Law Library", ids: ["S04", "S05", "S06", "S07"] },
            { title: "3 · Clerk's Office & Service", ids: ["S08", "S09", "S10"] },
            { title: "4 · Courtroom, Mediation & Appeal", ids: ["S11", "S12", "S13", "S14", "S15"] },
          ];
          const matchingVideos = TEXAS_EDU_VIDEOS.filter((v) => v.stationId === selStation.id);
          return (
            <div
              style={{
                flex: 1,
                overflowY: "auto",
                padding: "20px min(4vw, 36px) 28px",
                background: "radial-gradient(circle at top right, rgba(34,62,102,0.42), rgba(11,15,24,0.99))",
                display: "grid",
                gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))",
                gap: 18,
                alignItems: "start",
              }}
            >
              {/* Left: Clickable 15-Station Texas Courthouse Map */}
              <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
                <div style={{ fontSize: 12, color: "#e8c46b", fontWeight: 800, letterSpacing: 1 }}>
                  🗺️ INTERACTIVE TEXAS COURTHOUSE MAP — TAP ANY STATION TO LEARN OR WALK THERE
                </div>
                {wings.map((w) => (
                  <div
                    key={w.title}
                    style={{
                      padding: "11px 12px",
                      borderRadius: 10,
                      background: "rgba(18, 26, 40, 0.9)",
                      border: "1px solid rgba(212,168,67,0.3)",
                    }}
                  >
                    <div style={{ fontSize: 11, fontWeight: 800, color: "#93c5fd", marginBottom: 8, letterSpacing: 0.6 }}>
                      {w.title}
                    </div>
                    <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                      {w.ids.map((sid) => {
                        const st = stationById(sid);
                        if (!st) return null;
                        const isSel = sid === selStation.id;
                        const isCur = sid === caseData?.current_station;
                        const isHeard = heardSet.has(sid);
                        const isUnlocked = unlockedSet.has(sid);
                        return (
                          <button
                            key={sid}
                            type="button"
                            className={isSel ? "chip chip-mini chip-on" : "chip chip-mini"}
                            style={{
                              borderColor: isSel ? "#f2c14e" : isCur ? "#34d399" : undefined,
                              opacity: isUnlocked || isSel ? 1 : 0.78,
                            }}
                            onClick={() => {
                              setMapStationId(sid);
                              setActiveRuleKey(null);
                            }}
                          >
                            {isHeard ? "✓ " : isCur ? "● " : ""}
                            {STATION_TRAPS[sid]?.shortLabel || `${st.n} · ${st.stage}`}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                ))}
              </div>

              {/* Right: Selected Station Lesson, Pre-Trial Trap, Rule Popovers & 1-Tap Walk Button */}
              <div
                style={{
                  padding: "18px 20px",
                  borderRadius: 12,
                  background: "rgba(22, 33, 52, 0.94)",
                  border: "1.5px solid rgba(212,168,67,0.55)",
                  display: "flex",
                  flexDirection: "column",
                  gap: 12,
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8 }}>
                  <div>
                    <div style={{ fontSize: 11, fontWeight: 800, color: "#d4a843", letterSpacing: 0.8 }}>
                      STATION {selStation.n} ({selStation.id})
                    </div>
                    <h3 style={{ margin: "2px 0 0", fontSize: 19, color: "#fff8e8" }}>{selStation.stage}</h3>
                  </div>
                  <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                    <button
                      type="button"
                      className="chip chip-mini"
                      onClick={() => {
                        const txt = `${selStation.stage}. ${selStation.edu.what} Why it matters: ${selStation.edu.why} If missed: ${selStation.edu.missed}`;
                        speak(txt);
                      }}
                    >
                      🔊 Hear Lesson
                    </button>
                    {props.onJumpStation ? (
                      <button
                        type="button"
                        className="chip chip-mini chip-on"
                        onClick={() => {
                          stopSpeaking();
                          props.onJumpStation?.(selStation.id);
                        }}
                      >
                        🚶 Walk to {selStation.id} →
                      </button>
                    ) : null}
                  </div>
                </div>

                <div style={{ display: "grid", gap: 8, fontSize: 13.5, color: "#e2e8f0", lineHeight: 1.5 }}>
                  <div><b style={{ color: "#93c5fd" }}>What it is:</b> {selStation.edu.what}</div>
                  <div><b style={{ color: "#86efac" }}>Why it matters:</b> {selStation.edu.why}</div>
                  <div><b style={{ color: "#fca5a5" }}>If missed:</b> {selStation.edu.missed}</div>
                  <div><b style={{ color: "#fde68a" }}>Your options:</b> {selStation.edu.options}</div>
                </div>

                {trapInfo ? (
                  <div
                    style={{
                      padding: "10px 12px",
                      borderRadius: 9,
                      background: "rgba(185, 28, 28, 0.2)",
                      border: "1px solid rgba(248, 113, 113, 0.55)",
                      color: "#fecaca",
                      fontSize: 13,
                    }}
                  >
                    <b>⚠ Top Pre-Trial Trap at {selStation.id}:</b> {trapInfo.trap}
                  </div>
                ) : null}

                {/* Clickable Texas Rule Popovers */}
                {trapInfo && trapInfo.cites.length > 0 ? (
                  <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                    <div style={{ fontSize: 11, fontWeight: 800, color: "#cbd5e1", letterSpacing: 0.6 }}>
                      TAP ANY TEXAS RULE FOR PLAIN-ENGLISH TRANSLATION:
                    </div>
                    <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                      {trapInfo.cites.map((ck) => (
                        <button
                          key={ck}
                          type="button"
                          className={activeRuleKey === ck ? "chip chip-mini chip-on" : "chip chip-mini"}
                          onClick={() => setActiveRuleKey((prev) => (prev === ck ? null : ck))}
                        >
                          📖 {TEXAS_RULE_GLOSSARY[ck]?.cite || ck}
                        </button>
                      ))}
                    </div>
                    {activeRuleKey && TEXAS_RULE_GLOSSARY[activeRuleKey] ? (
                      <div
                        style={{
                          padding: "10px 12px",
                          borderRadius: 8,
                          background: "rgba(10, 16, 29, 0.92)",
                          border: "1px solid #d4a843",
                          fontSize: 12.5,
                          color: "#f1f5f9",
                        }}
                      >
                        <div style={{ fontWeight: 800, color: "#f2c14e", marginBottom: 4 }}>
                          {TEXAS_RULE_GLOSSARY[activeRuleKey].cite} — {TEXAS_RULE_GLOSSARY[activeRuleKey].title}
                        </div>
                        <p style={{ margin: "0 0 6px" }}>{TEXAS_RULE_GLOSSARY[activeRuleKey].plain}</p>
                        <div style={{ color: "#fde68a", fontSize: 12 }}>
                          <b>Trap to Avoid:</b> {TEXAS_RULE_GLOSSARY[activeRuleKey].trap}
                        </div>
                        <a
                          href={TEXAS_RULE_GLOSSARY[activeRuleKey].url}
                          target="_blank"
                          rel="noreferrer"
                          style={{ display: "inline-block", marginTop: 6, color: "#93c5fd", fontWeight: 700, fontSize: 12 }}
                        >
                          Official Texas Rule / Statute Source ↗
                        </a>
                      </div>
                    ) : null}
                  </div>
                ) : null}

                {matchingVideos.length > 0 ? (
                  <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8, paddingTop: 6, borderTop: "1px solid rgba(255,255,255,0.1)" }}>
                    <span style={{ fontSize: 12, color: "#cbd5e1" }}>
                      🎬 {matchingVideos.length} official Texas video{matchingVideos.length === 1 ? "" : "s"} linked to {selStation.id}
                    </span>
                    <button
                      type="button"
                      className="chip chip-mini chip-on"
                      onClick={() => {
                        setEduTab("videos");
                        setActiveVideoId(matchingVideos[0].id);
                      }}
                    >
                      Watch Video →
                    </button>
                  </div>
                ) : null}
              </div>
            </div>
          );
        })() : null}

        {/* ==================== TAB 3: 1-MINUTE COURTROOM REHEARSAL (REAL EXHIBITS) ==================== */}
        {props.mode === "slideshow" && eduTab === "rehearsal" ? (() => {
          const sc = rehearsalScenarios[rehearsalIdx] ?? rehearsalScenarios[0];
          return (
            <div
              style={{
                flex: 1,
                overflowY: "auto",
                padding: "24px min(6vw, 56px) 28px",
                background: "radial-gradient(circle at top right, rgba(34,62,102,0.42), rgba(11,15,24,0.99))",
                display: "flex",
                flexDirection: "column",
                gap: 16,
              }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
                <div>
                  <div style={{ fontSize: 12, color: "#e8c46b", fontWeight: 800, letterSpacing: 1 }}>
                    🎙️ 1-MINUTE TEXAS COURTROOM REHEARSAL · {vaultExhibits.length > 0 ? `USING YOUR ${vaultExhibits.length} VAULT EXHIBIT(S)` : "SAMPLE DRILL (UPLOAD EXHIBITS IN S04 TO PERSONALIZE)"}
                  </div>
                </div>
                <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                  {rehearsalScenarios.map((item, idx) => (
                    <button
                      key={item.id}
                      type="button"
                      className={idx === rehearsalIdx ? "chip chip-mini chip-on" : "chip chip-mini"}
                      onClick={() => {
                        stopSpeaking();
                        setRehearsalIdx(idx);
                        setRehearsalPick(null);
                      }}
                    >
                      Drill {idx + 1}
                    </button>
                  ))}
                </div>
              </div>

              <div
                style={{
                  maxWidth: 780,
                  margin: "0 auto",
                  width: "100%",
                  background: "rgba(22, 33, 52, 0.94)",
                  border: "1.5px solid rgba(212,168,67,0.55)",
                  borderRadius: 14,
                  padding: "22px 24px",
                  display: "flex",
                  flexDirection: "column",
                  gap: 14,
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8 }}>
                  <span style={{ fontSize: 11.5, fontWeight: 800, color: "#f2c14e", letterSpacing: 0.8 }}>{sc.badge}</span>
                  <div style={{ display: "flex", gap: 6 }}>
                    <button type="button" className="chip chip-mini" onClick={() => speak(sc.script)}>
                      🔊 Hear Exact Courtroom Script
                    </button>
                    <button
                      type="button"
                      className="chip chip-mini"
                      onClick={() => {
                        setMapStationId(sc.stationId);
                        setEduTab("map");
                      }}
                    >
                      🗺️ View {sc.stationId} on Map
                    </button>
                  </div>
                </div>
                <h3 style={{ margin: 0, fontSize: 20, color: "#fff8e8" }}>{sc.title}</h3>
                <p style={{ margin: 0, fontSize: 14.5, color: "#e2e8f0", lineHeight: 1.5 }}>{sc.prompt}</p>

                <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                  {sc.choices.map((ch, idx) => {
                    const picked = rehearsalPick === idx;
                    return (
                      <button
                        key={ch.label}
                        type="button"
                        onClick={() => setRehearsalPick(idx)}
                        style={{
                          textAlign: "left",
                          padding: "12px 14px",
                          borderRadius: 10,
                          cursor: "pointer",
                          color: "#f8fafc",
                          fontSize: 13.5,
                          fontWeight: 600,
                          background: picked
                            ? ch.correct
                              ? "rgba(22, 163, 74, 0.25)"
                              : "rgba(220, 38, 38, 0.24)"
                            : "rgba(255,255,255,0.05)",
                          border: picked
                            ? ch.correct
                              ? "1.5px solid #4ade80"
                              : "1.5px solid #f87171"
                            : "1px solid rgba(148,163,184,0.3)",
                        }}
                      >
                        {picked ? (ch.correct ? "✓ " : "✕ ") : "○ "}
                        {ch.label}
                      </button>
                    );
                  })}
                </div>

                {rehearsalPick !== null ? (
                  <div
                    style={{
                      padding: "12px 14px",
                      borderRadius: 10,
                      background: sc.choices[rehearsalPick].correct ? "rgba(20,83,45,0.35)" : "rgba(127,29,29,0.35)",
                      border: sc.choices[rehearsalPick].correct ? "1px solid #4ade80" : "1px solid #f87171",
                      fontSize: 13.5,
                      color: "#f8fafc",
                    }}
                  >
                    <b>{sc.choices[rehearsalPick].correct ? "✓ Right Procedural Move:" : "⚠ Watch Out:"}</b>{" "}
                    {sc.choices[rehearsalPick].feedback}
                    <div style={{ marginTop: 8, paddingTop: 8, borderTop: "1px solid rgba(255,255,255,0.14)", fontSize: 13, color: "#fde68a" }}>
                      <b>Suggested Courtroom Script:</b> &ldquo;{sc.script}&rdquo;
                    </div>
                  </div>
                ) : null}
              </div>
            </div>
          );
        })() : null}

        {/* ==================== TAB 4: OFFICIAL TEXAS VIDEO LIBRARY (INLINE THEATER) ==================== */}
        {props.mode === "slideshow" && eduTab === "videos" ? (
          <div
            style={{
              flex: 1,
              overflowY: "auto",
              padding: "20px min(4vw, 36px) 28px",
              background: "radial-gradient(circle at top right, rgba(34,62,102,0.42), rgba(11,15,24,0.99))",
              display: "flex",
              flexDirection: "column",
              gap: 16,
            }}
          >
            <div style={{ fontSize: 12, color: "#e8c46b", fontWeight: 800, letterSpacing: 1 }}>
              🎬 OFFICIAL TEXAS COURT &amp; eFILE VIDEO LIBRARY — PLAY INLINE OR JUMP TO ITS MAP STATION
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))", gap: 14 }}>
              {TEXAS_EDU_VIDEOS.map((vid) => {
                const playing = activeVideoId === vid.id && Boolean(vid.youtubeId);
                return (
                  <div
                    key={vid.id}
                    style={{
                      padding: 16,
                      borderRadius: 12,
                      background: "rgba(22, 33, 52, 0.94)",
                      border: playing ? "1.5px solid #f2c14e" : "1px solid rgba(148,163,184,0.28)",
                      display: "flex",
                      flexDirection: "column",
                      gap: 10,
                    }}
                  >
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
                      <span style={{ fontSize: 11, fontWeight: 800, color: "#6ee7b7" }}>{vid.source}</span>
                      <span style={{ fontSize: 11, color: "#f2c14e", fontWeight: 700 }}>{vid.stationLabel}</span>
                    </div>
                    <div style={{ fontSize: 15.5, fontWeight: 800, color: "#fff8e8" }}>{vid.title}</div>
                    <p style={{ margin: 0, fontSize: 13, color: "#cbd5e1", lineHeight: 1.45 }}>{vid.summary}</p>
                    {playing && vid.youtubeId ? (
                      <div style={{ position: "relative", paddingTop: "56.25%", borderRadius: 8, overflow: "hidden", background: "#000" }}>
                        <iframe
                          title={vid.title}
                          src={`https://www.youtube-nocookie.com/embed/${vid.youtubeId}?rel=0`}
                          allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                          allowFullScreen
                          style={{ position: "absolute", inset: 0, width: "100%", height: "100%", border: 0 }}
                        />
                      </div>
                    ) : null}
                    <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginTop: "auto", paddingTop: 4 }}>
                      {vid.youtubeId ? (
                        <button
                          type="button"
                          className={playing ? "chip chip-mini" : "chip chip-mini chip-on"}
                          onClick={() => setActiveVideoId(playing ? null : vid.id)}
                        >
                          {playing ? "⏹ Close Player" : "▶ Play Inside Screen"}
                        </button>
                      ) : null}
                      <a
                        className="chip chip-mini doc-link"
                        href={vid.externalUrl}
                        target="_blank"
                        rel="noreferrer"
                      >
                        Open Official Source ↗
                      </a>
                      <button
                        type="button"
                        className="chip chip-mini"
                        onClick={() => {
                          setMapStationId(vid.stationId);
                          setEduTab("map");
                        }}
                      >
                        🗺️ {vid.stationId} on Map
                      </button>
                      {props.onJumpStation ? (
                        <button
                          type="button"
                          className="chip chip-mini"
                          onClick={() => {
                            stopSpeaking();
                            props.onJumpStation?.(vid.stationId);
                          }}
                        >
                          🚶 Go to {vid.stationId}
                        </button>
                      ) : null}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        ) : null}

        {/* ==================== ACT 1: AUTO-PLAYING 4-SLIDE VISUAL SLIDESHOW (TAB 1) ==================== */}
        {props.mode === "slideshow" && eduTab === "briefing" && isDueProcess ? (
          <div
            style={{
              flex: 1,
              minHeight: 360,
              padding: "42px min(7vw, 72px) 28px",
              background: "radial-gradient(circle at top right, rgba(42,74,120,0.42), rgba(11,15,24,0.99))",
              display: "flex",
              flexDirection: "column",
              justifyContent: "space-between",
              gap: 24,
            }}
          >
            {slide === 0 ? (
              <div style={{ maxWidth: 720, margin: "0 auto", width: "100%" }}>
                <div style={{ fontSize: 12, color: "#d4a843", fontWeight: 800, letterSpacing: 1, marginBottom: 10 }}>
                  1 · RIGHT TO NOTICE &amp; OPPORTUNITY TO BE HEARD (U.S. CONST. AMEND. XIV · TEX. CONST. ART. I, § 19)
                </div>
                <div style={{ background: "rgba(31,58,95,0.48)", border: "1.5px solid rgba(212,168,67,0.55)", borderRadius: 14, padding: "26px 28px" }}>
                  <div style={{ fontSize: 22, fontWeight: 800, color: "#fff8e8", marginBottom: 10 }}>
                    You Have the Constitutional Right to Formal Notice &amp; a Real Hearing
                  </div>
                  <p style={{ fontSize: 15, color: "#e2e8f0", lineHeight: 1.55, margin: "0 0 12px" }}>
                    The city cannot lawfully fine you, enter a conviction on your record, or jail you without clear written notice of the charge and an opportunity to respond on or before your Appearance Date.
                  </p>
                  <div style={{ padding: "10px 14px", borderRadius: 8, background: "rgba(180,58,58,0.22)", border: "1px solid rgba(251,113,133,0.5)", color: "#fecdd3", fontSize: 13.5 }}>
                    <b>Why It Matters:</b> Paying online as a regular plea waives your hearing and enters an immediate conviction. Ignoring the Appearance Date risks an FTA warrant and OmniBase license hold.
                  </div>
                </div>
              </div>
            ) : null}

            {slide === 1 ? (
              <div style={{ maxWidth: 720, margin: "0 auto", width: "100%" }}>
                <div style={{ fontSize: 12, color: "#d4a843", fontWeight: 800, letterSpacing: 1, marginBottom: 10 }}>
                  2 · PRESUMPTION OF INNOCENCE, PLEA &amp; TRIAL (TEX. CONST. ART. I, §§ 10, 15 · CCP ART. 45A.151)
                </div>
                <div style={{ background: "rgba(31,58,95,0.48)", border: "1.5px solid rgba(212,168,67,0.55)", borderRadius: 14, padding: "26px 28px" }}>
                  <div style={{ fontSize: 22, fontWeight: 800, color: "#fff8e8", marginBottom: 10 }}>
                    Every Citation Carries the Right to Plead Not Guilty &amp; Demand a Jury Trial
                  </div>
                  <p style={{ fontSize: 15, color: "#e2e8f0", lineHeight: 1.55, margin: "0 0 12px" }}>
                    You are presumed innocent unless and until the city prosecutor proves every element of the offense beyond a reasonable doubt. You may choose a Bench Trial (Judge) or a Trial by Jury.
                  </p>
                  <div style={{ padding: "10px 14px", borderRadius: 8, background: "rgba(52,211,153,0.14)", border: "1px solid rgba(52,211,153,0.45)", color: "#d1fae5", fontSize: 13.5 }}>
                    <b>Procedural Control:</b> You decide whether to plead <b>Not Guilty</b> (trial), or use statutory dismissal tools like <b>Deferred Disposition</b> or <b>Driving Safety Course</b>.
                  </div>
                </div>
              </div>
            ) : null}

            {slide === 2 ? (
              <div style={{ maxWidth: 720, margin: "0 auto", width: "100%" }}>
                <div style={{ fontSize: 12, color: "#d4a843", fontWeight: 800, letterSpacing: 1, marginBottom: 10 }}>
                  3 · RIGHT TO EVIDENCE &amp; DISCOVERY (MICHAEL MORTON ACT · CCP ART. 39.14)
                </div>
                <div style={{ background: "rgba(31,58,95,0.48)", border: "1.5px solid rgba(212,168,67,0.55)", borderRadius: 14, padding: "26px 28px" }}>
                  <div style={{ fontSize: 22, fontWeight: 800, color: "#fff8e8", marginBottom: 10 }}>
                    Right to Inspect the Officer&apos;s Evidence Before Trial
                  </div>
                  <p style={{ fontSize: 15, color: "#e2e8f0", lineHeight: 1.55, margin: "0 0 12px" }}>
                    Under the Michael Morton Act, once you contest a citation you have the statutory right to request and inspect the officer&apos;s notes, dash-cam / body-cam video, radar/lidar calibration logs, and any exculpatory evidence.
                  </p>
                  <div style={{ padding: "10px 14px", borderRadius: 8, background: "rgba(56,189,248,0.15)", border: "1px solid rgba(56,189,248,0.45)", color: "#e0f2fe", fontSize: 13.5 }}>
                    <b>Zero Surprise Rule:</b> You do not have to go into a municipal courtroom blind—discovery puts the State&apos;s proof in front of you before trial.
                  </div>
                </div>
              </div>
            ) : null}

            {slide === 3 ? (
              <div style={{ maxWidth: 720, margin: "0 auto", width: "100%" }}>
                <div style={{ fontSize: 12, color: "#d4a843", fontWeight: 800, letterSpacing: 1, marginBottom: 10 }}>
                  4 · ABILITY-TO-PAY PROTECTION VS. CONVICTION (CCP ARTS. 45A.251–45A.258 &amp; ART. 1.053)
                </div>
                <div style={{ background: "rgba(31,58,95,0.48)", border: "1.5px solid rgba(212,168,67,0.55)", borderRadius: 14, padding: "26px 28px" }}>
                  <div style={{ fontSize: 22, fontWeight: 800, color: "#fff8e8", marginBottom: 10 }}>
                    Cannot Be Penalized for Inability to Pay — Know the Difference
                  </div>
                  <p style={{ fontSize: 15, color: "#e2e8f0", lineHeight: 1.55, margin: "0 0 12px" }}>
                    A Texas judge <b>must</b> evaluate your present ability to pay before issuing a warrant and can grant an installment plan, community service credit (at least $100 per 8 hours), or a partial/full indigency waiver.
                  </p>
                  <div style={{ padding: "10px 14px", borderRadius: 8, background: "rgba(242,193,78,0.14)", border: "1px solid rgba(242,193,78,0.5)", color: "#fef3c7", fontSize: 13.5 }}>
                    <b>Crucial Distinction:</b> Ability-to-Pay resolves <i>how</i> you pay a fine/cost — it does <b>not</b> dismiss a charge off your record unless paired with Deferred Disposition, DSC, or Not Guilty.
                  </div>
                </div>
              </div>
            ) : null}

            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
              <div style={{ display: "flex", gap: 8 }}>
                {[0, 1, 2, 3].map((i) => (
                  <button
                    key={i}
                    type="button"
                    className={slide === i ? "chip chip-mini chip-on" : "chip chip-mini"}
                    onClick={() => setSlide(i)}
                  >
                    Due Process {i + 1}
                  </button>
                ))}
              </div>
              <button type="button" className="tap tap-go" style={{ width: "auto", marginTop: 0 }} onClick={finishSlideshow}>
                ✓ I Understand My Due Process Rights — Continue →
              </button>
            </div>
          </div>
        ) : props.mode === "slideshow" && eduTab === "briefing" ? (
          <div
            style={{
              flex: 1,
              minHeight: 360,
              padding: "36px min(7vw, 72px) 28px",
              background: "radial-gradient(circle at top right, rgba(42,74,120,0.42), rgba(11,15,24,0.99))",
              display: "flex",
              flexDirection: "column",
              justifyContent: "space-between",
              gap: 24,
            }}
          >
            {slide === 0 ? (
              <div style={{ maxWidth: 740, margin: "0 auto", width: "100%" }}>
                <div style={{ fontSize: 12, color: "#d4a843", fontWeight: 800, letterSpacing: 1, marginBottom: 10 }}>
                  {isCriminal
                    ? "1 · TEXAS CRIMINAL DUE PROCESS · 5TH & 6TH AMENDMENTS (CCP ARTS. 1.051 & 26.04)"
                    : "1 · TEXAS CIVIL DUE PROCESS · ELEMENTS & COURT JURISDICTION (TRCP 47 · CH. 25A)"}
                </div>
                <div style={{ background: "rgba(31,58,95,0.48)", border: "1.5px solid rgba(212,168,67,0.55)", borderRadius: 14, padding: "24px 26px" }}>
                  <div style={{ fontSize: 21, fontWeight: 800, color: "#fff8e8", marginBottom: 10 }}>
                    {isCriminal
                      ? "Right to Silence (5th Amend.) & Court-Appointed Counsel (6th Amend.)"
                      : isDef
                        ? "Burden of Proof & Due Order of Pleading (TRCP 120a / 86)"
                        : "Match Every Fact to Statutory Elements & the Right Texas Court"}
                  </div>
                  <p style={{ fontSize: 14.5, color: "#e2e8f0", lineHeight: 1.55, margin: "0 0 12px" }}>
                    {isCriminal
                      ? "Never type self-incriminating admissions into public worksheets. If your charge carries potential jail or prison time, do NOT waive your Sixth Amendment right to counsel — file an Affidavit of Indigency (CCP Art. 26.04) and hand your defense attorney a turnkey Bates Evidence Binder."
                      : isDef
                        ? "The Plaintiff carries the burden to prove every element of their claim. Before filing a plain Answer, check whether you must file a Special Appearance (TRCP 120a) or Motion to Transfer Venue (TRCP 86) first."
                        : "Every Texas lawsuit must sit in a court with jurisdiction over your dollar amount: Justice Court (≤$20k), County Court at Law (≤$250k), District Court (>$250k), or Texas Business Court (Ch. 25A qualifying commercial/governance disputes)."}
                  </p>
                  <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                    <button type="button" className="chip chip-mini chip-on" onClick={() => { setMapStationId("S01"); setEduTab("map"); }}>
                      🗺️ Open Court Tier on Map
                    </button>
                  </div>
                </div>
              </div>
            ) : null}

            {slide === 1 ? (
              <div style={{ maxWidth: 740, margin: "0 auto", width: "100%" }}>
                <div style={{ fontSize: 12, color: "#d4a843", fontWeight: 800, letterSpacing: 1, marginBottom: 10 }}>
                  {isCriminal
                    ? "2 · FIRST 15 DAYS · DWI ALR TRAP & JAIL RELEASE CLOCKS (TRANSP. CODE § 724.041 · CCP ART. 17.151)"
                    : "2 · STATUTORY CLOCKS & LIMITATIONS TRAPS (CPRC CH. 16 · TRCP 99(b) · TRCP 4)"}
                </div>
                <div style={{ background: "rgba(31,58,95,0.48)", border: "1.5px solid rgba(212,168,67,0.55)", borderRadius: 14, padding: "24px 26px" }}>
                  <div style={{ fontSize: 21, fontWeight: 800, color: "#fff8e8", marginBottom: 10 }}>
                    {isCriminal
                      ? "15-Day DWI License Hearing Deadline & Art. 17.151 Release Timelines"
                      : "Strict Filing & Answer Windows — Never Guess a Deadline"}
                  </div>
                  <p style={{ fontSize: 14.5, color: "#e2e8f0", lineHeight: 1.55, margin: "0 0 12px" }}>
                    {isCriminal
                      ? "In a DWI arrest, Tex. Transp. Code § 724.041 gives you strictly 15 calendar days from notice to request a DPS ALR hearing before license suspension triggers on day 40. Under CCP Art. 17.151, defendants held without the State ready for trial have mandatory PR bond / bail-reduction clocks (90d Felony, 30d Class A, 15d Class B, 5d Class C)."
                      : "Texas sets 2-year limitations for most tort/DTPA/interference claims (CPRC § 16.003) and 4 years for contract, fraud, and fiduciary claims (§ 16.004). County/District Defendants must file an Answer by 10:00 a.m. on the Monday after 20 days from service (TRCP 99(b))."}
                  </p>
                  <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                    <button type="button" className="chip chip-mini chip-on" onClick={() => { setMapStationId("S03"); setEduTab("map"); }}>
                      🗺️ View Clock Rules on Map
                    </button>
                  </div>
                </div>
              </div>
            ) : null}

            {slide === 2 ? (
              <div style={{ maxWidth: 740, margin: "0 auto", width: "100%" }}>
                <div style={{ fontSize: 12, color: "#d4a843", fontWeight: 800, letterSpacing: 1, marginBottom: 10 }}>
                  {isCriminal
                    ? "3 · MICHAEL MORTON ACT DISCOVERY & EVIDENCE VAULT (CCP ART. 39.14)"
                    : "3 · EVIDENCE ADMISSIBILITY & PRIVACY (TRE 408 · TRE 803(6) / 902(10) · TRCP 21c)"}
                </div>
                <div style={{ background: "rgba(31,58,95,0.48)", border: "1.5px solid rgba(212,168,67,0.55)", borderRadius: 14, padding: "24px 26px" }}>
                  <div style={{ fontSize: 21, fontWeight: 800, color: "#fff8e8", marginBottom: 10 }}>
                    {isCriminal
                      ? "Right to Inspect Police Reports, Dash-Cam Video & Exculpatory Proof"
                      : "Documents in Your Binder Are Not Trial Evidence Until Admitted"}
                  </div>
                  <p style={{ fontSize: 14.5, color: "#e2e8f0", lineHeight: 1.55, margin: "0 0 12px" }}>
                    {isCriminal
                      ? "Under the Michael Morton Act (CCP Art. 39.14), the defense has the statutory right to inspect offense reports, officer notes, dash-cam/body-cam footage, lab calibration logs, and any exculpatory evidence (Art. 39.14(h)). Organize your defense timeline and witness proof in the Vault for counsel."
                      : "Keep settlement offers out of your damages ledger (TRE 408), scrub SSNs/bank numbers/minor names (TRCP 21c), and pair business records with a 14-day TRE 902(10) affidavit so they survive a hearsay objection at trial."}
                  </p>
                  <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                    <button type="button" className="chip chip-mini chip-on" onClick={() => setEduTab("rehearsal")}>
                      🎙️ Practice Offering Your Exhibits
                    </button>
                  </div>
                </div>
              </div>
            ) : null}

            {slide === 3 ? (
              <div style={{ maxWidth: 740, margin: "0 auto", width: "100%" }}>
                <div style={{ fontSize: 12, color: "#e8c46b", fontWeight: 800, letterSpacing: 1, marginBottom: 10 }}>
                  {isCriminal
                    ? "4 · RECORD CLEARING · EXPUNCTION (CCP CH. 55A) VS. NONDISCLOSURE (GOV'T CODE CH. 411)"
                    : "4 · SERVICE, DISCOVERY TRAPS & SUMMARY JUDGMENT (TRCP 103 · 194.2 · 198 · 166a)"}
                </div>
                <div style={{ background: "rgba(31,58,95,0.48)", border: "1.5px solid rgba(212,168,67,0.55)", borderRadius: 14, padding: "24px 26px" }}>
                  <div style={{ fontSize: 21, fontWeight: 800, color: "#fff8e8", marginBottom: 10 }}>
                    {isCriminal
                      ? "Destroying Eligible Arrest Records vs. Sealing Deferred Adjudication"
                      : "The 4 Procedural Traps That End Cases Before Trial"}
                  </div>
                  <p style={{ fontSize: 14.5, color: "#e2e8f0", lineHeight: 1.55, margin: "0 0 12px" }}>
                    {isCriminal
                      ? "Expunction (CCP Ch. 55A, eff. Jan 1, 2025) destroys arrest records after dismissal, acquittal, no-bill, or Class C deferred disposition (filed in District Court). Order of Nondisclosure (Gov't Code Ch. 411, Subch. E-1) seals eligible deferred adjudication or first-time misdemeanor/DWI records from public background checks."
                      : "Never serve your own Citation (TRCP 103). Exchange Initial Disclosures within 30 days after Answer (TRCP 194.2), never ignore Requests for Admission past 30 days (TRCP 198 deemed admitted), and file Summary Judgment responses at least 7 days before the hearing (TRCP 166a(c))."}
                  </p>
                  <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                    <button type="button" className="chip chip-mini chip-on" onClick={() => setEduTab("videos")}>
                      🎬 Watch Official Texas eFile Videos
                    </button>
                    <button type="button" className="chip chip-mini" onClick={() => setEduTab("map")}>
                      🗺️ Explore Full 15-Station Map
                    </button>
                  </div>
                </div>
              </div>
            ) : null}

            {/* Slide Progress Dots */}
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 10 }}>
              <div style={{ display: "flex", gap: 8 }}>
                {[0, 1, 2, 3].map((i) => (
                  <button
                    key={i}
                    type="button"
                    aria-label={`Slide ${i + 1}`}
                    onClick={() => setSlide(i)}
                    style={{
                      width: i === slide ? 34 : 12,
                      height: 8,
                      borderRadius: 99,
                      border: "none",
                      cursor: "pointer",
                      background: i <= slide ? "#d4a843" : "rgba(255,255,255,0.2)",
                      transition: "all 0.25s ease",
                    }}
                  />
                ))}
              </div>
              <span style={{ fontSize: 12, color: "#c9c0ae" }}>
                {paused ? "Paused · Switch tabs above anytime" : "Narrating Due Process Briefing…"}
              </span>
            </div>
          </div>
        ) : null}

        {/* ==================== ACT 2: LIVE CORE MATRIX OUTPUT SCREEN ==================== */}
        {props.mode === "matrix" ? (
          <div
            style={{
              minHeight: 360,
              padding: "22px 24px",
              background: "radial-gradient(circle at top right, rgba(42,74,120,0.34), rgba(11,15,24,0.98))",
            }}
          >
            {props.matrixStatus === "loading" ? (
              <div style={{ padding: "36px 12px", textAlign: "center" }}>
                <div style={{ fontSize: 13, color: "#d4a843", fontWeight: 700, letterSpacing: 1.1, marginBottom: 18 }}>
                  MAPPING YOUR RAW STORY TO THE TEXAS JUDICIAL MATRIX…
                </div>
                <div style={{ display: "grid", gridTemplateColumns: "repeat(4, minmax(0, 1fr))", gap: 12 }}>
                  {[
                    { icon: "👥", label: "Parties" },
                    { icon: "⚖️", label: "Typed Facts & Ledger" },
                    { icon: "⏰", label: "Texas Clocks & Claims" },
                    { icon: "📂", label: "Organized Binder" },
                  ].map((item, i) => (
                    <div
                      key={item.label}
                      style={{
                        background: i === pulseStep ? "rgba(212,168,67,0.22)" : "rgba(255,255,255,0.05)",
                        border: i === pulseStep ? "1px solid #d4a843" : "1px solid rgba(255,255,255,0.12)",
                        borderRadius: 10,
                        padding: "18px 10px",
                        transition: "all 0.25s ease",
                      }}
                    >
                      <div style={{ fontSize: 28, marginBottom: 6 }}>{item.icon}</div>
                      <div style={{ fontSize: 13, fontWeight: 600 }}>{item.label}</div>
                    </div>
                  ))}
                </div>
              </div>
            ) : matrix ? (
              <div>
                <div style={{ display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: 12 }}>
                  {/* Matrix Panel 1: Track & Parties */}
                  <div style={{ background: "rgba(255,255,255,0.05)", border: "1px solid rgba(212,168,67,0.4)", borderRadius: 10, padding: 14 }}>
                    <div style={{ fontSize: 11, color: "#d4a843", fontWeight: 700, marginBottom: 6 }}>
                      TRACK &amp; PARTIES · {matrix.recommended_form}
                    </div>
                    <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                      {parties.length ? (
                        parties.map((p) => (
                          <span key={p.id} className="chip chip-mini chip-on">
                            {p.side.toUpperCase()}: {p.name}
                          </span>
                        ))
                      ) : (
                        <span className="hint">No party names heard yet — add on Desk PC.</span>
                      )}
                    </div>
                  </div>

                  {/* Matrix Panel 2: Facts & Damages Ledger / Family Support Summary */}
                  <div style={{ background: "rgba(255,255,255,0.05)", border: "1px solid rgba(212,168,67,0.4)", borderRadius: 10, padding: 14 }}>
                    <div style={{ fontSize: 11, color: "#d4a843", fontWeight: 700, marginBottom: 6 }}>
                      {isFamily
                        ? "TYPED FACTS & FAMILY SUMMARY"
                        : isEviction
                          ? "TYPED FACTS & HOUSING TIMELINE (TRCP 510)"
                          : "TYPED FACTS & DAMAGES LEDGER"}
                    </div>
                    <div style={{ fontSize: 14, fontWeight: 600 }}>
                      {isFamily
                        ? `${matrix.facts_count} Core Family Facts Confirmed`
                        : isEviction
                          ? `${matrix.facts_count} Core Housing / Lease Facts Confirmed`
                          : `${matrix.facts_count} Core Facts · ${fmtMoney(matrix.claimed_total)} Claimed`}
                    </div>
                    <div style={{ fontSize: 12, color: "#c9d4e3", marginTop: 4 }}>
                      {matrix.offers_isolated > 0
                        ? `✓ ${matrix.offers_isolated} settlement offer isolated from pleadings (TRE 408)`
                        : "✓ Clean factual timeline ready for confirmation"}
                    </div>
                  </div>

                  {/* Matrix Panel 3: Candidate Claims & Pre-Suit Clocks */}
                  <div style={{ background: "rgba(255,255,255,0.05)", border: "1px solid rgba(212,168,67,0.4)", borderRadius: 10, padding: 14 }}>
                    <div style={{ fontSize: 11, color: "#d4a843", fontWeight: 700, marginBottom: 6 }}>
                      TEXAS CLOCKS &amp; NEUTRAL RULE OPTIONS (S03)
                    </div>
                    <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                      {matrix.candidate_claims.map((c) => (
                        <span key={c.id} className={"chip chip-mini" + (c.decision === "applies" ? " chip-on" : "")}>
                          {c.decision === "applies" ? "✓ " : "○ "}{c.label}
                        </span>
                      ))}
                      {matrix.candidate_notices.map((n) => (
                        <span key={n.id} className={"chip chip-mini" + (n.decision === "applies" ? " chip-on" : "")}>
                          {n.decision === "applies" ? "✓ " : "○ "}{n.label}
                        </span>
                      ))}
                      {!matrix.candidate_claims.length && !matrix.candidate_notices.length ? (
                        <span className="hint">Open Wall Clock (S03) to confirm dates.</span>
                      ) : null}
                    </div>
                  </div>

                  {/* Matrix Panel 4: Organized Evidence Binder Slots */}
                  <div style={{ background: "rgba(255,255,255,0.05)", border: "1px solid rgba(212,168,67,0.4)", borderRadius: 10, padding: 14 }}>
                    <div style={{ fontSize: 11, color: "#d4a843", fontWeight: 700, marginBottom: 6 }}>
                      ORGANIZED EVIDENCE BINDER SLOTS (S04)
                    </div>
                    <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                      {matrix.binder_slots.length ? (
                        matrix.binder_slots.map((slot) => (
                          <span key={slot.id} className={"chip chip-mini" + (slot.uploaded ? " chip-on" : "")}>
                            {slot.uploaded ? "✓ " : "☐ "}{slot.label}
                          </span>
                        ))
                      ) : (
                        <span className="hint">Binder ready for receipts, photos, or video (up to 500 MB).</span>
                      )}
                    </div>
                  </div>
                </div>

                {/* Action Row from Core Matrix Screen */}
                <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", gap: 8, marginTop: 16 }}>
                  <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
                    <button type="button" className="chip" onClick={() => props.onJumpStation?.("S03")}>
                      📅 Wall Calendar (S03)
                    </button>
                    <button type="button" className="chip" onClick={() => props.onJumpStation?.("S04")}>
                      📂 Evidence Binder (S04)
                    </button>
                  </div>
                  <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
                    <button type="button" className="chip" onClick={() => props.onJumpDeskTab?.("story")}>
                      ✓ Review Cards on Desk PC
                    </button>
                    <button type="button" className="tap tap-go" onClick={() => props.onJumpDeskTab?.("preflight")}>
                      🔍 Go to Pre-Flight &amp; Support Docs →
                    </button>
                  </div>
                </div>
              </div>
            ) : null}
          </div>
        ) : null}
      </div>
    </div>
  );
}
