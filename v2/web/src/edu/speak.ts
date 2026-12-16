/** Spoken education: uses server-rendered WAV (/api/v2/tts) via HTML5 Audio with strict single-voice locking. */
let activeAudio: HTMLAudioElement | null = null;
let activeUtterance: SpeechSynthesisUtterance | null = null;
let speakSeq = 0;

export function canSpeak(): boolean {
  return typeof window !== "undefined";
}

function fallbackSpeech(text: string, seq: number, onEnd?: () => void): void {
  if (seq !== speakSeq || typeof window === "undefined" || !("speechSynthesis" in window)) {
    onEnd?.();
    return;
  }
  const synth = window.speechSynthesis;
  synth.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.rate = 0.94;
  u.lang = "en-US";
  const voices = synth.getVoices?.() || [];
  const preferred = voices.find((v) => /en[-_]US/i.test(v.lang) && /natural|google|aria|guy|andrew|david|zira/i.test(v.name)) || voices.find((v) => /en/i.test(v.lang));
  if (preferred) u.voice = preferred;
  activeUtterance = u;
  let doneCalled = false;
  const finish = () => {
    if (doneCalled) return;
    doneCalled = true;
    if (activeUtterance === u) activeUtterance = null;
    if (seq === speakSeq) onEnd?.();
  };
  u.onend = finish;
  u.onerror = finish;
  synth.resume();
  synth.speak(u);
}

export function speak(text: string, onEnd?: () => void): void {
  stopSpeaking();
  const mySeq = ++speakSeq;
  if (!canSpeak() || !text.trim()) {
    onEnd?.();
    return;
  }
  if (typeof Audio === "undefined" || /jsdom/i.test(navigator.userAgent || "")) {
    fallbackSpeech(text, mySeq, onEnd);
    return;
  }

  const url = `/api/v2/tts?text=${encodeURIComponent(text.slice(0, 1400))}`;
  const audio = new Audio(url);
  audio.volume = 1.0;
  activeAudio = audio;

  let finished = false;
  const done = () => {
    if (finished) return;
    finished = true;
    if (activeAudio === audio) activeAudio = null;
    if (mySeq === speakSeq) onEnd?.();
  };

  audio.onended = done;
  audio.onerror = () => {
    if (activeAudio === audio) activeAudio = null;
    if (mySeq === speakSeq) fallbackSpeech(text, mySeq, onEnd);
  };

  const p = audio.play();
  if (p && typeof p.then === "function") {
    p.then(() => {
      // If another speak() or stopSpeaking() fired while play() was pending, immediately silence this stale track
      if (mySeq !== speakSeq) {
        try {
          audio.pause();
          audio.src = "";
        } catch {
          // ignore
        }
      }
    }).catch(() => {
      if (activeAudio === audio) activeAudio = null;
      if (mySeq === speakSeq) fallbackSpeech(text, mySeq, onEnd);
    });
  }
}

export function stopSpeaking(): void {
  speakSeq += 1;
  if (activeAudio) {
    try {
      activeAudio.pause();
      activeAudio.currentTime = 0;
      activeAudio.src = "";
    } catch {
      // ignore
    }
    activeAudio = null;
  }
  activeUtterance = null;
  if (typeof window !== "undefined" && "speechSynthesis" in window) {
    window.speechSynthesis.cancel();
  }
}
