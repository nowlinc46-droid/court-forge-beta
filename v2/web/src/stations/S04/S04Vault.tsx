import { useEffect, useState } from "react";
import { api, ApiError, type ExhibitCard, type S04Data } from "../../api";
import { DropZone } from "../../input/cards";
import { prettyDate } from "../../input/DateTap";
import { useUi } from "../../store";

const AFFIDAVITS: { id: ExhibitCard["affidavit_type"]; label: string; hint: string }[] = [
  { id: "", label: "No affidavit", hint: "Testify live" },
  { id: "business_records", label: "Business Records", hint: "TRE 902(10)" },
  { id: "personal_knowledge", label: "Sworn Affidavit", hint: "TRE 901" },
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

              {(data.claims ?? []).length ? (
                <div className="locker-sec">
                  <div className="locker-sec-label">Link to claim(s) this exhibit supports:</div>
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
                  {AFFIDAVITS.map((a) => {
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

      {err ? <p className="error">{err}</p> : null}
    </div>
  );
}
