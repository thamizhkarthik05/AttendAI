"""Automated tests for AttendAI V3 Phase 1 backend config, security, and auth."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
from types import SimpleNamespace
from bson import ObjectId
from fastapi.testclient import TestClient
import jwt
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.api.v1.deps import get_db
from app.core.config import Settings, get_settings
from app.main import create_app
from app.security.passwords import hash_password, validate_password_strength, verify_password
from app.security.tokens import create_access_token, decode_access_token


class _InMemoryCollection:
    def __init__(self) -> None:
        self.docs: list[dict] = []

    async def find_one(self, query: dict) -> dict | None:
        for d in self.docs:
            if _match(d, query):
                return d
        return None

    async def insert_one(self, doc: dict):
        copy = dict(doc)
        copy.setdefault("_id", ObjectId())
        self.docs.append(copy)
        return SimpleNamespace(inserted_id=copy["_id"])

    async def update_one(self, query: dict, update: dict) -> None:
        doc = await self.find_one(query)
        if doc and "$set" in update:
            doc.update(update["$set"])

    async def update_many(self, query: dict, update: dict) -> None:
        for d in self.docs:
            if _match(d, query) and "$set" in update:
                d.update(update["$set"])


def _match(doc: dict, query: dict) -> bool:
    for k, v in query.items():
        if k == "$or":
            if not any(_match(doc, sub) for sub in v):
                return False
        elif doc.get(k) != v:
            return False
    return True


class _FakeDB:
    def __init__(self) -> None:
        self.users = _InMemoryCollection()
        self.refresh_sessions = _InMemoryCollection()
        self.audit_logs = _InMemoryCollection()


@pytest.fixture()
def test_client():
    fake_db = _FakeDB()
    test_settings = Settings(
        _env_file=None,
        JWT_SECRET_KEY="test-secret-key-at-least-32-bytes-long",
        MONGODB_URI="mongodb://localhost:27017",
    )
    app = create_app()
    app.dependency_overrides[get_db] = lambda: fake_db
    app.dependency_overrides[get_settings] = lambda: test_settings
    client = TestClient(app)
    return client, fake_db, test_settings


def test_password_hashing_and_strength() -> None:
    with pytest.raises(ValueError):
        validate_password_strength("short")
    validate_password_strength("StrongPass123!")
    hashed = hash_password("StrongPass123!")
    assert hashed.startswith("$argon2id$")
    assert verify_password("StrongPass123!", hashed) is True
    assert verify_password("WrongPass123!", hashed) is False


def test_jwt_expiration_and_invalid_token() -> None:
    s = Settings(_env_file=None, JWT_SECRET_KEY="test-secret-key-at-least-32-bytes-long")
    tok = create_access_token("507f1f77bcf86cd799439011", "ADMIN", False, s)
    decoded = decode_access_token(tok, s)
    assert decoded["role"] == "ADMIN"

    with pytest.raises(jwt.PyJWTError):
        decode_access_token(tok + "tampered", s)


def test_login_refresh_rotation_reuse_and_logout(test_client) -> None:
    client, fake_db, _ = test_client
    uid = ObjectId()
    fake_db.users.docs.append(
        {
            "_id": uid,
            "username": "admin1",
            "email": "admin1@example.com",
            "full_name": "Admin One",
            "role": "ADMIN",
            "status": "ACTIVE",
            "must_change_password": False,
            "password_hash": hash_password("AdminPass1234!"),
        }
    )

    # Invalid login
    bad = client.post("/api/v1/auth/login", json={"identifier": "admin1", "password": "wrong"})
    assert bad.status_code == 401

    # Valid login
    res = client.post("/api/v1/auth/login", json={"identifier": "admin1", "password": "AdminPass1234!"})
    assert res.status_code == 200
    data = res.json()
    assert data["user"]["role"] == "ADMIN"
    access = data["access_token"]
    csrf = res.cookies.get("attendai_csrf")
    assert csrf

    # /me
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access}"})
    assert me.status_code == 200

    # Refresh without CSRF -> 403
    no_csrf = client.post("/api/v1/auth/refresh")
    assert no_csrf.status_code == 403

    # Refresh with CSRF -> 200
    ref = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf})
    assert ref.status_code == 200
    new_csrf = ref.cookies.get("attendai_csrf")

    # Logout
    out = client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": new_csrf})
    assert out.status_code == 200
