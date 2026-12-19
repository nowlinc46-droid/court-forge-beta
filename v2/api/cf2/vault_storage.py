"""Cloudflare R2 (S3-compatible) + Local Disk Write-Through / Read-Through Vault Storage.

- When CF2_R2_BUCKET + CF2_R2_ENDPOINT + CF2_R2_ACCESS_KEY_ID + CF2_R2_SECRET_ACCESS_KEY are set:
  * Uploads write to local cache AND immediately mirror to Cloudflare R2.
  * Reads serve from local cache if present, or transparently hydrate from R2 after a container restart.
  * Deletes remove from BOTH local cache and Cloudflare R2 (honoring 1-tap privacy deletion).
- When R2 env vars are unset (local dev & unit tests): pure local disk, zero network calls.
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Any

from cf2.db import API_ROOT

_S3_CLIENT: Any = None
_S3_CLIENT_KEY: tuple[str, str, str] | None = None


def vault_root() -> Path:
    return Path(os.environ.get("CF2_VAULT_DIR") or (API_ROOT / "data" / "vault")).resolve()


def r2_config() -> dict[str, str]:
    return {
        "bucket": (os.getenv("CF2_R2_BUCKET") or "").strip(),
        "endpoint": (os.getenv("CF2_R2_ENDPOINT") or "").strip(),
        "access_key": (os.getenv("CF2_R2_ACCESS_KEY_ID") or "").strip(),
        "secret_key": (os.getenv("CF2_R2_SECRET_ACCESS_KEY") or "").strip(),
    }


def r2_enabled() -> bool:
    cfg = r2_config()
    return bool(cfg["bucket"] and cfg["endpoint"] and cfg["access_key"] and cfg["secret_key"])


def _client():
    global _S3_CLIENT, _S3_CLIENT_KEY
    cfg = r2_config()
    key = (cfg["endpoint"], cfg["access_key"], cfg["secret_key"])
    if _S3_CLIENT is not None and _S3_CLIENT_KEY == key:
        return _S3_CLIENT
    import boto3
    from botocore.config import Config

    _S3_CLIENT = boto3.client(
        "s3",
        endpoint_url=cfg["endpoint"],
        aws_access_key_id=cfg["access_key"],
        aws_secret_access_key=cfg["secret_key"],
        region_name="auto",
        config=Config(signature_version="s3v4"),
    )
    _S3_CLIENT_KEY = key
    return _S3_CLIENT


def _safe_local_path(storage_key: str) -> Path:
    base = vault_root()
    clean_key = (storage_key or "").lstrip("/\\")
    target = (base / clean_key).resolve()
    if base not in target.parents and target != base:
        raise ValueError("Invalid storage_key outside vault root")
    return target


def mirror_file_to_r2(storage_key: str, local_path: Path, content_type: str = "application/octet-stream") -> bool:
    """Mirror an already-written local file up to Cloudflare R2 when R2 is configured."""
    if not r2_enabled() or not local_path.is_file():
        return False
    cfg = r2_config()
    clean_key = (storage_key or "").lstrip("/\\")
    with local_path.open("rb") as fh:
        _client().put_object(
            Bucket=cfg["bucket"],
            Key=clean_key,
            Body=fh,
            ContentType=content_type or "application/octet-stream",
        )
    return True


def put_bytes(storage_key: str, data: bytes, content_type: str = "application/octet-stream") -> Path:
    """Write bytes to local Vault cache and mirror to Cloudflare R2 if enabled."""
    dest = _safe_local_path(storage_key)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    if r2_enabled():
        cfg = r2_config()
        clean_key = (storage_key or "").lstrip("/\\")
        _client().put_object(
            Bucket=cfg["bucket"],
            Key=clean_key,
            Body=data,
            ContentType=content_type or "application/octet-stream",
        )
    return dest


def ensure_local(storage_key: str) -> Path | None:
    """Return local file path, hydrating from Cloudflare R2 if missing after a container restart."""
    if not storage_key:
        return None
    try:
        target = _safe_local_path(storage_key)
    except ValueError:
        return None
    if target.is_file():
        return target
    if not r2_enabled():
        return None
    try:
        cfg = r2_config()
        clean_key = storage_key.lstrip("/\\")
        resp = _client().get_object(Bucket=cfg["bucket"], Key=clean_key)
        body = resp["Body"].read()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(body)
        return target
    except Exception:
        return None


def delete_key(storage_key: str) -> None:
    """Delete a single object from local cache and Cloudflare R2."""
    if not storage_key:
        return
    try:
        target = _safe_local_path(storage_key)
        target.unlink(missing_ok=True)
    except ValueError:
        pass
    if r2_enabled():
        try:
            cfg = r2_config()
            _client().delete_object(Bucket=cfg["bucket"], Key=storage_key.lstrip("/\\"))
        except Exception:
            pass


def delete_case_prefix(case_id: str) -> None:
    """Delete all Vault files for a case from Cloudflare R2 (all continuation pages) AND local disk.

    Raises on R2 or local deletion failure so callers never falsely report deletion succeeded.
    """
    if r2_enabled():
        cfg = r2_config()
        cli = _client()
        prefix = f"{case_id}/"
        token: str | None = None
        while True:
            kwargs: dict[str, Any] = {"Bucket": cfg["bucket"], "Prefix": prefix}
            if token:
                kwargs["ContinuationToken"] = token
            resp = cli.list_objects_v2(**kwargs)
            keys = [{"Key": obj["Key"]} for obj in (resp.get("Contents") or [])]
            if keys:
                del_resp = cli.delete_objects(Bucket=cfg["bucket"], Delete={"Objects": keys})
                errors = del_resp.get("Errors") if isinstance(del_resp, dict) else None
                if errors:
                    raise RuntimeError(f"R2 delete_objects reported errors for case {case_id}: {errors}")
            if not resp.get("IsTruncated"):
                break
            token = resp.get("NextContinuationToken")
            if not token:
                break

    local_dir = vault_root() / case_id
    if local_dir.exists() and local_dir.is_dir():
        shutil.rmtree(local_dir)
