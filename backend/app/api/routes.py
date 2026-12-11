"""Top-level REST API router aggregator for CourtForge Online (Pro Se Edition v1)."""
from __future__ import annotations

from fastapi import APIRouter

from app.api.routers import auth, cases, courtroom, discovery, evidence, exports, library_templates, matrix_engine

router = APIRouter(prefix="/api", tags=["courtforge"])
router.include_router(auth.router)
router.include_router(cases.router)
router.include_router(evidence.router)
router.include_router(discovery.router)
router.include_router(courtroom.router)
router.include_router(exports.router)
router.include_router(matrix_engine.router)
router.include_router(library_templates.router)
