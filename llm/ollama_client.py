"""
llm/ollama_client.py
────────────────────
Async HTTP client for the Ollama API.
Sends prompts to llama3:8b and returns the raw text response.
"""

from __future__ import annotations

import json
import logging

import httpx

from core.config import settings

log = logging.getLogger(__name__)


class OllamaClient:
    """Thin async wrapper around the Ollama /api/generate endpoint."""

    def __init__(self) -> None:
        self._base_url = settings.ollama_base_url.rstrip("/")
        self._model = settings.ollama_model
        self._timeout = settings.ollama_timeout

    async def generate(self, prompt: str) -> str:
        """
        Send `prompt` to Ollama and return the complete response text.

        Raises
        ------
        httpx.HTTPStatusError
            If the Ollama server returns a non-2xx status.
        httpx.TimeoutException
            If the request exceeds OLLAMA_TIMEOUT seconds.
        """
        url = f"{self._base_url}/api/generate"
        payload = {
            "model": self._model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": 0.2,  # low temperature for predictable JSON output
                "num_predict": 512,
            },
        }

        log.debug("Sending prompt to Ollama (model=%s, length=%d)", self._model, len(prompt))

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            response = await client.post(url, json=payload)
            response.raise_for_status()

        body = response.json()
        text: str = body.get("response", "").strip()
        log.debug("Ollama response received (length=%d)", len(text))
        return text

    async def health_check(self) -> bool:
        """Return True if Ollama is reachable and the model is available."""
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                resp = await client.get(f"{self._base_url}/api/tags")
                resp.raise_for_status()
                tags = resp.json()
                models = [m["name"] for m in tags.get("models", [])]
                return any(self._model.split(":")[0] in m for m in models)
        except Exception as exc:  # noqa: BLE001
            log.warning("Ollama health check failed: %s", exc)
            return False


# Module-level singleton
ollama_client = OllamaClient()
