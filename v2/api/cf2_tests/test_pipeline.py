"""Tests for strict document-truth ("No Document, No Green") 7-stage Texas pipeline & motion triggers."""
from __future__ import annotations

import sys
from pathlib import Path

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


def test_no_document_no_green_and_stage2_clock_completion(client):
    c = client.post("/api/v2/cases").json()
    cid = c["id"]

    # 1. Setting posture="served" alone MUST NOT turn Intake, Clocks, Evidence, eFile, or Service green
    client.put(
        f"/api/v2/cases/{cid}/stations/S01",
        json={"role": "plaintiff", "court_tier": "county", "posture": "served", "unlock_prep": True},
    )
    p0 = client.get(f"/api/v2/cases/{cid}/pipeline").json()
    assert p0["completed_count"] == 0
    assert p0["active_stage"] == "intake"
    assert all(s["status"] != "done" for s in p0["stages"])

    # 2. Confirm a story fact -> Stage 1 (Intake) turns green; Stage 2 (Clocks) is now current
    s02 = client.post(
        f"/api/v2/cases/{cid}/stations/S02/story",
        json={"text": "My name is Alex Rivera. On 2025-05-01 Apex Roofing breached our written contract for $12,000."},
    ).json()
    for f in s02["facts"]:
        client.patch(f"/api/v2/cases/{cid}/facts/{f['id']}", json={"confirmed": True})

    p1 = client.get(f"/api/v2/cases/{cid}/pipeline").json()
    by_id = {s["id"]: s for s in p1["stages"]}
    assert by_id["intake"]["status"] == "done"
    assert by_id["clocks"]["status"] == "current"

    # 3. Compute a real Texas limitations clock on Stage 2 -> Stage 2 (Clocks) turns green!
    s03 = client.put(
        f"/api/v2/cases/{cid}/stations/S03",
        json={"claim_decision": {"id": "debt_contract", "decision": "applies", "trigger_date": "2025-05-01"}},
    ).json()
    assert len(s03["clocks"]) >= 1

    p2 = client.get(f"/api/v2/cases/{cid}/pipeline").json()
    by_id2 = {s["id"]: s for s in p2["stages"]}
    assert by_id2["clocks"]["status"] == "done"
    assert by_id2["evidence"]["status"] == "current"

    # 4. Deferring vault WITHOUT uploading an exhibit MUST NOT turn Evidence green
    client.put(f"/api/v2/cases/{cid}/stations/S04/defer", json={"deferred": True})
    p3 = client.get(f"/api/v2/cases/{cid}/pipeline").json()
    assert {s["id"]: s for s in p3["stages"]}["evidence"]["status"] != "done"

    # 5. Recording an opposing Answer Filing -> Answer/Default turns green & triggers MSJ/Compel
    ans = client.post(
        f"/api/v2/cases/{cid}/filings/opposing-answer",
        json={"file_stamp_date": "2026-06-15", "summary": "General denial"},
    )
    assert ans.status_code == 201
    p4 = client.get(f"/api/v2/cases/{cid}/pipeline").json()
    assert {s["id"]: s for s in p4["stages"]}["answer_or_default"]["status"] == "done"
    m_by_id = {m["id"]: m for m in p4["motion_triggers"]}
    assert m_by_id["default_judgment"]["status"] == "not_triggered"
    assert m_by_id["summary_judgment"]["status"] == "triggered"
    assert m_by_id["motion_to_compel"]["status"] == "triggered"
    assert m_by_id["new_trial"]["status"] == "not_triggered"
