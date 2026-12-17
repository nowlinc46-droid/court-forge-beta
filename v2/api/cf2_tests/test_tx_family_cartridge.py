"""Regression tests for Phase 1 — Texas Family & Custody Cartridge."""
from __future__ import annotations

import io
import zipfile
from datetime import date

import pytest
from fastapi.testclient import TestClient

from cf2.cartridges import tx_family
from cf2.main import app
from cf2.models import Case, Filing


def test_minor_initials_and_redaction_trcp_21c():
    assert tx_family.minor_initials("Alice Baker") == "A.B."
    assert tx_family.minor_initials("John Michael Doe") == "J.M.D."
    assert tx_family.minor_initials("A.B.") == "A.B."

    redacted, count = tx_family.redact_minor_names(
        "Petitioner seeks primary custody of Alice Baker and Samuel Baker.",
        ["Alice Baker", "Samuel Baker"],
    )
    assert count == 2
    assert "Alice Baker" not in redacted
    assert "Samuel Baker" not in redacted
    assert "A.B." in redacted and "S.B." in redacted


def test_guideline_child_support_math():
    res1 = tx_family.compute_guideline_support(5000.0, 1)
    assert res1["rate_pct"] == 20.0
    assert res1["estimated_monthly_support"] == 1000.0
    assert res1["cap_applied"] is False

    res2 = tx_family.compute_guideline_support(15000.0, 2)
    assert res2["rate_pct"] == 25.0
    assert res2["cap_applied"] is True
    assert res2["capped_resources"] == tx_family.STATUTORY_NET_RESOURCES_CAP
    assert res2["estimated_monthly_support"] == round(tx_family.STATUTORY_NET_RESOURCES_CAP * 0.25, 2)


def test_family_clocks_and_waiver_trap_guard():
    case = Case(
        id="fam_test_1",
        jurisdiction="TX",
        track="family",
        family_subtrack="divorce",
        family_meta={"has_children": True, "family_violence_flag": False},
    )
    filings = [
        Filing(
            case_id="fam_test_1",
            station_id="S08",
            doc_type="tx_fam_01_original_petition_divorce",
            status="filed",
            file_stamp_date=date(2026, 3, 2),
        ),
        Filing(
            case_id="fam_test_1",
            station_id="S09",
            doc_type="tx_fam_03_waiver_of_service",
            status="draft",
            file_stamp_date=date(2026, 3, 1),  # Signed BEFORE Petition filing -> § 6.4035 defect!
        ),
        Filing(
            case_id="fam_test_1",
            station_id="S10",
            doc_type="tx_fam_04_respondents_original_answer_family",
            status="filed",
            file_stamp_date=date(2026, 3, 23),
        ),
    ]
    clocks = tx_family.compute_family_clocks(case, filings, [])
    kinds = {c["kind"]: c for c in clocks}
    assert "tx_family_60d_wait" in kinds
    assert kinds["tx_family_60d_wait"]["due_date"] == "2026-05-01"
    assert "tx_family_waiver_defect" in kinds
    assert kinds["tx_family_waiver_defect"]["severity"] == "defect"
    assert "tx_family_initial_disclosures" in kinds
    assert kinds["tx_family_initial_disclosures"]["due_date"] == "2026-04-22"


def test_family_env_gate_and_jp_block_and_departure_zip(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")

    with TestClient(app) as client:
        # 1. When CF2_ENABLED_TRACKS=civil (Render Beta mode), family track is rejected with 422
        monkeypatch.setenv("CF2_ENABLED_TRACKS", "civil")
        j_res = client.get("/api/v2/jurisdictions")
        assert j_res.status_code == 200
        assert j_res.json()["tracks"] == ["civil"]

        c_res = client.post("/api/v2/cases")
        assert c_res.status_code == 201
        cid = c_res.json()["id"]

        blocked = client.put(f"/api/v2/cases/{cid}/stations/S01", json={"track": "family"})
        assert blocked.status_code == 422

        # 2. When CF2_ENABLED_TRACKS=civil,family (local dev), family track works & blocks JP
        monkeypatch.setenv("CF2_ENABLED_TRACKS", "civil,family")
        ok_fam = client.put(
            f"/api/v2/cases/{cid}/stations/S01",
            json={
                "track": "family",
                "family_subtrack": "divorce",
                "role": "plaintiff",
                "county": "Travis",
                "family_meta": {"has_children": True, "minor_initials": ["A.B."], "residency_confirmed": True},
                "unlock_prep": True,
            },
        )
        assert ok_fam.status_code == 200
        data = ok_fam.json()
        assert data["track"] == "family"
        assert data["court_tier"] == "district"

        # JP is strictly blocked on Family cases (Tex. Gov't Code § 27.031(b))
        jp_block = client.put(f"/api/v2/cases/{cid}/stations/S01", json={"court_tier": "jp"})
        assert jp_block.status_code == 422
        assert "27.031" in jp_block.json()["detail"]

        # 3. Departure Packet .zip contains TX Family Step Card + ordered editable Family PDFs
        z_res = client.get(f"/api/v2/cases/{cid}/stations/S08/departure-packet.zip")
        assert z_res.status_code == 200
        assert z_res.headers["content-type"] == "application/zip"
        with zipfile.ZipFile(io.BytesIO(z_res.content), "r") as zf:
            names = zf.namelist()
            assert "00_STEP_CARD_TX_Family_eFileTexas.pdf" in names
            assert "01_Original_Petition_Divorce_LEAD.pdf" in names
            assert "02_Civil_Case_Information_Sheet_TRCP78a.pdf" in names
            assert "04_BVS_VS165_Standing_Orders_Checklist.pdf" in names
            assert "05_Waiver_of_Service_POST_FILING_ONLY_6_4035.pdf" in names


def test_minor_candidate_extraction_family_summary_and_binder(monkeypatch: pytest.MonkeyPatch):
    import fitz

    raw, inits = tx_family.extract_minor_name_candidates(
        "We have two minor children: our daughter Alice Baker and our son Samuel Baker."
    )
    assert "Alice Baker" in raw and "Samuel Baker" in raw
    assert inits == ["A.B.", "S.B."]

    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_ENABLED_TRACKS", "civil,family")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "off")

    with TestClient(app) as client:
        cid = client.post("/api/v2/cases").json()["id"]
        client.put(
            f"/api/v2/cases/{cid}/stations/S01",
            json={
                "track": "family",
                "family_subtrack": "divorce",
                "role": "plaintiff",
                "county": "Travis",
                "family_meta": {
                    "has_children": True,
                    "minor_initials": ["A.B.", "S.B."],
                    "num_children": 2,
                    "net_monthly_resources": 6000.0,
                    "residency_confirmed": True,
                },
                "unlock_prep": True,
            },
        )
        # Verify GET /family/summary returns § 154.125 guideline support math + SPO reference
        s_res = client.get(f"/api/v2/cases/{cid}/family/summary")
        assert s_res.status_code == 200
        sdata = s_res.json()
        assert sdata["track"] == "family"
        assert sdata["guideline_support"]["rate_pct"] == 25.0
        assert sdata["guideline_support"]["estimated_monthly_support"] == 1500.0
        assert "153.312" in sdata["spo_reference"]["rule_cite"]

        # Verify GET /truth returns 200 on Family cases (no NameError in compute_all_deadlines)
        t_res = client.get(f"/api/v2/cases/{cid}/truth")
        assert t_res.status_code == 200

        # Verify Family Trial-Ready Binder compiles with Family banner & caption
        b_res = client.get(f"/api/v2/cases/{cid}/binder.pdf")
        assert b_res.status_code == 200
        doc = fitz.open(stream=b_res.content, filetype="pdf")
        cover_txt = doc[0].get_text()
        assert "FAMILY & CUSTODY CASE BINDER" in cover_txt
        assert "In the Matter of the Marriage of" in cover_txt
        assert "A.B., S.B." in cover_txt
        doc.close()
