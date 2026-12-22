"""Tests for Developer-Only Runtime Mode (X-Ray, Hydrator, Change-Order Notes)."""
from __future__ import annotations

import importlib
import sys

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CF2_DATABASE_URL", f"sqlite:///{tmp_path / 'dev_runtime.db'}")
    monkeypatch.setenv("CF2_VAULT_DIR", str(tmp_path / "vault"))
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "on")
    monkeypatch.setenv("CF2_BETA_INVITE_CODE", "")
    for mod in [m for m in list(sys.modules) if m == "cf2" or m.startswith("cf2.")]:
        sys.modules.pop(mod, None)
    main = importlib.import_module("cf2.main")
    with TestClient(main.app) as c:
        yield c


def test_dev_runtime_endpoints_blocked_for_ordinary_users_and_work_for_dev(client):
    # 1. Ordinary user must get 403 on all dev endpoints
    reg_ord = client.post(
        "/api/v2/auth/register",
        json={"email": "regular.user@example.com", "password": "Password123!"},
    )
    assert reg_ord.status_code == 200
    cid_ord = reg_ord.json()["active_case_id"]
    assert client.post(f"/api/v2/dev/cases/{cid_ord}/hydrate", json={"preset": "civil_dtpa_ready"}).status_code == 403
    assert client.post(f"/api/v2/dev/cases/{cid_ord}/notes", json={"station_id": "S08", "note": "test"}).status_code == 403
    assert client.get("/api/v2/dev/notes").status_code == 403

    # 2. Dev user (cliftonnowlin5150@gmail.com) can hydrate, log notes, list, and delete
    reg_dev = client.post(
        "/api/v2/auth/register",
        json={"email": "cliftonnowlin5150@gmail.com", "password": "DevPassword123!"},
    )
    assert reg_dev.status_code == 200
    cid_dev = reg_dev.json()["active_case_id"]

    hyd = client.post(f"/api/v2/dev/cases/{cid_dev}/hydrate", json={"preset": "civil_post_service_default"})
    assert hyd.status_code == 200
    assert hyd.json()["station"] == "S10"

    saved = client.post(
        f"/api/v2/dev/cases/{cid_dev}/notes",
        json={"station_id": "S10", "note": "Add TRCP 500.9 bridge card", "ui_url": "https://courtforge.iconintelligenceent.com/"},
    )
    assert saved.status_code == 201
    nid = saved.json()["id"]

    listed = client.get("/api/v2/dev/notes")
    assert listed.status_code == 200
    assert any(n["id"] == nid and "TRCP 500.9" in n["note"] for n in listed.json()["notes"])

    deleted = client.delete(f"/api/v2/dev/notes/{nid}")
    assert deleted.status_code == 200 and deleted.json()["deleted"] is True
