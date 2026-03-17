"""
tools/marketing_planner.py
─────────────────────────
Tool to generate and automate marketing campaigns for OmniAgent users.
"""

import logging
from typing import Optional

from agent.tool_router import register
from llm.ollama_client import ollama_client
from llm.marketing_prompts import MARKETING_SYSTEM_PROMPT, PLANNING_PROMPT_TEMPLATE

log = logging.getLogger(__name__)


@register("marketing_generate_plan")
async def generate_marketing_plan(focus_area: str = "general awareness", **kwargs) -> str:
    """
    Generate a 7-day marketing plan for 'Email Sender Pro' using AI.
    
    Parameters
    ----------
    focus_area:
        The specific angle for the campaign (e.g., 'Gmail limits', 'Privacy', 'Bulk updates').
    **kwargs:
        Ignores extra arguments like 'run_at' sometimes sent by the LLM.
        
    Returns
    -------
    str
        The AI-generated 7-day marketing strategist report.
    """
    log.info("Generating marketing plan for focus: %s", focus_area)
    
    prompt = PLANNING_PROMPT_TEMPLATE.format(focus_area=focus_area)
    
    full_prompt = f"{MARKETING_SYSTEM_PROMPT}\n\nUser Request: {prompt}"
    
    try:
        plan = await ollama_client.generate(full_prompt)
        log.info("Marketing plan generated successfully.")
        return plan
    except Exception as exc:
        log.error("Failed to generate marketing plan: %s", exc)
        return f"❌ Error generating marketing plan: {exc}"
