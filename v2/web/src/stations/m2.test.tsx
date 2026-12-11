import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { CaseData, S04Data } from "../api";
import { useUi } from "../store";
import { S04Vault } from "./S04/S04Vault";

const base: CaseData = {
  id: "c1", role: "defendant", court_tier: "jp", county: "Bexar", posture: "served", cause_number: "",
  current_station: "S04", unlocked: ["S01", "S02", "S03", "S04"], review_stations: [], edu_heard: ["S01", "S02", "S03", "S04"],
};

const s04Data: S04Data = {
  notice: "Locker #1 matched 1-to-1 to your mentioned evidence: “Served citation”.",
  vault_deferred: false,
  exhibits: [
    {
      id: "ex1", locker_no: 1, exhibit_code: "EX-01", label: "Damage photo", filename: "damage_photo.png",
      mime: "image/png", size_bytes: 2048, is_image: true, file_url: "/api/v2/cases/c1/exhibits/ex1/file",
      linked_fact_ids: [], matched_evidence_fact_id: "e1", affidavit: false, affidavit_type: "", origin: "upload",
    },
  ],
  facts: [
    { id: "f1", kind: "event", text: "Served with lawsuit citation", occurred_on: "2026-12-02", amount: null },
    { id: "f2", kind: "money", text: "Disputed balance", occurred_on: null, amount: 3412.6 },
  ],
  declared_evidence: [
    { id: "e1", text: "Served citation", sealed_by_exhibit_id: "ex1" },
    { id: "e2", text: "2019 bank statement", sealed_by_exhibit_id: null },
  ],
};

const calls: { url: string; method: string; body?: string }[] = [];
function stub(routes: [RegExp, unknown][]) {
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    calls.push({ url, method: init?.method ?? "GET", body: typeof init?.body === "string" ? init.body : undefined });
    const hit = routes.find(([re]) => re.test(url));
    return { ok: true, status: 200, json: async () => (hit ? hit[1] : {}) } as Response;
  }));
}

beforeEach(() => {
  calls.length = 0;
  useUi.setState({ caseData: base, viewing: "S04", gateTick: 0, vaultBadge: "" });
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("Station 4 (Evidence Vault)", () => {
  it("renders photo thumbnail, 1-to-1 checklist, and updates 3D vault badge", async () => {
    stub([[/stations\/S04/, s04Data]]);
    render(<S04Vault locked={false} />);
    await waitFor(() => expect(screen.getByText("EX-01")).toBeTruthy());
    const img = screen.getByAltText("Damage photo") as HTMLImageElement;
    expect(img.getAttribute("src")).toBe("/api/v2/cases/c1/exhibits/ex1/file");
    expect(screen.getByText("Locker #1")).toBeTruthy();
    expect(screen.getByText("Waiting")).toBeTruthy();
    expect(useUi.getState().vaultBadge).toBe("1 exhibit");
  });

  it("links a fact and stamps Business Records Affidavit with single taps", async () => {
    const linked: S04Data = {
      ...s04Data,
      exhibits: [{ ...s04Data.exhibits[0], linked_fact_ids: ["f1"], affidavit: true, affidavit_type: "business_records" }],
    };
    stub([[/exhibits\/ex1/, linked], [/stations\/S04/, s04Data]]);
    render(<S04Vault locked={false} />);
    await waitFor(() => expect(screen.getByText(/Served with lawsuit citation/)).toBeTruthy());

    fireEvent.click(screen.getByText(/Served with lawsuit citation/));
    await waitFor(() => expect(calls.some((c) => c.method === "PATCH" && c.body?.includes("f1"))).toBe(true));

    fireEvent.click(screen.getByText("Business Records"));
    await waitFor(() => expect(calls.some((c) => c.method === "PATCH" && c.body?.includes("business_records"))).toBe(true));
    expect(useUi.getState().vaultBadge).toBe("1 exhibit · 1 stamped");
    expect(useUi.getState().gateTick).toBeGreaterThan(0);
  });

  it("shows one-tap defer option when vault is empty", async () => {
    const empty: S04Data = { notice: "", vault_deferred: false, exhibits: [], facts: [], declared_evidence: [] };
    stub([[/stations\/S04\/defer/, { ...empty, vault_deferred: true }], [/stations\/S04/, empty]]);
    render(<S04Vault locked={false} />);
    await waitFor(() => expect(screen.getByText(/I don't have files handy yet/)).toBeTruthy());
    fireEvent.click(screen.getByText(/I don't have files handy yet/));
    await waitFor(() => expect(calls.some((c) => c.method === "PUT" && c.url.includes("/defer"))).toBe(true));
  });
});
