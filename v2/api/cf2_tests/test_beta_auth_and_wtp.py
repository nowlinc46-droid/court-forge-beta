"""Tests for Passwordless Magic Link Auth + Invite Code + 1-Case Unlimited + Pipeline-Earned WTP Binder Unlock."""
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
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "on")
    monkeypatch.setenv("CF2_BETA_INVITE_CODE", "TXBETA26")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "beta_earned")
    monkeypatch.setenv("CF2_BINDER_PRICE_CENTS", "4900")
    monkeypatch.setenv("CF2_MAX_CASES_PER_USER", "1")
    monkeypatch.setenv("CF2_RATE_LIMIT_PER_MIN", "0")
    monkeypatch.setenv("CF2_ADMIN_TOKEN", "beta-secret")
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
        p.insert_text((72, y), ln, fontsize=10, fontname="helv")
        y += 16
    blob = doc.tobytes()
    doc.close()
    return blob


def test_magic_link_invite_code_one_case_unlimited_and_earned_wtp_unlock(client):
    # 1. Unauthenticated case creation blocked when CF2_AUTH_REQUIRED=on
    assert client.post("/api/v2/cases").status_code == 401

    # 2. New signup without valid invite code rejected (403)
    bad_inv = client.post("/api/v2/auth/request-link", json={"email": "tamara@example.com", "invite_code": "WRONG"})
    assert bad_inv.status_code == 403

    # 3. Valid invite code issues 6-digit dev_code & magic link -> verify sets cookie + creates 1 free case
    req = client.post("/api/v2/auth/request-link", json={"email": "tamara@example.com", "invite_code": "TXBETA26"})
    assert req.status_code == 200, req.text
    dev_code = req.json()["dev_code"]

    ver = client.post("/api/v2/auth/verify", json={"email": "tamara@example.com", "code": dev_code})
    assert ver.status_code == 200, ver.text
    cid = ver.json()["active_case_id"]
    assert cid

    # 4. 1 Free Case per User enforced (2nd POST /cases returns 402)
    assert client.post("/api/v2/cases").status_code == 402

    # 5. Before pipeline earned (Intake + Clocks + 6/6 Scanner), binder.pdf is 402 & beta-unlock is 409
    assert client.get(f"/api/v2/cases/{cid}/binder.pdf").status_code == 402
    assert client.post(f"/api/v2/cases/{cid}/billing/beta-unlock", json={"wtp_answer": "yes_anchor"}).status_code == 409

    # 6. Complete Intake + Clocks + 6/6 Scanner
    client.put(f"/api/v2/cases/{cid}/stations/S01", json={"role": "plaintiff", "court_tier": "jp", "county": "Travis", "posture": "pre_suit", "unlock_prep": True})
    client.post(f"/api/v2/cases/{cid}/parties", json={"side": "plaintiff", "spoken": "Tamara Ellis"})
    s02 = client.get(f"/api/v2/cases/{cid}/stations/S02").json()
    for p in s02["parties"]:
        client.patch(f"/api/v2/cases/{cid}/parties/{p['id']}", json={"confirmed": True})
    client.put(f"/api/v2/cases/{cid}/stations/S03", json={"claim_decision": {"id": "debt_contract", "decision": "applies", "trigger_date": "2026-06-01"}})
    pet_pdf = _make_pdf([
        "IN THE JUSTICE COURT OF TRAVIS COUNTY, TEXAS",
        "Tamara Ellis v. Lone Star Movers LLC",
        "PLAINTIFF'S ORIGINAL PETITION",
        "/s/ Tamara Ellis · tamara@example.com · 512-555-0199",
    ])
    scan = client.post(
        f"/api/v2/cases/{cid}/preflight/inspect",
        files={"file": ("pet.pdf", pet_pdf, "application/pdf")},
        data={"filing_code": "Small Claims Petition (Justice Court)"},
    ).json()
    assert scan["ready"] is True, scan

    # 7. Value Moment WTP tap unlocks UNLIMITED Binder recompiles for this case!
    unlock = client.post(f"/api/v2/cases/{cid}/billing/beta-unlock", json={"wtp_answer": "yes_anchor"})
    assert unlock.status_code == 200, unlock.text
    assert unlock.json()["unlocked"] is True

    # Multiple recompiles on the same case succeed (200)
    assert client.get(f"/api/v2/cases/{cid}/binder.pdf").status_code == 200
    assert client.get(f"/api/v2/cases/{cid}/binder.pdf").status_code == 200

    # 8. WTP signal appears in PII-free beta summary
    summary = client.get("/api/v2/beta/summary?admin_token=beta-secret").json()
    assert summary["wtp_total"] == 1
    assert summary["wtp_breakdown"]["yes_anchor"] == 1

    # 9. Returning user can request a new magic link WITHOUT re-entering invite code
    req2 = client.post("/api/v2/auth/request-link", json={"email": "tamara@example.com"})
    assert req2.status_code == 200


def test_live_readonly_demo_case_and_write_guard(client, monkeypatch):
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "on")
    monkeypatch.setenv("CF2_BETA_INVITE_CODE", "TXBETA26")

    # Unauthenticated visitor can enter the live read-only Tamara Ellis sample courthouse
    res = client.get("/api/v2/demo/case")
    assert res.status_code == 200
    data = res.json()
    assert data["id"] == "demo-tamara-ellis"
    assert "Tamara Ellis" in data["caption"]
    assert "Lone Star Movers LLC" in data["caption"]
    assert data["cause_number"] == "J2-CV-26-004340"
    assert "S15" in data["unlocked"]

    # Truth ledger sums DAMAGES only ($4,340.00), excluding $2,400 paid and $800 TRE 408 offer
    truth = client.get("/api/v2/cases/demo-tamara-ellis/truth")
    assert truth.status_code == 200
    money = truth.json()["money"]
    assert money["claimed_total"] == 4340.0
    assert money["offer_total_excluded"] == 800.0

    # All mutating / AI calls against the demo case are strictly blocked with 403
    r_story = client.post("/api/v2/cases/demo-tamara-ellis/stations/S02/story", json={"text": "overwrite"})
    assert r_story.status_code == 403
    r_del = client.delete("/api/v2/cases/demo-tamara-ellis")
    assert r_del.status_code == 403


def test_three_track_readonly_demo_cases_and_guards(client, monkeypatch):
    """Verify GET /api/v2/demo/case?track=civil|family|municipal works unauthenticated under CF2_AUTH_REQUIRED=on
    and that POST/PUT/DELETE returns 403 on all 3 deterministic demo case IDs.
    """
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "on")
    monkeypatch.setenv("CF2_BETA_INVITE_CODE", "TXBETA26")

    # 1. Civil track (default & explicit)
    r_civ_default = client.get("/api/v2/demo/case")
    assert r_civ_default.status_code == 200, r_civ_default.text
    r_civ = client.get("/api/v2/demo/case?track=civil")
    assert r_civ.status_code == 200, r_civ.text
    civ = r_civ.json()
    assert civ["id"] == "demo-tamara-ellis"
    assert civ["track"] == "civil"
    assert "Tamara Ellis" in civ["caption"]

    # 2. Family & Custody track
    r_fam = client.get("/api/v2/demo/case?track=family")
    assert r_fam.status_code == 200, r_fam.text
    fam = r_fam.json()
    assert fam["id"] == "demo-tx-family-0001"
    assert fam["track"] == "family"
    assert fam["family_subtrack"] == "divorce"
    assert fam["caption"] == "In the Matter of the Marriage of Jordan Baker and Taylor Baker"
    assert fam["family_meta"]["minor_initials"] == ["A.B.", "S.B."]

    fam_sum_r = client.get("/api/v2/cases/demo-tx-family-0001/family/summary")
    assert fam_sum_r.status_code == 200, fam_sum_r.text
    fam_sum = fam_sum_r.json()
    assert fam_sum["minor_initials"] == ["A.B.", "S.B."]
    assert fam_sum["guideline_support"]["net_monthly_resources"] == 6000.0
    assert fam_sum["guideline_support"]["statutory_cap"] == 11700.0
    assert fam_sum["guideline_support"]["estimated_monthly_support"] == 1500.0
    assert any(c["kind"] == "tx_family_60d_wait" for c in fam_sum["clocks"])
    assert fam_sum["spo_reference"]["under_50_miles_espo"]

    # 3. Free City Ticket (Municipal) track
    r_mun = client.get("/api/v2/demo/case?track=municipal")
    assert r_mun.status_code == 200, r_mun.text
    mun = r_mun.json()
    assert mun["id"] == "demo-tx-ticket-0001"
    assert mun["track"] == "municipal"
    assert mun["cause_number"] == "TX-0001234"

    mun_sum_r = client.get("/api/v2/cases/demo-tx-ticket-0001/municipal/summary")
    assert mun_sum_r.status_code == 200, mun_sum_r.text
    mun_sum = mun_sum_r.json()
    assert mun_sum["meta"]["citation_number"] == "TX-0001234"
    assert "Sample City Municipal Court" in mun_sum["meta"]["court_name"]
    assert "Speeding" in mun_sum["meta"]["violation_desc"]
    assert "Expired" in mun_sum["meta"]["warnings_desc"]
    assert mun_sum["meta"]["ticket_confirmed"] is True
    door_ids = {d["id"] for d in mun_sum["doors"]}
    assert "deferred" in door_ids and "compliance" in door_ids

    # 4. Direct GET /api/v2/cases/{demo_id} succeeds unauthenticated for all 3 IDs
    for did in ("demo-tamara-ellis", "demo-tx-family-0001", "demo-tx-ticket-0001"):
        assert client.get(f"/api/v2/cases/{did}").status_code == 200

    # 5. POST / PUT / DELETE strictly blocked with 403 on ALL 3 demo case IDs
    for did in ("demo-tamara-ellis", "demo-tx-family-0001", "demo-tx-ticket-0001"):
        assert client.post(f"/api/v2/cases/{did}/stations/S02/story", json={"text": "mut"}).status_code == 403
        assert client.put(f"/api/v2/cases/{did}/stations/S01", json={"role": "defendant"}).status_code == 403
        assert client.delete(f"/api/v2/cases/{did}").status_code == 403


def test_open_beta_signup_without_invite_code(client, monkeypatch):
    monkeypatch.setenv("CF2_BETA_INVITE_CODE", "")
    monkeypatch.setenv("RESEND_API_KEY", "")
    monkeypatch.setenv("CF2_PUBLIC_ORIGIN", "http://127.0.0.1:8790")

    me = client.get("/api/v2/auth/me")
    assert me.status_code == 200
    assert me.json()["invite_required"] is False

    req = client.post("/api/v2/auth/request-link", json={"email": "openbeta@example.com"})
    assert req.status_code == 200, req.text
    dev_code = req.json()["dev_code"]

    ver = client.post("/api/v2/auth/verify", json={"email": "openbeta@example.com", "code": dev_code})
    assert ver.status_code == 200, ver.text
    assert ver.json()["authenticated"] is True
    assert ver.json()["active_case_id"]


def test_production_resend_failure_never_leaks_dev_code(client, monkeypatch):
    import cf2.routes_auth as routes_auth

    monkeypatch.setenv("CF2_BETA_INVITE_CODE", "")
    monkeypatch.setenv("RESEND_API_KEY", "re_test_live_key")
    monkeypatch.setenv("CF2_PUBLIC_ORIGIN", "https://courtforgetx.com")

    class _FakeResp:
        status_code = 403

    monkeypatch.setattr(routes_auth.httpx, "post", lambda *args, **kwargs: _FakeResp())

    res = client.post("/api/v2/auth/request-link", json={"email": "stranger@example.com"})
    assert res.status_code == 503
    body = res.json()
    assert "dev_code" not in body
    assert "dev_magic_url" not in body


def test_email_password_register_and_login_flow(client, monkeypatch):
    monkeypatch.setenv("CF2_BETA_INVITE_CODE", "")

    # Short password rejected (422)
    short = client.post("/api/v2/auth/register", json={"email": "texan@example.com", "password": "short"})
    assert short.status_code == 422

    # Register creates user + 1 free case + session cookie
    reg = client.post("/api/v2/auth/register", json={"email": "texan@example.com", "password": "StrongPassword123!"})
    assert reg.status_code == 200, reg.text
    cid = reg.json()["active_case_id"]
    assert cid

    # Duplicate register rejected (409)
    dup = client.post("/api/v2/auth/register", json={"email": "texan@example.com", "password": "AnotherPassword123!"})
    assert dup.status_code == 409

    # Logout, then wrong password rejected (401)
    client.post("/api/v2/auth/logout")
    bad = client.post("/api/v2/auth/login", json={"email": "texan@example.com", "password": "WrongPassword!"})
    assert bad.status_code == 401

    # Valid login restores exact same case
    ok = client.post("/api/v2/auth/login", json={"email": "texan@example.com", "password": "StrongPassword123!"})
    assert ok.status_code == 200, ok.text
    assert ok.json()["active_case_id"] == cid


def test_google_id_token_sign_in_and_audience_guard(client, monkeypatch):
    import cf2.routes_auth as routes_auth

    monkeypatch.setenv("CF2_BETA_INVITE_CODE", "")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "12345-test.apps.googleusercontent.com")

    me = client.get("/api/v2/auth/me").json()
    assert me["google_client_id"] == "12345-test.apps.googleusercontent.com"

    class _FakeResp:
        def __init__(self, status_code: int, payload: dict):
            self.status_code = status_code
            self._payload = payload

        def json(self):
            return self._payload

    # Audience mismatch blocked (401)
    monkeypatch.setattr(
        routes_auth.httpx,
        "get",
        lambda *args, **kwargs: _FakeResp(
            200,
            {
                "aud": "wrong-client-id.apps.googleusercontent.com",
                "iss": "https://accounts.google.com",
                "email": "googleuser@example.com",
                "email_verified": "true",
                "sub": "google-sub-001",
            },
        ),
    )
    bad = client.post("/api/v2/auth/google", json={"credential": "fake.jwt.token"})
    assert bad.status_code == 401

    # Valid Google ID token creates user + 1 free case + session cookie
    monkeypatch.setattr(
        routes_auth.httpx,
        "get",
        lambda *args, **kwargs: _FakeResp(
            200,
            {
                "aud": "12345-test.apps.googleusercontent.com",
                "iss": "https://accounts.google.com",
                "email": "googleuser@example.com",
                "email_verified": "true",
                "sub": "google-sub-001",
            },
        ),
    )
    ok = client.post("/api/v2/auth/google", json={"credential": "valid.jwt.token"})
    assert ok.status_code == 200, ok.text
    assert ok.json()["authenticated"] is True
    assert ok.json()["user"]["email"] == "googleuser@example.com"
    assert ok.json()["active_case_id"]


