"""Reusable FastAPI dependencies for database, auth, RBAC, and CSRF."""

from bson import ObjectId
from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import Settings, get_settings
from app.database.mongo import mongo_manager
from app.security.tokens import decode_access_token

bearer_scheme = HTTPBearer(auto_error=False)


def get_db() -> AsyncDatabase:
    if mongo_manager.db is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is not initialized.",
        )
    return mongo_manager.db


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
    db: AsyncDatabase = Depends(get_db),
) -> dict:
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    try:
        payload = decode_access_token(credentials.credentials, settings)
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
        )

    user_id = payload.get("sub")
    if not user_id or not ObjectId.is_valid(user_id):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token subject.",
        )

    user = await db.users.find_one({"_id": ObjectId(user_id)})
    if user is None or user.get("status") == "SUSPENDED":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account is unavailable or suspended.",
        )
    return user


async def require_active_user(user: dict = Depends(get_current_user)) -> dict:
    """Reject users who must still complete mandatory password change."""
    if user.get("must_change_password") or user.get("status") == "PENDING_ACTIVATION":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Mandatory password change required before accessing this resource.",
        )
    return user


def require_roles(*allowed_roles: str):
    """Dependency factory enforcing role-based access control."""

    async def _role_checker(user: dict = Depends(require_active_user)) -> dict:
        if user.get("role") not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions.",
            )
        return user

    return _role_checker


async def verify_csrf(
    request: Request,
    x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
) -> None:
    """Validate double-submit CSRF cookie for cookie-authenticated endpoints."""
    cookie_csrf = request.cookies.get("attendai_csrf")
    if not cookie_csrf or not x_csrf_token or cookie_csrf != x_csrf_token:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF validation failed.",
        )
