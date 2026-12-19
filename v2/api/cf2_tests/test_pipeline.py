"""Tests for strict document-truth ("No Document, No Green") 7-stage Texas pipeline & motion triggers."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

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


def test_no_document_no_green_and_stage2_clock_completion(client):
    c = client.post("/api/v2/cases").json()
    cid = c["id"]

    # 1. Setting posture="served" alone MUST NOT turn Intake, Clocks, Evidence, eFile, or Service green
    client.put(
        f"/api/v2/cases/{cid}/stations/S01",
        json={"role": "plaintiff", "court_tier": "county", "posture": "served", "unlock_prep": True},
    )
    p0 = client.get(f"/api/v2/cases/{cid}/pipeline").json()
    assert p0["completed_count"] == 0
    assert p0["active_stage"] == "intake"
    assert all(s["status"] != "done" for s in p0["stages"])

    # 2. Confirm a story fact -> Stage 1 (Intake) turns green; Stage 2 (Clocks) is now current
    s02 = client.post(
        f"/api/v2/cases/{cid}/stations/S02/story",
        json={"text": "My name is Alex Rivera. On 2025-05-01 Apex Roofing breached our written contract for $12,000."},
    ).json()
    for f in s02["facts"]:
        client.patch(f"/api/v2/cases/{cid}/facts/{f['id']}", json={"confirmed": True})

    p1 = client.get(f"/api/v2/cases/{cid}/pipeline").json()
    by_id = {s["id"]: s for s in p1["stages"]}
    assert by_id["intake"]["status"] == "done"
    assert by_id["clocks"]["status"] == "current"

    # 3. Compute a real Texas limitations clock on Stage 2 -> Stage 2 (Clocks) turns green!
    s03 = client.put(
        f"/api/v2/cases/{cid}/stations/S03",
        json={"claim_decision": {"id": "debt_contract", "decision": "applies", "trigger_date": "2025-05-01"}},
    ).json()
    assert len(s03["clocks"]) >= 1

    p2 = client.get(f"/api/v2/cases/{cid}/pipeline").json()
    by_id2 = {s["id"]: s for s in p2["stages"]}
    assert by_id2["clocks"]["status"] == "done"
    assert by_id2["evidence"]["status"] == "current"

    # 4. Deferring vault WITHOUT uploading an exhibit MUST NOT turn Evidence green
    client.put(f"/api/v2/cases/{cid}/stations/S04/defer", json={"deferred": True})
    p3 = client.get(f"/api/v2/cases/{cid}/pipeline").json()
    assert {s["id"]: s for s in p3["stages"]}["evidence"]["status"] != "done"

    # 5. Recording an opposing Answer Filing (with uploaded doc) -> Answer/Default turns green & triggers MSJ/Compel
    from cf2 import vault_storage

    ans_key = f"{cid}/opposing_answer.txt"
    vault_storage.put_bytes(ans_key, b"Defendant Original Answer - General Denial", content_type="text/plain")
    ans = client.post(
        f"/api/v2/cases/{cid}/filings/opposing-answer",
        json={"file_stamp_date": "2026-06-15", "receipt_key": ans_key, "summary": "General denial"},
    )
    assert ans.status_code == 201
    p4 = client.get(f"/api/v2/cases/{cid}/pipeline").json()
    assert {s["id"]: s for s in p4["stages"]}["answer_or_default"]["status"] == "done"
    m_by_id = {m["id"]: m for m in p4["motion_triggers"]}
    assert m_by_id["default_judgment"]["status"] == "not_triggered"
    assert m_by_id["summary_judgment"]["status"] == "triggered"
    assert m_by_id["motion_to_compel"]["status"] == "triggered"
    assert m_by_id["new_trial"]["status"] == "not_triggered"


def test_s10_fork_a_answer_and_fork_b_default_green_stage6(client):
    """Both S10 forks are operable: Fork A (Answer drop) and Fork B (Default packet drop) each green Stage 6 and moot the other."""
    # Fork A — Answer drop
    c1 = client.post("/api/v2/cases").json()["id"]
    client.put(f"/api/v2/cases/{c1}/stations/S01", json={"role": "plaintiff", "court_tier": "jp", "county": "Travis", "posture": "pre_suit", "unlock_prep": True})
    r_ans = client.post(
        f"/api/v2/cases/{c1}/stations/S10/answer",
        files={"file": ("def_answer.pdf", b"%PDF-1.4 Answer", "application/pdf")},
        data={"filed_on": "2026-12-10"},
    )
    assert r_ans.status_code == 200, r_ans.text
    d1 = r_ans.json()
    assert d1["fork_status"] == "answer_filed"
    assert d1["answer_filing"]["filed_on"] == "2026-12-10"
    p1 = {s["id"]: s for s in client.get(f"/api/v2/cases/{c1}/pipeline").json()["stages"]}
    assert p1["answer_or_default"]["status"] == "done"

    # Fork B — Default Judgment Packet drop
    c2 = client.post("/api/v2/cases").json()["id"]
    client.put(f"/api/v2/cases/{c2}/stations/S01", json={"role": "plaintiff", "court_tier": "jp", "county": "Travis", "posture": "pre_suit", "unlock_prep": True})
    from cf2.db import SessionLocal
    from cf2.models import Case

    with SessionLocal() as db:
        case = db.get(Case, c2)
        unlocked = list(case.unlocked or [])
        for station in ("S09", "S10"):
            if station not in unlocked:
                unlocked.append(station)
        case.unlocked = unlocked
        db.commit()
    service_setup = client.put(
        f"/api/v2/cases/{c2}/stations/S09",
        json={"method": "constable", "served_on": "2026-10-01"},
    )
    assert service_setup.status_code == 200, service_setup.text
    return_upload = client.post(
        f"/api/v2/cases/{c2}/stations/S09/return",
        files={"file": ("return_of_service.pdf", b"%PDF-1.4 Return", "application/pdf")},
        data={"return_filed_on": "2026-10-15"},
    )
    assert return_upload.status_code == 200, return_upload.text
    scra_upload = client.post(
        f"/api/v2/cases/{c2}/stations/S10/scra-affidavit",
        files={"file": ("scra_affidavit.pdf", b"%PDF-1.4 SCRA affidavit", "application/pdf")},
    )
    assert scra_upload.status_code == 200, scra_upload.text
    r_def = client.post(
        f"/api/v2/cases/{c2}/stations/S10/default-packet",
        files={"file": ("default_packet.pdf", b"%PDF-1.4 Default", "application/pdf")},
        data={"filed_on": "2026-12-12"},
    )
    assert r_def.status_code == 200, r_def.text
    d2 = r_def.json()
    assert d2["fork_status"] == "default_filed"
    assert d2["default_filing"]["filed_on"] == "2026-12-12"
    p2 = {s["id"]: s for s in client.get(f"/api/v2/cases/{c2}/pipeline").json()["stages"]}
    assert p2["answer_or_default"]["status"] == "done"

    # Stage 7 Courtroom drops: Trial Setting (S13) + Signed Final Judgment (S15) -> Stage 7 greens!
    r_ts = client.post(
        f"/api/v2/cases/{c1}/m6/document",
        data={"station_id": "S13", "doc_type": "trial_setting", "doc_date": "2027-02-15"},
        files={"file": ("trial_setting.pdf", b"%PDF-1.4 Trial Setting", "application/pdf")},
    )
    assert r_ts.status_code == 200, r_ts.text
    assert r_ts.json()["dates"]["trial_on"] == "2027-02-15"
    assert "trial_setting" in r_ts.json()["documents"]

    r_jg = client.post(
        f"/api/v2/cases/{c1}/m6/document",
        data={"station_id": "S15", "doc_type": "final_judgment", "doc_date": "2026-12-13"},
        files={"file": ("signed_judgment.pdf", b"%PDF-1.4 Final Judgment", "application/pdf")},
    )
    assert r_jg.status_code == 200, r_jg.text
    assert "final_judgment" in r_jg.json()["documents"]
    assert len(r_jg.json()["clocks"]["S15"]) >= 1
    p1_final = {s["id"]: s for s in client.get(f"/api/v2/cases/{c1}/pipeline").json()["stages"]}
    assert p1_final["courtroom"]["status"] == "done", p1_final["courtroom"]
