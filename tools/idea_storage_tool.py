"""
tools/idea_storage_tool.py
──────────────────────────
Idea storage backed by MongoDB.
Registered tools:
  - save_idea(title, content)
  - list_ideas()
"""

from __future__ import annotations

import logging

from agent.tool_router import register
from db.models import Idea
from db.repositories import IdeaRepository

log = logging.getLogger(__name__)


@register("save_idea")
async def save_idea(title: str, content: str) -> str:
    """
    Persist an idea to MongoDB.

    Parameters
    ----------
    title:
        Short idea title.
    content:
        Full idea description.

    Returns
    -------
    str
        Confirmation with the idea ID.
    """
    if not title or not content:
        raise ValueError("title and content are both required.")

    idea = Idea(title=title, content=content)
    doc_id = await IdeaRepository.create(idea)

    log.info("Idea saved: id=%s, title=%r", doc_id, title[:60])
    return f"💡 Idea saved (id={doc_id}): '{title}'"


@register("list_ideas")
async def list_ideas() -> str:
    """
    List all saved ideas from MongoDB.

    Returns
    -------
    str
        Formatted list of ideas.
    """
    ideas = await IdeaRepository.list_all(limit=20)

    if not ideas:
        return "📭 No ideas saved yet."

    lines = ["💡 **Saved Ideas:**"]
    for idea in ideas:
        created = idea.get("created_at", "")
        lines.append(f"  • **{idea.get('title', '?')}** — {idea.get('content', '')[:100]}...")

    return "\n".join(lines)
