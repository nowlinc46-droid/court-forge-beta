"""Separate v2 database (never the legacy courtforge.db)."""
from __future__ import annotations

import os
from pathlib import Path

from sqlalchemy import create_engine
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
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def init_db() -> None:
    from cf2 import models  # noqa: F401  (register tables)

    Base.metadata.create_all(engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
