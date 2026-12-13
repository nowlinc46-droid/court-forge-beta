"""Station 3 LLM/fallback option surfacer tests: options start undecided; user chooses Applies vs Does not apply."""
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


def _make_plaintiff_s03_case(client) -> str:
    c = client.post("/api/v2/cases").json()
    cid = c["id"]
    client.put(f"/api/v2/cases/{cid}/stations/S01", json={"role": "plaintiff", "court_tier": "jp", "posture": "pre_suit"})
    client.post(f"/api/v2/cases/{cid}/edu/S01")
    adv1 = client.post(f"/api/v2/cases/{cid}/advance", json={})
    assert adv1.status_code == 200, adv1.text

    # Story mentioning unpaid contract + misleading repair (DTPA) + date
    s02 = client.post(
        f"/api/v2/cases/{cid}/stations/S02/story",
        json={"text": "My name is Alex Rivera. On 2025-03-14 Apex Roofing LLC misled me on a written repair contract and still owes me $4,500 after I sent a written demand letter."},
    ).json()
    for p in s02["parties"]:
        if not p["confirmed"]:
            client.patch(f"/api/v2/cases/{cid}/parties/{p['id']}", json={"confirmed": True})
    for f in s02["facts"]:
        if not f["confirmed"]:
            client.patch(f"/api/v2/cases/{cid}/facts/{f['id']}", json={"confirmed": True})
    s02_after = client.get(f"/api/v2/cases/{cid}/stations/S02").json()
    sides = {p["side"] for p in s02_after["parties"] if p["confirmed"] and p["name"]}
    if "plaintiff" not in sides:
        s02_after = client.post(f"/api/v2/cases/{cid}/parties", json={"side": "plaintiff", "spoken": "Alex Rivera"}).json()
    if "defendant" not in sides:
        s02_after = client.post(f"/api/v2/cases/{cid}/parties", json={"side": "defendant", "spoken": "Apex Roofing LLC"}).json()
    for p in s02_after["parties"]:
        if not p["confirmed"]:
            client.patch(f"/api/v2/cases/{cid}/parties/{p['id']}", json={"confirmed": True})

    client.post(f"/api/v2/cases/{cid}/edu/S02")
    adv2 = client.post(f"/api/v2/cases/{cid}/advance", json={})
    assert adv2.status_code == 200, adv2.text
    return cid


def test_s03_surfaces_undecided_options_and_user_controls_clocks(client):
    cid = _make_plaintiff_s03_case(client)

    # Entering S03 surfaces candidate options — every one starts UNDECIDED and produces 0 clocks until user chooses
    s03 = client.get(f"/api/v2/cases/{cid}/stations/S03").json()
    claim_ids = {o["id"] for o in s03["claim_options"]}
    notice_ids = {o["id"] for o in s03["notice_options"]}
    assert "debt_contract" in claim_ids
    assert "dtpa" in claim_ids
    assert "dtpa_60" in notice_ids or "ch38_30" in notice_ids
    assert all(o["decision"] == "undecided" for o in s03["claim_options"])
    assert all(o["decision"] == "undecided" for o in s03["notice_options"])
    assert s03["clocks"] == []

    # User decides debt_contract APPLIES (2025-03-14) and dtpa APPLIES (2025-03-14) -> 2 deterministic clocks!
    s03 = client.put(
        f"/api/v2/cases/{cid}/stations/S03",
        json={"claim_decision": {"id": "debt_contract", "decision": "applies", "trigger_date": "2025-03-14"}},
    ).json()
    assert len(s03["clocks"]) == 1
    assert "2029" in s03["clocks"][0]["due_date"]

    s03 = client.put(
        f"/api/v2/cases/{cid}/stations/S03",
        json={"claim_decision": {"id": "dtpa", "decision": "applies", "trigger_date": "2025-03-14"}},
    ).json()
    assert len(s03["clocks"]) == 2

    # User decides Ch. 38 30-day demand APPLIES and was sent 2026-11-20 -> 3rd clock appears
    s03 = client.put(
        f"/api/v2/cases/{cid}/stations/S03",
        json={"notice_decision": {"id": "ch38_30", "decision": "applies", "status": "sent", "trigger_date": "2026-11-20"}},
    ).json()
    assert any(c["kind"] == "notice:ch38_30" for c in s03["clocks"])

    # User decides DTPA notice DOES NOT APPLY -> does not block and generates no DTPA notice clock
    s03 = client.put(
        f"/api/v2/cases/{cid}/stations/S03",
        json={"notice_decision": {"id": "dtpa_60", "decision": "not_applicable"}},
    ).json()
    assert not any(c["kind"] == "dtpa_notice" for c in s03["clocks"])
