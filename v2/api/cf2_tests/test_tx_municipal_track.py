"""Regression tests for the Free City Ticket Resolution track ($0 text roadmap -> $20 Full Kit)."""
from __future__ import annotations

import io
import zipfile

import pytest
from fastapi.testclient import TestClient

from cf2.main import app


def test_tx_municipal_free_roadmap_and_20_dollar_kit_gate(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_ENABLED_TRACKS", "civil,family,municipal")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "stripe")
    monkeypatch.setenv("CF2_MUNICIPAL_FREE_E2E", "off")
    monkeypatch.setenv("CF2_MUNICIPAL_PRICE_CENTS", "2000")
    monkeypatch.delenv("STRIPE_SECRET_KEY", raising=False)

    with TestClient(app) as client:
        cid = client.post("/api/v2/cases").json()["id"]
        r_s1 = client.put(
            f"/api/v2/cases/{cid}/stations/S01",
            json={"track": "municipal", "role": "defendant", "unlock_prep": True},
        )
        assert r_s1.status_code == 200

        # 1. Free ($0) text-only roadmap always succeeds even when paywall is ON
        s_free = client.get(f"/api/v2/cases/{cid}/municipal/summary")
        assert s_free.status_code == 200
        d_free = s_free.json()
        assert d_free["tagline"] == "HOME OF THE FREE CITY TICKET RESOLUTION"
        assert d_free["kit_unlocked"] is False
        assert d_free["kit_price_display"] == "$20.00"
        assert "GUILTY conviction" in d_free["anti_trap_warning"]
        assert len(d_free["doors"]) == 5

        # 2. Pre-filled printable kit .zip is locked (HTTP 402) before $20 unlock
        locked_zip = client.get(f"/api/v2/cases/{cid}/municipal/kit.zip?door=deferred")
        assert locked_zip.status_code == 402

        # 3. Factual statutory disqualifiers: CDL + 25+ mph over -> DSC & Deferred flagged ineligible
        s_cdl = client.put(
            f"/api/v2/cases/{cid}/municipal/meta",
            json={
                "subtrack": "cdl_high_speed",
                "citation_number": "TX-2026-99412",
                "court_city": "Austin Municipal Court",
                "citation_date": "2026-12-01",
                "has_cdl": True,
                "over_25_or_95": True,
                "chosen_door": "contest",
                "ticket_confirmed": True,
                "due_process_done": True,
            },
        )
        assert s_cdl.status_code == 200
        doors_by_id = {d["id"]: d for d in s_cdl.json()["doors"]}
        assert doors_by_id["dsc"]["eligible"] is False
        assert doors_by_id["deferred"]["eligible"] is False
        assert doors_by_id["contest"]["eligible"] is True

        # 4. Unlock $20 Full Resolution Kit (sandbox unlock when STRIPE_SECRET_KEY unset) -> .zip downloads cleanly
        u_res = client.post(f"/api/v2/cases/{cid}/municipal/unlock")
        assert u_res.status_code == 200
        assert u_res.json()["unlocked"] is True

        kit_res = client.get(f"/api/v2/cases/{cid}/municipal/kit.zip?door=contest")
        assert kit_res.status_code == 200
        with zipfile.ZipFile(io.BytesIO(kit_res.content)) as zf:
            names = set(zf.namelist())
            assert "00_STEP_CARD_TX_Traffic_Ticket.pdf" in names
            assert "01_tx_mun_05_not_guilty_morton.pdf" in names

        # 5. Document-gated T08–T10 proof upload turns stages green and saves into Evidence Vault
        p8 = client.post(
            f"/api/v2/cases/{cid}/municipal/proof/t08_filing_receipt",
            files={"file": ("Clerk_Receipt.pdf", b"%PDF-1.4\n%stub\n", "application/pdf")},
        )
        assert p8.status_code == 200
        assert p8.json()["exhibit_code"] == "EX-01"
        assert p8.json()["summary"]["docs"]["t08_filing_receipt"]["filename"] == "Clerk_Receipt.pdf"

        p10 = client.post(
            f"/api/v2/cases/{cid}/municipal/proof/t10_dismissal_order",
            files={"file": ("Signed_Dismissal_Order.pdf", b"%PDF-1.4\n%stub\n", "application/pdf")},
        )
        assert p10.status_code == 200
        assert p10.json()["summary"]["docs"]["t10_dismissal_order"]["exhibit_code"] == "EX-02"

        # 6. Guide status returns Municipal Traffic persona & Ch. 45 guided questions
        g_res = client.get(f"/api/v2/cases/{cid}/guide/status?station_id=S08")
        assert g_res.status_code == 200
        assert "Deferred Disposition" in g_res.json()["greeting"]
        assert any("No Contest" in q for q in g_res.json()["guided_questions"])

        # 7. Anonymous passerby funnel & locked-wing demand tracking
        e1 = client.post("/api/v2/events", json={"event_name": "wing_gate_click", "target": "family", "jurisdiction": "TX"})
        assert e1.status_code == 201
        e2 = client.post("/api/v2/events", json={"event_name": "ticket_window_open", "target": "hall_booth", "jurisdiction": "TX"})
        assert e2.status_code == 201
        bs = client.get("/api/v2/beta/summary")
        assert bs.status_code == 200
        funnel = bs.json()["passerby_funnel"]
        assert funnel["locked_wing_demand"]["family"] >= 1
        assert funnel["by_event"]["ticket_window_open"] >= 1
