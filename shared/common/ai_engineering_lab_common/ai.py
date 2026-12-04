"""Small OpenAI-compatible provider adapter with explicit unavailable states."""

from __future__ import annotations

import json
import os
from typing import Any

import httpx


class AIUnavailable(RuntimeError):
    """Raised when an optional model provider has not been configured."""


class AIProviderError(RuntimeError):
    """Raised when a configured provider returns an error or invalid response."""


class AIProvider:
    """OpenAI-compatible chat and embeddings adapter, configurable by environment."""

    def __init__(self, *, api_key: str | None = None, base_url: str | None = None,
                 model: str | None = None, embedding_model: str | None = None,
                 timeout_seconds: float = 30) -> None:
        self.api_key = api_key if api_key is not None else os.getenv("LLM_API_KEY", "")
        self.base_url = (base_url or os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
        self.model = model or os.getenv("LLM_MODEL", "gpt-4o-mini")
        self.embedding_model = embedding_model or os.getenv("LLM_EMBEDDING_MODEL", "text-embedding-3-small")
        self.timeout_seconds = timeout_seconds

    @property
    def configured(self) -> bool:
        return bool(self.api_key.strip())

    def _post(self, endpoint: str, payload: dict[str, Any]) -> dict[str, Any]:
        if not self.configured:
            raise AIUnavailable("LLM_API_KEY is not configured; no model call was made.")
        try:
            response = httpx.post(
                f"{self.base_url}/{endpoint}", json=payload,
                headers={"Authorization": f"Bearer {self.api_key}"},
                timeout=self.timeout_seconds,
            )
            response.raise_for_status()
            value = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise AIProviderError(f"AI provider request failed: {exc}") from exc
        if not isinstance(value, dict):
            raise AIProviderError("AI provider returned an unexpected response.")
        return value

    def chat(self, system: str, user: str, *, json_mode: bool = False) -> str:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "temperature": 0.2,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        result = self._post("chat/completions", payload)
        try:
            content = result["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise AIProviderError("AI provider response did not contain a chat message.") from exc
        if not isinstance(content, str) or not content.strip():
            raise AIProviderError("AI provider returned an empty chat message.")
        return content.strip()

    def chat_json(self, system: str, user: str) -> dict[str, Any]:
        """Request and validate one top-level JSON object from the provider."""
        content = self.chat(system, user, json_mode=True)
        try:
            value = json.loads(content)
        except json.JSONDecodeError as exc:
            raise AIProviderError("AI provider returned invalid JSON.") from exc
        if not isinstance(value, dict):
            raise AIProviderError("AI provider JSON response must be an object.")
        return value

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        result = self._post("embeddings", {"model": self.embedding_model, "input": texts})
        try:
            data = sorted(result["data"], key=lambda item: item["index"])
            vectors = [item["embedding"] for item in data]
        except (KeyError, TypeError) as exc:
            raise AIProviderError("AI provider response did not contain embeddings.") from exc
        if len(vectors) != len(texts) or any(not isinstance(v, list) for v in vectors):
            raise AIProviderError("AI provider returned an invalid embedding set.")
        return vectors

