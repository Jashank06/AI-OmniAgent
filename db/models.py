"""
db/models.py
────────────
Pydantic v2 models (schemas) for every MongoDB collection.
These are used for input validation and serialisation throughout the app.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


# ── Helpers ──────────────────────────────────────────────────────────────────

def _now() -> datetime:
    return datetime.utcnow()


# ── Logs ─────────────────────────────────────────────────────────────────────

class LogLevel(str, Enum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class LogEntry(BaseModel):
    """Persisted log record stored in the `logs` collection."""

    level: LogLevel = LogLevel.INFO
    logger: str = "omniagent"
    message: str
    extra: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=_now)


# ── Reminders ────────────────────────────────────────────────────────────────

class Reminder(BaseModel):
    """A scheduled reminder stored in the `reminders` collection."""

    text: str
    remind_at: datetime
    is_done: bool = False
    created_at: datetime = Field(default_factory=_now)
    done_at: Optional[datetime] = None


# ── Saved Ideas ───────────────────────────────────────────────────────────────

class Idea(BaseModel):
    """A saved idea stored in the `saved_ideas` collection."""

    title: str
    content: str
    tags: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=_now)


# ── Scheduled Tasks ───────────────────────────────────────────────────────────

class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


class ScheduledTask(BaseModel):
    """A scheduled agent task stored in the `scheduled_tasks` collection."""

    tool_name: str
    args: dict[str, Any] = Field(default_factory=dict)
    run_at: datetime
    status: TaskStatus = TaskStatus.PENDING
    result: Optional[str] = None
    error: Optional[str] = None
    created_at: datetime = Field(default_factory=_now)
    updated_at: datetime = Field(default_factory=_now)
