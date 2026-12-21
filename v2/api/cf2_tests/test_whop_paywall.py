"""Regression tests for Live Whop Paywall ($20 Traffic Kit & $100 Full Civil Suite) + Auto-Unlock Webhook."""
from __future__ import annotations

import hashlib
import hmac
import json

import pytest
from fastapi.testclient import TestClient

from cf2.db import SessionLocal
from cf2.main import app
from cf2.models import Case, User


def test_whop_paywall_blocks_unpaid_and_webhook_auto_unlocks(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "whop")
    monkeypatch.setenv("CF2_MUNICIPAL_FREE_E2E", "off")
    monkeypatch.setenv("CF2_ENABLED_TRACKS", "civil,family,municipal")
    monkeypatch.setenv("CF2_WHOP_WEBHOOK_SECRET", "whop_test_secret_123")
    import uuid
    test_email = f"driver.whop.{uuid.uuid4().hex[:8]}@example.com"

    with TestClient(app) as client:
        cid = client.post("/api/v2/cases").json()["id"]
        with SessionLocal() as db:
            u = User(email=test_email, invite_code_used="TXBETA26")
            db.add(u)
            db.flush()
            c = db.get(Case, cid)
            assert c is not None
            c.user_id = u.id
            c.track = "municipal"
            db.commit()

        # 1. Free roadmap works ($0), but kit_unlocked is False and .zip returns 402
        s1 = client.get(f"/api/v2/cases/{cid}/municipal/summary")
        assert s1.status_code == 200
        assert s1.json()["kit_unlocked"] is False
        assert client.get(f"/api/v2/cases/{cid}/municipal/kit.zip?door=deferred").status_code == 402

        # 2. Unlock endpoint returns live Whop $20 checkout URL
        u1 = client.post(f"/api/v2/cases/{cid}/municipal/unlock")
        assert u1.status_code == 200
        assert u1.json()["mode"] == "whop"
        assert "whop.com/courtforge-pro-se-courthouse/products/traffic-ticket-full-resolution-kit" in u1.json()["checkout_url"]

        # 3. Bad webhook signature is rejected (401)
        payload = {
            "action": "payment.succeeded",
            "data": {
                "id": "pay_whop_001",
                "email": test_email,
                "product_name": "Traffic Ticket Full Resolution Kit",
                "final_amount": 20.00,
            },
        }
        raw = json.dumps(payload).encode("utf-8")
        bad = client.post("/api/v2/webhooks/whop", content=raw, headers={"x-whop-signature": "bad_sig"})
        assert bad.status_code == 401

        # 4. Valid signed Whop webhook auto-unlocks the user's case immediately
        sig = hmac.new(b"whop_test_secret_123", raw, hashlib.sha256).hexdigest()
        good = client.post("/api/v2/webhooks/whop", content=raw, headers={"x-whop-signature": sig})
        assert good.status_code == 200
        assert good.json()["product_kind"] == "municipal_kit"
        assert good.json()["unlocked_cases"] >= 1

        # 5. Summary & .zip kit now unlock automatically (after confirming ticket facts)!
        s2 = client.get(f"/api/v2/cases/{cid}/municipal/summary")
        assert s2.status_code == 200
        assert s2.json()["kit_unlocked"] is True
        # Unconfirmed ticket cannot claim statutory eligibility for deferred yet
        doors_unconfirmed = {d["id"]: d for d in s2.json()["doors"]}
        assert doors_unconfirmed["deferred"]["eligible"] is False
        assert doors_unconfirmed["deferred"]["needs_confirmation"] is True
        client.put(f"/api/v2/cases/{cid}/municipal/meta", json={"ticket_confirmed": True, "citation_number": "TX-WHOP-001", "appearance_date": "2027-01-15"})
        assert client.get(f"/api/v2/cases/{cid}/municipal/kit.zip?door=deferred").status_code == 200
