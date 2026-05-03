"""Base agent class with shared Claude call and retry logic."""

from __future__ import annotations

import json

from ..claude.client import ClaudeClient


class BaseAgent:
    """Shared base for all three agents. Handles JSON parsing and error recovery."""

    def __init__(self, client: ClaudeClient) -> None:
        self._client = client

    @staticmethod
    def _format_routes_json(routes: list) -> str:
        """Serialize parsed routes to a compact JSON for Claude input."""
        items = []
        for r in routes:
            item = {
                "function_name": r.function_name,
                "path": r.path,
                "methods": r.methods,
                "docstring": r.docstring,
                "args": r.args,
                "return_type": r.return_type_annotation,
                "type_hints": r.type_hints,
            }
            items.append(item)
        return json.dumps(items, indent=2, ensure_ascii=False)

    @staticmethod
    def _format_models_json(models: list) -> str:
        """Serialize extracted models to JSON for Claude input."""
        items = []
        for m in models:
            item = {
                "name": m.name,
                "base_classes": m.base_classes,
                "docstring": m.docstring,
                "fields": [
                    {
                        "name": f.name,
                        "python_type": f.python_type,
                        "is_required": f.is_required,
                        "default": f.default,
                        "constraints": f.constraints,
                        "description": f.description,
                    }
                    for f in m.fields
                ],
            }
            items.append(item)
        return json.dumps(items, indent=2, ensure_ascii=False)

    @staticmethod
    def _format_diff_changes_json(changes: list) -> str:
        """Serialize diff entries to JSON for Claude input."""
        items = []
        for c in changes:
            items.append(
                {
                    "change_category": c.change_category.value,
                    "endpoint_path": c.endpoint_path,
                    "endpoint_method": c.endpoint_method,
                    "location": c.location,
                    "old_value": c.old_value,
                    "new_value": c.new_value,
                }
            )
        return json.dumps(items, indent=2, ensure_ascii=False)
