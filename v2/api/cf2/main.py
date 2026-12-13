"""CourtForge v2 FastAPI entrypoint (port 8790)."""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from cf2 import machine, registry
from cf2.db import get_db, init_db
from cf2.models import Case, EduProgress, Party
from cf2.routes_m1 import router as m1_router
from cf2.routes_m2 import router as m2_router
from cf2.routes_m3 import router as m3_router
from cf2.assistant import router as assistant_router, transcribe_router
from cf2.routes_m4 import router as m4_router
from cf2.routes_m5 import router as m5_router
from cf2.routes_m6 import router as m6_router
from cf2.routes_pins import router as pins_router
from cf2.routes_services import router as services_router
from cf2.routes_truth import router as truth_router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="CourtForge v2 API", version="2.0.0-m6", lifespan=lifespan)
app.include_router(m1_router)
app.include_router(m2_router)
app.include_router(m3_router)
app.include_router(m4_router)
app.include_router(m5_router)
app.include_router(m6_router)
app.include_router(assistant_router)
app.include_router(transcribe_router)
app.include_router(pins_router)
app.include_router(services_router)
app.include_router(truth_router)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5190", "http://localhost:5190"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------- schemas
class S01In(BaseModel):
    role: str | None = None
    court_tier: str | None = None
    posture: str | None = None
    county: str | None = None
    unlock_prep: bool = False


class AdvanceIn(BaseModel):
    event: str | None = None


def _case(db: Session, case_id: str) -> Case:
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(404, "Case not found")
    return case


def _case_out(db: Session, case: Case) -> dict:
    heard = db.scalars(select(EduProgress.station_id).where(EduProgress.case_id == case.id)).all()
    parties = db.scalars(select(Party).where(Party.case_id == case.id, Party.confirmed.is_(True))).all()
    p_names = [p.name for p in parties if p.side == "plaintiff" and p.name]
    d_names = [p.name for p in parties if p.side == "defendant" and p.name]
    caption = f"{' & '.join(p_names)} v. {' & '.join(d_names)}" if p_names and d_names else ""
    return {
        "id": case.id,
        "caption": caption,
        "role": case.role,
        "court_tier": case.court_tier,
        "county": case.county,
        "posture": case.posture,
        "cause_number": case.cause_number,
        "current_station": case.current_station,
        "unlocked": case.unlocked or [],
        "review_stations": case.review_stations or [],
        "edu_heard": sorted(heard),
    }


# ---------- routes
@app.get("/api/v2/health")
def health():
    return {"ok": True, "version": app.version, "stations": len(registry.station_ids())}


@app.get("/api/v2/map")
def get_map():
    return registry.load_map()


@app.post("/api/v2/cases", status_code=201)
def create_case(db: Session = Depends(get_db)):
    case = Case()
    db.add(case)
    db.commit()
    return _case_out(db, case)


@app.get("/api/v2/cases/{case_id}")
def read_case(case_id: str, db: Session = Depends(get_db)):
    return _case_out(db, _case(db, case_id))


@app.post("/api/v2/cases/{case_id}/edu/{station_id}")
def mark_edu_heard(case_id: str, station_id: str, db: Session = Depends(get_db)):
    """Education is open everywhere, even on locked stations."""
    case = _case(db, case_id)
    if not registry.get_station(station_id):
        raise HTTPException(404, "Unknown station")
    if not machine.heard(db, case.id, station_id):
        db.add(EduProgress(case_id=case.id, station_id=station_id))
        db.commit()
    return _case_out(db, case)


@app.put("/api/v2/cases/{case_id}/stations/S01")
def save_s01(case_id: str, body: S01In, db: Session = Depends(get_db)):
    case = _case(db, case_id)
    tier_only = body.role is None and body.posture is None and body.court_tier is not None
    if case.current_station != "S01" and not tier_only:
        raise HTTPException(409, "Role and posture are locked once you leave the Rotunda.")
    if body.role is not None:
        if body.role not in machine.VALID_ROLES:
            raise HTTPException(422, "Invalid role")
        case.role = body.role
    if body.court_tier is not None:
        if body.court_tier not in machine.VALID_TIERS:
            raise HTTPException(422, "Invalid court tier")
        case.court_tier = body.court_tier
    if body.posture is not None:
        if not registry.posture(body.posture):
            raise HTTPException(422, "Invalid posture")
        case.posture = body.posture
    if body.county is not None:
        case.county = body.county.strip()[:64]
    if body.unlock_prep:
        unlocked = list(case.unlocked or ["S01"])
        for sid in ("S01", "S02", "S03", "S04", "S05", "S06", "S07", "S08"):
            if sid not in unlocked:
                unlocked.append(sid)
        case.unlocked = unlocked
    db.commit()
    return _case_out(db, case)


@app.get("/api/v2/cases/{case_id}/gate/{station_id}")
def read_gate(case_id: str, station_id: str, db: Session = Depends(get_db)):
    case = _case(db, case_id)
    if not registry.get_station(station_id):
        raise HTTPException(404, "Unknown station")
    missing = machine.evaluate_gate(db, case, station_id)
    db.commit()
    return {"station_id": station_id, "passed": not missing, "missing": missing}


@app.post("/api/v2/cases/{case_id}/advance")
def advance_case(case_id: str, body: AdvanceIn, db: Session = Depends(get_db)):
    case = _case(db, case_id)
    try:
        machine.advance(db, case, body.event)
    except machine.TransitionError as e:
        db.commit()  # persist gate status
        raise HTTPException(422, {"code": e.code, "detail": e.detail, "missing": e.missing})
    db.commit()
    return _case_out(db, case)


# ---------- serve built web app (single origin) if present
WEB_DIST = Path(__file__).resolve().parents[2] / "web" / "dist"
if WEB_DIST.exists():
    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(WEB_DIST / "index.html", headers={"Cache-Control": "no-store"})

    app.mount("/", StaticFiles(directory=str(WEB_DIST), html=True), name="web")
