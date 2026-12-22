"""Tests for CourtListener TX primary-source lookup & Texas court tier normalizer."""
from __future__ import annotations

from fastapi.testclient import TestClient

from cf2 import case_research, main as cf2_main


def test_courtlistener_track_landmarks_and_token_header(monkeypatch):
    monkeypatch.setenv("COURTLISTENER_API_TOKEN", "test-token-123")
    captured: dict[str, str] = {}

    class _FakeResp:
        status_code = 200

        def json(self):
            return {
                "results": [
                    {
                        "caseName": "Sample TX Appellate Case",
                        "citation": ["123 S.W.3d 456"],
                        "court": "Supreme Court of Texas",
                        "dateFiled": "2024-05-01",
                        "absolute_url": "/opinion/999/sample-tx/",
                    }
                ]
            }

    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def get(self, url, headers=None):
            captured["url"] = url
            captured.update(headers or {})
            return _FakeResp()

    monkeypatch.setattr(case_research.httpx, "Client", _FakeClient)

    ev = case_research.search_primary_cases("TX", [], live_lookup=True, track="eviction", query="TRCP 510")
    assert ev["token_configured"] is True
    assert captured.get("Authorization") == "Token test-token-123"
    assert any("Coinmach" in r["case_name"] for r in ev["results"])
    assert any("Sample TX Appellate Case" in r["case_name"] for r in ev["results"])
    assert "81.101(c)" in ev["disclaimer"]

    fam = case_research.search_primary_cases("TX", [], live_lookup=False, track="family")
    assert any("C.J.C." in r["case_name"] for r in fam["results"])


def test_tx_court_lookup_endpoint_normalizes_county_court_at_law():
    with TestClient(cf2_main.app) as client:
        r = client.get("/api/v2/public/tx-courts/lookup", params={"q": "Cherokee County Court at Law", "live": "false"})
        assert r.status_code == 200
        data = r.json()
        assert data["tier"] == "county"
        assert data["tier_label"] == "County Court at Law"

        r_jp = client.get("/api/v2/public/tx-courts/lookup", params={"q": "Harris County Justice Court Pct 1", "live": "false"})
        assert r_jp.status_code == 200
        assert r_jp.json()["tier"] == "jp"
