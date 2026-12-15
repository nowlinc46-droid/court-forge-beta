"""Regression tests for all 6 Civil Transactional Fulfillment Services (Wave 1 + Wave 2)."""
from __future__ import annotations

import io
import zipfile

import fitz
import pytest
from fastapi.testclient import TestClient

from cf2.main import app


def test_all_six_civil_added_services(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "off")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("CF2_PROCESS_SERVER_API_KEY", raising=False)
    monkeypatch.delenv("CF2_PRINT_API_KEY", raising=False)
    monkeypatch.delenv("CF2_RON_API_KEY", raising=False)

    with TestClient(app) as client:
        cid = client.post("/api/v2/cases").json()["id"]
        client.put(
            f"/api/v2/cases/{cid}/stations/S01",
            json={"role": "plaintiff", "court_tier": "county", "county": "Travis", "unlock_prep": True},
        )
        # Add an LLC defendant so Registered Agent guidance detects business entity
        client.post(f"/api/v2/cases/{cid}/parties", json={"side": "defendant", "spoken": "Apex Builders LLC"})

        # Service #3: Audio/Video Exhibit Transcript PDF auto-filed into S04 Vault
        up_res = client.post(
            f"/api/v2/cases/{cid}/stations/S04/exhibits",
            files={"file": ("voicemail_contractor.mp3", b"ID3fake-audio-bytes", "audio/mpeg")},
        )
        assert up_res.status_code in (200, 201)
        ex_id = up_res.json()["exhibits"][-1]["id"]

        tr_res = client.post(f"/api/v2/cases/{cid}/exhibits/{ex_id}/transcript")
        assert tr_res.status_code == 200
        tr_data = tr_res.json()
        assert tr_data["exhibit_code"].startswith("EX-")
        assert tr_data["line_count"] >= 1

        # Service #4: SCRA Military Status Proof upload (50 U.S.C. § 3931)
        scra_res = client.post(
            f"/api/v2/cases/{cid}/stations/S10/scra-proof",
            files={"file": ("dmdc_scra_cert.pdf", b"%PDF-1.4 fake-dmdc-cert", "application/pdf")},
        )
        assert scra_res.status_code == 200
        assert scra_res.json()["scra_verified"] is True

        # Service #6: Post-Judgment Collection Pack (.zip)
        col_res = client.get(f"/api/v2/cases/{cid}/services/collection-pack.zip")
        assert col_res.status_code == 200
        assert col_res.headers["content-type"] == "application/zip"
        with zipfile.ZipFile(io.BytesIO(col_res.content), "r") as zf:
            names = zf.namelist()
            assert "00_STEP_CARD_TX_Post_Judgment_Collection.pdf" in names
            assert "01_Request_for_Abstract_of_Judgment_Prop52.pdf" in names
            assert "02_Post_Judgment_Interrogatories_TRCP621a.pdf" in names

        # Service #1: Texas Registered Agent Guidance + Process Server Dispatch (Sandbox)
        ra_res = client.get(f"/api/v2/cases/{cid}/services/registered-agents")
        assert ra_res.status_code == 200
        cards = ra_res.json()["cards"]
        assert any(c["is_business_entity"] for c in cards)

        ps_res = client.post(f"/api/v2/cases/{cid}/services/process-server", json={})
        assert ps_res.status_code == 200
        assert ps_res.json()["mode"] == "sandbox"
        assert ps_res.json()["vault_exhibit_code"].startswith("EX-")

        # Service #2: Print & Ship 3 Court Binders (Quote + Spec PDF)
        prn_res = client.post(f"/api/v2/cases/{cid}/services/print-binders", json={"copies": 3})
        assert prn_res.status_code == 200
        prn_data = prn_res.json()
        assert prn_data["quote"]["copies"] == 3
        assert prn_data["quote"]["page_count"] >= 2

        spec_res = client.get(prn_data["spec_pdf_url"])
        assert spec_res.status_code == 200
        doc = fitz.open(stream=spec_res.content, filetype="pdf")
        assert "COURT BINDER PRINT & TAB SPECIFICATION" in doc[0].get_text()
        doc.close()

        # Service #5: Remote Online Notarization (RON) Guided Session
        ron_res = client.post(f"/api/v2/cases/{cid}/services/ron-session", json={"doc_label": "Sworn Account Affidavit"})
        assert ron_res.status_code == 200
        assert "132.001" in ron_res.json()["cprc_132_note"]
        assert ron_res.json()["session_url"].startswith("https://")


def test_bc_civil_services_parity(monkeypatch: pytest.MonkeyPatch):
    """Verify BC-native Registered Mail, OrgBook BC, BC Notary/Commissioner, and BC Enforcement Pack."""
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "off")
    monkeypatch.setenv("CF2_ENABLED_JURISDICTIONS", "TX,BC")

    with TestClient(app) as client:
        cid = client.post("/api/v2/cases").json()["id"]
        assert client.put(
            f"/api/v2/cases/{cid}/stations/S01",
            json={"jurisdiction": "BC", "role": "plaintiff", "court_tier": "district", "unlock_prep": True},
        ).status_code == 200

        # 1. BC Registered Mail notice types (zero TX DTPA/Ch.38 leakage)
        mail_res = client.get(f"/api/v2/cases/{cid}/services/certified-mail")
        assert mail_res.status_code == 200
        ids = {n["id"] for n in mail_res.json()["notice_types"]}
        assert "bc_demand" in ids and "dtpa_60" not in ids

        # 2. BC OrgBook Corporate Registry portal
        ra_res = client.get(f"/api/v2/cases/{cid}/services/registered-agents")
        assert ra_res.status_code == 200
        assert "orgbook.gov.bc.ca" in ra_res.json()["portal_url"]

        # 3. BC Notary / Commissioner tip (BC Evidence Act, s. 60)
        ron_res = client.post(f"/api/v2/cases/{cid}/services/ron-session", json={"doc_label": "Affidavit of Personal Service"})
        assert ron_res.status_code == 200
        assert "BC Evidence Act, s. 60" in ron_res.json()["cprc_132_note"]
        assert "snpbc.ca" in ron_res.json()["session_url"]

        # 4. BC Post-Judgment Enforcement Pack (.zip)
        col_res = client.get(f"/api/v2/cases/{cid}/services/collection-pack.zip")
        assert col_res.status_code == 200
        with zipfile.ZipFile(io.BytesIO(col_res.content)) as zf:
            names = set(zf.namelist())
            assert "00_STEP_CARD_BC_Post_Judgment_Enforcement.pdf" in names
            assert "01_Garnishing_Order_After_Judgment_COEA.pdf" in names
            assert "02_Subpoena_to_Debtor_Payment_Hearing.pdf" in names
