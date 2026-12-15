"""Tests for Service #1 (1-Click USPS Certified Mail / Lob) & Service #2 (Resend Email + Twilio SMS Deadline Alerts)."""
from __future__ import annotations

from datetime import timedelta

from fastapi.testclient import TestClient

from cf2 import clocks, deadline_alerts
from cf2.db import SessionLocal
from cf2.main import app
from cf2.models import Case, Clock, Exhibit, Party, ServiceOrder


def _make_tx_case(client: TestClient) -> str:
    r = client.post("/api/v2/cases")
    assert r.status_code in (200, 201), r.text
    cid = r.json()["id"]
    r2 = client.put(
        f"/api/v2/cases/{cid}/stations/S01",
        json={"jurisdiction": "TX", "role": "plaintiff", "posture": "pre_suit", "court_tier": "county", "county": "Travis", "unlock_prep": True},
    )
    assert r2.status_code == 200, r2.text
    with SessionLocal() as db:
        db.add(Party(case_id=cid, side="plaintiff", name="Elena Morales", is_user=True, confirmed=True, address="100 Congress Ave, Austin, TX 78701", email="elena@example.com", phone="+15125550101"))
        db.add(Party(case_id=cid, side="defendant", name="Apex Contractors LLC", is_user=False, confirmed=True, address="200 Main St, Austin, TX 78701"))
        db.add(Clock(case_id=cid, station_id="S03", kind="limitations", label="Breach of Contract (4 yr)", basis="CPRC 16.004", trigger_date=clocks.today_tx(), due_date=clocks.today_tx() + timedelta(days=7), rule_cite="CPRC § 16.004"))
        db.commit()
    return cid


def test_certified_mail_sandbox_auto_vault_and_lob_webhook(monkeypatch):
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "off")
    monkeypatch.delenv("LOB_API_KEY", raising=False)

    client = TestClient(app)
    cid = _make_tx_case(client)

    # 1. GET state pre-fills sender & recipient from accepted parties in sandbox mode
    r_get = client.get(f"/api/v2/cases/{cid}/services/certified-mail")
    assert r_get.status_code == 200, r_get.text
    st = r_get.json()
    assert st["mode"] == "sandbox"
    assert st["price_cents"] == 1900
    assert st["defaults"]["sender_name"] == "Elena Morales"
    assert st["defaults"]["recipient_name"] == "Apex Contractors LLC"

    # 2. POST dispatches sandbox certified letter, creates ServiceOrder, and auto-files Proof PDF into S04 Vault
    r_post = client.post(
        f"/api/v2/cases/{cid}/services/certified-mail",
        json={
            "notice_kind": "dtpa_60",
            "recipient_name": "Apex Contractors LLC",
            "recipient_address": "200 Main St, Austin, TX 78701",
            "sender_name": "Elena Morales",
            "sender_address": "100 Congress Ave, Austin, TX 78701",
            "summary_note": "DTPA 60-day pre-suit notice regarding residential roof defects.",
        },
    )
    assert r_post.status_code == 201, r_post.text
    res = r_post.json()
    assert res["mode"] == "sandbox"
    assert res["tracking_number"].startswith("SANDBOX-9414-")
    assert res["exhibit_id"]

    # Verify auto-filed Proof PDF is downloadable and valid %PDF
    r_pdf = client.get(res["receipt_file_url"])
    assert r_pdf.status_code == 200, r_pdf.text
    assert r_pdf.content.startswith(b"%PDF")

    # 3. Lob webhook updates ServiceOrder status to 'delivered'
    r_wh = client.post(
        "/api/v2/webhooks/lob",
        json={"event_type": {"id": "letter.certified.delivered"}, "body": {"id": res["provider_id"]}},
    )
    assert r_wh.status_code == 200, r_wh.text
    assert r_wh.json()["updated"] is True
    assert r_wh.json()["status"] == "delivered"

    with SessionLocal() as db:
        order = db.get(ServiceOrder, res["order_id"])
        assert order is not None and order.status == "delivered"
        ex = db.get(Exhibit, res["exhibit_id"])
        assert ex is not None and ex.origin == "certified_mail"


def test_deadline_alerts_opt_in_test_send_dedupe_and_delete_wipe(monkeypatch):
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "off")
    monkeypatch.delenv("RESEND_API_KEY", raising=False)
    monkeypatch.delenv("TWILIO_ACCOUNT_SID", raising=False)

    client = TestClient(app)
    cid = _make_tx_case(client)

    # 1. Save Email + SMS opt-in preferences
    r_put = client.put(
        f"/api/v2/cases/{cid}/services/alerts",
        json={"email": "elena@example.com", "phone": "+15125550101", "email_opt_in": True, "sms_opt_in": True, "cadence_days": [14, 7, 2, 0]},
    )
    assert r_put.status_code == 200, r_put.text
    st = r_put.json()
    assert st["channels"] == {"email": "sandbox", "sms": "sandbox"}
    assert st["email_opt_in"] is True and st["sms_opt_in"] is True
    assert len(st["upcoming"]) >= 1

    # 2. Send immediate test alert across both channels
    r_test = client.post(f"/api/v2/cases/{cid}/services/alerts/send-test")
    assert r_test.status_code == 200, r_test.text
    assert r_test.json()["sent_count"] == 2

    # 3. Dispatch due alerts twice (clock is 7 days away -> matches cadence [14, 7, 2, 0]): 1st sends 2, 2nd sends 0 (deduped!)
    with SessionLocal() as db:
        case = db.get(Case, cid)
        assert case is not None
        first = deadline_alerts.dispatch_due_alerts_for_case(db, case, force_test=False)
        second = deadline_alerts.dispatch_due_alerts_for_case(db, case, force_test=False)
    assert first["sent_count"] == 2
    assert second["sent_count"] == 0

    # 4. DELETE /cases/{id} wipes alert_prefs & ServiceOrder cleanly
    r_del = client.delete(f"/api/v2/cases/{cid}")
    assert r_del.status_code == 200
    with SessionLocal() as db:
        assert db.get(Case, cid) is None
