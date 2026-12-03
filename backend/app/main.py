"""FastAPI entrypoint for CourtForge Online (Pro Se Edition v1)."""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.config import settings
from app.db.database import SessionLocal, init_db
from app.services.seed_service import ensure_sample_case


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.validate_security()
    init_db()
    with SessionLocal() as db:
        ensure_sample_case(db)
    yield


app = FastAPI(
    title="CourtForge Online API (Pro Se Edition v1)",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)

# Optional single-origin static serving if frontend/dist is built
FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if FRONTEND_DIST.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIST), html=True), name="frontend")
