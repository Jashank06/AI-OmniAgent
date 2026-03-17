"""
api/main.py
───────────
FastAPI application entry point.
Handles startup/shutdown lifecycle and middleware setup.
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address

from api.routes import router
from core.config import settings
from core.logging_config import setup_logging
from db.mongo import close_db, init_db
from scheduler.scheduler_service import restore_pending_tasks, start_scheduler, stop_scheduler

# ── Logging must be the very first thing ──────────────────────────────────────
setup_logging()
log = logging.getLogger(__name__)

# ── Rate limiter ──────────────────────────────────────────────────────────────
limiter = Limiter(key_func=get_remote_address)

# ── App factory ───────────────────────────────────────────────────────────────
app = FastAPI(
    title="OmniAgent",
    description="Local-first personal AI agent powered by llama3:8b + Ollama",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# Attach rate limiter
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

# CORS (localhost only – tighten for production)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include all API routes
app.include_router(router)


# ── Lifecycle events ──────────────────────────────────────────────────────────

@app.on_event("startup")
async def on_startup() -> None:
    """
    Application startup:
    1. Connect to MongoDB and create indexes.
    2. Restore pending scheduled tasks from DB.
    3. Start APScheduler.
    """
    log.info("=== OmniAgent starting up (env=%s) ===", settings.app_env)
    await init_db()
    await restore_pending_tasks()
    start_scheduler()
    log.info("=== OmniAgent ready ===")


@app.on_event("shutdown")
async def on_shutdown() -> None:
    """
    Application shutdown:
    1. Stop APScheduler gracefully.
    2. Close MongoDB connection.
    """
    log.info("=== OmniAgent shutting down ===")
    stop_scheduler()
    await close_db()
    log.info("=== OmniAgent stopped ===")


# ── Global exception handler ──────────────────────────────────────────────────

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    log.error("Unhandled exception on %s: %s", request.url.path, exc, exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error", "detail": str(exc)},
    )


# ── Dev runner ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "api.main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=settings.app_env == "development",
        log_level="info",
    )
