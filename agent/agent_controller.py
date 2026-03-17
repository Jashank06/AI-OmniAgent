"""
agent/agent_controller.py
─────────────────────────
Orchestrates the full request lifecycle:
  user input → prompt → LLM → parse → validate → tool → log → response
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from agent.decision_parser import ParseError, parse_decision
from agent.tool_router import route
from db.models import LogEntry, LogLevel
from db.repositories import LogRepository
from llm.ollama_client import ollama_client
from llm.prompt_builder import build_prompt
from llm.hf_client import hf_client

log = logging.getLogger(__name__)


class AgentController:
    """
    High-level agent orchestrator.
    Instantiate once and reuse across requests.
    """

    async def run(self, user_input: str) -> str:
        """
        Process a user command end-to-end.

        Parameters
        ----------
        user_input:
            Raw natural-language string from the user.

        Returns
        -------
        str
            Human-readable result or agent reply.
        """
        log.info("AgentController.run | input=%r", user_input[:120])

        # ── 1. Build prompt ──────────────────────────────────────────
        prompt = build_prompt(user_input)

        # ── 2. Call LLM ──────────────────────────────────────────────
        try:
            raw_response = await ollama_client.generate(prompt)
        except Exception as exc:
            error_msg = f"LLM call failed: {exc}"
            log.error(error_msg, exc_info=True)
            await self._log_to_db(LogLevel.ERROR, error_msg, user_input=user_input)
            return f"❌ Error communicating with Ollama: {exc}"

        # ── 3. Parse decision ────────────────────────────────────────
        try:
            decision = parse_decision(raw_response)
            log.info("DEBUG: Agent parsed decision: %s", decision)
        except ParseError as exc:
            error_msg = f"Failed to parse LLM output: {exc}"
            log.error(error_msg)
            await self._log_to_db(LogLevel.ERROR, error_msg, raw_llm=raw_response[:300])
            return "❌ I couldn't understand my own response. Please try rephrasing."

        # ── 4a. Plain text response (no tool needed) ─────────────────
        if "response" in decision:
            reply: str = decision["response"]
            await self._log_to_db(
                LogLevel.INFO,
                "Agent gave text response",
                user_input=user_input,
                action="text_response",
            )
            return reply

        # ── 4b. Tool action ──────────────────────────────────────────
        tool_name: str = decision["action"]
        args: dict[str, Any] = decision.get("args", {})

        # ── Intercept marketing tasks → fine-tuned HF model ──────────
        if tool_name == "marketing_generate_plan":
            focus = args.get("focus_area", "general marketing")
            instruction = f"Create a 7-day marketing plan for Email Sender Pro. Focus on: {focus}"
            try:
                result = await hf_client.generate(instruction=instruction)
                await self._log_to_db(
                    LogLevel.INFO,
                    "Marketing plan generated via fine-tuned model",
                    user_input=user_input,
                    action=tool_name,
                )
                return result
            except Exception as exc:
                log.warning("HF model failed, falling back to tool router: %s", exc)
                # Fall through to normal tool routing below

        try:
            result = await route(tool_name, args)
        except ValueError as exc:
            error_msg = str(exc)
            log.warning("Tool routing rejected: %s", error_msg)
            await self._log_to_db(
                LogLevel.WARNING, error_msg, tool_name=tool_name, user_input=user_input
            )
            return f"⚠️ {error_msg}"
        except Exception as exc:
            error_msg = f"Tool '{tool_name}' raised an error: {exc}"
            log.error(error_msg, exc_info=True)
            await self._log_to_db(
                LogLevel.ERROR, error_msg, tool_name=tool_name, user_input=user_input
            )
            return f"❌ Tool failed: {exc}"

        # ── 5. Log successful action ────────────────────────────────
        await self._log_to_db(
            LogLevel.INFO,
            "Tool executed successfully",
            tool_name=tool_name,
            user_input=user_input,
            result_preview=str(result)[:200],
        )
        return result

    # ── Marketing helper ──────────────────────────────────────────────────────

    async def run_marketing(self, instruction: str, input_text: str = "") -> str:
        """
        Generate marketing content directly using the fine-tuned HF model.
        Bypasses Ollama entirely — use for the /marketing/generate endpoint.

        Parameters
        ----------
        instruction:
            Marketing task (e.g. "Write a Facebook ad for Email Sender Pro")
        input_text:
            Optional extra context (target audience, tone, etc.)

        Returns
        -------
        str
            Generated marketing copy.
        """
        log.info("run_marketing | instruction=%r", instruction[:80])
        try:
            result = await hf_client.generate(
                instruction=instruction,
                input_text=input_text,
                max_new_tokens=250,
                temperature=0.75,
            )
            await self._log_to_db(
                LogLevel.INFO,
                "Marketing content generated",
                instruction=instruction[:100],
            )
            return result
        except Exception as exc:
            error_msg = f"HF model error: {exc}"
            log.error(error_msg, exc_info=True)
            await self._log_to_db(LogLevel.ERROR, error_msg)
            return f"❌ Could not generate marketing content: {exc}"

    # ── Internal helpers ──────────────────────────────────────────────────────

    @staticmethod
    async def _log_to_db(level: LogLevel, message: str, **extra: Any) -> None:
        """Persist a log entry to MongoDB (fire-and-forget style)."""
        try:
            entry = LogEntry(
                level=level,
                message=message,
                extra={k: str(v) for k, v in extra.items()},
            )
            await LogRepository.insert(entry)
        except Exception as exc:  # noqa: BLE001
            log.error("Failed to persist log to MongoDB: %s", exc)


# Module-level singleton
agent = AgentController()
