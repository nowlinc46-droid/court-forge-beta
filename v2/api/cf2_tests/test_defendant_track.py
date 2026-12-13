"""Defendant Track First-Class Parity Tests (Marcus Acceptance Gate):
- 1-tap role gate ('I was served' -> role='defendant', nameplate Defendant)
- Service date Dec 10 (JP) -> Answer Deadline Dec 24 on Calendar & Pipeline Stage 2 green
- 2-step PENDING Served Complaint parser (parse writes nothing -> commit writes accepted caption/cause/plaintiff + opposing Exhibit)
- Flipped Defendant Ledger (plaintiff_claim = context, paid/quote = context, counterclaim_damages only if asserted)
- Answer Pre-Flight + eFile Receipt -> greens Stage 4 & Stage 6, clears Default warning, unlocks Courtroom S11-S15
"""
from __future__ import annotations

import sys
from pathlib import Path

import fitz
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CF2_DATABASE_URL", f"sqlite:///{(tmp_path / 'cf2.db').as_posix()}")
    monkeypatch.setenv("CF2_VAULT_DIR", str(tmp_path / "vault"))
    monkeypatch.setenv("GEMINI_API_KEY", "")
    for mod in [m for m in list(sys.modules) if m == "cf2" or m.startswith("cf2.")]:
        del sys.modules[mod]
    from fastapi.testclient import TestClient
    from cf2.main import app

    with TestClient(app) as c:
        yield c


def _make_pdf(lines: list[str]) -> bytes:
    doc = fitz.open()
    p = doc.new_page(width=612, height=792)
    y = 72
    for ln in lines:
        p.insert_text((72, y), ln, fontsize=10, fontname="helv")
        y += 16
    blob = doc.tobytes()
    doc.close()
    return blob


def test_marcus_defendant_track_served_dec10_answer_due_dec24_and_flipped_ledger(client):
    """Marcus fresh: role=defendant, served Dec 10 (JP) -> Answer due Dec 24 on calendar, nameplate Defendant, flipped ledger."""
    # 1. Fresh case + 1-tap 'I was served (Defendant)'
    cid = client.post("/api/v2/cases").json()["id"]
    c_upd = client.put(
        f"/api/v2/cases/{cid}/stations/S01",
        json={"role": "defendant", "court_tier": "jp", "county": "Travis", "posture": "served", "unlock_prep": True},
    ).json()
    assert c_upd["role"] == "defendant"

    # 2. Drop Served Petition PDF -> 2-step PENDING parse (zero silent writes before commit!)
    served_pdf = _make_pdf([
        "CAUSE NO. 26-JP2-09114",
        "IN THE JUSTICE COURT PRECINCT 2 OF TRAVIS COUNTY, TEXAS",
        "Red Oak Properties LLC v. Marcus Vance",
        "Citation served on December 10, 2026.",
        "Plaintiff seeks $3,200.00 in alleged unpaid charges.",
    ])
    parsed = client.post(
        f"/api/v2/cases/{cid}/services/served-petition/parse",
        files={"file": ("served_petition.pdf", served_pdf, "application/pdf")},
    )
    assert parsed.status_code == 200, parsed.text
    p_data = parsed.json()
    assert p_data["status"] == "pending"
    by_field = {f["field"]: f["value"] for f in p_data["pending_fields"]}
    assert by_field["cause_number"] == "26-JP2-09114"
    assert by_field["served_on"] == "2026-12-10"
    assert "Red Oak Properties LLC" in by_field["plaintiff_name"]

    # BEFORE commit: case.cause_number and served_on must NOT have changed!
    assert client.get(f"/api/v2/cases/{cid}").json()["cause_number"] == ""

    # User taps Accept on all extracted fields -> commit
    accepted = [{"field": f["field"], "value": f["value"]} for f in p_data["pending_fields"]]
    committed = client.post(
        f"/api/v2/cases/{cid}/services/served-petition/commit",
        json={"order_id": p_data["order_id"], "accepted_fields": accepted},
    )
    assert committed.status_code == 200, committed.text

    # 3. Verify Marcus nameplate = Defendant & Answer Deadline = Thu, Dec 24, 2026 on Calendar + Pipeline Stage 2 green
    case_now = client.get(f"/api/v2/cases/{cid}").json()
    assert case_now["role"] == "defendant"
    assert case_now["cause_number"] == "26-JP2-09114"

    s03 = client.get(f"/api/v2/cases/{cid}/stations/S03").json()
    ans_clocks = [c for c in s03["clocks"] if c["kind"] == "answer"]
    assert len(ans_clocks) == 1, s03["clocks"]
    assert ans_clocks[0]["due_date"] == "2026-12-24"
    assert "Christmas Eve" in (ans_clocks[0].get("roll_note") or "")
    assert ans_clocks[0]["status"] != "satisfied"

    pipe = {s["id"]: s for s in client.get(f"/api/v2/cases/{cid}/pipeline").json()["stages"]}
    assert pipe["clocks"]["status"] == "done"

    # 4. Flipped Defendant Ledger: Plaintiff's claim ($3,200) + paid ($800) + quote ($1,500) -> $0.00 counterclaim damages
    r_story = client.post(
        f"/api/v2/cases/{cid}/stations/S02/story",
        json={
            "text": (
                "My name is Marcus Vance. Red Oak Properties LLC is suing me for $3,200.00. "
                "The original quote was $1,500.00 and I already paid $800.00."
            ),
            "mode": "typed",
        },
    )
    assert r_story.status_code == 200, r_story.text
    for f in r_story.json().get("facts", []):
        client.patch(f"/api/v2/cases/{cid}/facts/{f['id']}", json={"confirmed": True})

    money = client.get(f"/api/v2/cases/{cid}/truth").json()["money"]
    assert money["role"] == "defendant"
    assert money["claimed_total"] == 0.0, money
    assert money["plaintiff_claim_context"] == 3200.0, money
    assert money["quote_total_context"] == 1500.0, money
    assert money["paid_total_context"] == 800.0, money

    # 5. Defendant scans Answer PDF -> 6/6 stamp persists across GET /stations/S08 (survives refresh)
    ans_pdf = _make_pdf([
        "CAUSE NO. 26-JP2-09114",
        "IN THE JUSTICE COURT PRECINCT 2 OF TRAVIS COUNTY, TEXAS",
        "Red Oak Properties LLC v. Marcus Vance",
        "DEFENDANT'S ORIGINAL ANSWER — GENERAL DENIAL (TRCP 92)",
        "/s/ Marcus Vance · 214-555-0173 · marcus@example.com",
    ])
    scan_res = client.post(
        f"/api/v2/cases/{cid}/preflight/inspect",
        files={"file": ("marcus_answer.pdf", ans_pdf, "application/pdf")},
        data={"filing_code": "Answer / Original Answer"},
    ).json()
    assert scan_res["ready"] is True, scan_res
    s08_refreshed = client.get(f"/api/v2/cases/{cid}/stations/S08").json()
    assert s08_refreshed["preflight_scan"]["ready"] is True
    assert s08_refreshed["preflight_scan"]["passed"] == 6

    # 6. Defendant files Original Answer receipt containing his phone 214-555-0173 BEFORE Cause No. -> never grabs phone!
    ans_receipt = _make_pdf([
        "eFileTexas.gov Filing Receipt",
        "Filer Contact: Marcus Vance · Phone: 214-555-0173",
        "Defendant's Original Answer — Cause No. 26-JP2-09114",
    ])
    rec = client.post(
        f"/api/v2/cases/{cid}/stations/S08/receipt",
        files={"file": ("answer_receipt.pdf", ans_receipt, "application/pdf")},
    )
    assert rec.status_code == 200, rec.text
    assert rec.json()["cause_number"] == "26-JP2-09114"

    pipe_after = {s["id"]: s for s in client.get(f"/api/v2/cases/{cid}/pipeline").json()["stages"]}
    assert pipe_after["efile"]["status"] == "done"
    assert pipe_after["answer_or_default"]["status"] == "done"

    case_after = client.get(f"/api/v2/cases/{cid}").json()
    assert case_after["cause_number"] == "26-JP2-09114"
    assert "S11" in case_after["unlocked"] and "S15" in case_after["unlocked"]
    s03_after = client.get(f"/api/v2/cases/{cid}/stations/S03").json()
    assert any(c["kind"] == "answer" and c["status"] == "satisfied" for c in s03_after["clocks"])
