"""Separate v2 database (never the legacy courtforge.db).

Enables SQLite WAL mode + busy_timeout for safe concurrent video uploads and polling,
and performs safe additive column upgrades for existing local SQLite databases.
"""
from __future__ import annotations

import os
from pathlib import Path

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

API_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = API_ROOT / "data" / "courtforge_v2.db"


def _db_url() -> str:
    url = os.environ.get("CF2_DATABASE_URL", "").strip()
    if url:
        return url
    DEFAULT_DB.parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{DEFAULT_DB.as_posix()}"


class Base(DeclarativeBase):
    pass


engine = create_engine(_db_url(), connect_args={"check_same_thread": False})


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


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

# Additive column upgrades for existing local SQLite DBs (idempotent, never destructive)
_COLUMN_UPGRADES: list[tuple[str, str, str]] = [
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
        for table, col, ddl in _COLUMN_UPGRADES:
            cols = {row[1] for row in conn.execute(text(f"PRAGMA table_info({table})")).fetchall()}
            if cols and col not in cols:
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
