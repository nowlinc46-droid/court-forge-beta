import { useEffect, useState } from "react";
import { api, ApiError, type PipelineData } from "../api";
import { CLOSED } from "../map";
import { useUi } from "../store";
import { EFileWorkbench } from "../stations/EFileWorkbench";
import { MunicipalTicketWorkbench } from "../stations/MunicipalTicketWorkbench";
import { MyClerkKiosk } from "../stations/MyClerkKiosk";
import { S04Vault } from "../stations/S04/S04Vault";
import { StationPanel } from "../stations/StationPanel";
import { WallCalendarModal } from "../stations/WallCalendarModal";

/** Plain-English End-to-End Stage definitions (zero internal S-codes shown to users). */
const PLAIN_STAGES: { id: string; num: number; label: string; roomHint: string }[] = [
  { id: "S01", num: 1, label: "Check-In & Story", roomHint: "Intake Desk" },
  { id: "S03", num: 2, label: "Clocks & Deadlines", roomHint: "Wall Calendar" },
  { id: "S04", num: 3, label: "Evidence Vault", roomHint: "Evidence Vault" },
  { id: "S05", num: 4, label: "Law Library", roomHint: "Law Library" },
  { id: "S06", num: 5, label: "Drafting & Motions", roomHint: "Drafting Table" },
  { id: "S08", num: 6, label: "eFile & Submit", roomHint: "Clerk's Window" },
  { id: "S09", num: 7, label: "Service & Return", roomHint: "Service Desk" },
  { id: "S10", num: 8, label: "Answer / Default", roomHint: "Clerk's Docket" },
  { id: "S11", num: 9, label: "Disclosures & Discovery", roomHint: "Courtroom Wing" },
  { id: "S12", num: 10, label: "Mediation & Trial", roomHint: "Courtroom" },
  { id: "S15", num: 11, label: "Resolution & Exit", roomHint: "Exit Doors" },
];

function mapViewingToStage(viewing: string): string {
  if (viewing === "S02") return "S01";
  if (viewing === "S07") return "S06";
  if (viewing === "S13" || viewing === "S14") return "S12";
  return viewing || "S01";
}

export function GuideStageShell(props: {
  canMove: (evt?: string) => boolean;
  onGate: (passed: boolean) => void;
  onSynced: (station: string) => void;
  onOpenBinder: () => void;
  onOpenGuideDrawer: () => void;
}) {
  const { caseData, viewing, view, gateTick, isDev, setCase, bumpGate } = useUi();
  const [pipeline, setPipeline] = useState<PipelineData | null>(null);
  const [quickQ, setQuickQ] = useState("");
  const [quickAns, setQuickAns] = useState("");
  const [quickBusy, setQuickBusy] = useState(false);

  const id = caseData?.id || "";
  const isMunicipal = (caseData?.track || "civil") === "municipal";
  const activeStageKey = mapViewingToStage(viewing);

  useEffect(() => {
    if (!id || isMunicipal) return;
    api.getPipeline(id).then(setPipeline).catch(() => null);
  }, [id, isMunicipal, gateTick, viewing]);

  if (!caseData) return null;

  const trackTitle =
    caseData.track === "eviction"
      ? "Texas Housing & Evictions Guide"
      : caseData.track === "family"
        ? "Texas Family & Custody Guide"
        : caseData.track === "municipal"
          ? "Free Texas Traffic Ticket Guide"
          : caseData.track === "criminal"
            ? "Texas Criminal Prep Guide"
            : "Texas Civil & Small Claims Guide";

  const statusFor = (sid: string): "done" | "current" | "locked" => {
    if (caseData.unlocked.includes(sid)) {
      if (sid === activeStageKey) return "current";
      const curIdx = PLAIN_STAGES.findIndex((x) => x.id === mapViewingToStage(caseData.current_station));
      const thisIdx = PLAIN_STAGES.findIndex((x) => x.id === sid);
      return thisIdx >= 0 && curIdx > thisIdx ? "done" : "current";
    }
    return "locked";
  };

  const askQuickGuide = async () => {
    const clean = quickQ.trim();
    if (!clean || quickBusy) return;
    setQuickBusy(true);
    setQuickAns("");
    try {
      const res = await api.askAssistant(
        id,
        viewing || "S01",
        clean,
        [],
        "flash",
        isDev,
        typeof window !== "undefined" ? window.location.href : "",
      );
      setQuickAns(res.answer);
      setQuickQ("");
    } catch (e) {
      setQuickAns(e instanceof ApiError ? e.message : "Could not reach your Courthouse Guide right now.");
    } finally {
      setQuickBusy(false);
    }
  };

  return (
    <div
      role="region"
      aria-label="Courthouse Guide Stage"
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 70,
        pointerEvents: "none",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: "56px 14px 18px",
      }}
    >
      <div
        style={{
          pointerEvents: "auto",
          width: "min(860px, 96vw)",
          maxHeight: "calc(100vh - 76px)",
          overflowY: "auto",
          background: "rgba(15, 22, 36, 0.94)",
          backdropFilter: "blur(10px)",
          border: "1.5px solid rgba(212, 168, 67, 0.65)",
          borderRadius: 16,
          boxShadow: "0 24px 70px rgba(0,0,0,0.72)",
          color: "#f4efe4",
          display: "flex",
          flexDirection: "column",
        }}
      >
        {/* Top Guide Header */}
        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 8,
            padding: "11px 16px",
            background: isMunicipal
              ? "linear-gradient(90deg, #14362a, #1f3350)"
              : "linear-gradient(90deg, #1f3350, #2c2117)",
            borderBottom: "1px solid rgba(212, 168, 67, 0.42)",
            position: "sticky",
            top: 0,
            zIndex: 6,
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <span style={{ fontSize: 18 }}>{isMunicipal ? "🚦" : "⚖️"}</span>
            <div>
              <div style={{ fontSize: 12.5, fontWeight: 800, color: isMunicipal ? "#6ee7b7" : "#f2c14e", letterSpacing: 0.5 }}>
                {trackTitle.toUpperCase()}
              </div>
              <div style={{ fontSize: 11, color: "#cbd5e1" }}>
                {isMunicipal
                  ? "End-to-End Free Resolution · 100% Free ($0)"
                  : `${PLAIN_STAGES.find((x) => x.id === activeStageKey)?.label || "Case Workspace"} · Backdrop: ${PLAIN_STAGES.find((x) => x.id === activeStageKey)?.roomHint || "Courthouse"}`}
              </div>
            </div>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
            <button type="button" className="chip chip-mini" onClick={props.onOpenGuideDrawer}>
              🧭 Guide &amp; {isDev ? "🛠️ Dev" : "Roadmap"}
            </button>
          </div>
        </div>

        {/* End-to-End Plain-English Station Stepper (No S-codes, No Free-Roam Needed) */}
        {!isMunicipal ? (
          <div
            style={{
              display: "flex",
              gap: 6,
              overflowX: "auto",
              padding: "9px 14px",
              borderBottom: "1px solid rgba(148,163,184,0.18)",
              background: "rgba(10, 16, 29, 0.65)",
            }}
          >
            {PLAIN_STAGES.map((st) => {
              const state = statusFor(st.id);
              const isCurrent = st.id === activeStageKey;
              const unlocked = caseData.unlocked.includes(st.id);
              const pipeMatch = pipeline?.stages.find((p) => p.target === st.id);
              const done = pipeMatch?.status === "done" || state === "done";
              return (
                <button
                  key={st.id}
                  type="button"
                  title={unlocked ? `Open ${st.label}` : `${st.label} unlocks after earlier steps are confirmed`}
                  onClick={() => {
                    if (unlocked || isDev) view(st.id);
                  }}
                  style={{
                    flexShrink: 0,
                    padding: "5px 10px",
                    borderRadius: 999,
                    fontSize: 11.5,
                    fontWeight: isCurrent ? 800 : 600,
                    cursor: unlocked || isDev ? "pointer" : "not-allowed",
                    opacity: unlocked || isDev ? 1 : 0.55,
                    background: isCurrent
                      ? "rgba(242, 193, 78, 0.22)"
                      : done
                        ? "rgba(34, 197, 94, 0.16)"
                        : "rgba(255,255,255,0.05)",
                    border: isCurrent
                      ? "1.5px solid #f2c14e"
                      : done
                        ? "1px solid rgba(74,222,128,0.45)"
                        : "1px solid rgba(148,163,184,0.22)",
                    color: isCurrent ? "#fde68a" : done ? "#86efac" : "#cbd5e1",
                  }}
                >
                  {done ? "✓ " : !unlocked ? "🔒 " : ""}
                  {st.num}. {st.label}
                </button>
              );
            })}
          </div>
        ) : null}

        {/* Active Station Embedded Inside Guide Dialogue */}
        <div style={{ padding: "14px 18px", display: "flex", flexDirection: "column", gap: 12 }}>
          {isMunicipal ? (
            <MunicipalTicketWorkbench />
          ) : viewing === "S01" ? (
            <MyClerkKiosk
              embedded
              onClose={() => {}}
              onNextStep={() => view("S03")}
              onJumpStation={(sid) => view(sid)}
            />
          ) : viewing === "S03" ? (
            <WallCalendarModal
              embedded
              onClose={() => {}}
              onNextStep={() => view("S04")}
            />
          ) : viewing === "S04" ? (
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              <S04Vault locked={false} />
              <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                <button type="button" className="chip chip-mini chip-on" onClick={props.onOpenBinder}>
                  📘 Compile Interactive Case Binder (.pdf)
                </button>
                <button type="button" className="tap tap-go" onClick={() => view("S05")}>
                  Continue to Law Library →
                </button>
              </div>
            </div>
          ) : viewing === "S02" || viewing === "S08" ? (
            <EFileWorkbench
              initialTab={viewing === "S08" ? "submit" : "preflight"}
              onOpenKiosk={() => view("S01")}
              onNextStep={() => view("S09")}
            />
          ) : (
            <StationPanel
              embedded
              canMove={props.canMove}
              onGate={props.onGate}
              onSynced={(st) => {
                props.onSynced(st);
                if (st !== CLOSED) view(st);
                bumpGate();
              }}
            />
          )}

          {/* Compact Inline Guide Question Bar */}
          <div
            style={{
              marginTop: 4,
              padding: "9px 11px",
              borderRadius: 10,
              background: "rgba(10, 16, 29, 0.72)",
              border: "1px solid rgba(148,163,184,0.22)",
              display: "flex",
              flexDirection: "column",
              gap: 6,
            }}
          >
            <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
              <input
                type="text"
                data-optional-edit="true"
                value={quickQ}
                onChange={(e) => setQuickQ(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    e.preventDefault();
                    void askQuickGuide();
                  }
                }}
                placeholder={isDev ? "Ask Guide or Dev Co-Pilot about this step…" : "Ask your Courthouse Guide a question about this step…"}
                style={{
                  flex: 1,
                  minWidth: 0,
                  padding: "7px 10px",
                  borderRadius: 7,
                  border: "1px solid rgba(148,163,184,0.3)",
                  background: "#0f172a",
                  color: "#f8fafc",
                  fontSize: 12,
                }}
              />
              <button
                type="button"
                className="chip chip-mini chip-on"
                disabled={quickBusy}
                onClick={() => void askQuickGuide()}
              >
                {quickBusy ? "Thinking…" : "Ask Guide"}
              </button>
              {isDev ? (
                <button
                  type="button"
                  className="chip chip-mini"
                  onClick={async () => {
                    const updated = await api.getCase(id).catch(() => null);
                    if (updated) setCase(updated);
                    bumpGate();
                  }}
                >
                  ↻ Sync
                </button>
              ) : null}
            </div>
            {quickAns ? (
              <div style={{ fontSize: 12, color: "#e2e8f0", lineHeight: 1.45, whiteSpace: "pre-wrap" }}>
                {quickAns}
              </div>
            ) : null}
          </div>
        </div>
      </div>
    </div>
  );
}
