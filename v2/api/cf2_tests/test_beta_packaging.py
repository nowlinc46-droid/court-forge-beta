"""Texas Web Beta Packaging verification tests:
- /healthz, /privacy, /terms, /disclaimer return 200 with Non-UPL & TRCP 21c notices
- DELETE /api/v2/cases/{id} wipes SQLite rows + Vault directory on disk
- Env-configurable Binder price ($49.00 default, paywall 402 when CF2_PAYWALL_MODE=stripe, unlocks after webhook)
- AI error flag + PII-free /api/v2/beta/summary
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CF2_DATABASE_URL", f"sqlite:///{(tmp_path / 'cf2.db').as_posix()}")
    monkeypatch.setenv("CF2_VAULT_DIR", str(tmp_path / "vault"))
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "off")
    monkeypatch.setenv("CF2_BINDER_PRICE_CENTS", "4900")
    monkeypatch.setenv("CF2_ADMIN_TOKEN", "beta-secret")
    for mod in [m for m in list(sys.modules) if m == "cf2" or m.startswith("cf2.")]:
        del sys.modules[mod]
    from fastapi.testclient import TestClient
    from cf2.main import app

    with TestClient(app) as c:
        yield c, tmp_path


def test_legal_routes_delete_case_and_beta_summary(client):
    c, tmp_path = client
    assert c.get("/healthz").json()["status"] == "ok"
    assert "TRCP 21c" in c.get("/privacy").text
    assert "81.101(c)" in c.get("/terms").text
    assert "Accept" in c.get("/disclaimer").text

    cid = c.post("/api/v2/cases").json()["id"]
    c.put(f"/api/v2/cases/{cid}/stations/S01", json={"role": "plaintiff", "court_tier": "jp", "county": "Travis", "posture": "pre_suit", "unlock_prep": True})

    # Seed a vault file + AI flag
    vdir = tmp_path / "vault" / cid
    vdir.mkdir(parents=True, exist_ok=True)
    (vdir / "sample.txt").write_text("proof", encoding="utf-8")

    fl = c.post(f"/api/v2/cases/{cid}/services/ai-flag", json={"category": "money_type", "note": "quote misread"})
    assert fl.status_code == 201

    # Admin-protected PII-free beta summary
    assert c.get("/api/v2/beta/summary").status_code == 403
    summary = c.get("/api/v2/beta/summary?admin_token=beta-secret").json()
    assert summary["total_cases"] == 1
    assert summary["tracks"]["plaintiff"] == 1
    assert summary["ai_flags_count"] == 1

    # 1-tap Delete Case Data wipes SQLite & Vault on disk
    d_res = c.delete(f"/api/v2/cases/{cid}")
    assert d_res.status_code == 200 and d_res.json()["deleted"] is True
    assert c.get(f"/api/v2/cases/{cid}").status_code == 404
    assert not vdir.exists()


def test_binder_paywall_402_and_stripe_webhook_unlock(client, monkeypatch):
    c, _ = client
    cid = c.post("/api/v2/cases").json()["id"]

    # Default CF2_PAYWALL_MODE=off -> $49.00 shown, unlocked immediately
    prev = c.get(f"/api/v2/cases/{cid}/binder/preview").json()
    assert prev["price_cents"] == 4900
    assert prev["price_display"] == "$49.00"
    assert prev["unlocked"] is True
    assert c.get(f"/api/v2/cases/{cid}/binder.pdf").status_code == 200

    # Flip CF2_PAYWALL_MODE=stripe -> 402 until paid ServiceOrder completes
    monkeypatch.setenv("CF2_PAYWALL_MODE", "stripe")
    assert c.get(f"/api/v2/cases/{cid}/binder.pdf").status_code == 402

    # Simulate completed Stripe webhook for a pending binder_artifact order
    from cf2.db import SessionLocal
    from cf2.models import ServiceOrder

    with SessionLocal() as db:
        order = ServiceOrder(case_id=cid, service_kind="binder_artifact", station_id="S15", status="pending", provider="stripe", amount_cents=4900)
        db.add(order)
        db.commit()
        oid = order.id

    wh = c.post(
        "/api/v2/billing/stripe-webhook",
        json={"type": "checkout.session.completed", "data": {"object": {"client_reference_id": oid}}},
    )
    assert wh.status_code == 200
    assert c.get(f"/api/v2/cases/{cid}/binder.pdf").status_code == 200
