import { useEffect, useState } from "react";
import { api, type PipelineData, type PipelineStage } from "../api";
import { COURTHOUSE_ROOMS } from "../map";
import { useUi } from "../store";

/**
 * Unified Bottom Case Progress Rail (replaces the old stacked double bottom bar):
 * - Live completion bar (X/7 Stages Ready) + 1-tap "Next ->" jump button
 * - Compact "🏛️ Rooms" popover for 3D room navigation
 * - 7 document-driven stage pills + 📚 Law Library + ⚖️ Motions
 */
export function CasePipelineBar(props: {
  onSelectStage: (stage: PipelineStage) => void;
  onSelectRoom?: (roomId: string) => void;
}) {
  const { caseData, gateTick, viewing } = useUi();
  const [data, setData] = useState<PipelineData | null>(null);
  const [showTriggers, setShowTriggers] = useState(false);
  const [showRooms, setShowRooms] = useState(false);

  useEffect(() => {
    if (!caseData) return;
    api.getPipeline(caseData.id).then(setData).catch(() => null);
  }, [caseData?.id, caseData?.current_station, caseData?.posture, caseData?.cause_number, gateTick]);

  if (!caseData || !data) return null;

  const triggeredCount = data.motion_triggers.filter((m) => m.status === "triggered").length;
  const doneCount = data.stages.filter((s) => s.status === "done").length;
  const totalCount = Math.max(1, data.stages.length);
  const pct = Math.round((doneCount / totalCount) * 100);
  const nextStage = data.stages.find((s) => s.status === "current") ?? data.stages.find((s) => s.status !== "done");

  return (
    <div
      style={{
        position: "absolute",
        left: "50%",
        bottom: 14,
        transform: "translateX(-50%)",
        zIndex: 25,
        width: "min(1020px, 96vw)",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: 6,
        pointerEvents: "none",
      }}
    >
      {showRooms && props.onSelectRoom ? (
        <div
          style={{
            pointerEvents: "auto",
            display: "flex",
            flexWrap: "wrap",
            alignItems: "center",
            gap: 6,
            padding: "8px 12px",
            borderRadius: 12,
            background: "rgba(15, 22, 34, 0.96)",
            border: "1px solid rgba(212,168,67,0.55)",
            boxShadow: "0 12px 30px rgba(0,0,0,0.6)",
          }}
        >
          <span style={{ fontSize: 11, fontWeight: 700, color: "#e8c46b", marginRight: 4 }}>🏛️ JUMP TO 3D ROOM:</span>
          {COURTHOUSE_ROOMS.map((room, idx) => (
            <button
              key={room.id}
              type="button"
              className="chip chip-mini"
              onClick={() => {
                setShowRooms(false);
                props.onSelectRoom?.(room.id);
              }}
            >
              {idx + 1} · {room.name}
            </button>
          ))}
          <button type="button" className="chip chip-mini" onClick={() => setShowRooms(false)}>
            ✕
          </button>
        </div>
      ) : null}
      {showTriggers ? (
        <div
          style={{
            pointerEvents: "auto",
            width: "min(680px, 92vw)",
            padding: "12px 14px",
            borderRadius: 12,
            background: "rgba(18, 24, 36, 0.96)",
            border: "1px solid rgba(212,168,67,0.55)",
            boxShadow: "0 14px 36px rgba(0,0,0,0.65)",
            color: "#f4efe4",
            display: "flex",
            flexDirection: "column",
            gap: 8,
          }}
        >
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
            <b style={{ fontSize: 12.5, color: "#f2c14e", letterSpacing: 0.6 }}>
              ⚖️ PROCEDURAL MOTION TRIGGERS (NON-UPL · STAGE CHECK ONLY)
            </b>
            <button type="button" className="chip chip-mini" onClick={() => setShowTriggers(false)}>
              ✕ Close
            </button>
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
            {data.motion_triggers.map((m) => {
              const on = m.status === "triggered";
              return (
                <div
                  key={m.id}
                  style={{
                    display: "flex",
                    alignItems: "flex-start",
                    justifyContent: "space-between",
                    gap: 10,
                    padding: "7px 10px",
                    borderRadius: 8,
                    background: on ? "rgba(34,197,94,0.12)" : "rgba(255,255,255,0.04)",
                    border: on ? "1px solid rgba(74,222,128,0.45)" : "1px solid rgba(255,255,255,0.1)",
                    fontSize: 12.5,
                  }}
                >
                  <div>
                    <b>{m.title}</b>{" "}
                    <span style={{ fontSize: 11, color: "#cbd5e1" }}>({m.rule})</span>
                    <div style={{ fontSize: 11.5, color: "#cbd5e1", marginTop: 2 }}>{m.reason}</div>
                  </div>
                  <span
                    style={{
                      flexShrink: 0,
                      fontSize: 11,
                      fontWeight: 700,
                      padding: "2px 8px",
                      borderRadius: 999,
                      background: on ? "rgba(34,197,94,0.22)" : "rgba(148,163,184,0.16)",
                      color: on ? "#86efac" : "#cbd5e1",
                    }}
                  >
                    {on ? "✓ Matches Stage" : "Not Triggered"}
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      ) : null}

      {/* Live Case Progress Strip (Trackability Bar + 1-Tap Next Action) */}
      <div
        style={{
          pointerEvents: "auto",
          display: "flex",
          flexWrap: "wrap",
          alignItems: "center",
          justifyContent: "center",
          gap: 10,
          padding: "5px 12px",
          borderRadius: 999,
          background: "rgba(13, 19, 30, 0.9)",
          border: "1px solid rgba(212,168,67,0.38)",
          boxShadow: "0 6px 20px rgba(0,0,0,0.45)",
          fontSize: 11,
          color: "#e2e8f0",
          fontVariantNumeric: "tabular-nums",
        }}
      >
        <span style={{ fontWeight: 700, color: "#f2c14e" }}>
          {doneCount}/{totalCount} Ready ({pct}%)
        </span>
        <div style={{ width: 92, height: 6, borderRadius: 99, background: "rgba(255,255,255,0.12)", overflow: "hidden" }}>
          <div
            style={{
              width: `${pct}%`,
              height: "100%",
              background: pct === 100 ? "#22c55e" : "linear-gradient(90deg, #d4a843, #22c55e)",
              transition: "width 0.3s ease",
            }}
          />
        </div>
        {nextStage ? (
          <button
            type="button"
            onClick={() => props.onSelectStage(nextStage)}
            style={{
              background: "rgba(212,168,67,0.18)",
              border: "1px solid rgba(242,193,78,0.65)",
              color: "#fef3c7",
              borderRadius: 999,
              padding: "2px 9px",
              fontSize: 11,
              fontWeight: 700,
              cursor: "pointer",
            }}
          >
            Next: {nextStage.num} · {nextStage.label} →
          </button>
        ) : (
          <span style={{ color: "#86efac", fontWeight: 700 }}>✓ All Stages On File</span>
        )}
        {props.onSelectRoom ? (
          <button
            type="button"
            onClick={() => {
              setShowTriggers(false);
              setShowRooms((v) => !v);
            }}
            style={{
              background: showRooms ? "rgba(59,130,246,0.22)" : "rgba(255,255,255,0.06)",
              border: "1px solid rgba(148,163,184,0.3)",
              color: "#cbd5e1",
              borderRadius: 999,
              padding: "2px 8px",
              fontSize: 10.5,
              fontWeight: 600,
              cursor: "pointer",
            }}
          >
            🏛️ Rooms
          </button>
        ) : null}
      </div>

      <nav
        aria-label={((caseData as { jurisdiction?: string })?.jurisdiction || "TX").toUpperCase() === "BC" ? "BC Case Pipeline" : "Texas Case Pipeline"}
        style={{
          pointerEvents: "auto",
          display: "flex",
          flexWrap: "wrap",
          alignItems: "center",
          justifyContent: "center",
          gap: 6,
          padding: "7px 10px",
          borderRadius: 999,
          background: "rgba(18, 24, 36, 0.92)",
          border: "1px solid rgba(255,255,255,0.18)",
          boxShadow: "0 10px 28px rgba(0,0,0,0.55)",
          backdropFilter: "blur(6px)",
        }}
      >
        {data.stages.map((st) => {
          const isViewing =
            (st.target === viewing) ||
            (st.id === "courtroom" && ["S11", "S12", "S13", "S14", "S15"].includes(viewing));
          const dotColor =
            st.status === "done" ? "#22c55e" : st.status === "current" ? "#f2c14e" : "#64748b";
          return (
            <button
              key={st.id}
              type="button"
              title={`${st.num}. ${st.label} — ${st.truth_doc}`}
              onClick={() => props.onSelectStage(st)}
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: 6,
                padding: "5px 10px",
                borderRadius: 999,
                border: isViewing
                  ? "2px solid #60a5fa"
                  : st.status === "done"
                    ? "1px solid rgba(74,222,128,0.5)"
                    : st.status === "current"
                      ? "1px solid rgba(242,193,78,0.65)"
                      : "1px solid rgba(255,255,255,0.14)",
                background: isViewing
                  ? "rgba(59,130,246,0.22)"
                  : st.status === "done"
                    ? "rgba(34,197,94,0.14)"
                    : st.status === "current"
                      ? "rgba(242,193,78,0.12)"
                      : "rgba(31,58,95,0.34)",
                color: "#f4efe4",
                fontSize: 12,
                fontWeight: st.status === "current" || isViewing ? 700 : 600,
                cursor: "pointer",
                whiteSpace: "nowrap",
              }}
            >
              <span
                style={{
                  width: 8,
                  height: 8,
                  borderRadius: "50%",
                  background: dotColor,
                  display: "inline-block",
                }}
              />
              <span>
                {st.num} · {st.label}
              </span>
            </button>
          );
        })}

        <button
          type="button"
          title="Open Law Library — Rules & Primary-Source Appellate Opinions (CourtListener / CanLII)"
          onClick={() =>
            props.onSelectStage({
              num: 5,
              id: "library",
              label: "Law Library",
              room: "R2",
              target: "S05",
              status: "current",
              truth_doc: "Primary-Source Rules & Appellate Opinions",
              next_hint: "Review court rules and primary-source appellate opinions.",
            })
          }
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: 5,
            padding: "5px 10px",
            borderRadius: 999,
            border: viewing === "S05" ? "2px solid #60a5fa" : "1px solid rgba(212,168,67,0.45)",
            background: viewing === "S05" ? "rgba(59,130,246,0.22)" : "rgba(31,58,95,0.48)",
            color: "#f2c14e",
            fontSize: 11.5,
            fontWeight: 700,
            cursor: "pointer",
            whiteSpace: "nowrap",
          }}
        >
          📚 Law Library
        </button>

        <button
          type="button"
          title={((caseData as { jurisdiction?: string })?.jurisdiction || "TX").toUpperCase() === "BC"
            ? "Objective procedural trigger check for BCSC Applications (Non-UPL)"
            : "Objective procedural trigger check for Texas motions (Non-UPL)"}
          onClick={() => setShowTriggers((v) => !v)}
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: 5,
            padding: "5px 10px",
            borderRadius: 999,
            border: showTriggers
              ? "2px solid #60a5fa"
              : triggeredCount > 0
                ? "1px solid rgba(74,222,128,0.55)"
                : "1px solid rgba(255,255,255,0.2)",
            background: triggeredCount > 0 ? "rgba(34,197,94,0.16)" : "rgba(30,41,59,0.75)",
            color: triggeredCount > 0 ? "#86efac" : "#e2e8f0",
            fontSize: 11.5,
            fontWeight: 700,
            cursor: "pointer",
            whiteSpace: "nowrap",
          }}
        >
          ⚖️ Motions{triggeredCount > 0 ? ` (${triggeredCount})` : ""}
        </button>
      </nav>
    </div>
  );
}
