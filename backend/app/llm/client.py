import json
import urllib.error
import urllib.request
from typing import Any

from app.core.config import settings


class LLMError(Exception):
    """Raised when the local LLM provider cannot return a valid response."""


class OllamaClient:
    """Minimal HTTP client for Ollama /api/generate using stdlib urllib."""

    def __init__(
        self,
        base_url: str = settings.ollama_base_url,
        model: str = settings.ollama_model,
        timeout: float = settings.ollama_timeout,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    def generate_json(
        self,
        system: str | None,
        prompt: str,
        schema: dict[str, Any],
    ) -> str:
        """Send a JSON generation request to Ollama and return raw JSON text."""
        payload: dict[str, Any] = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "format": schema,
        }
        if system:
            payload["system"] = system

        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url=f"{self.base_url}/api/generate",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw_bytes = resp.read()
        except urllib.error.HTTPError as exc:
            raise LLMError(f"Ollama HTTP error: {exc.code}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise LLMError(f"Ollama connection error: {type(exc).__name__}") from exc

        try:
            data = json.loads(raw_bytes.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise LLMError(
                f"Invalid Ollama response JSON: {type(exc).__name__}"
            ) from exc

        content = data.get("response") if isinstance(data, dict) else None
        if not isinstance(content, str) or not content.strip():
            raise LLMError("Ollama returned empty response field")

        return content
