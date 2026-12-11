"""M2 tests: Station 4 Evidence Vault (lockers, photo thumbnails, fact linking, strict 1-to-1 match, affidavit stamp)."""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# Tiny valid 1x1 PNG bytes for thumbnail serving tests
PNG_1X1 = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01"
    b"\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
)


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


def _to_s04(c, role="defendant"):
    from cf2.db import SessionLocal
    from cf2.models import Case, Clock, Fact, Party

    cid = c.post("/api/v2/cases").json()["id"]
    with SessionLocal() as db:
        case = db.get(Case, cid)
        case.role = role
        case.court_tier = "jp"
        case.posture = "served"
        case.served_on = date(2026, 12, 2)
        case.current_station = "S04"
        case.unlocked = ["S01", "S02", "S03", "S04"]
        db.add(Party(case_id=cid, side="defendant", name="Denise Okafor", is_user=True, confirmed=True,
                     address="1204 Elm St", phone="(210) 555-1234", email="denise@example.com"))
        db.add(Party(case_id=cid, side="plaintiff", name="Midland Crest Funding LLC", confirmed=True))
        f1 = Fact(case_id=cid, kind="event", text="Served with lawsuit citation", occurred_on=date(2026, 12, 2), confirmed=True)
        f2 = Fact(case_id=cid, kind="money", text="Disputed credit card balance", amount=3412.60, confirmed=True)
        e1 = Fact(case_id=cid, kind="evidence", text="Served lawsuit citation packet", confirmed=True)
        e2 = Fact(case_id=cid, kind="evidence", text="Bank statement showing 2019 zero balance", confirmed=True)
        db.add_all([f1, f2, e1, e2, Clock(case_id=cid, station_id="S03", kind="answer", due_date=date(2026, 12, 16))])
        db.commit()
        return cid, f1.id, f2.id, e1.id, e2.id


def _missing(c, cid):
    return c.get(f"/api/v2/cases/{cid}/gate/S04").json()["missing"]


def test_s04_locked_blocks_upload(client):
    cid = client.post("/api/v2/cases").json()["id"]
    r = client.post(f"/api/v2/cases/{cid}/stations/S04/exhibits", files={"file": ("photo.png", PNG_1X1, "image/png")})
    assert r.status_code == 409


def test_strict_1_to_1_matching_and_no_double_seals(client):
    cid, f1, _f2, e1, e2 = _to_s04(client)
    # Upload 1 matches citation ONLY — never double-seals the bank statement
    r1 = client.post(
        f"/api/v2/cases/{cid}/stations/S04/exhibits",
        files={"file": ("served_citation_packet.pdf", b"%PDF-1.4 citation and bank statement", "application/pdf")},
    )
    assert r1.status_code == 201, r1.text
    b1 = r1.json()
    ex1 = b1["exhibits"][0]
    assert ex1["locker_no"] == 1 and ex1["exhibit_code"] == "EX-01"
    assert ex1["matched_evidence_fact_id"] == e1
    sealed = {d["id"]: d["sealed_by_exhibit_id"] for d in b1["declared_evidence"]}
    assert sealed[e1] == ex1["id"] and sealed[e2] is None

    # Upload 2 with bank statement seals e2 and cannot steal e1
    r2 = client.post(
        f"/api/v2/cases/{cid}/stations/S04/exhibits",
        files={"file": ("bank_statement_2019.png", PNG_1X1, "image/png")},
    )
    assert r2.status_code == 201
    b2 = r2.json()
    ex2 = b2["exhibits"][1]
    assert ex2["is_image"] is True
    assert ex2["matched_evidence_fact_id"] == e2

    # Attempting to assign ex2 onto already-sealed e1 fails with 409
    clash = client.patch(f"/api/v2/cases/{cid}/exhibits/{ex2['id']}", json={"matched_evidence_fact_id": e1})
    assert clash.status_code == 409


def test_thumbnail_serving_fact_linking_affidavit_and_gate(client):
    cid, f1, f2, _e1, _e2 = _to_s04(client)
    client.post(f"/api/v2/cases/{cid}/edu/S04")
    assert any("Drop at least one exhibit" in m for m in _missing(client, cid))

    # Upload an image exhibit
    up = client.post(
        f"/api/v2/cases/{cid}/stations/S04/exhibits",
        files={"file": ("damage_photo.png", PNG_1X1, "image/png")},
    ).json()
    ex = up["exhibits"][0]
    assert ex["is_image"] is True
    # Zero SHA strings anywhere in payload
    assert "sha" not in str(up).lower()

    # Serve raw image bytes for thumbnail
    img = client.get(ex["file_url"])
    assert img.status_code == 200 and img.headers["content-type"].startswith("image/png")
    assert img.content == PNG_1X1

    # Gate blocks until linked to at least one fact
    assert any("Locker #1" in m for m in _missing(client, cid))

    # Link to fact + stamp Business Records Affidavit
    patched = client.patch(
        f"/api/v2/cases/{cid}/exhibits/{ex['id']}",
        json={"linked_fact_ids": [f1, f2], "affidavit_type": "business_records"},
    ).json()
    ex_after = patched["exhibits"][0]
    assert ex_after["linked_fact_ids"] == [f1, f2]
    assert ex_after["affidavit"] is True and ex_after["affidavit_type"] == "business_records"

    # Gate now passes and advances to S05
    assert _missing(client, cid) == []
    adv = client.post(f"/api/v2/cases/{cid}/advance", json={})
    assert adv.status_code == 200 and adv.json()["current_station"] == "S05"


def test_defer_vault_and_delete_exhibit(client):
    cid, _f1, _f2, _e1, _e2 = _to_s04(client)
    client.post(f"/api/v2/cases/{cid}/edu/S04")
    r = client.put(f"/api/v2/cases/{cid}/stations/S04/defer", json={"deferred": True})
    assert r.status_code == 200 and r.json()["vault_deferred"] is True
    assert _missing(client, cid) == []

    # Uploading clears defer; deleting removes file from disk
    up = client.post(
        f"/api/v2/cases/{cid}/stations/S04/exhibits",
        files={"file": ("receipt.png", PNG_1X1, "image/png")},
    ).json()
    assert up["vault_deferred"] is False
    ex_id = up["exhibits"][0]["id"]
    after = client.delete(f"/api/v2/cases/{cid}/exhibits/{ex_id}").json()
    assert after["exhibits"] == []
