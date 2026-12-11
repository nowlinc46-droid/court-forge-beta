import { useRef, useState, type ReactNode } from "react";

/** Drag a file here or tap to pick one. */
export function DropZone(props: { label: string; hint?: string; accept?: string; busy?: boolean; onFile: (f: File) => void }) {
  const [over, setOver] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  return (
    <div
      className={"drop" + (over ? " drop-over" : "")}
      onDragOver={(e) => {
        e.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => {
        e.preventDefault();
        setOver(false);
        const f = e.dataTransfer.files?.[0];
        if (f) props.onFile(f);
      }}
      onClick={() => input.current?.click()}
      role="button"
      tabIndex={0}
    >
      <b>{props.busy ? "Reading…" : props.label}</b>
      {props.hint ? <small>{props.hint}</small> : null}
      <input
        ref={input}
        type="file"
        hidden
        accept={props.accept}
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) props.onFile(f);
          e.target.value = "";
        }}
      />
    </div>
  );
}

/** A suggestion the user accepts (✓) or rejects (✕). Editing is optional, behind the pencil. */
export function ConfirmCard(props: {
  title: ReactNode;
  sub?: ReactNode;
  quote?: string;
  confirmed: boolean;
  editValue?: string;
  onConfirm: (edited?: string) => void;
  onReject: () => void;
}) {
  const [editing, setEditing] = useState(false);
  const [val, setVal] = useState(props.editValue ?? "");
  return (
    <div className={"card" + (props.confirmed ? " card-ok" : "")}>
      <div className="card-body">
        <div className="card-title">{props.title}</div>
        {props.sub ? <div className="card-sub">{props.sub}</div> : null}
        {props.quote ? <div className="card-quote">“{props.quote}”</div> : null}
        {editing ? (
          <input data-optional-edit className="edit-box" value={val} onChange={(e) => setVal(e.target.value)} aria-label="Edit (optional)" />
        ) : null}
      </div>
      <div className="card-btns">
        {props.confirmed && !editing ? (
          <span className="ok">✓</span>
        ) : (
          <>
            <button type="button" className="yes" aria-label="Confirm" onClick={() => { props.onConfirm(editing ? val : undefined); setEditing(false); }}>
              ✓
            </button>
            <button type="button" className="no" aria-label="Reject" onClick={props.onReject}>
              ✕
            </button>
          </>
        )}
        {props.editValue !== undefined ? (
          <button type="button" className="pencil" aria-label="Edit (optional)" onClick={() => setEditing((v) => !v)}>
            ✎
          </button>
        ) : null}
      </div>
    </div>
  );
}
