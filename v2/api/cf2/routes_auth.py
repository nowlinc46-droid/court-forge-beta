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


def _valid_invite_codes() -> set[str]:
    raw = (os.getenv("CF2_BETA_INVITE_CODE") or "").strip()
    if not raw:
        return set()
    return {c.strip().upper() for c in raw.split(",") if c.strip()}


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


class RequestLinkIn(BaseModel):
    email: str
    invite_code: str = ""


class VerifyIn(BaseModel):
    email: str = ""
    code: str = ""
    token: str = ""


@router.get("/me")
def read_me(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    active_case_id = ""
    if user:
        c = db.scalars(select(Case).where(Case.user_id == user.id).order_by(Case.created_at.desc())).first()
        if c:
            active_case_id = c.id
    return {
        "authenticated": bool(user),
        "auth_required": auth_required(),
        "invite_required": bool(_valid_invite_codes()),
        "user": {"id": user.id, "email": user.email} if user else None,
        "active_case_id": active_case_id,
    }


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
def verify_magic_link(body: VerifyIn, response: Response, db: Session = Depends(get_db)):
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

    # Bind or create the user's 1 Free Beta Case (zero guest-merge liability)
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


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(COOKIE_NAME)
    return {"authenticated": False}


@router.delete("/account")
def delete_account(request: Request, response: Response, db: Session = Depends(get_db)):
    """1-tap full account, case, and Vault deletion."""
    user = get_current_user(request, db)
    if not user:
        raise HTTPException(401, "Not signed in.")
    user_cases = list(db.scalars(select(Case).where(Case.user_id == user.id)).all())
    vault_root = Path(os.environ.get("CF2_VAULT_DIR") or (API_ROOT / "data" / "vault"))
    for case in user_cases:
        for model in (
            Party, Fact, MoneyItem, CaseClaim, DeadlineOverride, Clock, Exhibit,
            ClaimDefense, Filing, ServiceEvent, DiscoveryItem, EduProgress,
            StationGate, CaseStatement, CaseConflict, ServiceOrder,
        ):
            db.execute(delete(model).where(model.case_id == case.id))
        db.delete(case)
        cdir = vault_root / case.id
        if cdir.exists() and cdir.is_dir():
            shutil.rmtree(cdir, ignore_errors=True)
    db.execute(delete(MagicToken).where(MagicToken.email == user.email))
    db.delete(user)
    db.commit()
    response.delete_cookie(COOKIE_NAME)
    return {"deleted": True}
