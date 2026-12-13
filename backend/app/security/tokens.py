"""PyJWT access tokens and cryptographically secure refresh/CSRF tokens."""

from datetime import datetime, timedelta, timezone
import hashlib
import secrets
import jwt

from app.core.config import Settings

JWT_ISSUER = "attendai"
JWT_AUDIENCE = "attendai-api"


def create_access_token(
    user_id: str,
    role: str,
    must_change_password: bool,
    settings: Settings,
) -> str:
    """Create a short-lived signed JWT access token."""
    secret = settings.JWT_SECRET_KEY.get_secret_value()
    if not secret:
        raise RuntimeError("JWT_SECRET_KEY is not configured.")

    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": user_id,
        "role": role,
        "mcp": must_change_password,
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "iat": now,
        "exp": exp,
    }
    return jwt.encode(payload, secret, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str, settings: Settings) -> dict:
    """Decode and validate a JWT access token."""
    secret = settings.JWT_SECRET_KEY.get_secret_value()
    return jwt.decode(
        token,
        secret,
        algorithms=[settings.JWT_ALGORITHM],
        issuer=JWT_ISSUER,
        audience=JWT_AUDIENCE,
        options={"require": ["sub", "role", "exp", "iss", "aud"]},
    )


def generate_refresh_token() -> str:
    """Generate a cryptographically secure opaque refresh token."""
    return secrets.token_urlsafe(48)


def generate_csrf_token() -> str:
    """Generate a CSRF token for double-submit cookie protection."""
    return secrets.token_urlsafe(32)


def hash_token(raw_token: str) -> str:
    """Return SHA-256 hex digest of a refresh/reset token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
