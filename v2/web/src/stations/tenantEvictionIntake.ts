import type { FactCard } from "../api";

type ReviewFact = Pick<FactCard, "id" | "kind" | "text" | "occurred_on" | "confirmed" | "source">;

export type TenantEvictionPosture =
  | "notice"
  | "court_papers"
  | "hearing"
  | "judgment"
  | "writ_lockout"
  | "unsure";

export type TenantFactStatus =
  | "reported"
  | "extracted_needs_review"
  | "confirmed_by_user"
  | "court_record_supported"
  | "unknown_or_conflicting";

export type TenantEventDateStatus = "unknown_or_illegible" | "pending_confirmation" | "confirmed_by_user";

export function getTenantFactStatus(fact: ReviewFact, conflicting = false): TenantFactStatus {
  if (conflicting || !fact.text.trim()) return "unknown_or_conflicting";
  if (fact.confirmed) return "confirmed_by_user";
  if (fact.source === "court_record") return "court_record_supported";
  if (fact.source === "doc" || fact.source === "voice") return "extracted_needs_review";
  return "reported";
}

export function getEventDateStatus(fact: ReviewFact): TenantEventDateStatus {
  if (!fact.occurred_on) return "unknown_or_illegible";
  return fact.confirmed ? "confirmed_by_user" : "pending_confirmation";
}

export function getConfirmedEventDate(fact: ReviewFact): string | null {
  return fact.kind === "event" && fact.confirmed ? fact.occurred_on : null;
}

export function findConflictingHearingDates(
  facts: ReviewFact[],
): { dates: string[]; factIds: string[] } | null {
  const hearingFacts = facts.filter(
    (fact) =>
      fact.kind === "event" &&
      fact.occurred_on &&
      /\b(hearing|trial|court date|appearance)\b/i.test(fact.text),
  );
  const dates = [...new Set(hearingFacts.map((fact) => fact.occurred_on!))].sort();
  return dates.length > 1 ? { dates, factIds: hearingFacts.map((fact) => fact.id) } : null;
}

export function deriveTenantPilotSafetyState(input: {
  postures: TenantEvictionPosture[];
  lockout: "yes" | "no" | "unsure";
  imminentDateUnclear: boolean;
  conflictingHearingDates: boolean;
}) {
  const urgencyReasons: string[] = [];
  if (input.postures.some((posture) => ["hearing", "judgment", "writ_lockout"].includes(posture))) {
    urgencyReasons.push("court_or_enforcement_stage");
  }
  if (input.lockout !== "no") urgencyReasons.push("possible_lockout");
  if (input.imminentDateUnclear || input.conflictingHearingDates) urgencyReasons.push("date_needs_verification");

  return {
    urgencyReasons,
    urgent: urgencyReasons.length > 0,
    clockActions: [] as string[],
    registryActions: [] as string[],
  };
}
