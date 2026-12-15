"""Tests for the $0/mo Competitive Moat Pack:
1. Free Public Front-Door Calculator (no sign-in required — TX & BC limitations/tier + answer deadlines)
2. Station 5 Primary-Source Appellate Opinion Lookup (CourtListener TX / CanLII BC, Non-UPL)
3. 1-Tap Unbundled Attorney Review Handoff (.zip: Cover Memo + Case Binder + Step Card)
"""
from __future__ import annotations

import io
import zipfile

from fastapi.testclient import TestClient

from cf2.db import SessionLocal
from cf2.main import app
from cf2.models import CaseClaim, Fact, Party


def test_public_calculator_zero_auth_tx_and_bc(monkeypatch):
    # Even with auth ON, /api/v2/public/calculator MUST work with zero sign-in!
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "on")
    client = TestClient(app)

    # 1. TX $63,500 contract -> County/District tier + 4-year SOL
    r1 = client.post(
        "/api/v2/public/calculator",
        json={"mode": "limitations", "jurisdiction": "TX", "claim_family": "debt_contract", "incident_date": "2023-03-14", "amount": 63500},
    )
    assert r1.status_code == 200, r1.text
    d1 = r1.json()
    assert d1["due_date"] == "2027-03-15"  # Sunday Mar 14, 2027 rolls to Monday Mar 15, 2027
    assert "County Court at Law" in d1["tier_summary"]

    # 2. TX County Answer served Dec 10, 2026 -> Mon Jan 4, 2027 (TRCP 99(b))
    r2 = client.post(
        "/api/v2/public/calculator",
        json={"mode": "answer", "jurisdiction": "TX", "court_tier": "county", "served_date": "2026-12-10"},
    )
    assert r2.status_code == 200, r2.text
    assert r2.json()["due_date"] == "2027-01-04"

    # 3. BC Answer served Dec 1, 2026 -> Tue Dec 22, 2026 (Rule 3-3(3)(a) 21 days)
    r3 = client.post(
        "/api/v2/public/calculator",
        json={"mode": "answer", "jurisdiction": "BC", "court_tier": "supreme", "served_date": "2026-12-01"},
    )
    assert r3.status_code == 200, r3.text
    assert r3.json()["due_date"] == "2026-12-22"
    assert "Rule 3-3" in r3.json()["rule_cite"]


def test_s05_primary_research_and_attorney_handoff_zip(monkeypatch):
    monkeypatch.setenv("CF2_ENABLED_JURISDICTIONS", "TX,BC")
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "off")

    client = TestClient(app)

    # Create TX case with DTPA claim & confirmed damages
    r = client.post("/api/v2/cases")
    assert r.status_code in (200, 201)
    cid = r.json()["id"]
    client.put(f"/api/v2/cases/{cid}/stations/S01", json={"jurisdiction": "TX", "role": "plaintiff", "posture": "pre_suit", "court_tier": "district", "county": "Harris", "unlock_prep": True})
    with SessionLocal() as db:
        db.add(Party(case_id=cid, side="plaintiff", name="Nury Chapa", is_user=True, confirmed=True))
        db.add(Party(case_id=cid, side="defendant", name="Tony Gullo Motors I, L.P.", is_user=False, confirmed=True))
        db.add(CaseClaim(case_id=cid, family="dtpa", decision="applies"))
        db.add(Fact(case_id=cid, kind="money", money_role="damages", amount=30207.21, text="Auto purchase price", confirmed=True))
        db.commit()

    # 1. S05 Primary Research (live=false so test runs deterministically offline)
    r_res = client.get(f"/api/v2/cases/{cid}/stations/S05/research?live=false")
    assert r_res.status_code == 200, r_res.text
    rj = r_res.json()
    assert rj["jurisdiction"] == "TX"
    assert any("Chapa" in item["case_name"] for item in rj["results"])

    # 2. BC S05 Primary Research returns BC CanLII opinions and zero TX citations
    r_bc = client.post("/api/v2/cases")
    bc_id = r_bc.json()["id"]
    client.put(f"/api/v2/cases/{bc_id}/stations/S01", json={"jurisdiction": "BC", "role": "plaintiff", "posture": "pre_suit", "court_tier": "supreme", "county": "Vancouver", "unlock_prep": True})
    r_bc_res = client.get(f"/api/v2/cases/{bc_id}/stations/S05/research?live=false")
    assert r_bc_res.status_code == 200, r_bc_res.text
    assert r_bc_res.json()["jurisdiction"] == "BC"
    assert all("canlii.org" in item["url"] for item in r_bc_res.json()["results"])
    assert "Tex." not in r_bc_res.text

    # 3. 1-Tap Unbundled Attorney Review Handoff .zip
    r_zip = client.get(f"/api/v2/cases/{cid}/services/attorney-handoff.zip")
    assert r_zip.status_code == 200, r_zip.text
    assert r_zip.headers["content-type"] == "application/zip"
    with zipfile.ZipFile(io.BytesIO(r_zip.content), "r") as zf:
        names = zf.namelist()
        assert names == [
            "00_ATTORNEY_REVIEW_COVER_MEMO.pdf",
            "01_CourtForge_Case_Binder.pdf",
            "02_Portal_Step_Card.pdf",
        ]
        for nm in names:
            assert zf.read(nm).startswith(b"%PDF")
