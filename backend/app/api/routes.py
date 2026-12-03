"""Top-level REST API router aggregator for CourtForge Online (Pro Se Edition v1)."""
from __future__ import annotations

from fastapi import APIRouter

from app.api.routers import auth, cases, courtroom, discovery, evidence, exports

router = APIRouter(prefix="/api", tags=["courtforge"])
router.include_router(auth.router)
router.include_router(cases.router)
router.include_router(evidence.router)
router.include_router(discovery.router)
router.include_router(courtroom.router)
router.include_router(exports.router)
