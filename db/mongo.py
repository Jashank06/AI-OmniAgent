"""
db/mongo.py
───────────
Async MongoDB client (Motor) and database/collection accessors.
Call `init_db()` once at application startup to create indexes.
"""

from __future__ import annotations

import logging

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from core.config import settings

log = logging.getLogger(__name__)

_client: AsyncIOMotorClient | None = None


def get_client() -> AsyncIOMotorClient:
    """Return the Motor client; raises if not yet initialised."""
    if _client is None:
        raise RuntimeError("MongoDB client has not been initialised. Call init_db() first.")
    return _client


def get_database() -> AsyncIOMotorDatabase:
    """Return the application database handle."""
    return get_client()[settings.mongo_db_name]


async def init_db() -> None:
    """
    Connect to MongoDB and create collection indexes.
    Must be called once during application startup.
    """
    global _client  # noqa: PLW0603

    log.info("Connecting to MongoDB at %s", settings.mongo_uri)
    _client = AsyncIOMotorClient(settings.mongo_uri, serverSelectionTimeoutMS=5000)

    # Verify connectivity
    await _client.admin.command("ping")
    log.info("MongoDB connection established (db=%s)", settings.mongo_db_name)

    db = get_database()
    await _create_indexes(db)


async def _create_indexes(db: AsyncIOMotorDatabase) -> None:
    """Create appropriate indexes on all collections."""

    # logs – query by level and timestamp
    await db["logs"].create_index([("level", 1), ("created_at", -1)])
    await db["logs"].create_index([("created_at", -1)])

    # reminders – query by due time and status
    await db["reminders"].create_index([("remind_at", 1)])
    await db["reminders"].create_index([("is_done", 1), ("remind_at", 1)])

    # saved_ideas – full-text search on title/content
    await db["saved_ideas"].create_index([("title", "text"), ("content", "text")])
    await db["saved_ideas"].create_index([("created_at", -1)])

    # scheduled_tasks – query by status and run_at
    await db["scheduled_tasks"].create_index([("status", 1), ("run_at", 1)])

    log.info("MongoDB indexes created / verified")


async def close_db() -> None:
    """Close the MongoDB connection gracefully."""
    global _client  # noqa: PLW0603
    if _client:
        _client.close()
        _client = None
        log.info("MongoDB connection closed")
