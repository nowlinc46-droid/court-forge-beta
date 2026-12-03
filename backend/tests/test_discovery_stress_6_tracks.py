"""Adversarial 6-Track End-to-End Discovery Stress Suite.

Pushes the outer edge of every proceeding track (Civil Defense, Civil Plaintiff,
Business/Commercial, Family Law, Criminal Defense, Administrative/Other) across
all 4 jurisdictions (TX, CA, FED, US Universal) using real multi-format discovery packs.
"""
from __future__ import annotations

import hashlib
import io
from pathlib import Path
import zipfile

import pymupdf as fitz
from docx import Document
from fastapi.testclient import TestClient
import pytest

from scripts.generate_discovery_packs import generate_all_packs


@pytest.fixture()
def stress_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "stress_courtforge.db"
    vault_dir = tmp_path / "vault"
    packs_dir = tmp_path / "packs"
    packs = generate_all_packs(packs_dir)

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("LOCAL_STORAGE_DIR", str(vault_dir))

    from app import config
    from app.db import database

    config.settings.database_url = f"sqlite:///{db_file.as_posix()}"
    config.settings.local_storage_dir = str(vault_dir)
    database.engine = database.build_engine(config.settings.database_url)
    database.SessionLocal.configure(bind=database.engine)

    from app.main import app

    with TestClient(app) as client:
        yield client, packs


def _upload_file(client: TestClient, cid: str, path: Path, tamper_hash: bool = False) -> dict:
    raw = path.read_bytes()
    sha = ("0" * 64) if tamper_hash else hashlib.sha256(raw).hexdigest()
    res = client.post(
        f"/api/cases/{cid}/evidence",
        files={"file": (path.name, raw, "application/octet-stream")},
        data={"sha256_client": sha, "event_date": "2026-02-01"},
    )
    assert res.status_code == 201, res.text
    return res.json()


def _assert_binder_and_zip(client: TestClient, cid: str, template_id: str, expected_exhibits: int) -> tuple[str, list[str]]:
    br = client.post(f"/api/cases/{cid}/binder/pdf")
    assert br.status_code == 200
    assert int(br.headers["x-courtforge-binder-links"]) == expected_exhibits
    pdf = fitz.open(stream=br.content, filetype="pdf")
    cover_text = pdf[0].get_text("text")
    goto_links = [lk for lk in pdf[1].get_links() if lk.get("kind") == fitz.LINK_GOTO]
    assert len(goto_links) == expected_exhibits
    for lk in goto_links:
        assert 6 <= lk["page"] < len(pdf)
    pdf.close()

    zr = client.post(
        f"/api/cases/{cid}/efile/envelope.zip",
        json={"template_id": template_id, "include_spanish_summary": True},
    )
    assert zr.status_code == 200
    with zipfile.ZipFile(io.BytesIO(zr.content), "r") as zf:
        names = zf.namelist()
        assert "00_UPLOAD_ORDER_AND_PREFLIGHT.txt" in names
        assert any(n.startswith("01_LEAD_") and n.endswith(".docx") for n in names)
        assert any(n.startswith("02_BINDER_") and n.endswith(".pdf") for n in names)
    return cover_text, names


def test_track_1_civil_defense_tx_pii_landscape_and_weekend_roll(stress_env):
    client, packs = stress_env
    cid = client.get("/api/cases/default").json()["id"]

    # Saturday 2026-11-21 + 14 days = Saturday 2026-12-05 -> MUST roll to Monday Dec 7, 2026 under TRCP 4!
    case = client.patch(
        f"/api/cases/{cid}",
        json={
            "proceeding_type": "civil_defense",
            "jurisdiction_id": "tx_trcp",
            "case_number": "TX-CD-2026-01",
            "plaintiff_name": "Harborview Collections LLC",
            "defendant_name": "Morgan Ellis",
            "court_name": "Justice Court Precinct 1, Travis County, TX",
            "served_date_iso": "2026-11-21",
        },
    ).json()
    ans_dl = [d for d in case["truth"]["deadlines"] if d["id"] == "original_answer"][0]
    assert ans_dl["due_date_iso"] == "2026-12-07"
    assert ans_dl["adjusted_for_weekend"] is True
    assert "weekend→next court day" in ans_dl["display_label"]

    uploaded = [_upload_file(client, cid, p) for p in packs["01_civil_defense_tx"]]
    assert [u["bates_number"] for u in uploaded] == ["EX-001", "EX-002", "EX-003", "EX-004"]

    # Scan PII-trap PDF -> must detect SSN + Card, scrub both from excerpt, extract $450.00 & 2025-11-04
    scan_pii = client.post(f"/api/cases/{cid}/evidence/{uploaded[1]['id']}/scan").json()
    assert scan_pii["pii_total"] >= 2
    assert "123-45-6789" not in scan_pii["excerpt"]
    assert "4532-1122-3344-5566" not in scan_pii["excerpt"]
    assert "2025-11-04" in scan_pii["extracted_dates"]
    assert "$450.00" in scan_pii["extracted_amounts"]

    # Scan PNG photo -> must request Vision OCR gracefully
    scan_png = client.post(f"/api/cases/{cid}/evidence/{uploaded[3]['id']}/scan").json()
    assert scan_png["needs_vision_ocr"] is True

    # Preflight MUST block on SSN/Card PII + warn on Landscape & PNG visual check
    pf = client.get(f"/api/cases/{cid}/efile/preflight").json()
    codes = {i["code"] for i in pf["issues"]}
    assert pf["verdict"] == "CLERK_BLOCKED"
    assert "UNREDACTED_PII_DETECTED" in codes
    assert "LANDSCAPE_PAGE" in codes
    assert "IMAGE_VISUAL_PII_CHECK" in codes

    # Log conflict + verify BYOB brief scrubs SSN/card + compiles Binder & Envelope ZIP
    client.post(
        f"/api/cases/{cid}/conflicts",
        json={
            "category": "Cleared Payment Conflict",
            "opposing_claim": "Harborview claims no payment after Sept 2025 (SSN 123-45-6789)",
            "evidence_rebuttal": "Bank statement EX-002 confirms $450.00 cleared 2025-11-04",
            "linked_bates": "EX-002",
        },
    )
    client.post(f"/api/cases/{cid}/byob/release", json={"bot_choice": "chatgpt", "accepted": True})
    brief = client.get(f"/api/cases/{cid}/ai/redacted-brief").json()
    assert "123-45-6789" not in brief["brief_text"]
    assert brief["redactions_applied"] >= 1

    cover, _ = _assert_binder_and_zip(client, cid, "original_answer", 4)
    assert "Mon, Dec 7, 2026" in cover


def test_track_2_civil_plaintiff_ca_sha_mismatch_and_jury(stress_env):
    client, packs = stress_env
    cid = client.get("/api/cases/default").json()["id"]

    case = client.patch(
        f"/api/cases/{cid}",
        json={
            "proceeding_type": "civil_plaintiff",
            "jurisdiction_id": "ca_ccp",
            "case_number": "CA-CP-2026-02",
            "plaintiff_name": "Devon Brooks",
            "defendant_name": "Summit Auto Repair Inc.",
            "court_name": "Superior Court of California, County of Alameda",
            "served_date_iso": "2026-11-23",
            "jury_demand_filed": True,
        },
    ).json()
    assert case["proceeding_profile"]["primary_template"] == "original_petition"
    # Strict Provenance: A Plaintiff does NOT have a Defendant Answer deadline from service!
    ans_dl = [d for d in case["truth"]["deadlines"] if d["id"] == "original_answer"][0]
    assert ans_dl["due_date_iso"] is None
    assert "[NOT SOURCED" in ans_dl["display_label"]

    # Deliberately tamper client SHA-256 on 2nd exhibit -> MUST flag hash_verified=False!
    u0 = _upload_file(client, cid, packs["02_civil_plaintiff_ca"][0], tamper_hash=False)
    u1 = _upload_file(client, cid, packs["02_civil_plaintiff_ca"][1], tamper_hash=True)
    u2 = _upload_file(client, cid, packs["02_civil_plaintiff_ca"][2], tamper_hash=False)
    assert u0["hash_verified"] is True
    assert u1["hash_verified"] is False
    assert u2["hash_verified"] is True

    # Original Petition .docx with Spanish summary
    dr = client.post(
        f"/api/cases/{cid}/drafts/docx",
        json={"template_id": "original_petition", "include_spanish_summary": True},
    )
    assert dr.status_code == 200
    txt = "\n".join(p.text for p in Document(io.BytesIO(dr.content)).paragraphs)
    assert "PLAINTIFF'S ORIGINAL PETITION" in txt
    assert "RESUMEN EN ESPAÑOL" in txt

    # Juror strike persistence
    seat = case["jurors"][1]
    jr = client.patch(f"/api/cases/{cid}/jurors/{seat['id']}", json={"status": "struck", "strike_type": "for_cause"})
    assert jr.status_code == 200
    assert client.get(f"/api/cases/{cid}").json()["truth"]["counts"]["jurors_struck"] == 1

    _assert_binder_and_zip(client, cid, "original_petition", 3)


def test_track_3_business_litigation_fed_encrypted_pdf_and_csv(stress_env):
    client, packs = stress_env
    cid = client.get("/api/cases/default").json()["id"]

    case = client.patch(
        f"/api/cases/{cid}",
        json={
            "proceeding_type": "business_litigation",
            "jurisdiction_id": "fed_frcp",
            "case_number": "FED-BIZ-2026-03",
            "plaintiff_name": "Northstar Logistics LLC",
            "defendant_name": "Redline Freight Systems Inc.",
            "court_name": "U.S. District Court, Western District of Texas",
            "served_date_iso": "2026-11-23",
        },
    ).json()
    assert "Entity Representation Notice" in case["proceeding_profile"]["safety_banner"]
    ans_dl = [d for d in case["truth"]["deadlines"] if d["id"] == "original_answer"][0]
    assert ans_dl["due_date_iso"] == "2026-12-14"  # 21 days FRCP 12(a)(1)(A)

    uploaded = [_upload_file(client, cid, p) for p in packs["03_business_litigation_fed"]]
    assert len(uploaded) == 4

    # Encrypted PDF MUST be handled gracefully by Scanner (no crash!) AND blocked by Preflight!
    scan_enc = client.post(f"/api/cases/{cid}/evidence/{uploaded[0]['id']}/scan").json()
    assert scan_enc["mode"] == "encrypted_pdf"

    # CSV ledger scan MUST extract both dates and dollar figures!
    scan_csv = client.post(f"/api/cases/{cid}/evidence/{uploaded[2]['id']}/scan").json()
    assert "2026-02-02" in scan_csv["extracted_dates"]
    assert "2026-02-11" in scan_csv["extracted_dates"]
    assert "$64225.00" in scan_csv["extracted_amounts"]

    pf = client.get(f"/api/cases/{cid}/efile/preflight").json()
    assert pf["verdict"] == "CLERK_BLOCKED"
    assert "ENCRYPTED_PDF" in [i["code"] for i in pf["issues"]]

    # Summary Judgment Ripeness Gate transitions from BLOCKED -> AVAILABLE
    rp_before = {a["id"]: a["status"] for a in case["truth"]["ripeness_actions"]}
    assert rp_before["summary_judgment"] == "BLOCKED"
    unlocked = client.patch(f"/api/cases/{cid}", json={"answer_filed": True, "discovery_open": True}).json()
    rp_after = {a["id"]: a["status"] for a in unlocked["truth"]["ripeness_actions"]}
    assert rp_after["summary_judgment"] == "AVAILABLE"

    # Binder & Envelope ZIP MUST compile cleanly without crashing on the encrypted PDF!
    _assert_binder_and_zip(client, cid, "original_answer", 4)


def test_track_4_family_law_tx_dob_account_pii_and_timeline_approval(stress_env):
    client, packs = stress_env
    cid = client.get("/api/cases/default").json()["id"]

    case = client.patch(
        f"/api/cases/{cid}",
        json={
            "proceeding_type": "family",
            "jurisdiction_id": "tx_trcp",
            "case_number": "TX-FAM-2026-04",
            "plaintiff_name": "Avery Chen",
            "defendant_name": "Jordan Chen",
            "court_name": "District Court, Family Division",
            "served_date_iso": "2026-11-23",
        },
    ).json()
    assert case["proceeding_profile"]["strict_minor_privacy"] is True
    assert case["proceeding_profile"]["party_a_label"] == "Petitioner"
    assert case["proceeding_profile"]["party_b_label"] == "Respondent"

    uploaded = [_upload_file(client, cid, p) for p in packs["04_family_law_tx"]]
    scan_fin = client.post(f"/api/cases/{cid}/evidence/{uploaded[0]['id']}/scan").json()
    assert scan_fin["pii_total"] >= 2  # Child DOB + Checking Account No
    assert "04/12/2019" not in scan_fin["excerpt"]
    assert "9988776655" not in scan_fin["excerpt"]

    # Approve scanned timeline proposal into live Plotted Timeline
    prop = scan_fin["suggested_timeline"]
    assert prop is not None
    tl_res = client.post(f"/api/cases/{cid}/timeline", json=prop)
    assert tl_res.status_code == 201
    assert client.get(f"/api/cases/{cid}").json()["truth"]["counts"]["timeline_events"] == 1

    # Family .docx caption uses Petitioner / Respondent
    dr = client.post(
        f"/api/cases/{cid}/drafts/docx",
        json={"template_id": "family_response", "include_spanish_summary": True},
    )
    fdoc = Document(io.BytesIO(dr.content))
    txt = "\n".join(
        [p.text for p in fdoc.paragraphs]
        + [c.text for t in fdoc.tables for row in t.rows for c in row.cells]
    )
    assert "Avery Chen, Petitioner" in txt
    assert "Jordan Chen, Respondent" in txt

    _assert_binder_and_zip(client, cid, "family_response", 3)


def test_track_5_criminal_defense_fed_image_only_pdf_and_brady(stress_env):
    client, packs = stress_env
    cid = client.get("/api/cases/default").json()["id"]

    case = client.patch(
        f"/api/cases/{cid}",
        json={
            "proceeding_type": "criminal_defense",
            "jurisdiction_id": "fed_frcp",
            "case_number": "CR-2026-0055",
            "plaintiff_name": "United States of America",
            "defendant_name": "Taylor Vance",
            "court_name": "United States District Court (Criminal Division)",
            "served_date_iso": "2026-11-23",
        },
    ).json()
    assert "5th & 6th Amendments" in case["proceeding_profile"]["safety_banner"]
    assert "Beyond a Reasonable Doubt" in case["proceeding_profile"]["burden_of_proof"]
    # Criminal track MUST NOT fabricate a civil answer day-count clock!
    ans_dl = [d for d in case["truth"]["deadlines"] if d["id"] == "original_answer"][0]
    assert ans_dl["due_date_iso"] is None
    assert "[NOT SOURCED" in ans_dl["display_label"]

    uploaded = [_upload_file(client, cid, p) for p in packs["05_criminal_defense_fed"]]
    # Image-only PDF MUST trigger NON_SEARCHABLE_PDF warning & needs_vision_ocr=True!
    scan_img_pdf = client.post(f"/api/cases/{cid}/evidence/{uploaded[2]['id']}/scan").json()
    assert scan_img_pdf["needs_vision_ocr"] is True
    assert scan_img_pdf["mode"] == "vision_ocr_needed"

    pf = client.get(f"/api/cases/{cid}/efile/preflight").json()
    assert "NON_SEARCHABLE_PDF" in [i["code"] for i in pf["issues"]]

    # Brady Criminal Discovery .docx
    dr = client.post(
        f"/api/cases/{cid}/drafts/docx",
        json={"template_id": "criminal_discovery", "include_spanish_summary": False},
    )
    txt = "\n".join(p.text for p in Document(io.BytesIO(dr.content)).paragraphs)
    assert "Brady v. Maryland" in txt
    assert "Fifth Amendment" in txt

    _assert_binder_and_zip(client, cid, "criminal_discovery", 4)


def test_track_6_administrative_us_univ_appeal_only_option_and_consistency(stress_env):
    client, packs = stress_env
    cid = client.get("/api/cases/default").json()["id"]

    case = client.patch(
        f"/api/cases/{cid}",
        json={
            "proceeding_type": "administrative",
            "jurisdiction_id": "us_univ",
            "case_number": "ADM-77410",
            "plaintiff_name": "Casey Morales",
            "defendant_name": "State Housing & Benefits Authority",
            "court_name": "Office of Administrative Hearings",
            "judgment_entered": True,
        },
    ).json()
    assert case["proceeding_profile"]["party_a_label"] == "Claimant / Appellant"
    assert case["proceeding_profile"]["party_b_label"] == "Agency / Respondent"
    rp = {a["id"]: a["status"] for a in case["truth"]["ripeness_actions"]}
    assert rp["notice_of_appeal"] == "ONLY OPTION"
    assert case["truth"]["consistency"]["passed"] is True

    uploaded = [_upload_file(client, cid, p) for p in packs["06_administrative_us_univ"]]
    scan_det = client.post(f"/api/cases/{cid}/evidence/{uploaded[0]['id']}/scan").json()
    assert "2026-03-10" in scan_det["extracted_dates"]
    assert "$1,120.00" in scan_det["extracted_amounts"]

    _assert_binder_and_zip(client, cid, "exhibit_list", 3)
