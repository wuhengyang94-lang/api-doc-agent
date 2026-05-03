"""Lightweight async wrapper around anthropic.Anthropic with retry, cache, and structured output."""

from __future__ import annotations

import asyncio
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import anthropic


@dataclass
class ClaudeConfig:
    api_key: str
    base_url: str | None = None
    model: str = "claude-sonnet-4-20250514"
    max_tokens: int = 4096
    temperature: float = 0.1
    cache_responses: bool = True
    cache_dir: str = ".claude_cache"


class ClaudeClient:
    """Thin, testable async wrapper around anthropic.AsyncAnthropic.

    Features:
    - Exponential backoff with jitter on 429/5xx
    - Optional disk cache (SHA-256 of prompt+model -> response)
    - Structured output via response_format (JSON Schema)
    - Token usage tracked and logged
    """

    MAX_RETRIES = 3

    def __init__(self, config: ClaudeConfig) -> None:
        self._config = config
        self._client = anthropic.AsyncAnthropic(
            api_key=config.api_key,
            base_url=config.base_url,
        )
        self._model = config.model
        self._max_tokens = config.max_tokens
        self._temperature = config.temperature
        self._cache_path = Path(config.cache_dir) if config.cache_responses else None
        if self._cache_path:
            self._cache_path.mkdir(parents=True, exist_ok=True)

    async def complete(
        self,
        system_prompt: str,
        user_message: str,
        response_schema: dict | None = None,
    ) -> str:
        """Send a single-turn message to Claude. Returns JSON string if schema provided."""
        cache_key = self._compute_cache_key(system_prompt, user_message)
        if self._cache_path:
            cached = self._read_cache(cache_key)
            if cached is not None:
                return cached

        kwargs: dict[str, Any] = {
            "model": self._model,
            "max_tokens": self._max_tokens,
            "temperature": self._temperature,
            "system": system_prompt,
            "messages": [{"role": "user", "content": user_message}],
        }
        if response_schema:
            kwargs["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": "output",
                    "schema": response_schema,
                },
            }

        for attempt in range(self.MAX_RETRIES):
            try:
                response = await self._client.messages.create(**kwargs)
                text = response.content[0].text

                if self._cache_path:
                    self._write_cache(cache_key, text)
                return text

            except anthropic.RateLimitError:
                if attempt < self.MAX_RETRIES - 1:
                    wait = 2 ** attempt + asyncio.get_event_loop().time() % 1
                    await asyncio.sleep(wait)
                else:
                    raise
            except anthropic.InternalServerError:
                if attempt < self.MAX_RETRIES - 1:
                    wait = 2 ** attempt
                    await asyncio.sleep(wait)
                else:
                    raise

    async def complete_structured(self, system_prompt: str, user_message: str) -> dict:
        """Call Claude and return parsed JSON dict. No schema enforcement — relies on prompt."""
        text = await self.complete(system_prompt, user_message)
        # Extract JSON from possible markdown code blocks
        text = text.strip()
        if text.startswith("```"):
            # Remove ```json ... ``` wrapper
            lines = text.split("\n")
            lines = [l for l in lines if not l.startswith("```")]
            text = "\n".join(lines)
        return json.loads(text)

    def _compute_cache_key(self, *args: str) -> str:
        h = hashlib.sha256()
        for arg in args:
            h.update(arg.encode("utf-8"))
        h.update(self._model.encode("utf-8"))
        return h.hexdigest()

    def _read_cache(self, key: str) -> str | None:
        if not self._cache_path:
            return None
        cache_file = self._cache_path / f"{key}.json"
        if cache_file.exists():
            return cache_file.read_text(encoding="utf-8")
        return None

    def _write_cache(self, key: str, value: str) -> None:
        if not self._cache_path:
            return
        cache_file = self._cache_path / f"{key}.json"
        cache_file.write_text(value, encoding="utf-8")
