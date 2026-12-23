"""Verify Start-Free guest workflow: immediate track entry, case workability, download gate, and account adoption."""

from pathlib import Path
import uuid

from fastapi.testclient import TestClient

from cf2.db import SessionLocal, init_db
from cf2.main import app


def test_guest_start_track_workable_until_download_then_adopted_on_register(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("CF2_DATABASE_URL", f"sqlite:///{tmp_path / 'guest_flow.db'}")
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "on")
    monkeypatch.delenv("CF2_BETA_INVITE_CODES", raising=False)
    monkeypatch.delenv("RESEND_API_KEY", raising=False)
    init_db()

    client = TestClient(app)

    # 1. Start Free guest session on eviction track
    r_guest = client.post("/api/v2/auth/guest?track=eviction")
    assert r_guest.status_code == 200, r_guest.text
    gdata = r_guest.json()
    assert gdata["guest"] is True
    assert gdata["authenticated"] is False
    assert gdata["track"] == "eviction"
    cid = gdata["active_case_id"]
    assert cid

    # 2. /auth/me reflects guest session
    r_me = client.get("/api/v2/auth/me")
    assert r_me.status_code == 200
    assert r_me.json()["guest"] is True
    assert r_me.json()["authenticated"] is False

    # 3. Guest can work inside their case (read case, check guide without 4-choice cold_start_track)
    r_case = client.get(f"/api/v2/cases/{cid}")
    assert r_case.status_code == 200
    assert r_case.json()["track"] == "eviction"

    r_guide = client.get(f"/api/v2/cases/{cid}/guide/status?station_id=S01")
    assert r_guide.status_code == 200
    gjson = r_guide.json()
    assert gjson["primary_action"]["hint"] == "Step 1 · Select Your Side"
    assert "Ticket · Family · Housing · Civil" not in str(gjson)

    # 4. Guest is gated at download with 401 + auth_required_for_download
    r_dl = client.get(f"/api/v2/cases/{cid}/binder.pdf")
    assert r_dl.status_code == 401
    assert r_dl.json().get("auth_required_for_download") is True

    # 5. Registering adopts the guest case seamlessly
    r_reg = client.post(
        "/api/v2/auth/register",
        json={"email": f"guest_upgrade_{uuid.uuid4().hex[:8]}@example.com", "password": "Password123!"},
    )
    assert r_reg.status_code == 200, r_reg.text
    assert r_reg.json()["authenticated"] is True
    assert r_reg.json()["active_case_id"] == cid

    r_me2 = client.get("/api/v2/auth/me")
    assert r_me2.status_code == 200
    assert r_me2.json()["authenticated"] is True
    assert r_me2.json()["guest"] is False

    # 6. Open a second track case, then DELETE /api/v2/auth/me wipes ALL cases in the account
    r_c2 = client.post("/api/v2/cases/open-track?track=civil")
    assert r_c2.status_code == 200
    cid2 = r_c2.json()["id"]
    assert cid2 != cid

    r_wipe = client.delete("/api/v2/auth/me")
    assert r_wipe.status_code == 200
    assert r_wipe.json()["deleted"] is True
    assert r_wipe.json()["cases_deleted"] >= 2


def test_commercial_lease_never_suggests_residential_ch92_deposit():
    from datetime import date
    from cf2.clocks import CLAIM_FAMILIES
    from cf2.s03_analyzer import _offline_candidates

    claims, _, _ = _offline_candidates(
        facts=[],
        today=date(2026, 12, 22),
        allowed_claims=CLAIM_FAMILIES,
        full_blob="commercial lease dispute over retail space security deposit withheld by commercial landlord",
    )
    claim_ids = {c["id"] for c in claims}
    assert "deposit" not in claim_ids


def test_commercial_lease_gemini_path_never_returns_ch92_deposit(tmp_path: Path, monkeypatch):
    from cf2.models import Case, Fact
    from cf2 import ai_brain, s03_analyzer

    monkeypatch.setenv("CF2_DATABASE_URL", f"sqlite:///{tmp_path / 'gemini_comm.db'}")
    init_db()
    monkeypatch.setattr(ai_brain, "api_key", lambda: "fake-key")
    monkeypatch.setattr(s03_analyzer, "_triage_domains", lambda *a, **kw: ["property_tenant", "contract_money"])
    monkeypatch.setattr(
        s03_analyzer,
        "_call_gemini_options",
        lambda *a, **kw: {
            "claim_options": [
                {"id": "deposit", "reason": "Residential security deposit", "elements": [], "matched_quotes": []},
                {"id": "debt_contract", "reason": "Commercial lease breach", "elements": [], "matched_quotes": []},
            ],
            "notice_options": [],
        },
    )

    with SessionLocal() as db:
        case = Case(user_id="u1", track="civil")
        db.add(case)
        db.flush()
        db.add(Fact(case_id=case.id, kind="event", text="Commercial lease dispute for retail space security deposit.", quote="commercial lease", confirmed=True))
        db.commit()
        res = s03_analyzer.analyze_s03_options(db, case)
        ids = {c["id"] for c in res["claim_options"]}
        assert "deposit" not in ids
        assert "debt_contract" in ids


def test_fail_closed_webhooks_and_beta_summary_when_secrets_unset(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("CF2_DATABASE_URL", f"sqlite:///{tmp_path / 'fail_closed.db'}")
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "on")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "whop")
    monkeypatch.delenv("CF2_WHOP_WEBHOOK_SECRET", raising=False)
    monkeypatch.delenv("CF2_ADMIN_TOKEN", raising=False)
    init_db()

    client = TestClient(app)
    r_whop = client.post("/api/v2/webhooks/whop", json={"action": "payment.succeeded"})
    assert r_whop.status_code == 503

    r_sum = client.get("/api/v2/beta/summary")
    assert r_sum.status_code == 403
