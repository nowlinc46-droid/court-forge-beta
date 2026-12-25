import { describe, expect, it } from "vitest";
import type { FactCard } from "../api";
import {
  deriveTenantPilotSafetyState,
  getEventDateStatus,
  findConflictingHearingDates,
  getConfirmedEventDate,
  getTenantFactStatus,
} from "./tenantEvictionIntake";

const fact = (overrides: Partial<FactCard> = {}): FactCard => ({
  id: "f1",
  kind: "event",
  text: "A court hearing is scheduled",
  quote: "",
  occurred_on: null,
  amount: null,
  money_role: "",
  confirmed: false,
  source: "doc",
  ...overrides,
});

describe("tenant eviction intake safety states", () => {
  it("keeps an unsure posture unknown instead of assuming a procedural stage", () => {
    expect(
      deriveTenantPilotSafetyState({
        postures: ["unsure"],
        lockout: "no",
        imminentDateUnclear: false,
        conflictingHearingDates: false,
      }),
    ).toMatchObject({ urgent: false, clockActions: [], registryActions: [] });
    expect(getEventDateStatus(fact({ occurred_on: null }))).toBe("unknown_or_illegible");
  });

  it("flags inconsistent hearing dates without choosing one", () => {
    const conflict = findConflictingHearingDates([
      fact({ id: "f1", occurred_on: "2026-12-29" }),
      fact({ id: "f2", occurred_on: "2027-01-03" }),
    ]);

    expect(conflict).toEqual({
      dates: ["2026-12-29", "2027-01-03"],
      factIds: ["f1", "f2"],
    });
  });

  it("keeps a document date pending until the user confirms the event fact", () => {
    const extracted = fact({ occurred_on: "2026-12-29", source: "doc", confirmed: false });
    expect(getTenantFactStatus(extracted)).toBe("extracted_needs_review");
    expect(getEventDateStatus(extracted)).toBe("pending_confirmation");
    expect(getConfirmedEventDate(extracted)).toBeNull();
    expect(getEventDateStatus({ ...extracted, confirmed: true })).toBe("confirmed_by_user");
    expect(getConfirmedEventDate({ ...extracted, confirmed: true })).toBe("2026-12-29");
  });

  it("does not start registry logic from a judgment without confirmed appeal information", () => {
    const state = deriveTenantPilotSafetyState({
      postures: ["judgment"],
      lockout: "no",
      imminentDateUnclear: true,
      conflictingHearingDates: false,
    });

    expect(state.urgent).toBe(true);
    expect(state.registryActions).toEqual([]);
    expect(state.clockActions).toEqual([]);
  });

  it("escalates hearing, judgment, writ, and possible lockout for prompt verification", () => {
    for (const posture of ["hearing", "judgment", "writ_lockout"] as const) {
      expect(
        deriveTenantPilotSafetyState({
          postures: [posture],
          lockout: "no",
          imminentDateUnclear: false,
          conflictingHearingDates: false,
        }).urgent,
      ).toBe(true);
    }

    expect(
      deriveTenantPilotSafetyState({
        postures: ["notice"],
        lockout: "unsure",
        imminentDateUnclear: false,
        conflictingHearingDates: false,
      }).urgent,
    ).toBe(true);
  });
});
