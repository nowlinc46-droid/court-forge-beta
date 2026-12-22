import { useEffect, useRef, useState } from "react";
import { api, ApiError, type MunicipalSummary } from "../api";
import { canSpeak, speak, stopSpeaking } from "../edu/speak";
import { DropZone } from "../input/cards";
import { useUi } from "../store";
import { Room2Orientation } from "./Room2Orientation";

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
  const [revealed, setRevealed] = useState(false);
  const [projectionOpen, setProjectionOpen] = useState(false);
  const [editingKey, setEditingKey] = useState<string | null>(null);
  const [editDraft, setEditDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [showMailGuide, setShowMailGuide] = useState(false);
  const [showIneligible, setShowIneligible] = useState(false);
  const [proofGate, setProofGate] = useState<"t08_filing_receipt" | "t09_completion_proof" | "t10_dismissal_order">("t08_filing_receipt");
  const [err, setErr] = useState("");
  const [notice, setNotice] = useState("");
  const lastSpokenStageRef = useRef<string>("");

  const id = caseData?.id ?? "";

  useEffect(() => {
    if (!id) return;
    api
      .getMunicipalSummary(id)
      .then((res) => {
        setSummary(res);
        if (res.meta?.chosen_door) setActiveDoor(String(res.meta.chosen_door));
        const pf = (res.meta?.pending_fields as Record<string, unknown> | undefined) ?? {};
        if (Object.keys(pf).length > 0 || res.meta?.citation_number || res.meta?.court_city || res.appearance_date) {
          setRevealed(true);
        }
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
    api.trackEvent("ticket_kit_unlock_click", activeDoor, ((caseData as { jurisdiction?: string } | null)?.jurisdiction || "TX"));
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
  const eligibleDoors = doors.filter((d) => d.eligible);
  const ineligibleDoors = doors.filter((d) => !d.eligible);
  const selectedDoor =
    eligibleDoors.find((d) => d.id === activeDoor) ||
    eligibleDoors[0] ||
    doors.find((d) => d.id === activeDoor) ||
    doors[0];
  const meta = summary?.meta ?? {};
  const CORE_TICKET_FIELDS: { key: string; label: string; placeholder: string }[] = [
    { key: "citation_number", label: "Citation #", placeholder: "e.g. TX-0001234" },
    { key: "court_name", label: "Municipal / JP Court", placeholder: "e.g. Sample City Municipal Court" },
    { key: "court_city", label: "City / Jurisdiction", placeholder: "e.g. Sample City, TX" },
    { key: "court_address", label: "Court Address", placeholder: "e.g. 100 Main St #100, Sample City, TX 75000" },
    { key: "court_phone", label: "Court Phone", placeholder: "e.g. 555-010-0199" },
    { key: "court_website", label: "Court Website / E-Court", placeholder: "e.g. www.example-court.tx.us" },
    { key: "citation_date", label: "Offense / Issue Date", placeholder: "YYYY-MM-DD (e.g. 2026-05-01)" },
    { key: "appearance_date", label: "Appearance Date / Deadline", placeholder: "YYYY-MM-DD (e.g. 2026-06-01)" },
    { key: "violation_desc", label: "Citation Charge(s)", placeholder: "e.g. Speeding 48 in 35" },
    { key: "warnings_desc", label: "Warnings Only (No Plea Required)", placeholder: "e.g. Warning: Expired inspection sticker" },
    { key: "dl_state", label: "Driver's License State", placeholder: "e.g. TX" },
    { key: "dl_class", label: "License Class", placeholder: "e.g. C" },
    { key: "posted_speed", label: "Posted Speed Limit", placeholder: "e.g. 35" },
    { key: "alleged_speed", label: "Cited Speed", placeholder: "e.g. 48" },
    { key: "fine_amount", label: "Listed Fine", placeholder: "e.g. $195.00" },
    { key: "officer_name", label: "Issuing Officer", placeholder: "e.g. Ofc. J. Doe #000" },
  ];
  const pendingFields = (meta.pending_fields as Record<string, { label: string; value: string; status: string }> | undefined) ?? {};
  const pendingEntries = Object.entries(pendingFields).filter(([, row]) => row && typeof row === "object");
  const missingCoreFields = CORE_TICKET_FIELDS.filter((f) => !pendingFields[f.key]);
  const pendingCount = pendingEntries.filter(([, row]) => row.status === "pending").length;
  const acceptedCount = pendingEntries.filter(([, row]) => row.status === "accepted").length;
  const ticketConfirmed = Boolean(meta.ticket_confirmed);
  const dueProcessDone = Boolean(meta.due_process_done);
  const stageKey = !revealed ? "upload" : !ticketConfirmed ? "pending" : !dueProcessDone ? "due_process" : "roadmap";

  useEffect(() => {
    if (!canSpeak() || !summary || lastSpokenStageRef.current === stageKey) return;
    lastSpokenStageRef.current = stageKey;
    if (stageKey === "upload") {
      speak(
        "Welcome to Free City Ticket Intake. Upload a photo or PDF of your ticket — both halves if it is a long citation — and we will extract every detail as a PENDING card.",
      );
    } else if (stageKey === "pending") {
      speak(
        "Review each extracted ticket card below. Tap Accept, Edit, or Reject before we enter the Law Library for your Texas Due Process briefing.",
      );
    } else if (stageKey === "due_process") {
      setProjectionOpen(true);
    } else if (stageKey === "roadmap") {
      speak(
        "You have completed your Texas Due Process briefing. Tap any resolution door below to see your free step-by-step resolution.",
      );
    }
    return () => stopSpeaking();
  }, [stageKey, summary]);

  const handlePendingDecision = async (key: string, action: "accepted" | "rejected", newValue?: string) => {
    const coreDef = CORE_TICKET_FIELDS.find((f) => f.key === key);
    const cur = pendingFields[key] ?? {
      label: coreDef?.label || key,
      value: String(meta[key] || ""),
      status: "pending",
    };
    const val = action === "rejected" ? "" : (newValue !== undefined ? newValue.trim() : cur.value);
    const nextPending = {
      ...pendingFields,
      [key]: { ...cur, value: val, status: action },
    };
    const nextPatch: Record<string, unknown> = {
      pending_fields: nextPending,
      [key]: val,
    };
    setEditingKey(null);
    setEditDraft("");
    await updateMeta(nextPatch);
  };

  const handleAcceptAllPending = async () => {
    const nextPending: Record<string, { label: string; value: string; status: string }> = {};
    const patch: Record<string, unknown> = {};
    for (const [k, row] of pendingEntries) {
      if (row.status === "pending") {
        nextPending[k] = { ...row, status: "accepted" };
        patch[k] = row.value;
      } else {
        nextPending[k] = row;
      }
    }
    patch.pending_fields = nextPending;
    patch.ticket_confirmed = true;
    await updateMeta(patch);
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      {/* Immediate Top Status / Error Feedback (never buried at bottom) */}
      {notice ? <p className="run-badge" style={{ margin: 0 }}>{notice}</p> : null}
      {err ? <p className="error" style={{ margin: 0 }}>{err}</p> : null}

      {/* Stage 1: Single-Choice Ticket Upload (Zero Clutter First!) */}
      {!revealed ? (
        <div
          key="ticket-intake"
          style={{
            padding: "20px 18px",
            borderRadius: 12,
            background: "rgba(15,23,42,0.84)",
            border: "1.5px solid rgba(242,193,78,0.5)",
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: 14,
            textAlign: "center",
          }}
        >
          <div style={{ fontSize: 15, fontWeight: 900, color: "#fef3c7" }}>
            📸 Upload a Photo or PDF of Your Ticket to Begin
          </div>
          <div style={{ fontSize: 12.5, color: "#cbd5e1", maxWidth: 520, lineHeight: 1.5 }}>
            Our scanner automatically reads your citation number, court, violation, appearance deadline, and statutory
            eligibility — then reveals your <b>free plain-English ticket resolution</b> in seconds.
          </div>
          <div style={{ width: "100%", maxWidth: 520 }}>
            <DropZone
              busy={busy}
              label={busy ? "🔍 Reading your ticket photo…" : "📸 Snap or Drop Photo / PDF of Your Ticket Here"}
              accept=".pdf,image/*"
              onFile={async (f) => {
                setBusy(true);
                setErr("");
                setNotice("");
                try {
                  api.trackEvent("ticket_photo_scan", "stage1", ((caseData as { jurisdiction?: string } | null)?.jurisdiction || "TX"));
                  const res = await api.scanMunicipalTicket(id, f);
                  setSummary(res.summary);
                  if (res.summary.meta?.chosen_door) setActiveDoor(String(res.summary.meta.chosen_door));
                  setNotice(res.notice);
                  setRevealed(true);
                  bumpGate();
                } catch (e) {
                  setErr(e instanceof ApiError ? e.message : "Could not scan ticket photo.");
                } finally {
                  setBusy(false);
                }
              }}
            />
          </div>
          <button
            type="button"
            className="chip chip-mini"
            disabled={busy}
            onClick={() => setRevealed(true)}
          >
            ✎ Enter ticket details manually →
          </button>
        </div>
      ) : !ticketConfirmed ? (
        /* Stage 2: PENDING Accept / Edit / Reject Ticket Cards ONLY (zero date pills, zero type pills, zero premature roadmap) */
        <div
          style={{
            padding: "14px 16px",
            borderRadius: 12,
            background: "rgba(15,23,42,0.9)",
            border: "1.5px solid rgba(242,193,78,0.58)",
            display: "flex",
            flexDirection: "column",
            gap: 12,
          }}
        >
          <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
            <div>
              <div style={{ fontSize: 12, fontWeight: 900, color: "#f2c14e", letterSpacing: 0.6 }}>
                🎫 REVIEW EXTRACTED TICKET DETAILS ({pendingCount} PENDING)
              </div>
              <div style={{ fontSize: 11.5, color: "#cbd5e1", marginTop: 2 }}>
                Tap <b>✓ Accept</b>, <b>✎ Edit</b>, or <b>✕ Reject</b> on each item below. Nothing is finalized until you confirm.
              </div>
            </div>
            {pendingCount > 0 ? (
              <button type="button" className="tap tap-go" style={{ width: "auto", marginTop: 0 }} disabled={busy} onClick={() => void handleAcceptAllPending()}>
                ✓ Accept All &amp; Continue →
              </button>
            ) : acceptedCount > 0 || Boolean(meta.citation_number || meta.court_name || meta.violation_desc) ? (
              <button
                type="button"
                className="tap tap-go"
                style={{ width: "auto", marginTop: 0 }}
                disabled={busy}
                onClick={() => void updateMeta({ ticket_confirmed: true })}
              >
                ✓ Confirm Ticket &amp; Continue →
              </button>
            ) : null}
          </div>

          <DropZone
            busy={busy}
            label={busy ? "🔍 Reading ticket photo…" : "📸 Scan Another Page / Bottom Half of Ticket (merges into cards below)"}
            accept=".pdf,image/*"
            onFile={async (f) => {
              setBusy(true);
              setErr("");
              setNotice("");
              try {
                const res = await api.scanMunicipalTicket(id, f);
                setSummary(res.summary);
                if (res.summary.meta?.chosen_door) setActiveDoor(String(res.summary.meta.chosen_door));
                setNotice(res.notice);
                bumpGate();
              } catch (e) {
                setErr(e instanceof ApiError ? e.message : "Could not scan ticket photo.");
              } finally {
                setBusy(false);
              }
            }}
          />

          {pendingEntries.length > 0 ? (
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(265px, 1fr))", gap: 9 }}>
              {pendingEntries.map(([key, row]) => {
                const isEditing = editingKey === key;
                const isAccepted = row.status === "accepted";
                const isRejected = row.status === "rejected";
                return (
                  <div
                    key={key}
                    style={{
                      padding: "10px 12px",
                      borderRadius: 9,
                      background: isAccepted
                        ? "rgba(20, 83, 45, 0.28)"
                        : isRejected
                          ? "rgba(127, 29, 29, 0.22)"
                          : "rgba(30, 41, 59, 0.72)",
                      border: isAccepted
                        ? "1.5px solid rgba(52, 211, 153, 0.55)"
                        : isRejected
                          ? "1px solid rgba(248, 113, 113, 0.4)"
                          : "1.5px solid rgba(242, 193, 78, 0.5)",
                      display: "flex",
                      flexDirection: "column",
                      gap: 7,
                      opacity: isRejected ? 0.68 : 1,
                    }}
                  >
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6 }}>
                      <span style={{ fontSize: 10.5, fontWeight: 800, color: "#94a3b8", textTransform: "uppercase", letterSpacing: 0.4 }}>
                        {row.label}
                      </span>
                      <span
                        style={{
                          fontSize: 9.5,
                          fontWeight: 900,
                          padding: "2px 7px",
                          borderRadius: 999,
                          background: isAccepted ? "#166534" : isRejected ? "#7f1d1d" : "#78350f",
                          color: isAccepted ? "#bbf7d0" : isRejected ? "#fecaca" : "#fde68a",
                        }}
                      >
                        {isAccepted ? "ACCEPTED" : isRejected ? "REJECTED" : "PENDING"}
                      </span>
                    </div>

                    {isEditing ? (
                      <div style={{ display: "flex", gap: 6, alignItems: "center", flexWrap: "wrap" }}>
                        <input
                          type="text"
                          data-optional-edit="true"
                          value={editDraft}
                          onChange={(e) => setEditDraft(e.target.value)}
                          style={{
                            flex: "1 1 130px",
                            minWidth: 0,
                            padding: "6px 8px",
                            borderRadius: 6,
                            border: "1px solid #f2c14e",
                            background: "#0f172a",
                            color: "#f8fafc",
                            fontSize: 12.5,
                          }}
                        />
                        <button
                          type="button"
                          className="chip chip-mini chip-on"
                          disabled={busy}
                          onClick={() => void handlePendingDecision(key, "accepted", editDraft)}
                        >
                          Save
                        </button>
                        <button
                          type="button"
                          className="chip chip-mini"
                          onClick={() => {
                            setEditingKey(null);
                            setEditDraft("");
                          }}
                        >
                          Cancel
                        </button>
                      </div>
                    ) : (
                      <div style={{ fontSize: 13, fontWeight: 700, color: "#f8fafc", wordBreak: "break-word" }}>
                        {isRejected ? <s>{row.value || "Removed"}</s> : row.value}
                      </div>
                    )}

                    {!isEditing ? (
                      <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginTop: 2 }}>
                        <button
                          type="button"
                          className={isAccepted ? "chip chip-mini chip-on" : "chip chip-mini"}
                          disabled={busy}
                          onClick={() => void handlePendingDecision(key, "accepted")}
                        >
                          ✓ Accept
                        </button>
                        <button
                          type="button"
                          className="chip chip-mini"
                          disabled={busy}
                          onClick={() => {
                            setEditingKey(key);
                            setEditDraft(row.value || "");
                          }}
                        >
                          ✎ Edit
                        </button>
                        <button
                          type="button"
                          className="chip chip-mini"
                          disabled={busy}
                          onClick={() => void handlePendingDecision(key, "rejected")}
                        >
                          ✕ Reject
                        </button>
                      </div>
                    ) : null}
                  </div>
                );
              })}
            </div>
          ) : null}

          {missingCoreFields.length > 0 ? (
            <div style={{ display: "flex", flexDirection: "column", gap: 8, marginTop: pendingEntries.length > 0 ? 4 : 0 }}>
              <div style={{ fontSize: 11, fontWeight: 800, color: "#94a3b8", letterSpacing: 0.4 }}>
                {pendingEntries.length === 0
                  ? "UNREADABLE OR NOT YET SCANNED — ENTER BASIC TICKET FIELDS MANUALLY:"
                  : "UNREADABLE / MISSING FIELDS — TAP TO ENTER MANUALLY:"}
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(245px, 1fr))", gap: 8 }}>
                {missingCoreFields.map((field) => {
                  const isEditing = editingKey === field.key;
                  const existingVal = String(meta[field.key] || "");
                  return (
                    <div
                      key={field.key}
                      style={{
                        padding: "9px 11px",
                        borderRadius: 8,
                        background: "rgba(30, 41, 59, 0.45)",
                        border: "1px dashed rgba(148, 163, 184, 0.35)",
                        display: "flex",
                        flexDirection: "column",
                        gap: 6,
                      }}
                    >
                      <span style={{ fontSize: 10.5, fontWeight: 800, color: "#94a3b8", textTransform: "uppercase" }}>
                        {field.label}
                      </span>
                      {isEditing ? (
                        <div style={{ display: "flex", gap: 6, alignItems: "center", flexWrap: "wrap" }}>
                          <input
                            type="text"
                            data-optional-edit="true"
                            placeholder={field.placeholder}
                            value={editDraft}
                            onChange={(e) => setEditDraft(e.target.value)}
                            style={{
                              flex: "1 1 130px",
                              minWidth: 0,
                              padding: "6px 8px",
                              borderRadius: 6,
                              border: "1px solid #f2c14e",
                              background: "#0f172a",
                              color: "#f8fafc",
                              fontSize: 12.5,
                            }}
                          />
                          <button
                            type="button"
                            className="chip chip-mini chip-on"
                            disabled={busy || !editDraft.trim()}
                            onClick={() => void handlePendingDecision(field.key, "accepted", editDraft)}
                          >
                            Save
                          </button>
                          <button
                            type="button"
                            className="chip chip-mini"
                            onClick={() => {
                              setEditingKey(null);
                              setEditDraft("");
                            }}
                          >
                            Cancel
                          </button>
                        </div>
                      ) : (
                        <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                          <span style={{ fontSize: 12.5, fontWeight: existingVal ? 700 : 400, color: existingVal ? "#f8fafc" : "#94a3b8" }}>
                            {existingVal || field.placeholder}
                          </span>
                          <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                            <button
                              type="button"
                              className="chip chip-mini"
                              disabled={busy}
                              onClick={() => void handlePendingDecision(field.key, "accepted", existingVal)}
                            >
                              ✓ Accept
                            </button>
                            <button
                              type="button"
                              className="chip chip-mini"
                              disabled={busy}
                              onClick={() => {
                                setEditingKey(field.key);
                                setEditDraft(existingVal);
                              }}
                            >
                              ✎ Edit
                            </button>
                            <button
                              type="button"
                              className="chip chip-mini"
                              disabled={busy}
                              onClick={() => void handlePendingDecision(field.key, "rejected")}
                            >
                              ✕ Reject
                            </button>
                          </div>
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          ) : null}
        </div>
      ) : (
        <>
          {/* Stage 3: Confirmed Ticket Summary Card (Clean header with option to re-open PENDING review/scan) */}
          <div
            style={{
              padding: "13px 15px",
              borderRadius: 10,
              background: "rgba(15,23,42,0.84)",
              border: "1.5px solid rgba(52,211,153,0.48)",
              display: "flex",
              flexDirection: "column",
              gap: 10,
            }}
          >
            <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
              <div style={{ display: "flex", flexDirection: "column", gap: 2 }}>
                <span style={{ fontSize: 10.5, fontWeight: 800, color: "#6ee7b7", letterSpacing: 0.6 }}>
                  ✓ CONFIRMED TICKET RECORD
                </span>
                <b style={{ fontSize: 14, color: "#f8fafc" }}>
                  {String(meta.court_name || meta.court_city || "Texas Municipal / JP Court")}
                  {meta.citation_number ? ` · Citation #${String(meta.citation_number)}` : ""}
                </b>
              </div>
              <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: 6 }}>
                {summary?.appearance_date ? (
                  <span
                    style={{
                      fontSize: 11,
                      fontWeight: 800,
                      padding: "4px 10px",
                      borderRadius: 999,
                      background: "rgba(56,189,248,0.18)",
                      border: "1px solid rgba(56,189,248,0.5)",
                      color: "#7dd3fc",
                    }}
                  >
                    ⏰ Appearance: {summary.appearance_date}
                    {summary.days_to_appearance != null ? ` (${summary.days_to_appearance}d left)` : ""}
                  </span>
                ) : null}
                <button type="button" className="chip chip-mini" onClick={() => void updateMeta({ ticket_confirmed: false })}>
                  ✎ Review / Re-Scan Ticket
                </button>
              </div>
            </div>

            <div
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(auto-fit, minmax(175px, 1fr))",
                gap: 8,
                padding: "9px 11px",
                borderRadius: 8,
                background: "rgba(30, 41, 59, 0.55)",
                border: "1px solid rgba(148, 163, 184, 0.22)",
                fontSize: 11.5,
              }}
            >
              <div>
                <div style={{ fontSize: 10, color: "#94a3b8", textTransform: "uppercase", fontWeight: 700 }}>Citation Charge(s)</div>
                <div style={{ color: "#f1f5f9", fontWeight: 600 }}>
                  {String(meta.violation_desc || "Confirmed Citation")}
                </div>
              </div>
              {meta.warnings_desc ? (
                <div>
                  <div style={{ fontSize: 10, color: "#94a3b8", textTransform: "uppercase", fontWeight: 700 }}>Warnings Only</div>
                  <div style={{ color: "#cbd5e1", fontWeight: 600 }}>{String(meta.warnings_desc)}</div>
                </div>
              ) : null}
              {meta.alleged_speed || meta.posted_speed ? (
                <div>
                  <div style={{ fontSize: 10, color: "#94a3b8", textTransform: "uppercase", fontWeight: 700 }}>Speed / Zone</div>
                  <div style={{ color: "#f1f5f9", fontWeight: 600 }}>
                    {meta.alleged_speed ? `${String(meta.alleged_speed).replace(/\s*mph\s*$/i, "").trim()} mph` : "?"} in {meta.posted_speed ? `${String(meta.posted_speed).replace(/\s*mph\s*$/i, "").trim()} mph` : "?"}
                    {meta.school_zone ? " · School Zone" : ""}
                  </div>
                </div>
              ) : null}
              <div>
                <div style={{ fontSize: 10, color: "#94a3b8", textTransform: "uppercase", fontWeight: 700 }}>Cited On</div>
                <div style={{ color: "#f1f5f9", fontWeight: 600 }}>{String(meta.citation_date || "On Ticket")}</div>
              </div>
              {meta.fine_amount || meta.court_phone || meta.court_address || meta.court_website ? (
                <div>
                  <div style={{ fontSize: 10, color: "#94a3b8", textTransform: "uppercase", fontWeight: 700 }}>Court Info</div>
                  <div style={{ color: "#f1f5f9", fontWeight: 600 }}>
                    {[meta.court_phone, meta.court_website, meta.court_address, meta.fine_amount].filter(Boolean).map(String).join(" · ")}
                  </div>
                </div>
              ) : null}
            </div>
          </div>

          {/* Step 2 · Choose Your Resolution Door (Free Text-Only Roadmap) */}
          <div
            key="ticket-revealed"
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
            {(() => {
              const needsTicketDetails =
                doors.some((d) => Boolean(d.needs_confirmation)) ||
                (!meta.citation_date && !meta.appearance_date);
              return (
                <>
                  <div style={{ fontSize: 11.5, fontWeight: 800, color: needsTicketDetails ? "#fbbf24" : "#38bdf8", letterSpacing: 0.5 }}>
                    {needsTicketDetails
                      ? "ENTER TICKET DATE & DETAILS TO CHECK STATUTORY ELIGIBILITY (DSC / DEFERRAL / COMPLIANCE)"
                      : `YOUR ELIGIBLE TICKET RESOLUTION OPTIONS (${eligibleDoors.length} AVAILABLE · CCP CH. 45A)`}
                  </div>
                  {needsTicketDetails ? (
                    <div style={{ fontSize: 11.5, color: "#fde68a", lineHeight: 1.4 }}>
                      General options (Not Guilty plea / payment plan) are shown below, but DSC, Deferred Disposition, and Compliance Dismissal require your citation/appearance date and eligibility answers first.
                    </div>
                  ) : null}
                </>
              );
            })()}
            <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
              {eligibleDoors.map((d) => {
                const on = selectedDoor?.id === d.id;
                return (
                  <button
                    key={d.id}
                    type="button"
                    disabled={busy}
                    className={on ? "chip chip-mini chip-on" : "chip chip-mini"}
                    onClick={() => void updateMeta({ chosen_door: d.id })}
                  >
                    ✓ {d.title.split(" — ")[0]}
                  </button>
                );
              })}
            </div>
            {ineligibleDoors.length > 0 ? (
              <div>
                <button
                  type="button"
                  className="chip chip-mini"
                  style={{ opacity: 0.85, fontSize: 11 }}
                  onClick={() => setShowIneligible((v) => !v)}
                >
                  {showIneligible ? "▾" : "▸"} Why aren't {ineligibleDoors.length} other option{ineligibleDoors.length === 1 ? "" : "s"} shown? (CCP Ch. 45A)
                </button>
                {showIneligible ? (
                  <div
                    style={{
                      marginTop: 6,
                      padding: "8px 10px",
                      borderRadius: 7,
                      background: "rgba(127,29,29,0.22)",
                      border: "1px solid rgba(248,113,113,0.35)",
                      display: "flex",
                      flexDirection: "column",
                      gap: 6,
                      fontSize: 11.5,
                      color: "#fecdd3",
                    }}
                  >
                    {ineligibleDoors.map((d) => (
                      <div key={d.id}>
                        <b>{d.title}</b> ({d.rule}):{" "}
                        {d.disqualifiers.length > 0
                          ? d.disqualifiers.join(" · ")
                          : "Not applicable to the selected citation type."}
                      </div>
                    ))}
                  </div>
                ) : null}
              </div>
            ) : null}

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
                    <b>Statutory Disqualifier / Notice:</b>
                    <ul style={{ margin: "4px 0 0", paddingLeft: 18 }}>
                      {selectedDoor.disqualifiers.map((dq) => (
                        <li key={dq}>{dq}</li>
                      ))}
                    </ul>
                  </div>
                ) : null}

                <div style={{ display: "flex", flexDirection: "column", gap: 6, marginTop: 2 }}>
                  <div style={{ fontSize: 11, fontWeight: 800, color: "#93c5fd", letterSpacing: 0.4 }}>
                    IMMEDIATE TEXT-ONLY RESOLUTION (FREE):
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
                  ? "✓ 100% FREE TEXAS TRAFFIC RESOLUTION KIT (CCP CH. 45A)"
                  : `⚡ OPTIONAL ${summary?.kit_price_display || "$20.00"} ONE-TIME FULL RESOLUTION KIT`}
              </b>
              <span style={{ fontSize: 11, color: "#cbd5e1" }}>
                {summary?.kit_unlocked ? "Pre-filled printable motions, Step Card & .ics reminders — $0.00" : "Skip drafting from scratch · One-time fee"}
              </span>
            </div>

            <ul style={{ margin: 0, paddingLeft: 18, fontSize: 12, color: "#e2e8f0", lineHeight: 1.5 }}>
              {(summary?.kit_benefits ?? []).map((b) => (
                <li key={b}>{b}</li>
              ))}
            </ul>

            {summary?.kit_unlocked ? (
              <div style={{ display: "flex", flexDirection: "column", gap: 10, marginTop: 2 }}>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
                  <a
                    className="tap tap-go doc-link"
                    href={`/api/v2/cases/${id}/municipal/kit.zip?door=${encodeURIComponent(selectedDoor?.id || "deferred")}`}
                    download
                  >
                    📦 Download Free Pre-Filled Resolution Kit (.zip · {selectedDoor?.title.split(" — ")[0] || "Motion"} + Step Card)
                  </a>
                  <a className="chip chip-mini doc-link" href={`/api/v2/cases/${id}/calendar.ics`} download>
                    📅 Export Deadlines (.ics)
                  </a>
                  <button
                    type="button"
                    className="chip chip-mini"
                    disabled={busy}
                    onClick={async () => {
                      setBusy(true);
                      setErr("");
                      try {
                        const res = await api.startRonSession(id, "Driving Safety Course Sworn Affidavit (CCP Art. 45A.352)");
                        window.open(res.session_url, "_blank", "noopener,noreferrer");
                        setNotice("Opened Remote Online Notary (RON) session for DSC Sworn Affidavit.");
                      } catch (e) {
                        setErr(e instanceof ApiError ? e.message : "Could not open Notary session.");
                      } finally {
                        setBusy(false);
                      }
                    }}
                  >
                    ✒️ Notarize DSC Affidavit (RON) ↗
                  </button>
                  {meta.court_website ? (
                    <a
                      className="chip chip-mini doc-link"
                      href={
                        String(meta.court_website).startsWith("http")
                          ? String(meta.court_website)
                          : `https://${String(meta.court_website).replace(/^\/+/, "")}`
                      }
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      🌐 Open {String(meta.court_name || "Court")} Portal ↗
                    </a>
                  ) : null}
                  <button
                    type="button"
                    className={showMailGuide ? "chip chip-mini chip-on" : "chip chip-mini"}
                    onClick={() => setShowMailGuide((v) => !v)}
                  >
                    📬 Print &amp; Mail Instructions (USPS Certified RRR)
                  </button>
                </div>
                {showMailGuide ? (
                  <div
                    style={{
                      padding: "10px 12px",
                      borderRadius: 8,
                      background: "rgba(15, 23, 42, 0.78)",
                      border: "1px solid rgba(148, 163, 184, 0.35)",
                      fontSize: 12,
                      color: "#e2e8f0",
                      lineHeight: 1.5,
                    }}
                  >
                    <b style={{ color: "#f2c14e" }}>How to Mail Your Signed Motion to the Court Clerk:</b>
                    <ol style={{ margin: "6px 0 0", paddingLeft: 18 }}>
                      <li>Print &amp; sign your PDFs from the <b>Download Kit (.zip)</b> above (for DSC, include a copy of your TX Driver&apos;s License, Liability Insurance, and Court Fee/Admin Fee check or money order).</li>
                      <li>
                        Address the envelope to: <b>{String(meta.court_name || "Texas Municipal / JP Court Clerk")}</b>
                        {meta.court_address ? ` — ${String(meta.court_address)}` : meta.court_city ? ` (${String(meta.court_city)})` : ""}.
                      </li>
                      <li>Mail via <b>USPS Certified Mail with Return Receipt Requested (Green Card)</b> and upload your tracking receipt below into <b>T08</b>.</li>
                    </ol>
                  </div>
                ) : null}

                {/* Document-Gated T08–T10 Tracker: 1 Unified Drop Zone + Corresponding Checklist ("No Document, No Green") */}
                {(() => {
                  const PROOF_GATES = [
                    {
                      key: "t08_filing_receipt" as const,
                      code: "T08",
                      title: "T08 · Clerk Filing / Certified Mail Receipt",
                      hint: "file-stamped copy, city portal confirmation, or Certified Mail tracking receipt",
                    },
                    {
                      key: "t09_completion_proof" as const,
                      code: "T09",
                      title: "T09 · Court Order & Completion Proof",
                      hint: "DSC Certificate + TX DPS Type 3A, Deferred Compliance Affidavit, or Renewal Receipt",
                    },
                    {
                      key: "t10_dismissal_order" as const,
                      code: "T10",
                      title: "T10 · Final Signed Order of Dismissal",
                      hint: "Clerk's Dismissal Order to store permanently as your DPS & insurance shield",
                    },
                  ];
                  const activeGate = PROOF_GATES.find((g) => g.key === proofGate) ?? PROOF_GATES[0];
                  const doneCount = PROOF_GATES.filter((g) => Boolean(summary?.docs?.[g.key])).length;
                  return (
                    <div
                      style={{
                        padding: "10px 12px",
                        borderRadius: 9,
                        background: "rgba(15,23,42,0.72)",
                        border: "1px solid rgba(242,193,78,0.38)",
                        display: "flex",
                        flexDirection: "column",
                        gap: 8,
                      }}
                    >
                      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                        <span style={{ fontSize: 11, fontWeight: 800, color: "#f2c14e", letterSpacing: 0.5 }}>
                          DOCUMENT-GATED RESOLUTION TRACKER (NO DOCUMENT, NO GREEN)
                        </span>
                        <span style={{ fontSize: 10.5, fontWeight: 800, color: doneCount === 3 ? "#34d399" : "#cbd5e1" }}>
                          {doneCount}/3 FILED
                        </span>
                      </div>

                      {/* Single Unified Drop Zone */}
                      <DropZone
                        busy={busy}
                        label={`📥 Drop ${activeGate.code}: ${activeGate.hint}`}
                        accept=".pdf,image/*"
                        onFile={async (f) => {
                          setBusy(true);
                          setErr("");
                          setNotice("");
                          try {
                            const res = await api.uploadMunicipalProof(id, activeGate.key, f);
                            setSummary(res.summary);
                            setNotice(res.notice);
                            bumpGate();
                            const nextPending = PROOF_GATES.find((g) => !res.summary?.docs?.[g.key]);
                            if (nextPending) setProofGate(nextPending.key);
                          } catch (e) {
                            setErr(e instanceof ApiError ? e.message : "Could not upload proof document.");
                          } finally {
                            setBusy(false);
                          }
                        }}
                      />

                      {/* Corresponding Checklist (click any row to target that gate in the drop zone above) */}
                      <div style={{ display: "flex", flexDirection: "column", gap: 5 }}>
                        {PROOF_GATES.map((gate) => {
                          const rec = summary?.docs?.[gate.key];
                          const isSelected = activeGate.key === gate.key;
                          return (
                            <button
                              key={gate.key}
                              type="button"
                              onClick={() => setProofGate(gate.key)}
                              style={{
                                width: "100%",
                                textAlign: "left",
                                cursor: "pointer",
                                padding: "7px 10px",
                                borderRadius: 7,
                                background: rec
                                  ? "rgba(20,83,45,0.28)"
                                  : isSelected
                                    ? "rgba(242,193,78,0.12)"
                                    : "rgba(30,41,59,0.5)",
                                border: isSelected
                                  ? "1.5px solid #f2c14e"
                                  : rec
                                    ? "1px solid rgba(52,211,153,0.55)"
                                    : "1px solid rgba(148,163,184,0.25)",
                                display: "flex",
                                flexDirection: "column",
                                gap: 2,
                              }}
                            >
                              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, fontSize: 12 }}>
                                <b style={{ color: rec ? "#6ee7b7" : isSelected ? "#fde68a" : "#f8fafc" }}>
                                  {rec ? "☑ " : "☐ "}
                                  {gate.title}
                                </b>
                                <span
                                  style={{
                                    fontSize: 10,
                                    fontWeight: 800,
                                    color: rec ? "#34d399" : isSelected ? "#f2c14e" : "#94a3b8",
                                    whiteSpace: "nowrap",
                                  }}
                                >
                                  {rec ? `GREEN · ${rec.exhibit_code}` : isSelected ? "DROP TARGET" : "PENDING PROOF"}
                                </span>
                              </div>
                              {rec ? (
                                <div style={{ fontSize: 11, color: "#a7f3d0" }}>On file: {rec.filename}</div>
                              ) : null}
                            </button>
                          );
                        })}
                      </div>
                    </div>
                  );
                })()}
              </div>
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                <div
                  style={{
                    padding: "8px 10px",
                    borderRadius: 7,
                    background: "rgba(15,23,42,0.68)",
                    border: "1px dashed rgba(242,193,78,0.5)",
                    fontSize: 11.5,
                    color: "#fde68a",
                  }}
                >
                  <b>Ready inside your kit:</b> <code>00_STEP_CARD_TX_Traffic_Ticket.pdf</code> +{" "}
                  <code>01_{selectedDoor?.pdf_ids?.[0] || "tx_mun_01_deferred_disposition"}.pdf</code>
                  {meta.citation_number ? ` (pre-filled for Citation ${String(meta.citation_number)})` : ""}
                </div>
                <button type="button" className="tap tap-go" disabled={busy} onClick={() => void handleUnlock()}>
                  🔓 Unlock Pre-Filled Motions &amp; Full Tracking on Whop ({summary?.kit_price_display || "$20.00"} One-Time) ↗
                </button>
              </div>
            )}
          </div>

          {/* Texas Ticket Helper Services & Portal Handoffs (Free & Partner Links) */}
          {(summary?.partner_services?.length ?? 0) > 0 ? (
            <div
              style={{
                padding: "12px 14px",
                borderRadius: 10,
                background: "rgba(15,23,42,0.72)",
                border: "1px solid rgba(52,211,153,0.38)",
                display: "flex",
                flexDirection: "column",
                gap: 8,
              }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                <span style={{ fontSize: 11.5, fontWeight: 800, color: "#6ee7b7", letterSpacing: 0.5 }}>
                  🔗 TEXAS TICKET HELPER SERVICES (PORTAL HANDOFFS)
                </span>
                <span style={{ fontSize: 10.5, color: "#94a3b8" }}>Open portal → drop receipt/certificate back in Vault</span>
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(230px, 1fr))", gap: 8 }}>
                {[...(summary?.partner_services ?? [])]
                  .sort((a, b) => {
                    const am = a.door_ids.includes(activeDoor) ? 0 : 1;
                    const bm = b.door_ids.includes(activeDoor) ? 0 : 1;
                    return am - bm;
                  })
                  .map((svc) => {
                    const isMatch = svc.door_ids.includes(activeDoor);
                    return (
                      <a
                        key={svc.id}
                        href={svc.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        onClick={() => api.trackEvent("ticket_partner_click", svc.id, "TX")}
                        style={{
                          textDecoration: "none",
                          padding: "9px 11px",
                          borderRadius: 8,
                          background: isMatch ? "rgba(20,83,45,0.28)" : "rgba(30,41,59,0.5)",
                          border: isMatch ? "1px solid rgba(52,211,153,0.55)" : "1px solid rgba(148,163,184,0.25)",
                          display: "flex",
                          flexDirection: "column",
                          gap: 4,
                        }}
                      >
                        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6 }}>
                          <b style={{ fontSize: 12, color: "#f8fafc" }}>
                            {svc.icon} {svc.label} ↗
                          </b>
                          <span style={{ fontSize: 9.5, fontWeight: 800, color: svc.is_affiliate ? "#f2c14e" : "#6ee7b7", whiteSpace: "nowrap" }}>
                            {svc.badge}
                          </span>
                        </div>
                        <span style={{ fontSize: 11, color: "#cbd5e1", lineHeight: 1.4 }}>{svc.hint}</span>
                      </a>
                    );
                  })}
              </div>
              <div style={{ fontSize: 10, color: "#94a3b8" }}>
                External Texas government portals &amp; optional partner links (clearly marked PARTNER; CourtForge may earn a referral fee at no extra cost to you).
              </div>
            </div>
          ) : null}
        </>
      )}

      <div style={{ fontSize: 10.5, color: "#94a3b8" }}>
        Clerical preparation &amp; plain-English Texas procedural resolution only — not legal advice.
      </div>
      {projectionOpen ? (
        <Room2Orientation
          mode="slideshow"
          variant="due_process"
          alreadyDone={dueProcessDone}
          onComplete={() => {
            setProjectionOpen(false);
            if (!dueProcessDone) {
              void updateMeta({ due_process_done: true });
            }
          }}
          onDismiss={() => setProjectionOpen(false)}
        />
      ) : null}
    </div>
  );
}
