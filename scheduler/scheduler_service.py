"""
scheduler/scheduler_service.py
───────────────────────────────
APScheduler-based task scheduler.
Loads pending tasks from MongoDB on startup and re-schedules them.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any, Optional

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger

from agent.tool_router import register
from core.config import settings
from db.models import ScheduledTask, TaskStatus
from db.repositories import ReminderRepository, ScheduleRepository

log = logging.getLogger(__name__)

_scheduler = AsyncIOScheduler(timezone="UTC")


# ── Scheduled job implementations ───────────────────────────────────────────

async def _execute_scheduled_task(task_id: str, tool_name: str, args: dict[str, Any]) -> None:
    """Job callback: run a stored task and update its status in MongoDB."""
    from agent.tool_router import route  # deferred to avoid circular import

    log.info("Running scheduled task %s (tool=%s)", task_id, tool_name)
    await ScheduleRepository.update_status(task_id, TaskStatus.RUNNING)

    try:
        result = await route(tool_name, args)
        await ScheduleRepository.update_status(task_id, TaskStatus.DONE, result=result)
        log.info("Scheduled task %s completed: %s", task_id, result[:80])
    except Exception as exc:  # noqa: BLE001
        await ScheduleRepository.update_status(
            task_id, TaskStatus.FAILED, error=str(exc)
        )
        log.error("Scheduled task %s failed: %s", task_id, exc, exc_info=True)


async def _check_due_reminders() -> None:
    """Periodic job: find due reminders and send Telegram notifications."""
    from agent.tool_router import route  # deferred

    due = await ReminderRepository.list_due()
    if not due:
        return

    for reminder in due:
        rid = str(reminder.get("_id", ""))
        text = reminder.get("text", "Reminder!")
        log.info("Firing reminder %s: %s", rid, text)

        default_chat = settings.telegram_default_chat_id
        if default_chat:
            try:
                await route(
                    "telegram_send_message",
                    {"chat_id": default_chat, "text": f"⏰ Reminder: {text}"},
                )
            except Exception as exc:  # noqa: BLE001
                log.error("Failed to send reminder via Telegram: %s", exc)

        if rid:
            await ReminderRepository.mark_done(rid)


async def _daily_summary() -> None:
    """Daily summary job: list pending reminders and send via Telegram."""
    from agent.tool_router import route  # deferred

    reminders = await ReminderRepository.list_all(limit=10)
    lines = [f"📋 **Daily Summary** — {datetime.utcnow().strftime('%Y-%m-%d')}"]

    if reminders:
        pending = [r for r in reminders if not r.get("is_done")]
        lines.append(f"⏳ Pending reminders: {len(pending)}")
        for r in pending[:5]:
            lines.append(f"  • {r.get('text', '?')}")
    else:
        lines.append("No pending reminders.")

    summary_text = "\n".join(lines)
    log.info("Daily summary prepared (%d chars)", len(summary_text))

    default_chat = settings.telegram_default_chat_id
    if default_chat:
        try:
            await route(
                "telegram_send_message",
                {"chat_id": default_chat, "text": summary_text},
            )
        except Exception as exc:  # noqa: BLE001
            log.error("Failed to send daily summary via Telegram: %s", exc)


# ── Public API ───────────────────────────────────────────────────────────────

@register("schedule_post")
async def schedule_tool(tool_name: str, run_at: str | datetime, args: Optional[dict[str, Any]] = None, **kwargs) -> str:
    """
    Persist and schedule a one-off tool execution.

    Parameters
    ----------
    tool_name:
        Registered tool name.
    run_at:
        ISO 8601 string or datetime object.
    args:
        Tool arguments dict.
    **kwargs:
        Other flattened arguments intended for the target tool.
    """
    final_args = args or {}
    # If LLM flattened args into kwargs, move them in (excluding internal names if any)
    for k, v in kwargs.items():
        if k not in final_args:
            final_args[k] = v
    if isinstance(run_at, str):
        try:
            # Handle possible 'Z' or offset
            dt = datetime.fromisoformat(run_at.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError(f"Invalid timestamp format: {run_at}. Use ISO 8601.") from exc
    else:
        dt = run_at

    task = ScheduledTask(tool_name=tool_name, args=final_args, run_at=dt)
    task_id = await ScheduleRepository.create(task)

    _scheduler.add_job(
        _execute_scheduled_task,
        trigger=DateTrigger(run_date=dt),
        args=[task_id, tool_name, final_args],
        id=f"task_{task_id}",
        replace_existing=True,
        misfire_grace_time=300,
    )
    # Type narrowing to satisfy linter for .isoformat() call
    final_dt = dt if isinstance(dt, datetime) else datetime.fromisoformat(str(dt).replace("Z", "+00:00"))
    dt_str = final_dt.isoformat()

    log.info("Scheduled task %s (tool=%s) at %s", task_id, tool_name, dt_str)
    return f"📅 Task scheduled! ID: {task_id}. Execution at: {dt_str}"


async def restore_pending_tasks() -> None:
    """Re-schedule any tasks that are still PENDING in MongoDB (e.g. after restart)."""
    from datetime import timezone
    pending = await ScheduleRepository.list_pending()
    now = datetime.now(timezone.utc)
    restored = 0

    for task in pending:
        task_id = str(task["_id"])
        run_at_raw = task.get("run_at")

        if isinstance(run_at_raw, str):
            run_at = datetime.fromisoformat(run_at_raw.replace("Z", "+00:00"))
        elif isinstance(run_at_raw, datetime):
            # Ensure it has tzinfo for comparison
            run_at = run_at_raw if run_at_raw.tzinfo else run_at_raw.replace(tzinfo=timezone.utc)
        else:
            continue

        # If the task was due in the past, run it immediately
        effective_run_at = run_at if run_at > now else now

        _scheduler.add_job(
            _execute_scheduled_task,
            trigger=DateTrigger(run_date=effective_run_at),
            args=[task_id, task.get("tool_name", ""), task.get("args", {})],
            id=f"task_{task_id}",
            replace_existing=True,
            misfire_grace_time=300,
        )
        restored += 1

    if restored:
        log.info("Restored %d pending scheduled task(s) from MongoDB", restored)


def start_scheduler() -> None:
    """
    Start the APScheduler and register background jobs.
    Call once at application startup.
    """
    if _scheduler.running:
        log.warning("Scheduler already running.")
        return

    # Check due reminders every 5 minutes
    _scheduler.add_job(
        _check_due_reminders,
        trigger=CronTrigger(minute="*/5"),
        id="check_reminders",
        replace_existing=True,
    )

    # Daily summary at 08:00 UTC
    _scheduler.add_job(
        _daily_summary,
        trigger=CronTrigger(hour=8, minute=0),
        id="daily_summary",
        replace_existing=True,
    )

    _scheduler.start()
    log.info("APScheduler started with jobs: %s", [j.id for j in _scheduler.get_jobs()])


def stop_scheduler() -> None:
    """Stop the scheduler gracefully."""
    if _scheduler.running:
        _scheduler.shutdown(wait=False)
        log.info("APScheduler stopped")
