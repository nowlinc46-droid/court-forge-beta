"""Tests for the document-driven 7-stage Texas litigation pipeline & objective motion trigger engine."""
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


def test_pipeline_advances_from_document_truth_and_grades_motion_triggers(client):
    c = client.post("/api/v2/cases").json()
    cid = c["id"]

    # 1. Fresh case starts at Stage 1 (Intake)
    p0 = client.get(f"/api/v2/cases/{cid}/pipeline").json()
    assert p0["active_stage"] == "intake"
    assert p0["total_stages"] == 7
    assert p0["completed_count"] == 0
    assert all(m["status"] == "not_triggered" for m in p0["motion_triggers"])

    # 2. Select Plaintiff + County Court + confirm a story fact -> Stage 1 (Intake) becomes done
    client.put(
        f"/api/v2/cases/{cid}/stations/S01",
        json={"role": "plaintiff", "court_tier": "county", "posture": "pre_suit", "unlock_prep": True},
    )
    s02 = client.post(
        f"/api/v2/cases/{cid}/stations/S02/story",
        json={"text": "My name is Alex Rivera. On 2025-05-01 Apex Roofing breached our written contract for $12,000."},
    ).json()
    for f in s02["facts"]:
        client.patch(f"/api/v2/cases/{cid}/facts/{f['id']}", json={"confirmed": True})

    p1 = client.get(f"/api/v2/cases/{cid}/pipeline").json()
    by_id = {s["id"]: s for s in p1["stages"]}
    assert by_id["intake"]["status"] == "done"
    assert p1["active_stage"] == "clocks"

    # 3. Record opposing Answer -> eFile, Service, Answer/Default all reflect filed truth & MSJ/Compel trigger
    ans = client.post(
        f"/api/v2/cases/{cid}/filings/opposing-answer",
        json={"file_stamp_date": "2026-06-15", "summary": "General denial"},
    )
    assert ans.status_code == 201
    p2 = client.get(f"/api/v2/cases/{cid}/pipeline").json()
    m_by_id = {m["id"]: m for m in p2["motion_triggers"]}
    assert m_by_id["default_judgment"]["status"] == "not_triggered"
    assert m_by_id["summary_judgment"]["status"] == "triggered"
    assert m_by_id["motion_to_compel"]["status"] == "triggered"
    assert m_by_id["new_trial"]["status"] == "not_triggered"
