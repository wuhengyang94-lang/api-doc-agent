from __future__ import annotations

from dataclasses import dataclass, field

from .route import RouteTable
from .schema import SchemaInfo


@dataclass
class FullAPISpec:
    """The complete, canonical internal API specification.

    This is the single interchange format between Pipeline, Generator, and Diff modules.
    """

    title: str
    version: str
    description: str = ""
    base_url: str = "http://localhost:8000"
    routes: RouteTable | None = None
    schemas: dict[str, SchemaInfo] = field(default_factory=dict)
    servers: list[dict] = field(default_factory=list)
    security_schemes: dict = field(default_factory=dict)
    tags_metadata: list[dict] = field(default_factory=list)
