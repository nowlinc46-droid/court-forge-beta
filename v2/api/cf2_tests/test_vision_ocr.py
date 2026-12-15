"""Vision OCR tests for Station 2 screenshot drop and Station 4 Evidence Vault transcribe."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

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
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    for mod in [m for m in list(sys.modules) if m == "cf2" or m.startswith("cf2.")]:
        del sys.modules[mod]
    from fastapi.testclient import TestClient
    from cf2.main import app

    with TestClient(app) as c:
        yield c


def _unlock_stations(cid: str, stations: list[str]):
    from cf2.db import SessionLocal
    from cf2.models import Case

    with SessionLocal() as db:
        case = db.get(Case, cid)
        case.unlocked = stations
        case.current_station = stations[-1]
        db.commit()


def test_s02_screenshot_ocr_masks_pii_and_lands_pending(client, monkeypatch):
    cid = client.post("/api/v2/cases").json()["id"]
    _unlock_stations(cid, ["S01", "S02"])

    sample_ocr = (
        "SMS from Derek Vance on 2026-08-14:\n"
        "We owe Elena Morales $4,250.00 for the cancelled brokerage commission.\n"
        "Tax ID / SSN 123-45-6789."
    )
    monkeypatch.setattr(
        "app.services.vision_ocr.run_vision_ocr_sync",
        lambda raw, mime, api_key_override=None: (sample_ocr, "ok"),
    )

    resp = client.post(
        f"/api/v2/cases/{cid}/stations/S02/document",
        files={"file": ("text_thread_screenshot.png", PNG_1X1, "image/png")},
    )
    assert resp.status_code == 200
    body = resp.json()
    run = body["run"]
    assert run["ocr_status"] == "ok"
    assert run["pii_masked"] >= 1
    assert "123-45-6789" not in run["ocr_text"]
    assert "4,250.00" in run["ocr_text"]
    # Every extracted fact must stay PENDING (confirmed=False) until user taps Accept/Cut
    assert len(body["facts"]) >= 1
    assert all(f["confirmed"] is False for f in body["facts"])


def test_s04_exhibit_ocr_creates_pending_statement_and_persists(client, monkeypatch):
    cid = client.post("/api/v2/cases").json()["id"]
    _unlock_stations(cid, ["S01", "S02", "S03", "S04"])

    up = client.post(
        f"/api/v2/cases/{cid}/stations/S04/exhibits",
        files={"file": ("sms_admission.png", PNG_1X1, "image/png")},
    )
    assert up.status_code == 201
    ex_id = up.json()["exhibits"][0]["id"]

    sample_ocr = (
        "Derek Vance (08/14/2026 2:15 PM): Yes, I signed the commission split agreement "
        "for $12,000.00. My SSN is 987-65-4321."
    )
    monkeypatch.setattr(
        "cf2.routes_m2.run_vision_ocr_sync",
        lambda raw, mime, api_key_override=None: (sample_ocr, "ok"),
    )

    res = client.post(f"/api/v2/cases/{cid}/exhibits/{ex_id}/ocr")
    assert res.status_code == 200
    data = res.json()
    assert data["ocr_status"] == "ok"
    assert data["pii_masked"] >= 1
    assert "987-65-4321" not in data["ocr_text"]
    assert "$12,000.00" in data["ocr_text"]
    assert data["statement_id"]

    # Statement must be saved as PENDING (confirmed=False)
    from cf2.db import SessionLocal
    from cf2.models import CaseStatement

    with SessionLocal() as db:
        stmt = db.get(CaseStatement, data["statement_id"])
        assert stmt is not None
        assert stmt.confirmed is False
        assert stmt.source_type == "screenshot"
        assert stmt.exhibit_id == ex_id
        assert "987-65-4321" not in stmt.quote

    # Reloading S04 preserves the redacted transcript
    s04 = client.get(f"/api/v2/cases/{cid}/stations/S04").json()
    assert "$12,000.00" in s04["exhibits"][0]["ocr_text"]


def test_s04_exhibit_ocr_handles_missing_api_key_gracefully(client, monkeypatch):
    cid = client.post("/api/v2/cases").json()["id"]
    _unlock_stations(cid, ["S01", "S02", "S03", "S04"])

    up = client.post(
        f"/api/v2/cases/{cid}/stations/S04/exhibits",
        files={"file": ("receipt_photo.jpg", PNG_1X1, "image/jpeg")},
    )
    ex_id = up.json()["exhibits"][0]["id"]

    monkeypatch.setattr(
        "cf2.routes_m2.run_vision_ocr_sync",
        lambda raw, mime, api_key_override=None: ("", "no_api_key"),
    )

    res = client.post(f"/api/v2/cases/{cid}/exhibits/{ex_id}/ocr")
    assert res.status_code == 200
    data = res.json()
    assert data["ocr_status"] == "no_api_key"
    assert data["statement_id"] == ""
    assert "GEMINI_API_KEY" in data["notice"]
