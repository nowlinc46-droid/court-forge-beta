"""E2E Document Gate regression tests for Texas Traffic Tickets (CCP Ch. 45A)."""
from __future__ import annotations

import io
import zipfile

import pytest
from fastapi.testclient import TestClient

from cf2.main import app


def _setup_unlocked_municipal_case(client: TestClient) -> str:
    cid = client.post("/api/v2/cases").json()["id"]
    r_s1 = client.put(
        f"/api/v2/cases/{cid}/stations/S01",
        json={"track": "municipal", "role": "defendant", "unlock_prep": True},
    )
    assert r_s1.status_code == 200
    u_res = client.post(f"/api/v2/cases/{cid}/municipal/unlock")
    assert u_res.status_code == 200
    assert u_res.json()["unlocked"] is True
    return cid


def test_speeding_blocks_compliance_kit_409_and_allows_deferred(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_ENABLED_TRACKS", "civil,family,eviction,municipal")
    monkeypatch.delenv("STRIPE_SECRET_KEY", raising=False)

    with TestClient(app) as client:
        cid = _setup_unlocked_municipal_case(client)
        r_meta = client.put(
            f"/api/v2/cases/{cid}/municipal/meta",
            json={
                "subtrack": "speeding_moving",
                "citation_number": "TX-2026-44101",
                "court_city": "Cedar Hill Municipal Court",
                "citation_date": "2026-12-01",
                "chosen_door": "deferred",
                "ticket_confirmed": True,
                "due_process_done": True,
            },
        )
        assert r_meta.status_code == 200

        # Ineligible compliance door MUST return 409
        r_409 = client.get(f"/api/v2/cases/{cid}/municipal/kit.zip?door=compliance")
        assert r_409.status_code == 409
        assert "not statutorily eligible" in r_409.json()["detail"].lower()

        # Eligible deferred door downloads valid zip with lead motion
        r_ok = client.get(f"/api/v2/cases/{cid}/municipal/kit.zip?door=deferred")
        assert r_ok.status_code == 200
        with zipfile.ZipFile(io.BytesIO(r_ok.content)) as zf:
            names = set(zf.namelist())
            assert "01_tx_mun_01_deferred_disposition.pdf" in names

        # kit-spec returns T1 doc_chain & separates eligible vs ineligible doors
        ks = client.get(f"/api/v2/cases/{cid}/kit-spec").json()
        assert ks["track"] == "municipal"
        dc = ks["doc_chain"]
        assert dc["branch_code"] == "T1"
        assert dc["lead_doc"]["pdf_id"] == "tx_mun_01_deferred_disposition"
        assert "deferred" in dc["eligible_doors"]
        assert "compliance" not in dc["eligible_doors"]
        assert any(d["id"] == "compliance" for d in dc["ineligible_doors"])


def test_cdl_blocks_dsc_and_deferred_409_and_kit_spec_falls_back(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_ENABLED_TRACKS", "civil,family,eviction,municipal")
    monkeypatch.delenv("STRIPE_SECRET_KEY", raising=False)

    with TestClient(app) as client:
        cid = _setup_unlocked_municipal_case(client)
        r_meta = client.put(
            f"/api/v2/cases/{cid}/municipal/meta",
            json={
                "subtrack": "cdl_high_speed",
                "has_cdl": True,
                "over_25_or_95": True,
                "chosen_door": "deferred",  # stale ineligible choice
                "ticket_confirmed": True,
                "due_process_done": True,
            },
        )
        assert r_meta.status_code == 200

        # Both DSC and Deferred are statutorily blocked (409)
        assert client.get(f"/api/v2/cases/{cid}/municipal/kit.zip?door=dsc").status_code == 409
        assert client.get(f"/api/v2/cases/{cid}/municipal/kit.zip?door=deferred").status_code == 409

        # Contest door succeeds (200)
        r_contest = client.get(f"/api/v2/cases/{cid}/municipal/kit.zip?door=contest")
        assert r_contest.status_code == 200
        with zipfile.ZipFile(io.BytesIO(r_contest.content)) as zf:
            assert "01_tx_mun_05_not_guilty_morton.pdf" in set(zf.namelist())

        # kit-spec falls back off stale ineligible 'deferred' to an eligible door
        ks = client.get(f"/api/v2/cases/{cid}/kit-spec").json()
        dc = ks["doc_chain"]
        assert ks["subtrack"] in dc["eligible_doors"]
        assert "dsc" not in dc["eligible_doors"]
        assert "deferred" not in dc["eligible_doors"]
        inelig_ids = {d["id"] for d in dc["ineligible_doors"]}
        assert {"dsc", "deferred"}.issubset(inelig_ids)


def test_paperwork_allows_compliance_t3_kit(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_ENABLED_TRACKS", "civil,family,eviction,municipal")
    monkeypatch.delenv("STRIPE_SECRET_KEY", raising=False)

    with TestClient(app) as client:
        cid = _setup_unlocked_municipal_case(client)
        r_meta = client.put(
            f"/api/v2/cases/{cid}/municipal/meta",
            json={
                "subtrack": "paperwork",
                "citation_date": "2026-12-01",
                "chosen_door": "compliance",
                "ticket_confirmed": True,
                "due_process_done": True,
            },
        )
        assert r_meta.status_code == 200

        r_ok = client.get(f"/api/v2/cases/{cid}/municipal/kit.zip?door=compliance")
        assert r_ok.status_code == 200
        with zipfile.ZipFile(io.BytesIO(r_ok.content)) as zf:
            assert "01_tx_mun_03_compliance_dismissal.pdf" in set(zf.namelist())

        ks = client.get(f"/api/v2/cases/{cid}/kit-spec").json()
        assert ks["doc_chain"]["branch_code"] == "T3"
        assert ks["doc_chain"]["lead_doc"]["pdf_id"] == "tx_mun_03_compliance_dismissal"
        assert "compliance" in ks["doc_chain"]["eligible_doors"]
