import { useEffect, useState } from "react";
import { api, ApiError, type MunicipalSummary } from "../api";
import { useUi } from "../store";

/**
 * Home of the Free City Ticket Resolution — Traffic Workbench (v1).
 * - FREE ($0): Anti-Trap Warning, Appearance Date countdown, factual eligibility check,
 *   and plain-English text-only roadmap for Deferred Disposition / DSC / Compliance / Ability-to-Pay / Contest.
 * - $20 One-Time Full Resolution Kit: Unlocks pre-filled printable motions & affidavits (.zip),
 *   in-depth 90d/180d completion tracking, .ics/SMS alerts, and Michael Morton Art. 39.14 discovery.
 * Zero raw free-text fields (100% typingBudget compliant).
 */
export function MunicipalTicketWorkbench() {
  const { caseData, bumpGate } = useUi();
  const [summary, setSummary] = useState<MunicipalSummary | null>(null);
  const [activeDoor, setActiveDoor] = useState("deferred");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [notice, setNotice] = useState("");

  const id = caseData?.id ?? "";

  useEffect(() => {
    if (!id) return;
    api
      .getMunicipalSummary(id)
      .then((res) => {
        setSummary(res);
        if (res.meta?.chosen_door) setActiveDoor(String(res.meta.chosen_door));
      })
      .catch((e) => setErr(e instanceof ApiError ? e.message : "Could not load traffic ticket roadmap."));
  }, [id]);

  if (!caseData) return null;

  const updateMeta = async (patch: Record<string, unknown>) => {
    setBusy(true);
    setErr("");
    try {
      const next = await api.putMunicipalMeta(id, patch);
      setSummary(next);
      if (patch.chosen_door) setActiveDoor(String(patch.chosen_door));
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not update ticket options.");
    } finally {
      setBusy(false);
    }
  };

  const handleUnlock = async () => {
    setBusy(true);
    setErr("");
    setNotice("");
    try {
      const res = await api.unlockMunicipalKit(id);
      if (res.checkout_url) {
        window.open(res.checkout_url, "_blank", "noopener,noreferrer");
        setNotice(`Opened secure ${res.price_display} one-time checkout in a new tab.`);
      } else if (res.unlocked) {
        const refreshed = await api.getMunicipalSummary(id);
        setSummary(refreshed);
        setNotice(res.notice || "Full Traffic Resolution Kit unlocked!");
      }
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not start unlock.");
    } finally {
      setBusy(false);
    }
  };

  const doors = summary?.doors ?? [];
  const selectedDoor = doors.find((d) => d.id === activeDoor) || doors[0];
  const meta = summary?.meta ?? {};

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      {/* Top Banner */}
      <div
        style={{
          padding: "12px 15px",
          borderRadius: 10,
          background: "linear-gradient(90deg, rgba(20,83,45,0.45), rgba(31,58,95,0.55))",
          border: "1.5px solid #34d399",
          display: "flex",
          flexWrap: "wrap",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 8,
        }}
      >
        <div>
          <div style={{ fontSize: 13.5, fontWeight: 900, color: "#6ee7b7", letterSpacing: 0.7 }}>
            🚦 HOME OF THE FREE CITY TICKET RESOLUTION
          </div>
          <div style={{ fontSize: 12, color: "#e2e8f0", marginTop: 2 }}>
            Free plain-English roadmap for Deferred Disposition, Driving Safety Course &amp; Compliance Dismissal — optional{" "}
            <b>{summary?.kit_price_display || "$20.00"}</b> one-time kit for pre-filled printable motions &amp; full tracking.
          </div>
        </div>
        <span className="chip chip-mini chip-on" style={{ cursor: "default" }}>
          FREE ROADMAP · $0
        </span>
      </div>

      {/* Red Anti-Trap Warning */}
      <div
        style={{
          padding: "10px 13px",
          borderRadius: 9,
          background: "rgba(127, 29, 29, 0.32)",
          border: "1.5px solid rgba(251, 113, 133, 0.6)",
          color: "#fecdd3",
          fontSize: 12.2,
          lineHeight: 1.48,
        }}
      >
        <b style={{ color: "#fda4af" }}>⚠️ STOP BEFORE PAYING ONLINE:</b>{" "}
        {summary?.anti_trap_warning ||
          "Paying a Texas moving ticket online without requesting Deferred Disposition or Defensive Driving enters an automatic GUILTY conviction on your driving record."}
      </div>

      {/* Step 1 · Ticket Type & Statutory Eligibility Toggles (Zero-Typing) */}
      <div
        style={{
          padding: "11px 13px",
          borderRadius: 10,
          background: "rgba(15,23,42,0.72)",
          border: "1px solid rgba(148,163,184,0.28)",
          display: "flex",
          flexDirection: "column",
          gap: 10,
        }}
      >
        <div style={{ fontSize: 11.5, fontWeight: 800, color: "#f2c14e", letterSpacing: 0.5 }}>
          1 · TAP YOUR TICKET TYPE &amp; ELIGIBILITY CHECK (FREE)
        </div>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
          {(summary?.subtracks ?? []).map((st) => {
            const on = (meta.subtrack || "moving") === st.id;
            return (
              <button
                key={st.id}
                type="button"
                disabled={busy}
                className={on ? "chip chip-mini chip-on" : "chip chip-mini"}
                onClick={() => void updateMeta({ subtrack: st.id })}
              >
                {on ? "✓ " : ""}
                {st.label}
              </button>
            );
          })}
        </div>

        <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
          {[
            { key: "has_cdl", label: "I hold a CDL" },
            { key: "over_25_or_95", label: "25+ mph over / 95+ mph" },
            { key: "work_zone_workers", label: "Work zone w/ workers present" },
            { key: "dsc_last_12m", label: "Took DSC in last 12 months" },
          ].map((flag) => {
            const active = Boolean(meta[flag.key]);
            return (
              <button
                key={flag.key}
                type="button"
                disabled={busy}
                className={active ? "chip chip-mini chip-on" : "chip chip-mini"}
                onClick={() => void updateMeta({ [flag.key]: !active })}
              >
                {active ? "⚠ Yes: " : "No · "}
                {flag.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* Step 2 · Choose Your Resolution Door (Free Text-Only Roadmap) */}
      <div
        style={{
          padding: "12px 14px",
          borderRadius: 10,
          background: "rgba(15,23,42,0.82)",
          border: "1.5px solid rgba(56,189,248,0.45)",
          display: "flex",
          flexDirection: "column",
          gap: 10,
        }}
      >
        <div style={{ fontSize: 11.5, fontWeight: 800, color: "#38bdf8", letterSpacing: 0.5 }}>
          2 · YOUR FREE PLAIN-ENGLISH RESOLUTION ROADMAP (TAP ANY DOOR)
        </div>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
          {doors.map((d) => {
            const on = selectedDoor?.id === d.id;
            return (
              <button
                key={d.id}
                type="button"
                disabled={busy}
                className={on ? "chip chip-mini chip-on" : "chip chip-mini"}
                style={{ opacity: d.eligible ? 1 : 0.62 }}
                onClick={() => void updateMeta({ chosen_door: d.id })}
              >
                {d.eligible ? "✓ " : "⚠ "}
                {d.title.split(" — ")[0]}
              </button>
            );
          })}
        </div>

        {selectedDoor ? (
          <div
            style={{
              padding: "11px 13px",
              borderRadius: 9,
              background: "rgba(24, 38, 64, 0.85)",
              border: "1px solid rgba(242,193,78,0.4)",
              display: "flex",
              flexDirection: "column",
              gap: 8,
            }}
          >
            <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", justifyContent: "space-between", gap: 6 }}>
              <b style={{ fontSize: 13.5, color: "#fef3c7" }}>{selectedDoor.title}</b>
              <span style={{ fontSize: 10.5, fontWeight: 800, color: "#34d399" }}>{selectedDoor.rule}</span>
            </div>
            <div style={{ fontSize: 12, color: "#cbd5e1", lineHeight: 1.45 }}>{selectedDoor.summary}</div>
            <div style={{ fontSize: 11.5, color: "#fde68a", background: "rgba(242,193,78,0.12)", padding: "6px 9px", borderRadius: 6 }}>
              <b>Plea / Action Required:</b> {selectedDoor.plea}
            </div>

            {selectedDoor.disqualifiers.length > 0 ? (
              <div style={{ fontSize: 11.5, color: "#fecdd3", background: "rgba(127,29,29,0.35)", padding: "7px 9px", borderRadius: 6 }}>
                <b>Statutory Disqualifier Detected:</b>
                <ul style={{ margin: "4px 0 0", paddingLeft: 18 }}>
                  {selectedDoor.disqualifiers.map((dq) => (
                    <li key={dq}>{dq}</li>
                  ))}
                </ul>
              </div>
            ) : null}

            <div style={{ display: "flex", flexDirection: "column", gap: 6, marginTop: 2 }}>
              <div style={{ fontSize: 11, fontWeight: 800, color: "#93c5fd", letterSpacing: 0.4 }}>
                IMMEDIATE TEXT-ONLY ROADMAP (FREE):
              </div>
              {selectedDoor.free_roadmap_steps.map((step) => (
                <div key={step} style={{ fontSize: 12.2, color: "#f8fafc", lineHeight: 1.48 }}>
                  {step}
                </div>
              ))}
            </div>
          </div>
        ) : null}
      </div>

      {/* Step 3 · Optional $20 One-Time Full Resolution Kit */}
      <div
        style={{
          padding: "13px 15px",
          borderRadius: 10,
          background: summary?.kit_unlocked
            ? "rgba(20, 83, 45, 0.28)"
            : "linear-gradient(135deg, rgba(31,58,95,0.45), rgba(44,33,23,0.58))",
          border: summary?.kit_unlocked ? "1.5px solid #34d399" : "1.5px solid #f2c14e",
          display: "flex",
          flexDirection: "column",
          gap: 9,
        }}
      >
        <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
          <b style={{ fontSize: 13, color: summary?.kit_unlocked ? "#6ee7b7" : "#f2c14e" }}>
            {summary?.kit_unlocked
              ? "✓ FULL TRAFFIC RESOLUTION KIT UNLOCKED"
              : `⚡ OPTIONAL ${summary?.kit_price_display || "$20.00"} ONE-TIME FULL RESOLUTION KIT`}
          </b>
          <span style={{ fontSize: 11, color: "#cbd5e1" }}>
            {summary?.kit_unlocked ? "Pre-filled printable motions & tracking active" : "Skip drafting from scratch · One-time fee"}
          </span>
        </div>

        <ul style={{ margin: 0, paddingLeft: 18, fontSize: 12, color: "#e2e8f0", lineHeight: 1.5 }}>
          {(summary?.kit_benefits ?? []).map((b) => (
            <li key={b}>{b}</li>
          ))}
        </ul>

        {summary?.kit_unlocked ? (
          <div style={{ display: "flex", flexWrap: "wrap", gap: 8, marginTop: 2 }}>
            <a
              className="tap tap-go doc-link"
              href={`/api/v2/cases/${id}/municipal/kit.zip?door=${encodeURIComponent(selectedDoor?.id || "deferred")}`}
              download
            >
              📦 Download Pre-Filled Resolution Kit (.zip · {selectedDoor?.title.split(" — ")[0] || "Motion"} + Step Card)
            </a>
            <a className="chip chip-mini doc-link" href={`/api/v2/cases/${id}/services/calendar.ics`} download>
              📅 Export Deadlines (.ics)
            </a>
          </div>
        ) : (
          <button type="button" className="tap tap-go" disabled={busy} onClick={() => void handleUnlock()}>
            🔓 Unlock Pre-Filled Motions &amp; Full Tracking ({summary?.kit_price_display || "$20.00"} One-Time)
          </button>
        )}
      </div>

      {notice ? <p className="run-badge">{notice}</p> : null}
      {err ? <p className="error">{err}</p> : null}
      <div style={{ fontSize: 10.5, color: "#94a3b8" }}>
        Clerical preparation &amp; plain-English Texas procedural roadmap only (Tex. Gov&apos;t Code § 81.101(c)) — not legal advice.
      </div>
    </div>
  );
}
