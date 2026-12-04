/**
 * Strictly lazy-loaded, 100% in-browser local OCR (Tesseract.js) and
 * Audio/Video Transcription (Transformers.js + Whisper).
 *
 * Zero server cost, zero cloud uploads of large videos, and zero bytes
 * added to the initial page bundle (loaded only when user clicks a button).
 */

export interface LocalTranscriptOutput {
  text: string;
  timestamps: Array<{ time: string; note: string }>;
  modelLabel: string;
}

export interface LocalOcrOutput {
  text: string;
  modelLabel: string;
}

function formatSeconds(sec: number | null | undefined): string {
  if (typeof sec !== 'number' || !Number.isFinite(sec) || sec < 0) return '00:00';
  const total = Math.floor(sec);
  const hrs = Math.floor(total / 3600);
  const mins = Math.floor((total % 3600) / 60);
  const secs = total % 60;
  if (hrs > 0) {
    return `${String(hrs).padStart(2, '0')}:${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
  }
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
}

async function decodeTo16kMono(
  blob: Blob,
  onProgress?: (msg: string) => void,
): Promise<{ samples: Float32Array; durationSec: number }> {
  onProgress?.('Extracting audio track locally in your browser...');
  const arrayBuf = await blob.arrayBuffer();
  const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
  if (!AudioCtx) {
    throw new Error('This browser does not support Web Audio decoding. Try Chrome, Edge, or Firefox.');
  }
  const ctx = new AudioCtx();
  let decoded: AudioBuffer;
  try {
    decoded = await ctx.decodeAudioData(arrayBuf.slice(0));
  } catch {
    throw new Error(
      'Your browser could not decode the audio track in this file (unsupported codec or no audio stream). Try converting to MP4 (AAC) or MP3/WAV.',
    );
  } finally {
    await ctx.close().catch(() => {});
  }

  const targetRate = 16000;
  const durationSec = decoded.duration || decoded.length / decoded.sampleRate;
  const targetLength = Math.max(1, Math.ceil(durationSec * targetRate));
  onProgress?.(`Preparing ${formatSeconds(durationSec)} of audio for speech-to-text...`);

  const offline = new OfflineAudioContext(1, targetLength, targetRate);
  const src = offline.createBufferSource();
  src.buffer = decoded;
  src.connect(offline.destination);
  src.start(0);
  const rendered = await offline.startRendering();
  return { samples: rendered.getChannelData(0), durationSec };
}

// Cache the loaded Whisper pipeline per model ID inside the tab so repeat runs are instant.
const asrPipelineCache = new Map<string, Promise<unknown>>();

export async function runLocalAudioVideoTranscribe(
  fileOrBlob: Blob,
  lang: 'en' | 'es' = 'en',
  onProgress?: (msg: string) => void,
): Promise<LocalTranscriptOutput> {
  const { samples, durationSec } = await decodeTo16kMono(fileOrBlob, onProgress);

  onProgress?.('Loading local Whisper engine (downloads once ~40 MB, then cached)...');
  const { pipeline, env } = await import('@huggingface/transformers');
  env.allowLocalModels = false;

  const modelId = lang === 'es' ? 'Xenova/whisper-tiny' : 'Xenova/whisper-tiny.en';
  let pipePromise = asrPipelineCache.get(modelId);
  if (!pipePromise) {
    pipePromise = pipeline('automatic-speech-recognition', modelId, {
      dtype: 'q8',
      progress_callback: (info: { status?: string; progress?: number; file?: string }) => {
        if (info?.status === 'progress' && typeof info.progress === 'number') {
          onProgress?.(`Loading local speech model (${Math.round(info.progress)}%)...`);
        }
      },
    });
    asrPipelineCache.set(modelId, pipePromise);
  }

  let transcriber: (audio: Float32Array, opts: Record<string, unknown>) => Promise<{
    text?: string;
    chunks?: Array<{ text?: string; timestamp?: [number | null, number | null] }>;
  }>;
  try {
    transcriber = (await pipePromise) as typeof transcriber;
  } catch (err) {
    asrPipelineCache.delete(modelId);
    throw new Error(
      `Could not load local Whisper speech model (${err instanceof Error ? err.message : String(err)}). Check internet connection for the one-time model download.`,
    );
  }

  onProgress?.(`Transcribing ${formatSeconds(durationSec)} locally on your device (no server upload)...`);
  const opts: Record<string, unknown> = {
    chunk_length_s: 30,
    stride_length_s: 5,
    return_timestamps: true,
  };
  if (lang === 'es') {
    opts.language = 'spanish';
    opts.task = 'transcribe';
  }

  const out = await transcriber(samples, opts);
  const chunks = Array.isArray(out?.chunks) ? out.chunks : [];
  const lines: string[] = [];
  const allTimestamps: Array<{ time: string; note: string }> = [];

  if (chunks.length > 0) {
    for (const ch of chunks) {
      const txt = (ch.text || '').trim();
      if (!txt) continue;
      const startSec = Array.isArray(ch.timestamp) ? ch.timestamp[0] : null;
      const stamp = formatSeconds(startSec);
      lines.push(`[${stamp}] ${txt}`);
      allTimestamps.push({ time: stamp, note: txt.slice(0, 140) });
    }
  } else if (out?.text && out.text.trim()) {
    lines.push(`[00:00] ${out.text.trim()}`);
    allTimestamps.push({ time: '00:00', note: out.text.trim().slice(0, 140) });
  }

  const finalText = lines.join('\n').trim();
  if (!finalText) {
    throw new Error('No clear speech was detected in this recording. You can still attach a manual transcript.');
  }

  // Keep up to 12 evenly sampled timestamps so the Vault & Binder stay clean and readable.
  let pickedTimestamps = allTimestamps;
  if (allTimestamps.length > 12) {
    pickedTimestamps = [];
    const step = (allTimestamps.length - 1) / 11;
    for (let i = 0; i < 12; i++) {
      pickedTimestamps.push(allTimestamps[Math.round(i * step)]);
    }
  }

  return {
    text: finalText,
    timestamps: pickedTimestamps,
    modelLabel: `Whisper Local (${modelId}, in-browser)`,
  };
}

export async function runLocalImageOcr(
  fileOrBlob: Blob,
  lang: 'en' | 'es' = 'en',
  onProgress?: (msg: string) => void,
): Promise<LocalOcrOutput> {
  onProgress?.('Loading local screenshot text reader (Tesseract.js)...');
  const { createWorker } = await import('tesseract.js');
  const ocrLang = lang === 'es' ? 'spa' : 'eng';
  let worker: Awaited<ReturnType<typeof createWorker>> | null = null;
  try {
    worker = await createWorker(ocrLang, 1, {
      logger: (m: { status?: string; progress?: number }) => {
        if (m?.status && typeof m.progress === 'number') {
          onProgress?.(`Reading image text locally (${Math.round(m.progress * 100)}%)...`);
        }
      },
    });
    const res = await worker.recognize(fileOrBlob);
    const cleaned = (res?.data?.text || '')
      .replace(/\r\n/g, '\n')
      .replace(/\n{3,}/g, '\n\n')
      .trim();
    if (!cleaned || cleaned.length < 2) {
      throw new Error('No readable text was found inside this image/screenshot.');
    }
    return {
      text: cleaned,
      modelLabel: `Tesseract.js Local OCR (${ocrLang.toUpperCase()}, in-browser)`,
    };
  } finally {
    if (worker) {
      await worker.terminate().catch(() => {});
    }
  }
}
