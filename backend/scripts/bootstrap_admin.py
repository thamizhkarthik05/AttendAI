"""Interactive administrator bootstrap script for AttendAI V3.

Run manually by the project owner:
    .\.venv\Scripts\python.exe backend\scripts\bootstrap_admin.py
"""

import asyncio
from datetime import datetime, timezone
import getpass
from pathlib import Path
import re
import sys

# Ensure backend/ is on sys.path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings
from app.database.mongo import mongo_manager
from app.security.passwords import hash_password, validate_password_strength

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def collect_admin_details() -> tuple[str, str, str, str]:
    """Synchronously collect and validate admin details and password hash."""
    username = input("Admin username: ").strip().lower()
    if not username:
        raise ValueError("Username is required.")

    email = input("Admin email: ").strip().lower()
    if not email or not EMAIL_RE.match(email):
        raise ValueError("A valid email address is required.")

    full_name = input("Admin full name: ").strip()
    if not full_name:
        raise ValueError("Full name is required.")

    while True:
        password = getpass.getpass("Admin password (min 12 chars): ")
        try:
            validate_password_strength(password)
        except ValueError as exc:
            print(f"Error: {exc} Please try again.")
            continue

        confirm = getpass.getpass("Confirm password: ")
        if password != confirm:
            print("Error: Passwords do not match. Please try again.")
            continue

        return username, email, full_name, hash_password(password)


async def create_admin_in_db(
    username: str,
    email: str,
    full_name: str,
    password_hash: str,
) -> None:
    """Connect to MongoDB, check duplicates, insert admin + audit log, and close."""
    settings = get_settings()
    await mongo_manager.connect(settings)
    try:
        db = mongo_manager.db
        assert db is not None

        existing = await db.users.find_one(
            {"$or": [{"username": username}, {"email": email}]}
        )
        if existing is not None:
            raise ValueError(
                "An account with that username or email already exists."
            )

        now = datetime.now(timezone.utc)
        res = await db.users.insert_one(
            {
                "username": username,
                "email": email,
                "full_name": full_name,
                "role": "ADMIN",
                "status": "ACTIVE",
                "must_change_password": False,
                "password_hash": password_hash,
                "created_at": now,
                "updated_at": now,
            }
        )
        await db.audit_logs.insert_one(
            {
                "event": "ADMIN_BOOTSTRAP",
                "actor_id": str(res.inserted_id),
                "created_at": now,
            }
        )
    finally:
        await mongo_manager.close()


def main() -> int:
    try:
        username, email, full_name, password_hash = collect_admin_details()
        asyncio.run(create_admin_in_db(username, email, full_name, password_hash))
        print("Administrator account created successfully.")
        return 0
    except KeyboardInterrupt:
        print("\nAdministrator bootstrap cancelled.")
        return 1
    except Exception as exc:
        print(f"Error: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
