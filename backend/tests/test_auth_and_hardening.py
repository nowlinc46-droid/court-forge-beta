"""Tests for JWT auth, strict per-user case isolation, public roll helper, and cartridge verification metadata."""
from __future__ import annotations

from datetime import date
from fastapi.testclient import TestClient
import pytest

from app.config import settings
from app.db.database import init_db, normalize_database_url
from app.main import app
from app.services.cartridge_loader import REQUIRED_METADATA_FIELDS, list_cartridges
from app.services.case_truth import roll_non_court_day


@pytest.fixture(autouse=True)
def _ensure_tables():
    init_db()


def test_register_login_and_strict_per_user_case_isolation():
    client = TestClient(app)

    # Register User A
    reg_a = client.post(
        "/api/auth/register",
        json={"email": "alice.test@example.com", "password": "strong-password-123", "display_name": "Alice"},
    )
    if reg_a.status_code == 409:
        reg_a = client.post(
            "/api/auth/login",
            json={"email": "alice.test@example.com", "password": "strong-password-123"},
        )
    assert reg_a.status_code in (200, 201), reg_a.text
    token_a = reg_a.json()["access_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    # Register User B
    reg_b = client.post(
        "/api/auth/register",
        json={"email": "bob.test@example.com", "password": "strong-password-456", "display_name": "Bob"},
    )
    if reg_b.status_code == 409:
        reg_b = client.post(
            "/api/auth/login",
            json={"email": "bob.test@example.com", "password": "strong-password-456"},
        )
    assert reg_b.status_code in (200, 201), reg_b.text
    token_b = reg_b.json()["access_token"]
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # Wrong password rejected
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "alice.test@example.com", "password": "wrong-password"},
    )
    assert bad_login.status_code == 401

    # Invalid bearer token rejected
    bad_tok = client.get("/api/cases/default", headers={"Authorization": "Bearer not-a-real-jwt"})
    assert bad_tok.status_code == 401

    # User A gets her own private default case and updates its title
    case_a = client.get("/api/cases/default", headers=headers_a)
    assert case_a.status_code == 200
    case_a_id = case_a.json()["id"]
    upd_a = client.patch(
        f"/api/cases/{case_a_id}",
        json={"title": "Alice Private Matter"},
        headers=headers_a,
    )
    assert upd_a.status_code == 200
    assert upd_a.json()["title"] == "Alice Private Matter"

    # User B gets a DIFFERENT case and CANNOT read, modify, or upload to User A's case
    case_b = client.get("/api/cases/default", headers=headers_b)
    assert case_b.status_code == 200
    assert case_b.json()["id"] != case_a_id
    assert case_b.json()["title"] != "Alice Private Matter"

    # Cross-tenant read/write/export attempts return 404 (never leak existence)
    assert client.get(f"/api/cases/{case_a_id}", headers=headers_b).status_code == 404
    assert (
        client.patch(f"/api/cases/{case_a_id}", json={"title": "Hacked"}, headers=headers_b).status_code
        == 404
    )
    assert (
        client.get(f"/api/cases/{case_a_id}/efile/preflight", headers=headers_b).status_code == 404
    )
    assert (
        client.get(f"/api/cases/{case_a_id}/archive.zip", headers=headers_b).status_code == 404
    )

    # User B's case list contains ONLY User B's cases
    list_b = client.get("/api/cases", headers=headers_b)
    assert list_b.status_code == 200
    b_ids = {c["id"] for c in list_b.json()}
    assert case_a_id not in b_ids


def test_enforced_auth_blocks_anonymous_access(monkeypatch):
    client = TestClient(app)
    monkeypatch.setattr(settings, "require_auth", True)

    status_resp = client.get("/api/auth/status")
    assert status_resp.status_code == 200
    assert status_resp.json()["auth_enforced"] is True
    assert status_resp.json()["authenticated"] is False

    anon_default = client.get("/api/cases/default")
    assert anon_default.status_code == 401
    assert anon_default.json()["detail"]["code"] == "AUTH_REQUIRED"

    anon_list = client.get("/api/cases")
    assert anon_list.status_code == 401


def test_cartridge_verification_metadata_and_public_roll_helper():
    cartridges = list_cartridges()
    assert len(cartridges) == 4
    for cart in cartridges:
        for field in REQUIRED_METADATA_FIELDS:
            assert cart.get(field), f"Cartridge {cart['id']} missing {field}"
        assert isinstance(cart["official_source_urls"], list)
        assert all(u.startswith("https://") for u in cart["official_source_urls"])

    # Saturday 2026-07-04 (also Independence Day observed Friday 2026-07-03) rolls cleanly to Monday 2026-07-06
    rolled_date, was_rolled, note = roll_non_court_day(date(2026, 7, 4))
    assert was_rolled is True
    assert rolled_date == date(2026, 7, 6)
    assert "weekend" in note.lower() or "court day" in note.lower()

    # Postgres URI normalization for Supabase / Neon / Render / Railway
    assert (
        normalize_database_url("postgres://user:pw@host:5432/db?sslmode=require")
        == "postgresql+psycopg://user:pw@host:5432/db?sslmode=require"
    )
    assert (
        normalize_database_url("postgresql://user:pw@host:5432/db")
        == "postgresql+psycopg://user:pw@host:5432/db"
    )
    assert normalize_database_url("sqlite:///./local.db") == "sqlite:///./local.db"


def test_five_procedural_gates_and_409_template_blocking():
    client = TestClient(app)
    case_resp = client.get("/api/cases/default")
    assert case_resp.status_code == 200
    cid = case_resp.json()["id"]
    client.post(f"/api/cases/{cid}/reset-blank")

    # 1. Verify all 6 tracks expose authentic milestone labels
    procs = client.get("/api/proceedings").json()
    assert len(procs) == 6
    for p in procs:
        assert p.get("milestone_primary_label")
        assert p.get("milestone_discovery_label")
        assert p.get("milestone_judgment_label")

    # 2. Discovery Prerequisite Gate starts BLOCKED before discovery_open=True
    c0 = client.patch(f"/api/cases/{cid}", json={"proceeding_type": "civil_defense", "discovery_open": False}).json()
    actions0 = {a["id"]: a for a in c0["ripeness_actions"]}
    assert actions0["discovery_window"]["status"] == "BLOCKED"

    # Unlocking discovery_open flips discovery_window to AVAILABLE
    c1 = client.patch(f"/api/cases/{cid}", json={"answer_filed": True, "discovery_open": True}).json()
    actions1 = {a["id"]: a for a in c1["ripeness_actions"]}
    assert actions1["discovery_window"]["status"] == "AVAILABLE"
    assert actions1["summary_judgment"]["status"] == "AVAILABLE"

    # 3. Post-Judgment Lockdown closes all pre-trial actions and makes Appeal ONLY OPTION
    c_post = client.patch(
        f"/api/cases/{cid}",
        json={"judgment_entered": True, "judgment_date_iso": "2026-11-15"},
    ).json()
    actions_post = {a["id"]: a for a in c_post["ripeness_actions"]}
    for pre_id in ("original_answer", "discovery_window", "jury_demand", "summary_judgment"):
        assert actions_post[pre_id]["status"] == "BLOCKED"
        assert "CLOSED · POST-JUDGMENT" in actions_post[pre_id]["reason"]
        assert actions_post[pre_id]["draft_template"] is None
    assert actions_post["notice_of_appeal"]["status"] == "ONLY OPTION"

    # 4. Backend HTTP 409 rejects track-blocked .docx & efile envelope templates
    r_crim_on_civil = client.post(
        f"/api/cases/{cid}/drafts/docx",
        json={"template_id": "criminal_discovery", "include_spanish_summary": False},
    )
    assert r_crim_on_civil.status_code == 409
    assert r_crim_on_civil.json()["detail"]["code"] == "TEMPLATE_BLOCKED_FOR_TRACK"

    r_fam_on_civil = client.post(
        f"/api/cases/{cid}/efile/envelope.zip",
        json={"template_id": "family_response", "include_spanish_summary": False},
    )
    assert r_fam_on_civil.status_code == 409
    assert r_fam_on_civil.json()["detail"]["code"] == "TEMPLATE_BLOCKED_FOR_TRACK"

    # Switch to criminal_defense & administrative: civil jury_demand must be rejected with HTTP 409
    for track in ("criminal_defense", "administrative"):
        client.patch(f"/api/cases/{cid}", json={"proceeding_type": track})
        r_jury = client.post(
            f"/api/cases/{cid}/drafts/docx",
            json={"template_id": "jury_demand", "include_spanish_summary": False},
        )
        assert r_jury.status_code == 409, f"Expected 409 for jury_demand on {track}"
        assert r_jury.json()["detail"]["code"] == "TEMPLATE_BLOCKED_FOR_TRACK"

    # Clean up back to blank civil_defense
    client.post(f"/api/cases/{cid}/reset-blank")
