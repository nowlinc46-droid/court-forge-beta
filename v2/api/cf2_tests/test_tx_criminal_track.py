"""End-to-end tests for the Texas Criminal Defense Prep & Record-Clearing Wing (Option A).

Covers:
1. Feature-flag gating via CF2_ENABLED_TRACKS (422 when disabled, 200 when enabled).
2. Deterministic Texas statutory clocks:
   - 15-day DWI ALR clock (Tex. Transp. Code §§ 724.041, 524.031)
   - Expunction waiting periods under CCP Ch. 55A (Art. 55A.051 immediate acquittal; Art. 55A.052 180d / 1y / 3y)
   - Nondisclosure waiting periods under Tex. Gov't Code Ch. 411, Subch. E-1 (immediate / 2y / 5y)
   - Art. 17.151 jail release clock (90d / 30d / 15d / 5d)
3. Constitutional 5th/6th Amendment guardrails & court-tier locks (Ch. 55A District Court only; JP blocked on Class A/B/Felony).
4. All 8 fillable Texas Criminal PDFs, Criminal Attorney Handoff / Brief (.zip), and Criminal Bates Case Binder (.pdf).
"""
from __future__ import annotations

import io
import zipfile

import pytest
from fastapi.testclient import TestClient

from cf2 import library_42
from cf2.cartridges import tx_criminal
from cf2.main import app


def test_criminal_deterministic_clocks_and_fifth_amendment_shield():
    alr = tx_criminal.compute_alr_15_day_clock("2026-12-01")
    assert alr is not None
    assert alr["due_date"] == "2026-12-16"
    assert "724.041" in alr["rule_cite"]

    exp_imm = tx_criminal.compute_expunction_wait_clock("2026-01-10", "felony", "acquitted")
    assert exp_imm is not None and exp_imm["eligible_now"] is True
    assert "55A.051" in exp_imm["rule_cite"]

    exp_c = tx_criminal.compute_expunction_wait_clock("2026-01-01", "class_c", "dismissed_no_charges")
    assert exp_c is not None and exp_c["due_date"] == "2026-06-30"
    assert "55A.052" in exp_c["rule_cite"]

    exp_ab = tx_criminal.compute_expunction_wait_clock("2026-01-15", "class_a_b", "dismissed_no_charges")
    assert exp_ab is not None and exp_ab["due_date"] == "2027-01-15"

    exp_fel = tx_criminal.compute_expunction_wait_clock("2026-01-15", "felony", "dismissed_no_charges")
    assert exp_fel is not None and exp_fel["due_date"] == "2029-01-15"

    nd_2y = tx_criminal.compute_nondisclosure_wait_clock("2025-05-01", "dwi_interlock_2yr")
    assert nd_2y is not None and nd_2y["due_date"] == "2027-05-01"
    assert "411.0731" in nd_2y["rule_cite"]

    nd_5y = tx_criminal.compute_nondisclosure_wait_clock("2025-05-01", "felony_deferred_5yr")
    assert nd_5y is not None and nd_5y["due_date"] == "2030-05-01"

    rel_fel = tx_criminal.compute_art_17_151_release_clock("2026-01-01", "felony")
    assert rel_fel is not None and rel_fel["due_date"] == "2026-04-01"

    warn = tx_criminal.detect_fifth_amendment_warning("I drove drunk last night and hit the fence.")
    assert warn is not None and "Fifth Amendment" in warn
    assert tx_criminal.detect_fifth_amendment_warning("I was arrested on December 1 in Dallas County.") is None


def test_all_8_criminal_pdfs_generate_cleanly():
    crim_ids = [
        "tx_crim_01_petition_for_expunction",
        "tx_crim_02_order_of_expunction",
        "tx_crim_03_petition_for_nondisclosure",
        "tx_crim_04_order_of_nondisclosure",
        "tx_crim_05_affidavit_of_indigency_counsel",
        "tx_crim_06_alr_hearing_request",
        "tx_crim_07_discovery_request_3914",
        "tx_crim_08_code_compliance_dismissal",
    ]
    for doc_id in crim_ids:
        pdf_bytes, fname = library_42.generate_library_42_pdf(doc_id)
        assert pdf_bytes.startswith(b"%PDF-"), f"{doc_id} failed to render PDF"
        assert fname.endswith(".pdf")


def test_criminal_track_gating_tier_locks_handoff_zip_and_binder(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "off")

    with TestClient(app) as client:
        # 1. Gated off when criminal is not in CF2_ENABLED_TRACKS
        monkeypatch.setenv("CF2_ENABLED_TRACKS", "civil,municipal,family")
        cid = client.post("/api/v2/cases").json()["id"]
        blocked = client.put(f"/api/v2/cases/{cid}/stations/S01", json={"track": "criminal"})
        assert blocked.status_code == 422

        # 2. Enabled locally: Expunction (Ch. 55A) defaults to District Court & blocks JP/County
        monkeypatch.setenv("CF2_ENABLED_TRACKS", "civil,municipal,family,criminal")
        ok = client.put(
            f"/api/v2/cases/{cid}/stations/S01",
            json={"track": "criminal", "role": "defendant", "county": "Dallas", "unlock_prep": True},
        )
        assert ok.status_code == 200
        assert ok.json()["track"] == "criminal"
        assert ok.json()["court_tier"] == "district"

        jp_block = client.put(f"/api/v2/cases/{cid}/stations/S01", json={"court_tier": "jp"})
        assert jp_block.status_code == 422
        assert "55A" in jp_block.json()["detail"]

        # 3. Expunction summary + Handoff .zip
        r_meta = client.put(
            f"/api/v2/cases/{cid}/criminal/meta",
            json={"subtrack": "expunction", "offense_level": "class_a_b", "arrest_date": "2024-01-15", "disposition": "dismissed_no_charges"},
        )
        assert r_meta.status_code == 200
        assert r_meta.json()["clocks"][0]["eligible_now"] is True

        z_exp = client.get(f"/api/v2/cases/{cid}/stations/S08/departure-packet.zip")
        assert z_exp.status_code == 200
        with zipfile.ZipFile(io.BytesIO(z_exp.content), "r") as zf:
            names = zf.namelist()
            assert "00_STEP_CARD_TX_Criminal_eFileTexas.pdf" in names
            assert "01_Petition_for_Expunction_Ch55A_LEAD.pdf" in names
            assert "02_Proposed_Order_of_Expunction.pdf" in names

        # 4. Active Defense Prep subtrack: 6th Amendment notice + 15-day ALR + Art. 26.04 Indigency PDF in zip
        r_def = client.put(
            f"/api/v2/cases/{cid}/criminal/meta",
            json={"subtrack": "defense_prep", "offense_level": "class_a_b", "arrest_date": "2026-12-01", "alr_notice_date": "2026-12-01", "is_dwi": True},
        )
        assert r_def.status_code == 200
        d_json = r_def.json()
        assert d_json["carries_jail_risk"] is True
        assert "26.04" in d_json["sixth_amendment_notice"]
        assert any(ck["kind"] == "alr_15_day" for ck in d_json["clocks"])

        z_def = client.get(f"/api/v2/cases/{cid}/stations/S08/departure-packet.zip")
        assert z_def.status_code == 200
        with zipfile.ZipFile(io.BytesIO(z_def.content), "r") as zf:
            names = zf.namelist()
            assert "01_Affidavit_of_Indigency_Appointed_Counsel_LEAD.pdf" in names
            assert "02_DWI_15_Day_ALR_Hearing_Request.pdf" in names
            assert "03_Michael_Morton_Discovery_Request_3914.pdf" in names

        # 5. Criminal Bates Case Binder (.pdf) compiles cleanly
        b_res = client.get(f"/api/v2/cases/{cid}/binder.pdf")
        assert b_res.status_code == 200
        assert b_res.content.startswith(b"%PDF-")
        assert "TX_Criminal" in b_res.headers.get("content-disposition", "")
