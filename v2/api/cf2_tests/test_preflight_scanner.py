"""Tests for the real Page-and-Line Texas eFileTexas Pre-Flight Scanner (preflight_scanner.py)."""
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
    p = doc.new_page(width=612, height=792)
    y = 72
    for ln in lines:
        p.insert_text((72, y), ln, fontsize=11)
        y += 18
    blob = doc.tobytes()
    doc.close()
    return blob


def test_preflight_scanner_halts_on_real_defect_and_earns_stamp_when_clean(client):
    c = client.post("/api/v2/cases").json()
    cid = c["id"]
    client.put(
        f"/api/v2/cases/{cid}/stations/S01",
        json={"role": "plaintiff", "court_tier": "county", "county": "Travis", "posture": "pre_suit", "unlock_prep": True},
    )
    s02 = client.post(
        f"/api/v2/cases/{cid}/stations/S02/story",
        json={"text": "My name is Alex Rivera. On 2025-05-01 Apex Roofing breached our written contract for $12,000."},
    ).json()
    for p in s02["parties"]:
        client.patch(f"/api/v2/cases/{cid}/parties/{p['id']}", json={"confirmed": True})
    for f in s02["facts"]:
        client.patch(f"/api/v2/cases/{cid}/facts/{f['id']}", json={"confirmed": True})

    # 1. Defective PDF containing unredacted SSN -> MUST HALT with exact page & line
    bad_pdf = _make_pdf([
        "IN THE COUNTY COURT AT LAW OF TRAVIS COUNTY, TEXAS",
        "Alex Rivera v. Apex Roofing",
        "Plaintiff claims damages of $12,000.00.",
        "Plaintiff SSN is 123-45-6789.",
        "/s/ Alex Rivera · alex@example.com · 512-555-0199",
    ])
    r_bad = client.post(
        f"/api/v2/cases/{cid}/preflight/inspect",
        files={"file": ("bad.pdf", bad_pdf, "application/pdf")},
        data={"filing_code": "Original Petition — Civil (New Case)"},
    ).json()
    assert r_bad["ready"] is False
    assert r_bad["halted_on"]["id"] == "redaction"
    assert r_bad["halted_on"]["page"] == 1
    assert r_bad["halted_on"]["line"] == 4

    # 2. Clean PDF with SSN redacted, matching caption, signature, and $12,000.00 -> EARNS GREEN STAMP (6/6)
    good_pdf = _make_pdf([
        "IN THE COUNTY COURT AT LAW OF TRAVIS COUNTY, TEXAS",
        "Alex Rivera v. Apex Roofing",
        "Plaintiff claims damages of $12,000.00.",
        "All sensitive data redacted per TRCP 21c.",
        "/s/ Alex Rivera · alex@example.com · 512-555-0199",
    ])
    r_good = client.post(
        f"/api/v2/cases/{cid}/preflight/inspect",
        files={"file": ("good.pdf", good_pdf, "application/pdf")},
        data={"filing_code": "Original Petition — Civil (New Case)"},
    ).json()
    assert r_good["ready"] is True
    assert r_good["passed"] == 6
    assert r_good["total"] == 6
    assert r_good["halted_on"] is None


def test_ledger_excludes_summary_total_and_scanner_ignores_template_caps(client):
    """Derived totals ($4,340 = $2,500 + $1,840) must never double-count; template caps ($20k/$250k) must not trip scanner."""
    c = client.post("/api/v2/cases").json()
    cid = c["id"]
    client.put(
        f"/api/v2/cases/{cid}/stations/S01",
        json={"role": "plaintiff", "court_tier": "jp", "county": "Dallas", "posture": "pre_suit", "unlock_prep": True},
    )
    # Seed line items + explicit derived total via money ledger API
    client.post(f"/api/v2/cases/{cid}/money", json={"money_type": "claimed", "amount": 2500.0, "description": "Roof repair invoice", "confirmed": True})
    client.post(f"/api/v2/cases/{cid}/money", json={"money_type": "claimed", "amount": 1840.0, "description": "Water damage cleanup", "confirmed": True})
    # Even if a derived total row is saved as 'claimed', compute_money_ledger must treat it as derived (never $8,680!)
    client.post(f"/api/v2/cases/{cid}/money", json={"money_type": "claimed", "amount": 4340.0, "description": "Total damages claimed", "confirmed": True})

    truth = client.get(f"/api/v2/cases/{cid}/truth").json()
    assert truth["money"]["claimed_total"] == 4340.0

    # Petition PDF includes Texas blank-form boilerplate ($20,000 JP cap & $250,000 TRCP 47) AND her real $4,340 total
    pet_pdf = _make_pdf([
        "IN THE JUSTICE COURT OF DALLAS COUNTY, TEXAS",
        "Justice Court (<= $20,000 - TRCP Part V) | Less than $250,000 (TRCP 47)",
        "Plaintiff seeks $4,340.00 in actual damages ($2,500.00 repair + $1,840.00 cleanup = $4,340.00 total).",
        "Prayer: Judgment for $4,340.00.",
        "/s/ Jane Doe · jane@example.com · 214-555-0144",
    ])
    res = client.post(
        f"/api/v2/cases/{cid}/preflight/inspect",
        files={"file": ("petition.pdf", pet_pdf, "application/pdf")},
        data={"filing_code": "Small Claims Petition (Justice Court)"},
    ).json()
    assert res["ready"] is True, res
    assert res["passed"] == 6
    assert res["total"] == 6

    # Immediately dropping an eFileTexas receipt must succeed (200), capture Cause #, unlock S09, and turn Stage 4 green
    receipt_pdf = _make_pdf([
        "eFileTexas.gov Filing Receipt",
        "Envelope #99104211 · Status: ACCEPTED",
        "Cause No. 26-JP2-04419",
    ])
    rec_resp = client.post(
        f"/api/v2/cases/{cid}/stations/S08/receipt",
        files={"file": ("efile_receipt.pdf", receipt_pdf, "application/pdf")},
    )
    assert rec_resp.status_code == 200, rec_resp.text
    rec_data = rec_resp.json()
    assert rec_data["receipt_uploaded"] is True
    assert rec_data["cause_number"] == "26-JP2-04419"
    pipe = client.get(f"/api/v2/cases/{cid}/pipeline").json()
    stage4 = next(s for s in pipe["stages"] if s["id"] == "efile")
    assert stage4["status"] == "done", stage4


def test_precinct_agent_capture_and_ascii_safe_pdfs(client):
    """Precinct & registered agent persist into SQLite/S02; JP forms & Binder PDF contain zero raw <= unicode glyphs."""
    c = client.post("/api/v2/cases").json()
    cid = c["id"]
    client.put(
        f"/api/v2/cases/{cid}/stations/S01",
        json={"role": "plaintiff", "court_tier": "jp", "county": "Travis", "posture": "pre_suit", "unlock_prep": True},
    )
    r_story = client.post(
        f"/api/v2/cases/{cid}/stations/S02/story",
        json={
            "text": (
                "My name is Tamara Ellis. I am suing Lone Star Movers LLC in Travis County Justice Court Precinct 2. "
                "Their registered agent is Mary Jones. They charged $2,500.00 and damaged my couch worth $1,840.00, "
                "for a total of $4,340.00. They offered $900.00 to settle."
            ),
            "mode": "typed",
        },
    )
    assert r_story.status_code == 200, r_story.text
    body = r_story.json()
    for p in body.get("parties", []):
        client.patch(f"/api/v2/cases/{cid}/parties/{p['id']}", json={"confirmed": True})
    for f in body.get("facts", []):
        client.patch(f"/api/v2/cases/{cid}/facts/{f['id']}", json={"confirmed": True})

    s02 = client.get(f"/api/v2/cases/{cid}/stations/S02").json()
    assert "Precinct 2" in (s02.get("court_name") or ""), s02
    assert any("Mary Jones" in (p.get("service_agent") or "") for p in s02.get("parties", [])), s02.get("parties")

    # Seed confirmed damages ($2,500 already extracted or add $1,840 + summary $4,340 + TRE 408 offer $900)
    # so binder cover & S02 single-sum verification is deterministic offline.
    cur_total = s02["matrix"]["claimed_total"]
    if cur_total == 0:
        client.post(f"/api/v2/cases/{cid}/money", json={"money_type": "claimed", "amount": 2500.0, "description": "Moving charge", "confirmed": True})
    if cur_total < 4340.0:
        client.post(f"/api/v2/cases/{cid}/money", json={"money_type": "claimed", "amount": 1840.0, "description": "Damaged couch", "confirmed": True})
    client.post(f"/api/v2/cases/{cid}/money", json={"money_type": "claimed", "amount": 4340.0, "description": "Total claimed damages", "confirmed": True})
    client.post(f"/api/v2/cases/{cid}/money", json={"money_type": "offer", "amount": 900.0, "description": "Settlement offer", "confirmed": True})

    s02_after = client.get(f"/api/v2/cases/{cid}/stations/S02").json()
    assert s02_after["matrix"]["claimed_total"] == 4340.0

    # Check blank Original Petition PDF & compiled Binder PDF for zero raw Unicode '≤' (\u2264)
    form_resp = client.get("/api/v2/library42/tx_01_original_petition/pdf")
    assert form_resp.status_code == 200
    with fitz.open(stream=form_resp.content, filetype="pdf") as fdoc:
        ftxt = "\n".join(p.get_text("text") for p in fdoc)
        assert "\u2264" not in ftxt
        assert "up to $20,000" in ftxt

    # Earn the Beta Binder honestly (Intake already confirmed -> add Clock -> pass 6/6 Scanner -> 1-tap WTP unlock)
    client.put(f"/api/v2/cases/{cid}/stations/S03", json={"claim_decision": {"id": "debt_contract", "decision": "applies", "trigger_date": "2026-06-01"}})
    pet_pdf = _make_pdf([
        "IN THE JUSTICE COURT PRECINCT 2 OF TRAVIS COUNTY, TEXAS",
        "Tamara Ellis v. Lone Star Movers LLC",
        "Plaintiff seeks $4,340.00 in actual damages.",
        "/s/ Tamara Ellis · tamara@example.com · 512-555-0199",
    ])
    scan_ok = client.post(
        f"/api/v2/cases/{cid}/preflight/inspect",
        files={"file": ("pet.pdf", pet_pdf, "application/pdf")},
        data={"filing_code": "Small Claims Petition (Justice Court)"},
    ).json()
    assert scan_ok["ready"] is True, scan_ok
    assert client.post(f"/api/v2/cases/{cid}/billing/beta-unlock", json={"wtp_answer": "yes_anchor"}).status_code == 200

    binder_resp = client.get(f"/api/v2/cases/{cid}/binder.pdf")
    assert binder_resp.status_code == 200
    with fitz.open(stream=binder_resp.content, filetype="pdf") as bdoc:
        btxt = "\n".join(p.get_text("text") for p in bdoc)
        assert "\u2264" not in btxt
        assert "$4,340.00" in btxt
        assert "$900.00" in btxt


def test_angela_five_money_types_accept_all_equals_2450_and_flags_mismatch(client):
    """Acceptance test: Angela fresh, accept all (damages + quote + paid + offer + total), ledger reads $2,450 with zero manual cuts."""
    cid = client.post("/api/v2/cases").json()["id"]
    client.put(f"/api/v2/cases/{cid}/stations/S01", json={"role": "plaintiff", "court_tier": "jp", "county": "Travis", "posture": "pre_suit", "unlock_prep": True})

    r_story = client.post(
        f"/api/v2/cases/{cid}/stations/S02/story",
        json={
            "text": (
                "My name is Angela Cruz. I hired Apex Auto Repair LLC in Travis County Justice Court. "
                "They gave me an initial quote of $1,900.00. I already paid $1,200.00 up front. "
                "Their faulty work caused $1,650.00 in engine repair cost and $800.00 in towing loss, "
                "for a total of $2,450.00 in damages. They offered $500.00 to settle."
            ),
            "mode": "typed",
        },
    )
    assert r_story.status_code == 200, r_story.text
    body = r_story.json()
    # Accept ALL extracted facts with zero manual cuts
    for f in body.get("facts", []):
        client.patch(f"/api/v2/cases/{cid}/facts/{f['id']}", json={"confirmed": True})

    truth = client.get(f"/api/v2/cases/{cid}/truth").json()
    money = truth["money"]
    assert money["claimed_total"] == 2450.0, money
    assert money["stated_total"] == 2450.0, money
    assert money["total_mismatch"] is False, money
    assert money["quote_total_context"] == 1900.0, money
    assert money["paid_total_context"] == 1200.0, money
    assert money["offer_total_excluded"] == 500.0, money

    # Mismatch cross-check: if a stated total disagrees with component damages, flag red instead of summing
    client.post(f"/api/v2/cases/{cid}/money", json={"money_type": "total", "amount": 3000.0, "description": "Stated grand total", "confirmed": True})
    truth2 = client.get(f"/api/v2/cases/{cid}/truth").json()["money"]
    assert truth2["claimed_total"] == 2450.0, truth2
    assert truth2["total_mismatch"] is True, truth2
