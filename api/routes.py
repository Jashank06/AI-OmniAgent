"""
api/routes.py
─────────────
FastAPI route definitions for the OmniAgent API.

Endpoints:
    POST /command   – Send a natural language command to the agent
    POST /schedule  – Schedule a future tool execution
    GET  /logs      – Retrieve recent logs
    GET  /health    – Healthcheck (Ollama + MongoDB)
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from agent.agent_controller import agent
from db.repositories import LogRepository, ScheduleRepository
from llm.ollama_client import ollama_client
from llm.hf_client import hf_client
from scheduler.scheduler_service import schedule_tool

log = logging.getLogger(__name__)
router = APIRouter()


# ── Request / Response Models ─────────────────────────────────────────────────

class CommandRequest(BaseModel):
    command: str = Field(..., min_length=1, max_length=2000, description="Natural language command")


class CommandResponse(BaseModel):
    result: str
    command: str


class ScheduleRequest(BaseModel):
    tool_name: str = Field(..., description="Whitelisted tool name")
    args: dict[str, Any] = Field(default_factory=dict, description="Tool arguments")
    run_at: datetime = Field(..., description="UTC datetime when to execute the tool")


class ScheduleResponse(BaseModel):
    task_id: str
    tool_name: str
    run_at: str
    message: str


class HealthResponse(BaseModel):
    status: str
    ollama: str
    hf_model: str
    mongo: str
    timestamp: str


class MarketingRequest(BaseModel):
    instruction: str = Field(..., min_length=5, max_length=1000, description="Marketing task")
    input: str = Field(default="", max_length=500, description="Optional extra context")


class MarketingResponse(BaseModel):
    result: str
    instruction: str


# ── Routes ───────────────────────────────────────────────────────────────────

@router.post("/command", response_model=CommandResponse, summary="Send a command to the agent")
async def command(request: Request, body: CommandRequest) -> CommandResponse:
    """
    Process a natural language command through the AI agent.
    The agent will decide whether to call a tool or respond conversationally.
    """
    # Rate limiting via slowapi (applied in main.py middleware)
    log.info("POST /command | command=%r", body.command[:80])
    result = await agent.run(body.command)
    return CommandResponse(result=result, command=body.command)


@router.post("/schedule", response_model=ScheduleResponse, summary="Schedule a future tool execution")
async def schedule(request: Request, body: ScheduleRequest) -> ScheduleResponse:
    """
    Schedule a whitelisted tool to run at a specific UTC datetime.
    """
    from core.security import is_tool_allowed
    if not is_tool_allowed(body.tool_name):
        raise HTTPException(status_code=400, detail=f"Tool '{body.tool_name}' is not allowed.")

    from datetime import timezone
    if body.run_at <= datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="run_at must be in the future.")

    log.info("POST /schedule | tool=%s, run_at=%s", body.tool_name, body.run_at.isoformat())

    task_id = await schedule_tool(
        tool_name=body.tool_name,
        args=body.args,
        run_at=body.run_at,
    )
    return ScheduleResponse(
        task_id=task_id,
        tool_name=body.tool_name,
        run_at=body.run_at.isoformat(),
        message=f"✅ Task scheduled for {body.run_at.isoformat()} UTC",
    )


@router.get("/logs", summary="Retrieve recent agent logs")
async def get_logs(
    limit: int = 50,
    level: Optional[str] = None,
) -> dict:
    """
    Return recent log entries from MongoDB.
    Optionally filter by level: DEBUG, INFO, WARNING, ERROR, CRITICAL.
    """
    logs = await LogRepository.find_recent(limit=limit, level=level)
    return {"count": len(logs), "logs": logs}


@router.post("/marketing/generate", response_model=MarketingResponse, summary="Generate marketing content via fine-tuned model")
async def marketing_generate(body: MarketingRequest) -> MarketingResponse:
    """
    Generate marketing copy (ads, emails, taglines, etc.) using the
    fine-tuned Llama-3 model trained on marketing & sales data.
    Bypasses Ollama — calls HuggingFace Inference API directly.
    """
    log.info("POST /marketing/generate | instruction=%r", body.instruction[:80])
    result = await agent.run_marketing(
        instruction=body.instruction,
        input_text=body.input,
    )
    return MarketingResponse(result=result, instruction=body.instruction)


@router.get("/health", response_model=HealthResponse, summary="Health check")
async def health() -> HealthResponse:
    """
    Check connectivity to Ollama, HuggingFace, and MongoDB.
    Returns 200 if the server is up (individual component status in payload).
    """
    import asyncio
    ollama_ok, hf_ok = await asyncio.gather(
        ollama_client.health_check(),
        hf_client.health_check(),
    )

    try:
        from db.mongo import get_database
        await get_database().command("ping")
        mongo_status = "connected"
    except Exception:
        mongo_status = "unreachable"

    return HealthResponse(
        status="ok",
        ollama="reachable" if ollama_ok else "unreachable",
        hf_model="reachable" if hf_ok else "unreachable (check HF_API_TOKEN)",
        mongo=mongo_status,
        timestamp=datetime.utcnow().isoformat() + "Z",
    )
