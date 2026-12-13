import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { CaseData, S05Data, S06Data, S07Data } from "../api";
import { useUi } from "../store";
import { S05Rules } from "./S05/S05Rules";
import { S06Pleading } from "./S06/S06Pleading";
import { S07Fees } from "./S07/S07Fees";

const base: CaseData = {
  id: "c1", role: "defendant", court_tier: "jp", county: "Bexar", posture: "served", cause_number: "",
  current_station: "S05", unlocked: ["S01", "S02", "S03", "S04", "S05", "S06", "S07"], review_stations: [],
  edu_heard: ["S01", "S02", "S03", "S04", "S05", "S06", "S07"],
};

const s05: S05Data = {
  books: [
    { id: "trcp_21c", cite: "TRCP 21c", title: "Hiding Private Numbers", summary: "Remove SSNs and account numbers.", reviewed: false },
    { id: "trcp_92_94", cite: "TRCP 92, 93 & 94", title: "General & Affirmative Defenses", summary: "List defenses in your Answer.", reviewed: false },
  ],
  reviewed_count: 0,
  required_count: 2,
};

const s06Draft: S06Data = {
  notice: "",
  doc_type: "answer",
  doc_title: "Defendant's Original Answer",
  status: "draft",
  docx_url: "/api/v2/cases/c1/stations/S06/docx",
  catalog: [
    { code: "general_denial", kind: "defense", label: "General Denial", rule_cite: "TRCP 92", selected: true },
    { code: "limitations", kind: "defense", label: "Statute of Limitations", rule_cite: "TRCP 94", selected: false },
  ],
  facts: [{ id: "f1", kind: "event", text: "Served on Dec 2, 2026", occurred_on: "2026-12-02", amount: null }],
  exhibits: [],
  contact: { name: "Denise Okafor", address: "1204 Elm St", phone: "(210) 555-1234", email: "denise@example.com" },
  checks: [
    { id: "parties", label: "Plaintiff & Defendant names confirmed", ok: true },
    { id: "trcp57", label: "TRCP 57 Signature & Contact Info", ok: true },
  ],
  gate_b_ready: true,
  drawers: [{ id: "early_threshold", cabinet: 1, drawer: 1, label: "Stage 1 · Early", templates: [{ id: "tx_transfer_venue", title: "Motion to Transfer Venue", rule_citation: "TRCP 86", party_tag: "Defendant", pdf_url: "/api/v2/motion-templates/tx_transfer_venue/pdf" }] }],
};

const s07: S07Data = {
  fee_path: "fee_waiver",
  estimated_fee: "$0 in most Texas courts for an Original Answer",
  waiver: { public_benefits: true, legal_aid: false, unable_to_afford: false, household_size: "2" },
  waiver_eligible: true,
  docx_url: "/api/v2/cases/c1/stations/S07/docx",
};

const calls: { url: string; method: string }[] = [];
function stub(routes: [RegExp, unknown][]) {
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    calls.push({ url, method: init?.method ?? "GET" });
    const hit = routes.find(([re]) => re.test(url));
    return { ok: true, status: 200, json: async () => (hit ? hit[1] : {}) } as Response;
  }));
}

beforeEach(() => {
  calls.length = 0;
  useUi.setState({ caseData: base, viewing: "S05", gateTick: 0, draftBadge: "", feeBadge: "" });
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("M3 Law Library & Drafting Room", () => {
  it("S05 taps a glowing rule book and records review", async () => {
    stub([[/rules\/trcp_21c/, { ...s05, reviewed_count: 1, books: [{ ...s05.books[0], reviewed: true }, s05.books[1]] }], [/stations\/S05/, s05]]);
    render(<S05Rules locked={false} />);
    await waitFor(() => expect(screen.getByText("Hiding Private Numbers")).toBeTruthy());
    fireEvent.click(screen.getByText("Hiding Private Numbers"));
    await waitFor(() => expect(calls.some((c) => c.method === "POST" && c.url.includes("trcp_21c"))).toBe(true));
  });

  it("S06 promotes Defendant Answer from DRAFT to FINAL and opens download + motion drawers", async () => {
    stub([[/promote/, { ...s06Draft, status: "final" }], [/stations\/S06/, s06Draft]]);
    render(<S06Pleading locked={false} />);
    await waitFor(() => expect(screen.getByText(/General Denial/)).toBeTruthy());
    fireEvent.click(screen.getByText(/I attest & sign as/));
    fireEvent.click(screen.getByText(/Promote DRAFT → FINAL/));
    await waitFor(() => expect(screen.getByText(/Download Blank Fillable Defendant's Original Answer/)).toBeTruthy());
    expect(useUi.getState().draftBadge).toBe("FINAL · Answer");

    // Motion cabinet drawer opens blank PDF link
    fireEvent.click(screen.getByText(/Cabinet 1 · Stage 1/));
    expect(screen.getByText(/Motion to Transfer Venue/)).toBeTruthy();
  });

  it("S07 shows TRCP 145 Statement of Inability download and updates 3D fee badge", async () => {
    stub([[/stations\/S07/, s07]]);
    render(<S07Fees locked={false} />);
    await waitFor(() => expect(screen.getByText(/Download Statement of Inability/)).toBeTruthy());
    expect(useUi.getState().feeBadge).toBe("TRCP 145 Waiver");
  });
});
