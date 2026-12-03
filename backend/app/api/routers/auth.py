"""Authentication routes: register, login, session status, and current user profile."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.db.database import get_db
from app.db.models import UserAccount
from app.schemas import (
    AuthLoginRequest,
    AuthRegisterRequest,
    AuthStatusOut,
    AuthTokenResponse,
    AuthUserOut,
)
from app.services.auth_service import (
    create_access_token,
    decode_access_token,
    extract_bearer_token,
    get_current_user_id,
    hash_password,
    normalize_email,
    verify_password,
)
from app.services.seed_service import LOCAL_DEV_USER_ID, ensure_sample_case

router = APIRouter(tags=["auth"])


@router.get("/auth/status", response_model=AuthStatusOut)
def get_auth_status(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> AuthStatusOut:
    """Return whether auth is enforced and who (if anyone) is signed in."""
    token = None
    try:
        token = extract_bearer_token(authorization)
    except HTTPException:
        token = None

    if token:
        try:
            claims = decode_access_token(token)
            sub = str(claims["sub"])
            user = db.scalar(select(UserAccount).where(UserAccount.id == sub))
            return AuthStatusOut(
                auth_enforced=settings.auth_enforced,
                authenticated=True,
                user_id=sub,
                email=user.email if user else str(claims.get("email") or ""),
                display_name=user.display_name if user else "",
            )
        except HTTPException:
            pass

    return AuthStatusOut(
        auth_enforced=settings.auth_enforced,
        authenticated=False,
        user_id="" if settings.auth_enforced else LOCAL_DEV_USER_ID,
    )


@router.post("/auth/register", response_model=AuthTokenResponse, status_code=201)
def register_account(payload: AuthRegisterRequest, db: Session = Depends(get_db)) -> AuthTokenResponse:
    email = normalize_email(payload.email)
    existing = db.scalar(select(UserAccount).where(UserAccount.email == email))
    if existing:
        raise HTTPException(status_code=409, detail="An account with that email already exists.")

    user = UserAccount(
        email=email,
        password_hash=hash_password(payload.password),
        display_name=(payload.display_name or "").strip() or email.split("@")[0],
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    # Provision an isolated blank starter case for the new user
    ensure_sample_case(db, owner_user_id=user.id)
    token = create_access_token(user.id, user.email)
    return AuthTokenResponse(access_token=token, user=AuthUserOut.model_validate(user))


@router.post("/auth/login", response_model=AuthTokenResponse)
def login_account(payload: AuthLoginRequest, db: Session = Depends(get_db)) -> AuthTokenResponse:
    email = normalize_email(payload.email)
    user = db.scalar(select(UserAccount).where(UserAccount.email == email))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled.")

    token = create_access_token(user.id, user.email)
    return AuthTokenResponse(access_token=token, user=AuthUserOut.model_validate(user))


@router.get("/auth/me", response_model=AuthUserOut)
def get_me(
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> AuthUserOut:
    if user_id == LOCAL_DEV_USER_ID:
        return AuthUserOut(id=LOCAL_DEV_USER_ID, email="local-dev@courtforge.local", display_name="Local Workspace")
    user = db.scalar(select(UserAccount).where(UserAccount.id == user_id))
    if not user:
        return AuthUserOut(id=user_id, email="", display_name="Authenticated User")
    return AuthUserOut.model_validate(user)
