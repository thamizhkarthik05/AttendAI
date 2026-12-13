"""Authentication, refresh-token rotation, logout, and password change endpoints."""

from collections import defaultdict
from datetime import datetime, timedelta, timezone
import time
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pymongo.asynchronous.database import AsyncDatabase

from app.api.v1.deps import get_current_user, get_db, verify_csrf
from app.core.config import Settings, get_settings
from app.schemas.auth import (
    LoginRequest,
    PasswordChangeRequest,
    TokenResponse,
    UserOut,
)
from app.security.passwords import hash_password, validate_password_strength, verify_password
from app.security.tokens import (
    create_access_token,
    generate_csrf_token,
    generate_refresh_token,
    hash_token,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])

# Simple in-memory rate limiter for login attempts (per IP)
_login_attempts: dict[str, list[float]] = defaultdict(list)
MAX_LOGIN_ATTEMPTS = 10
WINDOW_SECONDS = 60


def _check_rate_limit(client_ip: str) -> None:
    now = time.monotonic()
    recent = [t for t in _login_attempts[client_ip] if now - t < WINDOW_SECONDS]
    _login_attempts[client_ip] = recent
    if len(recent) >= MAX_LOGIN_ATTEMPTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many authentication attempts. Please try again shortly.",
        )
    _login_attempts[client_ip].append(now)


def _serialize_user(user: dict) -> UserOut:
    return UserOut(
        id=str(user["_id"]),
        username=user["username"],
        email=user["email"],
        full_name=user.get("full_name", ""),
        role=user["role"],
        status=user["status"],
        must_change_password=bool(user.get("must_change_password", False)),
    )


def _set_auth_cookies(response: Response, refresh_token: str, settings: Settings) -> None:
    max_age = settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60
    secure = settings.is_production
    response.set_cookie(
        key="attendai_refresh",
        value=refresh_token,
        httponly=True,
        secure=secure,
        samesite="lax",
        path="/api/v1/auth",
        max_age=max_age,
    )
    response.set_cookie(
        key="attendai_csrf",
        value=generate_csrf_token(),
        httponly=False,
        secure=secure,
        samesite="lax",
        path="/",
        max_age=max_age,
    )


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncDatabase = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    client_ip = request.client.host if request.client else "unknown"
    _check_rate_limit(client_ip)

    ident = payload.identifier.strip().lower()
    user = await db.users.find_one(
        {"$or": [{"username": ident}, {"email": ident}]}
    )
    if user is None or not verify_password(payload.password, user.get("password_hash", "")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials.",
        )

    if user.get("status") == "SUSPENDED":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials.",
        )

    raw_refresh = generate_refresh_token()
    now = datetime.now(timezone.utc)
    await db.refresh_sessions.insert_one(
        {
            "user_id": user["_id"],
            "token_hash": hash_token(raw_refresh),
            "revoked": False,
            "created_at": now,
            "expires_at": now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        }
    )
    await db.audit_logs.insert_one(
        {
            "event": "AUTH_LOGIN",
            "actor_id": str(user["_id"]),
            "role": user["role"],
            "created_at": now,
        }
    )

    _set_auth_cookies(response, raw_refresh, settings)
    access = create_access_token(
        user_id=str(user["_id"]),
        role=user["role"],
        must_change_password=bool(user.get("must_change_password", False)),
        settings=settings,
    )
    return TokenResponse(access_token=access, user=_serialize_user(user))


@router.post("/refresh", response_model=TokenResponse, dependencies=[Depends(verify_csrf)])
async def refresh_session(
    request: Request,
    response: Response,
    db: AsyncDatabase = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    raw_refresh = request.cookies.get("attendai_refresh")
    if not raw_refresh:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token missing.",
        )

    token_hash = hash_token(raw_refresh)
    session = await db.refresh_sessions.find_one({"token_hash": token_hash})
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh session.",
        )

    # Reuse detection: if already revoked, revoke all sessions for this user
    if session.get("revoked"):
        await db.refresh_sessions.update_many(
            {"user_id": session["user_id"]}, {"$set": {"revoked": True}}
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token reuse detected. All sessions revoked.",
        )

    now = datetime.now(timezone.utc)
    if session["expires_at"] <= now:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh session expired.",
        )

    user = await db.users.find_one({"_id": session["user_id"]})
    if user is None or user.get("status") == "SUSPENDED":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account unavailable.",
        )

    # Rotate refresh token
    await db.refresh_sessions.update_one(
        {"_id": session["_id"]}, {"$set": {"revoked": True}}
    )
    new_refresh = generate_refresh_token()
    await db.refresh_sessions.insert_one(
        {
            "user_id": user["_id"],
            "token_hash": hash_token(new_refresh),
            "revoked": False,
            "created_at": now,
            "expires_at": now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        }
    )

    _set_auth_cookies(response, new_refresh, settings)
    access = create_access_token(
        user_id=str(user["_id"]),
        role=user["role"],
        must_change_password=bool(user.get("must_change_password", False)),
        settings=settings,
    )
    return TokenResponse(access_token=access, user=_serialize_user(user))


@router.post("/logout", dependencies=[Depends(verify_csrf)])
async def logout(
    request: Request,
    response: Response,
    db: AsyncDatabase = Depends(get_db),
) -> dict:
    raw_refresh = request.cookies.get("attendai_refresh")
    if raw_refresh:
        await db.refresh_sessions.update_one(
            {"token_hash": hash_token(raw_refresh)}, {"$set": {"revoked": True}}
        )
    response.delete_cookie("attendai_refresh", path="/api/v1/auth")
    response.delete_cookie("attendai_csrf", path="/")
    return {"message": "Logged out."}


@router.get("/me", response_model=UserOut)
async def get_me(user: dict = Depends(get_current_user)) -> UserOut:
    return _serialize_user(user)


@router.post("/change-password")
async def change_password(
    payload: PasswordChangeRequest,
    user: dict = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
) -> dict:
    if not verify_password(payload.current_password, user.get("password_hash", "")):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )
    try:
        validate_password_strength(payload.new_password)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    now = datetime.now(timezone.utc)
    await db.users.update_one(
        {"_id": ObjectId(user["_id"])},
        {
            "$set": {
                "password_hash": hash_password(payload.new_password),
                "must_change_password": False,
                "status": "ACTIVE",
                "updated_at": now,
            }
        },
    )
    # Revoke existing refresh sessions on password change
    await db.refresh_sessions.update_many(
        {"user_id": user["_id"]}, {"$set": {"revoked": True}}
    )
    await db.audit_logs.insert_one(
        {
            "event": "AUTH_PASSWORD_CHANGED",
            "actor_id": str(user["_id"]),
            "created_at": now,
        }
    )
    return {"message": "Password updated successfully."}
