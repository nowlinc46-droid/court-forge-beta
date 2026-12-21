import { useEffect, useState } from "react";
import { api, ApiError, type ExhibitCard, type MissedLinkSuggestion, type S04Data } from "../../api";
import { DropZone } from "../../input/cards";
import { prettyDate } from "../../input/DateTap";
import { useUi } from "../../store";

const AFFIDAVITS_TX: { id: ExhibitCard["affidavit_type"]; label: string; hint: string }[] = [
  { id: "", label: "No affidavit", hint: "Testify live" },
  { id: "business_records", label: "Business Records", hint: "TRE 902(10)" },
  { id: "personal_knowledge", label: "Sworn Affidavit", hint: "TRE 901" },
];

const AFFIDAVITS_BC: { id: ExhibitCard["affidavit_type"]; label: string; hint: string }[] = [
  { id: "", label: "No affidavit", hint: "Testify live" },
  { id: "business_records", label: "Business Records", hint: "BC Evidence Act, s. 42" },
  { id: "personal_knowledge", label: "Sworn Affidavit", hint: "BCSC Rule 22-2" },
];

const money = (n: number | null) =>
  n == null ? "" : n.toLocaleString("en-US", { style: "currency", currency: "USD", minimumFractionDigits: 2, maximumFractionDigits: 2 });

function formatSize(bytes: number): string {
  if (!bytes) return "";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

/** Station 4 actions: drag-and-drop lockers, photo thumbnails, 1-to-1 match, tap-to-link facts, affidavit stamp. */
export function S04Vault(props: { locked: boolean }) {
  const { caseData, bumpGate, setVaultBadge } = useUi();
  const [data, setData] = useState<S04Data | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editLabel, setEditLabel] = useState("");
  const [editingNoteId, setEditingNoteId] = useState<string | null>(null);
  const [editNote, setEditNote] = useState("");
  const [ocrBusyId, setOcrBusyId] = useState<string | null>(null);
  const [ocrTextById, setOcrTextById] = useState<Record<string, string>>({});
  const [ocrNoticeById, setOcrNoticeById] = useState<Record<string, string>>({});
  const [missedBusy, setMissedBusy] = useState(false);
  const [missedNotice, setMissedNotice] = useState("");
  const [missedSuggestions, setMissedSuggestions] = useState<MissedLinkSuggestion[]>([]);
  const [intelBusy, setIntelBusy] = useState(false);
  const [intelNotice, setIntelNotice] = useState("");

  const accept = (d: S04Data) => {
    setData(d);
    const n = d.exhibits.length;
    const aff = d.exhibits.filter((e) => e.affidavit).length;
    setVaultBadge(n ? `${n} exhibit${n === 1 ? "" : "s"}${aff ? ` · ${aff} stamped` : ""}` : "");
  };

  useEffect(() => {
    if (caseData) api.getS04(caseData.id).then(accept).catch(() => setErr("Could not load the Evidence Vault."));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [caseData?.id]);

  if (!caseData) return null;
  if (props.locked) return <p className="soon">The Evidence Vault unlocks after Station 3. Its lesson is open now.</p>;
  if (!data) return <p className="soon">Opening the Evidence Vault…</p>;

  const id = caseData.id;
  const isBc = ((caseData as { jurisdiction?: string })?.jurisdiction || "TX").toUpperCase() === "BC";
  const affidavits = isBc ? AFFIDAVITS_BC : AFFIDAVITS_TX;

  const run = async (fn: () => Promise<S04Data>) => {
    setErr("");
    setBusy(true);
    try {
      accept(await fn());
      bumpGate();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  };

  const toggleFact = (ex: ExhibitCard, factId: string) => {
    const has = ex.linked_fact_ids.includes(factId);
    const next = has ? ex.linked_fact_ids.filter((x) => x !== factId) : [...ex.linked_fact_ids, factId];
    void run(() => api.patchExhibit(id, ex.id, { linked_fact_ids: next }));
  };

  const toggleClaim = (ex: ExhibitCard, claimId: string) => {
    const cur = ex.linked_claim_ids ?? [];
    const has = cur.includes(claimId);
    const next = has ? cur.filter((x) => x !== claimId) : [...cur, claimId];
    void run(() => api.patchExhibit(id, ex.id, { linked_claim_ids: next }));
  };

  const toggleDeclared = (ex: ExhibitCard, declId: string) => {
    const next = ex.matched_evidence_fact_id === declId ? "" : declId;
    void run(() => api.patchExhibit(id, ex.id, { matched_evidence_fact_id: next }));
  };

  const saveNote = (ex: ExhibitCard) => {
    const trimmed = editNote.trim();
    setEditingNoteId(null);
    void run(() => api.patchExhibit(id, ex.id, { proof_note: trimmed }));
  };

  const saveLabel = (ex: ExhibitCard) => {
    const trimmed = editLabel.trim();
    setEditingId(null);
    if (trimmed && trimmed !== ex.label) void run(() => api.patchExhibit(id, ex.id, { label: trimmed }));
  };

  const transcribeExhibit = async (ex: ExhibitCard) => {
    setErr("");
    setOcrBusyId(ex.id);
    try {
      const res = await api.ocrExhibit(id, ex.id);
      if (res.ocr_text) {
        setOcrTextById((prev) => ({ ...prev, [ex.id]: res.ocr_text }));
      }
      setOcrNoticeById((prev) => ({ ...prev, [ex.id]: res.notice }));
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not transcribe exhibit.");
    } finally {
      setOcrBusyId(null);
    }
  };

  const runMissedLinkCheck = async () => {
    setErr("");
    setMissedBusy(true);
    try {
      const res = await api.checkMissedLinks(id);
      setMissedSuggestions(res.suggestions ?? []);
      setMissedNotice(res.notice || "");
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not check for missed links.");
    } finally {
      setMissedBusy(false);
    }
  };

  const applyMissedLink = async (s: MissedLinkSuggestion) => {
    const ex = data.exhibits.find((e) => e.id === s.exhibit_id);
    if (!ex) return;
    if (s.target_type === "claim") {
      const next = Array.from(new Set([...(ex.linked_claim_ids ?? []), s.target_id]));
      await run(() => api.patchExhibit(id, ex.id, { linked_claim_ids: next }));
    } else {
      const next = Array.from(new Set([...(ex.linked_fact_ids ?? []), s.target_id]));
      await run(() => api.patchExhibit(id, ex.id, { linked_fact_ids: next }));
    }
    setMissedSuggestions((prev) => prev.filter((item) => item.id !== s.id));
  };

  return (
    <div className="station-actions">
      <h4 className="step">1 · Drop files into lockers</h4>
      <DropZone
        busy={busy}
        label="Drag photos, videos, audio, PDFs, texts, or receipts here — or tap to pick"
        hint="Supports photos, videos (MP4/MOV/WebM up to 500 MB), audio, PDFs, and documents. Each file gets its own numbered locker."
        accept="image/*,video/*,audio/*,.mp4,.mov,.webm,.m4v,.avi,.mkv,.mp3,.wav,.m4a,.pdf,.txt,.doc,.docx"
        onFile={(f) => void run(() => api.uploadExhibit(id, f))}
      />

      {/* 1-Tap AI Multimodal Intake: Batch Text Screenshots -> Chronological Log & Opposing Doc Diff (f6) */}
      <div
        style={{
          marginTop: 8,
          padding: "10px 12px",
          borderRadius: 9,
          background: "linear-gradient(135deg, rgba(15,23,42,0.72), rgba(31,58,95,0.42))",
          border: "1px solid rgba(147,197,253,0.38)",
          display: "flex",
          flexDirection: "column",
          gap: 8,
        }}
      >
        <div style={{ fontSize: 11.5, fontWeight: 700, color: "#93c5fd" }}>
          ⚡ AI Evidence Tools (TRCP 21c Redacted · Every Item Lands PENDING for Your ✓ Accept / ✕ Cut)
        </div>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
          <label
            className="chip chip-mini chip-on"
            style={{ cursor: busy || intelBusy ? "not-allowed" : "pointer", opacity: busy || intelBusy ? 0.6 : 1 }}
          >
            <span>{intelBusy ? "Working…" : "📱 Batch Text Screenshots → Chronological Log"}</span>
            <input
              type="file"
              multiple
              accept="image/*"
              disabled={busy || intelBusy}
              style={{ display: "none" }}
              onChange={async (e) => {
                const files = Array.from(e.target.files || []).slice(0, 10);
                e.target.value = "";
                if (!files.length) return;
                setIntelBusy(true);
                setErr("");
                setIntelNotice(`Transcribing ${files.length} screenshot(s) into a chronological TRCP 21c log…`);
                try {
                  const res = await api.uploadScreenshotsToTimeline(id, files);
                  setIntelNotice(`✓ ${res.notice}`);
                  const refreshed = await api.getS04(id);
                  accept(refreshed);
                  bumpGate();
                } catch (ex) {
                  setErr(ex instanceof ApiError ? ex.message : "Could not process text screenshots.");
                } finally {
                  setIntelBusy(false);
                }
              }}
            />
          </label>
          <label
            className="chip chip-mini"
            style={{ cursor: busy || intelBusy ? "not-allowed" : "pointer", opacity: busy || intelBusy ? 0.6 : 1 }}
          >
            <span>⚖️ Opposing Doc Diff (Answer / Notice / Email)</span>
            <input
              type="file"
              accept=".pdf,.txt"
              disabled={busy || intelBusy}
              style={{ display: "none" }}
              onChange={async (e) => {
                const file = e.target.files?.[0];
                e.target.value = "";
                if (!file) return;
                setIntelBusy(true);
                setErr("");
                setIntelNotice(`Running side-by-side record diff on ${file.name}…`);
                try {
                  const res = await api.runOpposingDiff(id, file);
                  setIntelNotice(`✓ ${res.notice}`);
                  const refreshed = await api.getS04(id);
                  accept(refreshed);
                  bumpGate();
                } catch (ex) {
                  setErr(ex instanceof ApiError ? ex.message : "Could not run opposing record diff.");
                } finally {
                  setIntelBusy(false);
                }
              }}
            />
          </label>
        </div>
        {intelNotice ? <small style={{ color: "#dbeafe" }}>{intelNotice}</small> : null}
      </div>

      {data.notice ? <p className="run-badge">{data.notice}</p> : null}

      {data.declared_evidence.length ? (
        <div className="group">
          <h4>Evidence you mentioned in Station 2 (1-to-1)</h4>
          <ul className="decl-list">
            {data.declared_evidence.map((item) => {
              const holder = data.exhibits.find((e) => e.id === item.sealed_by_exhibit_id);
              return (
                <li key={item.id} className={"decl-item" + (holder ? " decl-sealed" : "")}>
                  <span>{holder ? "✓" : "○"}</span>
                  <span className="decl-text">{item.text}</span>
                  {holder ? <span className="rule">Locker #{holder.locker_no}</span> : <span className="decl-wait">Waiting</span>}
                </li>
              );
            })}
          </ul>
        </div>
      ) : null}

      {data.exhibits.length ? (
        <div className="group">
          <div
            style={{
              padding: "10px 12px",
              borderRadius: 9,
              background: "linear-gradient(135deg, rgba(31,58,95,0.45), rgba(30,27,75,0.38))",
              border: "1px solid rgba(232,196,107,0.45)",
              display: "flex",
              flexDirection: "column",
              gap: 8,
              marginBottom: 10,
            }}
          >
            <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", justifyContent: "space-between", gap: 6 }}>
              <b style={{ color: "#f2c14e", fontSize: 12 }}>⚡ Gemini Case Intelligence (100% Non-UPL · All Results Start PENDING)</b>
            </div>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
              <button
                type="button"
                className="chip chip-mini chip-on"
                disabled={busy || intelBusy}
                onClick={async () => {
                  setIntelBusy(true);
                  setErr("");
                  setIntelNotice("Running Gemini Vision across all unindexed Vault photos & PDFs…");
                  try {
                    const res = await api.runVaultVisionBatch(id);
                    setIntelNotice(`✓ ${res.notice}`);
                    const refreshed = await api.getS04(id);
                    setData(refreshed);
                    bumpGate();
                  } catch (e) {
                    setErr(e instanceof ApiError ? e.message : "Could not run Vision Batch.");
                  } finally {
                    setIntelBusy(false);
                  }
                }}
              >
                {intelBusy ? "Working…" : "🔍 Auto-Label & OCR All Photos (Vision Batch)"}
              </button>
              <button
                type="button"
                className="chip chip-mini"
                disabled={busy || intelBusy}
                onClick={async () => {
                  setIntelBusy(true);
                  setErr("");
                  setIntelNotice("Cross-comparing all facts, OCR statements & exhibits…");
                  try {
                    const res = await api.runCrossCompare(id);
                    setIntelNotice(`✓ ${res.notice}`);
                    bumpGate();
                  } catch (e) {
                    setErr(e instanceof ApiError ? e.message : "Could not cross-compare documents.");
                  } finally {
                    setIntelBusy(false);
                  }
                }}
              >
                ⚖️ Cross-Compare All Docs (Find Contradictions)
              </button>
            </div>
            {intelNotice ? <small style={{ color: "#dbeafe" }}>{intelNotice}</small> : null}
          </div>
          <h4 className="step">2 · Link each locker to a fact &amp; stamp affidavit</h4>
          {data.exhibits.map((ex) => (
            <div key={ex.id} className="locker">
              <div className="locker-head">
                <a className="thumb-wrap" href={ex.file_url} target="_blank" rel="noreferrer" title={`Open ${ex.filename}`}>
                  {ex.is_image ? (
                    <img src={ex.file_url} alt={ex.label} className="vault-thumb" />
                  ) : ex.is_video ? (
                    <span className="doc-thumb">🎬 VID</span>
                  ) : ex.is_audio ? (
                    <span className="doc-thumb">🔊 AUD</span>
                  ) : (
                    <span className="doc-thumb">{ex.filename.toLowerCase().endsWith(".pdf") ? "PDF" : "FILE"}</span>
                  )}
                </a>
                <div className="locker-meta">
                  <div className="locker-top">
                    <span className="badge">{ex.exhibit_code}</span>
                    {ex.origin === "served_papers" ? <span className="rule">Served papers</span> : null}
                    {ex.size_bytes ? <small className="locker-size">{formatSize(ex.size_bytes)}</small> : null}
                  </div>
                  {editingId === ex.id ? (
                    <div className="voice-row">
                      <input
                        data-optional-edit
                        className="edit-box"
                        value={editLabel}
                        onChange={(e) => setEditLabel(e.target.value)}
                        aria-label="Edit exhibit label (optional)"
                      />
                      <button type="button" className="yes" aria-label="Save label" onClick={() => saveLabel(ex)}>✓</button>
                    </div>
                  ) : (
                    <div className="locker-title">{ex.label}</div>
                  )}
                  <small className="locker-file">{ex.filename}</small>
                </div>
                <div className="card-btns">
                  <button
                    type="button"
                    className="pencil"
                    aria-label={`Rename Locker ${ex.locker_no}`}
                    onClick={() => {
                      setEditingId(editingId === ex.id ? null : ex.id);
                      setEditLabel(ex.label);
                    }}
                  >
                    ✎
                  </button>
                  <button
                    type="button"
                    className="no"
                    aria-label={`Remove Locker ${ex.locker_no}`}
                    disabled={busy}
                    onClick={() => void run(() => api.deleteExhibit(id, ex.id))}
                  >
                    ✕
                  </button>
                </div>
              </div>

              {ex.is_video ? (
                <video controls preload="metadata" className="vault-video" src={ex.file_url} />
              ) : ex.is_audio ? (
                <audio controls preload="metadata" className="vault-audio" src={ex.file_url} />
              ) : null}

              {ex.is_video || ex.is_audio ? (
                <div className="locker-sec">
                  <div className="pick-row">
                    <button
                      type="button"
                      className="chip chip-mini"
                      disabled={busy || ocrBusyId === ex.id}
                      onClick={async () => {
                        setOcrBusyId(ex.id);
                        setErr("");
                        try {
                          const res = await api.generateExhibitTranscript(id, ex.id);
                          setOcrNoticeById((m) => ({ ...m, [ex.id]: `✓ ${res.notice}` }));
                          const refreshed = await api.getS04(id);
                          setData(refreshed);
                          bumpGate();
                        } catch (e) {
                          setErr(e instanceof ApiError ? e.message : "Could not generate exhibit transcript.");
                        } finally {
                          setOcrBusyId(null);
                        }
                      }}
                    >
                      <span>{ocrBusyId === ex.id ? "Generating Transcript…" : "🎙️ Generate Timestamped Transcript (.pdf)"}</span>
                    </button>
                  </div>
                  {ocrNoticeById[ex.id] ? <small className="locker-file">{ocrNoticeById[ex.id]}</small> : null}
                </div>
              ) : null}

              {ex.is_image || ex.filename.toLowerCase().endsWith(".pdf") ? (
                <div className="locker-sec">
                  <div className="pick-row">
                    <button
                      type="button"
                      className="chip chip-mini"
                      disabled={busy || ocrBusyId === ex.id}
                      onClick={() => void transcribeExhibit(ex)}
                    >
                      <span>
                        {ocrBusyId === ex.id
                          ? "Transcribing…"
                          : (ocrTextById[ex.id] || ex.ocr_text)
                            ? "🔍 Re-transcribe Screenshot / Scan"
                            : "🔍 Transcribe Screenshot / Scan"}
                      </span>
                    </button>
                  </div>
                  {ocrNoticeById[ex.id] ? (
                    <small className="locker-file">{ocrNoticeById[ex.id]}</small>
                  ) : null}
                  {ocrTextById[ex.id] || ex.ocr_text ? (
                    <div
                      style={{
                        marginTop: 6,
                        padding: "8px 10px",
                        borderRadius: 6,
                        background: "rgba(15, 23, 42, 0.55)",
                        border: "1px solid rgba(148, 163, 184, 0.25)",
                        fontSize: 12,
                        whiteSpace: "pre-wrap",
                        maxHeight: 160,
                        overflowY: "auto",
                      }}
                    >
                      <div style={{ fontWeight: 600, marginBottom: 4, opacity: 0.85 }}>
                        Verbatim Transcript ({isBc ? "BCSC Rule 22-3 redacted" : "TRCP 21c redacted"} · saved as PENDING statement)
                      </div>
                      {ocrTextById[ex.id] || ex.ocr_text}
                    </div>
                  ) : null}
                </div>
              ) : null}

              {(data.claims ?? []).length ? (
                <div className="locker-sec">
                  <div className="locker-sec-label">
                    {caseData.role === "defendant" ? "Link to defense(s) / claim(s) this exhibit supports:" : "Link to claim(s) this exhibit supports:"}
                  </div>
                  <div className="pick-row">
                    {(data.claims ?? []).map((cl) => {
                      const on = (ex.linked_claim_ids ?? []).includes(cl.id);
                      return (
                        <button
                          key={cl.id}
                          type="button"
                          className={"chip chip-mini" + (on ? " chip-on" : "")}
                          aria-pressed={on}
                          disabled={busy}
                          onClick={() => toggleClaim(ex, cl.id)}
                        >
                          <span>{on ? "✓ " : "+ "}{cl.label}</span>
                        </button>
                      );
                    })}
                  </div>
                </div>
              ) : null}

              {data.declared_evidence.length ? (
                <div className="locker-sec">
                  <div className="locker-sec-label">Manual match to mentioned evidence (1-to-1):</div>
                  <div className="pick-row">
                    {data.declared_evidence.map((item) => {
                      const on = ex.matched_evidence_fact_id === item.id;
                      const otherLocker = item.sealed_by_exhibit_id && !on
                        ? data.exhibits.find((e) => e.id === item.sealed_by_exhibit_id)
                        : null;
                      return (
                        <button
                          key={item.id}
                          type="button"
                          className={"chip chip-mini" + (on ? " chip-on" : "")}
                          aria-pressed={on}
                          disabled={busy || Boolean(otherLocker)}
                          onClick={() => toggleDeclared(ex, item.id)}
                        >
                          <span>{on ? "✓ " : "+ "}{item.text.length > 48 ? item.text.slice(0, 47) + "…" : item.text}</span>
                          {otherLocker ? <small>Locker #{otherLocker.locker_no}</small> : null}
                        </button>
                      );
                    })}
                  </div>
                </div>
              ) : null}

              {data.facts.length ? (
                <div className="locker-sec">
                  <div className="locker-sec-label">Tap which fact this proves:</div>
                  <div className="pick-row">
                    {data.facts.map((f) => {
                      const on = ex.linked_fact_ids.includes(f.id);
                      const label = f.kind === "money" ? `${money(f.amount)} — ${f.text}` : f.text;
                      return (
                        <button
                          key={f.id}
                          type="button"
                          className={"chip chip-mini" + (on ? " chip-on" : "")}
                          aria-pressed={on}
                          disabled={busy}
                          onClick={() => toggleFact(ex, f.id)}
                        >
                          <span>{on ? "✓ " : "+ "}{label.length > 52 ? label.slice(0, 51) + "…" : label}</span>
                          {f.occurred_on ? <small>{prettyDate(f.occurred_on)}</small> : null}
                        </button>
                      );
                    })}
                  </div>
                </div>
              ) : null}

              <div className="locker-sec">
                <div className="locker-sec-label">What does this exhibit prove? (optional note):</div>
                {editingNoteId === ex.id ? (
                  <div className="voice-row">
                    <input
                      data-optional-edit
                      className="edit-box"
                      value={editNote}
                      placeholder="e.g., Shows damage at 1:12 timestamp"
                      onChange={(e) => setEditNote(e.target.value)}
                      aria-label="Proof note (optional)"
                    />
                    <button type="button" className="yes" aria-label="Save proof note" onClick={() => saveNote(ex)}>✓</button>
                  </div>
                ) : (
                  <div className="voice-row">
                    <span className="hint" style={{ margin: 0 }}>{ex.proof_note || "No proof note added yet."}</span>
                    <button
                      type="button"
                      className="pencil"
                      aria-label={`Edit proof note for Locker ${ex.locker_no}`}
                      onClick={() => {
                        setEditingNoteId(ex.id);
                        setEditNote(ex.proof_note ?? "");
                      }}
                    >
                      ✎ {ex.proof_note ? "Edit note" : "Add proof note"}
                    </button>
                  </div>
                )}
              </div>

              <div className="locker-sec">
                <div className="locker-sec-label">Affidavit Stamp Desk:</div>
                <div className="pick-row">
                  {affidavits.map((a) => {
                    const on = ex.affidavit_type === a.id;
                    return (
                      <button
                        key={a.id || "none"}
                        type="button"
                        className={"chip chip-mini" + (on ? " chip-on" : "")}
                        aria-pressed={on}
                        disabled={busy}
                        onClick={() => void run(() => api.patchExhibit(id, ex.id, { affidavit_type: a.id }))}
                      >
                        <span>{a.label}</span>
                        <small>{a.hint}</small>
                      </button>
                    );
                  })}
                </div>
              </div>
            </div>
          ))}

          <div
            className="locker"
            style={{ marginTop: 12, borderColor: "rgba(212, 168, 67, 0.45)" }}
          >
            <div className="locker-head" style={{ alignItems: "center" }}>
              <div className="locker-meta">
                <div className="locker-title">3 · Check for Missed Links (After Manual Match)</div>
                <small className="locker-file">
                  Cross-checks your transcribed screenshots &amp; PDFs against your active claims and confirmed facts. Nothing is linked until you tap ✓ Add Link.
                </small>
              </div>
              <button
                type="button"
                className="btn-secondary"
                disabled={busy || missedBusy}
                onClick={() => void runMissedLinkCheck()}
              >
                {missedBusy ? "Checking…" : "🔎 Check for Missed Links"}
              </button>
            </div>
            {missedNotice ? <p className="run-badge" style={{ marginTop: 8 }}>{missedNotice}</p> : null}
            {missedSuggestions.length > 0 ? (
              <div style={{ display: "grid", gap: 8, marginTop: 8 }}>
                {missedSuggestions.map((s) => (
                  <div
                    key={s.id}
                    style={{
                      padding: "8px 10px",
                      borderRadius: 6,
                      background: "rgba(15, 23, 42, 0.55)",
                      border: "1px solid rgba(148, 163, 184, 0.25)",
                    }}
                  >
                    <div style={{ display: "flex", justifyContent: "space-between", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
                      <div>
                        <span className="badge">{s.exhibit_code}</span>{" "}
                        <strong>→ {s.target_type === "claim" ? "Claim" : "Fact"}: {s.target_label}</strong>
                      </div>
                      <div className="card-btns">
                        <button
                          type="button"
                          className="yes"
                          disabled={busy}
                          onClick={() => void applyMissedLink(s)}
                        >
                          ✓ Add Link
                        </button>
                        <button
                          type="button"
                          className="no"
                          disabled={busy}
                          onClick={() => setMissedSuggestions((prev) => prev.filter((item) => item.id !== s.id))}
                        >
                          ✕ Dismiss
                        </button>
                      </div>
                    </div>
                    {s.reason ? <p className="hint" style={{ margin: "4px 0 2px" }}>{s.reason}</p> : null}
                    {s.quote ? (
                      <small style={{ opacity: 0.8, fontStyle: "italic" }}>
                        Quote from {s.exhibit_code}: “{s.quote}”
                      </small>
                    ) : null}
                  </div>
                ))}
              </div>
            ) : null}
          </div>
        </div>
      ) : (
        <div className="defer-box">
          <button
            type="button"
            className={"chip" + (data.vault_deferred ? " chip-on" : "")}
            aria-pressed={data.vault_deferred}
            disabled={busy}
            onClick={() => void run(() => api.deferVault(id, !data.vault_deferred))}
          >
            <span>{data.vault_deferred ? "✓ I'll add exhibits later" : "I don't have files handy yet — I'll add them later"}</span>
            <small>You can return to the Vault any time before filing or trial.</small>
          </button>
        </div>
      )}

      {!isBc ? (
        <div
          style={{
            marginTop: 10,
            padding: "9px 11px",
            borderRadius: 8,
            background: "rgba(31,58,95,0.28)",
            border: "1px solid rgba(148,163,184,0.28)",
            display: "flex",
            flexWrap: "wrap",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 8,
            fontSize: 12,
          }}
        >
          <span>
            {(caseData?.jurisdiction || "TX").toUpperCase() === "BC" ? (
              <>
                <b>✒️ Need a Commissioned Affidavit?</b> In British Columbia, court affidavits must be sworn before a BC Notary Public, lawyer, or Commissioner for Taking Affidavits (BC Evidence Act, s. 60).
              </>
            ) : (
              <>
                <b>✒️ Need a Notarized Affidavit?</b> Most Texas filings accept a free Unsworn Declaration (CPRC § 132.001). For Sworn Accounts (TRCP 185) or lien affidavits, use Remote Online Notarization.
              </>
            )}
          </span>
          <button
            type="button"
            className="chip chip-mini"
            disabled={busy}
            onClick={async () => {
              setBusy(true);
              setErr("");
              try {
                const res = await api.startRonSession(id, "Sworn Affidavit / Business Records Verification");
                window.open(res.session_url, "_blank", "noopener,noreferrer");
              } catch (e) {
                setErr(e instanceof ApiError ? e.message : "Could not open Notary / Commissioning session.");
              } finally {
                setBusy(false);
              }
            }}
          >
            {(caseData?.jurisdiction || "TX").toUpperCase() === "BC"
              ? "✒️ Find a BC Notary / Commissioner ↗"
              : "✒️ Open Remote Online Notary (RON) ↗"}
          </button>
        </div>
      ) : null}

      {err ? <p className="error">{err}</p> : null}
    </div>
  );
}
