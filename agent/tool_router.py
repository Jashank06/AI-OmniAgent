"""
agent/tool_router.py
────────────────────
Maps tool name strings to their async implementations.
Validates tool is whitelisted before dispatch.
"""

from __future__ import annotations

import logging
from typing import Any, Callable, Coroutine

from core.security import is_tool_allowed, sanitise_args

log = logging.getLogger(__name__)

# Type alias for async tool callables
ToolFn = Callable[..., Coroutine[Any, Any, str]]

_REGISTRY: dict[str, ToolFn] = {}


def register(name: str) -> Callable[[ToolFn], ToolFn]:
    """Decorator to register a function as a named tool."""

    def decorator(fn: ToolFn) -> ToolFn:
        _REGISTRY[name] = fn
        log.debug("Tool registered: %s", name)
        return fn

    return decorator


def get_registered_tools() -> list[str]:
    """Return sorted list of registered tool names."""
    return sorted(_REGISTRY.keys())


async def route(tool_name: str, args: dict[str, Any]) -> str:
    """
    Dispatch a tool call by name.

    1. Validate against whitelist.
    2. Sanitise arguments.
    3. Look up and call the registered function.

    Returns a string result or raises ValueError / RuntimeError.
    """
    if not is_tool_allowed(tool_name):
        raise ValueError(f"Tool '{tool_name}' is not in the whitelist.")

    if tool_name not in _REGISTRY:
        raise ValueError(f"Tool '{tool_name}' is whitelisted but not yet implemented.")

    clean_args = sanitise_args(args)
    log.info("Routing tool: %s | args: %s", tool_name, list(clean_args.keys()))

    fn = _REGISTRY[tool_name]
    result: str = await fn(**clean_args)
    return result


# ── Auto-import all tools so their @register decorators fire ─────────────────
def _load_tools() -> None:
    """Import all tool modules to trigger their @register decorators."""
    import tools.reddit_tool          # noqa: F401
    import tools.telegram_tool        # noqa: F401
    import tools.twitter_tool         # noqa: F401
    import tools.linkedin_tool        # noqa: F401
    import tools.facebook_tool        # noqa: F401
    import tools.instagram_tool       # noqa: F401
    import tools.youtube_tool         # noqa: F401
    import tools.reminder_tool        # noqa: F401
    import tools.idea_storage_tool    # noqa: F401
    import tools.marketing_planner    # noqa: F401
    import tools.telegram_marketing   # noqa: F401
    import tools.auto_marketing       # noqa: F401
    import scheduler.scheduler_service # noqa: F401
    log.info("All tools loaded: %s", get_registered_tools())


_load_tools()
