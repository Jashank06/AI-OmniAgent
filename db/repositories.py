"""
db/repositories.py
──────────────────
Repository layer — all MongoDB access goes through here.
Business logic must never call the DB directly.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Optional

from bson import ObjectId

from db.models import Idea, LogEntry, Reminder, ScheduledTask, TaskStatus
from db.mongo import get_database

log = logging.getLogger(__name__)


def _serialize(doc: dict) -> dict:
    """Convert ObjectId → str for JSON serialisation."""
    if doc and "_id" in doc:
        doc["_id"] = str(doc["_id"])
    return doc


# ── Log Repository ────────────────────────────────────────────────────────────

class LogRepository:
    """Persist and retrieve structured log entries."""

    @staticmethod
    async def insert(entry: LogEntry) -> str:
        """Insert a log entry; returns the inserted document id as string."""
        db = get_database()
        result = await db["logs"].insert_one(entry.model_dump())
        return str(result.inserted_id)

    @staticmethod
    async def find_recent(limit: int = 50, level: Optional[str] = None) -> list[dict]:
        """Return the most recent `limit` log entries, optionally filtered by level."""
        db = get_database()
        query: dict[str, Any] = {}
        if level:
            query["level"] = level.upper()
        cursor = db["logs"].find(query).sort("created_at", -1).limit(limit)
        return [_serialize(doc) async for doc in cursor]


# ── Reminder Repository ───────────────────────────────────────────────────────

class ReminderRepository:
    """CRUD for reminders."""

    @staticmethod
    async def create(reminder: Reminder) -> str:
        db = get_database()
        result = await db["reminders"].insert_one(reminder.model_dump())
        log.debug("Reminder created: %s", str(result.inserted_id))
        return str(result.inserted_id)

    @staticmethod
    async def list_all(limit: int = 50) -> list[dict]:
        db = get_database()
        cursor = db["reminders"].find().sort("remind_at", 1).limit(limit)
        return [_serialize(doc) async for doc in cursor]

    @staticmethod
    async def list_due(as_of: Optional[datetime] = None) -> list[dict]:
        """Return pending reminders that are due on or before `as_of` (default: now)."""
        db = get_database()
        cutoff = as_of or datetime.utcnow()
        cursor = db["reminders"].find(
            {"is_done": False, "remind_at": {"$lte": cutoff}}
        ).sort("remind_at", 1)
        return [_serialize(doc) async for doc in cursor]

    @staticmethod
    async def mark_done(reminder_id: str) -> bool:
        db = get_database()
        result = await db["reminders"].update_one(
            {"_id": ObjectId(reminder_id)},
            {"$set": {"is_done": True, "done_at": datetime.utcnow()}},
        )
        return result.modified_count == 1


# ── Idea Repository ───────────────────────────────────────────────────────────

class IdeaRepository:
    """CRUD for ideas."""

    @staticmethod
    async def create(idea: Idea) -> str:
        db = get_database()
        result = await db["saved_ideas"].insert_one(idea.model_dump())
        log.debug("Idea saved: %s", str(result.inserted_id))
        return str(result.inserted_id)

    @staticmethod
    async def list_all(limit: int = 100) -> list[dict]:
        db = get_database()
        cursor = db["saved_ideas"].find().sort("created_at", -1).limit(limit)
        return [_serialize(doc) async for doc in cursor]

    @staticmethod
    async def search(query: str, limit: int = 20) -> list[dict]:
        db = get_database()
        cursor = db["saved_ideas"].find(
            {"$text": {"$search": query}},
            {"score": {"$meta": "textScore"}},
        ).sort([("score", {"$meta": "textScore"})]).limit(limit)
        return [_serialize(doc) async for doc in cursor]


# ── Schedule Repository ────────────────────────────────────────────────────────

class ScheduleRepository:
    """CRUD for scheduled tasks."""

    @staticmethod
    async def create(task: ScheduledTask) -> str:
        db = get_database()
        result = await db["scheduled_tasks"].insert_one(task.model_dump())
        log.debug("Scheduled task created: %s", str(result.inserted_id))
        return str(result.inserted_id)

    @staticmethod
    async def list_pending(limit: int = 100) -> list[dict]:
        db = get_database()
        cursor = (
            db["scheduled_tasks"]
            .find({"status": TaskStatus.PENDING})
            .sort("run_at", 1)
            .limit(limit)
        )
        return [_serialize(doc) async for doc in cursor]

    @staticmethod
    async def list_all(limit: int = 100) -> list[dict]:
        db = get_database()
        cursor = db["scheduled_tasks"].find().sort("created_at", -1).limit(limit)
        return [_serialize(doc) async for doc in cursor]

    @staticmethod
    async def update_status(
        task_id: str,
        status: TaskStatus,
        result: Optional[str] = None,
        error: Optional[str] = None,
    ) -> bool:
        db = get_database()
        update: dict[str, Any] = {
            "status": status,
            "updated_at": datetime.utcnow(),
        }
        if result is not None:
            update["result"] = result
        if error is not None:
            update["error"] = error
        res = await db["scheduled_tasks"].update_one(
            {"_id": ObjectId(task_id)}, {"$set": update}
        )
        return res.modified_count == 1
