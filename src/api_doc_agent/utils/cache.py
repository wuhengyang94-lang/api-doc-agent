"""Simple disk cache for Claude responses to avoid redundant API calls."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


class ResponseCache:
    """Disk-based cache keyed by SHA-256 hash of (prompt + model)."""

    def __init__(self, cache_dir: str | Path) -> None:
        self._dir = Path(cache_dir)
        self._dir.mkdir(parents=True, exist_ok=True)

    def get(self, key: str) -> dict | None:
        cache_file = self._dir / f"{key}.json"
        if cache_file.exists():
            try:
                return json.loads(cache_file.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                return None
        return None

    def set(self, key: str, value: Any) -> None:
        cache_file = self._dir / f"{key}.json"
        cache_file.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")

    def clear(self) -> None:
        for f in self._dir.glob("*.json"):
            f.unlink()

    @staticmethod
    def compute_key(*inputs: str) -> str:
        h = hashlib.sha256()
        for inp in inputs:
            h.update(inp.encode("utf-8"))
        return h.hexdigest()
