"""Unit tests for Cloudflare R2 write-through / read-through Vault storage."""
from __future__ import annotations

import io

import pytest

from cf2 import vault_storage


class _FakeS3:
    def __init__(self):
        self.store: dict[str, bytes] = {}

    def put_object(self, Bucket: str, Key: str, Body, ContentType: str = ""):
        data = Body.read() if hasattr(Body, "read") else bytes(Body)
        self.store[f"{Bucket}/{Key}"] = data

    def get_object(self, Bucket: str, Key: str):
        data = self.store[f"{Bucket}/{Key}"]
        return {"Body": io.BytesIO(data)}

    def delete_object(self, Bucket: str, Key: str):
        self.store.pop(f"{Bucket}/{Key}", None)

    def list_objects_v2(self, Bucket: str, Prefix: str = ""):
        prefix = f"{Bucket}/{Prefix}"
        return {"Contents": [{"Key": k.split("/", 1)[1]} for k in self.store if k.startswith(prefix)]}

    def delete_objects(self, Bucket: str, Delete: dict):
        for item in Delete.get("Objects") or []:
            self.store.pop(f"{Bucket}/{item['Key']}", None)


def test_r2_write_through_and_hydration_after_container_restart(tmp_path, monkeypatch: pytest.MonkeyPatch):
    fake = _FakeS3()
    monkeypatch.setenv("CF2_VAULT_DIR", str(tmp_path))
    monkeypatch.setenv("CF2_R2_BUCKET", "courtforge-vault")
    monkeypatch.setenv("CF2_R2_ENDPOINT", "https://acct123.r2.cloudflarestorage.com")
    monkeypatch.setenv("CF2_R2_ACCESS_KEY_ID", "test-key")
    monkeypatch.setenv("CF2_R2_SECRET_ACCESS_KEY", "test-secret")
    monkeypatch.setattr(vault_storage, "_client", lambda: fake)

    assert vault_storage.r2_enabled() is True
    local_file = vault_storage.put_bytes("case1/ex01.pdf", b"%PDF-1.4 hello r2", "application/pdf")
    assert local_file.is_file()
    assert "courtforge-vault/case1/ex01.pdf" in fake.store

    # Simulate Render Free container restart wiping /data/vault on disk
    local_file.unlink()
    assert not local_file.exists()

    # ensure_local hydrates seamlessly from R2
    hydrated = vault_storage.ensure_local("case1/ex01.pdf")
    assert hydrated is not None and hydrated.is_file()
    assert hydrated.read_bytes() == b"%PDF-1.4 hello r2"

    # 1-tap case deletion wipes both local disk and R2
    vault_storage.delete_case_prefix("case1")
    assert not hydrated.exists()
    assert "courtforge-vault/case1/ex01.pdf" not in fake.store
