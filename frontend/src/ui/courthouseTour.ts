/** One-Way 4-Stop Voice-Narrated 3D Courthouse Orientation Tour.
 * Triggered once when a pro se user takes their seat (Plaintiff or Defendant) in the 3D Courtroom.
 * Walks sequentially: Courtroom -> User Recess Office -> Law Library -> Clerk's Office,
 * then unlocks unrestricted free-roam across all 4 rooms.
 */
import type { CaseDetail } from '../api/client';

export type TourStopRoom = 'courtroom' | 'recess_office' | 'law_library' | 'clerk_office';

export interface CourthouseTourStop {
  index: number;
  room: TourStopRoom;
  badge: string;
  title: string;
  narration: string;
  nextLabel: string;
}

const TOUR_DONE_PREFIX = 'cf_courthouse_tour_done_v1:';

function getStorage(): Storage | null {
  try {
    return typeof window !== 'undefined' && window.localStorage ? window.localStorage : null;
  } catch {
    return null;
  }
}

export function isCourthouseTourCompleted(caseId: string, caseData?: CaseDetail | null): boolean {
  if (!caseId) return true;
  // Don't force an unprompted tour over an already populated case with sealed exhibits
  if (caseData && (caseData.evidence_items?.length ?? 0) > 0) {
    const store = getStorage();
    if (store && store.getItem(`${TOUR_DONE_PREFIX}${caseId}`) === 'pending') return false;
    return true;
  }
  const store = getStorage();
  if (!store) return false;
  return store.getItem(`${TOUR_DONE_PREFIX}${caseId}`) === 'done';
}

export function markCourthouseTourCompleted(caseId: string): void {
  const store = getStorage();
  if (!store || !caseId) return;
  try {
    store.setItem(`${TOUR_DONE_PREFIX}${caseId}`, 'done');
  } catch {
    // ignore storage quota errors
  }
}

export function resetCourthouseTourForCase(caseId: string): void {
  const store = getStorage();
  if (!store || !caseId) return;
  try {
    store.removeItem(`${TOUR_DONE_PREFIX}${caseId}`);
  } catch {
    // ignore storage errors
  }
}

export function buildCourthouseTourStops(role: 'plaintiff' | 'defendant'): CourthouseTourStop[] {
  const isDef = role === 'defendant';
  return [
    {
      index: 0,
      room: 'courtroom',
      badge: 'STOP 1 OF 4 · COURTROOM SEAT',
      title: isDef ? 'Defendant Table Selected — Your One-Way Orientation' : 'Plaintiff Table Selected — Your One-Way Orientation',
      narration: isDef
        ? "You've taken the Defendant's table, which means you are responding to a claim filed against you in Texas. Because I cannot give legal advice or choose strategy for you, let's take a quick one-way walk through the three rooms you will use—starting with your Private Office. After this tour, you can move freely between every room."
        : "You've taken the Plaintiff's table, which means you are bringing a claim and asking a Texas court for relief. Because I cannot give legal advice or choose strategy for you, let's take a quick one-way walk through the three rooms you will use—starting with your Private Office. After this tour, you can move freely between every room.",
      nextLabel: 'Next: User Recess Office →',
    },
    {
      index: 1,
      room: 'recess_office',
      badge: 'STOP 2 OF 4 · USER RECESS OFFICE',
      title: 'Your Private Workspace, Desk PC & Wall Safe',
      narration:
        "This is your Private Office. Your Desk PC starts with a one-time intake interview—nothing from that interview goes into the Safe; it populates your verification and filing prep list on the Wall Calendar. After that, the PC becomes your drag-and-drop hub: hard evidence, pre-filed motions, and opposing-party served papers go straight into your Wall Safe for automatic sealing and a Binder cross-reference number, while any motion you build must be verified complete and eFile-ready before Vault admittance.",
      nextLabel: 'Next: Law Library →',
    },
    {
      index: 2,
      room: 'law_library',
      badge: 'STOP 3 OF 4 · LAW LIBRARY',
      title: isDef ? 'Law Library — Texas Defense Rules, Rights & Forms' : 'Law Library — Texas Filing Rules, Rights & Forms',
      narration: isDef
        ? "Welcome to the Law Library, oriented for the Defendant's side. Use the Projection Screen for plain-language Texas guides on Answer deadlines, TRCP 92 responses, fee waivers, and your rights. Use the bookshelves to research Texas rules and compare verified form templates before deciding what fits your case."
        : "Welcome to the Law Library, oriented for the Plaintiff's side. Use the Projection Screen for plain-language Texas guides on starting a claim, serving the other side, fee waivers, and your rights. Use the bookshelves to research Texas rules and compare verified form templates before deciding what fits your case.",
      nextLabel: "Next: Clerk's Office →",
    },
    {
      index: 3,
      room: 'clerk_office',
      badge: "STOP 4 OF 4 · CLERK'S OFFICE",
      title: "Clerk's Office — Filing Without Rejection",
      narration:
        "Finally, the Clerk's Office. Click any stepped folder on the counter for plain-language visual guides on hiding sensitive private data under TRCP 21c, sending copies under TRCP 21a, fee help under TRCP 145, and saving your official eFileTexas receipt. Your walkthrough is complete—all four rooms are now open anytime. Let's head to your Desk PC for your one-time intake interview.",
      nextLabel: 'Finish Tour · Open Desk PC Intake →',
    },
  ];
}

export interface CourthouseTourCallbacks {
  onEnterStopRoom: (room: TourStopRoom) => Promise<void> | void;
  onFinishTour: (openPcIntake: boolean) => void;
}

export class CourthouseTourController {
  private stops: CourthouseTourStop[] = [];
  private currentIdx = -1;
  private activeCaseId = '';
  private muted = false;
  private active = false;
  private readonly callbacks: CourthouseTourCallbacks;

  constructor(callbacks: CourthouseTourCallbacks) {
    this.callbacks = callbacks;
  }

  public isActive(): boolean {
    return this.active;
  }

  public start(caseId: string, role: 'plaintiff' | 'defendant'): void {
    this.stopSpeech();
    this.activeCaseId = caseId;
    this.stops = buildCourthouseTourStops(role);
    this.currentIdx = 0;
    this.active = true;
    void this.showStop(0);
  }

  public next(): void {
    if (!this.active) return;
    if (this.currentIdx + 1 < this.stops.length) {
      void this.showStop(this.currentIdx + 1);
    } else {
      this.finish(true);
    }
  }

  public replayCurrent(): void {
    if (!this.active || this.currentIdx < 0) return;
    const stop = this.stops[this.currentIdx];
    if (stop) this.speak(stop.narration);
  }

  public toggleMute(): boolean {
    this.muted = !this.muted;
    if (this.muted) {
      this.stopSpeech();
    } else if (this.active && this.currentIdx >= 0) {
      this.speak(this.stops[this.currentIdx].narration);
    }
    this.renderBar();
    return this.muted;
  }

  public skip(): void {
    this.finish(false);
  }

  private finish(openPcIntake: boolean): void {
    this.stopSpeech();
    this.active = false;
    this.currentIdx = -1;
    if (this.activeCaseId) {
      markCourthouseTourCompleted(this.activeCaseId);
    }
    const bar = document.getElementById('tour-caption-bar');
    bar?.classList.add('hidden');
    this.callbacks.onFinishTour(openPcIntake);
  }

  private async showStop(idx: number): Promise<void> {
    this.currentIdx = idx;
    const stop = this.stops[idx];
    if (!stop) return;
    this.stopSpeech();
    await this.callbacks.onEnterStopRoom(stop.room);
    this.renderBar();
    if (!this.muted) {
      this.speak(stop.narration);
    }
  }

  private renderBar(): void {
    const bar = document.getElementById('tour-caption-bar');
    const badge = document.getElementById('tour-stop-badge');
    const title = document.getElementById('tour-stop-title');
    const text = document.getElementById('tour-stop-text');
    const nextBtn = document.getElementById('tour-btn-next');
    const muteBtn = document.getElementById('tour-btn-mute');
    if (!bar) return;

    const stop = this.stops[this.currentIdx];
    if (!this.active || !stop) {
      bar.classList.add('hidden');
      return;
    }

    bar.classList.remove('hidden');
    if (badge) badge.textContent = stop.badge;
    if (title) title.textContent = stop.title;
    if (text) text.textContent = stop.narration;
    if (nextBtn) nextBtn.textContent = stop.nextLabel;
    if (muteBtn) muteBtn.textContent = this.muted ? '🔇 Unmute' : '🔊 Mute';
  }

  private speak(text: string): void {
    try {
      if (typeof window === 'undefined' || !('speechSynthesis' in window)) return;
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(text);
      utter.lang = 'en-US';
      utter.rate = 0.98;
      utter.pitch = 1.0;
      window.speechSynthesis.speak(utter);
    } catch {
      // Speech synthesis unavailable; captions remain fully visible
    }
  }

  private stopSpeech(): void {
    try {
      if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
        window.speechSynthesis.cancel();
      }
    } catch {
      // ignore
    }
  }
}
