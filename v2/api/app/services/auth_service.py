"""JWT authentication and per-user case isolation (local bcrypt + optional Supabase JWT support)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import re
import bcrypt
from fastapi import Depends, Header, HTTPException
import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.db.database import get_db
from app.db.models import UserAccount
from app.services.seed_service import LOCAL_DEV_USER_ID

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def normalize_email(email: str) -> str:
    cleaned = (email or "").strip().lower()
    if not EMAIL_RE.match(cleaned):
        raise HTTPException(status_code=422, detail="Please enter a valid email address.")
    return cleaned


def hash_password(password: str) -> str:
    if len(password or "") < 8:
        raise HTTPException(status_code=422, detail="Password must be at least 8 characters.")
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def create_access_token(user_id: str, email: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "email": email,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.jwt_expire_minutes)).timestamp()),
        "iss": "courtforge-online",
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm="HS256")


def decode_access_token(token: str) -> dict:
    """Verify HS256 JWT signed by CourtForge (or Supabase Auth when SUPABASE_JWT_SECRET is set)."""
    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=["HS256"],
            options={"verify_aud": False},
        )
        if claims.get("sub"):
            return claims
    except jwt.PyJWTError:
        pass

    if settings.supabase_jwt_secret:
        try:
            claims = jwt.decode(
                token,
                settings.supabase_jwt_secret,
                algorithms=["HS256"],
                options={"verify_aud": False},
            )
            if claims.get("sub"):
                return claims
        except jwt.PyJWTError:
            pass

    raise HTTPException(
        status_code=401,
        detail={"code": "INVALID_TOKEN", "message": "Your session expired or is invalid. Please sign in again."},
    )


def extract_bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    parts = authorization.strip().split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        raise HTTPException(
            status_code=401,
            detail={"code": "INVALID_AUTH_HEADER", "message": "Authorization header must be 'Bearer <token>'."},
        )
    return parts[1].strip()


def get_current_user_id(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> str:
    """Resolve authenticated user ID.

    - Any request carrying an Authorization header is strictly verified and scoped to that user's `sub`.
    - Anonymous requests are rejected with HTTP 401 when `settings.auth_enforced` is True (always in production),
      and fall back to the isolated local single-user workspace (`local-dev`) during local development.
    """
    token = extract_bearer_token(authorization)
    if token:
        claims = decode_access_token(token)
        sub = str(claims["sub"])
        # If local user table has this user, confirm still active (Supabase-external subs pass through)
        user = db.scalar(select(UserAccount).where(UserAccount.id == sub))
        if user is not None and not user.is_active:
            raise HTTPException(status_code=403, detail="Account is disabled.")
        return sub

    if settings.auth_enforced:
        raise HTTPException(
            status_code=401,
            detail={
                "code": "AUTH_REQUIRED",
                "message": "Sign in required to access your private CourtForge vault.",
            },
        )
    return LOCAL_DEV_USER_ID
