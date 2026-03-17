"""
core/logging_config.py
──────────────────────
Structured logging setup.
- Console: human-readable in dev, JSON in prod
- Files: logs/app.log (all), logs/errors.log (ERROR+), logs/actions.log (action events)
Call `setup_logging()` once at application startup.
"""

from __future__ import annotations

import logging
import logging.handlers
import sys
from pathlib import Path

import structlog

from core.config import settings

LOG_DIR = Path(__file__).resolve().parent.parent / "logs"
LOG_DIR.mkdir(exist_ok=True)


def _add_app_info(
    logger: logging.Logger,  # noqa: ARG001
    method_name: str,  # noqa: ARG001
    event_dict: dict,
) -> dict:
    """Inject static fields into every log record."""
    event_dict.setdefault("app", "omniagent")
    event_dict.setdefault("env", settings.app_env)
    return event_dict


def setup_logging() -> None:
    """Configure stdlib logging + structlog processors."""

    # ── stdlib handler: structured JSON to file ──────────────────────
    file_formatter = logging.Formatter(
        '{"time":"%(asctime)s","level":"%(levelname)s","name":"%(name)s","message":"%(message)s"}'
    )

    # All logs → logs/app.log (rotating 10 MB × 5 backups)
    app_handler = logging.handlers.RotatingFileHandler(
        LOG_DIR / "app.log", maxBytes=10_485_760, backupCount=5, encoding="utf-8"
    )
    app_handler.setLevel(logging.DEBUG)
    app_handler.setFormatter(file_formatter)

    # ERROR+ → logs/errors.log
    error_handler = logging.handlers.RotatingFileHandler(
        LOG_DIR / "errors.log", maxBytes=10_485_760, backupCount=5, encoding="utf-8"
    )
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(file_formatter)

    # Action logs (INFO+, named logger "actions") → logs/actions.log
    action_handler = logging.handlers.RotatingFileHandler(
        LOG_DIR / "actions.log", maxBytes=10_485_760, backupCount=5, encoding="utf-8"
    )
    action_handler.setLevel(logging.INFO)
    action_handler.setFormatter(file_formatter)

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.DEBUG if not settings.is_production else logging.INFO)
    console_handler.setFormatter(logging.Formatter("%(levelname)-8s %(name)s | %(message)s"))

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)
    root_logger.addHandler(app_handler)
    root_logger.addHandler(error_handler)
    root_logger.addHandler(console_handler)

    # Dedicated actions logger
    actions_logger = logging.getLogger("actions")
    actions_logger.addHandler(action_handler)
    actions_logger.propagate = True

    # Silence noisy third-party loggers
    for noisy in ("httpx", "pymongo", "apscheduler", "praw", "telegram"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    # ── structlog configuration ──────────────────────────────────────
    shared_processors: list = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        _add_app_info,
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]

    structlog.configure(
        processors=shared_processors
        + [
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.DEBUG),
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """Return a structlog logger bound to the given name."""
    return structlog.get_logger(name)
