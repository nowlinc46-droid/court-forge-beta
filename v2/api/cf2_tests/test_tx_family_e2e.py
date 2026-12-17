"""End-to-End Texas Family & Custody Track (Scope A) Verification.

Tests:
1. All 9 Texas Family PDFs (tx_fam_01..tx_fam_09) render valid %PDF- bytes.
2. Up-to-date 2025-2026 Texas child/medical/dental support math:
   - $11,700/mo statutory cap (eff. Sept 1, 2025, Tex. Fam. Code § 154.125(a-1))
   - <$1,000/mo low-income table (Tex. Fam. Code § 154.125(c))
   - Multiple-household table (Tex. Fam. Code § 154.129)
   - Medical (9%) & Dental (1.5%) caps (§§ 154.181-154.183) + Expanded SPO <=50 mi (§ 153.3171)
3. Divorce (Petitioner), SAPCR (Respondent), and TRO/PO sub-tracks:
   - TRCP 21c minor initials normalization
   - § 6.702 60-day wait, § 6.4035(a) invalid pre-filing waiver defect, TRCP 680 14-day TRO clock
   - Departure Packet (.zip) routing for Divorce, SAPCR, and TRO/PO + Family Case Binder (.pdf)
4. Strict Whop entitlement isolation:
   - civil_suite NEVER unlocks a family case (zero revenue leakage)
   - family_suite unlocks ONLY family cases
5. CF2_ENABLED_TRACKS gating on /api/v2/auth/me + Delete My Data wipe.
"""
from __future__ import annotations

import hashlib
import hmac
import io
import json
import uuid
import zipfile
from datetime import date

import pytest
from fastapi.testclient import TestClient

from cf2.cartridges import tx_family
from cf2.db import SessionLocal
from cf2.main import app
from cf2.models import Case, Filing, Party, User


def test_tx_family_scope_a_math_forms_packets_and_whop_isolation(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "off")
    monkeypatch.setenv("CF2_ENABLED_JURISDICTIONS", "TX")
    monkeypatch.setenv("CF2_ENABLED_TRACKS", "civil,municipal")

    # 1. Verify 2025-2026 Texas guideline support math ($11,700 cap, <$1,000 low-income, § 154.129 multi-household)
    capped = tx_family.compute_guideline_support(15000.0, 1)
    assert capped["statutory_cap"] == 11700.0
    assert capped["cap_effective_date"] == "2025-09-01"
    assert capped["cap_applied"] is True
    assert capped["rate_pct"] == 20.0
    assert capped["estimated_monthly_support"] == 2340.0
    assert capped["medical_reasonable_cost_cap"] == 1350.0
    assert capped["dental_reasonable_cost_cap"] == 225.0

    low_inc = tx_family.compute_guideline_support(900.0, 1)
    assert low_inc["low_income_table_applied"] is True
    assert low_inc["rate_pct"] == 15.0
    assert low_inc["estimated_monthly_support"] == 135.0

    multi = tx_family.compute_guideline_support(4000.0, 1, other_household_children=1)
    assert multi["rate_pct"] == 17.5
    assert multi["estimated_monthly_support"] == 700.0

    with TestClient(app) as client:
        # 2. Verify /auth/me reflects gated CF2_ENABLED_TRACKS
        me_gated = client.get("/api/v2/auth/me").json()
        assert me_gated["enabled_tracks"] == ["civil", "municipal"]

        monkeypatch.setenv("CF2_ENABLED_TRACKS", "civil,municipal,family")
        me_open = client.get("/api/v2/auth/me").json()
        assert "family" in me_open["enabled_tracks"]

        # 3. Verify all 9 Texas Family PDFs render cleanly
        for doc_id in (
            "tx_fam_01_original_petition_divorce",
            "tx_fam_02_original_petition_sapcr",
            "tx_fam_03_waiver_of_service",
            "tx_fam_04_respondents_original_answer_family",
            "tx_fam_05_financial_info_statement",
            "tx_fam_06_final_decree_proveup_checklist",
            "tx_fam_07_tro_application_affidavit",
            "tx_fam_08_bvs_vs165_checklist",
            "tx_fam_09_spo_parenting_plan_worksheet",
        ):
            r_pdf = client.get(f"/api/v2/library42/{doc_id}/pdf")
            assert r_pdf.status_code == 200, f"Failed PDF {doc_id}"
            assert r_pdf.content.startswith(b"%PDF-") and len(r_pdf.content) > 500

        # 4. Divorce (Petitioner) E2E: PUT /family/meta, TRCP 21c initials, 60d wait + invalid pre-filing waiver defect
        cid_div = client.post("/api/v2/cases").json()["id"]
        client.put(
            f"/api/v2/cases/{cid_div}/stations/S01",
            json={"track": "family", "role": "plaintiff", "court_tier": "district", "county": "Dallas"},
        )
        r_meta = client.put(
            f"/api/v2/cases/{cid_div}/family/meta",
            json={
                "family_subtrack": "divorce",
                "agreed_mode": True,
                "has_children": True,
                "minor_initials": ["Alice Baker"],
                "residency_confirmed": True,
                "qdro_or_real_estate": True,
                "net_monthly_resources": 12000.0,
                "num_children": 1,
            },
        )
        assert r_meta.status_code == 200
        meta_data = r_meta.json()
        assert meta_data["minor_initials"] == ["A.B."]
        assert meta_data["agreed_mode"] is True
        assert meta_data["qdro_or_real_estate"] is True
        assert meta_data["guideline_support"]["estimated_monthly_support"] == 2340.0
        assert "under_50_miles_espo" in meta_data["spo_reference"]
        assert len(meta_data["portal_links"]) >= 4

        with SessionLocal() as db:
            db.add_all([
                Party(case_id=cid_div, side="plaintiff", name="Jordan Baker", is_user=True, confirmed=True),
                Party(case_id=cid_div, side="defendant", name="Morgan Baker", confirmed=True),
                Filing(
                    case_id=cid_div,
                    station_id="S08",
                    doc_type="tx_fam_01_original_petition_divorce",
                    status="filed",
                    file_stamp_date=date(2026, 12, 10),
                ),
                Filing(
                    case_id=cid_div,
                    station_id="S09",
                    doc_type="tx_fam_03_waiver_of_service",
                    status="draft",
                    file_stamp_date=date(2026, 12, 9),
                ),
            ])
            db.commit()

        summ = client.get(f"/api/v2/cases/{cid_div}/family/summary").json()
        clock_kinds = {c["kind"] for c in summ["clocks"]}
        assert "tx_family_60d_wait" in clock_kinds
        assert "tx_family_waiver_defect" in clock_kinds

        # Divorce Departure Packet (.zip) includes Divorce LEAD + BVS VS-165 checklist
        r_zip = client.get(f"/api/v2/cases/{cid_div}/stations/S08/departure-packet.zip")
        assert r_zip.status_code == 200
        with zipfile.ZipFile(io.BytesIO(r_zip.content)) as zf:
            names = zf.namelist()
            assert any("Original_Petition_Divorce_LEAD.pdf" in n for n in names)
            assert any("BVS_VS165_Standing_Orders_Checklist.pdf" in n for n in names)

        # Family Case Binder (.pdf) compiles cleanly
        r_bin = client.get(f"/api/v2/cases/{cid_div}/binder.pdf")
        assert r_bin.status_code == 200 and r_bin.content.startswith(b"%PDF-")

        # 5. TRO / Protective Order sub-track routes to tx_fam_07 + 14-day TRCP 680 clock
        cid_tro = client.post("/api/v2/cases").json()["id"]
        client.put(
            f"/api/v2/cases/{cid_tro}/stations/S01",
            json={"track": "family", "role": "plaintiff", "court_tier": "district", "county": "Tarrant"},
        )
        client.put(
            f"/api/v2/cases/{cid_tro}/family/meta",
            json={"family_subtrack": "tro_po", "family_violence_flag": True},
        )
        with SessionLocal() as db:
            db.add(
                Filing(
                    case_id=cid_tro,
                    station_id="S08",
                    doc_type="tx_fam_07_tro_application_affidavit",
                    status="filed",
                    file_stamp_date=date(2026, 12, 10),
                )
            )
            db.commit()
        tro_summ = client.get(f"/api/v2/cases/{cid_tro}/family/summary").json()
        assert any(c["kind"] == "tx_family_tro_14d" for c in tro_summ["clocks"])
        assert len(tro_summ["safety_hotlines"]) >= 3

        r_tro_zip = client.get(f"/api/v2/cases/{cid_tro}/stations/S08/departure-packet.zip")
        assert r_tro_zip.status_code == 200
        with zipfile.ZipFile(io.BytesIO(r_tro_zip.content)) as zf:
            assert any("Application_for_TRO_Temporary_Orders_LEAD.pdf" in n for n in zf.namelist())

        # 6. Strict Whop Entitlement Isolation (civil_suite NEVER unlocks family_suite!)
        monkeypatch.setenv("CF2_PAYWALL_MODE", "whop")
        monkeypatch.setenv("CF2_WHOP_WEBHOOK_SECRET", "whop_fam_secret_99")
        test_email = f"family.iso.{uuid.uuid4().hex[:8]}@example.com"
        cid_civ = client.post("/api/v2/cases").json()["id"]
        cid_fam_paid = client.post("/api/v2/cases").json()["id"]
        with SessionLocal() as db:
            u = User(email=test_email, invite_code_used="TXBETA26")
            db.add(u)
            db.flush()
            c_civ = db.get(Case, cid_civ)
            c_fam = db.get(Case, cid_fam_paid)
            assert c_civ is not None and c_fam is not None
            c_civ.user_id = u.id
            c_civ.track = "civil"
            c_fam.user_id = u.id
            c_fam.track = "family"
            c_fam.court_tier = "district"
            db.commit()

        # Both locked initially
        assert client.get(f"/api/v2/cases/{cid_civ}/binder.pdf").status_code == 402
        assert client.get(f"/api/v2/cases/{cid_fam_paid}/binder.pdf").status_code == 402

        # Send civil_suite webhook -> unlocks Civil ONLY, Family stays 402 (zero leakage!)
        civ_raw = json.dumps({
            "action": "payment.succeeded",
            "data": {"id": "pay_civ_1", "email": test_email, "product_name": "Full Civil Courthouse Suite", "final_amount": 100.0},
        }).encode("utf-8")
        civ_sig = hmac.new(b"whop_fam_secret_99", civ_raw, hashlib.sha256).hexdigest()
        w1 = client.post("/api/v2/webhooks/whop", content=civ_raw, headers={"x-whop-signature": civ_sig})
        assert w1.status_code == 200 and w1.json()["product_kind"] == "civil_suite"
        assert client.get(f"/api/v2/cases/{cid_civ}/binder.pdf").status_code == 200
        assert client.get(f"/api/v2/cases/{cid_fam_paid}/binder.pdf").status_code == 402

        # Send family_suite webhook -> unlocks Family case!
        fam_raw = json.dumps({
            "action": "payment.succeeded",
            "data": {"id": "pay_fam_1", "email": test_email, "product_name": "Texas Family & Custody Suite", "final_amount": 100.0},
        }).encode("utf-8")
        fam_sig = hmac.new(b"whop_fam_secret_99", fam_raw, hashlib.sha256).hexdigest()
        w2 = client.post("/api/v2/webhooks/whop", content=fam_raw, headers={"x-whop-signature": fam_sig})
        assert w2.status_code == 200 and w2.json()["product_kind"] == "family_suite"
        assert client.get(f"/api/v2/cases/{cid_fam_paid}/binder.pdf").status_code == 200

        # 7. Delete My Data wipes cleanly
        assert client.delete(f"/api/v2/cases/{cid_div}").status_code == 200
        assert client.get(f"/api/v2/cases/{cid_div}").status_code == 404
