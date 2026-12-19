"""Tests for the 8-table Truth Schema, SQLite WAL mode, query-computed Money Ledger, and on-read Deadlines."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CF2_DATABASE_URL", f"sqlite:///{(tmp_path / 'cf2_truth.db').as_posix()}")
    monkeypatch.setenv("CF2_VAULT_DIR", str(tmp_path / "vault"))
    monkeypatch.setenv("GEMINI_API_KEY", "")
    for mod in [m for m in list(sys.modules) if m == "cf2" or m.startswith("cf2.")]:
        del sys.modules[mod]
    from fastapi.testclient import TestClient
    from cf2.main import app

    with TestClient(app) as c:
        yield c


def test_health_wal_mode_and_8_table_truth_pipeline(client):
    # 1. Health endpoint confirms WAL mode + vault writable
    h = client.get("/api/v2/health").json()
    assert h["status"] == "ok"
    assert h["db_journal_mode"] == "wal"
    assert h["vault_writable"] is True

    # 2. Create case & set County Court Plaintiff
    cid = client.post("/api/v2/cases").json()["id"]
    client.put(f"/api/v2/cases/{cid}/stations/S01", json={"role": "plaintiff", "court_tier": "county", "posture": "pre_suit", "county": "Travis"})

    # 3. Typed Money Ledger (claimed + offer + alternative_to + treble) — computed by query, never double-counted
    r1 = client.post(f"/api/v2/cases/{cid}/money", json={"money_type": "claimed", "amount": 28900.0, "description": "Purchase price"}).json()
    assert r1["money"]["claimed_total"] == 28900.0
    client.post(f"/api/v2/cases/{cid}/money", json={"money_type": "offer", "amount": 10000.0, "description": "TRE 408 settlement offer"})
    client.post(f"/api/v2/cases/{cid}/money", json={"money_type": "alternative_to", "amount": 14600.0, "description": "Alternative repair cost", "alternative_of_id": r1["item_id"]})
    r4 = client.post(f"/api/v2/cases/{cid}/money", json={"money_type": "treble", "amount": 28900.0, "description": "DTPA knowing treble base"}).json()

    # Claimed total MUST NOT include offer (TRE 408) or alternative_to!
    assert r4["money"]["claimed_total"] == 28900.0
    assert r4["money"]["offer_total_excluded"] == 10000.0
    assert r4["money"]["alternative_total_excluded"] == 14600.0
    assert r4["money"]["treble_exposure"] == 86700.0

    # 4. Log Opposing Party Answer in filings (with uploaded doc) -> automatically computes TRCP 194.2 Initial Disclosures (+30d) on read!
    from cf2 import vault_storage

    ans_key = f"{cid}/opposing_answer.txt"
    vault_storage.put_bytes(ans_key, b"Defendant Original Answer - General Denial + TRCP 94", content_type="text/plain")
    ans = client.post(
        f"/api/v2/cases/{cid}/filings/opposing-answer",
        json={"file_stamp_date": "2026-03-09", "receipt_key": ans_key, "summary": "General denial + TRCP 94 defenses", "defenses": ["As-Is", "Offset"]},
    ).json()
    assert any(d["kind"] == "initial_disclosures" for d in ans["deadlines"])

    # 5. Judge-signed Scheduling Order override cleanly replaces default deadline
    ov = client.post(
        f"/api/v2/cases/{cid}/deadline-overrides",
        json={"kind": "initial_disclosures", "label": "Court-Ordered Disclosures", "due_date": "2026-05-01", "note": "Per DCO"},
    ).json()
    disc = next(d for d in ov["deadlines"] if d["kind"] == "initial_disclosures")
    assert disc["due_date"] == "2026-05-01"
    assert disc["label"] == "Court-Ordered Disclosures"

    # 6. Unified /truth endpoint returns all 8 normalized domains cleanly
    truth = client.get(f"/api/v2/cases/{cid}/truth").json()
    for key in ("case", "parties", "facts", "money", "claims", "evidence", "deadlines", "filings"):
        assert key in truth
    assert any(f["filed_by"] == "opposing" for f in truth["filings"])
