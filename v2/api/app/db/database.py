"""Database engine and session management (SQLite local dev / Supabase Postgres prod)."""
from __future__ import annotations

from collections.abc import Generator
from pathlib import Path
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    pass


def normalize_database_url(database_url: str) -> str:
    """Normalize standard Postgres URIs (Supabase, Neon, Render, Railway) to SQLAlchemy psycopg3 dialect."""
    url = (database_url or "").strip()
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


def build_engine(database_url: str | None = None):
    url = normalize_database_url(database_url or settings.database_url)
    connect_args: dict = {}
    if url.startswith("sqlite"):
        connect_args = {"check_same_thread": False}
        # Ensure parent directory exists for file-backed SQLite
        if url.startswith("sqlite:///") and not url.endswith(":memory:"):
            db_path = Path(url.replace("sqlite:///", "", 1))
            db_path.parent.mkdir(parents=True, exist_ok=True)
    return create_engine(url, connect_args=connect_args, pool_pre_ping=True, future=True)


engine = build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def init_db() -> None:
    from app.db import models  # noqa: F401
    Base.metadata.create_all(bind=engine)
    # Non-destructive additive column guard so existing local discovery DBs never lose uploads
    insp = inspect(engine)
    tables = set(insp.get_table_names())
    if "cases" in tables:
        cols = {c["name"] for c in insp.get_columns("cases")}
        add_case_cols = [
            ("owner_user_id", "VARCHAR(64) DEFAULT 'local-dev'"),
            ("proceeding_type", "VARCHAR(40) DEFAULT 'civil_defense'"),
            ("pre_suit", "BOOLEAN DEFAULT FALSE"),
            ("posture", "VARCHAR(24) DEFAULT 'pre_suit'"),
            ("county_name", "VARCHAR(120) DEFAULT ''"),
            ("court_tier", "VARCHAR(32) DEFAULT ''"),
            ("pipeline_stage", "VARCHAR(24) DEFAULT 'seat'"),
            ("filer_address", "VARCHAR(240) DEFAULT ''"),
            ("filer_phone", "VARCHAR(64) DEFAULT ''"),
            ("filer_email", "VARCHAR(160) DEFAULT ''"),
            ("relief_band", "VARCHAR(120) DEFAULT ''"),
            ("judgment_date", "DATETIME"),
            ("intake_completed", "BOOLEAN DEFAULT FALSE"),
            ("byob_enabled", "BOOLEAN DEFAULT FALSE"),
            ("byob_bot_choice", "VARCHAR(40) DEFAULT ''"),
            ("byob_release_accepted", "BOOLEAN DEFAULT FALSE"),
            ("byob_release_accepted_at", "DATETIME"),
            ("byob_release_version", "VARCHAR(40) DEFAULT ''"),
        ]
        with engine.begin() as conn:
            for col_name, col_def in add_case_cols:
                if col_name not in cols:
                    conn.execute(text(f"ALTER TABLE cases ADD COLUMN {col_name} {col_def}"))
    if "conflicts" in tables:
        ccols = {c["name"] for c in insp.get_columns("conflicts")}
        with engine.begin() as conn:
            if "status" not in ccols:
                conn.execute(text("ALTER TABLE conflicts ADD COLUMN status VARCHAR(24) DEFAULT 'accepted'"))
            if "reason_text" not in ccols:
                conn.execute(text("ALTER TABLE conflicts ADD COLUMN reason_text TEXT DEFAULT ''"))
    if "evidence_items" in tables:
        ecols = {c["name"] for c in insp.get_columns("evidence_items")}
        add_ev_cols = [
            ("doc_status", "VARCHAR(32) DEFAULT 'unclassified'"),
            ("linked_transcript_bates", "VARCHAR(64) DEFAULT ''"),
            ("media_timestamps_json", "TEXT DEFAULT '[]'"),
            ("trial_exhibit_label", "VARCHAR(24) DEFAULT ''"),
            ("page_count", "INTEGER DEFAULT 1"),
            ("source_origin", "VARCHAR(24) DEFAULT 'my_proof'"),
            ("foundation_basis", "VARCHAR(160) DEFAULT ''"),
            ("admission_status", "VARCHAR(24) DEFAULT 'pending'"),
            ("pii_flag_count", "INTEGER DEFAULT 0"),
        ]
        with engine.begin() as conn:
            for col_name, col_def in add_ev_cols:
                if col_name not in ecols:
                    conn.execute(text(f"ALTER TABLE evidence_items ADD COLUMN {col_name} {col_def}"))
    # Native SQLite FTS5 Virtual Table for exact whole-case full-text & word-group cross-referencing
    if str(engine.url).startswith("sqlite"):
        with engine.begin() as conn:
            conn.execute(
                text(
                    "CREATE VIRTUAL TABLE IF NOT EXISTS exhibit_text_fts USING fts5("
                    "case_id UNINDEXED, evidence_id UNINDEXED, bates_number UNINDEXED, "
                    "source_origin UNINDEXED, page_number UNINDEXED, content, "
                    "tokenize='porter unicode61')"
                )
            )
    if "discovery_items" in tables:
        dcols = {c["name"] for c in insp.get_columns("discovery_items")}
        with engine.begin() as conn:
            if "served_date_iso" not in dcols:
                conn.execute(text("ALTER TABLE discovery_items ADD COLUMN served_date_iso VARCHAR(32) DEFAULT ''"))
            if "response_due_iso" not in dcols:
                conn.execute(text("ALTER TABLE discovery_items ADD COLUMN response_due_iso VARCHAR(32) DEFAULT ''"))
    if "deadlines" in tables:
        dlcols = {c["name"] for c in insp.get_columns("deadlines")}
        with engine.begin() as conn:
            if "source_bates" not in dlcols:
                conn.execute(text("ALTER TABLE deadlines ADD COLUMN source_bates VARCHAR(64) DEFAULT ''"))


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
