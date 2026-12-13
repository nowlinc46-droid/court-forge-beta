import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { CaseData, S02Data, S03Data } from "../api";
import { DateTap } from "../input/DateTap";
import { VoiceCapture } from "../input/VoiceCapture";
import { useUi } from "../store";
import { S02Story } from "./S02/S02Story";
import { S03Clock } from "./S03/S03Clock";

const base: CaseData = {
  id: "c1", role: "defendant", court_tier: "jp", county: "", posture: "served", cause_number: "",
  current_station: "S02", unlocked: ["S01", "S02"], review_stations: [], edu_heard: ["S01"],
};

const s02: S02Data = {
  run: { status: "ok", provider: "offline", added: 2, pii_masked: 1 },
  story_runs: 1, court_name: "", county: "", cause_number: "", served_on_suggested: "2026-12-02",
  parties: [
    { id: "p1", side: "defendant", name: "Denise Okafor", is_user: true, confirmed: false, address: "", phone: "", email: "", source: "voice" },
  ],
  facts: [
    { id: "f1", kind: "money", text: "They say I owe this", quote: "", occurred_on: null, amount: 3412.6, money_role: "demand", confirmed: false, source: "voice" },
  ],
};

const s03: S03Data = {
  served_on: "2026-12-02", served_on_suggested: "2026-12-02", incident_on: null, claim_family: "", dtpa_notice: "",
  dtpa_notice_on: null, claim_families: [], today: "2026-12-11",
  clocks: [{
    kind: "answer", label: "Answer due (Justice Court)", trigger_date: "2026-12-02", due_date: "2026-12-16",
    due_display: "Wed, Dec 16, 2026", days_left: 5, status: "soon", rule_cite: "TRCP 502.5(d); TRCP 4",
    basis: "14 days after the day you were served.", roll_note: "",
  }],
};

const calls: { url: string; method: string; body?: string }[] = [];
function stub(routes: [RegExp, unknown][]) {
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    calls.push({ url, method: init?.method ?? "GET", body: init?.body as string });
    const hit = routes.find(([re]) => re.test(url));
    return { ok: true, status: 200, json: async () => (hit ? hit[1] : {}) } as Response;
  }));
}

beforeEach(() => {
  calls.length = 0;
  useUi.setState({ caseData: base, viewing: "S02", gateTick: 0, clockBadge: "" });
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("M1 inputs", () => {
  it("DateTap picks by tapping and blocks future days", () => {
    const onPick = vi.fn();
    render(<DateTap label="When?" max="2026-12-11" value={null} suggested="2026-12-02" onPick={onPick} />);
    fireEvent.click(screen.getByLabelText("2026-12-05"));
    expect(onPick).toHaveBeenCalledWith("2026-12-05");
    expect((screen.getByLabelText("2026-12-20") as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getByText(/Heard in your story/));
    expect(onPick).toHaveBeenCalledWith("2026-12-02");
  });

  it("VoiceCapture falls back to optional typing only behind the pencil", async () => {
    const onText = vi.fn();
    render(<VoiceCapture label="Phone" onText={onText} />);
    expect(screen.getByText(/Voice isn't available/)).toBeTruthy();
    expect(document.querySelector("textarea")).toBeNull();
    fireEvent.click(screen.getByTitle(/Fix by typing/));
    const box = document.querySelector("textarea[data-optional-edit]") as HTMLTextAreaElement;
    expect(box).toBeTruthy();
    fireEvent.change(box, { target: { value: "210 555 1234" } });
    fireEvent.click(screen.getByText("✓ Use this"));
    await waitFor(() => expect(onText).toHaveBeenCalledWith("210 555 1234"));
  });
});

describe("Station 2", () => {
  it("shows cards with 2-decimal money and confirms with one tap", async () => {
    stub([[/facts\/f1/, { ...s02, facts: [{ ...s02.facts[0], confirmed: true }] }], [/stations\/S02/, s02]]);
    render(<S02Story locked={false} />);
    await waitFor(() => expect(screen.getAllByText(/\$3,412\.60/).length).toBeGreaterThan(0));
    expect(screen.getByText(/1 private numbers hidden/)).toBeTruthy();
    const yes = screen.getAllByLabelText("Confirm");
    fireEvent.click(yes[yes.length - 1]);
    await waitFor(() => expect(calls.some((c) => c.method === "PATCH" && c.url.includes("facts/f1"))).toBe(true));
    expect(useUi.getState().gateTick).toBeGreaterThan(0);
  });

  it("asks for the missing side's name by voice and contact info for TRCP 57", async () => {
    stub([[/stations\/S02/, s02]]);
    render(<S02Story locked={false} />);
    await waitFor(() => expect(screen.getByText(/Say the Plaintiff's full name/)).toBeTruthy());
    expect(screen.getByText(/TRCP 57/)).toBeTruthy();
    expect(screen.getByText("Mailing address")).toBeTruthy();
  });
});

describe("Station 3", () => {
  it("shows the computed answer clock and feeds the 3D badge", async () => {
    useUi.setState({ viewing: "S03", caseData: { ...base, current_station: "S03", unlocked: ["S01", "S02", "S03"] } });
    stub([[/stations\/S03/, s03]]);
    render(<S03Clock locked={false} />);
    await waitFor(() => expect(screen.getByText("Wed, Dec 16, 2026")).toBeTruthy());
    expect(screen.getByText("5 days left")).toBeTruthy();
    expect(screen.getByText("TRCP 502.5(d); TRCP 4")).toBeTruthy();
    expect(useUi.getState().clockBadge).toContain("Dec 16");
  });
});
