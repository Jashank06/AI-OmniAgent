"""
llm/hf_client.py
────────────────
Async HTTP client for the HuggingFace Inference API.
Sends marketing prompts to the fine-tuned model
(Jashank06/omniagent-llama3-marketing-v2) and returns plain text.

The fine-tuned model expects prompts in the format:
    ### Instruction:
    <instruction>

    ### Input:
    <input>

    ### Response:
"""

from __future__ import annotations

import logging
from typing import Optional

import httpx

from core.config import settings

log = logging.getLogger(__name__)

# HuggingFace Inference API base URL
_HF_API_BASE = "https://router.huggingface.co/hf-inference/models"


class HuggingFaceClient:
    """Async wrapper around the HuggingFace Inference API for text generation."""

    def __init__(self) -> None:
        self._model = settings.hf_marketing_model
        self._token = settings.hf_api_token
        self._url = f"{_HF_API_BASE}/{self._model}"
        self._timeout = 60  # seconds

    # ── Public API ────────────────────────────────────────────────────────────

    async def generate(
        self,
        instruction: str,
        input_text: str = "",
        max_new_tokens: int = 200,
        temperature: float = 0.7,
        repetition_penalty: float = 1.3,
    ) -> str:
        """
        Generate marketing copy from the fine-tuned model.

        Parameters
        ----------
        instruction:
            The marketing task (e.g. "Write a Facebook ad for Email Sender Pro")
        input_text:
            Optional extra context (e.g. target audience, tone)
        max_new_tokens:
            Maximum tokens to generate
        temperature:
            Sampling temperature (0.1 = deterministic, 1.0 = creative)
        repetition_penalty:
            Penalise repeated tokens (>1.0 reduces loops)

        Returns
        -------
        str
            The generated text (Response section only, stripped of prompt).
        """
        from llm.marketing_prompts import build_marketing_prompt

        prompt = build_marketing_prompt(instruction, input_text)

        payload = {
            "inputs": prompt,
            "parameters": {
                "max_new_tokens": max_new_tokens,
                "temperature": temperature,
                "repetition_penalty": repetition_penalty,
                "do_sample": True,
                "return_full_text": False,   # only return newly generated tokens
            },
        }

        headers = {"Authorization": f"Bearer {self._token}"}

        log.debug("HF generate | model=%s | len=%d", self._model, len(prompt))

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            response = await client.post(self._url, json=payload, headers=headers)
            
            # ── Fallback logic ──────────────────────────────────────────
            if response.status_code in (404, 410, 403, 503):
                from llm.ollama_client import ollama_client
                log.warning("HuggingFace API failed (%d). Falling back to local Ollama.", response.status_code)
                return await ollama_client.generate(prompt)
            
            response.raise_for_status()

        data = response.json()

        # HF returns a list: [{"generated_text": "..."}]
        if isinstance(data, list) and data:
            text: str = data[0].get("generated_text", "").strip()
        elif isinstance(data, dict):
            # Model still loading — HF returns {"error": "Loading model ...", "estimated_time": N}
            if "error" in data:
                estimated = data.get("estimated_time", "unknown")
                raise RuntimeError(
                    f"Model is loading. Estimated time: {estimated}s. "
                    "Please retry in a moment."
                )
            text = data.get("generated_text", "").strip()
        else:
            text = ""

        # Strip any trailing ### Instruction/Input prompt bleed
        if "### Instruction:" in text:
            text = text.split("### Instruction:")[0].strip()

        log.debug("HF response | len=%d", len(text))
        return text

    async def health_check(self) -> bool:
        """Return True if the HF model endpoint is reachable and token is valid."""
        if not self._token or self._token == "your_hf_api_token":
            log.warning("HF API token not configured")
            return False
        try:
            headers = {"Authorization": f"Bearer {self._token}"}
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(
                    f"https://huggingface.co/api/models/{self._model}",
                    headers=headers,
                )
                return resp.status_code == 200
        except Exception as exc:  # noqa: BLE001
            log.warning("HF health check failed: %s", exc)
            return False


# Module-level singleton
hf_client = HuggingFaceClient()
