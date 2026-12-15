"""Separate v2 database (never the legacy courtforge.db).

Supports BOTH:
- Local SQLite (WAL mode + busy_timeout) when CF2_DATABASE_URL is unset or sqlite:///
- Production PostgreSQL (Neon / Supabase / Render Postgres via psycopg v3) with
  pool_pre_ping=True for serverless idle-connection recovery.
Performs safe, dialect-neutral additive column upgrades on startup.
"""
from __future__ import annotations

import os
from pathlib import Path

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

API_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = API_ROOT / "data" / "courtforge_v2.db"


def normalize_database_url(raw_url: str | None) -> str:
    """Normalize Render / Neon / Supabase Postgres URLs to SQLAlchemy psycopg3 dialect."""
    url = (raw_url or "").strip()
    if not url:
        DEFAULT_DB.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{DEFAULT_DB.as_posix()}"
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://") and "+psycopg" not in url.split("://", 1)[0]:
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


def _db_url() -> str:
    return normalize_database_url(os.environ.get("CF2_DATABASE_URL"))


class Base(DeclarativeBase):
    pass


_ACTIVE_URL = _db_url()
_IS_SQLITE = _ACTIVE_URL.startswith("sqlite")

if _IS_SQLITE:
    engine = create_engine(_ACTIVE_URL, connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragmas(dbapi_conn, _conn_record) -> None:
        try:
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA synchronous=NORMAL")
            cur.execute("PRAGMA busy_timeout=5000")
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()
        except Exception:
            pass
else:
    engine = create_engine(_ACTIVE_URL, pool_pre_ping=True, pool_recycle=300)


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

# Additive column upgrades for existing DBs (idempotent, never destructive; works on SQLite & Postgres)
_COLUMN_UPGRADES: list[tuple[str, str, str]] = [
    ("users", "password_hash", "VARCHAR(255) DEFAULT ''"),
    ("users", "google_sub", "VARCHAR(128) DEFAULT ''"),
    ("cases", "user_id", "VARCHAR(32) DEFAULT ''"),
    ("cases", "jurisdiction", "VARCHAR(8) DEFAULT 'TX'"),
    ("cases", "track", "VARCHAR(16) DEFAULT 'civil'"),
    ("cases", "family_subtrack", "VARCHAR(24) DEFAULT ''"),
    ("cases", "family_meta", "JSON DEFAULT '{}'"),
    ("parties", "service_agent", "VARCHAR(200) DEFAULT ''"),
    ("facts", "fact_type", "VARCHAR(16) DEFAULT 'fact'"),
    ("exhibits", "owner", "VARCHAR(16) DEFAULT 'mine'"),
    ("exhibits", "sha256", "VARCHAR(64) DEFAULT ''"),
    ("exhibits", "linked_claim_ids", "JSON DEFAULT '[]'"),
    ("exhibits", "proof_note", "TEXT DEFAULT ''"),
    ("filings", "filed_by", "VARCHAR(16) DEFAULT 'mine'"),
    ("filings", "audit_score", "VARCHAR(24) DEFAULT ''"),
    ("filings", "envelope_id", "VARCHAR(64) DEFAULT ''"),
    ("filings", "envelope_status", "VARCHAR(24) DEFAULT ''"),
    ("filings", "clerk_status", "VARCHAR(24) DEFAULT ''"),
    ("filings", "file_stamp_date", "DATE"),
]


def _apply_additive_upgrades() -> None:
    with engine.begin() as conn:
        insp = inspect(conn)
        existing_tables = set(insp.get_table_names())
        for table, col, ddl in _COLUMN_UPGRADES:
            if table not in existing_tables:
                continue
            cols = {c["name"] for c in insp.get_columns(table)}
            if col not in cols:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}"))


def init_db() -> None:
    from cf2 import models  # noqa: F401  (register tables)

    Base.metadata.create_all(engine)
    _apply_additive_upgrades()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
