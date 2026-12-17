"""Tier 1 Services verification tests:
- 42-Doc Blank-Fill-Drop + Scanner Pre-Flight (Certificate of Service / Conference gates)
- Door B Appeal Bond & Door C Writ Eligibility calculators
- Paid Binder Preview (single-summed total + transparent price)
- RFC 5545 .ics Calendar export
- 2-Step PENDING Trial Setting parser -> user Accept/Cut -> commit (zero silent writes)
"""
from __future__ import annotations

import sys
from pathlib import Path

import fitz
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


def _make_pdf(lines: list[str]) -> bytes:
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    y = 72
    for ln in lines:
        page.insert_text((72, y), ln, fontsize=10, fontname="helv")
        y += 16
    blob = doc.tobytes()
    doc.close()
    return blob


def test_tier1_42_doc_scanner_enforces_motion_gates(client):
    """Scanning a Library-42 motion (tx_26_motion_to_compel) requires Certificate of Service & Certificate of Conference."""
    cid = client.post("/api/v2/cases").json()["id"]
    client.put(f"/api/v2/cases/{cid}/stations/S01", json={"role": "plaintiff", "court_tier": "county", "county": "Travis", "posture": "pre_suit", "unlock_prep": True})

    # Missing Certificate of Service & Conference -> halts!
    bad_motion = _make_pdf([
        "IN THE COUNTY COURT AT LAW OF TRAVIS COUNTY, TEXAS",
        "MOTION TO COMPEL DISCOVERY",
        "Plaintiff requests an order compelling responses.",
        "/s/ Tamara Ellis · tamara@example.com · 512-555-0199",
    ])
    r_bad = client.post(
        f"/api/v2/cases/{cid}/preflight/inspect",
        files={"file": ("motion_compel.pdf", bad_motion, "application/pdf")},
        data={"filing_code": "Motion to Compel", "doc_id": "tx_26_motion_to_compel"},
    ).json()
    assert r_bad["ready"] is False
    failed_ids = {c["id"] for c in r_bad["checks"] if not c["passed"]}
    assert "cert_of_service" in failed_ids or "cert_of_conference" in failed_ids

    # Complete motion with both certificates -> earns green stamp!
    good_motion = _make_pdf([
        "IN THE COUNTY COURT AT LAW OF TRAVIS COUNTY, TEXAS",
        "MOTION TO COMPEL DISCOVERY",
        "Certificate of Conference: Plaintiff conferred with Defendant on December 1, 2026.",
        "Certificate of Service: Served on Defendant via eFileTexas under TRCP 21a.",
        "/s/ Tamara Ellis · tamara@example.com · 512-555-0199",
    ])
    r_good = client.post(
        f"/api/v2/cases/{cid}/preflight/inspect",
        files={"file": ("motion_compel_ready.pdf", good_motion, "application/pdf")},
        data={"filing_code": "Motion to Compel", "doc_id": "tx_26_motion_to_compel"},
    ).json()
    assert r_good["ready"] is True, r_good
    assert r_good["passed"] == r_good["total"] >= 8


def test_tier1_exit_doors_binder_preview_ics_and_pending_trial_setting(client):
    """Verify Door B/C math, Binder preview, .ics export, and 2-step PENDING Trial Setting parse->commit."""
    cid = client.post("/api/v2/cases").json()["id"]
    client.put(f"/api/v2/cases/{cid}/stations/S01", json={"role": "defendant", "court_tier": "jp", "county": "Travis", "posture": "pre_suit", "unlock_prep": True})
    client.post(f"/api/v2/cases/{cid}/money", json={"money_type": "counterclaim_damages", "amount": 4340.0, "description": "Counterclaim damages", "confirmed": True})
    client.put(f"/api/v2/cases/{cid}/m6/state", json={"judgment_outcome": "plaintiff_won", "judgment_amount": 4340.0})
    client.put(f"/api/v2/cases/{cid}/back-wings", json={"judgment_on": "2026-12-01"})

    # 1. Door B (JP Defendant 2x bond = $8,680) & Door C (TRCP 627 30-day Writ)
    doors = client.get(f"/api/v2/cases/{cid}/services/exit-doors").json()
    assert doors["is_jp"] is True
    assert doors["door_b_appeal"]["bond_amount"] == 8680.0
    assert doors["door_b_appeal"]["due_date"] == "2026-12-22"
    assert doors["door_c_enforcement"]["abstract_ready"] is True
    assert doors["door_c_enforcement"]["writ_eligible_on"] == "2026-12-31"

    # 2. Binder Preview (transparent price + single-summed total + beta_earned gate active by default)
    prev = client.get(f"/api/v2/cases/{cid}/binder/preview").json()
    assert prev["claimed_total"] == 4340.0
    assert prev["price_display"] == "$100.00"
    assert prev["paywall_mode"] == "beta_earned"
    assert prev["unlocked"] is False
    assert prev["pipeline_earned"] is False

    # 3. 2-Step PENDING Trial Setting Parser (zero silent writes before commit!)
    ts_pdf = _make_pdf([
        "NOTICE OF TRIAL SETTING — JUSTICE COURT PRECINCT 2",
        "Bench Trial is set for February 18, 2027 at 9:00 a.m.",
        "Court-Ordered Mediation Deadline: January 25, 2027.",
    ])
    parsed = client.post(
        f"/api/v2/cases/{cid}/services/trial-setting/parse",
        files={"file": ("notice_trial_setting.pdf", ts_pdf, "application/pdf")},
    )
    assert parsed.status_code == 200, parsed.text
    p_data = parsed.json()
    assert p_data["status"] == "pending"
    fields_by_id = {f["field"]: f["value"] for f in p_data["pending_fields"]}
    assert fields_by_id["trial_on"] == "2027-02-18"
    assert fields_by_id["mediation_due"] == "2027-01-25"

    # BEFORE commit: back_wing_dates.trial_on MUST still be None!
    bw_before = client.get(f"/api/v2/cases/{cid}/m6").json()
    assert bw_before["dates"]["trial_on"] is None

    # Commit ONLY trial_on (user cut mediation_due)
    committed = client.post(
        f"/api/v2/cases/{cid}/services/trial-setting/commit",
        json={"order_id": p_data["order_id"], "accepted_fields": [{"field": "trial_on", "value": "2027-02-18"}]},
    )
    assert committed.status_code == 200, committed.text
    assert committed.json()["status"] == "completed"

    bw_after = client.get(f"/api/v2/cases/{cid}/m6").json()
    assert bw_after["dates"]["trial_on"] == "2027-02-18"
    assert "trial_setting" in bw_after["documents"]

    # 4. .ics Calendar Export contains the confirmed trial setting
    ics = client.get(f"/api/v2/cases/{cid}/calendar.ics")
    assert ics.status_code == 200
    assert "BEGIN:VCALENDAR" in ics.text
    assert "DTSTART;VALUE=DATE:20270218" in ics.text
    assert "BEGIN:VALARM" in ics.text

    # 5. Single Clock Truth: S03 Calendar clocks count == Pipeline Stage 2 computed clocks count
    client.put(
        f"/api/v2/cases/{cid}/stations/S03",
        json={"claim_decision": {"id": "debt_contract", "decision": "applies", "trigger_date": "2026-06-01"}},
    )
    s03 = client.get(f"/api/v2/cases/{cid}/stations/S03").json()
    pipe = {s["id"]: s for s in client.get(f"/api/v2/cases/{cid}/pipeline").json()["stages"]}
    assert f"{len(s03['clocks'])} computed Texas deadline clock" in pipe["clocks"]["truth_doc"], (s03["clocks"], pipe["clocks"])
