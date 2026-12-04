/**
 * Strictly lazy-loaded, 100% in-browser local OCR (Tesseract.js) and
 * High-Accuracy Audio/Video Transcription (Transformers.js v4 + Whisper).
 *
 * Key accuracy upgrades over naive tiny/q8 transcription:
 *  1. Studio-style Web Audio preprocessing: 85 Hz rumble high-pass filter,
 *     DynamicsCompressor (lifts quiet voices without clipping loud ones),
 *     DC-offset removal, and peak normalization to -0.4 dB.
 *  2. Keeps Whisper's acoustic encoder in fp32 (never squashes audio features to q8!)
 *     and supports 3 tiers: High Accuracy (Whisper Small, 244M — default),
 *     Balanced (Whisper Base, 74M), and Quick Draft (Whisper Tiny, 39M).
 *  3. Uses WebGPU GPU acceleration when available, with seamless WASM fallback.
 *  4. Silence-aware 28-second chunking with live MM:SS progress and anti-hallucination
 *     filtering so quiet pauses never generate bogus "Thank you" loops.
 */

export type TranscribeQuality = 'small' | 'base' | 'tiny';

export interface LocalTranscriptOutput {
  text: string;
  timestamps: Array<{ time: string; note: string }>;
  modelLabel: string;
}

export interface LocalOcrOutput {
  text: string;
  modelLabel: string;
}

const SAMPLE_RATE = 16000;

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

/**
 * Decode any browser-playable audio/video container to clean, voice-enhanced
 * 16 kHz mono Float32 PCM (high-pass rumble cut + dynamics leveling + peak normalize).
 */
async function decodeAndEnhance16kMono(
  blob: Blob,
  onProgress?: (msg: string) => void,
): Promise<{ samples: Float32Array; durationSec: number }> {
  onProgress?.('Extracting audio track locally in your browser...');
  const arrayBuf = await blob.arrayBuffer();
  const AudioCtx =
    window.AudioContext ||
    (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
  if (!AudioCtx) {
    throw new Error('This browser does not support Web Audio decoding. Try Chrome, Edge, or Firefox.');
  }
  const ctx = new AudioCtx();
  let decoded: AudioBuffer;
  try {
    decoded = await ctx.decodeAudioData(arrayBuf.slice(0));
  } catch {
    throw new Error(
      'Your browser could not decode the audio track in this file (unsupported codec or no audio stream). Try MP4 (AAC), MP3, or WAV.',
    );
  } finally {
    await ctx.close().catch(() => {});
  }

  const durationSec = decoded.duration || decoded.length / decoded.sampleRate;
  const targetLength = Math.max(1, Math.ceil(durationSec * SAMPLE_RATE));
  onProgress?.(`Cleaning & boosting voice clarity (${formatSeconds(durationSec)})...`);

  const offline = new OfflineAudioContext(1, targetLength, SAMPLE_RATE);
  const src = offline.createBufferSource();
  src.buffer = decoded;

  // 1) Strip low-frequency rumble (AC hum, handling thumps, traffic) below 85 Hz
  const highpass = offline.createBiquadFilter();
  highpass.type = 'highpass';
  highpass.frequency.value = 85;
  highpass.Q.value = 0.707;

  // 2) Gentle speech-presence lift around 2.8 kHz so phone/room voices cut through
  const presence = offline.createBiquadFilter();
  presence.type = 'peaking';
  presence.frequency.value = 2800;
  presence.Q.value = 1.0;
  presence.gain.value = 2.5;

  // 3) Dynamics compressor to bring up quiet speakers without distorting loud ones
  const comp = offline.createDynamicsCompressor();
  comp.threshold.value = -26;
  comp.knee.value = 18;
  comp.ratio.value = 4.0;
  comp.attack.value = 0.003;
  comp.release.value = 0.25;

  src.connect(highpass);
  highpass.connect(presence);
  presence.connect(comp);
  comp.connect(offline.destination);
  src.start(0);

  const rendered = await offline.startRendering();
  const raw = rendered.getChannelData(0);
  const samples = new Float32Array(raw.length);

  // Remove DC offset & peak-normalize to 0.95 (-0.4 dB)
  let mean = 0;
  for (let i = 0; i < raw.length; i++) mean += raw[i];
  mean /= Math.max(1, raw.length);

  let peak = 0;
  for (let i = 0; i < raw.length; i++) {
    const v = raw[i] - mean;
    samples[i] = v;
    const av = Math.abs(v);
    if (av > peak) peak = av;
  }
  if (peak > 1e-4) {
    const gain = Math.min(8.0, 0.95 / peak);
    for (let i = 0; i < samples.length; i++) {
      samples[i] *= gain;
    }
  }

  return { samples, durationSec };
}

function rmsEnergy(slice: Float32Array): number {
  if (!slice.length) return 0;
  let sum = 0;
  for (let i = 0; i < slice.length; i++) sum += slice[i] * slice[i];
  return Math.sqrt(sum / slice.length);
}

/**
 * Find the quietest pause point near targetEnd so we cut between words/sentences
 * instead of slicing a spoken word right in half.
 */
function findNaturalCutIndex(samples: Float32Array, start: number, maxEnd: number): number {
  if (maxEnd >= samples.length) return samples.length;
  const searchBack = Math.min(4 * SAMPLE_RATE, Math.floor((maxEnd - start) * 0.25));
  const winSize = Math.floor(0.15 * SAMPLE_RATE); // 150ms energy window
  let bestIdx = maxEnd;
  let bestRms = Number.POSITIVE_INFINITY;
  for (let pos = maxEnd - winSize; pos >= maxEnd - searchBack; pos -= Math.floor(0.08 * SAMPLE_RATE)) {
    if (pos <= start + SAMPLE_RATE) break;
    const e = rmsEnergy(samples.subarray(pos, pos + winSize));
    if (e < bestRms) {
      bestRms = e;
      bestIdx = pos + Math.floor(winSize / 2);
    }
  }
  return bestIdx;
}

const HALLUCINATION_PATTERNS = [
  /^\[?(blank[_\s-]?audio|silence|music|applause|inaudible|no speech)\]?\.?$/i,
  /^(thank you( for watching| very much)?|thanks for watching|please subscribe|like and subscribe)\.?$/i,
  /^(\.+|,+|-+|_+|\*+)$/,
];

function cleanWhisperText(raw: string): string {
  let s = (raw || '').replace(/\s+/g, ' ').trim();
  if (!s) return '';
  // Collapse pathological 3x+ repeated phrase loops (e.g. "yeah yeah yeah yeah")
  s = s.replace(/\b(\w+(?:\s+\w+){0,4})(?:\s+\1){2,}\b/gi, '$1');
  if (HALLUCINATION_PATTERNS.some((re) => re.test(s))) return '';
  return s;
}

function resolveModelSpec(quality: TranscribeQuality, lang: 'en' | 'es'): {
  modelId: string;
  sizeNote: string;
  label: string;
} {
  if (quality === 'small') {
    const modelId = lang === 'es' ? 'onnx-community/whisper-small' : 'onnx-community/whisper-small.en';
    return { modelId, sizeNote: '~240 MB', label: 'Whisper Small (High Accuracy)' };
  }
  if (quality === 'base') {
    const modelId = lang === 'es' ? 'onnx-community/whisper-base' : 'onnx-community/whisper-base.en';
    return { modelId, sizeNote: '~110 MB', label: 'Whisper Base (Balanced)' };
  }
  const modelId = lang === 'es' ? 'Xenova/whisper-tiny' : 'Xenova/whisper-tiny.en';
  return { modelId, sizeNote: '~55 MB', label: 'Whisper Tiny (Quick Draft)' };
}

type AsrCallable = (
  audio: Float32Array,
  opts: Record<string, unknown>,
) => Promise<{
  text?: string;
  chunks?: Array<{ text?: string; timestamp?: [number | null, number | null] }>;
}>;

const asrPipelineCache = new Map<string, Promise<{ pipe: AsrCallable; backend: string }>>();

async function hasWorkingWebGpu(): Promise<boolean> {
  try {
    const nav = navigator as Navigator & { gpu?: { requestAdapter: () => Promise<unknown | null> } };
    if (!nav.gpu) return false;
    const adapter = await nav.gpu.requestAdapter();
    return Boolean(adapter);
  } catch {
    return false;
  }
}

async function loadAsrPipeline(
  modelId: string,
  sizeNote: string,
  onProgress?: (msg: string) => void,
): Promise<{ pipe: AsrCallable; backend: string }> {
  const cached = asrPipelineCache.get(modelId);
  if (cached) return cached;

  const loader = (async () => {
    const { pipeline, env } = await import('@huggingface/transformers');
    env.allowLocalModels = false;

    const progressCb = (info: { status?: string; progress?: number; file?: string }) => {
      if (info?.status === 'progress' && typeof info.progress === 'number') {
        const shortFile = (info.file || '').split('/').pop() || '';
        onProgress?.(`Downloading ${modelId.split('/').pop()} (${Math.round(info.progress)}% · ${shortFile})...`);
      }
    };

    const gpuOk = await hasWorkingWebGpu();
    if (gpuOk) {
      try {
        onProgress?.(`Loading ${modelId.split('/').pop()} on WebGPU (${sizeNote}, cached after first download)...`);
        const pipe = (await pipeline('automatic-speech-recognition', modelId, {
          device: 'webgpu',
          dtype: {
            encoder_model: 'fp32',
            decoder_model_merged: 'q4',
          },
          progress_callback: progressCb,
        })) as unknown as AsrCallable;
        return { pipe, backend: 'WebGPU' };
      } catch {
        // Fall through cleanly to WASM CPU backend
      }
    }

    onProgress?.(`Loading ${modelId.split('/').pop()} on local CPU/WASM (${sizeNote}, cached after first download)...`);
    // Keep encoder in fp32 so voice acoustics stay crisp!
    const pipe = (await pipeline('automatic-speech-recognition', modelId, {
      dtype: {
        encoder_model: 'fp32',
        decoder_model_merged: 'q8',
      },
      progress_callback: progressCb,
    })) as unknown as AsrCallable;
    return { pipe, backend: 'WASM' };
  })();

  asrPipelineCache.set(modelId, loader);
  try {
    return await loader;
  } catch (err) {
    asrPipelineCache.delete(modelId);
    throw err;
  }
}

export async function runLocalAudioVideoTranscribe(
  fileOrBlob: Blob,
  lang: 'en' | 'es' = 'en',
  onProgress?: (msg: string) => void,
  quality: TranscribeQuality = 'small',
): Promise<LocalTranscriptOutput> {
  const { samples, durationSec } = await decodeAndEnhance16kMono(fileOrBlob, onProgress);
  const spec = resolveModelSpec(quality, lang);

  let loaded: { pipe: AsrCallable; backend: string };
  try {
    loaded = await loadAsrPipeline(spec.modelId, spec.sizeNote, onProgress);
  } catch (err) {
    throw new Error(
      `Could not load ${spec.label} (${err instanceof Error ? err.message : String(err)}). Check internet connection for the one-time model download, or try Balanced (Base).`,
    );
  }

  // Slice into natural pause-aligned chunks (max 28 seconds each) for crisp accuracy & real-time progress
  const maxChunkSamples = 28 * SAMPLE_RATE;
  const segments: Array<{ start: number; end: number }> = [];
  let cursor = 0;
  while (cursor < samples.length) {
    const rawEnd = Math.min(samples.length, cursor + maxChunkSamples);
    const cut = findNaturalCutIndex(samples, cursor, rawEnd);
    segments.push({ start: cursor, end: cut });
    cursor = cut;
  }

  const lines: string[] = [];
  const allTimestamps: Array<{ time: string; note: string }> = [];
  let lastLineLower = '';

  const baseOpts: Record<string, unknown> = {
    return_timestamps: true,
    no_repeat_ngram_size: 3,
    repetition_penalty: 1.1,
  };
  if (lang === 'es') {
    baseOpts.language = 'spanish';
    baseOpts.task = 'transcribe';
  }

  for (let i = 0; i < segments.length; i++) {
    const seg = segments[i];
    const startSec = seg.start / SAMPLE_RATE;
    const endSec = seg.end / SAMPLE_RATE;
    onProgress?.(
      `Transcribing ${formatSeconds(startSec)}–${formatSeconds(endSec)} of ${formatSeconds(durationSec)} (part ${i + 1}/${segments.length} · ${spec.label} · ${loaded.backend})...`,
    );

    const slice = samples.subarray(seg.start, seg.end);
    // Skip dead silence chunks so Whisper never hallucinates filler phrases
    if (rmsEnergy(slice) < 0.004) continue;

    const out = await loaded.pipe(slice, baseOpts);
    const chunks = Array.isArray(out?.chunks) ? out.chunks : [];

    if (chunks.length > 0) {
      for (const ch of chunks) {
        const cleaned = cleanWhisperText(ch.text || '');
        if (!cleaned) continue;
        if (cleaned.toLowerCase() === lastLineLower) continue;
        lastLineLower = cleaned.toLowerCase();
        const relStart = Array.isArray(ch.timestamp) && typeof ch.timestamp[0] === 'number' ? ch.timestamp[0] : 0;
        const absSec = startSec + Math.max(0, relStart);
        const stamp = formatSeconds(absSec);
        lines.push(`[${stamp}] ${cleaned}`);
        allTimestamps.push({ time: stamp, note: cleaned.slice(0, 140) });
      }
    } else if (out?.text) {
      const cleaned = cleanWhisperText(out.text);
      if (cleaned && cleaned.toLowerCase() !== lastLineLower) {
        lastLineLower = cleaned.toLowerCase();
        const stamp = formatSeconds(startSec);
        lines.push(`[${stamp}] ${cleaned}`);
        allTimestamps.push({ time: stamp, note: cleaned.slice(0, 140) });
      }
    }
  }

  const finalText = lines.join('\n').trim();
  if (!finalText) {
    throw new Error('No clear speech was detected in this recording. You can still attach or type a manual transcript.');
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
    modelLabel: `${spec.label} (${spec.modelId} · ${loaded.backend} + voice boost)`,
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
