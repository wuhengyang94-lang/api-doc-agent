"""Shared test fixtures and mock Claude client."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def fixtures_dir():
    return FIXTURES_DIR


@pytest.fixture
def fastapi_sample():
    return FIXTURES_DIR / "fastapi_sample.py"


@pytest.fixture
def flask_sample():
    return FIXTURES_DIR / "flask_sample.py"


@pytest.fixture
def pydantic_models():
    return FIXTURES_DIR / "pydantic_models.py"


@pytest.fixture
def mock_claude_client():
    """Mock ClaudeClient that returns predefined JSON responses."""
    client = AsyncMock()

    async def mock_complete(system_prompt, user_message):
        return json.dumps({
            "routes": [],
            "schemas": {},
            "route_schemas": [],
            "changes": [],
            "summary": "Mock summary",
            "impact_level": "low",
        })

    client.complete = mock_complete
    client.complete_structured = AsyncMock(return_value={
        "routes": [],
        "schemas": {},
        "route_schemas": [],
        "changes": [],
        "summary": "Mock summary",
        "impact_level": "low",
    })
    return client
