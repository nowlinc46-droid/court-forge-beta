"""Passwordless Magic-Link & 6-Digit Code Auth + Beta Invite Code Gate.

Zero passwords (no password-reset lockouts):
- User enters email (+ Beta Invite Code on first signup when CF2_BETA_INVITE_CODE is set).
- Server issues a 15-minute single-use Magic Link + 6-digit code (sent via Resend if RESEND_API_KEY is set,
  or returned as dev_code/dev_magic_url locally for 1-click dev testing).
- Signed HttpOnly cookie (cf2_session) binds the user to their 1 Free Beta Case across phone & laptop.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import shutil
from datetime import datetime, timedelta
from pathlib import Path

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from cf2.db import API_ROOT, get_db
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
    MagicToken,
    MoneyItem,
    Party,
    ServiceEvent,
    ServiceOrder,
    SpineEvent,
    StationGate,
    User,
)

router = APIRouter(prefix="/api/v2/auth")
COOKIE_NAME = "cf2_session"


def _session_secret() -> bytes:
    return (os.getenv("CF2_SESSION_SECRET") or "cf2-local-dev-session-secret-change-in-prod").encode("utf-8")


def _sign_user_id(user_id: str) -> str:
    sig = hmac.new(_session_secret(), user_id.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{user_id}.{sig}"


def _verify_cookie(raw: str | None) -> str | None:
    if not raw or "." not in raw:
        return None
    uid, sig = raw.rsplit(".", 1)
    expected = hmac.new(_session_secret(), uid.encode("utf-8"), hashlib.sha256).hexdigest()
    return uid if hmac.compare_digest(sig, expected) else None


def get_current_user(request: Request, db: Session) -> User | None:
    uid = _verify_cookie(request.cookies.get(COOKIE_NAME))
    if not uid:
        return None
    return db.get(User, uid)


def auth_required() -> bool:
    return (os.getenv("CF2_AUTH_REQUIRED") or "off").strip().lower() in ("on", "true", "1", "yes")


def is_guest_user(user: User | None) -> bool:
    return bool(user and (user.email or "").strip().lower().endswith("@guest.courtforge.local"))


def _valid_invite_codes() -> set[str]:
    raw = (os.getenv("CF2_BETA_INVITE_CODE") or "").strip()
    if not raw:
        return set()
    return {c.strip().upper() for c in raw.split(",") if c.strip()}


def _google_client_id() -> str:
    return (os.getenv("GOOGLE_CLIENT_ID") or "").strip()


DEFAULT_DEV_EMAILS = {"nowlinc46@gmail.com", "cliftonnowlin5150@gmail.com"}


def dev_emails() -> set[str]:
    raw = os.getenv("CF2_DEV_EMAILS") or ""
    env_set = {e.strip().lower() for e in raw.split(",") if e.strip()}
    return DEFAULT_DEV_EMAILS | env_set


def is_dev_user(user: User | None) -> bool:
    if not user or not user.email:
        return False
    return user.email.strip().lower() in dev_emails()


def vip_emails() -> set[str]:
    """Comma-separated VIP beta tester emails (empty by default — no special privileges)."""
    raw = os.getenv("CF2_VIP_EMAILS") or ""
    return {e.strip().lower() for e in raw.split(",") if e.strip()}


def is_vip_user(user: User | None) -> bool:
    if not user or not user.email:
        return False
    email_low = user.email.strip().lower()
    return email_low in vip_emails() or email_low in dev_emails()


def _hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32)
    return f"scrypt${salt.hex()}${dk.hex()}"


def _verify_password(password: str, stored: str) -> bool:
    if not stored or not stored.startswith("scrypt$"):
        return False
    parts = stored.split("$")
    if len(parts) != 3:
        return False
    try:
        salt = bytes.fromhex(parts[1])
        expected = bytes.fromhex(parts[2])
    except ValueError:
        return False
    actual = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=len(expected))
    return hmac.compare_digest(actual, expected)


def _adopt_guest_cases(request: Request, target_user: User, db: Session) -> str | None:
    """Transfer any guest-session Case rows to `target_user` upon signup/login."""
    guest_user = get_current_user(request, db)
    if not is_guest_user(guest_user) or not guest_user or guest_user.id == target_user.id:
        return None
    guest_cases = list(
        db.scalars(select(Case).where(Case.user_id == guest_user.id).order_by(Case.created_at.desc())).all()
    )
    adopted_id: str | None = None
    preferred = (request.headers.get("x-cf2-case-id") or "").strip()
    for gc in guest_cases:
        gc.user_id = target_user.id
        if preferred and gc.id == preferred:
            adopted_id = gc.id
        elif not adopted_id:
            adopted_id = gc.id
    db.delete(guest_user)
    db.flush()
    return adopted_id


def _issue_session(user: User, response: Response, db: Session, preferred_case_id: str | None = None) -> dict:
    existing_case = db.get(Case, preferred_case_id) if preferred_case_id else None
    if not existing_case or existing_case.user_id != user.id:
        existing_case = db.scalars(select(Case).where(Case.user_id == user.id).order_by(Case.created_at.desc())).first()
    if not existing_case:
        existing_case = Case(user_id=user.id)
        db.add(existing_case)
        db.flush()
    db.commit()

    is_https = (os.getenv("CF2_PUBLIC_ORIGIN") or "").startswith("https://")
    response.set_cookie(
        key=COOKIE_NAME,
        value=_sign_user_id(user.id),
        httponly=True,
        samesite="lax",
        secure=is_https,
        max_age=60 * 60 * 24 * 30,
    )
    return {
        "authenticated": True,
        "user": {"id": user.id, "email": user.email},
        "active_case_id": existing_case.id,
    }


def _is_production_email_mode() -> bool:
    """Return True when real email delivery is expected (RESEND_API_KEY set or HTTPS public origin)."""
    resend_key = (os.getenv("RESEND_API_KEY") or "").strip()
    origin = (os.getenv("CF2_PUBLIC_ORIGIN") or "").strip().lower()
    return bool(resend_key) or origin.startswith("https://")


def _send_magic_email(email: str, code: str, magic_url: str) -> bool:
    resend_key = (os.getenv("RESEND_API_KEY") or "").strip()
    if not resend_key:
        return False
    sender = (os.getenv("CF2_FROM_EMAIL") or "CourtForge TX <login@courtforgetx.com>").strip()
    try:
        r = httpx.post(
            "https://api.resend.com/emails",
            headers={"Authorization": f"Bearer {resend_key}"},
            json={
                "from": sender,
                "to": [email],
                "subject": f"Your CourtForge TX sign-in code: {code}",
                "html": (
                    f"<p>Click below to sign in to your CourtForge TX case (expires in 15 minutes):</p>"
                    f"<p><a href='{magic_url}' style='padding:10px 16px;background:#1f3350;color:#f2c14e;text-decoration:none;border-radius:6px;font-weight:bold;'>Sign In to CourtForge TX</a></p>"
                    f"<p>Or enter your 6-digit code: <strong>{code}</strong></p>"
                ),
            },
            timeout=12.0,
        )
        return r.status_code < 400
    except Exception:
        return False


def _send_welcome_email(email: str) -> bool:
    """Best-effort Non-UPL welcome email via Resend when a new CourtForge TX account is created."""
    resend_key = (os.getenv("RESEND_API_KEY") or "").strip()
    if not resend_key or not email:
        return False
    sender = (os.getenv("CF2_FROM_EMAIL") or "CourtForge TX <login@courtforgetx.com>").strip()
    support_email = (os.getenv("CF2_SUPPORT_EMAIL") or "admin@iconintelligenceent.com").strip()
    origin = (os.getenv("CF2_PUBLIC_ORIGIN") or "https://courtforge.iconintelligenceent.com").rstrip("/")
    try:
        r = httpx.post(
            "https://api.resend.com/emails",
            headers={"Authorization": f"Bearer {resend_key}"},
            json={
                "from": sender,
                "to": [email],
                "reply_to": support_email,
                "subject": "Welcome to CourtForge TX — Your Texas Self-Help Courthouse",
                "html": (
                    "<div style='font-family:system-ui,-apple-system,sans-serif;max-width:560px;color:#0f172a;line-height:1.55;'>"
                    "<h2 style='margin:0 0 10px;color:#111c32;'>⚖️ Welcome to CourtForge TX</h2>"
                    "<p>Your Texas Self-Help Courthouse account is ready. Pick your track anytime:</p>"
                    "<ul>"
                    "<li><b>Texas Traffic Tickets (CCP Ch. 45A):</b> $0 Free End-to-End</li>"
                    "<li><b>Housing &amp; Evictions (2026 SB 38 / TRCP 510):</b> $49 one-time</li>"
                    "<li><b>Civil &amp; Small Claims (JP, County &amp; District):</b> $49 one-time</li>"
                    "<li><b>Family &amp; Custody (Divorce &amp; SAPCR):</b> $49 one-time</li>"
                    "</ul>"
                    f"<p><a href='{origin}/?app=1' style='display:inline-block;padding:10px 18px;background:#111c32;color:#f2c14e;text-decoration:none;border-radius:8px;font-weight:bold;'>Open My Courthouse →</a></p>"
                    f"<p style='font-size:13px;color:#334155;'>Need help navigating eFileTexas.gov? Book a <b>FREE 30-min Guided eFile Prep</b> live screen-share session at <a href='{origin}/welcome#guided-efile-booking-box'>{origin}/welcome</a>.</p>"
                    "<hr style='border:none;border-top:1px solid #e2e8f0;margin:16px 0;'>"
                    "<p style='font-size:11.5px;color:#64748b;'>Not a law firm and not legal advice. CourtForge TX provides self-help clerical organization and Texas procedural education only (Tex. Gov't Code § 81.101(c)).</p>"
                    "</div>"
                ),
            },
            timeout=5.0,
        )
        return r.status_code < 400
    except Exception:
        return False


class RequestLinkIn(BaseModel):
    email: str
    invite_code: str = ""


class VerifyIn(BaseModel):
    email: str = ""
    code: str = ""
    token: str = ""


class RegisterIn(BaseModel):
    email: str
    password: str
    invite_code: str = ""


class LoginIn(BaseModel):
    email: str
    password: str


class GoogleAuthIn(BaseModel):
    credential: str
    invite_code: str = ""


@router.get("/me")
def read_me(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    guest = is_guest_user(user)
    active_case_id = ""
    if user:
        c = db.scalars(select(Case).where(Case.user_id == user.id).order_by(Case.created_at.desc())).first()
        if c:
            active_case_id = c.id
    enabled_tracks = [
        t.strip().lower()
        for t in (os.getenv("CF2_ENABLED_TRACKS") or "civil,municipal,family,eviction").split(",")
        if t.strip()
    ]
    return {
        "authenticated": bool(user) and not guest,
        "guest": guest,
        "auth_required": auth_required(),
        "invite_required": bool(_valid_invite_codes()),
        "google_client_id": _google_client_id(),
        "user": {"id": user.id, "email": user.email} if (user and not guest) else None,
        "is_dev": is_dev_user(user) if not guest else False,
        "active_case_id": active_case_id,
        "enabled_tracks": enabled_tracks,
    }


@router.post("/guest")
def start_guest_session(request: Request, response: Response, track: str = "civil", db: Session = Depends(get_db)):
    """Create (or reuse) an isolated working guest session so Start Free lands straight in the chosen track."""
    trk = (track or "civil").strip().lower()
    if trk not in ("civil", "municipal", "family", "eviction"):
        trk = "civil"

    existing = get_current_user(request, db)
    if existing and not is_guest_user(existing):
        return _issue_session(existing, response, db)

    user = existing if is_guest_user(existing) else None
    if not user:
        guest_email = f"guest-{secrets.token_hex(8)}@guest.courtforge.local"
        user = User(email=guest_email, password_hash="")
        db.add(user)
        db.flush()

    case = db.scalars(
        select(Case).where(Case.user_id == user.id, Case.track == trk).order_by(Case.created_at.desc())
    ).first()
    if not case:
        case = Case(
            user_id=user.id,
            track=trk,
            court_tier="municipal" if trk == "municipal" else "jp" if trk == "eviction" else "district" if trk == "family" else "jp",
            m6_state={"eviction": {"subtrack": "landlord_eviction"}} if trk == "eviction" else {},
        )
        db.add(case)
        db.flush()
    db.commit()

    is_https = (os.getenv("CF2_PUBLIC_ORIGIN") or "").startswith("https://")
    response.set_cookie(
        key=COOKIE_NAME,
        value=_sign_user_id(user.id),
        httponly=True,
        samesite="lax",
        secure=is_https,
        max_age=60 * 60 * 24 * 7,
    )
    return {
        "authenticated": False,
        "guest": True,
        "user": None,
        "active_case_id": case.id,
        "track": trk,
    }


@router.post("/register")
def register_with_password(body: RegisterIn, request: Request, response: Response, db: Session = Depends(get_db)):
    email = (body.email or "").strip().lower()
    if "@" not in email or "." not in email.split("@")[-1] or len(email) > 190:
        raise HTTPException(422, "Please enter a valid email address.")
    password = body.password or ""
    if len(password) < 8 or len(password) > 128:
        raise HTTPException(422, "Password must be at least 8 characters.")

    existing_user = db.scalars(select(User).where(User.email == email)).first()
    if existing_user:
        if existing_user.password_hash:
            raise HTTPException(409, "An account with this email already exists. Please sign in.")
        raise HTTPException(
            409,
            "An account with this email already exists. Sign in with your magic link or Google to claim it.",
        )

    codes = _valid_invite_codes()
    supplied = (body.invite_code or "").strip().upper()
    if codes and supplied not in codes:
        raise HTTPException(403, "A valid Texas Beta invite code is required for new accounts.")

    user = User(email=email, password_hash=_hash_password(password), invite_code_used=supplied)
    db.add(user)
    db.flush()
    adopted_id = _adopt_guest_cases(request, user, db)
    _send_welcome_email(email)
    return _issue_session(user, response, db, preferred_case_id=adopted_id)


@router.post("/login")
def login_with_password(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    email = (body.email or "").strip().lower()
    password = body.password or ""
    if not email or not password:
        raise HTTPException(422, "Enter your email and password.")

    user = db.scalars(select(User).where(User.email == email)).first()
    if not user or not _verify_password(password, user.password_hash or ""):
        raise HTTPException(401, "Invalid email or password.")
    adopted_id = _adopt_guest_cases(request, user, db)
    return _issue_session(user, response, db, preferred_case_id=adopted_id)


@router.post("/google")
def login_with_google(body: GoogleAuthIn, request: Request, response: Response, db: Session = Depends(get_db)):
    client_id = _google_client_id()
    if not client_id:
        raise HTTPException(503, "Google Sign-In is not configured on this server.")
    token = (body.credential or "").strip()
    if not token:
        raise HTTPException(422, "Missing Google credential token.")

    try:
        r = httpx.get(
            "https://oauth2.googleapis.com/tokeninfo",
            params={"id_token": token},
            timeout=10.0,
        )
    except Exception:
        raise HTTPException(502, "Could not reach Google to verify sign-in. Please try again.")
    if r.status_code != 200:
        raise HTTPException(401, "Invalid or expired Google sign-in token.")

    info = r.json()
    if str(info.get("aud") or "") != client_id:
        raise HTTPException(401, "Google sign-in token audience mismatch.")
    if str(info.get("iss") or "") not in ("https://accounts.google.com", "accounts.google.com"):
        raise HTTPException(401, "Invalid Google token issuer.")
    if str(info.get("email_verified") or "").lower() != "true":
        raise HTTPException(401, "Google account email must be verified.")

    email = str(info.get("email") or "").strip().lower()
    sub = str(info.get("sub") or "").strip()
    if not email or not sub:
        raise HTTPException(401, "Google account did not return an email address.")

    user = db.scalars(select(User).where(User.google_sub == sub)).first()
    if not user:
        user = db.scalars(select(User).where(User.email == email)).first()
    if user:
        if not user.google_sub:
            user.google_sub = sub
        adopted_id = _adopt_guest_cases(request, user, db)
        return _issue_session(user, response, db, preferred_case_id=adopted_id)

    codes = _valid_invite_codes()
    supplied = (body.invite_code or "").strip().upper()
    if codes and supplied not in codes:
        raise HTTPException(403, "A valid Texas Beta invite code is required for new accounts.")

    user = User(email=email, google_sub=sub, invite_code_used=supplied)
    db.add(user)
    db.flush()
    adopted_id = _adopt_guest_cases(request, user, db)
    _send_welcome_email(email)
    return _issue_session(user, response, db, preferred_case_id=adopted_id)


@router.post("/request-link")
def request_magic_link(body: RequestLinkIn, db: Session = Depends(get_db)):
    email = (body.email or "").strip().lower()
    if "@" not in email or "." not in email.split("@")[-1] or len(email) > 190:
        raise HTTPException(422, "Please enter a valid email address.")

    existing_user = db.scalars(select(User).where(User.email == email)).first()
    codes = _valid_invite_codes()
    supplied = (body.invite_code or "").strip().upper()
    if not existing_user and codes and supplied not in codes:
        raise HTTPException(403, "A valid Texas Beta invite code is required for new accounts.")

    code = f"{secrets.randbelow(900000) + 100000}"
    token = secrets.token_urlsafe(24)
    expires = datetime.utcnow() + timedelta(minutes=15)
    db.add(
        MagicToken(
            email=email,
            code=code,
            token=token,
            invite_code=supplied,
            expires_at=expires,
            used=False,
        )
    )
    db.commit()

    origin = (os.getenv("CF2_PUBLIC_ORIGIN") or "http://127.0.0.1:8790").rstrip("/")
    magic_url = f"{origin}/?magic_token={token}"
    emailed = _send_magic_email(email, code, magic_url)

    if not emailed and _is_production_email_mode():
        raise HTTPException(
            503,
            "Sign-in email could not be delivered right now. Please try again in a moment or contact support.",
        )

    out: dict = {
        "sent": True,
        "emailed": emailed,
        "email": email,
        "expires_minutes": 15,
        "notice": (
            f"Magic sign-in link & 6-digit code sent to {email}."
            if emailed
            else f"Local mode (no RESEND_API_KEY): use code {code} below to sign in."
        ),
    }
    if not emailed:
        out["dev_code"] = code
        out["dev_magic_url"] = magic_url
    return out


@router.post("/verify")
def verify_magic_link(body: VerifyIn, request: Request, response: Response, db: Session = Depends(get_db)):
    now = datetime.utcnow()
    mt: MagicToken | None = None
    if (body.token or "").strip():
        mt = db.scalars(
            select(MagicToken).where(MagicToken.token == body.token.strip(), MagicToken.used.is_(False))
        ).first()
    else:
        email = (body.email or "").strip().lower()
        code = (body.code or "").strip()
        if not email or not code:
            raise HTTPException(422, "Enter your email and 6-digit code.")
        mt = db.scalars(
            select(MagicToken)
            .where(MagicToken.email == email, MagicToken.code == code, MagicToken.used.is_(False))
            .order_by(MagicToken.expires_at.desc())
        ).first()

    if not mt or mt.expires_at < now:
        raise HTTPException(401, "Invalid or expired sign-in code. Request a fresh link.")

    mt.used = True
    user = db.scalars(select(User).where(User.email == mt.email)).first()
    if not user:
        user = User(email=mt.email, invite_code_used=mt.invite_code)
        db.add(user)
        db.flush()

    adopted_id = _adopt_guest_cases(request, user, db)
    return _issue_session(user, response, db, preferred_case_id=adopted_id)


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(COOKIE_NAME)
    return {"authenticated": False}


@router.delete("/me")
def delete_all_my_data(request: Request, response: Response, db: Session = Depends(get_db)):
    """Wipe every Case, Vault file, MagicToken, and User record belonging to the current session."""
    user = get_current_user(request, db)
    cases_deleted = 0
    if user:
        user_cases = list(db.scalars(select(Case).where(Case.user_id == user.id)).all())
        for c in user_cases:
            purge_case_data(db, c)
            cases_deleted += 1
        if user.email:
            for mt in db.scalars(select(MagicToken).where(MagicToken.email == user.email)).all():
                db.delete(mt)
        db.delete(user)
        db.commit()
    response.delete_cookie(COOKIE_NAME)
    return {"deleted": True, "cases_deleted": cases_deleted}


_CASE_CHILD_MODELS = (
    Party,
    Fact,
    MoneyItem,
    CaseClaim,
    DeadlineOverride,
    Clock,
    Exhibit,
    ClaimDefense,
    Filing,
    ServiceEvent,
    DiscoveryItem,
    EduProgress,
    StationGate,
    CaseStatement,
    CaseConflict,
    ServiceOrder,
    SpineEvent,
)


def purge_case_data(db: Session, case: Case) -> None:
    """Delete all R2 objects, local Vault files, and DB rows for a single case.

    Vault/R2 deletion runs before DB commit so a storage error prevents reporting false success.
    """
    from cf2 import vault_storage

    try:
        vault_storage.delete_case_prefix(case.id)
    except Exception as exc:
        raise HTTPException(502, f"Could not delete case vault storage: {exc}") from exc

    for model in _CASE_CHILD_MODELS:
        db.execute(delete(model).where(model.case_id == case.id))
    db.delete(case)


def purge_user_account(db: Session, user: User) -> None:
    """Delete all cases (DB + local vault + R2), MagicTokens, and User row in one atomic helper."""
    user_cases = list(db.scalars(select(Case).where(Case.user_id == user.id)).all())
    for case in user_cases:
        purge_case_data(db, case)
    db.execute(delete(MagicToken).where(MagicToken.email == user.email))
    db.delete(user)
    db.commit()


@router.delete("/account")
def delete_account(request: Request, response: Response, db: Session = Depends(get_db)):
    """1-tap full account, case, and Vault deletion."""
    user = get_current_user(request, db)
    if not user:
        raise HTTPException(401, "Not signed in.")
    purge_user_account(db, user)
    response.delete_cookie(COOKIE_NAME)
    return {"deleted": True}
