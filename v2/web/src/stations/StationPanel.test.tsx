import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { CaseData } from "../api";
import { useUi } from "../store";
import { StationPanel } from "./StationPanel";

const base: CaseData = {
  id: "c1", role: "", court_tier: "", county: "", posture: "", cause_number: "",
  current_station: "S01", unlocked: ["S01"], review_stations: [], edu_heard: [],
};

function mockFetch(routes: Record<string, unknown>) {
  return vi.fn(async (url: string) => {
    const key = Object.keys(routes).find((k) => url.includes(k));
    const body = key ? routes[key] : url.includes("/edu/") ? { ...base, edu_heard: ["S01"] } : base;
    return { ok: true, status: 200, json: async () => body } as Response;
  });
}

const noop = () => {};

beforeEach(() => {
  useUi.setState({ caseData: base, viewing: "S01" });
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("StationPanel", () => {
  it("shows the four-part lesson and rule cites for every station", () => {
    vi.stubGlobal("fetch", mockFetch({ "/gate/": { station_id: "S01", passed: false, missing: [] } }));
    render(<StationPanel onSynced={noop} canMove={() => true} onGate={noop} />);
    expect(screen.getByText(/Role, Court Tier & Posture/)).toBeTruthy();
    expect(screen.getByText("What:")).toBeTruthy();
    expect(screen.getByText("Why:")).toBeTruthy();
    expect(screen.getByText("If missed:")).toBeTruthy();
    expect(screen.getByText("Your options:")).toBeTruthy();
    expect(screen.getByText("TRCP 500.3")).toBeTruthy();
  });

  it("lists what is missing and keeps Continue disabled until the gate passes", async () => {
    vi.stubGlobal(
      "fetch",
      mockFetch({ "/gate/": { station_id: "S01", passed: false, missing: ["Choose your bench (Plaintiff or Defendant)"] } }),
    );
    render(<StationPanel onSynced={noop} canMove={() => true} onGate={noop} />);
    await waitFor(() => expect(screen.getByText(/Choose your bench/)).toBeTruthy());
    const btn = screen.getByRole("button", { name: /Continue/ }) as HTMLButtonElement;
    expect(btn.disabled).toBe(true);
  });

  it("role selection is three taps (no typing)", async () => {
    const fetchMock = mockFetch({
      "/stations/S01": { ...base, role: "defendant" },
      "/gate/": { station_id: "S01", passed: false, missing: [] },
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<StationPanel onSynced={noop} canMove={() => true} onGate={noop} />);
    fireEvent.click(screen.getByRole("button", { name: /Defendant door/ }));
    await waitFor(() => expect(useUi.getState().caseData?.role).toBe("defendant"));
    expect(document.querySelectorAll("input[type=text], textarea").length).toBe(0);
  });

  it("locked stations still teach but offer no Continue", () => {
    vi.stubGlobal("fetch", mockFetch({}));
    useUi.setState({ viewing: "S14" });
    render(<StationPanel onSynced={noop} canMove={() => true} onGate={noop} />);
    expect(screen.getByText(/Locked — lesson available/)).toBeTruthy();
    expect(screen.getByText(/Trial \(Order of Proof/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Continue/ })).toBeNull();
  });

  it("shows door-specific Example Q&A inside the Texas Guide for each station", () => {
    vi.stubGlobal("fetch", mockFetch({ "/gate/": { station_id: "S01", passed: false, missing: [] } }));
    render(<StationPanel onSynced={noop} canMove={() => true} onGate={noop} />);
    fireEvent.click(screen.getByText(/Example Q&A & Ask/));
    fireEvent.click(screen.getByText(/Which entry door is mine/));
    expect(screen.getByText(/choose the Plaintiff door/i)).toBeTruthy();
  });
});
