import { useEffect, useState } from "react";
import { api, ApiError, type KitSpecChoice, type KitSpecData } from "../api";
import { DropZone } from "../input/cards";
import { useUi } from "../store";

interface GuidedKitCheckInProps {
  caseId: string;
  busy: boolean;
  setBusy: (v: boolean) => void;
  setErr: (v: string) => void;
  onRefresh: () => Promise<void>;
  onJumpStation?: (sid: string) => void;
  onSpecLoaded?: (spec: KitSpecData) => void;
  onFileUpload?: (file: File) => Promise<void> | void;
}

/**
 * Shared 4-Step Guided Check-In renderer driven by cartridge-owned KitSpec
 * (GET /api/v2/cases/{id}/kit-spec). Works across Housing, Family, and Civil
 * with zero track-specific JSX duplication and zero text inputs (typingBudget safe).
 */
export function GuidedKitCheckIn({
  caseId,
  busy,
  setBusy,
  setErr,
  onRefresh,
  onJumpStation,
  onSpecLoaded,
  onFileUpload,
}: GuidedKitCheckInProps) {
  const { caseData, setCase, bumpGate } = useUi();
  const [spec, setSpec] = useState<KitSpecData | null>(null);
  const [step, setStep] = useState<number>(1);
  const [initializedFor, setInitializedFor] = useState<string>("");

  const loadSpec = async (syncInitialStep = false) => {
    if (!caseId) return;
    try {
      const data = await api.getKitSpec(caseId);
      setSpec(data);
      onSpecLoaded?.(data);
      if (syncInitialStep) {
        setStep(data.initial_step || 1);
      }
    } catch {
      // ignore transient load failures
    }
  };

  useEffect(() => {
    const key = `${caseId}:${caseData?.track || "civil"}`;
    if (!caseId) return;
    const isNew = initializedFor !== key;
    if (isNew) setInitializedFor(key);
    void loadSpec(isNew);
  }, [caseId, caseData?.track]);

  if (!spec || !spec.steps.length) return null;

  const applyChoice = async (choice: KitSpecChoice) => {
    setBusy(true);
    setErr("");
    try {
      if (choice.s01_patch) {
        const updated = await api.saveS01(caseId, choice.s01_patch);
        setCase(updated);
      }
      if (choice.eviction_patch) {
        await api.saveEvictionMeta(caseId, choice.eviction_patch);
      }
      if (choice.family_patch) {
        await api.saveFamilyMeta(caseId, choice.family_patch);
        const refreshed = await api.getCase(caseId);
        setCase(refreshed);
      }
      const nextSpec = await api.getKitSpec(caseId);
      setSpec(nextSpec);
      onSpecLoaded?.(nextSpec);
      if (choice.next_step) {
        setStep(choice.next_step);
      }
      bumpGate();
      await onRefresh();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not save check-in answer.");
    } finally {
      setBusy(false);
    }
  };

  const currentStepObj = spec.steps.find((s) => s.step === step);
  const totalSteps = spec.steps.length + 1;

  const accentBorder =
    spec.track === "eviction"
      ? "rgba(52,211,153,0.55)"
      : spec.track === "family"
        ? "rgba(96,165,250,0.55)"
        : "rgba(212,168,67,0.55)";
  const accentBg =
    spec.track === "eviction"
      ? "linear-gradient(135deg, rgba(6,78,59,0.28), rgba(15,23,42,0.88))"
      : spec.track === "family"
        ? "linear-gradient(135deg, rgba(30,58,138,0.28), rgba(15,23,42,0.88))"
        : "linear-gradient(135deg, rgba(44,33,23,0.45), rgba(15,23,42,0.88))";
  const accentColor =
    spec.track === "eviction" ? "#6ee7b7" : spec.track === "family" ? "#93c5fd" : "#f2c14e";

  return (
    <div
      style={{
        width: "100%",
        padding: "12px 14px",
        borderRadius: 10,
        background: accentBg,
        border: `1.5px solid ${accentBorder}`,
        display: "flex",
        flexDirection: "column",
        gap: 10,
      }}
    >
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 6 }}>
        <b style={{ color: accentColor, fontSize: 12.5 }}>
          {spec.header_label} · STEP {Math.min(step, totalSteps)} OF {totalSteps}
        </b>
        <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
          {step > 1 ? (
            <button type="button" className="chip chip-mini" disabled={busy} onClick={() => setStep(step - 1)}>
              ← Back
            </button>
          ) : null}
          {step >= totalSteps ? (
            <button type="button" className="chip chip-mini" onClick={() => setStep(1)}>
              ✎ Change Answers
            </button>
          ) : null}
        </div>
      </div>

      {currentStepObj && currentStepObj.mode === "pick_advance" ? (
        <>
          <div style={{ fontSize: 13.5, fontWeight: 700, color: "#f8fafc" }}>{currentStepObj.title}</div>
          {currentStepObj.note ? (
            <div style={{ fontSize: 12, color: "#cbd5e1", lineHeight: 1.4 }}>{currentStepObj.note}</div>
          ) : null}
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(195px, 1fr))", gap: 9 }}>
            {(currentStepObj.choices || []).map((ch) => (
              <button
                key={ch.id}
                type="button"
                disabled={busy}
                className={ch.active ? "chip chip-on" : "chip"}
                style={{ padding: "11px 13px", textAlign: "left", display: "flex", gap: 9, alignItems: "center" }}
                onClick={() => applyChoice(ch)}
              >
                {ch.icon ? <span style={{ fontSize: 20, lineHeight: 1 }}>{ch.icon}</span> : null}
                <span>
                  <b style={{ display: "block", fontSize: 12.5 }}>{ch.label}</b>
                  {ch.sublabel ? <small style={{ opacity: 0.85 }}>{ch.sublabel}</small> : null}
                </span>
              </button>
            ))}
          </div>
        </>
      ) : null}

      {currentStepObj && currentStepObj.mode === "toggles_then_next" ? (() => {
        const groups = currentStepObj.groups || [];
        const allGatesAnswered = groups.length > 0 && groups.every((grp) => grp.choices.some((ch) => ch.active));
        return (
        <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          <div style={{ fontSize: 13.5, fontWeight: 700, color: "#f8fafc" }}>{currentStepObj.title}</div>
          {groups.map((grp, gIdx) => {
            const passed = grp.choices.some((ch) => ch.active);
            return (
            <div
              key={grp.label}
              style={{
                display: "flex",
                flexWrap: "wrap",
                gap: 6,
                alignItems: "center",
                fontSize: 12,
                padding: "8px 10px",
                borderRadius: 8,
                background: passed ? "rgba(16,185,129,0.12)" : "rgba(245,158,11,0.10)",
                border: passed ? "1px solid rgba(52,211,153,0.45)" : "1px solid rgba(251,191,36,0.45)",
              }}
            >
              <span style={{ color: passed ? "#6ee7b7" : "#fde68a", fontWeight: 800, fontSize: 11 }}>
                {passed ? `✓ GATE ${gIdx + 1}` : `🔒 GATE ${gIdx + 1} REQUIRED`}
              </span>
              <span style={{ color: "#f8fafc", fontWeight: 700 }}>{grp.label}</span>
              {grp.choices.map((ch) => (
                <button
                  key={ch.id}
                  type="button"
                  disabled={busy}
                  className={ch.active ? "chip chip-mini chip-on" : "chip chip-mini"}
                  onClick={() => applyChoice(ch)}
                >
                  {ch.active ? "✓ " : ""}
                  {ch.label}
                </button>
              ))}
            </div>
            );
          })}
          {allGatesAnswered ? (
            <div style={{ marginTop: 2 }}>
              <DropZone
                busy={busy}
                label={
                  spec.drop_zone_label ||
                  (spec.track === "family"
                    ? "📂 Upload Petition, Marriage Certificate, Parenting Order, or Financial Proof (.pdf / photo)"
                    : spec.track === "eviction"
                      ? "📂 Upload Your Written Lease Agreement (.pdf / photo)"
                      : "📂 Upload Contracts, Notices, or Supporting Documents (.pdf / photo)")
                }
                hint={
                  spec.track === "family"
                    ? "Gates confirmed — drop your Family document to auto-redact PII & minor names (TRCP 21c), extract parties as PENDING, and arm your Texas Family clocks."
                    : spec.track === "eviction"
                      ? "Both statutory gates confirmed — drop your document above to auto-redact PII (TRCP 21c), extract parties & dates as PENDING, and arm your Texas eviction clock."
                      : "Gates confirmed — drop your document to auto-redact PII (TRCP 21c), extract parties & dates as PENDING, and arm your Texas statutory clocks."
                }
                accept=".pdf,.txt,image/*"
                onFile={async (f) => {
                  if (onFileUpload) {
                    await onFileUpload(f);
                  }
                  setStep(step + 1);
                }}
              />
            </div>
          ) : (
            <div
              style={{
                padding: "10px 12px",
                borderRadius: 9,
                background: "rgba(15,23,42,0.7)",
                border: "1px dashed rgba(251,191,36,0.45)",
                color: "#fde68a",
                fontSize: 12,
                fontWeight: 700,
                textAlign: "center",
              }}
            >
              {spec.track === "family"
                ? "🔒 Complete the Family gates above to unlock Document Upload"
                : spec.track === "eviction"
                  ? "🔒 Complete Gate 1 & Gate 2 above to unlock Document Upload"
                  : "🔒 Complete the gates above to unlock Document Upload"}
            </div>
          )}
        </div>
        );
      })() : null}

      {step >= totalSteps ? (
        <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 6, fontSize: 11.5 }}>
            {spec.summary_pills.map((pill) => (
              <span key={pill} className="chip chip-mini chip-on" style={{ cursor: "default" }}>
                ✓ {pill}
              </span>
            ))}
            {caseData?.posture === "discovery" && onJumpStation ? (
              <button type="button" className="chip chip-mini chip-on" onClick={() => onJumpStation("S11")}>
                🎙️ Open Station 11 Transcript Processor →
              </button>
            ) : null}
          </div>
          {onFileUpload ? (
            <DropZone
              busy={busy}
              label={spec.drop_zone_label || "📂 Upload Lease, Notice, or Supporting Document (.pdf / photo)"}
              hint="Auto-redacts PII (TRCP 21c) and lists extracted items below for you to Accept or Cut."
              accept=".pdf,.txt,image/*"
              onFile={(f) => void onFileUpload(f)}
            />
          ) : null}
        </div>
      ) : null}

      {spec.show_safety_hotline ? (
        <div
          style={{
            padding: "7px 10px",
            borderRadius: 8,
            background: "rgba(185, 28, 28, 0.25)",
            border: "1px solid rgba(248, 113, 113, 0.65)",
            fontSize: 11.5,
            color: "#fee2e2",
          }}
        >
          <b>Safety First:</b> In immediate danger, call <b>911</b>. 24/7 National Domestic Violence Hotline:{" "}
          <b>1-800-799-7233</b> (Text START to 88788) · Texas Advocacy Project: <b>1-800-374-4673</b>.
        </div>
      ) : null}
    </div>
  );
}
