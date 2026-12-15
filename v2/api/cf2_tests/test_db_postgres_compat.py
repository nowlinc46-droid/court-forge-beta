"""Tests for dual-dialect SQLite + PostgreSQL database configuration."""
from __future__ import annotations

from cf2.db import init_db, normalize_database_url


def test_normalize_database_url_postgres_and_sqlite():
    assert normalize_database_url("postgres://user:pass@ep-cool.us-east-2.aws.neon.tech/neondb?sslmode=require") == (
        "postgresql+psycopg://user:pass@ep-cool.us-east-2.aws.neon.tech/neondb?sslmode=require"
    )
    assert normalize_database_url("postgresql://user:pass@db.supabase.co:5432/postgres") == (
        "postgresql+psycopg://user:pass@db.supabase.co:5432/postgres"
    )
    assert normalize_database_url("postgresql+psycopg://user:pass@localhost/cf2") == (
        "postgresql+psycopg://user:pass@localhost/cf2"
    )
    assert normalize_database_url("sqlite:////data/cf2.db") == "sqlite:////data/cf2.db"


def test_init_db_idempotent_with_inspect():
    init_db()
    init_db()
