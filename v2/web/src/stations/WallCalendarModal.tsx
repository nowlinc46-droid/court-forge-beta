import { useEffect, useMemo, useState } from "react";
import {
  api,
  ApiError,
  type CertifiedMailState,
  type ClockCard,
  type CriminalSummaryData,
  type DeadlineAlertState,
  type EvictionSummaryData,
  type FactCard,
  type FamilySummaryData,
  type S03Data,
} from "../api";
import { DropZone } from "../input/cards";
import { useUi } from "../store";

const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MONTHS = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
];

function pad2(n: number) {
  return n < 10 ? `0${n}` : `${n}`;
}

function toIso(y: number, m: number, d: number) {
  return `${y}-${pad2(m + 1)}-${pad2(d)}`;
}

function loadNotes(caseId: string): Record<string, string> {
  try {
    const raw = localStorage.getItem(`cf2.calNotes.${caseId}`);
    return raw ? (JSON.parse(raw) as Record<string, string>) : {};
  } catch {
    return {};
  }
}

function saveNotes(caseId: string, notes: Record<string, string>) {
  try {
    localStorage.setItem(`cf2.calNotes.${caseId}`, JSON.stringify(notes));
  } catch {
    // ignore storage quota errors
  }
}

/**
 * Interactive Monthly Wall Calendar (Room 2 · Stage 2 / S03).
 * Opens directly to the interactive calendar grid + daily notes, with compact
 * Texas deadline computation (Accept / Cut + tap-a-day trigger) so Stage 2 completes itself.
 */
export function WallCalendarModal(props: { onClose: () => void; onNextStep?: () => void; embedded?: boolean }) {
  const { caseData, setCase, bumpGate, gateTick } = useUi();
  const now = new Date();
  const todayIso = toIso(now.getFullYear(), now.getMonth(), now.getDate());

  const [year, setYear] = useState(now.getFullYear());
  const [month, setMonth] = useState(now.getMonth());
  const [selectedIso, setSelectedIso] = useState(todayIso);
  const [s03, setS03] = useState<S03Data | null>(null);
  const [facts, setFacts] = useState<FactCard[]>([]);
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [draftNote, setDraftNote] = useState("");
  const [noteOpen, setNoteOpen] = useState(false);
  const [savedFlash, setSavedFlash] = useState(false);
  const [quickClaim, setQuickClaim] = useState("debt_contract");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [svcNotice, setSvcNotice] = useState("");
  const [alertState, setAlertState] = useState<DeadlineAlertState | null>(null);
  const [familySummary, setFamilySummary] = useState<FamilySummaryData | null>(null);
  const [criminalSummary, setCriminalSummary] = useState<CriminalSummaryData | null>(null);
  const [evictionSummary, setEvictionSummary] = useState<EvictionSummaryData | null>(null);
  const [mailState, setMailState] = useState<CertifiedMailState | null>(null);
  const [mailOpen, setMailOpen] = useState(false);
  const [evPetitionFiled, setEvPetitionFiled] = useState<"yes" | "no" | null>(null);
  const [evNoticePosted, setEvNoticePosted] = useState<"yes" | "no" | null>(null);
  const [evDocChain, setEvDocChain] = useState<{
    branch_code: string;
    branch_label: string;
    presuit_question: string;
    presuit_doc: { id: string; title: string; date_field: string } | null;
    presuit_doc_2?: { id: string; title: string; date_field: string } | null;
    lead_question: string;
    lead_doc: { id: string; title: string; date_field: string } | null;
    companion_docs: { id: string; title: string }[];
  } | null>(null);
  const [famPetitionFiled, setFamPetitionFiled] = useState<"yes" | "no" | null>(null);
  const [famDocChain, setFamDocChain] = useState<{
    branch_code: string;
    branch_label: string;
    lead_question: string;
    lead_doc: { id: string; title: string; date_field: string } | null;
    waiver_doc?: { id: string; title: string; date_field: string } | null;
    companion_docs: { id: string; title: string }[];
  } | null>(null);
  const [noticeKind, setNoticeKind] = useState("dtpa_60");
  const [autoJumpedId, setAutoJumpedId] = useState("");

  const id = caseData?.id ?? "";
  const isDef = caseData?.role === "defendant";
  const isBc = (caseData?.jurisdiction || "TX").toUpperCase() === "BC";

  useEffect(() => {
    if (!id) return;
    const loaded = loadNotes(id);
    setNotes(loaded);
    setDraftNote(loaded[todayIso] ?? "");
    api.getAlerts(id).then((a) => setAlertState(a)).catch(() => null);
    api.getCertifiedMail(id).then((m) => setMailState(m)).catch(() => null);

    api.getS03(id).then(setS03).catch(() => null);
    api.getS02(id).then((d2) => setFacts(d2.facts || [])).catch(() => null);
    if ((caseData?.track || "civil") === "family") {
      api.getFamilySummary(id).then(setFamilySummary).catch(() => null);
      api.getKitSpec(id).then((ks) => {
        const dc = (ks as unknown as { doc_chain?: typeof famDocChain })?.doc_chain;
        if (dc) setFamDocChain(dc);
      }).catch(() => null);
    } else if ((caseData?.track || "civil") === "criminal") {
      api.getCriminalSummary(id).then(setCriminalSummary).catch(() => null);
    } else if ((caseData?.track || "civil") === "eviction") {
      api.getEvictionSummary(id).then(setEvictionSummary).catch(() => null);
      api.getKitSpec(id).then((ks) => {
        const dc = (ks as unknown as { doc_chain?: typeof evDocChain })?.doc_chain;
        if (dc) setEvDocChain(dc);
      }).catch(() => null);
    }
  }, [id, todayIso, gateTick, caseData?.track]);

  useEffect(() => {
    setDraftNote(notes[selectedIso] ?? "");
    setNoteOpen(false);
    setSavedFlash(false);
  }, [selectedIso, notes]);

  const clocks: ClockCard[] = useMemo(() => {
    const merged: ClockCard[] = [];
    const seen = new Set<string>();
    const add = (c: ClockCard) => {
      const k = `${c.kind}::${c.due_date || ""}`;
      if (seen.has(k)) return;
      seen.add(k);
      merged.push(c);
    };
    for (const c of s03?.clocks ?? []) add(c);
    for (const ec of evictionSummary?.clocks ?? []) {
      add({
        kind: ec.kind,
        label: ec.label,
        trigger_date: ec.trigger_date,
        due_date: ec.due_date,
        due_display: ec.due_display,
        days_left: ec.days_left,
        status: ec.severity === "defect" ? "overdue" : (ec.status as ClockCard["status"]),
        rule_cite: ec.rule_cite,
        basis: ec.basis,
        roll_note: ec.roll_note,
      });
    }
    const daysFromToday = (dueIso: string): number => {
      if (!/^\d{4}-\d{2}-\d{2}$/.test(dueIso)) return 0;
      const ms = new Date(`${dueIso}T00:00:00`).getTime() - new Date(`${todayIso}T00:00:00`).getTime();
      return Math.round(ms / 86400000);
    };
    const statusFromDays = (d: number, severity?: string): ClockCard["status"] => {
      if (severity === "defect" || d < 0) return "overdue";
      if (d === 0) return "today";
      if (d <= 7) return "soon";
      return "open";
    };
    for (const fc of familySummary?.clocks ?? []) {
      const dl = daysFromToday(fc.due_date || "");
      add({
        kind: fc.kind,
        label: fc.label,
        trigger_date: fc.trigger_date,
        due_date: fc.due_date,
        due_display: fc.due_date,
        days_left: dl,
        status: statusFromDays(dl, fc.severity),
        rule_cite: fc.rule_cite,
        basis: fc.basis,
        roll_note: "",
      });
    }
    for (const cc of criminalSummary?.clocks ?? []) {
      const dl = typeof cc.days_left === "number" ? cc.days_left : daysFromToday(cc.due_date || "");
      add({
        kind: cc.kind,
        label: cc.label,
        trigger_date: cc.due_date || todayIso,
        due_date: cc.due_date,
        due_display: cc.due_display,
        days_left: dl,
        status: statusFromDays(dl),
        rule_cite: cc.rule_cite,
        basis: cc.basis,
        roll_note: "",
      });
    }
    return merged;
  }, [s03?.clocks, evictionSummary?.clocks, familySummary?.clocks, criminalSummary?.clocks]);

  // Auto-jump the calendar month once per case to the soonest upcoming (or overdue) deadline so it never opens blank
  useEffect(() => {
    if (!id || autoJumpedId === id || clocks.length === 0) return;
    const dated = clocks
      .filter((c) => /^\d{4}-\d{2}-\d{2}$/.test(c.due_date || ""))
      .sort((a, b) => a.due_date.localeCompare(b.due_date));
    const target = dated.find((c) => c.due_date >= todayIso) || dated[dated.length - 1];
    if (target) {
      const [yy, mm] = target.due_date.split("-").map(Number);
      if (yy && mm) {
        setYear(yy);
        setMonth(mm - 1);
        setSelectedIso(target.due_date);
      }
      setAutoJumpedId(id);
    }
  }, [id, autoJumpedId, clocks, todayIso]);

  const defectKinds = useMemo(() => {
    const s = new Set<string>();
    for (const ec of evictionSummary?.clocks ?? []) if (ec.severity === "defect") s.add(ec.kind);
    for (const fc of familySummary?.clocks ?? []) if (fc.severity === "defect") s.add(fc.kind);
    return s;
  }, [evictionSummary?.clocks, familySummary?.clocks]);

  const agendaClocks = useMemo(() => {
    return [...clocks].sort((a, b) => {
      const aDef = defectKinds.has(a.kind) ? 0 : a.due_date < todayIso ? 1 : 2;
      const bDef = defectKinds.has(b.kind) ? 0 : b.due_date < todayIso ? 1 : 2;
      if (aDef !== bDef) return aDef - bDef;
      return (a.due_date || "").localeCompare(b.due_date || "");
    });
  }, [clocks, defectKinds, todayIso]);

  const pastClocks = useMemo(
    () => clocks.filter((c) => Boolean(c.due_date) && c.due_date < todayIso && c.status !== "satisfied" && !defectKinds.has(c.kind)),
    [clocks, todayIso, defectKinds],
  );
  const liveClocksCount = Math.max(0, clocks.length - pastClocks.length);

  const byDate = useMemo(() => {
    const map: Record<string, { clocks: ClockCard[]; facts: FactCard[] }> = {};
    for (const c of clocks) {
      if (!c.due_date) continue;
      if (!map[c.due_date]) map[c.due_date] = { clocks: [], facts: [] };
      map[c.due_date].clocks.push(c);
    }
    for (const f of facts) {
      if (!f.occurred_on) continue;
      if (!map[f.occurred_on]) map[f.occurred_on] = { clocks: [], facts: [] };
      map[f.occurred_on].facts.push(f);
    }
    return map;
  }, [clocks, facts]);

  const earliestFactIso = useMemo(() => {
    const dated = facts
      .map((f) => f.occurred_on)
      .filter((d): d is string => typeof d === "string" && d.length > 0 && d <= todayIso)
      .sort();
    return dated[0] ?? null;
  }, [facts, todayIso]);

  const uniqueClockChips = useMemo(() => {
    const byDue = new Map<string, { due_date: string; due_display: string; count: number; labels: string[] }>();
    for (const ck of clocks) {
      if (!ck.due_date) continue;
      const cur = byDue.get(ck.due_date);
      if (cur) {
        cur.count += 1;
        cur.labels.push(ck.label);
      } else {
        byDue.set(ck.due_date, { due_date: ck.due_date, due_display: ck.due_display, count: 1, labels: [ck.label] });
      }
    }
    return Array.from(byDue.values());
  }, [clocks]);

  if (!caseData) return null;

  const firstDow = new Date(year, month, 1).getDay();
  const daysInMonth = new Date(year, month + 1, 0).getDate();
  const cells: (number | null)[] = [
    ...Array.from({ length: firstDow }, () => null),
    ...Array.from({ length: daysInMonth }, (_, i) => i + 1),
  ];
  while (cells.length % 7 !== 0) cells.push(null);

  const prevMonth = () => {
    if (month === 0) {
      setMonth(11);
      setYear((y) => y - 1);
    } else {
      setMonth((m) => m - 1);
    }
  };

  const nextMonth = () => {
    if (month === 11) {
      setMonth(0);
      setYear((y) => y + 1);
    } else {
      setMonth((m) => m + 1);
    }
  };

  const jumpToIso = (iso: string) => {
    const parts = iso.split("-").map(Number);
    if (parts.length === 3 && !Number.isNaN(parts[0])) {
      setYear(parts[0]);
      setMonth(parts[1] - 1);
      setSelectedIso(iso);
    }
  };

  const handleSaveNote = () => {
    const next = { ...notes };
    const clean = draftNote.trim();
    if (clean) next[selectedIso] = clean;
    else delete next[selectedIso];
    setNotes(next);
    saveNotes(id, next);
    setSavedFlash(true);
    setTimeout(() => setSavedFlash(false), 1600);
  };

  const triggerDateForAction = selectedIso !== todayIso && selectedIso <= todayIso
    ? selectedIso
    : earliestFactIso ?? (selectedIso <= todayIso ? selectedIso : todayIso);

  const servedTriggerIso =
    selectedIso !== todayIso && selectedIso <= todayIso
      ? selectedIso
      : s03?.served_on || s03?.served_on_suggested || triggerDateForAction;

  const applyClaim = async (cid: string, decision: "applies" | "not_applicable", suggestedDate?: string | null) => {
    setBusy(true);
    setErr("");
    try {
      const trig = suggestedDate && suggestedDate <= todayIso ? suggestedDate : triggerDateForAction;
      const d3 = await api.putS03(id, {
        claim_decision: { id: cid, decision, trigger_date: decision === "applies" ? trig : undefined },
      });
      setS03(d3);
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not compute Texas deadline.");
    } finally {
      setBusy(false);
    }
  };

  const applyNotice = async (nid: string, decision: "applies" | "not_applicable", suggestedDate?: string | null) => {
    setBusy(true);
    setErr("");
    try {
      const trig = suggestedDate && suggestedDate <= todayIso ? suggestedDate : triggerDateForAction;
      const d3 = await api.putS03(id, {
        notice_decision: {
          id: nid,
          decision,
          status: "sent",
          trigger_date: decision === "applies" ? trig : undefined,
        },
      });
      setS03(d3);
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not compute notice deadline.");
    } finally {
      setBusy(false);
    }
  };

  const computeServedAnswerClock = async () => {
    setBusy(true);
    setErr("");
    try {
      const d3 = await api.putS03(id, { served_on: servedTriggerIso });
      setS03(d3);
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not compute Answer deadline.");
    } finally {
      setBusy(false);
    }
  };

  const reanalyze = async () => {
    setBusy(true);
    setErr("");
    try {
      const d3 = await api.analyzeS03(id);
      setS03(d3);
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not analyze story for deadlines.");
    } finally {
      setBusy(false);
    }
  };

  const dayItems = byDate[selectedIso] ?? { clocks: [], facts: [] };
  const claimOptions = (s03?.claim_options ?? []).filter((o) => o.decision !== "not_applicable");
  const noticeOptions = (s03?.notice_options ?? []).filter((o) => o.decision !== "not_applicable");
  const families = s03?.claim_families ?? [];

  const innerCalendar = (
    <>
        {/* Header */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            padding: props.embedded ? "6px 4px 10px" : "11px 16px",
            background: props.embedded ? "transparent" : "linear-gradient(90deg, #1f3350, #2c2117)",
            borderBottom: "1px solid rgba(212,168,67,0.45)",
          }}
        >
          <span style={{ fontSize: 12.5, letterSpacing: 1.2, color: "#e8c46b", fontWeight: 700 }}>
            📅 CASE WALL CALENDAR
            {liveClocksCount > 0 ? ` · ${liveClocksCount} LIVE CLOCK${liveClocksCount === 1 ? "" : "S"}` : ""}
            {pastClocks.length > 0 ? ` · ⚠ ${pastClocks.length} PAST WINDOW` : ""}
          </span>
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <a
              className="chip chip-mini doc-link"
              href={`/api/v2/cases/${id}/calendar.ics`}
              download
              title="Download Apple, Google & Outlook calendar file (.ics)"
            >
              📅 Add to Phone Calendar
            </a>
            {!props.embedded ? (
              <button type="button" className="chip chip-mini" onClick={props.onClose}>
                🏛️ Grand Hall
              </button>
            ) : null}
          </div>
        </div>

        {(caseData?.track || "civil") === "eviction" ? (
          (() => {
            const evSub = (evictionSummary?.subtrack || "landlord_eviction").toLowerCase();
            const saveEv = async (patch: Record<string, unknown>, advanceGate = true) => {
              setBusy(true);
              try {
                const res = await api.saveEvictionMeta(id, patch);
                setEvictionSummary(res);
                if (advanceGate) bumpGate();
              } finally {
                setBusy(false);
              }
            };
            const subLabels: Record<string, string> = {
              landlord_eviction: "Landlord Eviction",
              tenant_defense: "Tenant Defense / 5d Appeal",
              squatter: "Squatter (4d Summary)",
              repair_remedy: "Repair & Remedy (7d)",
              lockout_deposit: "Lockout / Deposit (30d)",
            };
            const isCares = Boolean(evictionSummary?.meta?.covered_property);
            const isFirstLate = evictionSummary?.meta?.prior_late === false;
            const noticeLabel = isCares
              ? "30-Day CARES Notice to Vacate"
              : isFirstLate
                ? "3-Day Notice to Pay or Vacate (§ 24.005)"
                : "3-Day Notice to Vacate (§ 24.005)";

            const presuitDoc = evDocChain?.presuit_doc ?? {
              id: "tx_evict_01_notice_to_vacate_3day",
              title: noticeLabel,
              date_field: "notice_to_vacate_date",
            };
            const leadDoc = evDocChain?.lead_doc ?? {
              id: "tx_evict_02_eviction_petition_510",
              title: "Sworn Original Petition for Eviction (TRCP 510)",
              date_field: "petition_filed_date",
            };
            const hasPresuitGate = Boolean(evDocChain ? evDocChain.presuit_doc : true);
            const presuitQ = evDocChain?.presuit_question || `1. Have you posted / delivered the ${noticeLabel}?`;
            const leadQ = evDocChain?.lead_question || "2. Have you filed an Eviction Petition yet?";
            const branchBadge = evDocChain?.branch_label || (subLabels[evSub] || "Landlord Eviction");

            const handleEvDocUpload = async (file: File, kind: "petition" | "notice") => {
              setBusy(true);
              setErr("");
              try {
                const targetDoc = kind === "petition" ? leadDoc : presuitDoc;
                await api.uploadExhibit(id, file);
                await saveEv({ [targetDoc.date_field]: selectedIso });
                setSvcNotice(
                  `✓ ${targetDoc.title} uploaded (${file.name}) & date set to ${selectedIso} — statutory clock armed.`,
                );
              } catch (e) {
                setErr(e instanceof ApiError ? e.message : "Could not upload document.");
              } finally {
                setBusy(false);
              }
            };

            return (
              <div
                style={{
                  padding: "12px 20px",
                  background: "linear-gradient(90deg, rgba(6,78,59,0.34), rgba(30,58,138,0.28))",
                  borderBottom: "1px solid rgba(52,211,153,0.45)",
                  display: "flex",
                  flexDirection: "column",
                  gap: 10,
                  fontSize: 12.5,
                }}
              >
                <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
                  <b style={{ color: "#6ee7b7" }}>
                    🏠 TEXAS HOUSING &amp; EVICTIONS · SB 38 / TRCP 510 (EFF. 2026)
                  </b>
                  <span className="chip chip-mini chip-on" style={{ cursor: "default" }}>
                    ✓ {branchBadge}
                  </span>
                </div>

                {/* Branch-Driven Document-Truth Gate Funnel */}
                <div
                  style={{
                    display: "flex",
                    flexDirection: "column",
                    gap: 8,
                    padding: "10px 12px",
                    borderRadius: 9,
                    background: "rgba(15,23,42,0.65)",
                    border: "1px solid rgba(52,211,153,0.38)",
                  }}
                >
                  {hasPresuitGate ? (
                    <>
                      <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: 8 }}>
                        <b style={{ color: "#f8fafc", fontSize: 13 }}>{presuitQ}</b>
                        <button
                          type="button"
                          disabled={busy}
                          className={evNoticePosted === "yes" ? "chip chip-mini chip-on" : "chip chip-mini"}
                          onClick={() => setEvNoticePosted("yes")}
                        >
                          {evNoticePosted === "yes" ? "✓ " : ""}Yes — Upload Notice
                        </button>
                        <button
                          type="button"
                          disabled={busy}
                          className={evNoticePosted === "no" ? "chip chip-mini chip-on" : "chip chip-mini"}
                          onClick={() => {
                            setEvNoticePosted("no");
                            setEvPetitionFiled(null);
                          }}
                        >
                          {evNoticePosted === "no" ? "✓ " : ""}No — Not Yet
                        </button>
                      </div>

                      {evNoticePosted === "no" ? (
                        <div
                          style={{
                            padding: "10px 12px",
                            borderRadius: 9,
                            background: "rgba(16,185,129,0.14)",
                            border: "1px solid rgba(52,211,153,0.55)",
                            display: "flex",
                            flexDirection: "column",
                            gap: 8,
                          }}
                        >
                          <b style={{ color: "#6ee7b7", fontSize: 13 }}>
                            ✅ We have you covered — start with your {presuitDoc.title}
                          </b>
                          <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
                            <a
                              className="tap tap-go doc-link"
                              href={`/api/v2/library42/${presuitDoc.id}/pdf`}
                              download
                            >
                              ⬇ Download {presuitDoc.title} (.pdf)
                            </a>
                            {evDocChain?.presuit_doc_2 ? (
                              <a
                                className="chip chip-mini doc-link"
                                href={`/api/v2/library42/${evDocChain.presuit_doc_2.id}/pdf`}
                                download
                              >
                                ⬇ Next: {evDocChain.presuit_doc_2.title} (.pdf)
                              </a>
                            ) : null}
                            <button
                              type="button"
                              className="chip chip-mini"
                              disabled={busy}
                              onClick={() => saveEv({ [presuitDoc.date_field]: selectedIso })}
                            >
                              📅 Preview Clock If Sent Today ({selectedIso})
                            </button>
                          </div>
                        </div>
                      ) : null}

                      {evNoticePosted === "yes" ? (
                        <DropZone
                          busy={busy}
                          label={`📂 Upload ${presuitDoc.title} & Proof of Delivery (sets Date: ${selectedIso})`}
                          hint="Tap the delivery date on the calendar below first if different from today."
                          accept=".pdf,.txt,image/*"
                          onFile={(f) => void handleEvDocUpload(f, "notice")}
                        />
                      ) : null}
                    </>
                  ) : null}

                  {(!hasPresuitGate || evNoticePosted === "yes") ? (
                    <div
                      style={{
                        display: "flex",
                        flexDirection: "column",
                        gap: 8,
                        paddingTop: hasPresuitGate ? 8 : 0,
                        borderTop: hasPresuitGate ? "1px solid rgba(148,163,184,0.22)" : "none",
                      }}
                    >
                      <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: 8 }}>
                        <b style={{ color: "#f8fafc", fontSize: 13 }}>{leadQ}</b>
                        <button
                          type="button"
                          disabled={busy}
                          className={evPetitionFiled === "yes" ? "chip chip-mini chip-on" : "chip chip-mini"}
                          onClick={() => setEvPetitionFiled("yes")}
                        >
                          {evPetitionFiled === "yes" ? "✓ " : ""}Yes — Upload Filing
                        </button>
                        <button
                          type="button"
                          disabled={busy}
                          className={evPetitionFiled === "no" ? "chip chip-mini chip-on" : "chip chip-mini"}
                          onClick={() => setEvPetitionFiled("no")}
                        >
                          {evPetitionFiled === "no" ? "✓ " : ""}No — Need Forms
                        </button>
                      </div>

                      {evPetitionFiled === "yes" ? (
                        <DropZone
                          busy={busy}
                          label={`📂 Upload File-Stamped ${leadDoc.title} (sets Date: ${selectedIso})`}
                          hint="Tap the filing date on the calendar below first if different from today."
                          accept=".pdf,.txt,image/*"
                          onFile={(f) => void handleEvDocUpload(f, "petition")}
                        />
                      ) : null}

                      {evPetitionFiled === "no" ? (
                        <div
                          style={{
                            padding: "10px 12px",
                            borderRadius: 9,
                            background: "rgba(30,58,138,0.28)",
                            border: "1px solid rgba(96,165,250,0.45)",
                            display: "flex",
                            flexDirection: "column",
                            gap: 8,
                          }}
                        >
                          <b style={{ color: "#93c5fd", fontSize: 12.5 }}>
                            📦 Next Court Documents for {branchBadge}
                          </b>
                          <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
                            <a
                              className="tap tap-go doc-link"
                              href={`/api/v2/library42/${leadDoc.id}/pdf`}
                              download
                            >
                              ⬇ Lead: {leadDoc.title} (.pdf)
                            </a>
                            {(evDocChain?.companion_docs || []).map((cd) => (
                              <a
                                key={cd.id}
                                className="chip chip-mini doc-link"
                                href={`/api/v2/library42/${cd.id}/pdf`}
                                download
                              >
                                ⬇ Companion: {cd.title} (.pdf)
                              </a>
                            ))}
                          </div>
                        </div>
                      ) : null}
                    </div>
                  ) : null}
                </div>
              </div>
            );
          })()
        ) : null}

        {(caseData?.track || "civil") === "criminal" ? (
          <div
            style={{
              padding: "12px 20px",
              background: "linear-gradient(90deg, rgba(127,29,29,0.28), rgba(30,58,138,0.28))",
              borderBottom: "1px solid rgba(248,113,113,0.45)",
              display: "flex",
              flexDirection: "column",
              gap: 8,
              fontSize: 12.5,
            }}
          >
            <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
              <b style={{ color: "#fca5a5" }}>
                ⚖️ TEXAS CRIMINAL &amp; RECORD-CLEARING CLOCKS ({(criminalSummary?.subtrack || "expunction").toUpperCase()})
              </b>
              <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                {(
                  [
                    ["expunction", "Expunction (Ch. 55A)"],
                    ["nondisclosure", "Nondisclosure (Ch. 411)"],
                    ["defense_prep", "Active Defense Prep"],
                    ["code_cure", "City Code Cure"],
                  ] as const
                ).map(([sub, lbl]) => (
                  <button
                    key={sub}
                    type="button"
                    disabled={busy}
                    className={(criminalSummary?.subtrack || "expunction") === sub ? "chip chip-mini chip-on" : "chip chip-mini"}
                    onClick={async () => {
                      setBusy(true);
                      try {
                        const res = await api.saveCriminalMeta(id, { subtrack: sub, arrest_date: selectedIso <= todayIso ? selectedIso : todayIso });
                        setCriminalSummary(res);
                      } finally {
                        setBusy(false);
                      }
                    }}
                  >
                    {lbl}
                  </button>
                ))}
              </div>
            </div>
            {criminalSummary?.sixth_amendment_notice ? (
              <div style={{ padding: "8px 10px", borderRadius: 8, background: "rgba(185,28,28,0.26)", border: "1px solid #f87171", color: "#fecaca", fontSize: 12 }}>
                <b>🛡️ {criminalSummary.sixth_amendment_notice}</b>
              </div>
            ) : null}
            <div style={{ fontSize: 11.5, color: "#fde68a" }}>
              <b>5th Amendment Shield:</b> {criminalSummary?.fifth_amendment_notice || "Never type self-incriminating admissions into public worksheets (U.S. Const. Amend. V)."}
            </div>
            {(criminalSummary?.clocks || []).length > 0 ? (
              <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
                {(criminalSummary?.clocks || []).map((ck) => (
                  <div
                    key={ck.kind}
                    style={{
                      padding: "6px 10px",
                      borderRadius: 8,
                      background: "rgba(15,23,42,0.78)",
                      border: "1px solid rgba(242,193,78,0.45)",
                      fontSize: 11.5,
                    }}
                  >
                    <b>{ck.label}:</b> {ck.due_display} <span style={{ color: "#93c5fd" }}>({ck.rule_cite})</span>
                  </div>
                ))}
              </div>
            ) : criminalSummary?.subtrack === "code_cure" ? (
              <div
                style={{
                  padding: "6px 10px",
                  borderRadius: 8,
                  background: "rgba(15,23,42,0.78)",
                  border: "1px solid rgba(52,211,153,0.45)",
                  fontSize: 11.5,
                  color: "#d1fae5",
                }}
              >
                <b>Municipal Code &amp; Ordinance Cure (CCP Ch. 45A):</b> Upload dated before/after compliance photos in Station 4 Evidence Vault &amp; submit your Code Compliance Dismissal Request before your court appearance date.
              </div>
            ) : null}
          </div>
        ) : null}

        {(caseData?.track || "civil") === "family" ? (
          <div
            style={{
              margin: "12px 16px 0",
              padding: "12px 14px",
              borderRadius: 10,
              background: "rgba(30, 58, 138, 0.24)",
              border: "1px solid rgba(96, 165, 250, 0.45)",
              display: "flex",
              flexDirection: "column",
              gap: 8,
              fontSize: 12,
            }}
          >
            <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", justifyContent: "space-between", gap: 6 }}>
              <b style={{ color: "#93c5fd" }}>
                👨‍👩‍👧 TEXAS FAMILY CLOCKS &amp; CLERICAL SUPPORT ESTIMATOR (Tex. Fam. Code § 154.125)
              </b>
              <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                {famDocChain?.branch_label ? (
                  <span className="chip chip-mini chip-on" style={{ cursor: "default" }}>
                    ✓ {famDocChain.branch_label}
                  </span>
                ) : null}
                {familySummary?.minor_initials?.length ? (
                  <span className="chip chip-mini chip-on" style={{ cursor: "default" }}>
                    TRCP 21c Minors: {familySummary.minor_initials.join(", ")}
                  </span>
                ) : null}
              </div>
            </div>

            {famDocChain?.lead_doc ? (
              <div
                style={{
                  display: "flex",
                  flexDirection: "column",
                  gap: 8,
                  padding: "9px 11px",
                  borderRadius: 8,
                  background: "rgba(15,23,42,0.65)",
                  border: "1px solid rgba(96,165,250,0.4)",
                }}
              >
                <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: 8 }}>
                  <b style={{ color: "#f8fafc", fontSize: 12.5 }}>{famDocChain.lead_question}</b>
                  <button
                    type="button"
                    disabled={busy}
                    className={famPetitionFiled === "yes" ? "chip chip-mini chip-on" : "chip chip-mini"}
                    onClick={() => setFamPetitionFiled("yes")}
                  >
                    {famPetitionFiled === "yes" ? "✓ " : ""}Yes — Upload File-Stamped Copy
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    className={famPetitionFiled === "no" ? "chip chip-mini chip-on" : "chip chip-mini"}
                    onClick={() => setFamPetitionFiled("no")}
                  >
                    {famPetitionFiled === "no" ? "✓ " : ""}No — Need Forms
                  </button>
                </div>

                {famPetitionFiled === "yes" ? (
                  <DropZone
                    busy={busy}
                    label={`📂 Upload File-Stamped ${famDocChain.lead_doc.title} (sets Date: ${selectedIso})`}
                    hint="Tap the filing date on the calendar below first if different from today. Arms the 60-day Divorce wait (§ 6.702) / 14-day TRO / 30-day Disclosures."
                    accept=".pdf,.txt,image/*"
                    onFile={async (f) => {
                      setBusy(true);
                      setErr("");
                      try {
                        await api.uploadExhibit(id, f);
                        const res = await api.saveFamilyMeta(id, { [famDocChain.lead_doc!.date_field]: selectedIso } as Record<string, unknown>);
                        setFamilySummary(res);
                        setSvcNotice(`✓ ${famDocChain.lead_doc!.title} uploaded (${f.name}) & date set to ${selectedIso}.`);
                        bumpGate();
                      } catch (e) {
                        setErr(e instanceof ApiError ? e.message : "Could not upload Family filing.");
                      } finally {
                        setBusy(false);
                      }
                    }}
                  />
                ) : null}

                {famPetitionFiled === "no" ? (
                  <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                    <a
                      className="tap tap-go doc-link"
                      href={`/api/v2/library42/${famDocChain.lead_doc.id}/pdf`}
                      download
                    >
                      ⬇ Lead: {famDocChain.lead_doc.title} (.pdf)
                    </a>
                    {famDocChain.waiver_doc ? (
                      <a
                        className="chip chip-mini doc-link"
                        href={`/api/v2/library42/${famDocChain.waiver_doc.id}/pdf`}
                        download
                      >
                        ⬇ {famDocChain.waiver_doc.title} (.pdf)
                      </a>
                    ) : null}
                    {(famDocChain.companion_docs || []).map((cd) => (
                      <a
                        key={cd.id}
                        className="chip chip-mini doc-link"
                        href={`/api/v2/library42/${cd.id}/pdf`}
                        download
                      >
                        ⬇ {cd.title} (.pdf)
                      </a>
                    ))}
                  </div>
                ) : null}
              </div>
            ) : null}
            {familySummary?.clocks?.length ? (
              <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                {familySummary.clocks.map((fc) => (
                  <div
                    key={fc.kind}
                    style={{
                      padding: "6px 8px",
                      borderRadius: 6,
                      background: fc.severity === "defect" ? "rgba(185, 28, 28, 0.35)" : "rgba(15, 23, 42, 0.65)",
                      border: fc.severity === "defect" ? "1px solid #ef4444" : "1px solid rgba(148,163,184,0.3)",
                    }}
                  >
                    <b>{fc.label}</b> · Due: <b>{fc.due_date}</b> ({fc.rule_cite}) — <span style={{ opacity: 0.9 }}>{fc.basis}</span>
                  </div>
                ))}
              </div>
            ) : (
              <div style={{ color: "#cbd5e1", fontSize: 11.5 }}>
                60-Day Divorce Waiting Period (§ 6.702) and 30-Day Financial Disclosures (TRCP 194.2(c)) compute automatically once file-stamped dates are logged.
              </div>
            )}
            <div style={{ display: "flex", flexWrap: "wrap", gap: 6, alignItems: "center" }}>
              <span style={{ color: "#cbd5e1", fontWeight: 700 }}>Children:</span>
              {[1, 2, 3, 4, 5].map((n) => {
                const curKids = Number(caseData?.family_meta?.num_children ?? familySummary?.guideline_support.num_children ?? 0);
                return (
                  <button
                    key={n}
                    type="button"
                    disabled={busy}
                    className={curKids === n ? "chip chip-mini chip-on" : "chip chip-mini"}
                    onClick={async () => {
                      setBusy(true);
                      try {
                        const updated = await api.saveS01(id, {
                          family_meta: { ...(caseData?.family_meta || {}), has_children: true, num_children: n },
                        });
                        setCase(updated);
                        setFamilySummary(await api.getFamilySummary(id));
                      } finally {
                        setBusy(false);
                      }
                    }}
                  >
                    {n === 5 ? "5+" : String(n)}
                  </button>
                );
              })}
              <span style={{ color: "#cbd5e1", fontWeight: 700, marginLeft: 8 }}>Other Household Kids (§ 154.129):</span>
              {[0, 1, 2].map((ok) => {
                const curOther = Number(caseData?.family_meta?.other_household_children ?? familySummary?.other_household_children ?? 0);
                return (
                  <button
                    key={ok}
                    type="button"
                    disabled={busy}
                    className={curOther === ok ? "chip chip-mini chip-on" : "chip chip-mini"}
                    onClick={async () => {
                      setBusy(true);
                      try {
                        const updated = await api.saveS01(id, {
                          family_meta: { ...(caseData?.family_meta || {}), other_household_children: ok },
                        });
                        setCase(updated);
                        setFamilySummary(await api.getFamilySummary(id));
                      } finally {
                        setBusy(false);
                      }
                    }}
                  >
                    {ok === 2 ? "2+" : String(ok)}
                  </button>
                );
              })}
              <span style={{ color: "#cbd5e1", fontWeight: 700, marginLeft: 8 }}>Net Monthly Resources:</span>
              {[900, 2500, 4000, 6000, 9000, 11700].map((amt) => {
                const curRes = Number(caseData?.family_meta?.net_monthly_resources ?? 0);
                return (
                  <button
                    key={amt}
                    type="button"
                    disabled={busy}
                    className={curRes === amt ? "chip chip-mini chip-on" : "chip chip-mini"}
                    onClick={async () => {
                      setBusy(true);
                      try {
                        const updated = await api.saveS01(id, {
                          family_meta: { ...(caseData?.family_meta || {}), net_monthly_resources: amt },
                        });
                        setCase(updated);
                        setFamilySummary(await api.getFamilySummary(id));
                      } finally {
                        setBusy(false);
                      }
                    }}
                  >
                    ${amt.toLocaleString("en-US")}{amt === 900 ? " Low-Inc" : amt === 11700 ? "+ Cap" : ""}
                  </button>
                );
              })}
            </div>
            {familySummary && familySummary.guideline_support.estimated_monthly_support > 0 ? (
              <div style={{ padding: "6px 10px", borderRadius: 6, background: "rgba(15,23,42,0.7)", color: "#fef08a", display: "flex", flexDirection: "column", gap: 4 }}>
                <div>
                  <b>Clerical Guideline Estimate ({familySummary.guideline_support.rate_pct}%):</b>{" "}
                  ${familySummary.guideline_support.estimated_monthly_support.toLocaleString("en-US", { minimumFractionDigits: 2 })}/mo
                  {familySummary.guideline_support.low_income_table_applied ? " (Low-Income Table § 154.125(c))" : ""}
                  {familySummary.guideline_support.cap_applied ? " ($11,700 Cap eff. Sept 1, 2025)" : ""}
                </div>
                <div style={{ fontSize: 11, color: "#cbd5e1" }}>
                  Medical cap (9%, § 154.181): ~${(familySummary.guideline_support.medical_reasonable_cost_cap ?? 0).toFixed(2)}/mo ·
                  Dental cap (1.5%, § 154.1815): ~${(familySummary.guideline_support.dental_reasonable_cost_cap ?? 0).toFixed(2)}/mo ·{" "}
                  {familySummary.guideline_support.disclaimer}
                </div>
              </div>
            ) : null}
            <div style={{ fontSize: 11, color: "#94a3b8" }}>
              <b>Expanded SPO Default (≤ 50 mi · Tex. Fam. Code § 153.3171):</b> 1st, 3rd &amp; 5th weekends (Fri dismissal → Mon drop-off) · Thu overnights · Alternating holidays · 30d summer. (51–100 mi: Standard SPO § 153.312 · &gt;100 mi: 42d summer § 153.313.)
            </div>
          </div>
        ) : null}

        <div style={{ padding: "16px 20px", display: "flex", flexDirection: "column", gap: 14 }}>
          {/* Shared "What's Due Next" Countdown Agenda (All Tracks) */}
          {agendaClocks.length > 0 ? (
            <div
              style={{
                padding: "10px 12px",
                borderRadius: 10,
                background: "rgba(15, 23, 42, 0.72)",
                border: "1px solid rgba(212, 168, 67, 0.35)",
                display: "flex",
                flexDirection: "column",
                gap: 6,
              }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", fontSize: 11.5 }}>
                <b style={{ color: "#e8c46b", letterSpacing: 0.6 }}>⏱ WHAT&apos;S DUE NEXT (TAP ANY DEADLINE TO JUMP ON CALENDAR)</b>
                <span style={{ color: "#94a3b8" }}>{agendaClocks.length} active</span>
              </div>
              <div style={{ display: "flex", flexDirection: "column", gap: 5 }}>
                {agendaClocks.slice(0, 5).map((ck) => {
                  const isDefect = defectKinds.has(ck.kind);
                  const isPast = Boolean(ck.due_date) && ck.due_date < todayIso && ck.status !== "satisfied";
                  const badge = isDefect
                    ? "⚠️ DEFECT"
                    : ck.days_left === 0
                      ? "🔴 TODAY"
                      : ck.days_left > 0
                        ? `⏰ ${ck.days_left}d left`
                        : ck.status === "satisfied"
                          ? "✓ Met"
                          : `⚠ ${Math.abs(ck.days_left)}d ago`;
                  return (
                    <button
                      key={`${ck.kind}-${ck.due_date}`}
                      type="button"
                      onClick={() => ck.due_date && /^\d{4}-\d{2}-\d{2}$/.test(ck.due_date) && jumpToIso(ck.due_date)}
                      style={{
                        textAlign: "left",
                        padding: "7px 10px",
                        borderRadius: 8,
                        cursor: "pointer",
                        background: isDefect
                          ? "rgba(185, 28, 28, 0.32)"
                          : isPast
                            ? "rgba(180, 83, 9, 0.24)"
                            : "rgba(30, 41, 59, 0.82)",
                        border: isDefect
                          ? "1px solid #f87171"
                          : isPast
                            ? "1px solid #f59e0b"
                            : "1px solid rgba(52, 211, 153, 0.4)",
                        color: isDefect ? "#fecaca" : "#f8fafc",
                        fontSize: 12,
                        display: "flex",
                        flexWrap: "wrap",
                        justifyContent: "space-between",
                        gap: 6,
                      }}
                    >
                      <span>
                        <b style={{ marginRight: 6 }}>{badge}</b>
                        <b>{ck.label}</b> · {ck.due_display}
                      </span>
                      <span style={{ color: "#93c5fd", fontSize: 11 }}>{ck.rule_cite}</span>
                    </button>
                  );
                })}
              </div>
            </div>
          ) : null}

          {pastClocks.length > 0 ? (
            <div
              style={{
                padding: "10px 14px",
                borderRadius: 10,
                background: "rgba(180, 83, 9, 0.28)",
                border: "1.5px solid #f59e0b",
                color: "#fef3c7",
                fontSize: 12.5,
              }}
            >
              <b>⚠ {pastClocks.length} Computed Date{pastClocks.length === 1 ? " Is" : "s Are"} Past Today ({todayIso})</b>
              <div style={{ fontSize: 11.5, marginTop: 3 }}>
                One or more computed statutory deadlines already passed. Verify accrual dates, tolling, discovery rule, or fraudulent concealment exceptions (Tex. Civ. Prac. &amp; Rem. Code Ch. 16) with a licensed Texas attorney before relying on these dates.
              </div>
            </div>
          ) : null}
          {caseData.role === "defendant" && clocks.some((c) => c.kind === "answer" && c.status !== "satisfied") ? (
            (() => {
              const ans = clocks.find((c) => c.kind === "answer" && c.status !== "satisfied")!;
              return (
                <div
                  style={{
                    padding: "10px 14px",
                    borderRadius: 10,
                    background: "rgba(239,68,68,0.16)",
                    border: "1.5px solid #ef4444",
                    color: "#fecaca",
                    fontSize: 13,
                  }}
                >
                  <b>⚠️ DEFAULT JUDGMENT WARNING ARMED · Answer Due {ans.due_display}</b>
                  <div style={{ fontSize: 11.5, marginTop: 3 }}>
                    {ans.rule_cite} · {ans.basis}
                    {ans.roll_note ? ` ${ans.roll_note}` : ""} — Missing this deadline allows Plaintiff to seek a Default Judgment.
                  </div>
                </div>
              );
            })()
          ) : null}
          {/* Month Navigation + Quick Deadline Jumps */}
          <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", justifyContent: "space-between", gap: 10 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <button type="button" className="chip chip-mini" onClick={prevMonth} aria-label="Previous month">
                ‹
              </button>
              <b style={{ fontSize: 16, minWidth: 155, textAlign: "center", color: "#fff8e8" }}>
                {MONTHS[month]} {year}
              </b>
              <button type="button" className="chip chip-mini" onClick={nextMonth} aria-label="Next month">
                ›
              </button>
              <button type="button" className="chip chip-mini" onClick={() => jumpToIso(todayIso)}>
                Today
              </button>
            </div>

            {uniqueClockChips.length > 0 ? (
              <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                {uniqueClockChips.slice(0, 4).map((ck) => {
                  const isPast = ck.due_date < todayIso;
                  return (
                    <button
                      key={ck.due_date}
                      type="button"
                      title={ck.labels.join(" · ")}
                      className={isPast ? "chip chip-mini" : "chip chip-mini chip-on"}
                      style={isPast ? { borderColor: "#f59e0b", color: "#fde68a" } : undefined}
                      onClick={() => jumpToIso(ck.due_date)}
                    >
                      {isPast ? "⚠ Past:" : "⏰"} {ck.due_display}{ck.count > 1 ? ` (${ck.count})` : ""}
                    </button>
                  );
                })}
              </div>
            ) : null}
          </div>

          {/* 7-Column Interactive Calendar Grid */}
          <div>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(7, minmax(0, 1fr))", gap: 6, marginBottom: 6 }}>
              {WEEKDAYS.map((w) => (
                <div
                  key={w}
                  style={{ textAlign: "center", fontSize: 11.5, fontWeight: 700, color: "#e8c46b", letterSpacing: 0.6 }}
                >
                  {w}
                </div>
              ))}
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "repeat(7, minmax(0, 1fr))", gap: 6 }}>
              {cells.map((day, idx) => {
                if (day === null) {
                  return <div key={`empty-${idx}`} style={{ minHeight: 54, borderRadius: 8, background: "rgba(255,255,255,0.02)" }} />;
                }
                const iso = toIso(year, month, day);
                const isSelected = iso === selectedIso;
                const isToday = iso === todayIso;
                const info = byDate[iso];
                const hasClock = Boolean(info?.clocks.length);
                const hasFact = Boolean(info?.facts.length);
                const hasNote = Boolean(notes[iso]);

                return (
                  <button
                    key={iso}
                    type="button"
                    onClick={() => setSelectedIso(iso)}
                    style={{
                      minHeight: 54,
                      padding: "6px 7px",
                      borderRadius: 8,
                      border: isSelected
                        ? "2px solid #f2c14e"
                        : isToday
                          ? "1px solid #60a5fa"
                          : "1px solid rgba(255,255,255,0.12)",
                      background: isSelected
                        ? "rgba(212,168,67,0.22)"
                        : hasClock
                          ? "rgba(239,68,68,0.16)"
                          : "rgba(31,58,95,0.24)",
                      color: "#f4efe4",
                      cursor: "pointer",
                      display: "flex",
                      flexDirection: "column",
                      alignItems: "flex-start",
                      justifyContent: "space-between",
                      textAlign: "left",
                    }}
                  >
                    <span style={{ fontSize: 13, fontWeight: isSelected || isToday ? 800 : 600 }}>{day}</span>
                    <div style={{ display: "flex", gap: 4, alignItems: "center", fontSize: 10.5 }}>
                      {hasClock ? <span title="Deadline" style={{ color: "#fca5a5" }}>●</span> : null}
                      {hasFact ? <span title="Case Event" style={{ color: "#93c5fd" }}>●</span> : null}
                      {hasNote ? <span title="Daily Note">📝</span> : null}
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Selected Day Daily Notes & Markers */}
          <div
            style={{
              padding: 14,
              borderRadius: 10,
              background: "rgba(18,25,38,0.92)",
              border: "1px solid rgba(212,168,67,0.4)",
              display: "flex",
              flexDirection: "column",
              gap: 10,
            }}
          >
            {dayItems.clocks.map((ck, i) => (
              <div
                key={`ck-${i}`}
                style={{
                  padding: "6px 10px",
                  borderRadius: 7,
                  background: "rgba(239,68,68,0.16)",
                  border: "1px solid rgba(248,113,113,0.4)",
                  fontSize: 12.5,
                }}
              >
                ⏰ <b>{ck.label}</b> — <b>{ck.due_display}</b> ({ck.rule_cite})
                {ck.roll_note ? (
                  <div style={{ fontSize: 11.5, color: "#e2e8f0", marginTop: 2 }}>↳ {ck.roll_note}</div>
                ) : null}
              </div>
            ))}

            {dayItems.facts.map((f) => (
              <div
                key={f.id}
                style={{
                  padding: "6px 10px",
                  borderRadius: 7,
                  background: "rgba(59,130,246,0.14)",
                  border: "1px solid rgba(96,165,250,0.35)",
                  fontSize: 12.5,
                }}
              >
                📌 {f.text}
              </div>
            ))}

            {noteOpen || Boolean(notes[selectedIso]) ? (
              <>
                <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
                  <b style={{ color: "#f2c14e", fontSize: 13.5 }}>📝 Daily Notes · {selectedIso}</b>
                  <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                    {savedFlash ? <span style={{ fontSize: 12, color: "#86efac" }}>✓ Saved</span> : null}
                    {!notes[selectedIso] ? (
                      <button type="button" className="chip chip-mini" onClick={() => setNoteOpen(false)}>
                        Hide
                      </button>
                    ) : null}
                  </div>
                </div>
                <textarea
                  data-optional-edit
                  rows={2}
                  value={draftNote}
                  onChange={(e) => setDraftNote(e.target.value)}
                  placeholder={`Add a daily note for ${selectedIso}…`}
                  style={{ width: "100%", borderRadius: 8, padding: 10, fontSize: 13.5 }}
                />
                <div style={{ display: "flex", justifyContent: "flex-end", gap: 8 }}>
                  {notes[selectedIso] ? (
                    <button
                      type="button"
                      className="chip chip-mini"
                      onClick={() => {
                        setDraftNote("");
                        const next = { ...notes };
                        delete next[selectedIso];
                        setNotes(next);
                        saveNotes(id, next);
                        setNoteOpen(false);
                      }}
                    >
                      Clear Note
                    </button>
                  ) : null}
                  <button type="button" className="chip chip-mini chip-on" onClick={handleSaveNote}>
                    💾 Save Note
                  </button>
                </div>
              </>
            ) : (
              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
                <button type="button" className="chip chip-mini" onClick={() => setNoteOpen(true)}>
                  📝 Add Note for {selectedIso}
                </button>
                {savedFlash ? <span style={{ fontSize: 12, color: "#86efac" }}>✓ Saved</span> : null}
              </div>
            )}
          </div>

          {/* Compact Stage 2 Clock Computation Strip (Civil Track Only — Family, Criminal & Eviction have native top bars) */}
          {(caseData.track || "civil") !== "family" && (caseData.track || "civil") !== "criminal" && (caseData.track || "civil") !== "eviction" ? (
          <div
            style={{
              padding: 12,
              borderRadius: 10,
              background: clocks.length > 0 ? "rgba(34,197,94,0.10)" : "rgba(31,58,95,0.26)",
              border: clocks.length > 0 ? "1px solid rgba(74,222,128,0.45)" : "1px solid rgba(212,168,67,0.45)",
              display: "flex",
              flexDirection: "column",
              gap: 8,
            }}
          >
            <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
              <b style={{ fontSize: 12.5, color: clocks.length > 0 ? "#86efac" : "#f2c14e" }}>
                {clocks.length > 0
                  ? `✓ ${clocks.length} ${((caseData as { jurisdiction?: string })?.jurisdiction || "TX") === "BC" ? "BC" : "Texas"} Deadline Clock${clocks.length === 1 ? "" : "s"} Active`
                  : `⏰ Compute ${((caseData as { jurisdiction?: string })?.jurisdiction || "TX") === "BC" ? "BC" : "Texas"} Deadline (using selected day ${triggerDateForAction})`}
              </b>
              <button type="button" className="chip chip-mini" disabled={busy} onClick={() => void reanalyze()}>
                ✨ Re-check Story
              </button>
            </div>

            {err ? <p className="error" style={{ margin: 0 }}>{err}</p> : null}

            {/* Surfaced LLM options with Accept & Compute / Cut */}
            {claimOptions.map((opt) => (
              <div
                key={opt.id}
                style={{
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "space-between",
                  gap: 8,
                  padding: "6px 9px",
                  borderRadius: 7,
                  background: "rgba(18,25,38,0.75)",
                  fontSize: 12.5,
                }}
              >
                <div>
                  <b>{opt.label}</b>{" "}
                  <span style={{ color: "#cbd5e1", fontSize: 11.5 }}>
                    ({opt.years} yr · {opt.trigger_date || opt.suggested_date || triggerDateForAction})
                  </span>
                </div>
                <div style={{ display: "flex", gap: 6, flexShrink: 0 }}>
                  {opt.decision !== "applies" ? (
                    <button
                      type="button"
                      className="chip chip-mini chip-on"
                      disabled={busy}
                      onClick={() => void applyClaim(opt.id, "applies", opt.suggested_date)}
                    >
                      ✓ Accept &amp; Compute
                    </button>
                  ) : !opt.trigger_date ? (
                    <button
                      type="button"
                      className="chip chip-mini"
                      disabled={busy}
                      onClick={() => void applyClaim(opt.id, "applies", triggerDateForAction)}
                    >
                      ✓ Accepted · Set Date ({triggerDateForAction})
                    </button>
                  ) : (
                    <span style={{ fontSize: 11.5, color: "#86efac", alignSelf: "center" }}>✓ Active</span>
                  )}
                  <button
                    type="button"
                    className="chip chip-mini"
                    disabled={busy}
                    onClick={() => void applyClaim(opt.id, "not_applicable", opt.suggested_date)}
                  >
                    ✕ Cut
                  </button>
                </div>
              </div>
            ))}

            {noticeOptions.map((opt) => (
              <div
                key={opt.id}
                style={{
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "space-between",
                  gap: 8,
                  padding: "6px 9px",
                  borderRadius: 7,
                  background: "rgba(44,33,23,0.55)",
                  fontSize: 12.5,
                }}
              >
                <div>
                  <b>{opt.label}</b>{" "}
                  <span style={{ color: "#cbd5e1", fontSize: 11.5 }}>
                    ({opt.wait_days}d · {opt.suggested_date || triggerDateForAction})
                  </span>
                </div>
                <div style={{ display: "flex", gap: 6, flexShrink: 0 }}>
                  {opt.decision !== "applies" || !opt.trigger_date ? (
                    <button
                      type="button"
                      className="chip chip-mini chip-on"
                      disabled={busy}
                      onClick={() => void applyNotice(opt.id, "applies", opt.suggested_date)}
                    >
                      ✓ Accept &amp; Compute
                    </button>
                  ) : (
                    <span style={{ fontSize: 11.5, color: "#86efac", alignSelf: "center" }}>✓ Active</span>
                  )}
                  <button
                    type="button"
                    className="chip chip-mini"
                    disabled={busy}
                    onClick={() => void applyNotice(opt.id, "not_applicable", opt.suggested_date)}
                  >
                    ✕ Cut
                  </button>
                </div>
              </div>
            ))}

            {/* Quick 1-tap computation right on the Calendar if no clocks yet */}
            {isDef ? (
              <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: 8 }}>
                <button
                  type="button"
                  className="chip chip-mini chip-on"
                  disabled={busy}
                  onClick={() => void computeServedAnswerClock()}
                >
                  ⏰ Compute Answer Deadline (Served {servedTriggerIso})
                </button>
              </div>
            ) : families.length > 0 ? (
              <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: 8 }}>
                <select
                  aria-label={((caseData as { jurisdiction?: string })?.jurisdiction || "TX") === "BC" ? "BC limitations claim family" : "Texas limitations claim family"}
                  value={quickClaim}
                  onChange={(e) => setQuickClaim(e.target.value)}
                  style={{
                    borderRadius: 8,
                    padding: "5px 8px",
                    fontSize: 12.5,
                    background: "#0f172a",
                    color: "#f4efe4",
                    border: "1px solid rgba(212,168,67,0.45)",
                  }}
                >
                  {families.map((fam) => (
                    <option key={fam.id} value={fam.id}>
                      {fam.label} ({fam.years} yr)
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  className="chip chip-mini chip-on"
                  disabled={busy}
                  onClick={() => void applyClaim(quickClaim, "applies", triggerDateForAction)}
                >
                  ⏰ Compute From {triggerDateForAction}
                </button>
              </div>
            ) : null}
          </div>
          ) : (
            err ? <p className="error" style={{ margin: 0 }}>{err}</p> : null
          )}

          {/* Service #2: Automated Deadline Alerts (Resend Email + optional SMS when live) & Service #1: 1-Click Certified Mail (Lob) */}
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: 10 }}>
            <div
              style={{
                padding: "10px 12px",
                borderRadius: 10,
                background: "rgba(31,58,95,0.28)",
                border: "1px solid rgba(148,163,184,0.28)",
                display: "flex",
                flexDirection: "column",
                gap: 7,
                fontSize: 12,
              }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6 }}>
                <b style={{ color: "#e8c46b" }}>
                  {alertState?.channels.sms === "live" ? "🔔 Deadline Alerts (Email & SMS)" : "🔔 Deadline Alerts (Email)"}
                </b>
                <span style={{ fontSize: 10.5, color: "#93c5fd" }}>
                  {alertState?.channels.email === "live" || alertState?.channels.sms === "live" ? "Active" : "Included"}
                </span>
              </div>
              <div style={{ fontSize: 11, color: "#cbd5e1" }}>
                Auto-reminds at <b>14d · 7d · 48h · Day-Of</b> before each computed court deadline.
              </div>
              <div style={{ fontSize: 11.5, color: "#e2e8f0", background: "rgba(15,23,42,0.55)", padding: "6px 8px", borderRadius: 6 }}>
                <div>Email: <b>{alertState?.email || "Add in Clerk Kiosk"}</b></div>
                {alertState?.channels.sms === "live" ? (
                  <div>SMS: <b>{alertState?.phone || "Add in Clerk Kiosk"}</b></div>
                ) : null}
              </div>
              <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                <button
                  type="button"
                  className={alertState?.email_opt_in ? "chip chip-mini chip-on" : "chip chip-mini"}
                  disabled={busy}
                  onClick={async () => {
                    setBusy(true);
                    setSvcNotice("");
                    try {
                      const next = await api.saveAlerts(id, { email: alertState?.email || "", email_opt_in: !alertState?.email_opt_in });
                      setAlertState(next);
                      setSvcNotice(next.email_opt_in ? "✓ Email deadline alerts enabled." : "Email alerts paused.");
                    } finally {
                      setBusy(false);
                    }
                  }}
                >
                  {alertState?.email_opt_in ? "✓ Email On" : "○ Email Off"}
                </button>
                {alertState?.channels.sms === "live" ? (
                  <button
                    type="button"
                    className={alertState?.sms_opt_in ? "chip chip-mini chip-on" : "chip chip-mini"}
                    disabled={busy}
                    onClick={async () => {
                      setBusy(true);
                      setSvcNotice("");
                      try {
                        const next = await api.saveAlerts(id, { phone: alertState?.phone || "", sms_opt_in: !alertState?.sms_opt_in });
                        setAlertState(next);
                        setSvcNotice(next.sms_opt_in ? "✓ SMS deadline alerts enabled." : "SMS alerts paused.");
                      } finally {
                        setBusy(false);
                      }
                    }}
                  >
                    {alertState?.sms_opt_in ? "✓ SMS On" : "○ SMS Off"}
                  </button>
                ) : null}
                <button
                  type="button"
                  className="chip chip-mini"
                  disabled={busy || (!alertState?.email_opt_in && !(alertState?.channels.sms === "live" && alertState?.sms_opt_in))}
                  onClick={async () => {
                    setBusy(true);
                    setSvcNotice("");
                    try {
                      const res = await api.sendTestAlert(id);
                      setAlertState(res.state);
                      setSvcNotice(`✓ Sent ${res.sent_count} test deadline alert(s).`);
                    } finally {
                      setBusy(false);
                    }
                  }}
                >
                  Send Test Alert
                </button>
              </div>
            </div>

            {(caseData.track || "civil") !== "family" && (caseData.track || "civil") !== "criminal" && (caseData.track || "civil") !== "eviction" ? (
            <div
              style={{
                padding: "10px 12px",
                borderRadius: 10,
                background: "rgba(31,58,95,0.28)",
                border: "1px solid rgba(148,163,184,0.28)",
                display: "flex",
                flexDirection: "column",
                gap: 7,
                fontSize: 12,
              }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6 }}>
                <b style={{ color: "#e8c46b" }}>{isBc ? "📬 Registered Mail (Canada Post Proof)" : "📬 Certified Mail (Return Receipt)"}</b>
                <span style={{ fontSize: 10.5, color: "#93c5fd" }}>
                  {mailState?.mode === "live" ? mailState.price_display : `${mailState?.price_display || "$19.00"} · Preview`}
                </span>
              </div>
              <div style={{ fontSize: 11, color: "#cbd5e1" }}>
                {isBc
                  ? "Prepares your formal BC demand/notice for Registered Mail and auto-files the Proof of Mailing PDF into Station 4 Evidence Vault."
                  : "Mails your pre-suit notice via USPS Certified Mail and auto-files the Proof of Mailing PDF into Station 4 Evidence Vault."}
              </div>
              <button
                type="button"
                className="chip chip-mini chip-on"
                onClick={() => setMailOpen((v) => !v)}
              >
                {mailOpen
                  ? (isBc ? "▾ Hide Registered Mail" : "▾ Hide Certified Mail")
                  : (isBc ? "▸ Prepare Registered Mail Notice" : "▸ Prepare & Send Certified Mail")}
              </button>
              {mailOpen ? (
                <div style={{ display: "flex", flexDirection: "column", gap: 6, marginTop: 2 }}>
                  <select
                    aria-label="Certified mail notice type"
                    value={noticeKind}
                    onChange={(e) => setNoticeKind(e.target.value)}
                    style={{ padding: "5px 8px", borderRadius: 6, background: "#0f172a", color: "#f8fafc", border: "1px solid rgba(148,163,184,0.35)", fontSize: 12 }}
                  >
                    {(mailState?.notice_types ?? []).map((nt) => (
                      <option key={nt.id} value={nt.id}>{nt.label} ({nt.rule})</option>
                    ))}
                  </select>
                  <div style={{ fontSize: 11.5, color: "#e2e8f0", background: "rgba(15,23,42,0.55)", padding: "6px 8px", borderRadius: 6 }}>
                    <div>To: <b>{mailState?.defaults.recipient_name || "Opposing Party (add in Kiosk)"}</b> · {mailState?.defaults.recipient_address || "Address on file"}</div>
                    <div>From: <b>{mailState?.defaults.sender_name || "Your Name (add in Kiosk)"}</b> · {mailState?.defaults.sender_address || "Return address on file"}</div>
                  </div>
                  <button
                    type="button"
                    className="tap tap-go"
                    disabled={busy || !mailState?.defaults.recipient_name || !mailState?.defaults.sender_name}
                    onClick={async () => {
                      setBusy(true);
                      setErr("");
                      setSvcNotice("");
                      try {
                        const res = await api.sendCertifiedMail(id, {
                          notice_kind: noticeKind,
                          recipient_name: mailState?.defaults.recipient_name || "",
                          recipient_address: mailState?.defaults.recipient_address || "Address On File, TX 78701",
                          sender_name: mailState?.defaults.sender_name || "",
                          sender_address: mailState?.defaults.sender_address || "Return Address On File, TX 78701",
                        });
                        const refreshed = await api.getCertifiedMail(id);
                        setMailState(refreshed);
                        bumpGate();
                        setSvcNotice(`✓ Certified Mail dispatched (${res.tracking_number}) — Proof PDF saved to Vault (${res.exhibit_code}).`);
                      } catch (e) {
                        setErr(e instanceof ApiError ? e.message : "Could not dispatch Certified Mail.");
                      } finally {
                        setBusy(false);
                      }
                    }}
                  >
                    📬 Send Certified Mail &amp; Save Proof to Vault
                  </button>
                </div>
              ) : null}
              {(mailState?.orders ?? []).length > 0 ? (
                <div style={{ fontSize: 11, color: "#86efac" }}>
                  ✓ {mailState!.orders.length} mailing(s) logged · Latest: <code>{mailState!.orders[0].tracking_number}</code> ({mailState!.orders[0].status})
                </div>
              ) : null}
            </div>
            ) : null}
          </div>

          {svcNotice ? <p className="run-badge" style={{ margin: 0 }}>{svcNotice}</p> : null}

          {props.onNextStep ? (
            <div style={{ display: "flex", justifyContent: "flex-end" }}>
              <button type="button" className="tap tap-go" onClick={props.onNextStep}>
                Continue to Evidence Binder →
              </button>
            </div>
          ) : null}
        </div>
    </>
  );

  if (props.embedded) return innerCalendar;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Interactive Case Wall Calendar"
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 78,
        background: "rgba(10, 14, 22, 0.86)",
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
          overflowY: "auto",
          background: "#141a24",
          border: "2px solid #d4a843",
          borderRadius: 14,
          boxShadow: "0 24px 70px rgba(0,0,0,0.78)",
          color: "#f4efe4",
        }}
      >
        {innerCalendar}
      </div>
    </div>
  );
}
