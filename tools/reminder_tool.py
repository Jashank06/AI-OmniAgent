"""
tools/reminder_tool.py
──────────────────────
Reminder management backed by MongoDB.
Registered tools:
  - save_reminder(text, remind_at)
  - list_reminders()
"""

from __future__ import annotations

import logging
from datetime import datetime

from dateutil import parser as dateutil_parser

from agent.tool_router import register
from db.models import Reminder
from db.repositories import ReminderRepository

log = logging.getLogger(__name__)


@register("save_reminder")
async def save_reminder(text: str, remind_at: str) -> str:
    """
    Save a reminder to MongoDB.

    Parameters
    ----------
    text:
        Reminder description.
    remind_at:
        ISO 8601 datetime string (e.g. "2025-06-01T17:00:00").
        Natural-language dates like "tomorrow at 5pm" are also supported
        via python-dateutil.

    Returns
    -------
    str
        Confirmation with the reminder ID.
    """
    if not text or not remind_at:
        raise ValueError("text and remind_at are both required.")

    # Parse datetime flexibly
    try:
        due: datetime = dateutil_parser.parse(remind_at)
    except (ValueError, OverflowError) as exc:
        raise ValueError(f"Cannot parse remind_at='{remind_at}': {exc}") from exc

    reminder = Reminder(text=text, remind_at=due)
    doc_id = await ReminderRepository.create(reminder)

    log.info("Reminder saved: id=%s, due=%s, text=%r", doc_id, due.isoformat(), text[:60])
    return f"✅ Reminder saved (id={doc_id}). I'll remind you: '{text}' at {due.strftime('%Y-%m-%d %H:%M UTC')}"


@register("list_reminders")
async def list_reminders() -> str:
    """
    List all pending reminders from MongoDB.

    Returns
    -------
    str
        Formatted list of pending reminders.
    """
    reminders = await ReminderRepository.list_all(limit=20)

    if not reminders:
        return "📭 No reminders found."

    lines = ["📋 **Reminders:**"]
    for r in reminders:
        status = "✅ Done" if r.get("is_done") else "⏳ Pending"
        due = r.get("remind_at", "unknown")
        lines.append(f"  • [{status}] {r.get('text', '?')} — due: {due}")

    return "\n".join(lines)
