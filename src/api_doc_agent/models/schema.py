from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class FieldInfo:
    """A single field in a request/response model."""

    name: str
    python_type: str
    json_type: str  # "string", "integer", "number", "boolean", "array", "object"
    required: bool
    default: Any | None = None
    constraints: dict = field(default_factory=dict)
    description: str | None = None
    example: Any | None = None
    format: str | None = None  # "email", "uuid", "date-time", "uri", etc.
    enum_values: list[Any] | None = None
    nested_schema_ref: str | None = None  # ref to another SchemaInfo for nested objects/arrays
    items_type: str | None = None  # for arrays: the json_type of items


@dataclass
class SchemaInfo:
    """Complete schema definition for a request or response model."""

    name: str  # "UserResponse", "CreateUserRequest"
    type: str  # "object" (or "array" for list models)
    fields: list[FieldInfo]
    description: str | None = None
    example: dict | None = None
    source_file: str = ""
    source_line: int = 0
