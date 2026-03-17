"""
agent/decision_parser.py
────────────────────────
Extracts and validates the JSON decision from raw LLM output.
Handles common issues: markdown fences, leading prose, trailing text.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

log = logging.getLogger(__name__)

# Pattern to find a JSON object anywhere in the text
_JSON_PATTERN = re.compile(r"\{.*?\}", re.DOTALL)


class ParseError(Exception):
    """Raised when the LLM output cannot be parsed into a valid decision."""


def extract_json(raw: str) -> dict[str, Any]:
    """
    Attempt to extract the first valid JSON object from `raw`.

    Strategy:
    1. Try parsing the entire string directly.
    2. Strip markdown code fences and retry.
    3. Use regex to find the outermost {...} block.

    Raises
    ------
    ParseError
        If no valid JSON object is found after all attempts.
    """
    # Attempt 1 – direct parse
    try:
        return json.loads(raw.strip())
    except json.JSONDecodeError:
        pass

    # Attempt 2 – strip markdown fences
    stripped = re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.MULTILINE).strip()
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        pass

    # Attempt 3 – find largest {...} block
    # Walk the string looking for balanced braces
    start = raw.find("{")
    if start != -1:
        depth = 0
        for i, ch in enumerate(raw[start:], start=start):
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    candidate = raw[start : i + 1]
                    try:
                        return json.loads(candidate)
                    except json.JSONDecodeError:
                        break

    raise ParseError(f"No valid JSON found in LLM output. Raw:\n{raw[:200]}")


def parse_decision(raw: str) -> dict[str, Any]:
    """
    Parse the LLM output and return a validated decision dict.

    Valid shapes:
      {"action": "<tool_name>", "args": {...}}
      {"response": "<text>"}

    Returns the dict on success.
    Raises ParseError on invalid shape or missing keys.
    """
    data = extract_json(raw)

    if "action" in data:
        action = data["action"]
        # Move all other keys to args if not already present
        args = data.get("args")
        if not isinstance(args, dict):
            args = {}
            
        # Migrate top-level keys (except action/response/args) into args
        for k, v in data.items():
            if k not in ("action", "response", "args"):
                if k not in args:
                    args[k] = v
        
        data["args"] = args
        log.debug("Decision parsed – action=%s | args keys=%s", action, list(args.keys()))
        return data

    if "response" in data:
        log.debug("Decision parsed – response text (%d chars)", len(str(data["response"])))
        return data

    raise ParseError(
        f"Decision dict has neither 'action' nor 'response' key. Got: {data}"
    )
