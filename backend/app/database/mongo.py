"""Managed PyMongo AsyncMongoClient lifecycle and idempotent index setup."""

import logging
from pymongo import ASCENDING, AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import Settings

logger = logging.getLogger(__name__)


class MongoManager:
    """Manages the AsyncMongoClient connection pool and database handle."""

    def __init__(self) -> None:
        self.client: AsyncMongoClient | None = None
        self.db: AsyncDatabase | None = None

    async def connect(self, settings: Settings) -> None:
        """Initialize AsyncMongoClient, verify connectivity, and ensure Phase 1 indexes."""
        uri = settings.MONGODB_URI.get_secret_value().strip()
        if not uri:
            raise RuntimeError("MONGODB_URI is not configured.")

        self.client = AsyncMongoClient(
            uri,
            maxPoolSize=20,
            minPoolSize=2,
            serverSelectionTimeoutMS=5000,
            connectTimeoutMS=5000,
            tz_aware=True,
        )
        self.db = self.client[settings.MONGODB_DATABASE]
        await self.client.admin.command("ping")
        await self.ensure_indexes()
        logger.info("Connected to MongoDB database '%s'.", settings.MONGODB_DATABASE)

    async def close(self) -> None:
        """Gracefully close the MongoDB client."""
        if self.client is not None:
            await self.client.close()
            self.client = None
            self.db = None

    async def ping(self) -> bool:
        """Return True if MongoDB responds to ping."""
        if self.client is None:
            return False
        try:
            await self.client.admin.command("ping")
            return True
        except Exception:
            return False

    async def ensure_indexes(self) -> None:
        """Create Phase 1 foundational indexes idempotently."""
        if self.db is None:
            return

        # users: unique normalized username and email
        await self.db.users.create_index([("username", ASCENDING)], unique=True)
        await self.db.users.create_index([("email", ASCENDING)], unique=True)

        # refresh_sessions: unique token_hash + TTL expiration
        await self.db.refresh_sessions.create_index([("token_hash", ASCENDING)], unique=True)
        await self.db.refresh_sessions.create_index([("user_id", ASCENDING)])
        await self.db.refresh_sessions.create_index(
            [("expires_at", ASCENDING)], expireAfterSeconds=0
        )

        # password_reset_tokens: unique token_hash + TTL expiration
        await self.db.password_reset_tokens.create_index(
            [("token_hash", ASCENDING)], unique=True
        )
        await self.db.password_reset_tokens.create_index(
            [("expires_at", ASCENDING)], expireAfterSeconds=0
        )

        # audit_logs
        await self.db.audit_logs.create_index([("created_at", ASCENDING)])
        await self.db.audit_logs.create_index([("actor_id", ASCENDING)])


mongo_manager = MongoManager()
