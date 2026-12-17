import { useEffect, useRef, useState } from "react";
import type { S02Data } from "../api";
import { canSpeak, speak, stopSpeaking } from "../edu/speak";
import { useUi } from "../store";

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
  const [slide, setSlide] = useState(0);
  const [paused, setPaused] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [pulseStep, setPulseStep] = useState(0);
  const [rolledIn, setRolledIn] = useState(false);
  const doneRef = useRef(false);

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
      : [
        isDef
          ? "Welcome to the Law Library and Workspace. You chose the Defendant track. Here is the five-step Texas workflow from your story to filing at the Clerk's Office."
          : "Welcome to the Law Library and Workspace. You chose the Plaintiff track. Here is the five-step Texas workflow from your story to filing at the Clerk's Office.",
        "Next, at the Desk Computer, simply speak your story in your own words or drop the papers you have. Minimal typing — just tell who is involved, what happened, when, and how much.",
        "CourtForge: pro se first — organize your case and pre-flight your filing. Our mission is simple: give everyday Texans both complete case organization and eFileTexas pre-flight verification as equal partners, at an unbeatable price.",
        "Required Texas notice under Texas Government Code section 81 point 101: CourtForge is self-help legal software and is not a substitute for the advice of an attorney. Built-in guardrails keep you in control — blank fillable forms, privacy redaction checks, and side-by-side eFile pre-flight — so you produce a clean, self-established, file-ready output.",
      ];

  // Auto-narrate each slide & advance smoothly to the next slide (or straight into Desk PC after slide 4)
  useEffect(() => {
    if (props.mode !== "slideshow" || paused) return;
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
  }, [props.mode, slide, paused, props.alreadyDone]);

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
            padding: "10px 16px",
            background: "linear-gradient(90deg, #1f3350, #2c2117)",
            borderBottom: "1px solid rgba(212,168,67,0.45)",
          }}
        >
          <span style={{ fontSize: 12, letterSpacing: 1.2, color: "#e8c46b", fontWeight: 700 }}>
            {props.mode === "matrix"
              ? `CORE MATRIX OUTPUT · ${trackLabel}`
              : isDueProcess
                ? `LAW LIBRARY PROJECTION SCREEN · TEXAS DUE PROCESS · SLIDE ${slide + 1} / 4`
                : `LAW LIBRARY SLIDESHOW · ${trackLabel} · SLIDE ${slide + 1} / 4`}
          </span>
          <div style={{ display: "flex", gap: 8 }}>
            {props.mode === "slideshow" ? (
              <>
                <button type="button" className="chip chip-mini" onClick={() => setPaused((p) => !p)}>
                  {paused ? "▶ Play" : "⏸ Pause"}
                </button>
                <button type="button" className="chip chip-mini" onClick={narrateSlides}>
                  {speaking ? "⏹ Mute" : "🔊 Audio"}
                </button>
                <button type="button" className="chip chip-mini chip-on" onClick={finishSlideshow}>
                  Skip →
                </button>
              </>
            ) : null}
            {(props.mode === "matrix" && props.matrixStatus === "ready") || (props.alreadyDone && props.onDismiss) ? (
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

        {/* ==================== ACT 1: AUTO-PLAYING 4-SLIDE VISUAL SLIDESHOW ==================== */}
        {props.mode === "slideshow" && isDueProcess ? (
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
        ) : props.mode === "slideshow" ? (
          <div
            style={{
              flex: 1,
              minHeight: 360,
              padding: "42px min(7vw, 72px) 28px",
              background: "radial-gradient(circle at top right, rgba(42,74,120,0.38), rgba(11,15,24,0.99))",
              display: "flex",
              flexDirection: "column",
              justifyContent: "space-between",
              gap: 24,
            }}
          >
            {slide === 0 ? (
              <div>
                <div style={{ fontSize: 12, color: "#d4a843", fontWeight: 700, letterSpacing: 1, marginBottom: 14 }}>
                  1 · BY-THE-BOOK TEXAS WORKFLOW
                </div>
                <div style={{ display: "grid", gridTemplateColumns: "repeat(5, minmax(0, 1fr))", gap: 10 }}>
                  {[
                    { icon: "📄", label: isDef ? "Answer Track" : "Petition Track" },
                    { icon: "🎙️", label: "Tell Your Story" },
                    { icon: "📂", label: "Organized Binder" },
                    { icon: "🔍", label: "eFile Pre-Flight" },
                    { icon: "🏛️", label: "Clerk Filing" },
                  ].map((node, i) => (
                    <div
                      key={node.label}
                      style={{
                        background: "rgba(212,168,67,0.12)",
                        border: "1px solid rgba(212,168,67,0.5)",
                        borderRadius: 10,
                        padding: "18px 8px",
                        textAlign: "center",
                      }}
                    >
                      <div style={{ fontSize: 30, marginBottom: 8 }}>{node.icon}</div>
                      <div style={{ fontSize: 11, color: "#d4a843", fontWeight: 700 }}>STEP {i + 1}</div>
                      <div style={{ fontSize: 13, fontWeight: 600, marginTop: 4 }}>{node.label}</div>
                    </div>
                  ))}
                </div>
              </div>
            ) : null}

            {slide === 1 ? (
              <div>
                <div style={{ fontSize: 12, color: "#d4a843", fontWeight: 700, letterSpacing: 1, marginBottom: 18 }}>
                  2 · TELL YOUR STORY (MINIMAL TYPING)
                </div>
                <div
                  style={{
                    maxWidth: 520,
                    margin: "0 auto",
                    background: "rgba(31,58,95,0.48)",
                    border: "1px solid rgba(212,168,67,0.55)",
                    borderRadius: 14,
                    padding: "32px 28px",
                    textAlign: "center",
                  }}
                >
                  <div style={{ fontSize: 44, marginBottom: 12 }}>🎙️ · 📎</div>
                  <div style={{ fontSize: 20, fontWeight: 700, color: "#fff8e8" }}>Speak Your Story or Drop Papers</div>
                  <div style={{ fontSize: 14, color: "#d5deec", marginTop: 10 }}>
                    Who is involved · What happened · Key dates · Dollar amounts
                  </div>
                </div>
              </div>
            ) : null}

            {slide === 2 ? (
              <div>
                <div style={{ fontSize: 12, color: "#d4a843", fontWeight: 700, letterSpacing: 1.2, marginBottom: 10 }}>
                  3 · COURTFORGE — MOTTO, MISSION &amp; FEATURES
                </div>
                <div
                  style={{
                    background: "rgba(31,58,95,0.42)",
                    border: "1px solid rgba(212,168,67,0.55)",
                    borderRadius: 12,
                    padding: "16px 20px",
                    marginBottom: 14,
                  }}
                >
                  <div style={{ fontSize: 19, fontWeight: 700, color: "#fff8e8" }}>
                    &ldquo;Pro Se First. Organize Your Case. Pre-Flight Your Filing.&rdquo;
                  </div>
                  <div style={{ fontSize: 13.5, color: "#d5deec", marginTop: 6, lineHeight: 1.45 }}>
                    <b>Mission:</b> Give everyday Texans <b>both</b> complete case organization (timeline, deadlines &amp; claim-to-proof binder) and real eFileTexas pre-flight verification as equal partners — built pro se first at an unbeatable price.
                  </div>
                </div>
                <div style={{ display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: 10 }}>
                  {[
                    "✓ Clean 1–2 Page Fillable Texas Court Forms",
                    "✓ Side-by-Side eFileTexas Rejection Pre-Flight",
                    "✓ Voice-First Raw Story Intake (Minimal Typing)",
                    "✓ Automated Texas Deadlines & Pre-Suit Clocks",
                    "✓ 500 MB Organized Evidence & Video Binder",
                    "✓ Gated Supporting Docs, Service & Courtroom Prep",
                  ].map((item) => (
                    <div
                      key={item}
                      style={{
                        background: "rgba(95,174,110,0.14)",
                        border: "1px solid rgba(95,174,110,0.5)",
                        borderRadius: 10,
                        padding: "12px 14px",
                        fontSize: 13.5,
                        fontWeight: 600,
                      }}
                    >
                      {item}
                    </div>
                  ))}
                </div>
              </div>
            ) : null}

            {slide === 3 ? (
              <div>
                <div style={{ fontSize: 12, color: "#e8c46b", fontWeight: 700, letterSpacing: 1.2, marginBottom: 12 }}>
                  4 · ROLE, DUTY &amp; QUALITY GUARDRAILS (TEX. GOV&apos;T CODE § 81.101(c))
                </div>
                {/* Part 1: Conspicuous Required Texas Legal Software Notice */}
                <div
                  style={{
                    background: "rgba(180,58,58,0.16)",
                    border: "1.5px solid rgba(224,108,108,0.65)",
                    borderRadius: 12,
                    padding: "16px 20px",
                    marginBottom: 14,
                  }}
                >
                  <div style={{ fontSize: 12, fontWeight: 700, letterSpacing: 0.8, color: "#ffb4b4", marginBottom: 6 }}>
                    REQUIRED TEXAS LEGAL SOFTWARE NOTICE
                  </div>
                  <div style={{ fontSize: 15, fontWeight: 700, color: "#fff8e8", lineHeight: 1.45 }}>
                    CourtForge is self-help legal software and is NOT a substitute for the advice of an attorney.
                  </div>
                  <div style={{ fontSize: 13, color: "#e5d8d0", marginTop: 6, lineHeight: 1.45 }}>
                    <b>Your Duty:</b> You decide which Texas rules apply, fill and sign your own forms, and submit your own filings through eFileTexas.
                  </div>
                </div>
                {/* Part 2: Brief Statement on Guardrails for Self-Established File-Ready Output */}
                <div style={{ display: "grid", gridTemplateColumns: "repeat(3, minmax(0, 1fr))", gap: 10 }}>
                  {[
                    { title: "🛡️ Blank Fillable Forms", sub: "You author & sign your own 1–2 page Texas PDF (TRCP 57)" },
                    { title: "🔍 eFile Pre-Flight Checks", sub: "Verifies searchable Letter PDF, TRCP 21c privacy & signature" },
                    { title: "⚖️ Clean Self-Established Output", sub: "Offers isolated (TRE 408) & neutral rule checks for clerk-ready filing" },
                  ].map((item) => (
                    <div
                      key={item.title}
                      style={{
                        background: "rgba(95,174,110,0.13)",
                        border: "1px solid rgba(95,174,110,0.48)",
                        borderRadius: 10,
                        padding: "14px 12px",
                        textAlign: "center",
                      }}
                    >
                      <div style={{ fontSize: 14, fontWeight: 700, color: "#d8f5de" }}>{item.title}</div>
                      <div style={{ fontSize: 12, color: "#dfd8c8", marginTop: 6, lineHeight: 1.4 }}>{item.sub}</div>
                    </div>
                  ))}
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
                {paused ? "Paused" : "Opening Wall Calendar automatically…"}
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

                  {/* Matrix Panel 2: Facts & Damages Ledger */}
                  <div style={{ background: "rgba(255,255,255,0.05)", border: "1px solid rgba(212,168,67,0.4)", borderRadius: 10, padding: 14 }}>
                    <div style={{ fontSize: 11, color: "#d4a843", fontWeight: 700, marginBottom: 6 }}>
                      TYPED FACTS &amp; DAMAGES LEDGER
                    </div>
                    <div style={{ fontSize: 14, fontWeight: 600 }}>
                      {matrix.facts_count} Core Facts · {fmtMoney(matrix.claimed_total)} Claimed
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
