"""Automated tests for backend/scripts/bootstrap_admin.py."""

from pathlib import Path
import sys
from types import SimpleNamespace
from bson import ObjectId
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import bootstrap_admin


def test_collect_admin_details_retries_and_succeeds(monkeypatch) -> None:
    inputs = iter(["admin1", "admin1@example.com", "Admin One"])
    passwords = iter(["short", "StrongPass123!", "Mismatch1234!", "StrongPass123!", "StrongPass123!"])

    monkeypatch.setattr("builtins.input", lambda _: next(inputs))
    monkeypatch.setattr(bootstrap_admin.getpass, "getpass", lambda _: next(passwords))

    username, email, full_name, pw_hash = bootstrap_admin.collect_admin_details()
    assert username == "admin1"
    assert email == "admin1@example.com"
    assert full_name == "Admin One"
    assert pw_hash.startswith("$argon2id$")


def test_collect_admin_details_invalid_email(monkeypatch) -> None:
    inputs = iter(["admin1", "not-an-email"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))

    with pytest.raises(ValueError, match="valid email"):
        bootstrap_admin.collect_admin_details()


def test_main_does_not_connect_mongo_on_validation_error(monkeypatch) -> None:
    called = False

    async def fake_connect(settings):
        nonlocal called
        called = True

    monkeypatch.setattr(bootstrap_admin.mongo_manager, "connect", fake_connect)
    monkeypatch.setattr("builtins.input", lambda _: "")
    assert bootstrap_admin.main() == 1
    assert called is False


@pytest.mark.anyio
async def test_create_admin_in_db_duplicate_and_cleanup(monkeypatch) -> None:
    closed = False

    class _FakeCol:
        def __init__(self, docs):
            self.docs = docs

        async def find_one(self, query):
            return self.docs[0] if self.docs else None

        async def insert_one(self, doc):
            self.docs.append(doc)
            return SimpleNamespace(inserted_id=ObjectId())

    fake_db = SimpleNamespace(users=_FakeCol([{"username": "admin1"}]), audit_logs=_FakeCol([]))

    async def fake_connect(settings):
        bootstrap_admin.mongo_manager.db = fake_db

    async def fake_close():
        nonlocal closed
        closed = True

    monkeypatch.setattr(bootstrap_admin.mongo_manager, "connect", fake_connect)
    monkeypatch.setattr(bootstrap_admin.mongo_manager, "close", fake_close)
    monkeypatch.setattr(bootstrap_admin, "get_settings", lambda: SimpleNamespace())

    with pytest.raises(ValueError, match="already exists"):
        await bootstrap_admin.create_admin_in_db("admin1", "a@b.com", "Admin", "hash")
    assert closed is True
