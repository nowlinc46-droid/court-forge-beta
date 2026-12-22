"""Tests for FREE Guided eFile Prep (Live By-Appointment Screen-Share Support)."""
from __future__ import annotations

import importlib
import sys

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CF2_DATABASE_URL", f"sqlite:///{tmp_path / 'guided_efile.db'}")
    monkeypatch.setenv("CF2_VAULT_DIR", str(tmp_path / "vault"))
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "off")
    monkeypatch.setenv("RESEND_API_KEY", "")
    monkeypatch.setenv("CF2_GUIDED_EFILE_BOOKING_URL", "")
    for mod in [m for m in list(sys.modules) if m == "cf2" or m.startswith("cf2.")]:
        sys.modules.pop(mod, None)
    main = importlib.import_module("cf2.main")
    with TestClient(main.app) as c:
        yield c


def _prep_case(client: TestClient) -> str:
    c = client.post("/api/v2/cases?track=civil").json()
    cid = c["id"]
    client.put(
        f"/api/v2/cases/{cid}/stations/S01",
        json={"role": "plaintiff", "court_tier": "jp", "posture": "pre_suit", "unlock_prep": True},
    )
    return cid


def test_guided_efile_prep_in_app_request_redacts_pii_and_deletes_cleanly(client):
    cid = _prep_case(client)

    # 1. Public config defaults to in_app_request when booking URL is unset
    pub = client.get("/api/v2/public/guided-efile-config")
    assert pub.status_code == 200
    assert pub.json()["mode"] == "in_app_request"
    assert "72 hours" in pub.json()["deadline_warning"]

    # 2. Submit appointment request containing SSN -> must redact via TRCP 21c
    req = client.post(
        f"/api/v2/cases/{cid}/services/guided-efile-prep",
        json={
            "preferred_window": "Afternoon (12–4 PM CT)",
            "contact_email": "pro.se.tester@example.com",
            "has_efile_account": True,
            "note": "Need help uploading exhibit; my SSN is 123-45-6789.",
        },
    )
    assert req.status_code == 201
    body = req.json()
    assert body["status"] == "pending"
    assert body["ref"].startswith("GEP-")
    assert body["preferred_window"] == "Afternoon (12–4 PM CT)"

    # 3. Verify GET returns the logged request and SQLite scrubbed the SSN
    st = client.get(f"/api/v2/cases/{cid}/services/guided-efile-prep")
    assert st.status_code == 200
    assert len(st.json()["existing_requests"]) == 1

    db_mod = importlib.import_module("cf2.db")
    models = importlib.import_module("cf2.models")
    with db_mod.SessionLocal() as db:
        orders = db.query(models.ServiceOrder).filter(models.ServiceOrder.case_id == cid).all()
        assert len(orders) == 1
        assert orders[0].amount_cents == 0
        assert "123-45-6789" not in str(orders[0].payload)

    # 4. Delete-My-Data wipes the ServiceOrder completely
    d = client.delete(f"/api/v2/cases/{cid}")
    assert d.status_code == 200
    with db_mod.SessionLocal() as db:
        assert db.query(models.ServiceOrder).filter(models.ServiceOrder.case_id == cid).count() == 0


def test_guided_efile_prep_external_calendar_url_and_welcome_section(client, monkeypatch):
    monkeypatch.setenv("CF2_GUIDED_EFILE_BOOKING_URL", "https://cal.com/courtforge/guided-efile-prep")
    cid = _prep_case(client)

    pub = client.get("/api/v2/public/guided-efile-config")
    assert pub.status_code == 200
    assert pub.json()["mode"] == "external_calendar"
    assert pub.json()["booking_url"] == "https://cal.com/courtforge/guided-efile-prep"

    s08 = client.get(f"/api/v2/cases/{cid}/stations/S08")
    assert s08.status_code == 200
    assert s08.json()["guided_efile_booking_url"] == "https://cal.com/courtforge/guided-efile-prep"

    welcome = client.get("/welcome")
    assert welcome.status_code == 200
    html = welcome.text
    assert "FREE Guided eFile Prep" in html
    assert "Step-by-Step With You, Not Done For You." in html
    assert "No acceptance guarantee" in html
    assert "Court deadline under 72 hours?" in html
    assert 'id="guided-efile-form"' in html
    assert "30-minute session" in html
    assert "Never enter your eFileTexas password" in html


def test_public_welcome_guided_efile_booking_request_scrubs_pii(client):
    bad = client.post(
        "/api/v2/public/guided-efile-request",
        json={"contact_email": "not-an-email"},
    )
    assert bad.status_code == 422

    ok = client.post(
        "/api/v2/public/guided-efile-request",
        json={
            "name": "Alex Tester",
            "contact_email": "alex.tester@example.com",
            "preferred_window": "Morning (9 AM–12 PM CT)",
            "filing_and_court": "Eviction Answer Harris JP Pct 1 SSN 123-45-6789",
            "pdfs_ready": "yes",
            "has_efile_account": False,
            "fee_or_waiver": "fee_waiver",
            "deadline_date": "2027-01-15",
        },
    )
    assert ok.status_code == 201
    data = ok.json()
    assert data["ref"].startswith("GEP-")
    assert data["status"] == "requested"
    assert data["preferred_window"] == "Morning (9 AM–12 PM CT)"
    assert "123-45-6789" not in data["filing_and_court"]


def test_welcome_email_and_public_booking_user_confirmation_via_resend(client, monkeypatch):
    import httpx
    from cf2 import routes_auth

    monkeypatch.setenv("RESEND_API_KEY", "re_test_123")
    monkeypatch.setenv("CF2_BETA_INVITE_CODE", "")
    sent: list[dict] = []

    class _FakeResp:
        status_code = 202

    def _fake_post(url, headers=None, json=None, timeout=None):
        sent.append({"url": url, "json": json})
        return _FakeResp()

    monkeypatch.setattr(httpx, "post", _fake_post)
    monkeypatch.setattr(routes_auth.httpx, "post", _fake_post)

    reg = client.post(
        "/api/v2/auth/register",
        json={"email": "new.texan@example.com", "password": "Password123!"},
    )
    assert reg.status_code == 200
    assert any("new.texan@example.com" in (m["json"].get("to") or []) and "Welcome to CourtForge TX" in (m["json"].get("subject") or "") for m in sent)

    sent.clear()
    bk = client.post(
        "/api/v2/public/guided-efile-request",
        json={
            "name": "Sam Texan",
            "contact_email": "sam.texan@example.com",
            "preferred_window": "Afternoon (12–4 PM CT)",
            "filing_and_court": "Small Claims Petition — Dallas JP",
        },
    )
    assert bk.status_code == 201
    body = bk.json()
    assert body["emailed"] is True
    assert body["user_confirmation_emailed"] is True
    assert any("admin@iconintelligenceent.com" in (m["json"].get("to") or []) for m in sent)
    assert any("sam.texan@example.com" in (m["json"].get("to") or []) and body["ref"] in (m["json"].get("subject") or "") for m in sent)
