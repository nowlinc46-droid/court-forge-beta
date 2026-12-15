import { useEffect, useState } from "react";
import { api, type PipelineData, type PipelineStage } from "../api";
import { useUi } from "../store";

/**
 * Bottom 7-Stage Document-Driven Texas Case Pipeline Bar (grafts v2's clear linear
 * progression onto v3's dark interactive tools — zero duplicate stations).
 */
export function CasePipelineBar(props: {
  onSelectStage: (stage: PipelineStage) => void;
}) {
  const { caseData, gateTick, viewing } = useUi();
  const [data, setData] = useState<PipelineData | null>(null);
  const [showTriggers, setShowTriggers] = useState(false);

  useEffect(() => {
    if (!caseData) return;
    api.getPipeline(caseData.id).then(setData).catch(() => null);
  }, [caseData?.id, caseData?.current_station, caseData?.posture, caseData?.cause_number, gateTick]);

  if (!caseData || !data) return null;

  const triggeredCount = data.motion_triggers.filter((m) => m.status === "triggered").length;

  return (
    <div
      style={{
        position: "absolute",
        left: "50%",
        bottom: 62,
        transform: "translateX(-50%)",
        zIndex: 25,
        width: "min(980px, 95vw)",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: 6,
        pointerEvents: "none",
      }}
    >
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

      <div
        style={{
          pointerEvents: "auto",
          display: "flex",
          alignItems: "center",
          gap: 12,
          padding: "3px 12px",
          borderRadius: 999,
          background: "rgba(15, 20, 30, 0.84)",
          border: "1px solid rgba(255,255,255,0.12)",
          fontSize: 10.5,
          color: "#cbd5e1",
        }}
      >
        <span><b style={{ color: "#22c55e" }}>●</b> Document on file</span>
        <span><b style={{ color: "#f2c14e" }}>●</b> Next step</span>
        <span><b style={{ color: "#60a5fa" }}>◯</b> Viewing</span>
        <span><b style={{ color: "#64748b" }}>●</b> Upcoming</span>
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
