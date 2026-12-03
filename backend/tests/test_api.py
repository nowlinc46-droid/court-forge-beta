"""End-to-end backend tests for CourtForge Online (Pro Se Edition v1 — Clean Blank Discovery Mode)."""
from __future__ import annotations

import hashlib
import io
import zipfile
from pathlib import Path

import pymupdf as fitz
from docx import Document
from fastapi.testclient import TestClient
import pytest


def _make_sample_pdf(text: str) -> bytes:
    doc = fitz.open()
    p = doc.new_page()
    p.insert_text(fitz.Point(72, 72), text)
    raw = doc.tobytes()
    doc.close()
    return raw


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_courtforge.db"
    vault_dir = tmp_path / "vault"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("LOCAL_STORAGE_DIR", str(vault_dir))

    from app import config
    from app.db import database

    config.settings.database_url = f"sqlite:///{db_file.as_posix()}"
    config.settings.local_storage_dir = str(vault_dir)
    database.engine = database.build_engine(config.settings.database_url)
    database.SessionLocal.configure(bind=database.engine)

    from app.main import app

    with TestClient(app) as c:
        yield c


def test_health_and_four_cartridges(client: TestClient):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["edition"] == "pro-se-v1"

    rc = client.get("/api/cartridges")
    assert rc.status_code == 200
    ids = [c["id"] for c in rc.json()]
    assert ids == ["tx_trcp", "fed_frcp", "ca_ccp", "us_univ"]

    univ = [c for c in rc.json() if c["id"] == "us_univ"][0]
    assert "[NOT SOURCED" in univ["rules"]["answer_deadline"]["citation"]


def test_default_workspace_starts_clean_blank(client: TestClient):
    r = client.get("/api/cases/default")
    assert r.status_code == 200
    data = r.json()
    assert data["case_number"] == "PRO-SE-001"
    assert len(data["evidence_items"]) == 0
    assert len(data["conflicts"]) == 0
    assert len(data["timeline_events"]) == 0
    assert len(data["jurors"]) == 6
    assert 40 <= data["readiness"]["score"] <= 90
    assert data["truth"]["counts"]["evidence_sealed"] == 0
    assert data["truth"]["counts"]["conflicts_summary_line"] == "0 conflicts logged"
    assert data["truth"]["consistency"]["passed"] is True
    assert data["truth"]["consistency"]["checks_run"] == 8


def test_file_by_file_discovery_upload_delete_and_reset(client: TestClient):
    case = client.get("/api/cases/default").json()
    cid = case["id"]

    # First real discovery file MUST become EX-001
    pdf1 = _make_sample_pdf("Signed Lease Agreement Page 1")
    sha1 = hashlib.sha256(pdf1).hexdigest()
    r1 = client.post(
        f"/api/cases/{cid}/evidence",
        files={"file": ("Signed_Lease.pdf", pdf1, "application/pdf")},
        data={"sha256_client": sha1, "event_date": "2026-01-10"},
    )
    assert r1.status_code == 201
    ev1 = r1.json()
    assert ev1["bates_number"] == "EX-001"
    assert ev1["sha256_server"] == sha1
    assert ev1["hash_verified"] is True

    # Second real discovery file MUST become EX-002
    pdf2 = _make_sample_pdf("Certified Repair Notice")
    r2 = client.post(
        f"/api/cases/{cid}/evidence",
        files={"file": ("Certified_Notice.pdf", pdf2, "application/pdf")},
        data={"sha256_client": hashlib.sha256(pdf2).hexdigest()},
    )
    assert r2.status_code == 201
    assert r2.json()["bates_number"] == "EX-002"

    # Delete EX-001 individually
    d1 = client.delete(f"/api/cases/{cid}/evidence/{ev1['id']}")
    assert d1.status_code == 200
    assert d1.json()["truth"]["counts"]["evidence_sealed"] == 1

    # Reset workspace back to 0 exhibits
    rst = client.post(f"/api/cases/{cid}/reset-blank")
    assert rst.status_code == 200
    assert rst.json()["truth"]["counts"]["evidence_sealed"] == 0


def test_docx_and_clickable_bates_pdf_with_embedded_discovery(client: TestClient):
    case = client.get("/api/cases/default").json()
    cid = case["id"]

    # Upload 2 real PDFs and log 1 conflict
    for fname, txt in [("Lease.pdf", "Lease terms page"), ("Receipt.pdf", "Payment cleared")]:
        raw = _make_sample_pdf(txt)
        assert client.post(
            f"/api/cases/{cid}/evidence",
            files={"file": (fname, raw, "application/pdf")},
            data={"sha256_client": hashlib.sha256(raw).hexdigest()},
        ).status_code == 201

    assert client.post(
        f"/api/cases/{cid}/conflicts",
        json={
            "category": "Payment Conflict",
            "opposing_claim": "Claims rent unpaid",
            "evidence_rebuttal": "Cleared payment receipt in EX-002",
            "linked_bates": "EX-002",
        },
    ).status_code == 201

    dr = client.post(
        f"/api/cases/{cid}/drafts/docx",
        json={"template_id": "original_answer", "include_spanish_summary": True},
    )
    assert dr.status_code == 200
    doc = Document(io.BytesIO(dr.content))
    full_text = "\n".join(p.text for p in doc.paragraphs)
    assert "DRAFT — NOT FILED" in full_text
    assert "1 conflict logged" in full_text
    assert "RESUMEN EN ESPAÑOL" in full_text

    br = client.post(f"/api/cases/{cid}/binder/pdf")
    assert br.status_code == 200
    assert int(br.headers["x-courtforge-binder-links"]) == 2
    pdf = fitz.open(stream=br.content, filetype="pdf")
    # 6 front pages (Cover, Index, Timeline, Conflicts/Claims, Authorities, Manifest) + 2*(1 divider + 1 real PDF page) = 10 pages
    assert len(pdf) == 10
    goto_links = [lk for lk in pdf[1].get_links() if lk.get("kind") == fitz.LINK_GOTO]
    assert len(goto_links) == 2
    toc = pdf.get_toc()
    assert len(toc) >= 8
    pdf.close()


def test_efile_preflight_pii_shield_envelope_zip_and_receipt(client: TestClient):
    case = client.get("/api/cases/default").json()
    cid = case["id"]

    # Fill valid caption names first so only our SSN upload triggers a BLOCKER
    client.patch(
        f"/api/cases/{cid}",
        json={"plaintiff_name": "Acme LLC", "defendant_name": "Alex Doe", "court_name": "County Civil Court"},
    )

    pii_bytes = _make_sample_pdf("Tenant Application Copy SSN 123-45-6789")
    up = client.post(
        f"/api/cases/{cid}/evidence",
        files={"file": ("Application_With_SSN.pdf", pii_bytes, "application/pdf")},
        data={"sha256_client": hashlib.sha256(pii_bytes).hexdigest()},
    )
    assert up.status_code == 201

    pf = client.get(f"/api/cases/{cid}/efile/preflight").json()
    assert pf["verdict"] == "CLERK_BLOCKED"
    assert pf["total_pii_hits"] >= 1
    assert "UNREDACTED_PII_DETECTED" in [i["code"] for i in pf["issues"]]

    zr = client.post(
        f"/api/cases/{cid}/efile/envelope.zip",
        json={"template_id": "original_answer", "include_spanish_summary": True},
    )
    assert zr.status_code == 200
    with zipfile.ZipFile(io.BytesIO(zr.content), "r") as zf:
        names = zf.namelist()
        assert "00_UPLOAD_ORDER_AND_PREFLIGHT.txt" in names
        assert "00_REDACTION_LOG.txt" in names
        assert any(n.startswith("01_LEAD_") and n.endswith(".docx") for n in names)
        assert any(n.startswith("02_BINDER_") and n.endswith(".pdf") for n in names)
        assert any(n.startswith("03_EXHIBITS/REDACTED_FOR_FILING_EX-001_") for n in names)

    rr = client.post(
        f"/api/cases/{cid}/efile/receipts",
        json={
            "filing_title": "Defendant's Original Answer",
            "portal_name": "eFileTexas.gov",
            "envelope_number": "ENV-99887766",
            "milestone_flag": "answer_filed",
            "notes": "Submitted via Odyssey portal",
        },
    )
    assert rr.status_code == 201
    refreshed = client.get(f"/api/cases/{cid}").json()
    assert refreshed["answer_filed"] is True
    assert len(refreshed["filing_receipts"]) == 1


def test_single_source_deadlines_calendar_dates_and_consistency_gate(client: TestClient):
    case = client.get("/api/cases/default").json()
    cid = case["id"]

    expected = [
        ("tx_trcp", "2026-12-07", "Mon, Dec 7, 2026"),
        ("fed_frcp", "2026-12-14", "Mon, Dec 14, 2026"),
        ("ca_ccp", "2026-12-23", "Wed, Dec 23, 2026"),
        ("us_univ", None, "[NOT SOURCED — verify Court / Agency Notice]"),
    ]
    for juris, exp_iso, exp_disp in expected:
        d = client.patch(
            f"/api/cases/{cid}",
            json={"jurisdiction_id": juris, "served_date_iso": "2026-11-23", "answer_filed": False},
        ).json()
        truth = d["truth"]
        assert truth["consistency"]["passed"] is True
        ans_dl = [dl for dl in truth["deadlines"] if dl["id"] == "original_answer"][0]
        assert ans_dl["due_date_iso"] == exp_iso
        assert ans_dl["due_date_display"] == exp_disp
        assert exp_disp in ans_dl["display_label"]
        ans_act = [a for a in truth["ripeness_actions"] if a["id"] == "original_answer"][0]
        assert ans_dl["display_label"] in ans_act["reason"]

    # Confirm CourtListener search responds cleanly
    r_empty = client.get("/api/law-library/search?q=a&jurisdiction=tx_trcp")
    assert r_empty.status_code == 200
    assert r_empty.json()["status"] == "empty_query"


def test_all_six_proceedings_and_hybrid_ai_helpers(client: TestClient):
    procs = client.get("/api/proceedings").json()
    assert [p["id"] for p in procs] == [
        "civil_defense",
        "civil_plaintiff",
        "business_litigation",
        "family",
        "criminal_defense",
        "administrative",
    ]

    case = client.get("/api/cases/default").json()
    cid = case["id"]

    # Switch to Criminal Defense -> verify 5th/6th Amendment guardrail & Brady discovery .docx
    crim = client.patch(f"/api/cases/{cid}", json={"proceeding_type": "criminal_defense"}).json()
    assert crim["proceeding_profile"]["party_a_label"] == "State / People / United States"
    assert "5th & 6th Amendments" in crim["proceeding_profile"]["safety_banner"]
    assert crim["truth"]["consistency"]["passed"] is True

    dr = client.post(
        f"/api/cases/{cid}/drafts/docx",
        json={"template_id": "criminal_discovery", "include_spanish_summary": False},
    )
    assert dr.status_code == 200
    doc = Document(io.BytesIO(dr.content))
    txt = "\n".join(
        [p.text for p in doc.paragraphs]
        + [c.text for t in doc.tables for row in t.rows for c in row.cells]
    )
    assert "Brady v. Maryland" in txt
    assert "State / People / United States" in txt

    # Switch to Family Law -> verify Petitioner/Respondent & minor privacy shield
    fam = client.patch(f"/api/cases/{cid}", json={"proceeding_type": "family"}).json()
    assert fam["proceeding_profile"]["party_a_label"] == "Petitioner"
    assert fam["proceeding_profile"]["strict_minor_privacy"] is True

    # Upload real PDF with date, dollar amount & SSN -> verify Hybrid Exhibit Scanner + Redacted BYOB Brief
    pdf_raw = _make_sample_pdf("Invoice dated 2026-02-14 for $1,450.00 contact SSN 123-45-6789")
    ev = client.post(
        f"/api/cases/{cid}/evidence",
        files={"file": ("Repair_Invoice.pdf", pdf_raw, "application/pdf")},
        data={"sha256_client": hashlib.sha256(pdf_raw).hexdigest()},
    ).json()

    scan = client.post(f"/api/cases/{cid}/evidence/{ev['id']}/scan").json()
    assert "2026-02-14" in scan["extracted_dates"]
    assert "$1,450.00" in scan["extracted_amounts"]
    assert scan["pii_total"] >= 1
    assert "123-45-6789" not in scan["excerpt"]
    assert scan["suggested_timeline"]["event_date"] == "2026-02-14"

    # Log conflict with SSN to prove BYOB Brief scrubs it completely
    client.post(
        f"/api/cases/{cid}/conflicts",
        json={
            "category": "Billing",
            "opposing_claim": "Claims SSN 123-45-6789 owed $1,450.00",
            "evidence_rebuttal": "Paid in full",
            "linked_bates": ev["bates_number"],
        },
    )
    # Accept BYOB Liability Release before unlocking the One-Way Harness
    rel = client.post(
        f"/api/cases/{cid}/byob/release",
        json={"bot_choice": "claude", "accepted": True, "release_version": "BYOB-RELEASE-v1.0"},
    )
    assert rel.status_code == 200
    assert rel.json()["byob_release_accepted"] is True

    brief = client.get(f"/api/cases/{cid}/ai/redacted-brief").json()
    assert "123-45-6789" not in brief["brief_text"]
    assert brief["redactions_applied"] >= 1
    assert brief["truth_hash"] in brief["brief_text"]
    assert "RESPONSIBILITY & LIABILITY NOTICE" in brief["brief_text"]

    audit = client.get(f"/api/cases/{cid}/ai/audit").json()
    assert audit["gap_count"] >= 1


def test_sprint_2_5_and_sprint_3_hardening_and_autoread(client: TestClient):
    case = client.get("/api/cases/default").json()
    cid = case["id"]

    # 1. Dangling exhibit reference on Conflict MUST be rejected with HTTP 422!
    bad_cf = client.post(
        f"/api/cases/{cid}/conflicts",
        json={
            "category": "Dangling Test",
            "opposing_claim": "Claims X",
            "evidence_rebuttal": "Rebutted by nonexistent EX-001",
            "linked_bates": "EX-001",
        },
    )
    assert bad_cf.status_code == 422

    # 2. Empty binder compile MUST NOT increment binders_compiled_this_month AND must return SHA-256!
    before_empty = client.get(f"/api/cases/{cid}").json()
    empty_b = client.post(f"/api/cases/{cid}/binder/pdf")
    assert empty_b.status_code == 200
    assert len(empty_b.headers["x-courtforge-binder-sha256"]) == 64
    after_empty = client.get(f"/api/cases/{cid}").json()
    assert after_empty["binders_compiled_this_month"] == 0
    assert (
        after_empty["truth"]["counts"]["free_binders_remaining"]
        == before_empty["truth"]["counts"]["free_binders_remaining"]
    )

    # 3. Jurisdiction-aware PII privacy_rule on BYOB brief (CA -> Cal. R. Ct. 1.201)
    client.patch(f"/api/cases/{cid}", json={"jurisdiction_id": "ca_ccp"})
    client.post(f"/api/cases/{cid}/byob/release", json={"bot_choice": "chatgpt", "accepted": True})
    ca_brief = client.get(f"/api/cases/{cid}/ai/redacted-brief").json()
    assert "Cal. R. Ct. 1.201" in ca_brief["privacy_rule"]

    # 4. U.S. Court Holiday Rolling: 2026-12-11 + 14 days (TX) = Fri 2026-12-25 (Christmas) -> rolls to Mon 2026-12-28!
    hol_case = client.patch(
        f"/api/cases/{cid}",
        json={"jurisdiction_id": "tx_trcp", "served_date_iso": "2026-12-11"},
    ).json()
    hol_dl = [d for d in hol_case["truth"]["deadlines"] if d["id"] == "original_answer"][0]
    assert hol_dl["due_date_iso"] == "2026-12-28"
    assert "Christmas Day" in hol_dl["display_label"]

    # 5. One-shot Auto-Read Intake (/evidence/intake) + Exact SHA-256 Duplicate Guard (409)
    summons_pdf = _make_sample_pdf(
        "CAUSE NO. 2026-CV-99881\nIN THE JUSTICE COURT PRECINCT 2\nServed on 2026-12-01\nAmount claimed: $2,500.00"
    )
    sha = hashlib.sha256(summons_pdf).hexdigest()
    intake = client.post(
        f"/api/cases/{cid}/evidence/intake",
        files={"file": ("Court_Summons.pdf", summons_pdf, "application/pdf")},
        data={"sha256_client": sha},
    )
    assert intake.status_code == 201
    body = intake.json()
    assert body["evidence"]["bates_number"] == "EX-001"
    assert body["proposal"]["case_number_hint"] == "2026-CV-99881"
    assert "JUSTICE COURT" in body["proposal"]["court_hint"].upper()
    assert "2026-12-01" in body["proposal"]["extracted_dates"]
    assert "$2,500.00" in body["proposal"]["extracted_amounts"]
    assert body["proposal"]["suggested_source"] == "court_clerk"

    # Re-uploading exact same bytes MUST return HTTP 409 DUPLICATE_EXHIBIT
    dup = client.post(
        f"/api/cases/{cid}/evidence/intake",
        files={"file": ("Court_Summons_Copy.pdf", summons_pdf, "application/pdf")},
        data={"sha256_client": sha},
    )
    assert dup.status_code == 409
    assert dup.json()["detail"]["code"] == "DUPLICATE_EXHIBIT"

    # 6. Deleting an exhibit linked to a conflict cleanly detaches it so Invariant 7 stays 7/7 PASSED!
    client.post(
        f"/api/cases/{cid}/conflicts",
        json={
            "category": "Date Test",
            "opposing_claim": "Claim",
            "evidence_rebuttal": "Proof",
            "linked_bates": "EX-001",
        },
    )
    del_res = client.delete(f"/api/cases/{cid}/evidence/{body['evidence']['id']}")
    assert del_res.status_code == 200
    assert del_res.json()["truth"]["consistency"]["checks_run"] == 8
    assert del_res.json()["conflicts"][0]["linked_bates"] == ""


def test_shared_discovery_and_conflict_accept_reject_workflow(client: TestClient):
    case = client.get("/api/cases/default").json()
    cid = case["id"]

    # Drop file 1 referencing bodycam -> queues proposed Discovery item (not accepted yet)
    pdf1 = _make_sample_pdf("Incident Report dated 2026-03-04 referencing bodycam recording BC-19.")
    r1 = client.post(
        f"/api/cases/{cid}/evidence/intake",
        files={"file": ("Incident_Report.pdf", pdf1, "application/pdf")},
        data={"sha256_client": hashlib.sha256(pdf1).hexdigest()},
    )
    assert r1.status_code == 201
    c1 = r1.json()["case"]
    assert c1["truth"]["counts"]["discovery_pending"] >= 1
    assert c1["truth"]["counts"]["discovery_accepted"] == 0
    disc_id = c1["discovery_items"][0]["id"]

    # Drop file 2 with alibi/date/amount -> queues proposed Conflict (official conflicts_logged stays 0!)
    pdf2 = _make_sample_pdf("Alibi Receipt dated 2026-03-04 total $42.18 contradicts report location.")
    r2 = client.post(
        f"/api/cases/{cid}/evidence/intake",
        files={"file": ("Alibi_Receipt.pdf", pdf2, "application/pdf")},
        data={"sha256_client": hashlib.sha256(pdf2).hexdigest()},
    )
    assert r2.status_code == 201
    c2 = r2.json()["case"]
    assert c2["truth"]["counts"]["conflicts_pending"] >= 1
    assert c2["truth"]["counts"]["conflicts_logged"] == 0
    cf_id = c2["conflicts"][0]["id"]

    # Accept Discovery item -> moves to accepted
    acc_d = client.post(f"/api/cases/{cid}/discovery/{disc_id}/decide", json={"decision": "accept"}).json()
    assert acc_d["truth"]["counts"]["discovery_accepted"] == 1
    assert acc_d["truth"]["consistency"]["checks_run"] == 8

    # Accept Conflict item -> moves into official conflicts_logged == 1
    acc_c = client.post(f"/api/cases/{cid}/conflicts/{cf_id}/decide", json={"decision": "accept"}).json()
    assert acc_c["truth"]["counts"]["conflicts_logged"] == 1
    assert acc_c["truth"]["counts"]["conflicts_pending"] == 0

    # Rejecting it afterwards cleanly removes it from official count -> 0 conflicts logged
    rej_c = client.post(f"/api/cases/{cid}/conflicts/{cf_id}/decide", json={"decision": "reject"}).json()
    assert rej_c["truth"]["counts"]["conflicts_logged"] == 0
    assert rej_c["truth"]["counts"]["conflicts_summary_line"] == "0 conflicts logged"


def test_sprint_4_redacted_copy_media_toc_ics_and_archive(client: TestClient):
    case = client.get("/api/cases/default").json()
    cid = case["id"]

    # Set clean served date + caption so calendar & authorities populate cleanly
    client.patch(
        f"/api/cases/{cid}",
        json={
            "jurisdiction_id": "tx_trcp",
            "served_date_iso": "2026-11-23",
            "plaintiff_name": "Riverbend Properties LLC",
            "defendant_name": "Samira Patel",
            "court_name": "Justice Court Precinct 2",
        },
    )

    # 1. Upload PDF with SSN -> verify REDACTED_FOR_FILING copy scrubs SSN completely while vault original stays untouched
    raw_pii = _make_sample_pdf("Tenant Ledger dated 2026-02-15 SSN 987-65-4321 Balance $850.00")
    pii_sha = hashlib.sha256(raw_pii).hexdigest()
    ev_pdf = client.post(
        f"/api/cases/{cid}/evidence",
        files={"file": ("Ledger_With_SSN.pdf", raw_pii, "application/pdf")},
        data={"sha256_client": pii_sha, "event_date": "2026-02-15"},
    ).json()
    assert ev_pdf["bates_number"] == "EX-001"

    # Add a timeline event linked to EX-001
    assert client.post(
        f"/api/cases/{cid}/timeline",
        json={
            "event_date": "2026-02-15",
            "title": "Tenant Ledger Issued",
            "description": "Statement of $850.00 balance.",
            "linked_bates": "EX-001",
        },
    ).status_code == 201

    # 2. Upload small audio evidence (.mp3) + zero-storage large video receipt (>25MB) via /evidence/media-manifest
    fake_mp3 = b"ID3\x03\x00\x00\x00\x00\x00\x10voicemail-audio-bytes-12345"
    ev_mp3 = client.post(
        f"/api/cases/{cid}/evidence/intake",
        files={"file": ("Landlord_Voicemail.mp3", fake_mp3, "audio/mpeg")},
        data={"sha256_client": hashlib.sha256(fake_mp3).hexdigest()},
    )
    assert ev_mp3.status_code == 201
    assert ev_mp3.json()["evidence"]["mime_type"] == "audio/mpeg"
    assert ev_mp3.json()["evidence"]["binder_tab"] == "Tab 4 · Exhibits Vault (Media)"

    big_video_sha = hashlib.sha256(b"simulated-800mb-bodycam-file").hexdigest()
    ev_vid = client.post(
        f"/api/cases/{cid}/evidence/media-manifest",
        json={
            "filename": "Bodycam_Walkthrough_800MB.mp4",
            "mime_type": "video/mp4",
            "size_bytes": 800 * 1024 * 1024,
            "sha256_client": big_video_sha,
            "event_date": "2026-02-16",
        },
    )
    assert ev_vid.status_code == 201
    assert ev_vid.json()["evidence"]["bates_number"] == "EX-003"
    assert ev_vid.json()["proposal"]["mode"] == "local_media_receipt"

    # 3. Compile Trial Binder PDF -> verify Sidebar TOC bookmarks, Plotted Timeline, Table of Authorities & Media Placeholders
    br = client.post(f"/api/cases/{cid}/binder/pdf")
    assert br.status_code == 200
    pdf = fitz.open(stream=br.content, filetype="pdf")
    toc = pdf.get_toc()
    toc_titles = [entry[1] for entry in toc]
    assert any("Plotted Chronology" in t for t in toc_titles)
    assert any("Table of Authorities" in t for t in toc_titles)
    assert any("EX-001" in t for t in toc_titles)
    assert any("EX-002" in t for t in toc_titles)
    assert any("EX-003" in t for t in toc_titles)

    full_binder_text = "\n".join(page.get_text("text") for page in pdf)
    assert "Tenant Ledger Issued" in full_binder_text
    assert "TABLE OF AUTHORITIES" in full_binder_text
    assert "MEDIA EXHIBIT PLACEHOLDER" in full_binder_text
    pdf.close()

    # 4. E-File Envelope ZIP -> verify REDACTED_FOR_FILING copy has 0 SSN text while original vault copy keeps exact SHA-256!
    zr = client.post(
        f"/api/cases/{cid}/efile/envelope.zip",
        json={"template_id": "original_answer", "include_spanish_summary": False},
    )
    assert zr.status_code == 200
    with zipfile.ZipFile(io.BytesIO(zr.content), "r") as zf:
        assert "00_REDACTION_LOG.txt" in zf.namelist()
        red_name = [n for n in zf.namelist() if "REDACTED_FOR_FILING_EX-001_" in n][0]
        red_doc = fitz.open(stream=zf.read(red_name), filetype="pdf")
        red_txt = "\n".join(p.get_text("text") for p in red_doc)
        red_doc.close()
        assert "987-65-4321" not in red_txt

    # 5. Export Calendar Alerts (.ics) -> valid VCALENDAR with 7d/3d/1d VALARMs
    ics_r = client.get(f"/api/cases/{cid}/deadlines.ics")
    assert ics_r.status_code == 200
    ics_txt = ics_r.text
    assert "BEGIN:VCALENDAR" in ics_txt
    assert "TRIGGER:-P7D" in ics_txt
    assert "TRIGGER:-P3D" in ics_txt
    assert "TRIGGER:-P1D" in ics_txt
    assert "DTSTART;VALUE=DATE:20261207" in ics_txt

    # 6. Export Portable Case Archive (.zip) -> original vault file is STILL byte-identical to its SHA-256!
    arch_r = client.get(f"/api/cases/{cid}/archive.zip")
    assert arch_r.status_code == 200
    with zipfile.ZipFile(io.BytesIO(arch_r.content), "r") as zf:
        names = zf.namelist()
        assert "00_CASE_TRUTH_RECORD.json" in names
        assert "01_PRIVACY_AND_CUSTODY_PLEDGE.txt" in names
        orig_name = [n for n in names if n.startswith("vault_files/EX-001_")][0]
        assert hashlib.sha256(zf.read(orig_name)).hexdigest() == pii_sha


def test_strict_provenance_and_byob_liability_release(client: TestClient):
    case = client.get("/api/cases/default").json()
    cid = case["id"]

    # 1. Fresh blank case MUST start with intake_completed=False, UNRESOLVED primary action, and 403 on BYOB brief
    assert case["intake_completed"] is False
    assert case["byob_release_accepted"] is False
    assert case["truth"]["ripeness_actions"][0]["status"] == "UNRESOLVED"
    blocked = client.get(f"/api/cases/{cid}/ai/redacted-brief")
    assert blocked.status_code == 403
    assert blocked.json()["detail"]["code"] == "BYOB_RELEASE_REQUIRED"

    # 2. Uploading an UNDATED file MUST NOT invent today's date as a suggested_timeline event!
    undated = _make_sample_pdf("Photo caption showing vehicle parked near fence with no date printed.")
    r_undated = client.post(
        f"/api/cases/{cid}/evidence/intake",
        files={"file": ("Undated_Photo_Note.pdf", undated, "application/pdf")},
        data={"sha256_client": hashlib.sha256(undated).hexdigest()},
    )
    assert r_undated.status_code == 201
    assert r_undated.json()["proposal"]["extracted_dates"] == []
    assert r_undated.json()["proposal"]["suggested_timeline"] is None

    # 3. Uploading two unrelated receipts with different dates & amounts MUST NOT fabricate a Conflict!
    rec1 = _make_sample_pdf("Utility Bill dated 2019-05-01 amount $120.00")
    rec2 = _make_sample_pdf("Grocery Receipt dated 2019-06-15 amount $48.50")
    client.post(
        f"/api/cases/{cid}/evidence/intake",
        files={"file": ("Utility.pdf", rec1, "application/pdf")},
        data={"sha256_client": hashlib.sha256(rec1).hexdigest()},
    )
    r_rec2 = client.post(
        f"/api/cases/{cid}/evidence/intake",
        files={"file": ("Grocery.pdf", rec2, "application/pdf")},
        data={"sha256_client": hashlib.sha256(rec2).hexdigest()},
    )
    assert r_rec2.status_code == 201
    assert r_rec2.json()["case"]["truth"]["counts"]["conflicts_pending"] == 0
    assert r_rec2.json()["case"]["truth"]["counts"]["conflicts_logged"] == 0

    # 4. Federal Answer .docx MUST cite Fed. R. Civ. P. 8(b) and MUST NOT insert Texas "1. GENERAL DENIAL"
    client.patch(f"/api/cases/{cid}", json={"jurisdiction_id": "fed_frcp", "proceeding_type": "civil_defense"})
    dr_fed = client.post(
        f"/api/cases/{cid}/drafts/docx",
        json={"template_id": "original_answer", "include_spanish_summary": False},
    )
    fed_txt = "\n".join(p.text for p in Document(io.BytesIO(dr_fed.content)).paragraphs)
    assert "Fed. R. Civ. P. 8(b)" in fed_txt
    assert "1. GENERAL DENIAL:" not in fed_txt

    # 5. Criminal Defense + 2019 Appeal posture: ZERO civil Summary Judgment or Civil Jury Fee actions, 8/8 Gate passes!
    crim_2019 = client.patch(
        f"/api/cases/{cid}",
        json={
            "jurisdiction_id": "tx_trcp",
            "proceeding_type": "criminal_defense",
            "judgment_entered": True,
        },
    ).json()
    act_ids = {a["id"] for a in crim_2019["truth"]["ripeness_actions"]}
    assert "summary_judgment" not in act_ids
    assert "jury_demand" not in act_ids
    appeal_act = [a for a in crim_2019["truth"]["ripeness_actions"] if a["id"] == "notice_of_appeal"][0]
    assert appeal_act["status"] == "ONLY OPTION"
    assert crim_2019["truth"]["consistency"]["checks_run"] == 8

    # 6. Accept One-Way BYOB Liability Release for Ollama -> unlocks Walk-the-Line Harness with verbatim Step 0 notice!
    signed = client.post(
        f"/api/cases/{cid}/byob/release",
        json={"bot_choice": "ollama", "accepted": True, "release_version": "BYOB-RELEASE-v1.0"},
    )
    assert signed.status_code == 200
    assert signed.json()["intake_completed"] is True
    assert signed.json()["byob_bot_choice"] == "ollama"

    harness = client.get(f"/api/cases/{cid}/ai/redacted-brief").json()
    assert "RESPONSIBILITY & LIABILITY NOTICE" in harness["brief_text"]
    assert "CourtForge bears zero liability" in harness["brief_text"]
    assert "<SOURCE_A_UPLOADED_USER_DATA>" in harness["brief_text"]
    assert "<SOURCE_B_VERIFIED_STATE_REGULATIONS>" in harness["brief_text"]
    assert "Tex. R. App. P. 26.1" in harness["brief_text"]
    assert harness["bot_choice"] == "ollama"


def test_all_11_deep_hardening_fixes(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    """Deep assertions proving all 11 audited defects stay permanently fixed (including R2 local_path=None)."""
    import re
    from app.services import storage_adapter

    case = client.get("/api/cases/default").json()
    cid = case["id"]

    # 1. Federal case number with colon (:) + civil_plaintiff role check + judgment_date_iso Appeal Clock
    client.patch(
        f"/api/cases/{cid}",
        json={
            "case_number": "3:19-cv-09999-XYZ",
            "plaintiff_name": "Alpha Corp",
            "defendant_name": "Beta LLC",
            "proceeding_type": "civil_plaintiff",
            "jurisdiction_id": "fed_frcp",
            "court_name": "U.S. District Court, Northern District of California",
            "judgment_date_iso": "2026-11-20",
        },
    )

    # Upload PDF with SSN + real date + CSV exhibit + 340 MB local-only video receipt
    pii_pdf = _make_sample_pdf("Billing Voucher dated 2019-08-14 SSN 123-45-6789 Card 4532-1122-3344-5566")
    r_pii = client.post(
        f"/api/cases/{cid}/evidence/intake",
        files={"file": ("Voucher_PII.pdf", pii_pdf, "application/pdf")},
        data={"sha256_client": hashlib.sha256(pii_pdf).hexdigest()},
    )
    assert r_pii.status_code == 201
    # Bug #7: Backfilled extracted date on vault row (never invented today!)
    assert r_pii.json()["evidence"]["event_date"] == "2019-08-14"

    csv_raw = b"Date,Item,Amount\n2019-08-14,Audit Row,$5000.00\n"
    r_csv = client.post(
        f"/api/cases/{cid}/evidence/intake",
        files={"file": ("Ledger.csv", csv_raw, "text/csv")},
        data={"sha256_client": hashlib.sha256(csv_raw).hexdigest()},
    )
    assert r_csv.status_code == 201

    big_sha = hashlib.sha256(b"simulated-340mb-r2-local-video").hexdigest()
    r_vid = client.post(
        f"/api/cases/{cid}/evidence/media-manifest",
        json={
            "filename": "Deposition_340MB.mp4",
            "mime_type": "video/mp4",
            "size_bytes": 340 * 1024 * 1024,
            "sha256_client": big_sha,
        },
    )
    assert r_vid.status_code == 201

    # Add long conflict (would previously silently overflow PyMuPDF 52pt box!)
    long_claim = " ".join(["Long factual claim statement describing multiple disputed entries"] * 8)
    assert client.post(
        f"/api/cases/{cid}/conflicts",
        json={
            "category": "Overflow Test Conflict",
            "opposing_claim": long_claim,
            "evidence_rebuttal": "Rebutted completely by EX-002 Ledger.csv audit row.",
            "linked_bates": "EX-002",
        },
    ).status_code == 201

    # Bug #1: Simulate Cloudflare R2 storage where local_path() ALWAYS returns None!
    real_storage = storage_adapter.get_vault_storage()

    class _FakeR2Storage:
        def put_bytes(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
            real_storage.put_bytes(key, data, content_type)

        def get_bytes(self, key: str) -> bytes | None:
            return real_storage.get_bytes(key)

        def delete_key(self, key: str) -> None:
            real_storage.delete_key(key)

        def local_path(self, key: str):
            return None

    monkeypatch.setattr(storage_adapter, "get_vault_storage", lambda: _FakeR2Storage())
    from app.services import evidence_vault as ev_mod
    monkeypatch.setattr(ev_mod, "get_vault_storage", lambda: _FakeR2Storage())

    # Bug #5: Preflight MUST NOT count local-only 340 MB video toward electronic PDF envelope MB or promise auto-split!
    pf = client.get(f"/api/cases/{cid}/efile/preflight").json()
    assert pf["total_envelope_mb"] < 1.0
    codes = {i["code"] for i in pf["issues"]}
    assert "LOCAL_MEDIA_PHYSICAL_SUBMISSION" in codes
    assert "OVERSIZED_FILE_SPLIT" not in codes
    assert "UNREDACTED_PII_DETECTED" in codes

    # Bug #6: civil_plaintiff DOCX MUST name plaintiff_name (Alpha Corp), NOT stale defendant_name, AND Windows-safe filename!
    dr = client.post(
        f"/api/cases/{cid}/drafts/docx",
        json={"template_id": "original_petition", "include_spanish_summary": True},
    )
    assert dr.status_code == 200
    assert ":" not in dr.headers["content-disposition"]
    d_txt = "\n".join(p.text for p in Document(io.BytesIO(dr.content)).paragraphs)
    assert "NOW COMES Alpha Corp" in d_txt

    # Bug #2, #3, #4, #10: E-File Envelope ZIP under R2 mode -> ZERO colons in ANY entry, ZERO SSN in ANY PDF (including Binder!),
    # AND Conflict text + CSV content actually rendered inside Binder!
    zr = client.post(
        f"/api/cases/{cid}/efile/envelope.zip",
        json={"template_id": "original_petition", "include_spanish_summary": False},
    )
    assert zr.status_code == 200
    assert ":" not in zr.headers["content-disposition"]
    bad_win = re.compile(r'[:*?"<>|]')
    with zipfile.ZipFile(io.BytesIO(zr.content), "r") as zf:
        names = zf.namelist()
        assert len(names) >= 5
        for n in names:
            assert not bad_win.search(n), f"Illegal Windows filename char in ZIP entry: {n}"
            if n.endswith(".pdf"):
                pdoc = fitz.open(stream=zf.read(n), filetype="pdf")
                ptxt = "\n".join(p.get_text("text") for p in pdoc)
                pdoc.close()
                assert "123-45-6789" not in ptxt, f"PII SSN leaked inside {n}!"
                assert "4532-1122-3344-5566" not in ptxt, f"PII card leaked inside {n}!"
        binder_name = [n for n in names if n.startswith("02_BINDER_")][0]
        bdoc = fitz.open(stream=zf.read(binder_name), filetype="pdf")
        btxt = "\n".join(p.get_text("text") for p in bdoc)
        bdoc.close()
        assert "Overflow Test Conflict" in btxt, "Conflict dropped silently on Binder page!"
        assert "Rebutted completely by EX-002" in btxt
        assert "Audit Row" in btxt, "CSV exhibit content not rendered in Binder!"

    # Bug #9: Appeal Deadline computed from judgment_date_iso (2026-11-20 + 30d = Sun Dec 20 -> Mon Dec 21, 2026) AND exported in .ics!
    ics_r = client.get(f"/api/cases/{cid}/deadlines.ics")
    assert ics_r.status_code == 200
    assert ":" not in ics_r.headers["content-disposition"]
    assert "BEGIN:VEVENT" in ics_r.text
    assert "File Notice of Appeal" in ics_r.text
    assert "DTSTART;VALUE=DATE:20261221" in ics_r.text

    # Verify reset-blank wipes custom docket number back to PRO-SE-001 AND us_univ evidence_auth carries [NOT SOURCED]
    wiped = client.post(f"/api/cases/{cid}/reset-blank").json()
    assert wiped["case_number"] == "PRO-SE-001"
    assert wiped["truth"]["counts"]["evidence_sealed"] == 0
    univ_cart = [c for c in client.get("/api/cartridges").json() if c["id"] == "us_univ"][0]
    assert "[NOT SOURCED" in univ_cart["rules"]["evidence_auth"]["citation"]


def test_group_1_and_safe_group_2_mechanics(client: TestClient):
    """End-to-end verification of all Group 1 clerical tools + Safe Group 2 mechanical upgrades."""
    import json

    case = client.get("/api/cases/default").json()
    cid = case["id"]

    # Switch to fed_frcp civil_plaintiff so 30-day FRCP discovery clock applies
    client.patch(
        f"/api/cases/{cid}",
        json={
            "jurisdiction_id": "fed_frcp",
            "proceeding_type": "civil_plaintiff",
            "case_number": "3:26-cv-00412-CF",
            "plaintiff_name": "Jordan Blake",
            "defendant_name": "Horizon Logistics Inc.",
            "court_name": "U.S. District Court, Northern District of California",
        },
    )

    # 1. Upload 1 written transcript PDF (EX-001) mentioning unproduced surveillance footage + 1 local audio recording manifest (EX-002)
    tx_pdf = _make_sample_pdf(
        "Written Transcript of 2026-04-10 Call: Horizon admitted invoice delay at 02:14 and referenced bodycam footage and bank statements."
    )
    r1 = client.post(
        f"/api/cases/{cid}/evidence/intake",
        files={"file": ("Call_Transcript.pdf", tx_pdf, "application/pdf")},
        data={"sha256_client": hashlib.sha256(tx_pdf).hexdigest()},
    )
    assert r1.status_code == 201
    ev1_id = r1.json()["evidence"]["id"]
    ev1_bates = r1.json()["evidence"]["bates_number"]
    disc_items = r1.json()["case"]["discovery_items"]
    assert len(disc_items) >= 1
    di_id = disc_items[0]["id"]

    r2 = client.post(
        f"/api/cases/{cid}/evidence/media-manifest",
        json={
            "filename": "Call_Recording.mp3",
            "mime_type": "audio/mpeg",
            "size_bytes": 12_500_000,
            "sha256_client": hashlib.sha256(b"audio-bytes-sample").hexdigest(),
        },
    )
    assert r2.status_code == 201
    ev2_id = r2.json()["evidence"]["id"]
    ev2_bates = r2.json()["evidence"]["bates_number"]

    # 2. Tag EX-001 as 'executed', pair EX-002 audio with EX-001 transcript, pin timestamp '02:14'
    upd1 = client.patch(f"/api/cases/{cid}/evidence/{ev1_id}", json={"doc_status": "executed"})
    assert upd1.status_code == 200
    assert [e for e in upd1.json()["evidence_items"] if e["id"] == ev1_id][0]["doc_status"] == "executed"

    # Reject dangling transcript link (422) & self-link (422)
    assert client.patch(
        f"/api/cases/{cid}/evidence/{ev2_id}",
        json={"linked_transcript_bates": "EX-999"},
    ).status_code == 422
    assert client.patch(
        f"/api/cases/{cid}/evidence/{ev2_id}",
        json={"linked_transcript_bates": ev2_bates},
    ).status_code == 422

    upd2 = client.patch(
        f"/api/cases/{cid}/evidence/{ev2_id}",
        json={
            "doc_status": "certified_copy",
            "linked_transcript_bates": ev1_bates,
            "media_timestamps": [{"time": "02:14", "note": "Admission of delayed shipment"}],
        },
    )
    assert upd2.status_code == 200
    ev2_row = [e for e in upd2.json()["evidence_items"] if e["id"] == ev2_id][0]
    assert ev2_row["linked_transcript_bates"] == ev1_bates
    assert '"02:14"' in ev2_row["media_timestamps_json"]

    # 3. Document-Sourced Custom Deadline -> appears in CaseTruthRecord + .ics!
    dl_r = client.post(
        f"/api/cases/{cid}/deadlines",
        json={
            "title": "Scheduling Order Mediation Cut-Off",
            "due_date_iso": "2026-08-18",
            "source_bates": ev1_bates,
            "rule_citation": "",
        },
    )
    assert dl_r.status_code == 201
    custom_dls = [d for d in dl_r.json()["truth"]["deadlines"] if d["id"].startswith("custom:")]
    assert len(custom_dls) == 1
    assert f"[SOURCE: {ev1_bates}]" in custom_dls[0]["rule_citation"]
    custom_dl_id = custom_dls[0]["id"].split(":", 1)[1]

    # Toggle custom deadline completed -> Invariant 6 stays valid (8/8 Gate!)
    tog_r = client.patch(f"/api/cases/{cid}/deadlines/{custom_dl_id}/toggle")
    assert tog_r.status_code == 200
    assert tog_r.json()["truth"]["consistency"]["passed"] is True
    # Toggle back to open so it exports cleanly in .ics check
    client.patch(f"/api/cases/{cid}/deadlines/{custom_dl_id}/toggle")

    # 4. Discovery 30-day mechanical response clock (FRCP 34(b)(2))
    acc_r = client.post(f"/api/cases/{cid}/discovery/{di_id}/decide", json={"decision": "accept"})
    assert acc_r.status_code == 200
    srv_r = client.post(
        f"/api/cases/{cid}/discovery/{di_id}/serve",
        json={"served_date_iso": "2026-06-01"},
    )
    assert srv_r.status_code == 200
    disc_dls = [d for d in srv_r.json()["truth"]["deadlines"] if d["id"].startswith("discovery:")]
    assert len(disc_dls) == 1
    assert disc_dls[0]["due_date_iso"] == "2026-07-01"  # 2026-06-01 + 30d = Wed 2026-07-01
    assert "Fed. R. Civ. P." in disc_dls[0]["rule_citation"]

    # Verify BOTH Custom Deadline and 30-Day Discovery Clock export in .ics!
    ics_text = client.get(f"/api/cases/{cid}/deadlines.ics").text
    assert "Scheduling Order Mediation Cut-Off" in ics_text
    assert "DTSTART;VALUE=DATE:20260818" in ics_text
    assert "DTSTART;VALUE=DATE:20260701" in ics_text

    # 5. Claim-to-Proof Mapper, Witness Directory, Service Proof Log, Hearing Objection Log, Financial Ledger
    assert client.post(
        f"/api/cases/{cid}/claims",
        json={
            "claim_title": "Count I: Breach of Shipping Agreement",
            "element_text": "Defendant acknowledged non-delivery on recorded call",
            "status": "proven",
            "linked_bates": ev2_bates,
        },
    ).status_code == 201
    assert client.post(
        f"/api/cases/{cid}/witnesses",
        json={
            "name": "Patel, Nina",
            "role": "Fact Witness (Warehouse Lead)",
            "linked_bates": ev1_bates,
            "subpoena_status": "served",
            "notes": "Confirmed intake log on 2026-04-10",
        },
    ).status_code == 201
    assert client.post(
        f"/api/cases/{cid}/service-proofs",
        json={
            "recipient": "Registered Agent for Horizon Logistics",
            "method": "USPS Certified Mail RRR",
            "tracking_number": "9400111899223344556677",
            "date_mailed": "2026-05-02",
            "date_served": "2026-05-05",
            "linked_bates": ev1_bates,
        },
    ).status_code == 201
    assert client.post(
        f"/api/cases/{cid}/objections",
        json={
            "hearing_date": "2026-06-15",
            "motion_or_objection": "Motion to Exclude Late Unproduced Invoice",
            "ruling": "overruled",
            "linked_bates": ev1_bates,
            "notes": "Preserved on record at 10:42 AM",
        },
    ).status_code == 201
    assert client.post(
        f"/api/cases/{cid}/ledger",
        json={
            "entry_type": "expense",
            "entry_date": "2026-04-15",
            "description": "Emergency Replacement Freight Invoice",
            "amount_dollars": 4250.50,
            "linked_bates": ev1_bates,
        },
    ).status_code == 201
    assert client.post(
        f"/api/cases/{cid}/ledger",
        json={
            "entry_type": "payment_credit",
            "entry_date": "2026-04-20",
            "description": "Partial Carrier Refund",
            "amount_dollars": 1000.00,
            "linked_bates": ev1_bates,
        },
    ).status_code == 201

    # Reject dangling Bates reference on clerical logs (Invariant 7 protection -> 422)
    assert client.post(
        f"/api/cases/{cid}/witnesses",
        json={"name": "Bad Ref", "linked_bates": "EX-999"},
    ).status_code == 422

    # 6. Trial Binder PDF MUST render Paired Transcript, Timestamp Bookmark, Witnesses, Net Arithmetic Ledger ($3,250.50), & Preserved Objections!
    binder_r = client.post(f"/api/cases/{cid}/binder/pdf")
    assert binder_r.status_code == 200
    bdoc = fitz.open(stream=binder_r.content, filetype="pdf")
    btxt = "\n".join(p.get_text("text") for p in bdoc)
    bdoc.close()
    assert f"Paired Written Transcript Exhibit: {ev1_bates}" in btxt
    assert "[02:14]" in btxt
    assert "Admission of delayed shipment" in btxt
    assert "Patel, Nina" in btxt
    assert "Documented Expenses: $4,250.50" in btxt
    assert "Net: $3,250.50" in btxt
    assert "Motion to Exclude Late Unproduced Invoice" in btxt
    assert "9400111899223344556677" in btxt  # Service Proof included in Trial Binder!

    # Auditor regression check: primary_deadline surfaces chronological open dated clock (Discovery Jul 1 before Custom Aug 18), NOT undated Jury!
    cur_truth = client.get(f"/api/cases/{cid}").json()["truth"]
    assert cur_truth["primary_deadline"]["id"].startswith("discovery:")
    assert cur_truth["primary_deadline"]["due_date_iso"] == "2026-07-01"

    # Mark Discovery Received -> clears overdue discovery clock to SATISFIED!
    rec_r = client.post(f"/api/cases/{cid}/discovery/{di_id}/received")
    assert rec_r.status_code == 200
    assert [d for d in rec_r.json()["truth"]["deadlines"] if d["id"] == f"discovery:{di_id}"][0]["completed"] is True

    # Portable Archive .zip MUST include all new Group 1 & 2 tables + exhibit metadata!
    arch_r = client.get(f"/api/cases/{cid}/archive.zip")
    assert arch_r.status_code == 200
    with zipfile.ZipFile(io.BytesIO(arch_r.content), "r") as zarch:
        snap = json.loads(zarch.read("00_CASE_TRUTH_RECORD.json").decode("utf-8"))
        assert len(snap["witnesses"]) == 1
        assert len(snap["service_proofs"]) == 1
        assert len(snap["objection_logs"]) == 1
        assert len(snap["ledger_entries"]) == 2
        assert len(snap["claim_elements"]) == 1
        assert snap["evidence_items"][0]["doc_status"] == "executed"

    # 7. Native Court Pleading Formatting: California 28-line native Word XML (`w:lnNumType`) + Texas `§` caption table (NO duplicate header!)
    client.patch(f"/api/cases/{cid}", json={"jurisdiction_id": "ca_ccp"})
    ca_docx = client.post(
        f"/api/cases/{cid}/drafts/docx",
        json={"template_id": "original_petition", "include_spanish_summary": False},
    )
    assert ca_docx.status_code == 200
    with zipfile.ZipFile(io.BytesIO(ca_docx.content), "r") as zca:
        doc_xml = zca.read("word/document.xml").decode("utf-8")
        assert "lnNumType" in doc_xml, "California 28-line native Word line numbering missing!"

    client.patch(f"/api/cases/{cid}", json={"jurisdiction_id": "tx_trcp", "court_name": "Justice Court Precinct 1"})
    tx_docx = client.post(
        f"/api/cases/{cid}/drafts/docx",
        json={"template_id": "original_petition", "include_spanish_summary": False},
    )
    assert tx_docx.status_code == 200
    tx_parsed = Document(io.BytesIO(tx_docx.content))
    assert len(tx_parsed.tables) >= 1, "Texas § caption table missing!"
    tx_tbl_txt = "\n".join(cell.text for row in tx_parsed.tables[0].rows for cell in row.cells)
    tx_para_txt = "\n".join(p.text for p in tx_parsed.paragraphs)
    assert "§" in tx_tbl_txt
    assert "Jordan Blake" in tx_tbl_txt
    assert "CAUSE / CASE NO." not in tx_para_txt  # No duplicate Texas caption!

    # Auditor regression check: Texas Justice Court appeal = 21 days (TRCP 506.1), NOT 30d District TRAP 26.1!
    tx_app = client.patch(f"/api/cases/{cid}", json={"judgment_date_iso": "2026-11-02"}).json()
    tx_app_dl = [d for d in tx_app["truth"]["deadlines"] if d["id"] == "notice_of_appeal"][0]
    assert tx_app_dl["due_date_iso"] == "2026-11-23"  # 2026-11-02 + 21d = Mon Nov 23, 2026!
    assert "506.1" in tx_app_dl["rule_citation"]

    # Auditor regression check: Criminal Discovery .docx cites Tex. Code Crim. Proc. Art. 39.14, NEVER Civil TRCP 192!
    client.patch(f"/api/cases/{cid}", json={"proceeding_type": "criminal_defense"})
    crim_docx = client.post(
        f"/api/cases/{cid}/drafts/docx",
        json={"template_id": "criminal_discovery", "include_spanish_summary": False},
    )
    crim_txt = "\n".join(p.text for p in Document(io.BytesIO(crim_docx.content)).paragraphs)
    assert "Art. 39.14" in crim_txt
    assert "Tex. R. Civ. P. 192" not in crim_txt

    # 8. Delete EX-001 AND EX-002 -> ALL downstream references detach cleanly, Claim-to-Proof downgrades to 'missing', & 8/8 Gate stays PASSED!
    del_r = client.delete(f"/api/cases/{cid}/evidence/{ev1_id}")
    assert del_r.status_code == 200
    after = del_r.json()
    assert after["truth"]["consistency"]["passed"] is True
    assert after["truth"]["consistency"]["checks_run"] == 8
    assert after["witnesses"][0]["linked_bates"] == ""
    assert after["service_proofs"][0]["linked_bates"] == ""
    assert after["objection_logs"][0]["linked_bates"] == ""
    assert after["ledger_entries"][0]["linked_bates"] == ""
    assert [e for e in after["evidence_items"] if e["id"] == ev2_id][0]["linked_transcript_bates"] == ""

    # Delete EX-002 (linked to ClaimElement) -> ClaimElement MUST downgrade from 'proven' to 'missing'!
    del_r2 = client.delete(f"/api/cases/{cid}/evidence/{ev2_id}")
    assert del_r2.status_code == 200
    assert del_r2.json()["claim_elements"][0]["linked_bates"] == ""
    assert del_r2.json()["claim_elements"][0]["status"] == "missing"

