"""End-to-End regression tests for Dedicated Texas Housing & Evictions Wing (TRCP 510 & Prop. Code Ch. 24/92)."""
from __future__ import annotations

import io
import zipfile

import fitz
import pytest
from fastapi.testclient import TestClient

from cf2.main import app


def test_eviction_wing_isolation_clocks_defects_packets_and_binder(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "off")
    monkeypatch.setenv("CF2_ENABLED_TRACKS", "civil,municipal,family,eviction")

    with TestClient(app) as client:
        # 1. Open dedicated isolated Housing & Evictions case (defaults to JP court)
        r_open = client.post("/api/v2/cases/open-track?track=eviction")
        assert r_open.status_code == 200, r_open.text
        case = r_open.json()
        cid = case["id"]
        assert case["track"] == "eviction"
        assert case["court_tier"] == "jp"

        # 2. Zero Civil DTPA / debt_contract bleed in S03
        s03 = client.get(f"/api/v2/cases/{cid}/stations/S03")
        assert s03.status_code == 200
        d03 = s03.json()
        assert d03["claim_options"] == []
        assert d03["notice_options"] == []
        assert d03["all_notices"] == []

        # 3. Deterministic TRCP 510 clocks + Fatal Filing Defect check
        meta_res = client.put(
            f"/api/v2/cases/{cid}/eviction/meta",
            json={
                "subtrack": "landlord_eviction",
                "property_address": "412 Oak St, Apt 2B, Austin, TX 78704",
                "monthly_rent": 1650.0,
                "notice_days": 3,
                "notice_to_vacate_date": "2026-07-01",
                "petition_filed_date": "2026-07-02",  # Premature! Before 3-day notice expired (2026-07-04)
                "judgment_date": "2026-07-15",
                "repair_notice_date": "2026-06-10",
                "surrender_date": "2026-07-20",
            },
        )
        assert meta_res.status_code == 200, meta_res.text
        summary = meta_res.json()
        assert summary["has_defect"] is True
        kinds = {c["kind"]: c for c in summary["clocks"]}
        assert "tx_evict_notice_to_vacate" in kinds
        assert "tx_evict_premature_filing_defect" in kinds
        assert kinds["tx_evict_premature_filing_defect"]["severity"] == "defect"
        assert "tx_evict_trial_window" in kinds
        assert "tx_evict_5day_appeal" in kinds
        assert "tx_evict_rent_registry_5day" in kinds
        assert "1,650.00" in kinds["tx_evict_rent_registry_5day"]["basis"]
        assert "tx_evict_writ_of_possession" in kinds
        assert "tx_evict_repair_7day" in kinds
        assert "tx_evict_deposit_30day" in kinds

        # 4. Verify all 5 sub-track Departure Packet .zips compile cleanly
        expected_by_subtrack = {
            "landlord_eviction": {
                "00_STEP_CARD_TX_Eviction_JP.pdf",
                "01_Statutory_Notice_Pay_or_Vacate_24_005.pdf",
                "02_Sworn_Original_Petition_Eviction_TRCP510_LEAD.pdf",
            },
            "tenant_defense": {
                "00_STEP_CARD_TX_Eviction_JP.pdf",
                "01_Tenants_Eviction_Answer_TRCP510_LEAD.pdf",
                "02_5_Day_Sworn_Eviction_Appeal_TRCP510.pdf",
            },
            "squatter": {
                "00_STEP_CARD_TX_Eviction_JP.pdf",
                "01_Sworn_Eviction_Petition_Squatter_TRCP510_LEAD.pdf",
                "02_Sworn_Motion_Summary_Disposition_Squatter_SB38.pdf",
                "03_Proposed_Order_Summary_Disposition_Possession.pdf",
            },
            "repair_remedy": {
                "00_STEP_CARD_TX_Eviction_JP.pdf",
                "01_Repair_and_Remedy_Petition_TRCP509_LEAD.pdf",
            },
            "lockout_deposit": {
                "00_STEP_CARD_TX_Eviction_JP.pdf",
                "01_Application_for_Writ_of_Reentry_Lockout_LEAD.pdf",
            },
        }
        for sub, expected_names in expected_by_subtrack.items():
            client.put(f"/api/v2/cases/{cid}/eviction/meta", json={"subtrack": sub})
            zres = client.get(f"/api/v2/cases/{cid}/stations/S08/departure-packet.zip")
            assert zres.status_code == 200, f"{sub}: {zres.text}"
            with zipfile.ZipFile(io.BytesIO(zres.content)) as zf:
                names = set(zf.namelist())
                assert expected_names.issubset(names), f"{sub}: missing {expected_names - names}"
                for fn in expected_names:
                    assert zf.read(fn).startswith(b"%PDF-")

        # 5. Verify Eviction Case Binder compiles with Housing & Evictions banner
        bres = client.get(f"/api/v2/cases/{cid}/binder.pdf")
        assert bres.status_code == 200
        assert bres.content.startswith(b"%PDF-")
        with fitz.open(stream=bres.content, filetype="pdf") as doc:
            cover_txt = doc[0].get_text("text")
            assert "HOUSING & EVICTIONS CASE BINDER" in cover_txt
