"""Async MongoDB client wrapper with explicit memory mode for tests/offline runs."""

from __future__ import annotations

from typing import Any

from motor.motor_asyncio import AsyncIOMotorClient

from app.core.config import Settings
from app.core.exceptions import DatabaseUnavailableError
from app.core.logging import get_logger

logger = get_logger("slotsync.db")


class DatabaseManager:
    """Manages lifecycle of the async MongoDB (or explicit mongomock-motor) client."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client: Any | None = None
        self._db: Any | None = None

    async def connect(self) -> None:
        """Connect and fail closed if MongoDB cannot be reached."""
        if self._settings.storage_mode == "memory":
            # Explicitly configured offline/testing mode — never triggered silently.
            from mongomock_motor import AsyncMongoMockClient

            logger.warning("using_explicit_memory_storage_mode")
            self._client = AsyncMongoMockClient()
            self._db = self._client[self._settings.mongodb_db]
            return

        try:
            self._client = AsyncIOMotorClient(
                self._settings.mongodb_uri,
                serverSelectionTimeoutMS=4000,
                connectTimeoutMS=4000,
            )
            await self._client.admin.command("ping")
            self._db = self._client[self._settings.mongodb_db]
            logger.info("mongodb_connected", extra={"db": self._settings.mongodb_db})
        except Exception as exc:
            logger.error("mongodb_connection_failed", extra={"error": str(exc)})
            self._client = None
            self._db = None
            raise DatabaseUnavailableError(
                "Unable to connect to MongoDB. Start MongoDB or set STORAGE_MODE=memory explicitly."
            ) from exc

    async def close(self) -> None:
        """Close underlying client connections."""
        if self._client is not None:
            self._client.close()
            self._client = None
            self._db = None
            logger.info("mongodb_disconnected")

    async def ping(self) -> bool:
        """Verify live database connectivity for readiness probes."""
        if self._db is None:
            return False
        if self._settings.storage_mode == "memory":
            return True
        try:
            await self._client.admin.command("ping")
            return True
        except Exception:
            return False

    @property
    def db(self) -> Any:
        """Return active database handle or fail closed."""
        if self._db is None:
            raise DatabaseUnavailableError("Database client is not initialized.")
        return self._db
