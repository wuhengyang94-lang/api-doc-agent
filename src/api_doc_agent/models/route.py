from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ParamInfo:
    """A single parameter (path, query, header, cookie, body)."""

    name: str
    location: str  # "path" | "query" | "header" | "cookie" | "body"
    python_type: str  # "str", "int", "Optional[int]", etc.
    json_type: str  # "string", "integer", "number", "boolean", "array", "object"
    required: bool
    default: Any | None = None
    description: str | None = None
    constraints: dict = field(default_factory=dict)
    example: Any | None = None
    format: str | None = None
    enum_values: list[Any] | None = None


@dataclass
class RouteInfo:
    """Complete information about a single API endpoint."""

    path: str
    method: str  # GET, POST, PUT, DELETE, PATCH, OPTIONS, HEAD
    function_name: str
    module: str
    docstring_raw: str | None = None
    description: str | None = None
    summary: str | None = None
    path_params: list[ParamInfo] = field(default_factory=list)
    query_params: list[ParamInfo] = field(default_factory=list)
    header_params: list[ParamInfo] = field(default_factory=list)
    cookie_params: list[ParamInfo] = field(default_factory=list)
    request_body_schema: str | None = None  # ref -> schemas dict key
    response_schema: str | None = None  # ref -> schemas dict key
    error_schemas: dict[str, str] = field(default_factory=dict)  # status_code -> schema ref
    auth_required: bool = False
    deprecated: bool = False
    tags: list[str] = field(default_factory=list)
    source_file: str = ""
    source_line: int = 0


@dataclass
class RouteTable:
    """Collection of parsed routes with framework metadata."""

    routes: list[RouteInfo]
    framework: str = "auto"  # "flask" | "fastapi" | "auto"
