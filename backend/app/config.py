"""Application settings with safe dev defaults and strict production checks."""
from __future__ import annotations

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB_PATH = BACKEND_ROOT / "data" / "courtforge.db"
DEFAULT_VAULT_PATH = BACKEND_ROOT / "data" / "vault"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    courtforge_env: str = "development"
    require_auth: bool | None = None  # Defaults to True in production, False in local dev unless overridden
    database_url: str = f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"
    jwt_secret_key: str = "dev-only-change-in-production-min-32-chars-secret"
    jwt_expire_minutes: int = 60 * 24 * 7  # 7 days
    supabase_jwt_secret: str = ""  # Optional: accept Supabase Auth HS256 JWTs when deployed with Supabase
    cors_origins: str = "http://127.0.0.1:5173,http://localhost:5173,http://127.0.0.1:8780,http://localhost:8780"
    storage_backend: str = "local"  # local | r2
    local_storage_dir: str = str(DEFAULT_VAULT_PATH)
    r2_endpoint_url: str = ""
    r2_bucket_name: str = ""
    r2_access_key_id: str = ""
    r2_secret_access_key: str = ""
    courtlistener_api_token: str = ""
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    free_binders_per_month: int = 9999  # $0 Free Beta (unlimited compiles)
    max_upload_bytes: int = 25 * 1024 * 1024  # 25 MB per file in v1

    @property
    def auth_enforced(self) -> bool:
        if self.require_auth is not None:
            return bool(self.require_auth)
        return self.courtforge_env.lower() == "production"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def validate_security(self) -> None:
        if self.courtforge_env.lower() == "production":
            if "dev-only" in self.jwt_secret_key or len(self.jwt_secret_key) < 32:
                raise RuntimeError("JWT_SECRET_KEY must be set to a 32+ char secret in production.")
            if self.require_auth is False:
                raise RuntimeError("REQUIRE_AUTH cannot be disabled in production.")


settings = Settings()
