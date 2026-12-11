import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { CaseData, S08Data, S09Data, S10Data } from "../api";
import { useUi } from "../store";
import { S08EFile } from "./S08/S08EFile";
import { S09Service } from "./S09/S09Service";
import { S10Default } from "./S10/S10Default";

const base: CaseData = {
  id: "c1", role: "plaintiff", court_tier: "jp", county: "Bexar", posture: "pre_suit", cause_number: "",
  current_station: "S08", unlocked: ["S01", "S02", "S03", "S04", "S05", "S06", "S07", "S08", "S09", "S10"],
  review_stations: [], edu_heard: ["S01", "S02", "S03", "S04", "S05", "S06", "S07", "S08", "S09", "S10"],
};

const s08: S08Data = {
  notice: "", doc_title: "Plaintiff's Original Petition", filing_status: "final", has_final_draft: true,
  docx_url: "/api/v2/cases/c1/stations/S06/docx", has_waiver: false, waiver_docx_url: "",
  cause_number: "", receipt_uploaded: false, filed_outside_app: false,
  checklist: { downloaded: false, redacted: false, submitted: false },
};

const s09: S09Data = {
  notice: "", role: "plaintiff",
  methods: [{ id: "constable", label: "County Constable", hint: "TRCP 103" }],
  today: "2026-12-11",
  event: { method: "constable", served_on: "2026-12-02", return_uploaded: false },
  answer_clock: {
    kind: "answer", label: "Answer due (Justice Court)", trigger_date: "2026-12-02", due_date: "2026-12-16",
    due_display: "Wed, Dec 16, 2026", days_left: 5, status: "soon", rule_cite: "TRCP 502.5(d); TRCP 4",
    basis: "14 days after service", roll_note: "",
  },
};

const s10: S10Data = {
  role: "defendant", today: "2026-12-11",
  packet: {
    scra_checked: false, last_known_address: false, damages_type: "liquidated",
    accident_mistake: true, meritorious_defense: true, no_delay: true, judgment_on: "2026-12-01",
  },
  packet_ready: true,
  set_aside_clock: {
    kind: "set_aside", label: "Deadline to file Motion to Set Aside / New Trial", trigger_date: "2026-12-01",
    due_date: "2026-12-15", due_display: "Tue, Dec 15, 2026", days_left: 4, status: "soon",
    rule_cite: "TRCP 505.3 (14 days JP)", basis: "14 calendar days", roll_note: "",
  },
  docx_url: "/api/v2/cases/c1/stations/S10/docx",
};

function stub(routes: [RegExp, unknown][]) {
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    const hit = routes.find(([re]) => re.test(url));
    return { ok: true, status: 200, json: async () => (hit ? hit[1] : {}) } as Response;
  }));
}

beforeEach(() => {
  useUi.setState({ caseData: base, viewing: "S08", gateTick: 0, clerkBadge: "", serviceBadge: "" });
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("M4 Clerk's Hall (Stations 8, 9, 10)", () => {
  it("S08 confirms filed and updates 3D clerk badge", async () => {
    stub([[/confirm-filed/, { ...s08, filing_status: "filed", cause_number: "26-JC2-01877" }], [/stations\/S08/, s08]]);
    render(<S08EFile locked={false} />);
    await waitFor(() => expect(screen.getByText(/I filed it/)).toBeTruthy());
    fireEvent.click(screen.getByText(/I filed it/));
    await waitFor(() => expect(useUi.getState().clerkBadge).toBe("Cause 26-JC2-01877"));
  });

  it("S09 displays auto-computed answer deadline and updates 3D service badge", async () => {
    stub([[/stations\/S09/, s09]]);
    render(<S09Service locked={false} />);
    await waitFor(() => expect(screen.getByText("Wed, Dec 16, 2026")).toBeTruthy());
    expect(useUi.getState().serviceBadge).toContain("Dec 16");
  });

  it("S10 renders Defendant Craddock set-aside clock and DOCX download", async () => {
    stub([[/stations\/S10/, s10]]);
    render(<S10Default locked={false} />);
    await waitFor(() => expect(screen.getByText("Tue, Dec 15, 2026")).toBeTruthy());
    expect(screen.getByText(/Download Motion to Set Aside Default Judgment/)).toBeTruthy();
  });
});
