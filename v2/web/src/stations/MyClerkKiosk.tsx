import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError, type CaseGraphData, type CriminalSummaryData, type KitSpecData, type NextClericalQuestion, type PendingParseResult, type S02Data, type S03Data, type S04Data } from "../api";
import { GuidedKitCheckIn } from "../components/GuidedKitCheckIn";
import { speak, stopSpeaking } from "../edu/speak";
import { DropZone } from "../input/cards";
import { DateTap } from "../input/DateTap";
import { TenantEvictionIntakePilot } from "./TenantEvictionIntakePilot";
import { useUi } from "../store";

/**
 * Room 1 Center "MY CLERK" Self-Service Touchscreen Kiosk:
 * - Click mic ONCE to speak · Click mic TWICE (double-click) to type
 * - Drag & drop case files, served papers, receipts, photos, audio, or video (up to 500 MB)
 * - Live 2-tab review below the drop zone:
 *   1) Indexed Redacted Copy (TRCP 21c) with Accept / Cut + Copy
 *   2) Revealed Relevance & Deadlines (LLM-surfaced Texas rules & clocks) with Accept / Cut
 */
export function MyClerkKiosk(props: {
  onClose: () => void;
  onJumpStation?: (sid: string) => void;
  onNextStep?: () => void;
}) {
  const { caseData, setCase, bumpGate } = useUi();
  const [micListening, setMicListening] = useState(false);
  const [showTypeBox, setShowTypeBox] = useState(false);
  const [textInput, setTextInput] = useState("");
  const [micStatus, setMicStatus] = useState("");
  const [dragActive, setDragActive] = useState(false);
  const [reply, setReply] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [evictionPilotFallback, setEvictionPilotFallback] = useState(false);

  const [reviewTab, setReviewTab] = useState<"index" | "deadlines">("index");
  const [s02, setS02] = useState<S02Data | null>(null);
  const [s03, setS03] = useState<S03Data | null>(null);
  const [s04, setS04] = useState<S04Data | null>(null);
  const [graph, setGraph] = useState<CaseGraphData>({ statements: [], conflicts: [] });
  const [pendingServed, setPendingServed] = useState<PendingParseResult | null>(null);
  const [servedAccepted, setServedAccepted] = useState<Record<string, boolean>>({});
  const [jurisdictions, setJurisdictions] = useState<{ code: string; short_label: string }[]>([]);
  const [dismissedJurSug, setDismissedJurSug] = useState("");
  const [copied, setCopied] = useState(false);
  const [criminalSummary, setCriminalSummary] = useState<CriminalSummaryData | null>(null);
  const [activeKitSpec, setActiveKitSpec] = useState<KitSpecData | null>(null);
  const [nextQ, setNextQ] = useState<NextClericalQuestion | null>(null);
  const [activePrompt, setActivePrompt] = useState<string | null>(null);
  const [promptAnswer, setPromptAnswer] = useState("");
  const [entityHits, setEntityHits] = useState<
    { name: string; taxpayer_number: string; sos_file_number: string; address: string; status: string; comptroller_url: string }[]
  >([]);
  const [entitySearching, setEntitySearching] = useState(false);

  useEffect(() => {
    void api
      .getJurisdictions()
      .then((r) => {
        setJurisdictions(r.enabled || []);
      })
      .catch(() => null);
  }, []);

  const clickTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const recRef = useRef<{ stop: () => void } | null>(null);

  const id = caseData?.id ?? "";

  const refreshReview = useCallback(
    async (runAnalyze = false) => {
      if (!id) return;
      try {
        const [d2, d4, dg] = await Promise.all([
          api.getS02(id).catch(() => null),
          api.getS04(id).catch(() => null),
          api.getGraph(id).catch(() => null),
        ]);
        if (d2) setS02(d2);
        if (d4) setS04(d4);
        if (dg) setGraph(dg);
        const d3 = runAnalyze
          ? await api.analyzeS03(id).catch(() => api.getS03(id).catch(() => null))
          : await api.getS03(id).catch(() => null);
        if (d3) setS03(d3);
      } catch {
        // ignore if prep stations are not yet unlocked
      }
    },
    [id],
  );

  useEffect(() => {
    if (caseData && caseData.unlocked.includes("S02")) {
      void refreshReview(false);
    }
  }, [caseData?.id, caseData?.unlocked.length, refreshReview]);

  useEffect(() => {
    if (!id || !caseData?.unlocked.includes("S02")) return;
    void api.getS02NextQuestion(id).then(setNextQ).catch(() => null);
  }, [id, s02, caseData?.county, caseData?.role, caseData?.unlocked]);

  useEffect(() => {
    if (id && caseData?.track === "criminal") {
      void api.getCriminalSummary(id).then(setCriminalSummary).catch(() => null);
    }
  }, [id, caseData?.track]);

  useEffect(() => {
    if (!id) {
      setPendingServed(null);
      setServedAccepted({});
      return;
    }
    let cancelled = false;
    void api
      .getPendingServedPetition(id)
      .then((res) => {
        if (cancelled) return;
        const p = res?.pending ?? null;
        setPendingServed(p);
        const m: Record<string, boolean> = {};
        (p?.pending_fields || []).forEach((pf) => {
          m[pf.field] = false;
        });
        setServedAccepted(m);
      })
      .catch(() => null);
    return () => {
      cancelled = true;
    };
  }, [id]);

  if (!caseData) return null;
  const isTexasEviction =
    caseData.track === "eviction" &&
    ((caseData as { jurisdiction?: string }).jurisdiction || "TX").toUpperCase() === "TX";

  const ensurePrepUnlocked = async () => {
    if (!caseData.unlocked.includes("S02")) {
      const payload: { role?: string; court_tier?: string; posture?: string; unlock_prep: boolean } = {
        role: caseData.role || "plaintiff",
        posture: caseData.posture || "pre_suit",
        unlock_prep: true,
      };
      if (caseData.court_tier) payload.court_tier = caseData.court_tier;
      const updated = await api.saveS01(id, payload);
      setCase(updated);
    }
  };

  const toggleVoiceMic = () => {
    if (micListening && recRef.current) {
      recRef.current.stop();
      recRef.current = null;
      setMicListening(false);
      setMicStatus("");
      return;
    }
    const w = window as unknown as Record<
      string,
      new () => {
        continuous: boolean;
        interimResults: boolean;
        lang: string;
        onresult: ((ev: { resultIndex: number; results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal: boolean }> }) => void) | null;
        onerror: (() => void) | null;
        onend: (() => void) | null;
        start: () => void;
        stop: () => void;
      }
    >;
    const Ctor = w.SpeechRecognition || w.webkitSpeechRecognition;
    if (!Ctor) {
      setShowTypeBox(true);
      setMicStatus("Mic unavailable in this browser — type directly below.");
      return;
    }
    const rec = new Ctor();
    rec.continuous = true;
    rec.interimResults = true;
    rec.lang = "en-US";
    rec.onresult = (ev) => {
      let chunk = "";
      for (let i = ev.resultIndex; i < ev.results.length; i++) {
        if (ev.results[i].isFinal) chunk += (ev.results[i][0]?.transcript || "") + " ";
      }
      if (chunk.trim()) setTextInput((prev) => (prev ? `${prev.trim()} ${chunk.trim()}` : chunk.trim()));
    };
    rec.onerror = () => {
      setMicListening(false);
      setShowTypeBox(true);
      setMicStatus("Could not access mic — you can type directly below.");
    };
    rec.onend = () => {
      setMicListening(false);
      recRef.current = null;
    };
    recRef.current = rec;
    setMicListening(true);
    setMicStatus("Listening… click once to stop.");
    try {
      rec.start();
    } catch {
      setMicListening(false);
      setShowTypeBox(true);
    }
  };

  const handleMicClick = () => {
    if (clickTimerRef.current) {
      clearTimeout(clickTimerRef.current);
      clickTimerRef.current = null;
      setShowTypeBox((v) => !v);
      return;
    }
    clickTimerRef.current = setTimeout(() => {
      clickTimerRef.current = null;
      toggleVoiceMic();
    }, 240);
  };

  const submitKioskText = async (mode: "clerk_q" | "raw_story", overrideText?: string) => {
    const clean = (overrideText ?? textInput).trim();
    if (!clean) return;
    setErr("");
    setReply("");
    setNotice("");
    setBusy(true);
    try {
      await ensurePrepUnlocked();
      if (mode === "clerk_q") {
        const res = await api.askAssistant(id, "S08", clean);
        setReply(res.answer);
        speak(res.answer);
      } else {
        const d2 = await api.story(id, clean);
        setS02(d2);
        const refreshed = await api.getCase(id).catch(() => null);
        if (refreshed) setCase(refreshed);
        await refreshReview(true);
        bumpGate();
        setTextInput("");
        setShowTypeBox(false);
        const pii = d2.run?.pii_masked ?? 0;
        setNotice(
          `✓ Indexed & TRCP 21c-redacted (${d2.facts.length} facts · ${d2.parties.length} parties${pii > 0 ? ` · ${pii} sensitive item${pii === 1 ? "" : "s"} scrubbed` : ""}). Review & Accept or Cut below.`,
        );
        setReviewTab("index");
      }
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not process that right now.");
    } finally {
      setBusy(false);
    }
  };

  const handleDropFiles = async (files: FileList | File[]) => {
    const list = Array.from(files || []);
    if (!list.length) return;
    setErr("");
    setNotice("");
    setBusy(true);
    try {
      await ensurePrepUnlocked();
      let count = 0;
      let extractedDoc = false;
      for (const f of list) {
        const lower = f.name.toLowerCase();
        if (lower.endsWith(".pdf") || lower.endsWith(".txt")) {
          const d2 = await api.document(id, f);
          setS02(d2);
          extractedDoc = true;
          count += 1;
        } else {
          await api.uploadExhibit(id, f);
          count += 1;
        }
      }
      const refreshed = await api.getCase(id).catch(() => null);
      if (refreshed) setCase(refreshed);
      await refreshReview(extractedDoc);
      bumpGate();
      setNotice(
        `✓ Processed ${count} file${count === 1 ? "" : "s"} (TRCP 21c redacted). Review & Accept or Cut below.`,
      );
      setReviewTab("index");
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not upload dropped file.");
    } finally {
      setBusy(false);
    }
  };

  const acceptParty = async (pid: string) => {
    setBusy(true);
    try {
      const d2 = await api.confirmParty(id, pid);
      setS02(d2);
      const refreshed = await api.getCase(id).catch(() => null);
      if (refreshed) setCase(refreshed);
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not accept party.");
    } finally {
      setBusy(false);
    }
  };

  const editParty = async (pid: string, current: string) => {
    const next = window.prompt("Legal name exactly as it should appear on court papers:", current || "");
    if (next == null || !next.trim()) return;
    setBusy(true);
    try {
      const d2 = await api.confirmParty(id, pid, next.trim());
      setS02(d2);
      const refreshed = await api.getCase(id).catch(() => null);
      if (refreshed) setCase(refreshed);
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not edit party.");
    } finally {
      setBusy(false);
    }
  };

  const cutParty = async (pid: string) => {
    setBusy(true);
    try {
      const d2 = await api.rejectParty(id, pid);
      setS02(d2);
      const refreshed = await api.getCase(id).catch(() => null);
      if (refreshed) setCase(refreshed);
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not cut party.");
    } finally {
      setBusy(false);
    }
  };

  const acceptFact = async (fid: string) => {
    setBusy(true);
    try {
      const d2 = await api.confirmFact(id, fid);
      setS02(d2);
      const refreshed = await api.getCase(id).catch(() => null);
      if (refreshed) setCase(refreshed);
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not accept fact.");
    } finally {
      setBusy(false);
    }
  };

  const cutFact = async (fid: string) => {
    setBusy(true);
    try {
      const d2 = await api.rejectFact(id, fid);
      setS02(d2);
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not cut fact.");
    } finally {
      setBusy(false);
    }
  };

  const cutExhibit = async (exId: string) => {
    setBusy(true);
    try {
      const d4 = await api.deleteExhibit(id, exId);
      setS04(d4);
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not remove file.");
    } finally {
      setBusy(false);
    }
  };

  const acceptStatement = async (sid: string) => {
    setBusy(true);
    try {
      setGraph(await api.confirmStatement(id, sid));
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not accept statement.");
    } finally {
      setBusy(false);
    }
  };

  const cutStatement = async (sid: string) => {
    setBusy(true);
    try {
      setGraph(await api.deleteStatement(id, sid));
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not cut statement.");
    } finally {
      setBusy(false);
    }
  };

  const acceptConflict = async (cid: string) => {
    setBusy(true);
    try {
      setGraph(await api.confirmConflict(id, cid));
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not accept comparison.");
    } finally {
      setBusy(false);
    }
  };

  const cutConflict = async (cid: string) => {
    setBusy(true);
    try {
      setGraph(await api.deleteConflict(id, cid));
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not cut comparison.");
    } finally {
      setBusy(false);
    }
  };

  const decideClaim = async (cid: string, decision: "applies" | "not_applicable", suggestedDate: string | null) => {
    setBusy(true);
    try {
      const d3 = await api.putS03(id, {
        claim_decision: { id: cid, decision, trigger_date: suggestedDate || undefined },
      });
      setS03(d3);
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not update claim relevance.");
    } finally {
      setBusy(false);
    }
  };

  const decideNotice = async (nid: string, decision: "applies" | "not_applicable", suggestedDate: string | null) => {
    setBusy(true);
    try {
      const d3 = await api.putS03(id, {
        notice_decision: {
          id: nid,
          decision,
          status: suggestedDate ? "sent" : "not_yet",
          trigger_date: suggestedDate || undefined,
        },
      });
      setS03(d3);
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not update notice deadline.");
    } finally {
      setBusy(false);
    }
  };

  const parties = s02?.parties ?? [];
  const facts = s02?.facts ?? [];
  const exhibits = s04?.exhibits ?? [];
  const statements = graph.statements ?? [];
  const conflicts = graph.conflicts ?? [];
  const claimOptions = (s03?.claim_options ?? []).filter((o) => o.decision !== "not_applicable");
  const noticeOptions = (s03?.notice_options ?? []).filter((o) => o.decision !== "not_applicable");
  const clocks = s03?.clocks ?? [];

  const indexCount = parties.length + facts.length + statements.length + conflicts.length + exhibits.length;
  const undecidedDeadlines =
    claimOptions.filter((o) => o.decision !== "applies").length +
    noticeOptions.filter((o) => o.decision !== "applies").length;
  const deadlineCount = undecidedDeadlines + clocks.length;

  const copyRedactedIndex = async () => {
    const lines: string[] = [
      `COURTFORGE TX — INDEXED & REDACTED INTAKE COPY (TRCP 21c)`,
      `Track: ${(caseData.role || "plaintiff").toUpperCase()} | Court: ${s02?.court_name || caseData.court_tier || "county"} | County: ${s02?.county || caseData.county || "TBD"}`,
      s02?.cause_number || caseData.cause_number ? `Cause No.: ${s02?.cause_number || caseData.cause_number}` : "",
      "",
      "PARTIES:",
      ...(parties.length ? parties.map((p, i) => `  ${i + 1}. [${p.side}] ${p.name}${p.service_agent ? ` (Agent: ${p.service_agent})` : ""}${p.confirmed ? " (Accepted)" : " (Pending)"}`) : ["  (none yet)"]),
      "",
      "INDEXED FACTS, DATES & AMOUNTS:",
      ...(facts.length
        ? facts.map(
            (f, i) =>
              `  ${i + 1}. ${f.occurred_on ? `[${f.occurred_on}] ` : ""}${f.text}${f.amount != null ? ` ($${f.amount.toLocaleString()})` : ""}${f.confirmed ? " (Accepted)" : " (Pending)"}`,
          )
        : ["  (none yet)"]),
      "",
      "FILED EXHIBITS:",
      ...(exhibits.length ? exhibits.map((ex) => `  - ${ex.exhibit_code}: ${ex.label || ex.filename}`) : ["  (none yet)"]),
    ].filter((l) => l !== "");
    try {
      await navigator.clipboard.writeText(lines.join("\n"));
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setNotice("Could not copy automatically — select the indexed text below.");
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="My Clerk Self-Service Kiosk"
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 82,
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
          width: "min(840px, 95vw)",
          maxHeight: "90vh",
          overflowY: "auto",
          background: "#141a24",
          border: "2px solid #d4a843",
          borderRadius: 14,
          boxShadow: "0 24px 70px rgba(0,0,0,0.75)",
          color: "#f4efe4",
        }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            padding: "11px 16px",
            background: "linear-gradient(90deg, #1f3350, #2c2117)",
            borderBottom: "1px solid rgba(212,168,67,0.45)",
          }}
        >
          <span style={{ fontSize: 12.5, letterSpacing: 1.2, color: "#e8c46b", fontWeight: 700 }}>
            {(caseData.track || "civil") === "criminal"
              ? "⚖️ TEXAS CRIMINAL & RECORD-CLEARING INTAKE · SUB-TRACK, STORY & PENDING CARDS"
              : (caseData.track || "civil") === "eviction"
                ? "🏠 TEXAS HOUSING & EVICTIONS INTAKE · LANDLORD / TENANT & TRCP 510"
                : (caseData.track || "civil") === "family"
                  ? "👨‍👩‍👧 TEXAS FAMILY & CUSTODY INTAKE · ROLE, STORY & PENDING CARDS"
                  : "⚖️ TEXAS CIVIL INTAKE · ROLE, STORY & PENDING CARDS"}
          </span>
          <button
            type="button"
            className="chip chip-mini"
            onClick={() => {
              stopSpeaking();
              props.onClose();
            }}
          >
            ✕ Close
          </button>
        </div>

        <div style={{ padding: "18px 20px", display: "flex", flexDirection: "column", gap: 14 }}>
          {isTexasEviction && !evictionPilotFallback ? (
            <TenantEvictionIntakePilot
              caseId={id}
              busy={busy}
              setBusy={setBusy}
              onFallback={() => setEvictionPilotFallback(true)}
            />
          ) : (
          <>
          {isTexasEviction && evictionPilotFallback ? (
            <button type="button" className="chip chip-mini" onClick={() => setEvictionPilotFallback(false)}>
              ← Back to story-first tenant intake
            </button>
          ) : null}
          {/* 1-Tap Role Gate (Authoritative — Never Guessed) */}
          <div
            style={{
              display: "flex",
              flexWrap: "wrap",
              alignItems: "center",
              justifyContent: "space-between",
              gap: 10,
              padding: "10px 14px",
              borderRadius: 10,
              background: "rgba(18, 25, 38, 0.92)",
              border: caseData.role || caseData.track === "criminal" ? "1px solid rgba(74,222,128,0.45)" : "1.5px solid #f2c14e",
            }}
          >
            <div>
              <div style={{ fontSize: 11.5, fontWeight: 800, color: "#f2c14e", letterSpacing: 0.6 }}>
                {caseData.track === "criminal"
                  ? "1 · SELECT YOUR CRIMINAL SUB-TRACK"
                  : caseData.track === "eviction"
                    ? "1 · SELECT LANDLORD OR TENANT SIDE (TRCP 510)"
                    : "1 · SELECT YOUR ROLE FIRST (NEVER GUESSED)"}
              </div>
              <div style={{ fontSize: 11.5, color: "#cbd5e1" }}>
                {caseData.track === "criminal"
                  ? "Choose your Texas criminal or record-clearing path below before speaking, typing, or dropping papers."
                  : caseData.track === "eviction"
                    ? caseData.role === "defendant"
                      ? "🛡️ Tenant side active — 3-Day Notice Defect Check, Answer & Strict 5-Day Appeal (TRCP 510.19) armed."
                      : caseData.role === "plaintiff"
                        ? "🏠 Landlord side active — 3-Day Notice to Vacate (§ 24.005), JP Eviction Petition & SCRA armed."
                        : "Tap Landlord or Tenant below before speaking, typing, or dropping papers."
                    : caseData.track === "family"
                    ? caseData.role === "defendant"
                      ? "🛡️ Respondent track active — Family Answer & 30-Day Financial Disclosures (TRCP 194.2(c)) armed."
                      : caseData.role === "plaintiff"
                        ? "👨‍👩‍👧 Petitioner track active — 60-Day Wait (§ 6.702), TRCP 21c Minor Privacy & Support Summary armed."
                        : "Tap Petitioner or Respondent below before speaking, typing, or dropping papers."
                    : caseData.role === "defendant"
                      ? "🛡️ Defendant track active — Answer Deadline & Default Warning armed."
                      : caseData.role === "plaintiff"
                        ? "⚔️ Plaintiff track active — Limitations & Damages Ledger armed."
                        : "Tap one button below before speaking, typing, or dropping papers."}
              </div>
            </div>
            {jurisdictions.length > 1 ? (
              <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap", marginBottom: 8 }}>
                <span style={{ fontSize: 12, fontWeight: 700, color: "#93c5fd" }}>🏛️ Jurisdiction:</span>
                {jurisdictions.map((j) => {
                  const activeJur = ((caseData as { jurisdiction?: string }).jurisdiction || "TX") === j.code;
                  return (
                    <button
                      key={j.code}
                      type="button"
                      disabled={busy}
                      className={activeJur ? "chip chip-mini chip-on" : "chip chip-mini"}
                      onClick={async () => {
                        setBusy(true);
                        setErr("");
                        try {
                          const updated = await api.saveS01(id, {
                            jurisdiction: j.code,
                            court_tier: j.code === "BC" ? "supreme" : "jp",
                          });
                          setCase(updated);
                          bumpGate();
                          await refreshReview(false);
                        } catch (e) {
                          setErr(e instanceof ApiError ? e.message : "Could not switch jurisdiction.");
                        } finally {
                          setBusy(false);
                        }
                      }}
                    >
                      {j.short_label}
                    </button>
                  );
                })}
              </div>
            ) : null}
            {jurisdictions.length > 1 &&
            s02?.pending_jurisdiction &&
            s02.pending_jurisdiction.code !== ((caseData as { jurisdiction?: string }).jurisdiction || "TX") &&
            dismissedJurSug !== s02.pending_jurisdiction.code ? (
              <div
                style={{
                  marginBottom: 8,
                  padding: "8px 10px",
                  borderRadius: 8,
                  background: "rgba(212, 168, 67, 0.16)",
                  border: "1.5px solid #d4a843",
                  display: "flex",
                  flexWrap: "wrap",
                  alignItems: "center",
                  justifyContent: "space-between",
                  gap: 8,
                  fontSize: 12,
                }}
              >
                <div>
                  <b style={{ color: "#f2c14e" }}>
                    ⏳ PENDING · Detected {s02.pending_jurisdiction.label}
                  </b>{" "}
                  from your intake ({s02.pending_jurisdiction.signals.join(", ")}) — switch cartridge?
                </div>
                <div style={{ display: "flex", gap: 6 }}>
                  <button
                    type="button"
                    disabled={busy}
                    className="chip chip-mini chip-on"
                    onClick={async () => {
                      const targetCode = s02.pending_jurisdiction!.code;
                      setBusy(true);
                      setErr("");
                      try {
                        const updated = await api.saveS01(id, {
                          jurisdiction: targetCode,
                          court_tier: targetCode === "BC" ? "supreme" : "jp",
                        });
                        setCase(updated);
                        bumpGate();
                        await refreshReview(true);
                      } catch (e) {
                        setErr(e instanceof ApiError ? e.message : "Could not switch jurisdiction.");
                      } finally {
                        setBusy(false);
                      }
                    }}
                  >
                    ✓ Switch to {s02.pending_jurisdiction.code}
                  </button>
                  <button
                    type="button"
                    className="chip chip-mini"
                    onClick={() => setDismissedJurSug(s02.pending_jurisdiction!.code)}
                  >
                    Keep {(caseData as { jurisdiction?: string }).jurisdiction || "TX"}
                  </button>
                </div>
              </div>
            ) : null}
            {/* Universal Courthouse Kiosk Welcome Strip (auto-collapses once facts are indexed) */}
            {!(s02?.facts?.length) && (caseData.track || "civil") !== "eviction" ? (
              <div
                style={{
                  padding: "10px 12px",
                  borderRadius: 10,
                  background: "linear-gradient(135deg, rgba(31,58,95,0.42), rgba(24,33,49,0.72))",
                  border: "1px solid rgba(232,196,107,0.45)",
                  display: "flex",
                  flexDirection: "column",
                  gap: 6,
                  fontSize: 12,
                }}
              >
                <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", justifyContent: "space-between", gap: 6 }}>
                  <b style={{ color: "#f2c14e", fontSize: 12.5 }}>
                    {(caseData.track || "civil") === "family"
                      ? "👨‍👩‍👧 Texas Family & Custody Check-In"
                      : (caseData.track || "civil") === "eviction"
                        ? "🏠 Texas Housing & Evictions Check-In (TRCP 510)"
                        : (caseData.track || "civil") === "criminal"
                          ? "⚖️ Texas Criminal & Record-Clearing Check-In"
                          : "⚖️ Texas Civil Check-In"}
                  </b>
                  <span className="chip chip-mini chip-on" style={{ cursor: "default" }}>
                    {(caseData.track || "civil") === "family"
                      ? "Family & Custody Wing"
                      : (caseData.track || "civil") === "eviction"
                        ? "Housing & Evictions Wing (JP · TRCP 510)"
                        : (caseData.track || "civil") === "criminal"
                          ? "Criminal & Record-Clearing Wing"
                          : "Civil Courthouse Wing"}
                  </span>
                </div>
                <div style={{ color: "#dbeafe", lineHeight: 1.4 }}>
                  <b>How it works:</b> (1) Choose your side below and speak, type, or drop papers · (2) Tap <b>✓ Accept</b> or <b>✕ Cut</b> on extracted facts, clocks &amp; evidence · (3) Leave with your <b>eFile Attorney Handoff / Brief (.zip + Step Card)</b> and <b>Trial-Ready Case Binder (.pdf)</b>.
                </div>
                <div style={{ fontSize: 11, color: "#94a3b8" }}>
                  Clerical prep &amp; court-rules education — nothing is saved until you tap Accept.
                </div>
              </div>
            ) : null}
            {caseData.track === "criminal" ? (
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))", gap: 8, width: "100%" }}>
                {(
                  [
                    ["expunction", "Expunction · Ch. 55A"],
                    ["nondisclosure", "Nondisclosure · Ch. 411"],
                    ["defense_prep", "Active Defense Prep"],
                    ["code_cure", "City Code Cure"],
                  ] as const
                ).map(([subtrack, label]) => (
                  <button
                    key={subtrack}
                    type="button"
                    disabled={busy}
                    className={(criminalSummary?.subtrack || "expunction") === subtrack ? "chip chip-on" : "chip"}
                    style={{ padding: "10px 12px", fontWeight: 700, fontSize: 12.5 }}
                    onClick={async () => {
                      setBusy(true);
                      setErr("");
                      try {
                        const res = await api.saveCriminalMeta(id, { subtrack });
                        setCriminalSummary(res);
                        bumpGate();
                      } catch (e) {
                        setErr(e instanceof ApiError ? e.message : "Could not update criminal sub-track.");
                      } finally {
                        setBusy(false);
                      }
                    }}
                  >
                    {label}
                  </button>
                ))}
              </div>
            ) : (
              <GuidedKitCheckIn
                caseId={id}
                busy={busy}
                setBusy={setBusy}
                setErr={setErr}
                onRefresh={() => refreshReview(false)}
                onJumpStation={props.onJumpStation}
                onSpecLoaded={setActiveKitSpec}
                onFileUpload={(f) => handleDropFiles([f])}
              />
            )}
          </div>

          {/* Defendant Fast-Path: 1-Tap Date Served + PENDING Served Petition Drop */}
          {caseData.role === "defendant" && caseData.track !== "criminal" ? (
            <div
              style={{
                padding: "12px 14px",
                borderRadius: 10,
                background: "rgba(31,58,95,0.28)",
                border: "1px solid rgba(212,168,67,0.45)",
                display: "flex",
                flexDirection: "column",
                gap: 10,
              }}
            >
              <DateTap
                label="🛡️ Date you were served (auto-computes your Texas Answer Deadline & Default Warning)"
                value={s03?.served_on ?? null}
                max={s03?.today}
                onPick={async (served_on) => {
                  setBusy(true);
                  setErr("");
                  try {
                    const d3 = await api.putS03(id, { served_on });
                    setS03(d3);
                    const refreshed = await api.getCase(id).catch(() => null);
                    if (refreshed) setCase(refreshed);
                    bumpGate();
                    setNotice("✓ Date served recorded — Answer Deadline & Default Warning live on Wall Calendar.");
                  } catch (e) {
                    setErr(e instanceof ApiError ? e.message : "Could not save served date.");
                  } finally {
                    setBusy(false);
                  }
                }}
              />
              {clocks.find((c) => c.kind === "answer" && c.status !== "satisfied") ? (
                (() => {
                  const ac = clocks.find((c) => c.kind === "answer" && c.status !== "satisfied")!;
                  return (
                    <div
                      style={{
                        padding: "8px 10px",
                        borderRadius: 8,
                        background: "rgba(239,68,68,0.16)",
                        border: "1px solid #ef4444",
                        fontSize: 12.5,
                        color: "#fecaca",
                      }}
                    >
                      <b>⚠️ DEFAULT WARNING ARMED · Answer Due {ac.due_display}</b> ({ac.rule_cite})
                    </div>
                  );
                })()
              ) : null}
              <DropZone
                busy={busy}
                label="📥 Drop Served Petition / Citation (Extracts Caption, Cause # & Court as PENDING)"
                hint="Nothing is written until you tap ✓ Accept below."
                accept=".pdf,.txt"
                onFile={async (f) => {
                  setBusy(true);
                  setErr("");
                  setNotice("");
                  try {
                    const parsed = await api.parseServedPetition(id, f);
                    setPendingServed(parsed);
                    const m: Record<string, boolean> = {};
                    parsed.pending_fields.forEach((pf) => {
                      m[pf.field] = false;
                    });
                    setServedAccepted(m);
                    setNotice(parsed.notice);
                  } catch (e) {
                    setErr(e instanceof ApiError ? e.message : "Could not parse served petition.");
                  } finally {
                    setBusy(false);
                  }
                }}
              />
              {pendingServed ? (
                <div
                  style={{
                    padding: 10,
                    borderRadius: 9,
                    background: "rgba(15,22,34,0.92)",
                    border: "1.5px solid #d4a843",
                    display: "flex",
                    flexDirection: "column",
                    gap: 8,
                  }}
                >
                  <b style={{ fontSize: 12, color: "#f2c14e" }}>
                    ⏳ PENDING REVIEW · {pendingServed.filename} (Nothing written yet)
                  </b>
                  {pendingServed.pending_fields.map((pf) => {
                    const keep = Boolean(servedAccepted[pf.field]);
                    return (
                      <div
                        key={pf.field}
                        style={{
                          display: "flex",
                          alignItems: "center",
                          justifyContent: "space-between",
                          gap: 8,
                          padding: "6px 8px",
                          borderRadius: 7,
                          background: "rgba(31,58,95,0.28)",
                          border: keep ? "1px solid rgba(74,222,128,0.5)" : "1px solid rgba(255,255,255,0.12)",
                        }}
                      >
                        <div style={{ fontSize: 12.5 }}>
                          <b>{pf.label}:</b> {pf.value}
                          <div style={{ fontSize: 11, color: "#94a3b8" }}>
                            Page {pf.page}, Line {pf.line} · &ldquo;{pf.excerpt}&rdquo;
                          </div>
                        </div>
                        <button
                          type="button"
                          className={keep ? "chip chip-mini chip-on" : "chip chip-mini"}
                          onClick={() => setServedAccepted((prev) => ({ ...prev, [pf.field]: !keep }))}
                        >
                          {keep ? "✓ Accepted" : "☐ Tap to Accept"}
                        </button>
                      </div>
                    );
                  })}
                  <div style={{ display: "flex", gap: 8 }}>
                    <button
                      type="button"
                      className="tap tap-go"
                      disabled={busy}
                      onClick={async () => {
                        setBusy(true);
                        setErr("");
                        try {
                          const accepted = pendingServed.pending_fields
                            .filter((pf) => servedAccepted[pf.field])
                            .map((pf) => ({ field: pf.field, value: pf.value }));
                          const res = await api.commitServedPetition(id, pendingServed.order_id, accepted);
                          setPendingServed(null);
                          setNotice(res.notice);
                          const refreshed = await api.getCase(id).catch(() => null);
                          if (refreshed) setCase(refreshed);
                          bumpGate();
                          await refreshReview(false);
                        } catch (e) {
                          setErr(e instanceof ApiError ? e.message : "Could not commit served petition fields.");
                        } finally {
                          setBusy(false);
                        }
                      }}
                    >
                      ✓ Confirm &amp; Write to Record
                    </button>
                    <button
                      type="button"
                      className="chip chip-mini"
                      disabled={busy}
                      onClick={async () => {
                        const oid = pendingServed.order_id;
                        setPendingServed(null);
                        setServedAccepted({});
                        await api.dismissServedPetition(id, oid).catch(() => null);
                      }}
                    >
                      ✕ Cancel
                    </button>
                  </div>
                </div>
              ) : null}
            </div>
          ) : null}

          {/* Smart Clerical Gap-Filling Prompt ("Teach It You" — 1 missing Texas clerical fact at a time) */}
          {(caseData.track || "civil") !== "eviction" &&
          (caseData.role || caseData.track === "criminal") &&
          nextQ &&
          !nextQ.done &&
          nextQ.question ? (
            <div
              style={{
                padding: "10px 14px",
                borderRadius: 10,
                background: "linear-gradient(135deg, rgba(20,40,70,0.72), rgba(24,33,49,0.9))",
                border: "1px solid rgba(96,165,250,0.45)",
                display: "flex",
                flexDirection: "column",
                gap: 6,
              }}
            >
              <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", justifyContent: "space-between", gap: 6 }}>
                <span style={{ fontSize: 11.5, fontWeight: 800, color: "#93c5fd", letterSpacing: 0.4 }}>
                  🧭 NEXT CLERICAL FACT TO FILL
                </span>
                {nextQ.rule ? <span className="rule">{nextQ.rule}</span> : null}
              </div>
              <div style={{ fontSize: 13, color: "#f8fafc", fontWeight: 600, lineHeight: 1.4 }}>{nextQ.question}</div>
              {nextQ.hint ? <div style={{ fontSize: 11.5, color: "#cbd5e1", lineHeight: 1.35 }}>{nextQ.hint}</div> : null}
              {nextQ.quick_prompts?.length ? (
                <div style={{ display: "flex", flexDirection: "column", gap: 8, marginTop: 2 }}>
                  <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                    {nextQ.quick_prompts.map((qp) => {
                      const on = activePrompt === qp;
                      return (
                        <button
                          key={qp}
                          type="button"
                          className={on ? "chip chip-mini chip-on" : "chip chip-mini"}
                          disabled={busy}
                          onClick={() => {
                            setActivePrompt(on ? null : qp);
                            setPromptAnswer("");
                            setEntityHits([]);
                          }}
                        >
                          + {qp.trim()}
                        </button>
                      );
                    })}
                  </div>
                  {activePrompt ? (
                    <div
                      style={{
                        padding: "9px 11px",
                        borderRadius: 8,
                        background: "rgba(15,23,42,0.85)",
                        border: "1px solid rgba(242,193,78,0.5)",
                        display: "flex",
                        flexDirection: "column",
                        gap: 7,
                      }}
                    >
                      <div style={{ fontSize: 12, fontWeight: 700, color: "#fef3c7" }}>
                        {nextQ.field === "opposing_party"
                          ? `Who? (${activePrompt.trim()} …)`
                          : `Complete: ${activePrompt.trim()} …`}
                      </div>
                      <div style={{ display: "flex", flexWrap: "wrap", gap: 6, alignItems: "center" }}>
                        <input
                          data-optional-edit
                          autoFocus
                          type="text"
                          value={promptAnswer}
                          onChange={(e) => setPromptAnswer(e.target.value)}
                          onKeyDown={(e) => {
                            if (e.key === "Enter" && promptAnswer.trim().length >= 2 && !busy) {
                              e.preventDefault();
                              const full = `${activePrompt.trim()} ${promptAnswer.trim()}`;
                              setActivePrompt(null);
                              setPromptAnswer("");
                              void submitKioskText("raw_story", full);
                            }
                          }}
                          placeholder={
                            nextQ.field === "opposing_party"
                              ? "Full name or exact Business / LLC name (e.g. QuickMove Van Lines LLC)"
                              : "Type answer..."
                          }
                          style={{ flex: "1 1 220px", borderRadius: 7, padding: "7px 10px", fontSize: 13 }}
                        />
                        <button
                          type="button"
                          className="tap tap-go"
                          disabled={busy || promptAnswer.trim().length < 2}
                          onClick={() => {
                            const full = `${activePrompt.trim()} ${promptAnswer.trim()}`;
                            setActivePrompt(null);
                            setPromptAnswer("");
                            setEntityHits([]);
                            void submitKioskText("raw_story", full);
                          }}
                        >
                          ✓ Save &amp; Next →
                        </button>
                      </div>
                      {nextQ.field === "opposing_party" ? (
                        <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                          <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                            <button
                              type="button"
                              className="chip chip-mini"
                              disabled={entitySearching || promptAnswer.trim().length < 2}
                              onClick={async () => {
                                setEntitySearching(true);
                                try {
                                  const res = await api.searchTxEntities(promptAnswer.trim());
                                  setEntityHits(res.results || []);
                                } catch {
                                  setEntityHits([]);
                                } finally {
                                  setEntitySearching(false);
                                }
                              }}
                            >
                              {entitySearching ? "Searching TX Registry…" : "🔍 Search TX Entities"}
                            </button>
                            <a
                              href="https://mycpa.cpa.state.tx.us/coa/"
                              target="_blank"
                              rel="noreferrer"
                              className="chip chip-mini"
                              style={{ textDecoration: "none" }}
                            >
                              🏢 TX Comptroller (Registered Agent) ↗
                            </a>
                          </div>
                          {entityHits.length > 0 ? (
                            <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                              {entityHits.map((ent) => (
                                <button
                                  key={`${ent.taxpayer_number}-${ent.name}`}
                                  type="button"
                                  className="chip chip-mini"
                                  style={{ textAlign: "left", justifyContent: "space-between", display: "flex", flexWrap: "wrap", gap: 6 }}
                                  onClick={() => {
                                    const formatted = [
                                      ent.name,
                                      ent.sos_file_number ? `TX SOS #${ent.sos_file_number}` : "",
                                      ent.address,
                                    ]
                                      .filter(Boolean)
                                      .join(" — ");
                                    setPromptAnswer(formatted);
                                    setEntityHits([]);
                                  }}
                                >
                                  <span>
                                    <b>{ent.name}</b>
                                    {ent.sos_file_number ? ` · SOS #${ent.sos_file_number}` : ""}
                                    {ent.address ? ` · ${ent.address}` : ""}
                                  </span>
                                  <span style={{ color: "#6ee7b7" }}>{ent.status}</span>
                                </button>
                              ))}
                            </div>
                          ) : null}
                        </div>
                      ) : null}
                    </div>
                  ) : null}
                </div>
              ) : null}
            </div>
          ) : null}

          {/* Unified Speak · Type · Drag & Drop Intake Card (hidden on Eviction track — Lease/Doc upload lives inside gated Step 3) */}
          {(caseData.track || "civil") !== "eviction" ? (
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragActive(true);
            }}
            onDragLeave={() => setDragActive(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragActive(false);
              if (e.dataTransfer?.files?.length) void handleDropFiles(e.dataTransfer.files);
            }}
            style={{
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              gap: 10,
              padding: "18px 16px",
              borderRadius: 12,
              background: dragActive ? "rgba(212,168,67,0.16)" : "rgba(31,58,95,0.32)",
              border: dragActive ? "2px dashed #f2c14e" : "1px solid rgba(212,168,67,0.5)",
              opacity: caseData.role || caseData.track === "criminal" ? 1 : 0.5,
              pointerEvents: caseData.role || caseData.track === "criminal" ? "auto" : "none",
              transition: "all 0.2s ease",
            }}
          >
            <div style={{ display: "flex", alignItems: "center", justifyContent: "center", gap: 14, flexWrap: "wrap" }}>
              <button
                type="button"
                disabled={busy}
                onClick={handleMicClick}
                aria-label="Click once to speak, double-click to type"
                style={{
                  width: 74,
                  height: 74,
                  borderRadius: "50%",
                  border: micListening ? "3px solid #f2c14e" : "2px solid #d4a843",
                  background: micListening ? "rgba(212,168,67,0.32)" : "rgba(20,30,48,0.9)",
                  color: "#fff8e8",
                  fontSize: 30,
                  cursor: "pointer",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                }}
              >
                {micListening ? "⏹" : "🎙️"}
              </button>
              <label
                style={{
                  display: "inline-flex",
                  alignItems: "center",
                  gap: 8,
                  padding: "11px 16px",
                  borderRadius: 999,
                  background: "rgba(15,23,42,0.85)",
                  border: "1.5px dashed rgba(212,168,67,0.65)",
                  color: "#fde68a",
                  fontSize: 13,
                  fontWeight: 800,
                  cursor: busy ? "not-allowed" : "pointer",
                }}
              >
                <span>📂 Drop or Upload Files</span>
                <input
                  type="file"
                  accept=".pdf,.txt,image/*,video/*,audio/*"
                  multiple
                  disabled={busy}
                  style={{ display: "none" }}
                  onChange={(e) => {
                    if (e.target.files?.length) void handleDropFiles(e.target.files);
                    e.target.value = "";
                  }}
                />
              </label>
            </div>
            <div style={{ fontSize: 13.5, fontWeight: 700, textAlign: "center" }}>
              {micListening
                ? "Listening… click once to stop"
                : dragActive
                  ? "Drop files here to index & redact (TRCP 21c)"
                  : "Click once to Speak · Click twice to Type · Drop or Upload Files"}
            </div>
            <div className="hint" style={{ margin: 0, textAlign: "center" }}>
              {activeKitSpec?.drop_zone_label
                ? `${activeKitSpec.drop_zone_label.replace(/^📂\s*/, "")} — `
                : ""}
              PDF, TXT, images, audio, or video (up to 500 MB). Auto-redacts PII (TRCP 21c), indexes facts, and reveals{" "}
              {((caseData as { jurisdiction?: string }).jurisdiction || "TX") === "BC"
                ? "BC Supreme Court"
                : "Texas"}{" "}
              deadlines below.
            </div>
            {micStatus ? <div className="hint" style={{ margin: 0, color: "#7dd3fc" }}>{micStatus}</div> : null}

            {showTypeBox || textInput ? (
              <div style={{ width: "100%", display: "flex", flexDirection: "column", gap: 8 }}>
                <textarea
                  data-optional-edit
                  rows={3}
                  value={textInput}
                  onChange={(e) => setTextInput(e.target.value)}
                  placeholder="Speak or type your clerk question or case story…"
                  style={{ width: "100%", borderRadius: 8, padding: 10, fontSize: 13.5 }}
                />
                <div style={{ display: "flex", flexWrap: "wrap", gap: 8, justifyContent: "flex-end" }}>
                  <button
                    type="button"
                    className="chip chip-mini"
                    onClick={() => {
                      setTextInput("");
                      setShowTypeBox(false);
                    }}
                  >
                    Clear
                  </button>
                  <button
                    type="button"
                    className="chip chip-mini chip-on"
                    disabled={busy || textInput.trim().length < 4}
                    onClick={() => void submitKioskText("clerk_q")}
                  >
                    💬 Ask My Clerk
                  </button>
                  <button
                    type="button"
                    className="tap tap-go"
                    disabled={busy || textInput.trim().length < 10}
                    onClick={() => void submitKioskText("raw_story")}
                  >
                    ⚡ Index, Redact &amp; Reveal Deadlines
                  </button>
                </div>
              </div>
            ) : null}
          </div>
          ) : null}

          {reply ? (
            <div className="locker" style={{ borderColor: "rgba(212,168,67,0.55)" }}>
              <div className="edu-head">
                <b style={{ color: "#f2c14e" }}>🖥️ My Clerk Answer</b>
                <button type="button" className="chip chip-mini" onClick={() => stopSpeaking()}>
                  ⏹ Stop Audio
                </button>
              </div>
              <p style={{ margin: "6px 0 0", fontSize: 13.5, lineHeight: 1.5 }}>{reply}</p>
            </div>
          ) : null}

          {notice ? <p className="run-badge">{notice}</p> : null}
          {err ? <p className="error">{err}</p> : null}

          {/* Indexed Redacted Copy & Revealed Relevance / Deadlines (auto-hides until at least 1 item exists) */}
          {indexCount + deadlineCount > 0 ? (
          <div
            style={{
              borderRadius: 12,
              background: "rgba(18, 25, 38, 0.9)",
              border: "1px solid rgba(212,168,67,0.38)",
              padding: 14,
              display: "flex",
              flexDirection: "column",
              gap: 12,
            }}
          >
            <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
              <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
                <button
                  type="button"
                  className={reviewTab === "index" ? "chip chip-mini chip-on" : "chip chip-mini"}
                  onClick={() => setReviewTab("index")}
                >
                  📋 Indexed Redacted Copy ({indexCount})
                </button>
                <button
                  type="button"
                  className={reviewTab === "deadlines" ? "chip chip-mini chip-on" : "chip chip-mini"}
                  onClick={() => setReviewTab("deadlines")}
                >
                  ⏰ Revealed Relevance &amp; Deadlines ({deadlineCount})
                </button>
              </div>
              {reviewTab === "index" && indexCount > 0 ? (
                <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                  <button
                    type="button"
                    className="chip chip-mini"
                    style={{ background: "#1e293b", color: "#f8fafc", borderColor: "rgba(148,163,184,0.45)" }}
                    onClick={() => void copyRedactedIndex()}
                  >
                    {copied ? "✓ Copied" : "📄 Copy Redacted Index"}
                  </button>
                  <button
                    type="button"
                    className="chip chip-mini"
                    disabled={busy}
                    onClick={async () => {
                      setBusy(true);
                      try {
                        const res = await api.flagAiOutput(id, "extraction_error", "User flagged AI index output in My Clerk Kiosk");
                        setNotice(res.notice);
                      } catch {
                        setErr("Could not log AI flag.");
                      } finally {
                        setBusy(false);
                      }
                    }}
                  >
                    ⚑ Flag AI Error
                  </button>
                </div>
              ) : null}
            </div>

            {reviewTab === "index" ? (
              indexCount === 0 ? (
                (caseData.track || "civil") === "eviction" ? null : (
                <p className="hint" style={{ margin: 0 }}>
                  No intake indexed yet. Speak, type, or drop a file above — My Clerk will scrub sensitive data (TRCP 21c) and list every extracted item here for you to <b>Accept</b> or <b>Cut</b>.
                </p>
                )
              ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                  {s02?.cause_number || caseData.cause_number || s02?.court_name || s02?.county || caseData.county ? (
                    <div
                      style={{
                        padding: "8px 10px",
                        borderRadius: 8,
                        background: "rgba(212,168,67,0.14)",
                        border: "1px solid rgba(212,168,67,0.45)",
                        fontSize: 12.5,
                        color: "#f2c14e",
                      }}
                    >
                      {s02?.cause_number || caseData.cause_number ? (
                        <>
                          <b>Detected Cause No.:</b> {s02?.cause_number || caseData.cause_number}
                          {s02?.court_name ? ` · ${s02.court_name}` : ""}
                          {s02?.county || caseData.county ? ` · ${s02?.county || caseData.county} County` : ""}
                        </>
                      ) : (
                        <>
                          <b>Court &amp; Venue:</b> {s02?.court_name || caseData.court_tier}
                          {s02?.county || caseData.county ? ` · ${s02?.county || caseData.county} County` : ""}
                        </>
                      )}
                    </div>
                  ) : null}

                  {parties.map((p) => (
                    <div
                      key={p.id}
                      style={{
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "space-between",
                        gap: 10,
                        padding: "8px 10px",
                        borderRadius: 8,
                        background: "rgba(31,58,95,0.28)",
                        border: p.confirmed ? "1px solid rgba(74,222,128,0.45)" : "1px solid rgba(255,255,255,0.14)",
                      }}
                    >
                      <div style={{ fontSize: 13 }}>
                        <span style={{ color: "#e8c46b", fontWeight: 700, textTransform: "uppercase", fontSize: 11 }}>
                          {caseData.track === "family"
                            ? p.side === "defendant"
                              ? "Respondent"
                              : p.side === "plaintiff"
                                ? "Petitioner"
                                : p.side
                            : caseData.track === "eviction"
                              ? p.side === "defendant"
                                ? "Tenant / Defendant"
                                : p.side === "plaintiff"
                                  ? "Landlord / Plaintiff"
                                  : p.side
                              : p.side}
                        </span>{" "}
                        <b>
                          {p.name ||
                            (caseData.track === "family"
                              ? p.side === "defendant"
                                ? "Respondent"
                                : "Petitioner"
                              : p.side === "defendant"
                                ? "Defendant"
                                : "Plaintiff") + " — tap ✎ Edit to add your legal name"}
                        </b>
                        {p.service_agent ? (
                          <span style={{ marginLeft: 8, fontSize: 11.5, color: "#93c5fd" }}>
                            · Agent: {p.service_agent}
                          </span>
                        ) : null}
                        {p.confirmed ? (
                          <span style={{ marginLeft: 8, fontSize: 11, color: "#86efac" }}>✓ Accepted</span>
                        ) : null}
                      </div>
                      <div style={{ display: "flex", gap: 6, flexShrink: 0 }}>
                        {!p.confirmed && p.name ? (
                          <button type="button" className="chip chip-mini chip-on" disabled={busy} onClick={() => void acceptParty(p.id)}>
                            ✓ Accept
                          </button>
                        ) : null}
                        <button type="button" className="chip chip-mini" disabled={busy} onClick={() => void editParty(p.id, p.name)}>
                          ✎ Edit
                        </button>
                        <button type="button" className="chip chip-mini" disabled={busy} onClick={() => void cutParty(p.id)}>
                          ✕ Cut
                        </button>
                      </div>
                    </div>
                  ))}

                  {facts.map((f) => (
                    <div
                      key={f.id}
                      style={{
                        display: "flex",
                        alignItems: "flex-start",
                        justifyContent: "space-between",
                        gap: 10,
                        padding: "8px 10px",
                        borderRadius: 8,
                        background: "rgba(31,58,95,0.22)",
                        border: f.confirmed ? "1px solid rgba(74,222,128,0.45)" : "1px solid rgba(255,255,255,0.14)",
                      }}
                    >
                      <div style={{ fontSize: 13, lineHeight: 1.4 }}>
                        <span
                          style={{
                            color:
                              f.kind === "money"
                                ? f.money_role === "offer"
                                  ? "#c084fc"
                                  : f.money_role === "total"
                                    ? "#60a5fa"
                                    : f.money_role === "quote" || f.money_role === "paid"
                                      ? "#94a3b8"
                                      : "#f2c14e"
                                : "#93c5fd",
                            fontWeight: 700,
                            textTransform: "uppercase",
                            fontSize: 11,
                          }}
                        >
                          {f.kind === "money"
                            ? f.money_role === "offer"
                              ? "OFFER · TRE 408"
                              : f.money_role === "total"
                                ? "TOTAL · CROSS-CHECK"
                                : f.money_role === "plaintiff_claim"
                                  ? "PLAINTIFF CLAIM · CONTEXT"
                                  : f.money_role === "counterclaim_damages"
                                    ? "COUNTERCLAIM DAMAGES"
                                    : f.money_role === "quote"
                                      ? "QUOTE · CONTEXT"
                                      : f.money_role === "paid"
                                        ? "PAID · CONTEXT"
                                        : "DAMAGES"
                            : f.occurred_on || f.kind}
                        </span>{" "}
                        {f.text}
                        {f.amount != null ? (
                          <span style={{ marginLeft: 6, color: "#f2c14e", fontWeight: 700 }}>
                            (${f.amount.toLocaleString()})
                          </span>
                        ) : null}
                        {f.confirmed ? (
                          <span style={{ marginLeft: 8, fontSize: 11, color: "#86efac" }}>✓ Accepted</span>
                        ) : null}
                      </div>
                      <div style={{ display: "flex", gap: 6, flexShrink: 0 }}>
                        {!f.confirmed ? (
                          <button type="button" className="chip chip-mini chip-on" disabled={busy} onClick={() => void acceptFact(f.id)}>
                            ✓ Accept
                          </button>
                        ) : null}
                        <button type="button" className="chip chip-mini" disabled={busy} onClick={() => void cutFact(f.id)}>
                          ✕ Cut
                        </button>
                      </div>
                    </div>
                  ))}

                  {statements.length > 0 ? statements.map((st) => (
                    <div
                      key={st.id}
                      style={{
                        display: "flex",
                        alignItems: "flex-start",
                        justifyContent: "space-between",
                        gap: 10,
                        padding: "8px 10px",
                        borderRadius: 8,
                        background: "rgba(30,58,138,0.22)",
                        border: st.confirmed ? "1px solid rgba(74,222,128,0.45)" : "1px solid rgba(147,197,253,0.35)",
                      }}
                    >
                      <div style={{ fontSize: 13, lineHeight: 1.4 }}>
                        <span style={{ color: "#93c5fd", fontWeight: 700, fontSize: 11 }}>{st.code} · {st.speaker}</span>{" "}
                        <em>“{st.quote}”</em>
                        {st.confirmed ? <span style={{ marginLeft: 8, fontSize: 11, color: "#86efac" }}>✓ Accepted</span> : null}
                      </div>
                      <div style={{ display: "flex", gap: 6, flexShrink: 0 }}>
                        {!st.confirmed ? (
                          <button type="button" className="chip chip-mini chip-on" disabled={busy} onClick={() => void acceptStatement(st.id)}>
                            ✓ Accept
                          </button>
                        ) : null}
                        <button type="button" className="chip chip-mini" disabled={busy} onClick={() => void cutStatement(st.id)}>
                          ✕ Cut
                        </button>
                      </div>
                    </div>
                  )) : null}

                  {conflicts.length > 0 ? conflicts.map((cf) => (
                    <div
                      key={cf.id}
                      style={{
                        display: "flex",
                        alignItems: "flex-start",
                        justifyContent: "space-between",
                        gap: 10,
                        padding: "8px 10px",
                        borderRadius: 8,
                        background: "rgba(124,45,18,0.24)",
                        border: cf.confirmed ? "1px solid rgba(74,222,128,0.45)" : "1px solid rgba(251,146,60,0.4)",
                      }}
                    >
                      <div style={{ fontSize: 12.5, lineHeight: 1.4 }}>
                        <div style={{ color: "#fdba74", fontWeight: 700, fontSize: 11 }}>
                          {cf.code} · {cf.topic}
                          {cf.confirmed ? <span style={{ marginLeft: 8, color: "#86efac" }}>✓ Accepted</span> : null}
                        </div>
                        <div><b>Record A:</b> {cf.record_a}</div>
                        <div><b>Record B:</b> {cf.record_b}</div>
                      </div>
                      <div style={{ display: "flex", gap: 6, flexShrink: 0 }}>
                        {!cf.confirmed ? (
                          <button type="button" className="chip chip-mini chip-on" disabled={busy} onClick={() => void acceptConflict(cf.id)}>
                            ✓ Accept
                          </button>
                        ) : null}
                        <button type="button" className="chip chip-mini" disabled={busy} onClick={() => void cutConflict(cf.id)}>
                          ✕ Cut
                        </button>
                      </div>
                    </div>
                  )) : null}

                  {exhibits.map((ex) => (
                    <div
                      key={ex.id}
                      style={{
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "space-between",
                        gap: 10,
                        padding: "8px 10px",
                        borderRadius: 8,
                        background: "rgba(44,33,23,0.45)",
                        border: "1px solid rgba(212,168,67,0.35)",
                      }}
                    >
                      <div style={{ fontSize: 13 }}>
                        <span style={{ color: "#e8c46b", fontWeight: 700 }}>{ex.exhibit_code}</span> · {ex.label || ex.filename}
                      </div>
                      <button type="button" className="chip chip-mini" disabled={busy} onClick={() => void cutExhibit(ex.id)}>
                        ✕ Cut
                      </button>
                    </div>
                  ))}
                </div>
              )
            ) : deadlineCount === 0 ? (
              <p className="hint" style={{ margin: 0 }}>
                No revealed rules or deadlines yet. Speak, type, or drop your case details above — the AI will surface potentially relevant Texas claim rules, pre-suit notices, and deadlines for you to <b>Accept</b> or <b>Cut</b>.
              </p>
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                {clocks.map((ck, idx) => (
                  <div
                    key={`${ck.kind}-${idx}`}
                    style={{
                      padding: "8px 10px",
                      borderRadius: 8,
                      background: "rgba(34,197,94,0.14)",
                      border: "1px solid rgba(74,222,128,0.45)",
                      fontSize: 13,
                    }}
                  >
                    <b style={{ color: "#86efac" }}>⏰ {ck.label}</b> — Due <b>{ck.due_display}</b> ({ck.days_left} days · {ck.rule_cite})
                    {ck.roll_note ? (
                      <div style={{ fontSize: 11.5, color: "#cbd5e1", marginTop: 2 }}>↳ {ck.roll_note}</div>
                    ) : null}
                  </div>
                ))}

                {claimOptions.map((opt) => (
                  <div
                    key={opt.id}
                    style={{
                      display: "flex",
                      alignItems: "flex-start",
                      justifyContent: "space-between",
                      gap: 10,
                      padding: "9px 10px",
                      borderRadius: 8,
                      background: "rgba(31,58,95,0.28)",
                      border: opt.decision === "applies" ? "1px solid rgba(74,222,128,0.5)" : "1px solid rgba(212,168,67,0.35)",
                    }}
                  >
                    <div style={{ fontSize: 13, lineHeight: 1.4 }}>
                      <div>
                        <b style={{ color: "#f2c14e" }}>{opt.label}</b>{" "}
                        <span style={{ fontSize: 11.5, color: "#cbd5e1" }}>
                          ({opt.years}-yr · {opt.cite})
                        </span>
                        {opt.decision === "applies" ? (
                          <span style={{ marginLeft: 8, fontSize: 11, color: "#86efac" }}>✓ Accepted</span>
                        ) : null}
                      </div>
                      <div style={{ fontSize: 12, color: "#cbd5e1", marginTop: 2 }}>{opt.reason}</div>
                      {opt.suggested_date ? (
                        <div style={{ fontSize: 11.5, color: "#93c5fd", marginTop: 2 }}>
                          Revealed date: <b>{opt.suggested_date}</b>
                        </div>
                      ) : null}
                    </div>
                    <div style={{ display: "flex", gap: 6, flexShrink: 0 }}>
                      {opt.decision !== "applies" ? (
                        <button
                          type="button"
                          className="chip chip-mini chip-on"
                          disabled={busy}
                          onClick={() => void decideClaim(opt.id, "applies", opt.suggested_date)}
                        >
                          ✓ Accept
                        </button>
                      ) : null}
                      <button
                        type="button"
                        className="chip chip-mini"
                        disabled={busy}
                        onClick={() => void decideClaim(opt.id, "not_applicable", opt.suggested_date)}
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
                      alignItems: "flex-start",
                      justifyContent: "space-between",
                      gap: 10,
                      padding: "9px 10px",
                      borderRadius: 8,
                      background: "rgba(44,33,23,0.45)",
                      border: opt.decision === "applies" ? "1px solid rgba(74,222,128,0.5)" : "1px solid rgba(212,168,67,0.35)",
                    }}
                  >
                    <div style={{ fontSize: 13, lineHeight: 1.4 }}>
                      <div>
                        <b style={{ color: "#fbbf24" }}>{opt.label}</b>{" "}
                        <span style={{ fontSize: 11.5, color: "#cbd5e1" }}>
                          ({opt.wait_days} days · {opt.cite})
                        </span>
                        {opt.decision === "applies" ? (
                          <span style={{ marginLeft: 8, fontSize: 11, color: "#86efac" }}>✓ Accepted</span>
                        ) : null}
                      </div>
                      <div style={{ fontSize: 12, color: "#cbd5e1", marginTop: 2 }}>{opt.reason}</div>
                      {opt.suggested_date ? (
                        <div style={{ fontSize: 11.5, color: "#93c5fd", marginTop: 2 }}>
                          Revealed date: <b>{opt.suggested_date}</b>
                        </div>
                      ) : null}
                    </div>
                    <div style={{ display: "flex", gap: 6, flexShrink: 0 }}>
                      {opt.decision !== "applies" ? (
                        <button
                          type="button"
                          className="chip chip-mini chip-on"
                          disabled={busy}
                          onClick={() => void decideNotice(opt.id, "applies", opt.suggested_date)}
                        >
                          ✓ Accept
                        </button>
                      ) : null}
                      <button
                        type="button"
                        className="chip chip-mini"
                        disabled={busy}
                        onClick={() => void decideNotice(opt.id, "not_applicable", opt.suggested_date)}
                      >
                        ✕ Cut
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
          ) : null}

          {props.onNextStep ? (
            <div style={{ display: "flex", justifyContent: "flex-end", paddingTop: 2 }}>
              <button
                type="button"
                className="tap tap-go"
                onClick={() => {
                  stopSpeaking();
                  const nextSid = activeKitSpec?.next_station;
                  const ctaText = activeKitSpec?.next_cta_label || "";
                  if (ctaText.includes("S03") || ctaText.includes("Wall Calendar") || nextSid === "S03") {
                    props.onNextStep?.();
                  } else if (nextSid && props.onJumpStation) {
                    props.onJumpStation(nextSid);
                  } else {
                    props.onNextStep?.();
                  }
                }}
              >
                {activeKitSpec?.next_cta_label || "Continue to Wall Calendar →"}
              </button>
            </div>
          ) : null}
          </>
          )}
        </div>
      </div>
    </div>
  );
}
