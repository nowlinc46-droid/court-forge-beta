"""M6 tests: Stations 11-15 interactive actions, gates, and clerk-acceptable .docx generators."""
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


def _docx_text(blob: bytes) -> str:
    doc = Document(io.BytesIO(blob))
    return "\n".join([p.text for p in doc.paragraphs] + [c.text for t in doc.tables for r in t.rows for c in r.cells])


def test_m6_full_stations_11_to_15_gates_and_docx(client):
    from cf2.db import SessionLocal
    from cf2.models import Case, Exhibit, Fact, Party

    cid = client.post("/api/v2/cases").json()["id"]
    with SessionLocal() as db:
        c = db.get(Case, cid)
        c.role = "defendant"
        c.court_tier = "jp"
        c.county = "Bexar County"
        c.posture = "answered"
        c.current_station = "S11"
        c.unlocked = [f"S{n:02d}" for n in range(1, 16)]
        db.add_all([
            Party(case_id=cid, side="defendant", name="Denise Okafor", is_user=True, confirmed=True,
                  address="1204 Elm St", phone="(210) 555-1234", email="denise@example.com"),
            Party(case_id=cid, side="plaintiff", name="Midland Crest Funding LLC", confirmed=True),
            Party(case_id=cid, side="witness", name="James Porter", confirmed=True),
            Fact(case_id=cid, kind="event", text="Account closed in 2019", confirmed=True),
            Exhibit(case_id=cid, locker_no=1, label="2019 Bank Statement", filename="bank.png"),
        ])
        db.commit()

    # S11 Discovery: add received Admissions item -> 30d clock & gate passes
    client.post(f"/api/v2/cases/{cid}/edu/S11")
    assert client.get(f"/api/v2/cases/{cid}/gate/S11").json()["passed"] is False
    r11 = client.post(f"/api/v2/cases/{cid}/m6/discovery", json={"direction": "received", "kind": "admissions", "served_on": "2026-12-02"})
    assert r11.status_code == 201 and len(r11.json()["discovery_items"]) == 1
    assert client.get(f"/api/v2/cases/{cid}/gate/S11").json()["passed"] is True
    assert client.post(f"/api/v2/cases/{cid}/advance", json={}).json()["current_station"] == "S12"

    # S12 Dispositive / Mediation -> MSJ response docx & advance to S13
    client.post(f"/api/v2/cases/{cid}/edu/S12")
    assert client.get(f"/api/v2/cases/{cid}/gate/S12").json()["passed"] is False
    client.put(f"/api/v2/cases/{cid}/m6/state", json={"mediation_status": "no_settlement", "msj_status": "no_evidence"})
    assert client.get(f"/api/v2/cases/{cid}/gate/S12").json()["passed"] is True
    assert client.post(f"/api/v2/cases/{cid}/advance", json={"event": "FACT_ISSUES"}).json()["current_station"] == "S13"

    # S13 Trial Prep -> Jury Demand + Trial Binder docx & advance to S14
    client.post(f"/api/v2/cases/{cid}/edu/S13")
    client.put(f"/api/v2/cases/{cid}/m6/state", json={"trial_mode": "jury"})
    assert client.get(f"/api/v2/cases/{cid}/gate/S13").json()["passed"] is True
    assert client.post(f"/api/v2/cases/{cid}/advance", json={}).json()["current_station"] == "S14"

    # S14 Trial Floor -> rehearse 2 steps & advance to S15
    client.post(f"/api/v2/cases/{cid}/edu/S14")
    assert client.get(f"/api/v2/cases/{cid}/gate/S14").json()["passed"] is False
    client.put(f"/api/v2/cases/{cid}/m6/state", json={"rehearse_step": 2})
    client.put(f"/api/v2/cases/{cid}/m6/state", json={"rehearse_step": 4})
    assert client.get(f"/api/v2/cases/{cid}/gate/S14").json()["passed"] is True
    assert client.post(f"/api/v2/cases/{cid}/advance", json={}).json()["current_station"] == "S15"

    # Verify all key M6 .docx builders generate clean Texas filings with zero SHA/[MISSING
    for kind, expected in [
        ("jp_discovery_leave", "TRCP 500.9"),
        ("initial_disclosures", "TRCP 194.2"),
        ("nonsuit", "TRCP 162"),
        ("msj_response", "TRCP 166a"),
        ("jury_demand", "TRCP 504.1"),
        ("trial_binder", "2019 Bank Statement"),
        ("new_trial", "TRCP 505.3"),
        ("notice_of_appeal", "TRCP 506.1"),
        ("abstract_of_judgment", "ABSTRACT OF JUDGMENT"),
    ]:
        resp = client.get(f"/api/v2/cases/{cid}/m6/docx/{kind}")
        assert resp.status_code == 200, kind
        txt = _docx_text(resp.content)
        assert expected in txt, kind
        assert "SHA" not in txt and "[MISSING" not in txt

    # Station 15 completion + Front-to-rear Station Assistant (offline fallback with PII redaction)
    ask = client.post(
        f"/api/v2/cases/{cid}/assistant",
        json={"station_id": "S15", "question": "What happens if I appeal? My SSN is 123-45-6789."},
    )
    assert ask.status_code == 200
    body = ask.json()
    assert body["provider"] == "offline" and body["pii_masked"] >= 1
    assert "123-45-6789" not in body["answer"]

    done = client.post(f"/api/v2/cases/{cid}/m6/complete")
    assert done.status_code == 200 and done.json()["current_station"] == "CLOSED"


def test_s12_to_s15_document_drops_sync_clocks_moot_trial_and_green_stage7(client):
    """End-to-end proof for S12 Mediation, S13 Trial Setting, S14 Exhibit List, S15 Final Judgment drops."""
    from cf2.db import SessionLocal
    from cf2.models import Case, Clock
    from sqlalchemy import select

    cid = client.post("/api/v2/cases").json()["id"]
    with SessionLocal() as db:
        c = db.get(Case, cid)
        c.role = "plaintiff"
        c.court_tier = "jp"
        c.posture = "answered"
        c.current_station = "S11"
        c.unlocked = [f"S{n:02d}" for n in range(1, 16)]
        db.commit()

    # Stage 7 should NOT be done before judgment or settlement
    pipe0 = client.get(f"/api/v2/cases/{cid}/pipeline").json()
    st7_0 = next(s for s in pipe0["stages"] if s["id"] == "courtroom")
    assert st7_0["status"] != "done"

    # 1. S12 Mediation Order drop with date -> syncs mediation clock on unified calendar
    r12 = client.post(
        f"/api/v2/cases/{cid}/m6/document",
        data={"station_id": "S12", "doc_type": "mediation_order", "doc_date": "2026-09-10"},
        files={"file": ("mediation_order.pdf", b"%PDF-1.4 mediation order", "application/pdf")},
    )
    assert r12.status_code == 200
    assert "mediation_order" in r12.json()["documents"]

    # 2. S13 Trial Setting drop with date -> syncs trial_date + 14d JP jury_demand clock
    r13 = client.post(
        f"/api/v2/cases/{cid}/m6/document",
        data={"station_id": "S13", "doc_type": "trial_setting", "doc_date": "2026-10-15"},
        files={"file": ("trial_setting.pdf", b"%PDF-1.4 notice of trial setting", "application/pdf")},
    )
    assert r13.status_code == 200
    assert "trial_setting" in r13.json()["documents"]
    with SessionLocal() as db:
        s13_kinds = {cl.kind for cl in db.scalars(select(Clock).where(Clock.case_id == cid, Clock.station_id == "S13")).all()}
    assert s13_kinds == {"trial_date", "jury_demand"}

    # 3. S14 Exhibit & Witness List drop
    r14 = client.post(
        f"/api/v2/cases/{cid}/m6/document",
        data={"station_id": "S14", "doc_type": "exhibit_witness_list", "doc_date": "2026-10-01"},
        files={"file": ("exhibit_witness_list.pdf", b"%PDF-1.4 exhibit list", "application/pdf")},
    )
    assert r14.status_code == 200
    assert "exhibit_witness_list" in r14.json()["documents"]

    # 4. S15 Signed Final Judgment drop -> greens Stage 7 & arms 21d JP Appeal clock on unified calendar
    r15 = client.post(
        f"/api/v2/cases/{cid}/m6/document",
        data={"station_id": "S15", "doc_type": "final_judgment", "doc_date": "2026-10-20"},
        files={"file": ("signed_judgment.pdf", b"%PDF-1.4 signed final judgment", "application/pdf")},
    )
    assert r15.status_code == 200
    assert "final_judgment" in r15.json()["documents"]

    pipe1 = client.get(f"/api/v2/cases/{cid}/pipeline").json()
    st7_1 = next(s for s in pipe1["stages"] if s["id"] == "courtroom")
    assert st7_1["status"] == "done"

    with SessionLocal() as db:
        appeal_cl = db.scalars(select(Clock).where(Clock.case_id == cid, Clock.station_id == "S15", Clock.kind == "appeal")).first()
    assert appeal_cl is not None
    assert "TRCP 506.1" in appeal_cl.rule_cite
    assert appeal_cl.due_date.isoformat() == "2026-11-10"  # 2026-10-20 + 21 days = Tue Nov 10

    # 5. S12 Settlement / Nonsuit drop moots pending S13 trial/jury clocks
    r_settle = client.post(
        f"/api/v2/cases/{cid}/m6/document",
        data={"station_id": "S12", "doc_type": "settlement_nonsuit", "doc_date": "2026-10-05"},
        files={"file": ("rule11_settlement.pdf", b"%PDF-1.4 rule 11 settlement", "application/pdf")},
    )
    assert r_settle.status_code == 200
    with SessionLocal() as db:
        s13_after = db.scalars(select(Clock).where(Clock.case_id == cid, Clock.station_id == "S13")).all()
    assert s13_after == []
