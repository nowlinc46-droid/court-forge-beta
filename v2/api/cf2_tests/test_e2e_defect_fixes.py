"""Regression tests for cold-start E2E defects (binder PII, traffic ics/scan, party edit, eviction clocks)."""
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
    monkeypatch.setenv("CF2_PAYWALL_MODE", "off")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    for mod in [m for m in list(sys.modules) if m == "cf2" or m.startswith("cf2.")]:
        del sys.modules[mod]
    from fastapi.testclient import TestClient
    from cf2.main import app

    with TestClient(app) as c:
        yield c


def _pdf_with(text: str) -> bytes:
    d = fitz.open()
    p = d.new_page()
    p.insert_text((72, 100), text, fontsize=11)
    out = d.tobytes()
    d.close()
    return out


def test_binder_redacts_exhibit_pii(client):
    cid = client.post("/api/v2/cases").json()["id"]
    client.put(f"/api/v2/cases/{cid}/stations/S01",
               json={"role": "plaintiff", "court_tier": "county", "county": "Travis", "posture": "pre_suit", "unlock_prep": True})
    pdf = _pdf_with("Tenant SSN 999-01-4410 card 4400-8812-0019 rent ledger")
    r = client.post(f"/api/v2/cases/{cid}/stations/S04/exhibits", files={"file": ("ledger.pdf", pdf, "application/pdf")})
    assert r.status_code == 201, r.text
    res = client.get(f"/api/v2/cases/{cid}/binder.pdf")
    assert res.status_code == 200
    doc = fitz.open(stream=res.content, filetype="pdf")
    text = "".join(pg.get_text() for pg in doc)
    assert "rent ledger" in text  # exhibit actually merged
    assert "999-01-4410" not in text
    assert "4400-8812-0019" not in text


def test_ticket_scan_falls_back_to_pdf_text_when_vision_403(client, monkeypatch):
    import httpx
    from cf2 import ai_brain

    class _R:
        status_code = 403

        def json(self):
            return {}

    monkeypatch.setattr(ai_brain, "api_key", lambda: "fake-key")
    monkeypatch.setattr(httpx, "post", lambda *a, **k: _R())
    cid = client.post("/api/v2/cases").json()["id"]
    client.put(f"/api/v2/cases/{cid}/stations/S01", json={"track": "municipal", "role": "defendant"})
    d = fitz.open()
    p = d.new_page()
    lines = ["Round Rock Municipal Court", "Citation No: TX-884120", "Citation Date: 11/20/2026",
             "Violation: Speeding 52 in 40", "Posted Speed: 40", "Alleged Speed: 52", "Fine: $215.00",
             "Officer: J. Smith"]
    for i, ln in enumerate(lines):
        p.insert_text((72, 80 + i * 18), ln, fontsize=11)
    pdf = d.tobytes()
    res = client.post(f"/api/v2/cases/{cid}/municipal/scan-ticket", files={"file": ("ticket.pdf", pdf, "application/pdf")})
    assert res.status_code == 200, res.text
    data = res.json()
    meta = data["summary"]["meta"]
    assert meta["citation_number"] == "TX-884120"
    assert meta["alleged_speed"] == "52" and meta["posted_speed"] == "40"
    assert meta["fine_amount"] == "$215.00"
    assert meta["citation_date"] == "2026-11-20"
    pf = meta.get("pending_fields") or {}
    assert pf and all(v["status"] == "pending" for v in pf.values())
    ics = client.get(f"/api/v2/cases/{cid}/calendar.ics")
    assert ics.status_code == 200


def test_placeholder_plaintiff_editable_and_parser_misclassifications(client):
    cid = client.post("/api/v2/cases").json()["id"]
    client.put(f"/api/v2/cases/{cid}/stations/S01",
               json={"role": "plaintiff", "court_tier": "jp", "county": "Travis", "posture": "pre_suit", "unlock_prep": True})
    story = ("I rented from Oakview Properties LLC and they kept my deposit of $1,400. "
             "I am filing in small claims (JP <= $20k). I attached the Carpet Repair Estimate for $350.")
    s02 = client.post(f"/api/v2/cases/{cid}/stations/S02/story", json={"text": story}).json()
    names = [p["name"] for p in s02["parties"]]
    assert not any("Tap" in n or "legal name" in n for n in names)
    assert not any("Estimate" in n for n in names if n)
    amounts = [f.get("amount") for f in s02.get("facts", []) if f.get("kind") == "money"]
    assert 1400.0 in amounts
    assert 20.0 not in amounts and 20000.0 not in amounts
    me = next(p for p in s02["parties"] if p["is_user"])
    assert me["name"] == ""
    # Blank card can't be accepted without a name; ✎ Edit (PATCH text) fills & accepts it
    assert client.patch(f"/api/v2/cases/{cid}/parties/{me['id']}", json={"confirmed": True}).status_code == 422
    r = client.patch(f"/api/v2/cases/{cid}/parties/{me['id']}", json={"confirmed": True, "text": "Riley Morgan"})
    assert r.status_code == 200
    assert any(p["name"] == "Riley Morgan" and p["confirmed"] for p in r.json()["parties"])


def test_legacy_placeholder_name_never_reaches_output():
    from cf2.models import Party

    p = Party(case_id="x", side="plaintiff", name="Plaintiff (Tap ✎ Edit to add your legal name)")
    assert p.name == ""


def test_eviction_via_civil_jp_uses_trcp_510_clocks_and_ics(client):
    cid = client.post("/api/v2/cases").json()["id"]
    client.put(f"/api/v2/cases/{cid}/stations/S01", json={"role": "defendant", "court_tier": "jp", "county": "Bexar", "posture": "served", "unlock_prep": True})
    story = ("My landlord Oakridge Property Group LLC filed an eviction petition (forcible detainer) against me in "
             "Justice Court for unpaid rent. I was served with the citation on 2026-10-05.")
    client.post(f"/api/v2/cases/{cid}/stations/S02/story", json={"text": story})
    r = client.post(f"/api/v2/cases/{cid}/stations/S03/analyze")
    assert r.status_code == 200, r.text
    r = client.put(f"/api/v2/cases/{cid}/stations/S03", json={"served_on": "2026-10-05"})
    assert r.status_code == 200, r.text
    ans = [c for c in r.json()["clocks"] if c["kind"] == "answer"]
    assert ans and "510" in ans[0]["rule_cite"] and "502.5" not in ans[0]["rule_cite"]
    ics = client.get(f"/api/v2/cases/{cid}/calendar.ics").text
    assert ics.count("BEGIN:VEVENT") >= 1 and "510" in ics


def test_eviction_post_judgment_is_5_day_appeal():
    from datetime import date
    from cf2 import clocks

    pj = clocks.post_judgment_clocks("jp", date(2026, 11, 2), eviction=True)
    appeal = next(c for c in pj if c.kind == "appeal")
    assert "TRCP 510" in appeal.rule_cite and (appeal.due_date - date(2026, 11, 2)).days in (5, 6, 7)
    assert not any("505.3" in c.rule_cite or "506.1" in c.rule_cite for c in pj)
