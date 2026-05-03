from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class ChangeCategory(str, Enum):
    ADDED = "added"
    REMOVED = "removed"
    BREAKING = "breaking"
    NON_BREAKING = "non_breaking"
    DEPRECATION = "deprecation"


class ImpactLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


@dataclass
class DiffEntry:
    """A single detected change between two API specs."""

    change_category: ChangeCategory
    endpoint_path: str
    endpoint_method: str
    location: str  # e.g., "path", "query_param.page", "request_body.field.email"
    old_value: Any | None = None
    new_value: Any | None = None
    description: str | None = None
    migration_note: str | None = None


@dataclass
class DiffReport:
    """Complete diff analysis result."""

    generated_spec_title: str
    existing_spec_title: str | None = None  # None when comparing against empty
    changes: list[DiffEntry] = field(default_factory=list)
    summary: str = ""
    impact_level: ImpactLevel = ImpactLevel.LOW
    generated_at: str = ""
