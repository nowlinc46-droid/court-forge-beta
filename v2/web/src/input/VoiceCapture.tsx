/**
 * Voice-first capture. Uses the browser's speech recognition where available.
 * Typing is only an optional fallback behind the pencil (data-optional-edit).
 * The recognizer is isolated here so it can be swapped for local Whisper later
 * without touching any station.
 */
import { useEffect, useRef, useState } from "react";

// Minimal typing for the Web Speech API (not in lib.dom for all TS versions).
interface SpeechResultLike {
  isFinal: boolean;
  0: { transcript: string };
}
interface SpeechEventLike {
  resultIndex: number;
  results: ArrayLike<SpeechResultLike>;
}
interface Recognizer {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  onresult: ((e: SpeechEventLike) => void) | null;
  onend: (() => void) | null;
  onerror: ((e: { error: string }) => void) | null;
  start: () => void;
  stop: () => void;
}

function makeRecognizer(): Recognizer | null {
  const w = window as unknown as { SpeechRecognition?: new () => Recognizer; webkitSpeechRecognition?: new () => Recognizer };
  const Ctor = w.SpeechRecognition ?? w.webkitSpeechRecognition;
  return Ctor ? new Ctor() : null;
}

export function speechSupported(): boolean {
  if (typeof window === "undefined") return false;
  const w = window as unknown as Record<string, unknown>;
  return !!(w.SpeechRecognition || w.webkitSpeechRecognition);
}

export function VoiceCapture(props: {
  label: string;
  prompt?: string;
  long?: boolean;
  busy?: boolean;
  submitLabel?: string;
  onText: (text: string) => void | Promise<void>;
}) {
  const [listening, setListening] = useState(false);
  const [finalText, setFinalText] = useState("");
  const [interim, setInterim] = useState("");
  const [editing, setEditing] = useState(false);
  const [err, setErr] = useState("");
  const rec = useRef<Recognizer | null>(null);
  const supported = speechSupported();

  useEffect(() => () => rec.current?.stop(), []);

  const start = () => {
    setErr("");
    const r = makeRecognizer();
    if (!r) return;
    r.continuous = !!props.long;
    r.interimResults = true;
    r.lang = "en-US";
    r.onresult = (e) => {
      let fin = "";
      let mid = "";
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const res = e.results[i];
        if (res.isFinal) fin += res[0].transcript;
        else mid += res[0].transcript;
      }
      if (fin) setFinalText((t) => (t ? t + " " : "") + fin.trim());
      setInterim(mid);
    };
    r.onerror = (e) => setErr(e.error === "not-allowed" ? "Microphone permission was blocked." : `Mic error: ${e.error}`);
    r.onend = () => {
      setListening(false);
      setInterim("");
    };
    rec.current = r;
    setFinalText(props.long ? finalText : "");
    r.start();
    setListening(true);
  };

  const stop = () => rec.current?.stop();

  const submit = async () => {
    const t = finalText.trim();
    if (!t) return;
    await props.onText(t);
    setFinalText("");
    setEditing(false);
  };

  return (
    <div className="voice">
      <div className="voice-label">{props.label}</div>
      {props.prompt ? <div className="voice-prompt">{props.prompt}</div> : null}
      <div className="voice-row">
        {supported ? (
          <button type="button" className={"mic" + (listening ? " mic-on" : "")} onClick={listening ? stop : start} disabled={props.busy}>
            {listening ? "■ Stop" : finalText ? "🎙️ Keep talking" : "🎙️ Tap to speak"}
          </button>
        ) : (
          <span className="voice-note">Voice isn't available in this browser. Use ✎ to type instead.</span>
        )}
        <button type="button" className="pencil" title="Fix by typing (optional)" onClick={() => setEditing((v) => !v)}>
          ✎
        </button>
      </div>
      {(finalText || interim) && !editing ? (
        <p className="transcript">
          {finalText} <span className="interim">{interim}</span>
        </p>
      ) : null}
      {editing ? (
        <textarea
          data-optional-edit
          className="edit-box"
          rows={props.long ? 5 : 2}
          value={finalText}
          onChange={(e) => setFinalText(e.target.value)}
          aria-label={`${props.label} (optional typing)`}
        />
      ) : null}
      {finalText && !listening ? (
        <div className="voice-row">
          <button type="button" className="tap tap-go" onClick={() => void submit()} disabled={props.busy}>
            {props.busy ? "Working…" : props.submitLabel ?? "✓ Use this"}
          </button>
          <button type="button" className="tap tap-plain" onClick={() => setFinalText("")} disabled={props.busy}>
            ↺ Clear
          </button>
        </div>
      ) : null}
      {err ? <p className="error">{err}</p> : null}
    </div>
  );
}
