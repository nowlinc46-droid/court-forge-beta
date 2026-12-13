import { useEffect, useRef, useState, type ReactElement } from "react";
import { api, ApiError, type FactCard, type PartyCard, type RearAssessment, type S02Data, type S06Data } from "../../api";
import { speak, stopSpeaking } from "../../edu/speak";
import { ConfirmCard, DropZone } from "../../input/cards";
import { prettyDate } from "../../input/DateTap";
import { VoiceCapture } from "../../input/VoiceCapture";
import { useUi } from "../../store";
import { SupportingDocsQueue } from "../S06/SupportingDocsQueue";

const SIDE_LABEL: Record<string, string> = {
  plaintiff: "Plaintiff",
  defendant: "Defendant",
  witness: "Witness",
  opposing_counsel: "Other side's lawyer",
};

const money = (n: number | null) =>
  n == null ? "" : n.toLocaleString("en-US", { style: "currency", currency: "USD", minimumFractionDigits: 2, maximumFractionDigits: 2 });

const CONTACT: { field: "address" | "phone" | "email"; label: string; prompt: string }[] = [
  { field: "address", label: "Mailing address", prompt: "Say your street, city, state, and ZIP." },
  { field: "phone", label: "Phone", prompt: "Say all 10 digits." },
  { field: "email", label: "Email", prompt: "Say it like: jane dot doe at gmail dot com." },
];

const PC_INTAKE_DONE_PREFIX = "cf_desk_pc_intake_done_v1:";

/** Unified Desk Computer Workstation (v1 One-Time Raw Intake + Permanent Drag-and-Drop Hub, Pre-Flight & Support Docs). */
export function S02Story(props: { locked: boolean }) {
  const { caseData, setCase, bumpGate, view, setMatrixOverlay, deskTabReq, setDeskTabReq } = useUi();
  const [data, setData] = useState<S02Data | null>(null);
  const [rear, setRear] = useState<RearAssessment | null>(null);
  const [s06, setS06] = useState<S06Data | null>(null);
  const [deskTab, setDeskTab] = useState<"story" | "organize" | "preflight" | "support">("story");
  const [dragActive, setDragActive] = useState(false);
  const [dropNotice, setDropNotice] = useState("");
  const [intakeDone, setIntakeDone] = useState(false);
  const [micListening, setMicListening] = useState(false);
  const [showTypeBox, setShowTypeBox] = useState(false);
  const [typedDraft, setTypedDraft] = useState("");
  const [micStatus, setMicStatus] = useState("");
  const [gapIdx, setGapIdx] = useState(0);
  const [gapAnswer, setGapAnswer] = useState("");
  const [gapTyping, setGapTyping] = useState(false);
  const [skippedGaps, setSkippedGaps] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const clickTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const recRef = useRef<{ stop: () => void } | null>(null);

  useEffect(() => {
    if (!caseData) return;
    setIntakeDone(localStorage.getItem(`${PC_INTAKE_DONE_PREFIX}${caseData.id}`) === "done");
  }, [caseData?.id]);

  const markIntakeDone = () => {
    if (!caseData) return;
    localStorage.setItem(`${PC_INTAKE_DONE_PREFIX}${caseData.id}`, "done");
    setIntakeDone(true);
  };

  const reopenIntake = () => {
    if (!caseData) return;
    localStorage.removeItem(`${PC_INTAKE_DONE_PREFIX}${caseData.id}`);
    setIntakeDone(false);
  };

  useEffect(() => {
    if (deskTabReq) {
      setDeskTab(deskTabReq);
      setDeskTabReq(null);
    }
  }, [deskTabReq, setDeskTabReq]);

  const refreshRear = (caseId: string) => {
    api.getRearAssessment(caseId).then(setRear).catch(() => null);
  };

  useEffect(() => {
    if (caseData) {
      api.getS02(caseData.id).then(setData).catch(() => setErr("Could not load your story cards."));
      refreshRear(caseData.id);
    }
  }, [caseData?.id]);

  useEffect(() => {
    if (caseData && deskTab === "preflight" && !s06) {
      api.getS06(caseData.id).then(setS06).catch(() => null);
    }
  }, [caseData?.id, deskTab, s06]);

  if (!caseData) return null;
  const id = caseData.id;

  const run = async (fn: () => Promise<S02Data>) => {
    setErr("");
    setBusy(true);
    try {
      setData(await fn());
      refreshRear(id);
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  };

  if (props.locked) return <p className="soon">This station unlocks after the Rotunda. Its lesson is open now.</p>;

  const parties = data?.parties ?? [];
  const facts = data?.facts ?? [];
  const me = parties.find((p) => p.is_user && p.side === caseData.role);
  const named = (side: string) => parties.some((p) => p.side === side && p.name);
  const factGroup = (kind: FactCard["kind"]) => facts.filter((f) => f.kind === kind);
  const pendingIn = <T extends { confirmed: boolean }>(cards: T[]) => cards.filter((c) => !c.confirmed);

  const confirmAll = (cards: (FactCard | PartyCard)[], isParty: boolean) =>
    run(async () => {
      let last = data!;
      for (const c of pendingIn(cards)) last = isParty ? await api.confirmParty(id, c.id) : await api.confirmFact(id, c.id);
      return last;
    });

  const partyCard = (p: PartyCard) => (
    <ConfirmCard
      key={p.id}
      title={p.name}
      sub={`${SIDE_LABEL[p.side]}${p.is_user ? " · you" : ""}`}
      confirmed={p.confirmed}
      editValue={p.name}
      onConfirm={(t) => run(() => api.confirmParty(id, p.id, t))}
      onReject={() => run(() => api.rejectParty(id, p.id))}
    />
  );

  const factCard = (f: FactCard) => (
    <div key={f.id}>
      <ConfirmCard
        title={f.kind === "money" ? `${money(f.amount)} — ${f.text}` : f.text}
        sub={[
          f.occurred_on ? prettyDate(f.occurred_on) : f.kind === "event" ? "No date heard" : "",
          f.kind === "money" ? (f.money_role === "offer" ? "Offer / Reference (not claimed)" : "Amount Claimed / Owed") : "",
          f.source === "doc" ? "from your papers" : "",
        ]
          .filter(Boolean)
          .join(" · ")}
        quote={f.quote && f.quote !== f.text ? f.quote : undefined}
        confirmed={f.confirmed}
        editValue={f.text}
        onConfirm={(t) => run(() => api.confirmFact(id, f.id, t))}
        onReject={() => run(() => api.rejectFact(id, f.id))}
      />
      {f.kind === "money" ? (
        <div className="money-toggle">
          <button
            type="button"
            className={"chip chip-mini" + (f.money_role !== "offer" ? " chip-on" : "")}
            disabled={busy}
            onClick={() => void run(() => api.confirmFact(id, f.id, undefined, "demand"))}
          >
            Claimed / Owed
          </button>
          <button
            type="button"
            className={"chip chip-mini" + (f.money_role === "offer" ? " chip-on" : "")}
            disabled={busy}
            onClick={() => void run(() => api.confirmFact(id, f.id, undefined, "offer"))}
          >
            Offer / Reference
          </button>
        </div>
      ) : null}
    </div>
  );

  const group = (title: string, cards: (FactCard | PartyCard)[], render: (c: never) => ReactElement, isParty = false) =>
    cards.length ? (
      <div className="group">
        <div className="group-head">
          <h4>{title}</h4>
          {pendingIn(cards).length > 1 ? (
            <button type="button" className="chip chip-mini" disabled={busy} onClick={() => void confirmAll(cards, isParty)}>
              ✓ All look right
            </button>
          ) : null}
        </div>
        {cards.map((c) => render(c as never))}
      </div>
    ) : null;

  const isDef = caseData.role === "defendant";
  const blankPdfUrl = isDef
    ? "/api/v2/library42/tx_05_original_answer/pdf"
    : "/api/v2/library42/tx_01_original_petition/pdf";
  const blankPdfLabel = isDef
    ? "⬇ Download Blank 2-Page Original Answer (Doc #5 .pdf)"
    : "⬇ Download Blank 2-Page Original Petition (Doc #1 .pdf)";

  const runPreflightPdf = async (file: File) => {
    setErr("");
    setBusy(true);
    try {
      const updated = await api.compareS06Pdf(id, file);
      setS06(updated);
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not check that PDF.");
    } finally {
      setBusy(false);
    }
  };

  const runWithMatrixScreen = async (fn: () => Promise<S02Data>) => {
    setErr("");
    setBusy(true);
    setMatrixOverlay("loading");
    try {
      const res = await fn();
      setData(res);
      const refreshedCase = await api.getCase(id).catch(() => null);
      if (refreshedCase) setCase(refreshedCase);
      refreshRear(id);
      setTypedDraft("");
      setShowTypeBox(false);
      markIntakeDone();
      bumpGate();
      setMatrixOverlay("ready", res);
    } catch (e) {
      setMatrixOverlay("closed");
      setErr(e instanceof ApiError ? e.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  };

  // Single-click mic = speak · Double-click mic = open optional typing box
  const toggleVoiceMic = () => {
    if (micListening && recRef.current) {
      recRef.current.stop();
      recRef.current = null;
      setMicListening(false);
      setMicStatus("");
      return;
    }
    const w = window as unknown as Record<string, new () => {
      continuous: boolean;
      interimResults: boolean;
      lang: string;
      onresult: ((ev: { resultIndex: number; results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal: boolean }> }) => void) | null;
      onerror: (() => void) | null;
      onend: (() => void) | null;
      start: () => void;
      stop: () => void;
    }>;
    const Ctor = w.SpeechRecognition || w.webkitSpeechRecognition;
    if (!Ctor) {
      setShowTypeBox(true);
      setMicStatus("Mic unavailable in this browser — type below or double-click the mic anytime.");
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
      if (chunk.trim()) setTypedDraft((prev) => (prev ? `${prev.trim()} ${chunk.trim()}` : chunk.trim()));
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
    setMicStatus("Listening… click mic again when done.");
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

  // Factual clerical gap-filling questions from automatic rear-end assessment (timeline, claim-to-proof, service, venue)
  const gapQuestions: { id: string; category: string; q: string }[] = [];
  const seenQ = new Set<string>();
  const addGap = (gid: string, category: string, q: string) => {
    if (!q || skippedGaps.includes(gid) || skippedGaps.includes(q) || seenQ.has(q)) return;
    seenQ.add(q);
    gapQuestions.push({ id: gid, category, q });
  };
  for (const g of rear?.gaps ?? []) addGap(g.id, g.category, g.question);
  for (const q of data?.run?.missing_questions ?? []) addGap(q, "Story Gap", q);
  if (!gapQuestions.length && !named(isDef ? "plaintiff" : "defendant")) {
    addGap("other_party", "Party", `What is the full legal name of the ${isDef ? "Plaintiff" : "Defendant"}?`);
  }
  const activeGap = gapQuestions.length ? gapQuestions[Math.min(gapIdx, gapQuestions.length - 1)] : null;

  const submitGapAnswer = async (ans: string) => {
    const clean = ans.trim();
    if (!clean || !activeGap) return;
    setGapAnswer("");
    setGapTyping(false);
    await run(() => api.story(id, `${activeGap.q} Answer: ${clean}`));
    setSkippedGaps((prev) => [...prev, activeGap.id]);
    setGapIdx(0);
  };

  const handleDeskDropFiles = async (files: FileList | File[]) => {
    const list = Array.from(files || []);
    if (!list.length) return;
    setErr("");
    setDropNotice("");
    setBusy(true);
    try {
      let lastS02: S02Data | null = null;
      let uploaded = 0;
      for (const f of list) {
        const lower = f.name.toLowerCase();
        if (lower.endsWith(".pdf") || lower.endsWith(".txt")) {
          lastS02 = await api.document(id, f);
          uploaded += 1;
        } else {
          await api.uploadExhibit(id, f);
          uploaded += 1;
        }
      }
      if (lastS02) {
        setData(lastS02);
        const refreshedCase = await api.getCase(id).catch(() => null);
        if (refreshedCase) setCase(refreshedCase);
        refreshRear(id);
        markIntakeDone();
        setMatrixOverlay("ready", lastS02);
      } else {
        setData(await api.getS02(id));
        refreshRear(id);
      }
      setDropNotice(`✓ Added ${uploaded} file${uploaded === 1 ? "" : "s"} straight through the Desk PC Drop Hub.`);
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not process dropped file.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="station-actions">
      {/* Balanced 4-Pillar Desk Computer Bar: Case Organization & eFile Pre-Flight carry equal weight */}
      <div className="nb-tabs nb-tabs-3" role="tablist" aria-label="Desk Computer Workstation" style={{ gridTemplateColumns: "repeat(4, minmax(0, 1fr))" }}>
        <button
          type="button"
          role="tab"
          aria-selected={deskTab === "story"}
          className={"nb-tab" + (deskTab === "story" ? " nb-on" : "")}
          onClick={() => setDeskTab("story")}
        >
          💻 1 · Intake &amp; Prep
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={deskTab === "organize"}
          className={"nb-tab" + (deskTab === "organize" ? " nb-on" : "")}
          onClick={() => setDeskTab("organize")}
        >
          📂 2 · Case File
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={deskTab === "preflight"}
          className={"nb-tab" + (deskTab === "preflight" ? " nb-on" : "")}
          onClick={() => setDeskTab("preflight")}
        >
          🔍 3 · Pre-Flight
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={deskTab === "support"}
          className={"nb-tab" + (deskTab === "support" ? " nb-on" : "")}
          onClick={() => setDeskTab("support")}
        >
          📋 4 · Support Docs
        </button>
      </div>

      {deskTab === "organize" ? (
        <div className="final-box">
          <h4 style={{ marginTop: 0 }}>Complete Case Organization · Timeline, Clocks &amp; Proof Binder</h4>
          <p className="hint">
            Organizing your facts, statutory dates, and claim-to-proof evidence carries equal weight with eFile Pre-Flight — everything you confirm here powers both your filing and Room 3 (The Courtroom).
          </p>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: 10, marginBottom: 12 }}>
            <div className="locker">
              <div className="locker-title">📅 Wall Calendar &amp; Deadlines (S03)</div>
              <p className="hint" style={{ margin: "4px 0 8px" }}>
                {data?.matrix?.candidate_claims.length ?? 0} Texas claim rules · {data?.matrix?.candidate_notices.length ?? 0} pre-suit notice options mapped from your story.
              </p>
              <button type="button" className="tap tap-go" onClick={() => view("S03")}>
                Open Wall Calendar (S03) →
              </button>
            </div>
            <div className="locker">
              <div className="locker-title">📂 Evidence &amp; Claim-to-Proof Binder (S04)</div>
              <p className="hint" style={{ margin: "4px 0 8px" }}>
                {data?.matrix?.uploaded_exhibits ?? 0} files uploaded · {data?.matrix?.binder_slots.length ?? 0} labeled proof slots (up to 500 MB video/audio/PDF).
              </p>
              <button type="button" className="tap tap-go" onClick={() => view("S04")}>
                Open Evidence Binder (S04) →
              </button>
            </div>
          </div>
          {data?.matrix?.binder_slots.length ? (
            <div className="locker" style={{ marginBottom: 10 }}>
              <div className="locker-title" style={{ marginBottom: 6 }}>Claim-to-Proof Binder Checklist</div>
              <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                {data.matrix.binder_slots.map((slot) => (
                  <span key={slot.id} className={"chip chip-mini" + (slot.uploaded ? " chip-on" : "")}>
                    {slot.uploaded ? "✓ " : "☐ "}{slot.label}
                  </span>
                ))}
              </div>
            </div>
          ) : null}
          <div style={{ display: "flex", justifyContent: "flex-end" }}>
            <button type="button" className="tap tap-go" onClick={() => setDeskTab("preflight")}>
              Next: 3 · eFile Pre-Flight →
            </button>
          </div>
        </div>
      ) : null}

      {deskTab === "preflight" ? (
        <div className="final-box">
          {!isDef && (caseData.cause_number || ["filed", "served", "answered", "discovery", "trial"].includes(caseData.posture)) ? (
            <div
              style={{
                padding: "12px 14px",
                borderRadius: 10,
                background: "rgba(95,174,110,0.18)",
                border: "1.5px solid #5fae6e",
                marginBottom: 12,
              }}
            >
              <strong style={{ fontSize: 13.5, color: "#d8f5de" }}>
                ✓ Already-Filed Case Detected{caseData.cause_number ? ` · Cause No. ${caseData.cause_number}` : ""} ({caseData.posture.replace("_", " ").toUpperCase()})
              </strong>
              <p className="hint" style={{ margin: "4px 0 8px" }}>
                You do not need to file a new Original Petition. Jump straight to your active stage, or drop an Amended Petition / Motion below to pre-flight it.
              </p>
              <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                {caseData.posture === "answered" || caseData.posture === "discovery" ? (
                  <button type="button" className="tap tap-go" onClick={() => view("S11")}>
                    🏛️ Jump to Room 3 · Discovery &amp; Disclosures (S11) →
                  </button>
                ) : caseData.posture === "served" ? (
                  <button type="button" className="tap tap-go" onClick={() => view("S10")}>
                    ⏳ Jump to Answer Watch (S10) →
                  </button>
                ) : (
                  <button type="button" className="tap tap-go" onClick={() => view("S09")}>
                    📬 Jump to Service of Citation (S09) →
                  </button>
                )}
              </div>
            </div>
          ) : null}
          <h4 style={{ marginTop: 0 }}>Document Compile &amp; eFile Rejection Pre-Flight</h4>
          <p className="hint">
            Download your blank 2-page Texas fillable form, fill it out using your organized facts &amp; binder, then drop your finished PDF below to verify every Texas eFile rejection standard (Yes / No).
          </p>
          <a className="tap tap-go doc-link" href={blankPdfUrl} download style={{ marginBottom: 10 }}>
            {blankPdfLabel}
          </a>
          <DropZone
            busy={busy}
            label="Drop your finished PDF here for eFile Rejection Pre-Flight"
            hint="Checks 8.5×11 Letter PDF, searchable text, TRCP 21c redaction, caption, TRCP 57 signature, and required sections."
            accept=".pdf"
            onFile={(f) => void runPreflightPdf(f)}
          />
          {s06?.pdf_compare ? (
            <div className="locker">
              <div className="edu-head">
                <b>Pre-Flight Score: {s06.pdf_compare.score}</b>
                <span className={"status " + (s06.pdf_compare.ready ? "status-done" : "status-current")}>
                  {s06.pdf_compare.ready ? "✓ Ready for eFileTexas" : "Fixes needed"}
                </span>
              </div>
              <ul className="check-list" style={{ marginTop: 8 }}>
                {s06.pdf_compare.checks.map((c) => (
                  <li key={c.id} className={c.ok ? "chk-ok" : "chk-no"}>
                    {c.ok ? "✓" : "✕"} <b>{c.label}:</b> {c.detail}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
          {/* Doc Ready Gate Banner */}
          <div
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              gap: 10,
              flexWrap: "wrap",
              padding: "10px 12px",
              borderRadius: 10,
              marginTop: 10,
              background: s06?.pdf_compare?.ready ? "rgba(95,174,110,0.18)" : "rgba(212,168,67,0.12)",
              border: s06?.pdf_compare?.ready ? "1px solid #5fae6e" : "1px solid rgba(212,168,67,0.5)",
            }}
          >
            <strong style={{ fontSize: 13 }}>
              {s06?.pdf_compare?.ready
                ? "✓ DOC READY GATE PASSED — Ready for Mandatory Support Docs & eFile"
                : "🔒 DOC READY GATE — Drop your filled PDF above to pass eFile Pre-Flight"}
            </strong>
            <button
              type="button"
              className="tap tap-go"
              disabled={!s06?.pdf_compare?.ready}
              style={{
                opacity: s06?.pdf_compare?.ready ? 1 : 0.45,
                cursor: s06?.pdf_compare?.ready ? "pointer" : "not-allowed",
              }}
              onClick={() => setDeskTab("support")}
            >
              {s06?.pdf_compare?.ready ? "Next: 3 · Mandatory Support Docs →" : "🔒 Pass Pre-Flight First"}
            </button>
          </div>
          {err ? <p className="error">{err}</p> : null}
        </div>
      ) : null}

      {deskTab === "support" ? <SupportingDocsQueue /> : null}

      {deskTab === "story" ? (
        <>
          {/* v1 Desk PC Header: One-Time Raw Intake Interview -> Permanent Drag-and-Drop Hub */}
          <div
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              gap: 8,
              flexWrap: "wrap",
              padding: "9px 11px",
              borderRadius: 10,
              background: "rgba(31,58,95,0.16)",
              border: "1px solid rgba(212,168,67,0.45)",
              marginBottom: 10,
            }}
          >
            <div>
              <strong style={{ fontSize: 13.5 }}>
                🖥️ Desk PC · {intakeDone ? "Drag-and-Drop Hub" : "One-Time Raw Intake Interview"}
              </strong>
              <div className="hint" style={{ margin: 0, fontSize: 11.5 }}>
                {intakeDone
                  ? "Drop evidence, PDFs, photos, or video directly onto the Desk PC."
                  : "Speak or drop what happened in plain words · Non-UPL (Tex. Gov't Code § 81.101(c))"}
              </div>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
              {(
                [
                  { id: "jp", label: "JP (≤$20k)" },
                  { id: "county", label: "County Court" },
                  { id: "district", label: "District Court" },
                ] as const
              ).map((t) => (
                <button
                  key={t.id}
                  type="button"
                  className={"chip chip-mini" + (caseData.court_tier === t.id ? " chip-on" : "")}
                  disabled={busy}
                  onClick={async () => {
                    const updated = await api.saveS01(id, { court_tier: t.id }).catch(() => null);
                    if (updated) {
                      setCase(updated);
                      refreshRear(id);
                      bumpGate();
                    }
                  }}
                >
                  {t.label}
                </button>
              ))}
              {intakeDone ? (
                <button type="button" className="chip chip-mini" onClick={reopenIntake}>
                  🎙️ Re-open Raw Intake
                </button>
              ) : (
                <button type="button" className="chip chip-mini" onClick={markIntakeDone}>
                  Skip to Drag-and-Drop Hub →
                </button>
              )}
            </div>
          </div>

          {/* Click-Once to Speak · Double-Click to Type Mic */}
          <div
            style={{
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              gap: 10,
              padding: "16px 14px",
              borderRadius: 12,
              background: "rgba(31,58,95,0.28)",
              border: "1px solid rgba(212,168,67,0.45)",
              marginBottom: 10,
            }}
          >
            <button
              type="button"
              disabled={busy}
              onClick={handleMicClick}
              aria-label="Click once to speak, double-click to type"
              style={{
                width: 72,
                height: 72,
                borderRadius: "50%",
                border: micListening ? "3px solid #f2c14e" : "2px solid #d4a843",
                background: micListening ? "rgba(212,168,67,0.32)" : "rgba(20,30,48,0.88)",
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
            <div style={{ fontSize: 12.5, fontWeight: 600, textAlign: "center" }}>
              {micListening ? "Listening… click once to stop" : "Click once to Speak · Click twice to Type"}
            </div>
            {micStatus ? <div className="hint" style={{ margin: 0 }}>{micStatus}</div> : null}

            {showTypeBox || typedDraft ? (
              <div style={{ width: "100%", display: "flex", flexDirection: "column", gap: 8 }}>
                <textarea
                  data-optional-edit
                  rows={3}
                  value={typedDraft}
                  onChange={(e) => setTypedDraft(e.target.value)}
                  placeholder="Speak or type what happened — who, what, when, and how much…"
                  style={{ width: "100%", borderRadius: 8, padding: 10, fontSize: 13.5 }}
                />
                <div style={{ display: "flex", gap: 8, justifyContent: "flex-end" }}>
                  <button
                    type="button"
                    className="chip chip-mini"
                    onClick={() => {
                      setTypedDraft("");
                      setShowTypeBox(false);
                    }}
                  >
                    Clear
                  </button>
                  <button
                    type="button"
                    className="tap tap-go"
                    disabled={busy || typedDraft.trim().length < 10}
                    onClick={() => void runWithMatrixScreen(() => api.story(id, typedDraft.trim()))}
                  >
                    ⚡ Analyze Story
                  </button>
                </div>
              </div>
            ) : null}
          </div>

          {/* 1-at-a-Time Factual LLM Gap-Hydration Question (Always Live When Gaps Exist) */}
          {activeGap ? (
            <div
              className="locker"
              style={{
                background: "rgba(212,168,67,0.14)",
                border: "1.5px solid rgba(212,168,67,0.65)",
                marginBottom: 10,
              }}
            >
              <div className="edu-head">
                <b style={{ fontSize: 13, color: "#f2c14e" }}>
                  💬 LLM Rear-End Gap ({gapIdx + 1} of {gapQuestions.length}) · {activeGap.category}
                </b>
                <div style={{ display: "flex", gap: 6 }}>
                  <button
                    type="button"
                    className="chip chip-mini"
                    onClick={() => {
                      stopSpeaking();
                      speak(activeGap.q);
                    }}
                  >
                    🔊 Hear
                  </button>
                  <button
                    type="button"
                    className="chip chip-mini"
                    onClick={() => setGapTyping((v) => !v)}
                  >
                    {gapTyping ? "Hide Box" : "✎ Answer"}
                  </button>
                  <button
                    type="button"
                    className="chip chip-mini"
                    onClick={() => {
                      setSkippedGaps((prev) => [...prev, activeGap.id]);
                      setGapIdx(0);
                    }}
                  >
                    Skip →
                  </button>
                </div>
              </div>
              <p style={{ margin: "8px 0 6px", fontSize: 14.5, fontWeight: 600 }}>{activeGap.q}</p>
              {gapTyping ? (
                <div style={{ display: "flex", gap: 6, marginTop: 6 }}>
                  <input
                    data-optional-edit
                    value={gapAnswer}
                    onChange={(e) => setGapAnswer(e.target.value)}
                    placeholder="Type short answer (e.g., Denton County / May 14, 2025)…"
                    style={{ flex: 1, borderRadius: 8, padding: "7px 10px", fontSize: 13 }}
                  />
                  <button
                    type="button"
                    className="tap tap-go"
                    disabled={busy || !gapAnswer.trim()}
                    onClick={() => void submitGapAnswer(gapAnswer)}
                  >
                    ✓ Save
                  </button>
                </div>
              ) : (
                <p className="hint" style={{ margin: 0 }}>
                  Tap <b>✎ Answer</b> to type a quick reply, or click the <b>🎙️ mic</b> above to speak it.
                </p>
              )}
            </div>
          ) : null}

          {/* v1 Permanent Drag-and-Drop Hub (PDF, TXT, Images, Audio & Video up to 500 MB) */}
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragActive(true);
            }}
            onDragLeave={() => setDragActive(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragActive(false);
              if (e.dataTransfer?.files?.length) void handleDeskDropFiles(e.dataTransfer.files);
            }}
            style={{
              borderRadius: 10,
              border: dragActive ? "2px dashed #d4a843" : "1px solid transparent",
              background: dragActive ? "rgba(212,168,67,0.12)" : "transparent",
              transition: "all 0.2s ease",
            }}
          >
            <DropZone
              busy={busy}
              label={
                intakeDone
                  ? "📂 Drag & drop case files, served papers, photos, or video here"
                  : "…or drag & drop the papers you were served / case files"
              }
              hint="PDF, TXT, images, audio, or video (up to 500 MB). PDFs & text auto-extract facts and file into your Binder."
              accept=".pdf,.txt,image/*,video/*,audio/*"
              onFile={(f) => void handleDeskDropFiles([f])}
            />
          </div>
          {dropNotice ? <p className="run-badge">{dropNotice}</p> : null}

          {/* Tailored Texas Court Expectations & Rules (Auto-Generated from Case Tier, Track & Claims) */}
          {rear?.court_expectations?.length ? (
            <div
              className="group"
              style={{
                background: "rgba(31,58,95,0.22)",
                border: "1px solid rgba(91,143,217,0.45)",
                borderRadius: 10,
                padding: "10px 12px",
                marginBottom: 10,
              }}
            >
              <div className="group-head" style={{ marginBottom: 6 }}>
                <h4 style={{ margin: 0 }}>
                  ⚖️ Court Expectations &amp; Tailored Rules{rear.provider === "google_gemini" ? " · ✨ Gemini" : ""}
                </h4>
                <span className="chip chip-mini chip-on">{rear.court_label}</span>
              </div>
              <ul style={{ margin: "0 0 8px", paddingLeft: 18, fontSize: 12.5, lineHeight: 1.45, color: "#dce6f5" }}>
                {(rear.court_expectations ?? []).map((ex) => (
                  <li key={ex} style={{ marginBottom: 3 }}>{ex}</li>
                ))}
              </ul>
              <div style={{ display: "grid", gap: 5 }}>
                {(rear.tailored_rules ?? []).map((r) => (
                  <div
                    key={r.cite + r.summary}
                    style={{
                      fontSize: 12,
                      padding: "6px 8px",
                      borderRadius: 7,
                      background: "rgba(15,22,36,0.65)",
                      border: "1px solid rgba(255,255,255,0.1)",
                      color: "#e6dfd2",
                    }}
                  >
                    <b style={{ color: "#f2c14e" }}>{r.cite}:</b> {r.summary}
                  </div>
                ))}
              </div>
            </div>
          ) : null}
      {data?.run ? (
        <p className="run-badge">
          {data.run.status === "stored"
            ? `Saved to Vault locker ${data.run.vault_locker}. It will be read in the Vault.`
            : `Read ${data.run.provider === "gemini" ? "by Gemini" : "offline"} · ${data.run.added} cards found` +
              (data.run.pii_masked ? ` · ${data.run.pii_masked} private numbers hidden first` : "") +
              (data.run.vault_locker ? ` · filed in Vault locker ${data.run.vault_locker}` : "")}
        </p>
      ) : null}

      {data?.matrix && (data.story_runs > 0 || facts.length > 0 || parties.length > 0) ? (
        <div className="group" style={{ background: "rgba(31,58,95,0.22)", border: "1px solid rgba(212,168,67,0.45)", borderRadius: 10, padding: "10px 12px" }}>
          <div className="group-head" style={{ marginBottom: 6 }}>
            <h4 style={{ margin: 0 }}>Backend Matrix &amp; Organized Binder</h4>
            <span className="chip chip-mini chip-on">{data.matrix.recommended_form}</span>
          </div>
          <p className="hint" style={{ margin: "0 0 8px" }}>
            Mapped from your raw story: <b>{data.matrix.parties_count}</b> parties · <b>{data.matrix.facts_count}</b> facts
            {data.matrix.offers_isolated > 0 ? ` (${data.matrix.offers_isolated} offer isolated from pleadings)` : ""} ·{" "}
            <b>{money(data.matrix.claimed_total)}</b> claimed · <b>{data.matrix.candidate_claims.length}</b> Texas claim options ·{" "}
            <b>{data.matrix.binder_slots.length}</b> binder slots ({data.matrix.uploaded_exhibits} files uploaded)
          </p>
          {data.matrix.candidate_claims.length > 0 || data.matrix.candidate_notices.length > 0 ? (
            <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginBottom: 8 }}>
              {data.matrix.candidate_claims.map((c) => (
                <span key={c.id} className={"chip chip-mini" + (c.decision === "applies" ? " chip-on" : "")}>
                  {c.decision === "applies" ? "✓ " : "○ "}{c.label}
                </span>
              ))}
              {data.matrix.candidate_notices.map((n) => (
                <span key={n.id} className={"chip chip-mini" + (n.decision === "applies" ? " chip-on" : "")}>
                  {n.decision === "applies" ? "✓ " : "○ "}{n.label}
                </span>
              ))}
            </div>
          ) : null}
          {data.matrix.binder_slots.length > 0 ? (
            <div style={{ marginBottom: 8 }}>
              <div className="hint" style={{ margin: "0 0 4px", fontWeight: 600 }}>Organized Binder Slots (S04):</div>
              <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                {data.matrix.binder_slots.map((slot) => (
                  <span key={slot.id} className={"chip chip-mini" + (slot.uploaded ? " chip-on" : "")}>
                    {slot.uploaded ? "✓ " : "☐ "}{slot.label}
                  </span>
                ))}
              </div>
            </div>
          ) : null}
          <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
            <button type="button" className="chip chip-mini chip-on" onClick={() => setDeskTab("preflight")}>
              🔍 Compile &amp; Pre-Flight →
            </button>
            <button type="button" className="chip chip-mini" onClick={() => setDeskTab("support")}>
              📋 Support Docs (1 at a Time)
            </button>
            <button type="button" className="chip chip-mini" onClick={() => view("S03")}>
              ⏰ Wall Clock (S03)
            </button>
            <button type="button" className="chip chip-mini" onClick={() => view("S04")}>
              📂 Organized Binder (S04)
            </button>
          </div>
        </div>
      ) : null}

      {facts.length || parties.length ? <h4 className="step">2 · Tap ✓ if right, ✕ if wrong</h4> : null}
      {group("People", parties.filter((p) => p.name), partyCard, true)}
      {(["plaintiff", "defendant"] as const)
        .filter((side) => (data?.story_runs ?? 0) > 0 && !named(side))
        .map((side) => (
          <VoiceCapture
            key={side}
            busy={busy}
            label={`Say the ${SIDE_LABEL[side]}'s full name${side === caseData.role ? " (that's you)" : ""}`}
            onText={(t) => run(() => api.addParty(id, side, t))}
          />
        ))}
      {group("What happened", factGroup("event"), factCard)}
      {group("Money", factGroup("money"), factCard)}
      {factGroup("money").length ? (
        <div className="ledger-bar">
          <b>Damages Ledger:</b>{" "}
          Claimed {money(factGroup("money").filter((f) => f.money_role !== "offer").reduce((s, f) => s + (f.amount ?? 0), 0))}
          {" · "}
          Offers/Reference (excluded) {money(factGroup("money").filter((f) => f.money_role === "offer").reduce((s, f) => s + (f.amount ?? 0), 0))}
        </div>
      ) : null}
      {group("Evidence you mentioned", factGroup("evidence"), factCard)}

      <h4 className="step">3 · Your contact info (optional now — required at Station 6)</h4>
      <p className="hint">Texas requires it on every paper you sign (TRCP 57). You can speak it now or later before signing.</p>
      {CONTACT.map((c) =>
        me?.[c.field] ? (
          <div key={c.field} className="contact-row">
            <span>{c.label}</span>
            <b>{me[c.field]}</b>
            <button type="button" className="pencil" aria-label={`Change ${c.label}`} onClick={() => setData({ ...data!, parties: parties.map((p) => (p.id === me.id ? { ...p, [c.field]: "" } : p)) })}>
              ↺
            </button>
          </div>
        ) : (
          <VoiceCapture key={c.field} busy={busy} label={c.label} prompt={c.prompt} onText={(t) => run(() => api.contact(id, c.field, t))} />
        ),
      )}
      {err ? <p className="error">{err}</p> : null}
        </>
      ) : null}
    </div>
  );
}
