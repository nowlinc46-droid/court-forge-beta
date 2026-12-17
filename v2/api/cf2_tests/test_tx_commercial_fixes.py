"""Regression tests for Texas State commercial fixes:
1. Law Library deduplication & commercial/fiduciary/partnership landmark matching.
2. Opposing-party extractor never emits normalized-root duplicates of the user's own party.
3. Binder PDF _clip breaks cleanly on word boundaries.
4. Texas Business Court (Ch. 25A) tier accepted on civil cases and blocked on family cases.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from cf2 import binder_compiler, case_research, intake
from cf2.main import app


def test_law_library_dedup_and_commercial_landmarks():
    res = case_research.search_primary_cases(
        "TX",
        ["fiduciary_duty", "debt_contract", "fraud", "tortious_interference"],
        live_lookup=False,
    )
    names = [r["case_name"] for r in res["results"]]
    assert len(names) == len({n.lower() for n in names}), f"Duplicates found: {names}"
    assert any("Swinnea" in n for n in names)
    assert any("Energy Transfer" in n for n in names)
    assert any("Prudential" in n for n in names)
    assert not any("Wal-Mart" in n for n in names), "Off-topic slip-and-fall should not pad commercial hits"


def test_opposing_party_extractor_excludes_user_entity_root():
    text = (
        "My company Energy Transfer Partners, L.P. is suing Enterprise Products Partners, L.P. "
        "in Dallas County District Court for $535,000,000 over a joint venture."
    )
    cands = intake._extract_opposing_party_candidates(
        text, exclude_names={"energy transfer partners, l.p."}
    )
    assert not any("energy transfer" in c.lower() for c in cands)
    assert any("enterprise products" in c.lower() for c in cands)


def test_binder_clip_breaks_on_word_boundary():
    clipped = binder_compiler._clip("COLLISION COMMUNICATIONS INC. V. SAMSUNG ELECTRONICS CO., LTD.", 48)
    assert clipped.endswith("…")
    assert not clipped.endswith("ELECTR…")


def test_texas_business_court_tier_and_family_block(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_ENABLED_TRACKS", "civil,family")
    with TestClient(app) as client:
        cid = client.post("/api/v2/cases").json()["id"]
        ok = client.put(
            f"/api/v2/cases/{cid}/stations/S01",
            json={"role": "plaintiff", "court_tier": "business", "county": "Dallas", "unlock_prep": True},
        )
        assert ok.status_code == 200
        assert ok.json()["court_tier"] == "business"

        fam_cid = client.post("/api/v2/cases").json()["id"]
        client.put(f"/api/v2/cases/{fam_cid}/stations/S01", json={"track": "family", "role": "plaintiff"})
        blocked = client.put(f"/api/v2/cases/{fam_cid}/stations/S01", json={"court_tier": "business"})
        assert blocked.status_code == 422
        assert "25A.004" in blocked.json()["detail"]
