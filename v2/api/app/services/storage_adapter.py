"""Pluggable Vault Object Storage Adapter (Local Disk in Dev / Cloudflare R2 S3-Compatible in Prod)."""
from __future__ import annotations

from pathlib import Path
from typing import Protocol

from app.config import settings


class VaultStorage(Protocol):
    def put_bytes(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None: ...
    def get_bytes(self, key: str) -> bytes | None: ...
    def delete_key(self, key: str) -> None: ...
    def local_path(self, key: str) -> Path | None: ...


class LocalVaultStorage:
    def __init__(self, root_dir: str) -> None:
        self.root = Path(root_dir)

    def put_bytes(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
        target = self.root / key
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    def get_bytes(self, key: str) -> bytes | None:
        target = self.root / key
        return target.read_bytes() if target.exists() else None

    def delete_key(self, key: str) -> None:
        target = self.root / key
        if target.exists():
            target.unlink(missing_ok=True)

    def local_path(self, key: str) -> Path | None:
        target = self.root / key
        return target if target.exists() else None


class CloudflareR2Storage:
    """S3-compatible adapter for Cloudflare R2 ($0 egress, 10 GB free tier)."""

    def __init__(self) -> None:
        if not (settings.r2_endpoint_url and settings.r2_bucket_name and settings.r2_access_key_id and settings.r2_secret_access_key):
            raise RuntimeError(
                "STORAGE_BACKEND=r2 requires R2_ENDPOINT_URL, R2_BUCKET_NAME, R2_ACCESS_KEY_ID, and R2_SECRET_ACCESS_KEY."
            )
        try:
            import boto3  # type: ignore
        except ImportError as exc:
            raise RuntimeError("Install boto3 (`pip install boto3`) to enable Cloudflare R2 storage.") from exc

        self.bucket = settings.r2_bucket_name
        self.client = boto3.client(
            "s3",
            endpoint_url=settings.r2_endpoint_url,
            aws_access_key_id=settings.r2_access_key_id,
            aws_secret_access_key=settings.r2_secret_access_key,
            region_name="auto",
        )

    def put_bytes(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
        self.client.put_object(Bucket=self.bucket, Key=key, Body=data, ContentType=content_type)

    def get_bytes(self, key: str) -> bytes | None:
        try:
            resp = self.client.get_object(Bucket=self.bucket, Key=key)
            return resp["Body"].read()
        except Exception:
            return None

    def delete_key(self, key: str) -> None:
        try:
            self.client.delete_object(Bucket=self.bucket, Key=key)
        except Exception:
            pass

    def local_path(self, key: str) -> Path | None:
        return None


def get_vault_storage() -> VaultStorage:
    if settings.storage_backend.lower() == "r2":
        return CloudflareR2Storage()
    return LocalVaultStorage(settings.local_storage_dir)
