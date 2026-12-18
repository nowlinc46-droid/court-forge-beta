"""Verify Courthouse Guide track playbooks, routing, and zero cross-track bleed."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CF2_DATABASE_URL", f"sqlite:///{(tmp_path / 'cf2.db').as_posix()}")
    monkeypatch.setenv("CF2_VAULT_DIR", str(tmp_path / "vault"))
    monkeypatch.setenv("CF2_ENABLED_TRACKS", "civil,municipal,family,eviction")
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "off")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    for mod in [m for m in list(sys.modules) if m == "cf2" or m.startswith("cf2.")]:
        del sys.modules[mod]
    from fastapi.testclient import TestClient
    from cf2.main import app

    with TestClient(app) as c:
        yield c


def test_system_prompt_is_track_aware_and_hides_disabled_criminal(client):
    from cf2 import assistant

    evict_prompt = assistant._build_tx_system_prompt("eviction", {"civil", "municipal", "family", "eviction"})
    assert "Texas Housing & Evictions Guide" in evict_prompt
    assert "Texas Civil Procedure Guide" not in evict_prompt
    assert "TRCP 510" in evict_prompt
    assert "Criminal Defense Prep" not in evict_prompt

    with_crim = assistant._build_tx_system_prompt("criminal", {"civil", "municipal", "family", "eviction", "criminal"})
    assert "Criminal Defense Prep" in with_crim


def test_nav_action_routes_housing_and_evictions(client):
    from cf2 import assistant

    nav = assistant._resolve_nav_action("Take me to eviction court, I got a 3-day notice to vacate")
    assert nav is not None
    assert nav["kind"] == "eviction"
    assert nav["auto_navigate"] is True

    nav_lockout = assistant._resolve_nav_action("My landlord locked me out of my apartment")
    assert nav_lockout is not None
    assert nav_lockout["kind"] == "eviction"
    assert nav_lockout["auto_navigate"] is False


def test_eviction_all_four_subtracks_guide_playbooks_zero_civil_bleed(client):
    cases = [
        ("landlord_eviction", "plaintiff", "Notice to Pay or Vacate", "24.005"),
        ("tenant_defense", "defendant", "TRCP 510", "5-day eviction appeal"),
        ("squatter", "plaintiff", "Summary Disposition", "4-day"),
        ("repair_remedy", "plaintiff", "Repair & Remedy", "92.056"),
        ("lockout_deposit", "plaintiff", "Writ of Reentry", "92.009"),
    ]
    for sub, role, expected_greet, expected_q in cases:
        cid = client.post("/api/v2/cases").json()["id"]
        client.put(f"/api/v2/cases/{cid}/stations/S01", json={"track": "eviction", "role": role, "court_tier": "jp"})
        client.put(f"/api/v2/cases/{cid}/eviction/meta", json={"subtrack": sub})

        g = client.get(f"/api/v2/cases/{cid}/guide/status?station_id=S03").json()
        assert expected_greet.lower() in g["greeting"].lower(), (sub, g["greeting"])
        joined_q = " ".join(g["guided_questions"]).lower()
        assert expected_q.lower() in joined_q, (sub, joined_q)
        assert "dtpa" not in joined_q, f"Civil DTPA bleed in eviction/{sub}"
        assert "civil intake" not in g["greeting"].lower(), f"Civil intake bleed in eviction/{sub}"


def test_family_subtracks_tro_and_respondent_guide_playbooks(client):
    # TRO sub-track
    cid_tro = client.post("/api/v2/cases").json()["id"]
    client.put(
        f"/api/v2/cases/{cid_tro}/stations/S01",
        json={"track": "family", "role": "plaintiff", "court_tier": "district", "family_subtrack": "tro_po"},
    )
    g_tro = client.get(f"/api/v2/cases/{cid_tro}/guide/status?station_id=S01").json()
    assert "trcp 680" in g_tro["greeting"].lower()
    assert any("14-day" in q.lower() for q in g_tro["guided_questions"])

    # Respondent sub-track
    cid_resp = client.post("/api/v2/cases").json()["id"]
    client.put(
        f"/api/v2/cases/{cid_resp}/stations/S01",
        json={"track": "family", "role": "defendant", "court_tier": "district", "family_subtrack": "divorce"},
    )
    g_resp = client.get(f"/api/v2/cases/{cid_resp}/guide/status?station_id=S01").json()
    assert "respondent" in g_resp["greeting"].lower()
    assert any("194.2(c)" in q for q in g_resp["guided_questions"])


def test_demo_case_supports_all_four_active_tracks(client):
    for track, expected_id in [
        ("civil", "demo-tamara-ellis"),
        ("family", "demo-tx-family-0001"),
        ("municipal", "demo-tx-ticket-0001"),
        ("eviction", "demo-tx-eviction-0001"),
    ]:
        r = client.get(f"/api/v2/demo/case?track={track}")
        assert r.status_code == 200
        body = r.json()
        assert body["id"] == expected_id
        assert body["track"] == track


def test_cold_start_plain_sentence_auto_navigates_all_four_tracks(client):
    cid = client.post("/api/v2/cases").json()["id"]  # fresh cold case: role == ""
    for sentence, expected_kind in [
        ("I got a speeding ticket in Austin", "ticket"),
        ("My landlord gave me a 3-day notice to vacate", "eviction"),
        ("I want to file for divorce in Texas", "family"),
        ("Someone owes me $5,000 for breach of contract", "kiosk"),
    ]:
        r = client.post(f"/api/v2/cases/{cid}/assistant", json={"station_id": "S01", "question": sentence})
        assert r.status_code == 200
        nav = r.json()["nav_action"]
        assert nav is not None, sentence
        assert nav["kind"] == expected_kind, (sentence, nav)
        assert nav["auto_navigate"] is True, (sentence, nav)
