"""OpenAI-compatible client for llama.cpp server."""

import json
import logging

import httpx

from code_agent.config import Settings, get_settings

logger = logging.getLogger(__name__)


class LLMClient:
    """Client for llama.cpp OpenAI-compatible chat completions."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self.client = httpx.Client(
            base_url=self.settings.llama_base_url.rstrip("/"),
            timeout=self.settings.request_timeout,
        )

    def chat(self, messages: list[dict[str, str]]) -> str:
        """Send chat messages and return assistant content."""
        payload = {
            "model": self.settings.llm_model,
            "messages": messages,
            "temperature": 0.2,
            "max_tokens": 2048,
        }
        try:
            resp = self.client.post("/v1/chat/completions", json=payload)
            resp.raise_for_status()
        except httpx.ConnectError as exc:
            logger.error(
                "Cannot connect to LLM server at %s", self.settings.llama_base_url
            ).strip()
            raise RuntimeError(
                f"Cannot connect to llama.cpp server at "
                f"{self.settings.llama_base_url}. Ensure the server is running "
                "(e.g. llama-server -m model.gguf)"
            ) from exc
        except httpx.HTTPError as exc:
            logger.error("HTTP error from LLM server: %s", exc)
            raise

        data = resp.json()
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError) as exc:
            logger.error("Unexpected response format: %s", json.dumps(data))
            raise RuntimeError("Unexpected response format from LLM server") from exc

    def close(self):
        self.client.close()
