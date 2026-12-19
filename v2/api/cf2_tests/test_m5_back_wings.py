"""M5 tests: Back-wing deterministic Texas clocks (Stations 11, 12, 13, 14, 15)."""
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


def test_m5_jp_clocks_and_trial_order(client):
    cid = client.post("/api/v2/cases").json()["id"]
    client.put(f"/api/v2/cases/{cid}/stations/S01", json={"role": "defendant", "court_tier": "jp", "posture": "served"})

    r = client.put(
        f"/api/v2/cases/{cid}/back-wings",
        json={
            "answer_filed_on": "2026-12-01",
            "discovery_received_on": "2026-12-02",
            "msj_hearing_on": "2027-02-15",
            "trial_on": "2027-03-15",
            "judgment_on": "2027-03-20",
        },
    )
    assert r.status_code == 200
    body = r.json()
    # JP has no mandatory TRCP 194.2 disclosures; only 30-day discovery response clock
    assert [c["kind"] for c in body["clocks"]["S11"]] == ["discovery_response"]
    # MSJ 21 days after Feb 15 filing (TRCP 166a, eff. Mar. 1, 2026) = Mar 8 (Mon)
    assert body["clocks"]["S12"][0]["due_date"] == "2027-03-08"
    # JP Jury demand 14 days before Mar 15 = Mar 1
    assert body["clocks"]["S13"][0]["due_date"] == "2027-03-01"
    # Trial order has all 8 TRCP 265/268 steps
    assert len(body["trial_order"]) == 8
    # JP Post-Judgment: MNT 14d (Apr 3 Sat -> Apr 5 Mon), Appeal 21d (Apr 10 Sat -> Apr 12 Mon), Enforcement 30d (Apr 19 Mon)
    s15 = {c["kind"]: c["due_date"] for c in body["clocks"]["S15"]}
    assert s15["new_trial"] == "2027-04-05"
    assert s15["appeal"] == "2027-04-12"
    assert s15["enforcement"] == "2027-04-19"


def test_m5_county_court_disclosures_30d_jury_and_30d_appeal(client):
    cid = client.post("/api/v2/cases").json()["id"]
    client.put(f"/api/v2/cases/{cid}/stations/S01", json={"role": "plaintiff", "court_tier": "county", "posture": "pre_suit"})

    body = client.put(
        f"/api/v2/cases/{cid}/back-wings",
        json={"answer_filed_on": "2027-01-04", "trial_on": "2027-06-15", "judgment_on": "2027-06-18"},
    ).json()
    # County court includes mandatory 30-day initial disclosures (TRCP 194.2)
    assert body["clocks"]["S11"][0]["kind"] == "initial_disclosures"
    assert body["clocks"]["S11"][0]["due_date"] == "2027-02-03"
    # County jury demand = 30 days before trial (May 16)
    assert body["clocks"]["S13"][0]["due_date"] == "2027-05-16"
    # County appeal = 30 days (Jul 18 Sun -> Jul 19 Mon)
    s15 = {c["kind"]: c["due_date"] for c in body["clocks"]["S15"]}
    assert s15["appeal"] == "2027-07-19"
