import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { BackWingData, CaseData } from "../api";
import { useUi } from "../store";
import { BackWingClocks } from "./BackWingClocks";

const base: CaseData = {
  id: "c1", role: "defendant", court_tier: "jp", county: "Bexar", posture: "served", cause_number: "26-JC2-01877",
  current_station: "S11", unlocked: ["S01", "S11"], review_stations: [], edu_heard: ["S01"],
};

const bw: BackWingData = {
  court_tier: "jp",
  today: "2026-12-11",
  dates: { answer_filed_on: null, discovery_received_on: "2026-12-02", msj_hearing_on: "2027-02-15", trial_on: "2027-03-15", judgment_on: "2026-12-01" },
  clocks: {
    S11: [{ kind: "discovery_response", label: "Discovery / Admissions response due", trigger_date: "2026-12-02", due_date: "2027-01-04", due_display: "Mon, Jan 4, 2027", days_left: 24, status: "open", rule_cite: "TRCP 196.2, 197.2, 198.2; TRCP 4", basis: "30 days", roll_note: "" }],
    S12: [{ kind: "msj_response", label: "Summary Judgment response due", trigger_date: "2027-02-15", due_date: "2027-02-08", due_display: "Mon, Feb 8, 2027", days_left: 59, status: "open", rule_cite: "TRCP 166a(c)", basis: "7 days prior", roll_note: "" }],
    S13: [{ kind: "jury_demand", label: "Jury Demand & fee deadline (14 days before trial)", trigger_date: "2027-03-15", due_date: "2027-03-01", due_display: "Mon, Mar 1, 2027", days_left: 80, status: "open", rule_cite: "TRCP 504.1 (Justice Court)", basis: "14 days before trial", roll_note: "" }],
    S15: [{ kind: "appeal", label: "Door B · Appeal to County Court (Trial De Novo)", trigger_date: "2026-12-01", due_date: "2026-12-22", due_display: "Tue, Dec 22, 2026", days_left: 11, status: "open", rule_cite: "TRCP 506.1 (JP — 21 days)", basis: "21 days", roll_note: "" }],
  },
  trial_order: [
    { n: 1, title: "Voir Dire & Jury Swearing", cite: "TRCP 221–236", detail: "Pick an impartial jury." },
    { n: 4, title: "Defendant's Motion for Directed Verdict", cite: "TRCP 268", detail: "Ask the judge to rule if no evidence." },
  ],
  state: { discovery_mode: "jp_leave", mediation_status: "settled", msj_status: "none", trial_mode: "jury", rehearsed_steps: [1], post_door: "appeal" },
  discovery_items: [],
  exhibits: [{ id: "e1", code: "EX-01", label: "Bank Statement", affidavit: true }],
  facts: [],
  witnesses: [],
};

beforeEach(() => {
  vi.stubGlobal("fetch", vi.fn(async () => ({ ok: true, status: 200, json: async () => bw }) as Response));
  useUi.setState({ caseData: base, viewing: "S11", appealBadge: "" });
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("M5 Back Wings (Stations 11-15)", () => {
  it("S11 shows JP TRCP 500.9 notice and 30-day discovery response clock", async () => {
    render(<BackWingClocks stationId="S11" />);
    await waitFor(() => expect(screen.getByText("Mon, Jan 4, 2027")).toBeTruthy());
    expect(screen.getAllByText(/TRCP 500\.9/).length).toBeGreaterThan(0);
  });

  it("S14 renders clickable Order of Proof steps", async () => {
    render(<BackWingClocks stationId="S14" />);
    await waitFor(() => expect(screen.getByText(/Directed Verdict/)).toBeTruthy());
    fireEvent.click(screen.getByText(/Directed Verdict/));
    expect(screen.getByText(/Ask the judge to rule/)).toBeTruthy();
  });

  it("S15 renders appeal door clock, blank fillable PDF download, and updates 3D appeal badge", async () => {
    render(<BackWingClocks stationId="S15" />);
    await waitFor(() => expect(screen.getByText("Tue, Dec 22, 2026")).toBeTruthy());
    expect(screen.getByText(/JP Appeal Bond|Appeal Form/)).toBeTruthy();
    expect(useUi.getState().appealBadge).toBe("Appeal due Tue, Dec 22, 2026");
  });

  it("S13 renders Jury Demand PDF and Interactive Case Binder downloads", async () => {
    render(<BackWingClocks stationId="S13" />);
    await waitFor(() => expect(screen.getByText(/Download Blank Fillable Jury Demand/)).toBeTruthy());
    expect(screen.getByText(/Compile Interactive Case Binder/)).toBeTruthy();
  });
});
