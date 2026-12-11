"""Tests for JWT auth, strict per-user case isolation, public roll helper, and cartridge verification metadata."""
from __future__ import annotations

from datetime import date
from fastapi.testclient import TestClient
import pytest

from app.config import settings
from app.db.database import init_db, normalize_database_url
from app.main import app
from app.services.cartridge_loader import REQUIRED_METADATA_FIELDS, list_cartridges
from app.services.case_truth import roll_non_court_day


@pytest.fixture(autouse=True)
def _ensure_tables():
    init_db()


def test_register_login_and_strict_per_user_case_isolation():
    client = TestClient(app)

    # Register User A
    reg_a = client.post(
        "/api/auth/register",
        json={"email": "alice.test@example.com", "password": "strong-password-123", "display_name": "Alice"},
    )
    if reg_a.status_code == 409:
        reg_a = client.post(
            "/api/auth/login",
            json={"email": "alice.test@example.com", "password": "strong-password-123"},
        )
    assert reg_a.status_code in (200, 201), reg_a.text
    token_a = reg_a.json()["access_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    # Register User B
    reg_b = client.post(
        "/api/auth/register",
        json={"email": "bob.test@example.com", "password": "strong-password-456", "display_name": "Bob"},
    )
    if reg_b.status_code == 409:
        reg_b = client.post(
            "/api/auth/login",
            json={"email": "bob.test@example.com", "password": "strong-password-456"},
        )
    assert reg_b.status_code in (200, 201), reg_b.text
    token_b = reg_b.json()["access_token"]
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # Wrong password rejected
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "alice.test@example.com", "password": "wrong-password"},
    )
    assert bad_login.status_code == 401

    # Invalid bearer token rejected
    bad_tok = client.get("/api/cases/default", headers={"Authorization": "Bearer not-a-real-jwt"})
    assert bad_tok.status_code == 401

    # User A gets her own private default case and updates its title
    case_a = client.get("/api/cases/default", headers=headers_a)
    assert case_a.status_code == 200
    case_a_id = case_a.json()["id"]
    upd_a = client.patch(
        f"/api/cases/{case_a_id}",
        json={"title": "Alice Private Matter"},
        headers=headers_a,
    )
    assert upd_a.status_code == 200
    assert upd_a.json()["title"] == "Alice Private Matter"

    # User B gets a DIFFERENT case and CANNOT read, modify, or upload to User A's case
    case_b = client.get("/api/cases/default", headers=headers_b)
    assert case_b.status_code == 200
    assert case_b.json()["id"] != case_a_id
    assert case_b.json()["title"] != "Alice Private Matter"

    # Cross-tenant read/write/export attempts return 404 (never leak existence)
    assert client.get(f"/api/cases/{case_a_id}", headers=headers_b).status_code == 404
    assert (
        client.patch(f"/api/cases/{case_a_id}", json={"title": "Hacked"}, headers=headers_b).status_code
        == 404
    )
    assert (
        client.get(f"/api/cases/{case_a_id}/efile/preflight", headers=headers_b).status_code == 404
    )
    assert (
        client.get(f"/api/cases/{case_a_id}/archive.zip", headers=headers_b).status_code == 404
    )

    # User B's case list contains ONLY User B's cases
    list_b = client.get("/api/cases", headers=headers_b)
    assert list_b.status_code == 200
    b_ids = {c["id"] for c in list_b.json()}
    assert case_a_id not in b_ids


def test_enforced_auth_blocks_anonymous_access(monkeypatch):
    client = TestClient(app)
    monkeypatch.setattr(settings, "require_auth", True)

    status_resp = client.get("/api/auth/status")
    assert status_resp.status_code == 200
    assert status_resp.json()["auth_enforced"] is True
    assert status_resp.json()["authenticated"] is False

    anon_default = client.get("/api/cases/default")
    assert anon_default.status_code == 401
    assert anon_default.json()["detail"]["code"] == "AUTH_REQUIRED"

    anon_list = client.get("/api/cases")
    assert anon_list.status_code == 401


def test_cartridge_verification_metadata_and_public_roll_helper():
    cartridges = list_cartridges()
    assert len(cartridges) == 1
    assert cartridges[0]["id"] == "tx_trcp"
    for cart in cartridges:
        for field in REQUIRED_METADATA_FIELDS:
            assert cart.get(field), f"Cartridge {cart['id']} missing {field}"
        assert isinstance(cart["official_source_urls"], list)
        assert all(u.startswith("https://") for u in cart["official_source_urls"])

    # Saturday 2026-07-04 (also Independence Day observed Friday 2026-07-03) rolls cleanly to Monday 2026-07-06
    rolled_date, was_rolled, note = roll_non_court_day(date(2026, 7, 4))
    assert was_rolled is True
    assert rolled_date == date(2026, 7, 6)
    assert "weekend" in note.lower() or "court day" in note.lower()

    # Postgres URI normalization for Supabase / Neon / Render / Railway
    assert (
        normalize_database_url("postgres://user:pw@host:5432/db?sslmode=require")
        == "postgresql+psycopg://user:pw@host:5432/db?sslmode=require"
    )
    assert (
        normalize_database_url("postgresql://user:pw@host:5432/db")
        == "postgresql+psycopg://user:pw@host:5432/db"
    )
    assert normalize_database_url("sqlite:///./local.db") == "sqlite:///./local.db"


def test_five_procedural_gates_and_409_template_blocking():
    client = TestClient(app)
    case_resp = client.get("/api/cases/default")
    assert case_resp.status_code == 200
    cid = case_resp.json()["id"]
    client.post(f"/api/cases/{cid}/reset-blank")

    # 1. Verify all 6 tracks expose authentic milestone labels
    procs = client.get("/api/proceedings").json()
    assert len(procs) == 6
    for p in procs:
        assert p.get("milestone_primary_label")
        assert p.get("milestone_discovery_label")
        assert p.get("milestone_judgment_label")

    # 2. Discovery Prerequisite Gate starts BLOCKED before discovery_open=True
    c0 = client.patch(f"/api/cases/{cid}", json={"proceeding_type": "civil_defense", "discovery_open": False}).json()
    actions0 = {a["id"]: a for a in c0["ripeness_actions"]}
    assert actions0["discovery_window"]["status"] == "BLOCKED"

    # Unlocking discovery_open flips discovery_window to AVAILABLE
    c1 = client.patch(f"/api/cases/{cid}", json={"answer_filed": True, "discovery_open": True}).json()
    actions1 = {a["id"]: a for a in c1["ripeness_actions"]}
    assert actions1["discovery_window"]["status"] == "AVAILABLE"
    assert actions1["summary_judgment"]["status"] == "AVAILABLE"

    # 3. Post-Judgment Lockdown closes all pre-trial actions and makes Appeal ONLY OPTION
    c_post = client.patch(
        f"/api/cases/{cid}",
        json={"judgment_entered": True, "judgment_date_iso": "2026-11-15"},
    ).json()
    actions_post = {a["id"]: a for a in c_post["ripeness_actions"]}
    for pre_id in ("original_answer", "discovery_window", "jury_demand", "summary_judgment"):
        assert actions_post[pre_id]["status"] == "BLOCKED"
        assert "CLOSED · POST-JUDGMENT" in actions_post[pre_id]["reason"]
        assert actions_post[pre_id]["draft_template"] is None
    assert actions_post["notice_of_appeal"]["status"] == "ONLY OPTION"

    # 4. Backend HTTP 409 rejects track-blocked .docx & efile envelope templates
    r_crim_on_civil = client.post(
        f"/api/cases/{cid}/drafts/docx",
        json={"template_id": "criminal_discovery", "include_spanish_summary": False},
    )
    assert r_crim_on_civil.status_code == 409
    assert r_crim_on_civil.json()["detail"]["code"] == "TEMPLATE_BLOCKED_FOR_TRACK"

    r_fam_on_civil = client.post(
        f"/api/cases/{cid}/efile/envelope.zip",
        json={"template_id": "family_response", "include_spanish_summary": False},
    )
    assert r_fam_on_civil.status_code == 409
    assert r_fam_on_civil.json()["detail"]["code"] == "TEMPLATE_BLOCKED_FOR_TRACK"

    # Switch to criminal_defense & administrative: civil jury_demand must be rejected with HTTP 409
    for track in ("criminal_defense", "administrative"):
        client.patch(f"/api/cases/{cid}", json={"proceeding_type": track})
        r_jury = client.post(
            f"/api/cases/{cid}/drafts/docx",
            json={"template_id": "jury_demand", "include_spanish_summary": False},
        )
        assert r_jury.status_code == 409, f"Expected 409 for jury_demand on {track}"
        assert r_jury.json()["detail"]["code"] == "TEMPLATE_BLOCKED_FOR_TRACK"

    # Clean up back to blank civil_defense
    client.post(f"/api/cases/{cid}/reset-blank")


def test_wave1_beta_bug_fixes():
    client = TestClient(app)
    cid = client.get("/api/cases/default").json()["id"]
    client.post(f"/api/cases/{cid}/reset-blank")

    # 1. P0 #1: Texas Eviction Appeal gets 5 days (TRCP 510.9), Justice Court gets 21 days (TRCP 506.1), District gets 30 days (TRAP 26.1)
    c_tx_evict = client.patch(
        f"/api/cases/{cid}",
        json={
            "jurisdiction_id": "tx_trcp",
            "proceeding_type": "civil_defense",
            "court_name": "Justice Court, Precinct 5 — Eviction (TRCP 510)",
            "judgment_entered": True,
            "judgment_date_iso": "2026-06-01",
        },
    ).json()
    dl_evict = {d["id"]: d for d in c_tx_evict["truth"]["deadlines"]}["notice_of_appeal"]
    assert "510.9" in dl_evict["rule_citation"]
    assert dl_evict["due_date_iso"] == "2026-06-08"  # Sat 2026-06-06 rolls to Mon 2026-06-08

    c_tx_jp = client.patch(
        f"/api/cases/{cid}",
        json={"court_name": "Justice Court, Precinct 2, Dallas County, Texas"},
    ).json()
    dl_jp = {d["id"]: d for d in c_tx_jp["truth"]["deadlines"]}["notice_of_appeal"]
    assert "506.1" in dl_jp["rule_citation"]
    assert dl_jp["due_date_iso"] == "2026-06-22"

    c_tx_dist_app = client.patch(
        f"/api/cases/{cid}",
        json={"court_name": "191st District Court, Dallas County, Texas"},
    ).json()
    dl_dist_app = {d["id"]: d for d in c_tx_dist_app["truth"]["deadlines"]}["notice_of_appeal"]
    assert "26.1" in dl_dist_app["rule_citation"]
    assert dl_dist_app["due_date_iso"] == "2026-07-01"

    # 2. P0 #2: TX District Court gets TRCP 99(b) Monday-next-after-20-days, NOT 14d Justice Court
    # Served 2026-05-04 (Mon) + 20d = 2026-05-24 (Sun) -> Monday next is 2026-05-25 (Memorial Day) -> rolls to Tue 2026-05-26!
    client.post(f"/api/cases/{cid}/reset-blank")
    c_tx_dist = client.patch(
        f"/api/cases/{cid}",
        json={
            "jurisdiction_id": "tx_trcp",
            "proceeding_type": "civil_defense",
            "court_name": "201st District Court of Travis County, Texas",
            "served_date_iso": "2026-05-04",
        },
    ).json()
    dl_tx_dist = {d["id"]: d for d in c_tx_dist["truth"]["deadlines"]}["original_answer"]
    assert "99(b)" in dl_tx_dist["rule_citation"]
    assert dl_tx_dist["due_date_iso"] == "2026-05-26"

    # 3. P0 #3: party_role auto-syncs on track switch & can be explicitly updated; title auto-derives
    c_pl = client.patch(
        f"/api/cases/{cid}",
        json={
            "proceeding_type": "civil_plaintiff",
            "plaintiff_name": "Alice Carter",
            "defendant_name": "Apex Roofing LLC",
        },
    ).json()
    assert c_pl["party_role"] == "plaintiff"
    assert c_pl["title"] == "Alice Carter v. Apex Roofing LLC"

    # Explicit party_role override works
    c_role = client.patch(f"/api/cases/{cid}", json={"party_role": "defendant"}).json()
    assert c_role["party_role"] == "defendant"

    # 4. P1: Post-judgment HTTP 409 POST_JUDGMENT_LOCKED on pre-judgment drafts
    client.patch(
        f"/api/cases/{cid}",
        json={"proceeding_type": "civil_defense", "judgment_entered": True, "judgment_date_iso": "2026-10-01"},
    )
    r_pj = client.post(
        f"/api/cases/{cid}/drafts/docx",
        json={"template_id": "original_answer", "include_spanish_summary": False},
    )
    assert r_pj.status_code == 409
    assert r_pj.json()["detail"]["code"] == "POST_JUDGMENT_LOCKED"

    # 5. P1: Zero civil rule leakage on criminal_defense ripeness & deadlines
    client.post(f"/api/cases/{cid}/reset-blank")
    c_crim = client.patch(
        f"/api/cases/{cid}",
        json={"jurisdiction_id": "tx_trcp", "proceeding_type": "criminal_defense"},
    ).json()
    crim_actions = {a["id"]: a for a in c_crim["ripeness_actions"]}
    assert "39.14" in crim_actions["discovery_window"]["rule_citation"]
    assert "26.04" in crim_actions["fee_waiver"]["rule_citation"]
    assert "26.2" in crim_actions["notice_of_appeal"]["rule_citation"]
    assert "TRCP" not in crim_actions["discovery_window"]["rule_citation"]

    # 6. P1: Federal colon case number & CA Superior Court regex + HASH_MISMATCH preflight blocker + room="podium_vault"
    client.post(f"/api/cases/{cid}/reset-blank")
    sample_txt = (
        b"SUPERIOR COURT OF CALIFORNIA, COUNTY OF LOS ANGELES\n"
        b"Case No. 3:26-cv-04119\n"
        b"Dated: 2026-04-15\n"
        b"Attached billing ledger and signed invoice attached.\n"
    )
    r_intake = client.post(
        f"/api/cases/{cid}/evidence/intake",
        files={"file": ("court_notice.txt", sample_txt, "text/plain")},
        data={"sha256_client": "0" * 64},  # deliberate hash mismatch
    )
    assert r_intake.status_code == 201
    intake_data = r_intake.json()
    assert intake_data["proposal"]["case_number_hint"] == "3:26-cv-04119"
    assert "SUPERIOR COURT OF CALIFORNIA" in intake_data["proposal"]["court_hint"].upper()
    assert intake_data["evidence"]["hash_verified"] is False

    # Preflight MUST emit BLOCKER HASH_MISMATCH
    pf = client.get(f"/api/cases/{cid}/efile/preflight").json()
    assert pf["verdict"] == "CLERK_BLOCKED"
    assert any(i["code"] == "HASH_MISMATCH" and i["severity"] == "BLOCKER" for i in pf["issues"])

    # Mid-case track switch Civil -> Criminal re-syncs existing discovery items to Tex. Code Crim. Proc. Art. 39.14
    c_after_crim = client.patch(f"/api/cases/{cid}", json={"proceeding_type": "criminal_defense"}).json()
    for d in c_after_crim["discovery_items"]:
        assert "Tex. R. Civ. P." not in d["category"]
        assert "39.14" in d["category"]

    # Missing-fields audit uses room="podium_vault" (never "evidence")
    audit = client.get(f"/api/cases/{cid}/ai/audit").json()
    assert all(g["room"] != "evidence" for g in audit["gaps"])

    # Clean up back to blank
    client.post(f"/api/cases/{cid}/reset-blank")


def test_waves_2_and_3_consolidated_fixes():
    import io
    from docx import Document

    client = TestClient(app)
    cid = client.get("/api/cases/default").json()["id"]
    client.post(f"/api/cases/{cid}/reset-blank")

    # 1. Corrupted %PDF- returns HTTP 422 CORRUPT_PDF with ZERO partial DB row committed!
    r_bad = client.post(
        f"/api/cases/{cid}/evidence/intake",
        files={"file": ("broken.pdf", b"%PDF-1.4\nnot actually a pdf", "application/pdf")},
    )
    assert r_bad.status_code == 422
    assert r_bad.json()["detail"]["code"] == "CORRUPT_PDF"
    assert len(client.get(f"/api/cases/{cid}").json()["evidence_items"]) == 0

    # 2. CA Case Number 30-2026-01488211-CL-CL is NOT false-flagged as credit card PII
    ca_txt = b"SUPERIOR COURT OF CALIFORNIA, COUNTY OF ORANGE\nLIMITED CIVIL DIVISION\nCase No. 30-2026-01488211-CL-CL\nDate: 2026-07-10\n"
    r_ca = client.post(
        f"/api/cases/{cid}/evidence/intake",
        files={"file": ("ca_summons.txt", ca_txt, "text/plain")},
    )
    assert r_ca.status_code == 201
    assert r_ca.json()["proposal"]["pii_total"] == 0
    assert "30-2026-01488211-CL-CL" in r_ca.json()["proposal"]["case_number_hint"]
    assert "LIMITED CIVIL" in r_ca.json()["proposal"]["court_hint"].upper()

    # 3. Minor DOB is excluded from extracted_dates / event_date while Report Date is selected
    dob_txt = b"School Attendance Report\nReport Date: 2026-11-18\nMinor A.B. Date of Birth: 09/14/2017\n"
    r_dob = client.post(
        f"/api/cases/{cid}/evidence/intake",
        files={"file": ("school_report.txt", dob_txt, "text/plain")},
    )
    assert r_dob.status_code == 201
    assert r_dob.json()["evidence"]["event_date"] == "2026-11-18"
    assert "2017-09-14" not in r_dob.json()["proposal"]["extracted_dates"]

    # 4. TX Justice Court Eviction triggers 5-day TRCP 510.9 Appeal Clock + Post-Judgment primary_deadline spotlight + Notice of Appeal .docx
    client.post(f"/api/cases/{cid}/reset-blank")
    c_ev = client.patch(
        f"/api/cases/{cid}",
        json={
            "jurisdiction_id": "tx_trcp",
            "proceeding_type": "civil_defense",
            "court_name": "Justice Court Precinct 2, Hidalgo County, Texas — Eviction (TRCP 510)",
            "case_number": "EV26-00941",
            "served_date_iso": "2026-09-02",
            "judgment_entered": True,
            "judgment_date_iso": "2026-12-01",
        },
    ).json()
    assert c_ev["truth"]["primary_deadline"]["id"] == "notice_of_appeal"
    assert "510.9" in c_ev["truth"]["primary_deadline"]["rule_citation"]
    assert c_ev["truth"]["primary_deadline"]["due_date_iso"] == "2026-12-07"  # Dec 1 + 5d = Sun Dec 6 -> Mon Dec 7
    r_noa = client.post(
        f"/api/cases/{cid}/drafts/docx",
        json={"template_id": "notice_of_appeal", "include_spanish_summary": True},
    )
    assert r_noa.status_code == 200
    noa_txt = "\n".join(p.text for p in Document(io.BytesIO(r_noa.content)).paragraphs)
    assert "NOTICE OF APPEAL" in noa_txt
    assert "510.9" in noa_txt

    # 5. Criminal Defense: fee_waiver.docx cites Art. 26.04 (no TRCP 145), criminal_discovery blocked 409 post-judgment, appeal clock computed!
    client.post(f"/api/cases/{cid}/reset-blank")
    c_cr = client.patch(
        f"/api/cases/{cid}",
        json={
            "jurisdiction_id": "tx_trcp",
            "proceeding_type": "criminal_defense",
            "judgment_entered": True,
            "judgment_date_iso": "2026-11-01",
        },
    ).json()
    assert c_cr["truth"]["primary_deadline"]["id"] == "notice_of_appeal"
    assert c_cr["truth"]["primary_deadline"]["due_date_iso"] == "2026-12-01"
    r_cd_locked = client.post(
        f"/api/cases/{cid}/drafts/docx",
        json={"template_id": "criminal_discovery", "include_spanish_summary": False},
    )
    assert r_cd_locked.status_code == 409
    assert r_cd_locked.json()["detail"]["code"] == "POST_JUDGMENT_LOCKED"
    r_fw_cr = client.post(
        f"/api/cases/{cid}/drafts/docx",
        json={"template_id": "fee_waiver", "include_spanish_summary": False},
    )
    assert r_fw_cr.status_code == 200
    fw_txt = "\n".join(p.text for p in Document(io.BytesIO(r_fw_cr.content)).paragraphs)
    assert "26.04" in fw_txt
    assert "TRCP 145" not in fw_txt and "Rule 145" not in fw_txt

    # 6. reset-blank resets party_role back to defendant
    client.patch(f"/api/cases/{cid}", json={"proceeding_type": "civil_plaintiff", "party_role": "plaintiff"})
    wiped = client.post(f"/api/cases/{cid}/reset-blank").json()
    assert wiped["proceeding_type"] == "civil_defense"
    assert wiped["party_role"] == "defendant"


def test_exif_view_original_and_zip_auto_separation():
    import io
    import struct
    import zipfile
    import zlib

    client = TestClient(app)
    cid = client.get("/api/cases/default").json()["id"]
    client.post(f"/api/cases/{cid}/reset-blank")

    def _png_chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    # Build a tiny valid 1x1 PNG containing a real Android-style eXIf chunk (2026:08:31 15:07:28 -05:00)
    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    idat = zlib.compress(b"\x00\xff\x00\x00")
    exif_payload = b"MM\x00*\x00\x00Android 4JFC\x002026:08:31 15:07:28\x00-05:00\x00"
    png_with_exif = (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"eXIf", exif_payload)
        + _png_chunk(b"IDAT", idat)
        + _png_chunk(b"IEND", b"")
    )

    # Pack a ZIP with 2 distinct files + 1 macOS junk entry + 1 exact duplicate to verify auto-separation
    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("__MACOSX/._junk.png", b"junk")
        zf.writestr("folder/Screenshot_20260831-150728.png", png_with_exif)
        zf.writestr("folder/dup_copy.png", png_with_exif)  # same SHA-256 -> skipped cleanly
        zf.writestr("folder/receipt_note.txt", b"Date: 2026-04-25\nPaid $150.00 cash\n")

    r_zip = client.post(
        f"/api/cases/{cid}/evidence/intake-zip",
        files={"file": ("Photos-1-001.zip", zbuf.getvalue(), "application/zip")},
    )
    assert r_zip.status_code == 201
    zdata = r_zip.json()
    assert zdata["separated_count"] == 2
    assert zdata["skipped_count"] == 1  # exact duplicate skipped
    assert zdata["case"]["truth"]["consistency"]["passed"] is True

    # Verify PNG EXIF metadata extracted accurately without silently stamping event_date
    png_entry = [it for it in zdata["items"] if it["evidence"]["filename"].endswith(".png")][0]
    assert png_entry["proposal"]["exif_captured_at"] == "2026-08-31 15:07:28 -05:00"
    assert png_entry["proposal"]["exif_date_iso"] == "2026-08-31"
    assert "Android" in png_entry["proposal"]["exif_device"]
    assert png_entry["proposal"]["exif_source"] == "exif"
    assert png_entry["evidence"]["event_date"] == ""  # opt-in only!

    # Verify View Original returns byte-identical sealed file with inline Content-Disposition & nosniff
    ev_id = png_entry["evidence"]["id"]
    r_orig = client.get(f"/api/cases/{cid}/evidence/{ev_id}/original")
    assert r_orig.status_code == 200
    assert r_orig.content == png_with_exif
    assert r_orig.headers["content-type"].startswith("image/png")
    assert "inline;" in r_orig.headers["content-disposition"]
    assert r_orig.headers["x-content-type-options"] == "nosniff"

    # Nonexistent exhibit returns 404
    assert client.get(f"/api/cases/{cid}/evidence/does-not-exist/original").status_code == 404

    client.post(f"/api/cases/{cid}/reset-blank")


def test_email_attachment_extractor_transcript_pairing_and_exhibit_matrix():
    """Verify .eml attachment extraction (direct + inside .zip), local auto-transcript pairing, and Exhibit Matrix in PDF + DOCX."""
    from email.message import EmailMessage
    import io
    import struct
    import zipfile
    import zlib
    from docx import Document
    import fitz

    client = TestClient(app)
    cid = client.get("/api/cases/default").json()["id"]
    client.post(f"/api/cases/{cid}/reset-blank")

    # Build a tiny valid 1x1 PNG + tiny valid PDF for attachments
    def _png_chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    tiny_png = (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
        + _png_chunk(b"IDAT", zlib.compress(b"\x00\x11\x22\x33"))
        + _png_chunk(b"IEND", b"")
    )
    pdf_doc = fitz.open()
    pg = pdf_doc.new_page()
    pg.insert_text((72, 72), "Attached Repair Invoice dated 2026-07-14 for $625.00.")
    tiny_pdf = pdf_doc.tobytes()
    pdf_doc.close()

    msg = EmailMessage()
    msg["From"] = "landlord@example.com"
    msg["To"] = "tenant@example.com"
    msg["Subject"] = "Final Notice & Repair Invoice"
    msg["Date"] = "Tue, 14 Jul 2026 10:30:00 -0500"
    msg.set_content("Hello,\nPlease see the attached repair invoice and roof photo dated 2026-07-14.\n")
    msg.add_attachment(tiny_pdf, maintype="application", subtype="pdf", filename="Repair_Invoice.pdf")
    msg.add_attachment(tiny_png, maintype="image", subtype="png", filename="Roof_Damage.png")
    eml_bytes = msg.as_bytes()

    # 1. Direct .eml drop seals the email in Tab 6 AND extracts both attachments as separate exhibits
    r_eml = client.post(
        f"/api/cases/{cid}/evidence/intake-email",
        files={"file": ("landlord_notice.eml", eml_bytes, "message/rfc822")},
    )
    assert r_eml.status_code == 201, r_eml.text
    edata = r_eml.json()
    assert edata["extracted_attachments"] == 2
    assert edata["email_subject"] == "Final Notice & Repair Invoice"
    assert edata["email_date_iso"] == "2026-07-14"
    assert len(edata["items"]) == 3
    email_ev = edata["items"][0]["evidence"]
    assert "Correspondence" in email_ev["binder_tab"]
    assert email_ev["event_date"] == "2026-07-14"
    att_names = {it["evidence"]["filename"] for it in edata["items"][1:]}
    assert att_names == {"Repair_Invoice.pdf", "Roof_Damage.png"}

    # 2. Dropping a .zip containing an .eml ALSO auto-extracts the email's inner attachment!
    msg2 = EmailMessage()
    msg2["From"] = "adjuster@example.com"
    msg2["To"] = "tenant@example.com"
    msg2["Subject"] = "Claim Inspection Note"
    msg2["Date"] = "Wed, 15 Jul 2026 14:00:00 -0500"
    msg2.set_content("Attached is our inspection memo.")
    msg2.add_attachment(b"Inspection confirmed roof leak on 2026-07-15.\n", maintype="text", subtype="plain", filename="inspection_memo.txt")
    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("emails/adjuster.eml", msg2.as_bytes())
    r_zip = client.post(
        f"/api/cases/{cid}/evidence/intake-zip",
        files={"file": ("email_bundle.zip", zbuf.getvalue(), "application/zip")},
    )
    assert r_zip.status_code == 201, r_zip.text
    zdata = r_zip.json()
    assert zdata["separated_count"] == 2
    zip_names = {it["evidence"]["filename"] for it in zdata["items"]}
    assert "adjuster.eml" in zip_names and "inspection_memo.txt" in zip_names

    # 3. Seal a large >25 MB local video manifest & attach an opt-in local auto-transcript -> auto-pairs & feeds Binder!
    r_vid = client.post(
        f"/api/cases/{cid}/evidence/media-manifest",
        json={
            "filename": "hearing_clip.mp4",
            "mime_type": "video/mp4",
            "size_bytes": 55_000_000,
            "sha256_client": "a" * 64,
            "event_date": "2026-07-16",
        },
    )
    assert r_vid.status_code == 201, r_vid.text
    vid_ev = r_vid.json()["evidence"]
    r_tx = client.post(
        f"/api/cases/{cid}/evidence/{vid_ev['id']}/attach-transcript",
        json={
            "transcript_text": "[00:05] We notified management on 2026-07-14 about the leak.\n[01:12] They acknowledged $625.00 in repairs.",
            "source_kind": "audio_video",
            "model_label": "Whisper Local (test)",
            "timestamps": [
                {"time": "00:05", "note": "Notified management about leak"},
                {"time": "01:12", "note": "Acknowledged $625.00 repairs"},
            ],
        },
    )
    assert r_tx.status_code == 201, r_tx.text
    tx_data = r_tx.json()
    tx_ev = tx_data["evidence"]
    assert tx_ev["doc_status"] == "draft"
    assert tx_data["parent_bates"] == vid_ev["bates_number"]
    # Verify parent media exhibit now links directly to the new transcript Bates number & has timestamps
    updated_vid = [e for e in tx_data["case"]["evidence_items"] if e["id"] == vid_ev["id"]][0]
    assert updated_vid["linked_transcript_bates"] == tx_ev["bates_number"]
    assert "01:12" in updated_vid["media_timestamps_json"]
    # Verify the sealed transcript file carries the mandatory UNVERIFIED DRAFT stamp
    r_tx_orig = client.get(f"/api/cases/{cid}/evidence/{tx_ev['id']}/original")
    assert r_tx_orig.status_code == 200
    assert b"UNVERIFIED AUTO-TRANSCRIPT" in r_tx_orig.content
    assert b"HUMAN REVIEW REQUIRED BEFORE COURT" in r_tx_orig.content

    # Verify inline Review & Edit endpoint saves corrected text, re-seals SHA-256, and refuses binary exhibits!
    r_bad_edit = client.put(
        f"/api/cases/{cid}/evidence/{email_ev['id']}/text",
        json={"text": "trying to alter an eml", "mark_reviewed": True},
    )
    assert r_bad_edit.status_code == 400
    r_tx_edit = client.put(
        f"/api/cases/{cid}/evidence/{tx_ev['id']}/text",
        json={
            "text": "UNVERIFIED AUTO-TRANSCRIPT (HUMAN REVIEWED)\n[00:05] We notified management on 2026-07-14 about the roof leak.\n[01:12] They acknowledged $625.00 in repairs.",
            "mark_reviewed": True,
        },
    )
    assert r_tx_edit.status_code == 200, r_tx_edit.text
    updated_tx = [e for e in r_tx_edit.json()["evidence_items"] if e["id"] == tx_ev["id"]][0]
    assert updated_tx["doc_status"] == "executed"
    assert updated_tx["hash_verified"] is True
    assert updated_tx["sha256_server"] != tx_ev["sha256_server"]
    r_tx_after = client.get(f"/api/cases/{cid}/evidence/{tx_ev['id']}/original")
    assert b"roof leak" in r_tx_after.content

    # 4. Compiled Trial Binder PDF contains EXHIBIT CROSS-REFERENCE MATRIX + linked transcript jump!
    r_pdf = client.post(f"/api/cases/{cid}/binder/pdf")
    assert r_pdf.status_code == 200, r_pdf.text
    bdoc = fitz.open(stream=r_pdf.content, filetype="pdf")
    full_pdf_text = "\n".join(p.get_text("text") for p in bdoc)
    bdoc.close()
    assert "EXHIBIT CROSS-REFERENCE MATRIX" in full_pdf_text
    assert f"Transcript:{tx_ev['bates_number']}" in full_pdf_text
    assert "UNVERIFIED AUTO-TRANSCRIPT" in full_pdf_text

    # 5. exhibit_list.docx renders the official 9-column AO 187 / LACIV 137 Exhibit Matrix table cleanly
    r_docx = client.post(
        f"/api/cases/{cid}/drafts/docx",
        json={"template_id": "exhibit_list", "include_spanish_summary": False},
    )
    assert r_docx.status_code == 200, r_docx.text
    doc = Document(io.BytesIO(r_docx.content))
    assert len(doc.tables) >= 2
    matrix_tbl = doc.tables[-1]
    header_cells = [c.text.strip() for c in matrix_tbl.rows[0].cells]
    assert header_cells == ["Ex. #", "Doc Date", "Neutral Description", "Pp", "Foundation / Basis", "ID", "Off.", "Ruling", "Adm."]
    table_text = "\n".join(c.text for row in matrix_tbl.rows for c in row.cells)
    assert f"Transcript:{tx_ev['bates_number']}" in table_text

    client.post(f"/api/cases/{cid}/reset-blank")
