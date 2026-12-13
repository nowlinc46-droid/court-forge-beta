/**
 * Voice-first capture using MediaRecorder -> POST /api/v2/transcribe (Gemini audio).
 * Works reliably in every Chromium, Edge, Firefox, and embedded webview browser
 * (unlike Web Speech API, which fails in Electron/embedded Chromium without Google keys).
 * Optional typing stays strictly behind the ✎ pencil button (data-optional-edit).
 */
import { useEffect, useRef, useState } from "react";

export function micSupported(): boolean {
  return (
    typeof window !== "undefined" &&
    typeof navigator !== "undefined" &&
    typeof navigator.mediaDevices?.getUserMedia === "function" &&
    typeof MediaRecorder !== "undefined"
  );
}

function pickMime(): string {
  if (typeof MediaRecorder === "undefined") return "audio/webm";
  for (const m of ["audio/webm;codecs=opus", "audio/webm", "audio/ogg;codecs=opus", "audio/mp4"]) {
    if (MediaRecorder.isTypeSupported(m)) return m;
  }
  return "audio/webm";
}

function fmtSec(sec: number): string {
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  return `${m}:${String(s).padStart(2, "0")}`;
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
  const [transcribing, setTranscribing] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const [finalText, setFinalText] = useState("");
  const [editing, setEditing] = useState(false);
  const [err, setErr] = useState("");

  const recRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<number | null>(null);
  const supported = micSupported();

  const cleanup = () => {
    if (timerRef.current !== null) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    recRef.current = null;
  };

  useEffect(() => cleanup, []);

  const start = async () => {
    setErr("");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      chunksRef.current = [];
      const mime = pickMime();
      const rec = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined);
      recRef.current = rec;

      rec.ondataavailable = (e) => {
        if (e.data && e.data.size > 0) chunksRef.current.push(e.data);
      };

      rec.onstop = async () => {
        const blob = new Blob(chunksRef.current, { type: mime.split(";")[0] || "audio/webm" });
        cleanup();
        setListening(false);
        if (blob.size < 200) {
          setErr("No audio captured — speak a little longer before tapping Stop.");
          return;
        }
        setTranscribing(true);
        try {
          const fd = new FormData();
          fd.append("audio", blob, "recording.webm");
          const res = await fetch("/api/v2/transcribe", { method: "POST", body: fd });
          const body = await res.json().catch(() => ({}));
          if (!res.ok) {
            setErr(typeof body?.detail === "string" ? body.detail : "Could not transcribe audio. Try again or tap ✎.");
            return;
          }
          const spoken = (body?.text || "").trim();
          if (spoken) {
            setFinalText((prev) => (props.long && prev ? `${prev} ${spoken}` : spoken));
          } else {
            setErr("No speech heard. Try speaking closer to the mic.");
          }
        } catch {
          setErr("Could not reach the transcription server. Check connection or tap ✎.");
        } finally {
          setTranscribing(false);
        }
      };

      rec.start(250);
      setSeconds(0);
      setListening(true);
      timerRef.current = window.setInterval(() => setSeconds((s) => s + 1), 1000);
    } catch (e) {
      cleanup();
      setListening(false);
      const name = (e as { name?: string })?.name || "";
      if (name === "NotAllowedError" || name === "PermissionDeniedError") {
        setErr("Microphone permission was blocked. Allow mic access in your browser bar, or tap ✎ to type.");
      } else if (name === "NotFoundError") {
        setErr("No microphone found on this device. Tap ✎ to type instead.");
      } else {
        setErr("Could not start microphone. Tap ✎ to type instead.");
      }
    }
  };

  const stop = () => {
    if (recRef.current && recRef.current.state !== "inactive") {
      recRef.current.stop();
    }
  };

  const submit = async () => {
    const t = finalText.trim();
    if (!t) return;
    await props.onText(t);
    setFinalText("");
    setEditing(false);
  };

  const isBusy = !!props.busy || transcribing;

  return (
    <div className="voice">
      <div className="voice-label">{props.label}</div>
      {props.prompt ? <div className="voice-prompt">{props.prompt}</div> : null}
      <div className="voice-row">
        {supported ? (
          <button
            type="button"
            className={"mic" + (listening ? " mic-on" : "")}
            onClick={listening ? stop : () => void start()}
            disabled={isBusy}
          >
            {transcribing
              ? "⏳ Transcribing…"
              : listening
                ? `■ Stop (${fmtSec(seconds)})`
                : finalText
                  ? "🎙️ Record more"
                  : "🎙️ Tap to speak"}
          </button>
        ) : (
          <span className="voice-note">Voice isn't available in this browser. Use ✎ to type instead.</span>
        )}
        <button type="button" className="pencil" title="Fix by typing (optional)" onClick={() => setEditing((v) => !v)}>
          ✎
        </button>
      </div>
      {finalText && !editing ? <p className="transcript">{finalText}</p> : null}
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
      {finalText && !listening && !transcribing ? (
        <div className="voice-row">
          <button type="button" className="tap tap-go" onClick={() => void submit()} disabled={isBusy}>
            {props.busy ? "Working…" : props.submitLabel ?? "✓ Use this"}
          </button>
          <button type="button" className="tap tap-plain" onClick={() => setFinalText("")} disabled={isBusy}>
            ↺ Clear
          </button>
        </div>
      ) : null}
      {err ? <p className="error">{err}</p> : null}
    </div>
  );
}
