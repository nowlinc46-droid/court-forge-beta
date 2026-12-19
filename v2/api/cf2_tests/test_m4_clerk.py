"""M4 tests: Clerk's Hall (S08 E-Filing & Cause No., S09 Service & Answer Clock, S10 Default & Craddock Set-Aside)."""
from __future__ import annotations

import io
import sys
from pathlib import Path

import pytest
from docx import Document

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CF2_DATABASE_URL", f"sqlite:///{(tmp_path / 'cf2.db').as_posix()}")
    monkeypatch.setenv("CF2_VAULT_DIR", str(tmp_path / "vault"))
    monkeypatch.setenv("GEMINI_API_KEY", "")
    for mod in [m for m in list(sys.modules) if m == "cf2" or m.startswith("cf2.")]:
        del sys.modules[mod]
    from fastapi.testclient import TestClient
    from cf2.main import app

    with TestClient(app) as c:
        yield c


def _seed_clerk(c, role="plaintiff", tier="jp", draft_status="final"):
    from cf2.db import SessionLocal
    from cf2.models import Case, Filing, Party

    cid = c.post("/api/v2/cases").json()["id"]
    with SessionLocal() as db:
        case = db.get(Case, cid)
        case.role = role
        case.court_tier = tier
        case.county = "Bexar County"
        case.posture = "pre_suit" if role == "plaintiff" else "served"
        case.current_station = "S08"
        case.unlocked = ["S01", "S02", "S03", "S04", "S05", "S06", "S07", "S08"]
        db.add_all([
            Party(case_id=cid, side="plaintiff", name="Sam Rivera", is_user=(role == "plaintiff"), confirmed=True,
                  address="100 Main St", phone="(210) 555-0100", email="sam@example.com"),
            Party(case_id=cid, side="defendant", name="Denise Okafor", is_user=(role == "defendant"), confirmed=True,
                  address="1204 Elm St", phone="(210) 555-1234", email="denise@example.com"),
            Filing(case_id=cid, station_id="S06", doc_type="petition" if role == "plaintiff" else "answer", status=draft_status),
        ])
        db.commit()
    return cid


def _docx_text(blob: bytes) -> str:
    doc = Document(io.BytesIO(blob))
    return "\n".join([p.text for p in doc.paragraphs] + [c.text for t in doc.tables for r in t.rows for c in r.cells])


def test_s08_gate_c_blocks_without_final_draft_unless_filed_outside_app(client):
    cid = _seed_clerk(client, role="plaintiff", draft_status="draft")
    r = client.post(f"/api/v2/cases/{cid}/stations/S08/confirm-filed", json={"cause_number": "26-JC2-01877"})
    assert r.status_code == 422

    ok = client.post(f"/api/v2/cases/{cid}/stations/S08/confirm-filed", json={"cause_number": "26-JC2-01877", "filed_outside_app": True})
    assert ok.status_code == 200
    assert ok.json()["cause_number"] == "26-JC2-01877" and ok.json()["filing_status"] == "needs_proof"


def test_s08_receipt_upload_extracts_cause_number_and_advances_to_s09(client):
    cid = _seed_clerk(client, role="plaintiff", draft_status="final")
    client.post(f"/api/v2/cases/{cid}/edu/S08")
    assert client.get(f"/api/v2/cases/{cid}/gate/S08").json()["passed"] is False

    receipt = b"eFileTexas Accepted Envelope #99812\nCause No. 26-JC2-01877\nBexar County Justice Court"
    r = client.post(f"/api/v2/cases/{cid}/stations/S08/receipt", files={"file": ("efile_receipt.txt", receipt, "text/plain")})
    assert r.status_code == 200
    body = r.json()
    assert body["cause_number"] == "26-JC2-01877"
    assert body["filing_status"] == "filed" and body["receipt_uploaded"] is True
    assert client.get(f"/api/v2/cases/{cid}/gate/S08").json()["passed"] is True

    adv = client.post(f"/api/v2/cases/{cid}/advance", json={})
    assert adv.status_code == 200 and adv.json()["current_station"] == "S09"


def test_s09_plaintiff_service_computes_answer_clock_and_branches_to_s10(client):
    cid = _seed_clerk(client, role="plaintiff", tier="jp")
    receipt = b"eFileTexas Accepted Envelope #99812\nCause No. 26-JC2-01877\nBexar County Justice Court"
    client.post(f"/api/v2/cases/{cid}/stations/S08/receipt", files={"file": ("efile_receipt.txt", receipt, "text/plain")})
    client.post(f"/api/v2/cases/{cid}/edu/S08")
    client.post(f"/api/v2/cases/{cid}/advance", json={})

    client.post(f"/api/v2/cases/{cid}/edu/S09")
    assert client.get(f"/api/v2/cases/{cid}/gate/S09").json()["passed"] is False

    r_put = client.put(f"/api/v2/cases/{cid}/stations/S09", json={"method": "constable", "served_on": "2026-12-02"}).json()
    assert r_put["answer_clock"] is None
    assert client.get(f"/api/v2/cases/{cid}/gate/S09").json()["passed"] is False

    r = client.post(
        f"/api/v2/cases/{cid}/stations/S09/return",
        files={"file": ("return_of_service.txt", b"Signed Return of Service TRCP 501.3", "text/plain")},
    ).json()
    assert r["answer_clock"]["due_date"] == "2026-12-16"
    assert client.get(f"/api/v2/cases/{cid}/gate/S09").json()["passed"] is True

    # Branch to Default Desk (S10)
    adv = client.post(f"/api/v2/cases/{cid}/advance", json={"event": "ANSWER_MISSED"})
    assert adv.status_code == 200 and adv.json()["current_station"] == "S10"

    # S10 Default Judgment packet & DOCX (strict document-truth: SCRA upload + Default packet)
    client.post(f"/api/v2/cases/{cid}/edu/S10")
    assert client.get(f"/api/v2/cases/{cid}/gate/S10").json()["passed"] is False
    client.put(f"/api/v2/cases/{cid}/stations/S10", json={"scra_checked": True, "last_known_address": True, "damages_type": "liquidated"})
    assert client.get(f"/api/v2/cases/{cid}/gate/S10").json()["passed"] is False
    assert client.post(
        f"/api/v2/cases/{cid}/stations/S10/scra-affidavit",
        files={"file": ("scra.txt", b"DMDC Non-Military Certificate", "text/plain")},
    ).status_code == 200
    assert client.post(
        f"/api/v2/cases/{cid}/stations/S10/default-packet",
        files={"file": ("default_motion.txt", b"File-Stamped Default Judgment Motion", "text/plain")},
    ).status_code == 200
    assert client.get(f"/api/v2/cases/{cid}/gate/S10").json()["passed"] is True

    doc = client.get(f"/api/v2/cases/{cid}/stations/S10/docx")
    assert doc.status_code == 200
    text = _docx_text(doc.content)
    assert "PLAINTIFF'S MOTION FOR DEFAULT JUDGMENT" in text
    assert "TRCP 239a" in text


def test_s10_defendant_craddock_set_aside_clock_and_docx(client):
    cid = _seed_clerk(client, role="defendant", tier="jp")
    from cf2.db import SessionLocal
    from cf2.models import Case

    with SessionLocal() as db:
        c = db.get(Case, cid)
        c.current_station = "S10"
        c.unlocked = [*c.unlocked, "S09", "S10"]
        db.commit()

    client.post(f"/api/v2/cases/{cid}/edu/S10")
    r = client.put(
        f"/api/v2/cases/{cid}/stations/S10",
        json={"accident_mistake": True, "meritorious_defense": True, "no_delay": True, "judgment_on": "2026-12-01"},
    ).json()
    assert r["packet_ready"] is True
    assert r["set_aside_clock"]["due_date"] == "2026-12-15"  # 14 days JP TRCP 505.3

    doc = client.get(f"/api/v2/cases/{cid}/stations/S10/docx")
    assert doc.status_code == 200
    text = _docx_text(doc.content)
    assert "MOTION TO SET ASIDE DEFAULT JUDGMENT" in text
    assert "Craddock" in text

    adv = client.post(f"/api/v2/cases/{cid}/advance", json={"event": "SET_ASIDE"})
    assert adv.status_code == 200 and adv.json()["current_station"] == "S11"


def test_s08_searchable_letter_pdf_and_clerk_rejection_cure_loop(client):
    import fitz

    cid = _seed_clerk(client, role="plaintiff", tier="jp", draft_status="final")
    # Step [3]: Searchable 8.5x11 Letter-size PDF
    pdf_resp = client.get(f"/api/v2/cases/{cid}/stations/S08/pdf")
    assert pdf_resp.status_code == 200 and pdf_resp.content.startswith(b"%PDF")
    with fitz.open(stream=pdf_resp.content, filetype="pdf") as doc:
        assert doc[0].rect.width == 612 and doc[0].rect.height == 792
        txt = "\n".join(p.get_text() for p in doc)
        assert "PLAINTIFF'S ORIGINAL PETITION" in txt
        assert "SHA" not in txt and "[MISSING" not in txt

    # Steps [5], [8], [9]: Filing Code Guide + Clerk Rejection cure -> Clerk Accepted
    s08 = client.get(f"/api/v2/cases/{cid}/stations/S08").json()
    assert "Original Petition" in s08["filing_code_guide"]["primary"]

    rej = client.put(
        f"/api/v2/cases/{cid}/stations/S08/checklist",
        json={"envelope_status": "accepted", "clerk_status": "clerk_rejected", "rejection_reason": "wrong_code"},
    ).json()
    assert "TRCP 21(f)(6)" in rej["rejection_cure"]["fix"]

    acc = client.put(
        f"/api/v2/cases/{cid}/stations/S08/checklist",
        json={"clerk_status": "accepted", "file_stamp_date": "2026-12-10"},
    ).json()
    assert acc["filing_status"] == "filed" and acc["file_stamp_date"] == "2026-12-10"
