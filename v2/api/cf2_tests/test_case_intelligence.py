"""Regression tests for Gemini Case Intelligence (Vision Batch, Cross-Compare, Statement of Facts Polisher)."""
from __future__ import annotations

import io
import zipfile
from datetime import date

import fitz
import pytest
from fastapi.testclient import TestClient

from cf2.db import SessionLocal
from cf2.main import app
from cf2.models import Fact


def test_case_intelligence_vision_batch_cross_compare_and_polish_facts(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "off")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    with TestClient(app) as client:
        cid = client.post("/api/v2/cases").json()["id"]
        client.put(
            f"/api/v2/cases/{cid}/stations/S01",
            json={"role": "plaintiff", "court_tier": "district", "county": "Dallas", "unlock_prep": True},
        )
        # Seed 2 accepted facts + 1 TRE 408 offer (offer MUST be excluded from polished facts)
        with SessionLocal() as db:
            db.add(Fact(case_id=cid, kind="event", fact_type="fact", text="Plaintiff signed roofing repair contract with Vendor LLC", occurred_on=date(2026, 3, 13), confirmed=True))
            db.add(Fact(case_id=cid, kind="event", fact_type="fact", text="Vendor LLC sent email acknowledging incomplete flashing work", occurred_on=date(2026, 3, 19), confirmed=True))
            db.add(Fact(case_id=cid, kind="money", fact_type="offer", money_role="offer", amount=5000.0, text="Settlement offer check for $5,000", occurred_on=date(2026, 3, 21), confirmed=True))
            db.commit()

        # Upload 2 PNG photos with generic names
        png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
        r1 = client.post(f"/api/v2/cases/{cid}/stations/S04/exhibits", files={"file": ("Photo_01.png", png_bytes, "image/png")})
        r2 = client.post(f"/api/v2/cases/{cid}/stations/S04/exhibits", files={"file": ("Photo_02.png", png_bytes, "image/png")})
        assert r1.status_code in (200, 201) and r2.status_code in (200, 201)

        # 1. Vision Batch indexes both photos & creates PENDING CaseStatements
        vb = client.post(f"/api/v2/cases/{cid}/stations/S04/vision-batch")
        assert vb.status_code == 200
        vb_data = vb.json()
        assert vb_data["processed"] == 2
        assert vb_data["statements_added"] == 2

        # 2. Cross-Compare creates PENDING CaseConflict
        cc = client.post(f"/api/v2/cases/{cid}/services/cross-compare")
        assert cc.status_code == 200
        assert cc.json()["added"] >= 1
        assert all(c["confirmed"] is False for c in cc.json()["conflicts"])

        # 3. Polish Statement of Facts includes accepted facts and EXCLUDES TRE 408 offer
        pf = client.post(f"/api/v2/cases/{cid}/services/polish-facts")
        assert pf.status_code == 200
        pf_data = pf.json()
        assert pf_data["fact_count"] == 2
        assert "March 13, 2026" in pf_data["narrative"]
        assert "Settlement offer" not in pf_data["narrative"]

        # Verify polished narrative flows into Departure Packet Original Petition PDF
        z_res = client.get(f"/api/v2/cases/{cid}/stations/S08/departure-packet.zip")
        assert z_res.status_code == 200
        with zipfile.ZipFile(io.BytesIO(z_res.content), "r") as zf:
            pet_bytes = zf.read("01_Original_Petition_LEAD.pdf")
        doc = fitz.open(stream=pet_bytes, filetype="pdf")
        widgets_text = " ".join(str(w.field_value or "") for p in doc for w in (p.widgets() or []))
        doc.close()
        assert "March 13, 2026" in widgets_text
        assert "Settlement offer" not in widgets_text
