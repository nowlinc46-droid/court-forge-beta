"""Regression tests for Civil E2E Document Gates & Statutory Clock Audit Fixes."""
from __future__ import annotations

import importlib
import sys
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CF2_DATABASE_URL", f"sqlite:///{tmp_path / 'civil_gates.db'}")
    monkeypatch.setenv("CF2_VAULT_DIR", str(tmp_path / "vault"))
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "off")
    for mod in [m for m in list(sys.modules) if m == "cf2" or m.startswith("cf2.")]:
        sys.modules.pop(mod, None)
    main = importlib.import_module("cf2.main")
    with TestClient(main.app) as c:
        yield c


def _make_pdf_bytes(text: str = "Texas Court Document") -> bytes:
    import fitz
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    out = doc.tobytes()
    doc.close()
    return out


def _prep_case(client: TestClient, role: str, tier: str) -> str:
    c = client.post("/api/v2/cases?track=civil").json()
    cid = c["id"]
    client.put(f"/api/v2/cases/{cid}/stations/S01", json={"role": role, "court_tier": tier, "posture": "pre_suit", "unlock_prep": True})
    for sid in ("S01", "S02", "S03", "S04", "S05", "S06", "S07", "S08", "S09", "S10"):
        client.post(f"/api/v2/cases/{cid}/edu/{sid}")
    # Unlock S08-S10 directly via DB so we can test each gate in isolation
    db_mod = importlib.import_module("cf2.db")
    models = importlib.import_module("cf2.models")
    with db_mod.SessionLocal() as db:
        case = db.get(models.Case, cid)
        case.unlocked = ["S01", "S02", "S03", "S04", "S05", "S06", "S07", "S08", "S09", "S10"]
        db.commit()
    return cid


def test_statutory_clocks_542a_61d_ttca_6mo_trcp107h_and_eviction_anchor(client):
    clocks = importlib.import_module("cf2.clocks")

    # 1. Ins. Code § 542A.003 = 61 days (vs § 541.154 = 60 days)
    c541 = clocks.notice_deadline("insurance_60", date(2026, 4, 1))
    c542a = clocks.notice_deadline("insurance_542a_61", date(2026, 4, 1))
    assert "541.154" in c541.rule_cite
    assert "542A.003" in c542a.rule_cite
    assert (c542a.due_date - date(2026, 4, 1)).days >= 61
    assert c542a.due_date >= c541.due_date

    # 2. TTCA § 101.101 = exact 6 calendar months (Jan 31 -> Jul 31; Mar 1 -> Sep 1)
    assert clocks.add_months(date(2026, 1, 31), 6) == date(2026, 7, 31)
    assert clocks.add_months(date(2026, 8, 31), 6) == date(2027, 2, 28)
    ttca = clocks.notice_deadline("ttca_180", date(2026, 3, 1))
    assert ttca.due_date == date(2026, 9, 1)  # 184 days, exact 6 calendar months

    # 3. TRCP 107(h): 10 full days on file exclusive of filing day & judgment day -> +11 days
    r_day10 = clocks.return_on_file_10_day_ready(date(2026, 6, 1), today=date(2026, 6, 11))
    assert r_day10["ready"] is False
    assert r_day10["earliest_default_date"] == "2026-06-12"
    r_day11 = clocks.return_on_file_10_day_ready(date(2026, 6, 1), today=date(2026, 6, 12))
    assert r_day11["ready"] is True

    # 4. Eviction trial bound anchors to petition_filed_on when provided
    ev_clk = clocks.eviction_trial_bound(served_on=date(2026, 6, 10), petition_filed_on=date(2026, 6, 1))
    assert ev_clk.trigger_date == date(2026, 6, 1)
    assert ev_clk.due_date == date(2026, 6, 22)


def test_defendant_s09_greens_with_confirmed_citation_without_return_of_service(client):
    cid = _prep_case(client, role="defendant", tier="county")
    # Upload served citation + confirm PENDING fields
    r1 = client.post(
        f"/api/v2/cases/{cid}/stations/S09/issued-citation",
        files={"file": ("served_citation.pdf", b"%PDF-1.4 Citation Cause 2026-CV-001", "application/pdf")},
    )
    assert r1.status_code == 200
    r2 = client.post(
        f"/api/v2/cases/{cid}/stations/S09/issued-citation/confirm",
        json={"cause_number": "2026-CV-001", "served_on": (date.today() - timedelta(days=5)).isoformat()},
    )
    assert r2.status_code == 200

    # Set Defendant TRCP 21a Answer service method & date
    r3 = client.put(
        f"/api/v2/cases/{cid}/stations/S09",
        json={"method": "efile_eservice", "served_on": (date.today() - timedelta(days=2)).isoformat()},
    )
    assert r3.status_code == 200

    # Evaluate S09 gate: must PASS for Defendant without Return of Service
    db_mod = importlib.import_module("cf2.db")
    models = importlib.import_module("cf2.models")
    machine = importlib.import_module("cf2.machine")
    with db_mod.SessionLocal() as db:
        case = db.get(models.Case, cid)
        missing = machine.evaluate_gate(db, case, "S09")
        assert missing == []
        assert "S10" in (case.unlocked or [])


def test_s08_requires_cis_for_county_district_plaintiff_but_not_jp(client):
    db_mod = importlib.import_module("cf2.db")
    models = importlib.import_module("cf2.models")
    machine = importlib.import_module("cf2.machine")

    # County Plaintiff: missing CIS blocks S08 even after Petition receipt uploaded
    cid_county = _prep_case(client, role="plaintiff", tier="county")
    client.post(
        f"/api/v2/cases/{cid_county}/stations/S08/receipt",
        files={"file": ("petition_receipt.pdf", _make_pdf_bytes("eFileTexas Receipt Cause 2026-CV-001"), "application/pdf")},
    )
    with db_mod.SessionLocal() as db:
        case = db.get(models.Case, cid_county)
        missing = machine.evaluate_gate(db, case, "S08")
        assert any("TRCP 78a" in m for m in missing)

    # Upload CIS companion -> S08 passes
    r_cis = client.post(
        f"/api/v2/cases/{cid_county}/stations/S08/companion",
        data={"doc_kind": "civil_case_info_sheet"},
        files={"file": ("cis_78a.pdf", _make_pdf_bytes("Civil Case Information Sheet"), "application/pdf")},
    )
    assert r_cis.status_code == 200
    with db_mod.SessionLocal() as db:
        case = db.get(models.Case, cid_county)
        assert machine.evaluate_gate(db, case, "S08") == []

    # JP Plaintiff: CIS exempt -> Petition receipt alone greens S08
    cid_jp = _prep_case(client, role="plaintiff", tier="jp")
    client.post(
        f"/api/v2/cases/{cid_jp}/stations/S08/receipt",
        files={"file": ("jp_receipt.pdf", _make_pdf_bytes("JP eFile Receipt"), "application/pdf")},
    )
    with db_mod.SessionLocal() as db:
        case = db.get(models.Case, cid_jp)
        assert machine.evaluate_gate(db, case, "S08") == []


def test_s10_fork_b_enforces_answer_passed_trcp107h_and_scra_upload(client):
    from cf2 import clocks

    cid = _prep_case(client, role="plaintiff", tier="county")
    today = clocks.today_tx()

    # Disallowed extension rejected (422)
    bad = client.post(
        f"/api/v2/cases/{cid}/stations/S09/return",
        files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
    )
    assert bad.status_code == 422

    # Serve 5 days ago (Answer deadline NOT passed yet) + Return filed today (< 10d TRCP 107(h))
    client.put(f"/api/v2/cases/{cid}/stations/S09", json={"method": "constable", "served_on": (today - timedelta(days=5)).isoformat()})
    client.post(
        f"/api/v2/cases/{cid}/stations/S09/return",
        data={"return_filed_on": today.isoformat()},
        files={"file": ("return.pdf", b"%PDF-1.4 Return of Service", "application/pdf")},
    )

    # Checkbox-only SCRA + Last Known Address MUST NOT allow Default Packet (409)
    client.put(f"/api/v2/cases/{cid}/stations/S10", json={"scra_checked": True, "last_known_address": True})
    blocked = client.post(
        f"/api/v2/cases/{cid}/stations/S10/default-packet",
        files={"file": ("default.pdf", b"%PDF-1.4 Default Motion", "application/pdf")},
    )
    assert blocked.status_code == 409
    blockers = " ".join(blocked.json()["detail"]["blockers"])
    assert "Answer deadline" in blockers
    assert "TRCP 107(h)" in blockers
    assert "SCRA" in blockers

    # Now set service 40 days ago (Answer deadline passed) + Return filed 15 days ago (TRCP 107(h) satisfied) + upload SCRA Affidavit
    client.put(
        f"/api/v2/cases/{cid}/stations/S09",
        json={
            "served_on": (today - timedelta(days=40)).isoformat(),
            "return_filed_on": (today - timedelta(days=15)).isoformat(),
        },
    )
    r_scra = client.post(
        f"/api/v2/cases/{cid}/stations/S10/scra-affidavit",
        files={"file": ("dmdc_scra.pdf", b"%PDF-1.4 DMDC SCRA", "application/pdf")},
    )
    assert r_scra.status_code == 200
    assert r_scra.json()["default_eligible"] is True

    # Now Default Judgment Motion Packet succeeds (200) and S10 gate passes
    ok = client.post(
        f"/api/v2/cases/{cid}/stations/S10/default-packet",
        files={"file": ("default_stamped.pdf", b"%PDF-1.4 Default Motion", "application/pdf")},
    )
    assert ok.status_code == 200
    assert ok.json()["fork_status"] == "default_filed"

    db_mod = importlib.import_module("cf2.db")
    models = importlib.import_module("cf2.models")
    machine = importlib.import_module("cf2.machine")
    with db_mod.SessionLocal() as db:
        case = db.get(models.Case, cid)
        assert machine.evaluate_gate(db, case, "S10") == []
