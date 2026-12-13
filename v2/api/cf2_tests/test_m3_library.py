"""M3 tests: Law Library & Drafting Room (S05 rules, S06 Petition/Answer + Gate B + DOCX + Motion PDFs, S07 TRCP 145)."""
from __future__ import annotations

import io
import sys
from datetime import date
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


def _seed_library(c, role="defendant", tier="jp", with_contact=True):
    from cf2.db import SessionLocal
    from cf2.models import Case, Fact, Party

    cid = c.post("/api/v2/cases").json()["id"]
    with SessionLocal() as db:
        case = db.get(Case, cid)
        case.role = role
        case.court_tier = tier
        case.county = "Bexar County"
        case.posture = "served" if role == "defendant" else "pre_suit"
        case.current_station = "S05"
        case.unlocked = ["S01", "S02", "S03", "S04", "S05", "S06", "S07"]
        me = Party(
            case_id=cid, side=role, name="Denise Okafor" if role == "defendant" else "Sam Rivera",
            is_user=True, confirmed=True,
            address="1204 Elm St San Antonio TX 78201" if with_contact else "",
            phone="(210) 555-1234" if with_contact else "",
            email="denise@example.com" if with_contact else "",
        )
        other_side = "plaintiff" if role == "defendant" else "defendant"
        other = Party(case_id=cid, side=other_side, name="Midland Crest Funding LLC", confirmed=True)
        db.add_all([
            me, other,
            Fact(case_id=cid, kind="event", text="Served with debt-buyer citation", occurred_on=date(2026, 12, 2), confirmed=True),
            Fact(case_id=cid, kind="money", text="Disputed credit card balance", amount=3412.6, money_role="demand", confirmed=True),
        ])
        db.commit()
    return cid


def _docx_text(blob: bytes) -> str:
    doc = Document(io.BytesIO(blob))
    parts = [p.text for p in doc.paragraphs]
    for tbl in doc.tables:
        for row in tbl.rows:
            for cell in row.cells:
                parts.append(cell.text)
    return "\n".join(parts)


def test_s05_filters_rules_by_role_and_tier_and_gates_on_two_books(client):
    cid = _seed_library(client, role="defendant", tier="jp")
    s05 = client.get(f"/api/v2/cases/{cid}/stations/S05").json()
    ids = {b["id"] for b in s05["books"]}
    assert "trcp_92_94" in ids and "trcp_502_5" in ids
    assert "trcp_47" not in ids  # Plaintiff County/District rule excluded

    client.post(f"/api/v2/cases/{cid}/edu/S05")
    assert client.get(f"/api/v2/cases/{cid}/gate/S05").json()["passed"] is False

    client.post(f"/api/v2/cases/{cid}/stations/S05/rules/trcp_21c")
    client.post(f"/api/v2/cases/{cid}/stations/S05/rules/trcp_92_94")
    assert client.get(f"/api/v2/cases/{cid}/gate/S05").json()["passed"] is True
    assert client.post(f"/api/v2/cases/{cid}/advance", json={}).json()["current_station"] == "S06"


def test_s06_gate_b_strictly_enforces_trcp57_contact_info(client):
    cid = _seed_library(client, role="defendant", tier="jp", with_contact=False)
    client.post(f"/api/v2/cases/{cid}/stations/S06/claims", json={"code": "general_denial"})
    r = client.post(f"/api/v2/cases/{cid}/stations/S06/promote")
    assert r.status_code == 422
    missing = r.json()["detail"]["missing"]
    assert any("TRCP 57" in m for m in missing)


def test_s06_defendant_answer_promote_docx_and_motion_cabinet_pdf(client):
    cid = _seed_library(client, role="defendant", tier="jp", with_contact=True)
    # Pick General Denial + Limitations + Verified Denial
    for code in ("general_denial", "limitations", "verified_denial"):
        r = client.post(f"/api/v2/cases/{cid}/stations/S06/claims", json={"code": code})
        assert r.status_code == 200

    # Promote DRAFT -> FINAL
    prom = client.post(f"/api/v2/cases/{cid}/stations/S06/promote")
    assert prom.status_code == 200 and prom.json()["status"] == "final"

    # Download clerk-acceptable .docx
    resp = client.get(f"/api/v2/cases/{cid}/stations/S06/docx")
    assert resp.status_code == 200
    text = _docx_text(resp.content)
    assert "DEFENDANT'S ORIGINAL ANSWER" in text
    assert "GENERAL DENIAL (TRCP 92)" in text
    assert "AFFIRMATIVE DEFENSES (TRCP 94)" in text
    assert "CERTIFICATE OF SERVICE (TRCP 21a)" in text
    assert "(210) 555-1234" in text and "denise@example.com" in text
    assert "SHA" not in text and "[MISSING" not in text

    # Motion cabinet fillable PDF endpoint works
    pdf = client.get("/api/v2/motion-templates/tx_transfer_venue/pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")


def test_s06_plaintiff_petition_docx_formats_2_decimal_money(client):
    cid = _seed_library(client, role="plaintiff", tier="jp", with_contact=True)
    client.post(f"/api/v2/cases/{cid}/stations/S06/claims", json={"code": "breach_of_contract"})
    prom = client.post(f"/api/v2/cases/{cid}/stations/S06/promote")
    assert prom.status_code == 200 and prom.json()["status"] == "final"

    resp = client.get(f"/api/v2/cases/{cid}/stations/S06/docx")
    assert resp.status_code == 200
    text = _docx_text(resp.content)
    assert "PLAINTIFF'S ORIGINAL PETITION" in text
    assert "$3,412.60" in text
    assert "SHA" not in text and "[MISSING" not in text


def test_s07_trcp145_fee_waiver_docx_and_gate(client):
    cid = _seed_library(client, role="defendant", tier="jp", with_contact=True)
    from cf2.db import SessionLocal
    from cf2.models import Case

    with SessionLocal() as db:
        db.get(Case, cid).current_station = "S07"
        db.commit()

    client.post(f"/api/v2/cases/{cid}/edu/S07")
    assert client.get(f"/api/v2/cases/{cid}/gate/S07").json()["passed"] is False

    # Waiver without a reason still blocks gate
    client.put(f"/api/v2/cases/{cid}/stations/S07", json={"fee_path": "fee_waiver"})
    assert client.get(f"/api/v2/cases/{cid}/gate/S07").json()["passed"] is False

    # Tapping public benefits passes gate and generates TRCP 145 docx
    client.put(f"/api/v2/cases/{cid}/stations/S07", json={"public_benefits": True, "household_size": "3"})
    assert client.get(f"/api/v2/cases/{cid}/gate/S07").json()["passed"] is True

    resp = client.get(f"/api/v2/cases/{cid}/stations/S07/docx")
    assert resp.status_code == 200
    text = _docx_text(resp.content)
    assert "STATEMENT OF INABILITY TO AFFORD PAYMENT OF COURT COSTS (TRCP 145)" in text
    assert "Household size: 3" in text

    adv = client.post(f"/api/v2/cases/{cid}/advance", json={})
    assert adv.status_code == 200 and adv.json()["current_station"] == "S08"


def test_s06_verified_example_build_map_and_pdf_comparator(client):
    import fitz

    cid = _seed_library(client, role="defendant", tier="jp", with_contact=True)
    s06 = client.get(f"/api/v2/cases/{cid}/stations/S06").json()
    assert "Verified Example" in s06["verified_example"]["title"]
    assert len(s06["build_map"]) >= 5

    # 1. User uploads a PDF with an unredacted SSN and missing Certificate of Service -> fails readiness
    bad_doc = fitz.open()
    bad_doc.new_page(width=612, height=792).insert_text((72, 72), "My Answer. SSN 123-45-6789.")
    r_bad = client.post(f"/api/v2/cases/{cid}/stations/S06/compare-pdf", files={"file": ("bad.pdf", bad_doc.tobytes(), "application/pdf")})
    assert r_bad.status_code == 200
    cmp_bad = r_bad.json()["pdf_compare"]
    assert cmp_bad["ready"] is False
    by_id = {c["id"]: c["ok"] for c in cmp_bad["checks"]}
    assert by_id["redaction"] is False

    # 2. User uploads a clean, complete Letter-size PDF -> passes 8/8 and auto-promotes to FINAL
    good_doc = fitz.open()
    good_text = (
        "CAUSE NO. 26-JC2-01877\n"
        "MIDLAND CREST FUNDING LLC, Plaintiff v. DENISE OKAFOR, Defendant\n"
        "IN THE JUSTICE COURT, BEXAR COUNTY, TEXAS\n\n"
        "DEFENDANT'S ORIGINAL ANSWER\n"
        "Pursuant to TRCP 92, Defendant generally denies all allegations.\n"
        "Respectfully submitted,\n/s/ Denise Okafor\n1204 Elm St, San Antonio, TX 78201\n(210) 555-1234 | denise@example.com\n\n"
        "CERTIFICATE OF SERVICE (TRCP 21a)\nServed on Plaintiff via eFileTexas."
    )
    good_doc.new_page(width=612, height=792).insert_textbox(fitz.Rect(72, 72, 540, 720), good_text)
    r_good = client.post(f"/api/v2/cases/{cid}/stations/S06/compare-pdf", files={"file": ("answer.pdf", good_doc.tobytes(), "application/pdf")})
    assert r_good.status_code == 200
    body = r_good.json()
    assert body["pdf_compare"]["ready"] is True
    assert body["pdf_compare"]["score"] == "8 / 8"
    assert body["status"] == "final"
