/** Unified First-Encounter Spoken Narrator for All Rules & Education Surfaces.
 * Automatically reads any Rule, Texas Subject Edu Card, Clerk Desk Edu Folder,
 * Law Library Option Research Card, or Room Education Rail the FIRST time a user encounters it.
 * Subsequent visits remain quiet unless the user clicks "🔊 Replay Voice".
 */
import type { LanguageCode } from '../api/client';

const SEEN_PREFIX = 'cf_spoken_edu_seen_v1:';
const MUTED_KEY = 'cf_spoken_edu_muted_v1';

function getStore(): Storage | null {
  try {
    return typeof window !== 'undefined' && window.localStorage ? window.localStorage : null;
  } catch {
    return null;
  }
}

export function isEduVoiceMuted(): boolean {
  return getStore()?.getItem(MUTED_KEY) === '1';
}

export function setEduVoiceMuted(muted: boolean): void {
  const store = getStore();
  if (store) {
    try {
      store.setItem(MUTED_KEY, muted ? '1' : '0');
    } catch {
      // ignore
    }
  }
  if (muted) stopEduVoice();
}

function loadSeenKeys(caseId: string): Set<string> {
  const store = getStore();
  if (!store || !caseId) return new Set();
  try {
    const raw = store.getItem(`${SEEN_PREFIX}${caseId}`);
    if (!raw) return new Set();
    const arr = JSON.parse(raw);
    return new Set(Array.isArray(arr) ? arr.map((x) => String(x)) : []);
  } catch {
    return new Set();
  }
}

function saveSeenKeys(caseId: string, keys: Set<string>): void {
  const store = getStore();
  if (!store || !caseId) return;
  try {
    store.setItem(`${SEEN_PREFIX}${caseId}`, JSON.stringify(Array.from(keys)));
  } catch {
    // ignore
  }
}

export function resetSpokenEduForCase(caseId: string): void {
  const store = getStore();
  if (!store || !caseId) return;
  try {
    store.removeItem(`${SEEN_PREFIX}${caseId}`);
  } catch {
    // ignore
  }
}

export function hasEncounteredEduKey(caseId: string, key: string): boolean {
  return loadSeenKeys(caseId).has(key);
}

/** Clean HTML/abbreviations into calm, natural spoken English or Spanish. */
export function prepareSpeechText(raw: string, lang: LanguageCode = 'en'): string {
  const stripped = String(raw || '')
    .replace(/<[^>]+>/g, ' ')
    .replace(/&amp;/g, 'and')
    .replace(/&sect;/g, 'Section ')
    .replace(/&nbsp;/g, ' ')
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/[⚖️📚🪟🖥️📒📗📋🎙️🔊🔇⏹📖🔍📄✎✓✕•·—–→←🛡🎬✅⬜☑️📝🔴🔷🟣🔵]/g, ' ')
    .replace(/\bTRCP\b/g, lang === 'es' ? 'Regla de Procedimiento Civil de Texas' : 'Texas Rule of Civil Procedure')
    .replace(/\bTRE\b/g, lang === 'es' ? 'Regla de Evidencia de Texas' : 'Texas Rule of Evidence')
    .replace(/\bTRAP\b/g, lang === 'es' ? 'Regla de Procedimiento de Apelación de Texas' : 'Texas Rule of Appellate Procedure')
    .replace(/\bCPRC\b/g, lang === 'es' ? 'Código de Práctica Civil y Remedios de Texas' : 'Texas Civil Practice and Remedies Code')
    .replace(/\bDTPA\b/g, 'D T P A')
    .replace(/\bUPL\b/g, 'unauthorized practice of law')
    .replace(/\s+/g, ' ')
    .trim();
  // Keep spoken readouts crisp and digestible (max ~900 chars)
  return stripped.length > 900 ? `${stripped.slice(0, 895).replace(/\s+\S*$/, '')}.` : stripped;
}

export function stopEduVoice(): void {
  try {
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      window.speechSynthesis.cancel();
    }
  } catch {
    // ignore speech cancel errors
  }
}

export function speakEduTextNow(rawText: string, lang: LanguageCode = 'en'): void {
  const clean = prepareSpeechText(rawText, lang);
  if (!clean) return;
  try {
    if (typeof window === 'undefined' || !('speechSynthesis' in window)) return;
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(clean);
    utter.lang = lang === 'es' ? 'es-US' : 'en-US';
    utter.rate = 0.98;
    utter.pitch = 1.0;
    window.speechSynthesis.speak(utter);
  } catch {
    // non-fatal if browser speech engine unavailable
  }
}

/** Speak automatically ONLY the first time this (caseId, key) is encountered. Returns true if spoken. */
export function speakOnceOnFirstEncounter(
  caseId: string,
  key: string,
  rawText: string,
  lang: LanguageCode = 'en',
): boolean {
  if (!caseId || !key || isEduVoiceMuted()) return false;
  const seen = loadSeenKeys(caseId);
  if (seen.has(key)) return false;
  seen.add(key);
  saveSeenKeys(caseId, seen);
  speakEduTextNow(rawText, lang);
  return true;
}
