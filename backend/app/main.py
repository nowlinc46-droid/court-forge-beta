"""FastAPI entrypoint for CourtForge Online (Pro Se Edition v1)."""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.config import settings
from app.db.database import SessionLocal, init_db
from app.services.rule_packs import ensure_all_state_rule_packs
from app.services.seed_service import ensure_sample_case


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.validate_security()
    init_db()
    ensure_all_state_rule_packs()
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
    @app.get("/", include_in_schema=False)
    @app.get("/index.html", include_in_schema=False)
    def serve_index_no_cache():
        return FileResponse(
            FRONTEND_DIST / "index.html",
            headers={"Cache-Control": "no-store, no-cache, must-revalidate"},
        )

    app.mount("/", StaticFiles(directory=str(FRONTEND_DIST), html=True), name="frontend")
