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
