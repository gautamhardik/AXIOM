"""Minimal OpenAI-compatible chat client with ordered provider failover.

Providers come from settings (NVIDIA NIM, Groq, OpenRouter, Gemini's OpenAI
endpoint, or any custom base URL). A provider that errors or times out is
skipped for ``COOLDOWN_SECONDS``.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import AsyncIterator
from typing import Any

import httpx

from backend.core.config import LLMProvider, settings

logger = logging.getLogger(__name__)

COOLDOWN_SECONDS = 60.0


class LLMUnavailable(RuntimeError):
    pass


class LLMClient:
    def __init__(self, providers: list[LLMProvider] | None = None, transport: httpx.AsyncBaseTransport | None = None):
        self.providers = providers if providers is not None else settings.llm_providers
        self._cooldown: dict[str, float] = {}
        self._transport = transport
        self.last_provider: str | None = None

    @property
    def enabled(self) -> bool:
        return bool(self.providers)

    def _available(self) -> list[LLMProvider]:
        now = time.monotonic()
        return [p for p in self.providers if self._cooldown.get(p.name, 0) <= now]

    def _trip(self, p: LLMProvider, reason: str) -> None:
        logger.warning("LLM provider %s unavailable (%s); skipping it for %ss", p.name, reason, int(COOLDOWN_SECONDS))
        self._cooldown[p.name] = time.monotonic() + COOLDOWN_SECONDS

    def _client(self, timeout: float) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=httpx.Timeout(timeout, connect=5.0), transport=self._transport)

    @staticmethod
    def _headers(p: LLMProvider) -> dict[str, str]:
        h = {"Content-Type": "application/json"}
        if p.api_key:
            h["Authorization"] = f"Bearer {p.api_key}"
        if p.name == "openrouter":
            h["X-Title"] = "AXIOM"
        return h

    async def complete(
        self, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None, temperature: float = 0.0, max_tokens: int = 700
    ) -> dict[str, Any]:
        """Return the first choice's message from the first provider that answers."""
        errors = []
        for p in self._available():
            body: dict[str, Any] = {"model": p.model, "messages": messages, "temperature": temperature, "max_tokens": max_tokens}
            if tools:
                body["tools"] = tools
                body["tool_choice"] = "auto"
            try:
                async with self._client(settings.LLM_TIMEOUT_SECONDS) as c:
                    r = await c.post(f"{p.base_url}/chat/completions", headers=self._headers(p), json=body)
                if r.status_code != 200:
                    if r.status_code == 429 or r.status_code >= 500:
                        self._trip(p, f"HTTP {r.status_code}")
                    errors.append(f"{p.name}: HTTP {r.status_code}")
                    continue
                data = r.json()
                choices = data.get("choices") if isinstance(data, dict) else None
                msg = (choices[0].get("message") if choices and isinstance(choices[0], dict) else None) or {}
                if not isinstance(msg, dict):
                    msg = {}
                self.last_provider = p.name
                return msg
            except (httpx.HTTPError, ValueError) as e:
                self._trip(p, type(e).__name__)
                errors.append(f"{p.name}: {type(e).__name__}")
        raise LLMUnavailable("; ".join(errors) or "no provider configured")

    async def stream(self, messages: list[dict[str, Any]], temperature: float = 0.2, max_tokens: int = 600) -> AsyncIterator[str]:
        """Stream text deltas from the first provider that starts answering."""
        errors = []
        for p in self._available():
            body = {"model": p.model, "messages": messages, "temperature": temperature, "max_tokens": max_tokens, "stream": True}
            started = False
            try:
                async with self._client(settings.LLM_TIMEOUT_SECONDS) as c:
                    async with c.stream("POST", f"{p.base_url}/chat/completions", headers=self._headers(p), json=body) as r:
                        if r.status_code != 200:
                            if r.status_code == 429 or r.status_code >= 500:
                                self._trip(p, f"HTTP {r.status_code}")
                            errors.append(f"{p.name}: HTTP {r.status_code}")
                            continue
                        async for line in r.aiter_lines():
                            if not line.startswith("data:"):
                                continue
                            data = line[5:].strip()
                            if data == "[DONE]":
                                break
                            try:
                                delta = json.loads(data)["choices"][0].get("delta", {}).get("content")
                            except (ValueError, KeyError, IndexError):
                                continue
                            if delta:
                                started = True
                                self.last_provider = p.name
                                yield delta
                if started:
                    return
            except httpx.HTTPError as e:
                self._trip(p, type(e).__name__)
                errors.append(f"{p.name}: {type(e).__name__}")
                if started:
                    raise LLMUnavailable(f"{p.name} stream interrupted") from e
        raise LLMUnavailable("; ".join(errors) or "no provider configured")


llm = LLMClient()
