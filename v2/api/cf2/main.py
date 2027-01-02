"""CourtForge v2 FastAPI entrypoint (port 8790)."""
from __future__ import annotations

import os
import re
import shutil
import time
from collections import defaultdict
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from cf2 import machine, registry
from cf2.db import API_ROOT, SessionLocal, get_db, init_db
from cf2.models import (
    Case,
    CaseClaim,
    CaseConflict,
    CaseStatement,
    ClaimDefense,
    Clock,
    DeadlineOverride,
    DiscoveryItem,
    EduProgress,
    Exhibit,
    Fact,
    Filing,
    MoneyItem,
    Party,
    ServiceEvent,
    ServiceOrder,
    StationGate,
)
from cf2.routes_auth import auth_required, get_current_user, is_dev_user, is_guest_user, router as auth_router
from cf2.cartridges import enabled_jurisdiction_codes, enabled_track_codes, get_cartridge, list_enabled_cartridges
from cf2.demo_seed import DEMO_CASE_IDS, ensure_demo_case_by_id, ensure_demo_case_for_track
from cf2.routes_billing import router as billing_router
from cf2.routes_legal import router as legal_router
from cf2.routes_m1 import router as m1_router
from cf2.routes_m2 import router as m2_router
from cf2.routes_m3 import router as m3_router
from cf2.assistant import router as assistant_router, transcribe_router
from cf2.routes_m4 import router as m4_router
from cf2.routes_m5 import router as m5_router
from cf2.routes_m6 import router as m6_router
from cf2.routes_pins import router as pins_router
from cf2.routes_seo import local_seo_urls, router as seo_router
from cf2.routes_services import beta_router, router as services_router
from cf2.routes_truth import router as truth_router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="CourtForge v2 API", version="5.0.0-beta", lifespan=lifespan)
app.include_router(auth_router)
app.include_router(legal_router)
app.include_router(billing_router)
app.include_router(beta_router)
app.include_router(m1_router)
app.include_router(m2_router)
app.include_router(m3_router)
app.include_router(m4_router)
app.include_router(m5_router)
app.include_router(m6_router)
app.include_router(assistant_router)
app.include_router(transcribe_router)
app.include_router(pins_router)
app.include_router(seo_router)
app.include_router(services_router)
app.include_router(truth_router)

_RATE_BUCKETS: dict[str, list[float]] = defaultdict(list)
_HEAVY_SUFFIXES = (
    "/story",
    "/assistant",
    "/guide/ask",
    "/municipal/scan-ticket",
    "/exhibits",
    "/cross-compare",
    "/polish-facts",
    "/preflight/inspect",
    "/auth/request-link",
    "/auth/verify",
    "/auth/register",
    "/auth/login",
    "/auth/google",
)


_CASE_PATH_RE = re.compile(r"^/api/v2/cases/([^/]+)(?:/|$)")


_GUEST_DOWNLOAD_SUFFIXES = (
    "/binder.pdf",
    "/departure-packet.zip",
    "/packet.zip",
    "/kit.zip",
    "/ics",
    "/download",
    "/brief.zip",
)


@app.middleware("http")
async def _case_ownership_guard(request: Request, call_next):
    guest_blocked = False
    if auth_required():
        m = _CASE_PATH_RE.match(request.url.path)
        if m:
            cid = m.group(1)
            if cid not in DEMO_CASE_IDS:
                with SessionLocal() as db:
                    user = get_current_user(request, db)
                    if not user:
                        return JSONResponse({"detail": "Sign in to access this case."}, status_code=401)
                    case = db.get(Case, cid)
                    if case and (not case.user_id or case.user_id != user.id) and not is_dev_user(user):
                        return JSONResponse({"detail": "You do not have access to this case."}, status_code=403)
                    if is_guest_user(user):
                        low_path = request.url.path.lower()
                        if low_path.endswith(_GUEST_DOWNLOAD_SUFFIXES):
                            return JSONResponse(
                                {
                                    "detail": "Create a free account or sign in to download your filing packet.",
                                    "auth_required_for_download": True,
                                },
                                status_code=401,
                            )
                        guest_blocked = True
    resp = await call_next(request)
    if guest_blocked and (resp.headers.get("content-disposition") or "").lower().startswith("attachment"):
        return JSONResponse(
            {
                "detail": "Create a free account or sign in to download your filing packet.",
                "auth_required_for_download": True,
            },
            status_code=401,
        )
    return resp


@app.middleware("http")
async def _demo_readonly_guard(request: Request, call_next):
    m = _CASE_PATH_RE.match(request.url.path)
    if (
        request.method in ("POST", "PUT", "PATCH", "DELETE")
        and m is not None
        and m.group(1) in DEMO_CASE_IDS
        and not request.url.path.endswith("/assistant")
    ):
        return JSONResponse(
            {"detail": "Live Demo Mode is read-only. Sign in with your Beta Invite Code to save your own real Texas case."},
            status_code=403,
        )
    return await call_next(request)


@app.middleware("http")
async def _beta_rate_limit(request: Request, call_next):
    limit = int((os.getenv("CF2_RATE_LIMIT_PER_MIN") or "15").strip() or "15")
    if limit > 0 and request.method == "POST" and any(request.url.path.endswith(s) for s in _HEAVY_SUFFIXES):
        xff = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
        ip = xff or (request.client.host if request.client else "unknown")
        now = time.time()
        bucket = [t for t in _RATE_BUCKETS[ip] if now - t < 60.0]
        if len(bucket) >= limit:
            return JSONResponse({"detail": "Rate limit reached — please wait a moment and try again."}, status_code=429)
        bucket.append(now)
        _RATE_BUCKETS[ip] = bucket
    return await call_next(request)


@app.middleware("http")
async def _security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), geolocation=(), microphone=(self)")
    if request.headers.get("x-forwarded-proto") == "https" or request.url.scheme == "https":
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response


_ALLOWED_ORIGINS = [
    "http://127.0.0.1:5190",
    "http://localhost:5190",
    "https://courtforge.iconintelligenceent.com",
    "https://courtforge-tx-beta.onrender.com",
]
_pub_origin = (os.getenv("CF2_PUBLIC_ORIGIN") or "").strip().rstrip("/")
if _pub_origin and _pub_origin not in _ALLOWED_ORIGINS:
    _ALLOWED_ORIGINS.append(_pub_origin)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-Requested-With"],
)


# ---------- schemas
class S01In(BaseModel):
    jurisdiction: str | None = None
    track: str | None = None
    family_subtrack: str | None = None
    family_meta: dict | None = None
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
    from cf2.cartridges.base import blueprint_id_for

    heard = db.scalars(select(EduProgress.station_id).where(EduProgress.case_id == case.id)).all()
    parties = db.scalars(select(Party).where(Party.case_id == case.id, Party.confirmed.is_(True))).all()
    p_names = [p.name for p in parties if p.side == "plaintiff" and p.name]
    d_names = [p.name for p in parties if p.side == "defendant" and p.name]
    track = (case.track or "civil").lower()
    if track == "family" and (p_names or d_names):
        sub = (case.family_subtrack or "divorce").lower()
        if sub == "sapcr":
            minors = (case.family_meta or {}).get("minor_initials") or []
            caption = f"In the Interest of {', '.join(minors) if minors else 'Minor Child(ren)'}"
        else:
            caption = f"In the Matter of the Marriage of {' & '.join(p_names) or 'Petitioner'} and {' & '.join(d_names) or 'Respondent'}"
    else:
        caption = f"{' & '.join(p_names)} v. {' & '.join(d_names)}" if p_names and d_names else ""
    return {
        "id": case.id,
        "blueprint_id": blueprint_id_for(case.jurisdiction, case.track, case.role),
        "jurisdiction": (
            (case.jurisdiction or "TX").upper()
            if (case.jurisdiction or "TX").upper() in enabled_jurisdiction_codes()
            else (enabled_jurisdiction_codes()[0] if enabled_jurisdiction_codes() else "TX")
        ),
        "track": track,
        "family_subtrack": case.family_subtrack or "",
        "family_meta": case.family_meta or {},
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


@app.get("/api/v2/jurisdictions")
def get_jurisdictions():
    return {"enabled": list_enabled_cartridges(), "tracks": enabled_track_codes()}


def _init_track_case(user_id: str, track: str) -> Case:
    trk = (track or "civil").strip().lower()
    if trk == "family":
        return Case(user_id=user_id, track="family", family_subtrack="divorce", court_tier="district")
    if trk == "municipal":
        return Case(user_id=user_id, track="municipal", role="defendant")
    if trk == "criminal":
        return Case(
            user_id=user_id,
            track="criminal",
            role="defendant",
            court_tier="district",
            m6_state={"criminal": {"subtrack": "expunction"}},
        )
    if trk == "eviction":
        return Case(
            user_id=user_id,
            track="eviction",
            court_tier="jp",
            m6_state={"eviction": {"subtrack": "landlord_eviction"}},
        )
    return Case(user_id=user_id, track="civil")


@app.post("/api/v2/cases", status_code=201)
def create_case(request: Request, track: str = "civil", db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if auth_required() and not user:
        raise HTTPException(401, "Sign in with your Magic Link to create a case.")
    trk = (track or "civil").strip().lower()
    if trk not in enabled_track_codes():
        raise HTTPException(422, f"Court track '{trk}' is not enabled on this server.")
    if user and not is_dev_user(user):
        max_cases = int((os.getenv("CF2_MAX_CASES_PER_USER") or "1").strip() or "1")
        existing = list(
            db.scalars(select(Case).where(Case.user_id == user.id, Case.track == trk)).all()
        )
        if max_cases > 0 and len(existing) >= max_cases:
            raise HTTPException(
                402,
                {
                    "detail": "Beta accounts include 1 full case per track with unlimited edits, scans, and Binder recompiles.",
                    "active_case_id": existing[0].id,
                },
            )
    case = _init_track_case(user.id if user else "", trk)
    db.add(case)
    db.commit()
    return _case_out(db, case)


@app.post("/api/v2/cases/open-track")
def open_or_create_track_case(
    request: Request,
    track: str = "civil",
    existing_case_id: str | None = None,
    db: Session = Depends(get_db),
):
    """Return an isolated Case strictly scoped to `track` (eliminates cross-track party/exhibit/clock bleed)."""
    user = get_current_user(request, db)
    if auth_required() and not user:
        raise HTTPException(401, "Sign in with your Magic Link to open a track.")
    trk = (track or "civil").strip().lower()
    if trk not in enabled_track_codes():
        raise HTTPException(422, f"Court track '{trk}' is not enabled on this server.")

    # 1. If authenticated, reuse the user's existing case for this exact track
    if user:
        owned = db.scalar(
            select(Case).where(Case.user_id == user.id, Case.track == trk).order_by(Case.created_at.desc())
        )
        if owned:
            return _case_out(db, owned)
    # 2. If unauthenticated local mode, reuse the caller's saved per-track case ID if it matches `trk`
    elif existing_case_id and existing_case_id not in DEMO_CASE_IDS:
        cand = db.get(Case, existing_case_id)
        if cand and (cand.track or "civil").lower() == trk:
            return _case_out(db, cand)

    case = _init_track_case(user.id if user else "", trk)
    db.add(case)
    db.commit()
    return _case_out(db, case)


@app.get("/api/v2/demo/case")
def get_demo_case(track: str = "civil", db: Session = Depends(get_db)):
    """Return the shared read-only demo case for civil, family, or municipal (zero per-visitor DB writes, zero AI cost)."""
    case = ensure_demo_case_for_track(db, track)
    return _case_out(db, case)


@app.get("/api/v2/cases/{case_id}")
def read_case(case_id: str, request: Request, db: Session = Depends(get_db)):
    if case_id in DEMO_CASE_IDS:
        return _case_out(db, ensure_demo_case_by_id(db, case_id))
    case = _case(db, case_id)
    if auth_required():
        user = get_current_user(request, db)
        if not user or ((not case.user_id or case.user_id != user.id) and not is_dev_user(user)):
            raise HTTPException(403, "Sign in to access this case.")
    return _case_out(db, case)


@app.delete("/api/v2/cases/{case_id}")
def delete_case_and_vault(case_id: str, db: Session = Depends(get_db)):
    """1-tap full data deletion: wipes R2 + local Vault files first, then deletes Case + child DB tables."""
    from cf2.routes_auth import purge_case_data

    case = _case(db, case_id)
    purge_case_data(db, case)
    db.commit()
    return {"deleted": True, "case_id": case_id}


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
    tier_or_jur_only = (
        body.role is None
        and body.posture is None
        and (
            body.court_tier is not None
            or body.jurisdiction is not None
            or body.track is not None
            or body.family_subtrack is not None
            or body.family_meta is not None
        )
    )
    if case.current_station not in ("S01", "S02") and not tier_or_jur_only:
        raise HTTPException(409, "Role and posture are locked once you leave Intake.")
    if body.track is not None:
        trk = body.track.strip().lower()
        if trk not in enabled_track_codes():
            raise HTTPException(422, f"Court track '{trk}' is not enabled on this server.")
        prev_track = (case.track or "civil").lower()
        case.track = trk
        if prev_track == "municipal" and trk == "civil":
            mun_cit = str(((case.m6_state or {}).get("municipal_meta") or {}).get("citation_number") or "").strip()
            if mun_cit and (case.cause_number or "").strip() == mun_cit:
                case.cause_number = ""
        if trk == "family":
            if not case.family_subtrack:
                case.family_subtrack = "divorce"
            if not body.court_tier and (not case.court_tier or case.court_tier == "jp"):
                case.court_tier = "district"
        elif trk == "criminal":
            m6 = dict(case.m6_state or {})
            crim = dict(m6.get("criminal") or {})
            if not crim.get("subtrack"):
                crim["subtrack"] = "expunction"
            m6["criminal"] = crim
            case.m6_state = m6
            if not body.court_tier and (not case.court_tier or case.court_tier == "jp"):
                case.court_tier = "district"
    if body.family_subtrack is not None:
        sub = body.family_subtrack.strip().lower()
        if sub not in ("", "divorce", "sapcr", "tro_po"):
            raise HTTPException(422, "Invalid family subtrack")
        case.family_subtrack = sub
    if body.family_meta is not None:
        merged_meta = dict(case.family_meta or {})
        merged_meta.update(body.family_meta)
        case.family_meta = merged_meta
    if body.jurisdiction is not None:
        jur = body.jurisdiction.strip().upper()
        if jur not in enabled_jurisdiction_codes():
            raise HTTPException(422, f"Jurisdiction '{jur}' is not enabled on this server.")
        case.jurisdiction = jur
        m6 = dict(case.m6_state or {})
        if "pending_jurisdiction" in m6:
            m6.pop("pending_jurisdiction", None)
            case.m6_state = m6
    cartridge = get_cartridge(case.jurisdiction)
    if body.role is not None:
        if body.role not in machine.VALID_ROLES:
            raise HTTPException(422, "Invalid role")
        case.role = body.role
    if body.court_tier is not None:
        valid_tiers = set(machine.VALID_TIERS) | set(cartridge.court_tiers.keys())
        if body.court_tier not in valid_tiers:
            raise HTTPException(422, "Invalid court tier")
        from cf2 import departure_packet as _dep
        violation = _dep.tier_violation_for_case(db, case, target_tier=body.court_tier)
        if violation:
            raise HTTPException(422, violation)
        case.court_tier = body.court_tier
    if body.posture is not None:
        if body.posture != "discovery" and not registry.posture(body.posture):
            raise HTTPException(422, "Invalid posture")
        case.posture = body.posture
        if body.posture == "discovery":
            unlocked = list(case.unlocked or ["S01"])
            for sid in ("S01", "S02", "S03", "S04", "S05", "S06", "S07", "S08", "S09", "S10", "S11", "S12", "S13", "S14", "S15"):
                if sid not in unlocked:
                    unlocked.append(sid)
            case.unlocked = unlocked
            case.review_stations = ["S06", "S07", "S08", "S09", "S10"]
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


@app.get("/api/v2/cases/{case_id}/criminal/summary")
def get_criminal_summary(case_id: str, db: Session = Depends(get_db)):
    from cf2.cartridges import tx_criminal
    case = _case(db, case_id)
    crim_meta = dict((case.m6_state or {}).get("criminal") or {})
    return tx_criminal.build_criminal_summary(crim_meta, subtrack=str(crim_meta.get("subtrack") or "expunction"))


class CriminalMetaIn(BaseModel):
    subtrack: str | None = None
    offense_level: str | None = None
    disposition: str | None = None
    nondisclosure_category: str | None = None
    arrest_date: str | None = None
    discharge_date: str | None = None
    alr_notice_date: str | None = None
    is_dwi: bool | None = None
    disqualifiers: list[str] | None = None


@app.put("/api/v2/cases/{case_id}/criminal/meta")
def update_criminal_meta(case_id: str, body: CriminalMetaIn, db: Session = Depends(get_db)):
    from cf2.cartridges import tx_criminal
    case = _case(db, case_id)
    m6 = dict(case.m6_state or {})
    crim = dict(m6.get("criminal") or {})
    updates = body.model_dump(exclude_none=True)
    if "subtrack" in updates:
        sub = str(updates["subtrack"]).strip().lower()
        if sub not in tx_criminal.CRIMINAL_SUBTRACKS:
            raise HTTPException(422, f"Invalid criminal subtrack '{sub}'")
        updates["subtrack"] = sub
        updates["subtrack_selected"] = True
    crim.update(updates)
    m6["criminal"] = crim
    case.m6_state = m6
    if crim.get("subtrack") == "expunction" and case.court_tier in ("", "jp", "county"):
        case.court_tier = "district"
    db.commit()
    db.refresh(case)
    return tx_criminal.build_criminal_summary(crim, subtrack=str(crim.get("subtrack") or "expunction"))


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


@app.get("/api/v2/cases/{case_id}/spine")
def read_case_spine(case_id: str, request: Request, db: Session = Depends(get_db)):
    from cf2.spine.adapter import build_snapshot

    case = _case(db, case_id)
    if auth_required():
        user = get_current_user(request, db)
        if not user or ((not case.user_id or case.user_id != user.id) and not is_dev_user(user)):
            raise HTTPException(403, "Sign in to access this case.")
    return build_snapshot(db, case).as_dict()


# ---------- SEO endpoints (/robots.txt & /sitemap.xml) + public landing page + built web app
@app.get("/robots.txt", include_in_schema=False)
def serve_robots():
    origin = (os.getenv("CF2_PUBLIC_ORIGIN") or "https://courtforge.iconintelligenceent.com").rstrip("/")
    body = (
        "User-agent: *\n"
        "Allow: /\n"
        "Allow: /welcome\n"
        "Allow: /terms\n"
        "Allow: /tx/\n"
        "Allow: /privacy\n"
        "Allow: /disclaimer\n"
        "Disallow: /api/\n"
        f"Sitemap: {origin}/sitemap.xml\n"
    )
    return Response(content=body, media_type="text/plain; charset=utf-8")


@app.get("/sitemap.xml", include_in_schema=False)
def serve_sitemap():
    origin = (os.getenv("CF2_PUBLIC_ORIGIN") or "https://courtforge.iconintelligenceent.com").rstrip("/")
    urls = [
        (f"{origin}/", "1.0"),
        (f"{origin}/welcome", "0.9"),
        (f"{origin}/tx/traffic-ticket", "0.95"),
        (f"{origin}/tx/eviction", "0.95"),
        (f"{origin}/tx/civil-lawsuit", "0.95"),
        (f"{origin}/tx/family-divorce", "0.95"),
        *local_seo_urls(origin),
        (f"{origin}/terms", "0.3"),
        (f"{origin}/privacy", "0.3"),
        (f"{origin}/disclaimer", "0.3"),
    ]
    items = "".join(
        f"  <url><loc>{u}</loc><priority>{prio}</priority></url>\n"
        for u, prio in urls
    )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{items}"
        "</urlset>\n"
    )
    return Response(content=xml, media_type="application/xml; charset=utf-8")


LANDING_HTML = Path(__file__).resolve().parents[3] / "landing" / "index.html"
if LANDING_HTML.exists():
    @app.get("/welcome", include_in_schema=False)
    @app.get("/landing", include_in_schema=False)
    def serve_landing():
        return FileResponse(LANDING_HTML, headers={"Cache-Control": "no-store"})


WEB_DIST = Path(__file__).resolve().parents[2] / "web" / "dist"
if LANDING_HTML.exists() or WEB_DIST.exists():
    @app.get("/", include_in_schema=False)
    def index(request: Request):
        # Every new unauthenticated visitor hits the public Landing Page first on "/".
        # App entry triggers on ?track=, ?app=, ?case=, ?magic_token=, ?mode=demo, or an active cf2_session cookie.
        wants_landing = (request.query_params.get("landing") or "").strip().lower() in ("1", "true", "yes")
        wants_app = bool(
            request.query_params.get("app")
            or request.query_params.get("track")
            or request.query_params.get("case")
            or request.query_params.get("demo")
            or (request.query_params.get("mode") or "").strip().lower() == "demo"
            or request.query_params.get("magic_token")
        )
        has_session = bool((request.cookies.get("cf2_session") or "").strip())
        if LANDING_HTML.exists() and (wants_landing or not WEB_DIST.exists() or (not wants_app and not has_session)):
            return FileResponse(LANDING_HTML, headers={"Cache-Control": "no-store"})
        return FileResponse(WEB_DIST / "index.html", headers={"Cache-Control": "no-store"})

if WEB_DIST.exists():
    app.mount("/", StaticFiles(directory=str(WEB_DIST), html=True), name="web")
