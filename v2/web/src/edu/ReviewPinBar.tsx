import { useEffect, useState } from "react";
import { api, type ReviewPin } from "../api";

const ACTIONS: { id: ReviewPin["action"]; label: string }[] = [
  { id: "keep", label: "✓ Keep" },
  { id: "edit", label: "✎ Edit" },
  { id: "cut", label: "✂ Cut" },
];

/**
 * Global Review Pin bar (Keep / Edit / Cut + Note bar) active across all 15 stations.
 * - Highlight any text anywhere in the panel to pop open the Pin bar pre-filled with that text.
 * - Or tap "📌 Pin" at any time to pin the current station / step directly.
 */
export function ReviewPinBar(props: { caseId: string; stationId: string; stationLabel: string }) {
  const { caseId, stationId, stationLabel } = props;
  const [pins, setPins] = useState<ReviewPin[]>([]);
  const [composerOpen, setComposerOpen] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [scope, setScope] = useState<"station" | "all">("station");
  const [targetText, setTargetText] = useState("");
  const [action, setAction] = useState<ReviewPin["action"]>("edit");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let alive = true;
    api.listPins(caseId)
      .then((res) => {
        if (alive && Array.isArray(res?.pins)) setPins(res.pins);
      })
      .catch(() => {});
    return () => {
      alive = false;
    };
  }, [caseId]);

  // Listen for text highlighting anywhere in the document so user can immediately Pin (Keep / Edit / Cut + Note)
  useEffect(() => {
    const onMouseUp = () => {
      const sel = window.getSelection();
      const picked = (sel?.toString() || "").replace(/\s+/g, " ").trim();
      if (picked.length >= 3 && picked.length <= 280) {
        const anchor = sel?.anchorNode;
        const el = anchor instanceof Element ? anchor : anchor?.parentElement;
        if (el?.closest(".pin-composer")) return;
        setTargetText(picked);
        setComposerOpen(true);
      }
    };
    document.addEventListener("mouseup", onMouseUp);
    return () => document.removeEventListener("mouseup", onMouseUp);
  }, []);

  const saveNew = async () => {
    setBusy(true);
    try {
      const res = await api.createPin(caseId, {
        station_id: stationId,
        target_text: targetText.trim() || `${stationId} · ${stationLabel}`,
        action,
        note: note.trim(),
      });
      setPins(res.pins);
      setNote("");
      setTargetText("");
      setComposerOpen(false);
      setDrawerOpen(true);
    } finally {
      setBusy(false);
    }
  };

  const flipAction = async (p: ReviewPin, next: ReviewPin["action"]) => {
    setBusy(true);
    try {
      const res = await api.updatePin(caseId, p.id, { action: next });
      setPins(res.pins);
    } finally {
      setBusy(false);
    }
  };

  const remove = async (pinId: string) => {
    setBusy(true);
    try {
      const res = await api.deletePin(caseId, pinId);
      setPins(res.pins);
    } finally {
      setBusy(false);
    }
  };

  const stationPins = pins.filter((p) => p.station_id === stationId);
  const visible = scope === "station" ? stationPins : pins;

  return (
    <div className="pin-strip">
      <div className="pin-strip-head">
        <button
          type="button"
          className="pin-trigger"
          onClick={() => {
            if (!composerOpen && !targetText) setTargetText(`${stationId} · ${stationLabel}`);
            setComposerOpen((v) => !v);
          }}
        >
          📌 {composerOpen ? "Close Pin" : "Pin (Keep / Edit / Cut)"}
        </button>
        <button
          type="button"
          className="pin-count-btn"
          onClick={() => setDrawerOpen((v) => !v)}
        >
          Pins: {stationPins.length} here · {pins.length} total {drawerOpen ? "▾" : "▸"}
        </button>
      </div>

      {composerOpen ? (
        <div className="pin-composer" role="region" aria-label="Add review pin">
          <div className="pin-target-row">
            <span className="pin-tag">📌 Highlight / Target</span>
            <input
              data-optional-edit
              className="edit-box"
              value={targetText}
              onChange={(e) => setTargetText(e.target.value)}
              placeholder="Highlight any text on screen or label this spot"
              aria-label="Pinned text (optional)"
            />
          </div>
          <div className="pin-action-row">
            {ACTIONS.map((a) => (
              <button
                key={a.id}
                type="button"
                className={`pin-act pin-act-${a.id}${action === a.id ? " pin-act-on" : ""}`}
                onClick={() => setAction(a.id)}
              >
                {a.label}
              </button>
            ))}
          </div>
          <div className="pin-note-row">
            <input
              data-optional-edit
              className="edit-box"
              value={note}
              onChange={(e) => setNote(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !busy) void saveNew();
              }}
              placeholder="Note bar: what to change, keep, or cut…"
              aria-label="Pin note (optional)"
            />
            <button type="button" className="yes" disabled={busy} onClick={() => void saveNew()}>
              {busy ? "…" : "Save Pin"}
            </button>
          </div>
        </div>
      ) : null}

      {drawerOpen ? (
        <div className="pin-drawer">
          <div className="pin-drawer-tabs">
            <button type="button" className={scope === "station" ? "pill pill-on" : "pill"} onClick={() => setScope("station")}>
              This station ({stationPins.length})
            </button>
            <button type="button" className={scope === "all" ? "pill pill-on" : "pill"} onClick={() => setScope("all")}>
              All stations ({pins.length})
            </button>
          </div>
          {visible.length === 0 ? (
            <p className="hint" style={{ margin: "4px 0 0" }}>
              Highlight any words anywhere in the app or tap 📌 Pin above to mark Keep, Edit, or Cut with a note.
            </p>
          ) : (
            <div className="pin-list">
              {visible.map((p) => (
                <div key={p.id} className={`pin-card pin-card-${p.action}`}>
                  <div className="pin-card-top">
                    <span className="rule">{p.station_id}</span>
                    <span className={`pin-badge pin-badge-${p.action}`}>{p.action.toUpperCase()}</span>
                    <button type="button" className="no" aria-label="Delete pin" disabled={busy} onClick={() => void remove(p.id)}>
                      ✕
                    </button>
                  </div>
                  {p.target_text ? <div className="pin-quote">“{p.target_text}”</div> : null}
                  {p.note ? <div className="pin-note-text">{p.note}</div> : null}
                  <div className="pin-card-flip">
                    {ACTIONS.map((a) => (
                      <button
                        key={a.id}
                        type="button"
                        className={`pin-mini${p.action === a.id ? " pin-mini-on" : ""}`}
                        disabled={busy}
                        onClick={() => void flipAction(p, a.id)}
                      >
                        {a.label}
                      </button>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      ) : null}
    </div>
  );
}
