"""Security, Cross-User Isolation, Paywall Enforcement, Corrupt-Upload & Account-Delete Torture Tests."""
from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

from cf2.main import app


def test_cross_user_isolation_and_unauthenticated_rejection(monkeypatch: pytest.MonkeyPatch):
    """Prove User B and unauthenticated callers cannot read, edit, download, or delete User A's case."""
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "on")
    monkeypatch.setenv("CF2_BETA_INVITE_CODE", "")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "whop")
    monkeypatch.setenv("CF2_ENABLED_TRACKS", "civil,municipal,family")

    email_a = f"sec.a.{uuid.uuid4().hex[:8]}@example.com"
    email_b = f"sec.b.{uuid.uuid4().hex[:8]}@example.com"

    with TestClient(app) as client_a, TestClient(app) as client_b, TestClient(app) as client_anon:
        # Register User A and User B in isolated cookie sessions
        r_a = client_a.post("/api/v2/auth/register", json={"email": email_a, "password": "StrongPassword123!"})
        assert r_a.status_code == 200, r_a.text
        r_b = client_b.post("/api/v2/auth/register", json={"email": email_b, "password": "StrongPassword456!"})
        assert r_b.status_code == 200, r_b.text

        # User A uses their auto-provisioned case (or creates one if none exists)
        cid_a = r_a.json().get("active_case_id") or client_a.post("/api/v2/cases").json()["id"]
        assert client_a.put(
            f"/api/v2/cases/{cid_a}/stations/S01",
            json={"role": "plaintiff", "court_tier": "jp", "county": "Travis", "unlock_prep": True},
        ).status_code == 200
        up = client_a.post(
            f"/api/v2/cases/{cid_a}/stations/S04/exhibits",
            files={"file": ("private_receipt.txt", b"Private User A receipt $500", "text/plain")},
        )
        assert up.status_code in (200, 201)

        # Unauthenticated caller MUST be rejected (401 or 403)
        assert client_anon.get(f"/api/v2/cases/{cid_a}").status_code in (401, 403)
        assert client_anon.get(f"/api/v2/cases/{cid_a}/binder.pdf").status_code in (401, 403)
        assert client_anon.delete(f"/api/v2/cases/{cid_a}").status_code in (401, 403)

        # User B MUST NOT read, mutate, download, or delete User A's case (403 or 404)
        assert client_b.get(f"/api/v2/cases/{cid_a}").status_code in (403, 404)
        assert client_b.put(
            f"/api/v2/cases/{cid_a}/stations/S01",
            json={"role": "defendant"},
        ).status_code in (403, 404)
        assert client_b.get(f"/api/v2/cases/{cid_a}/binder.pdf").status_code in (403, 404)
        assert client_b.get(f"/api/v2/cases/{cid_a}/stations/S04").status_code in (403, 404)
        assert client_b.delete(f"/api/v2/cases/{cid_a}").status_code in (403, 404)

        # Unpaid User A cannot bypass Whop 402 paywall on binder or ticket kit
        assert client_a.get(f"/api/v2/cases/{cid_a}/binder.pdf").status_code == 402
        assert client_a.get(f"/api/v2/cases/{cid_a}/municipal/kit.zip?door=deferred").status_code == 402

        # Corrupt / malformed file uploads must NEVER cause a 500 server crash
        corrupt_bytes = b"NOT_A_REAL_PDF_OR_IMAGE_\x00\xff\xfe_GARBAGE"
        r_scan = client_a.post(
            f"/api/v2/cases/{cid_a}/municipal/scan-ticket",
            files={"file": ("corrupt_ticket.jpg", corrupt_bytes, "image/jpeg")},
        )
        assert r_scan.status_code < 500, f"Unexpected 500 on corrupt ticket upload: {r_scan.text}"

        r_pre = client_a.post(
            f"/api/v2/cases/{cid_a}/preflight/inspect",
            files={"file": ("corrupt_filing.pdf", corrupt_bytes, "application/pdf")},
            data={"filing_code": "Original Petition"},
        )
        assert r_pre.status_code < 500, f"Unexpected 500 on corrupt PDF preflight: {r_pre.text}"

        # Account deletion wipes User A's account and case cleanly
        del_acc = client_a.delete("/api/v2/auth/account")
        assert del_acc.status_code == 200
        assert client_a.get("/api/v2/auth/me").json()["authenticated"] is False
        assert client_a.get(f"/api/v2/cases/{cid_a}").status_code in (401, 403, 404)
