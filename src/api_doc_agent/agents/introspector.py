"""Agent 1: Code Introspector — enriches raw parsed routes with descriptions and tags."""

from __future__ import annotations

from ..models.route import RouteInfo, ParamInfo, RouteTable
from ..claude.client import ClaudeClient
from ..claude.prompts import INTROSPECTOR_PROMPT
from ..parser.core import ASTWalker
from ..parser.docstrings import parse_docstring
from .base import BaseAgent

AVAILABLE_TAGS = [
    "users", "auth", "admin", "search", "products", "orders",
    "notifications", "files", "settings", "analytics", "payments",
    "messages", "reports", "health", "metrics", "webhooks",
    "deprecated", "internal", "public", "private",
]


class IntrospectorAgent(BaseAgent):
    """Enriches ParsedRoute objects with Claude-generated descriptions and tags.

    Local (no Claude):
    - Docstring parsing into structured form
    - Path parameter extraction
    - Basic type mapping

    Claude:
    - Endpoint descriptions (1-2 sentences)
    - Tag suggestions
    - Deprecation detection
    """

    def __init__(self, client: ClaudeClient) -> None:
        super().__init__(client)

    async def introspect(
        self, parsed_routes: list, framework: str = "auto", use_claude: bool = True
    ) -> RouteTable:
        """Enrich parsed routes with descriptions and metadata."""
        route_infos = []

        # Phase 1: Local enrichment (always runs)
        for pr in parsed_routes:
            doc = parse_docstring(pr.docstring)
            path_params, query_params = self._extract_params(pr)

            # Detect auth from decorators or context
            auth_required = self._detect_auth(pr)

            route_infos.append(
                RouteInfo(
                    path=pr.path,
                    method=pr.methods[0],
                    function_name=pr.function_name,
                    module=pr.module or "",
                    docstring_raw=pr.docstring,
                    description=doc.short_description or None,
                    summary=None,
                    path_params=path_params,
                    query_params=query_params,
                    header_params=[],
                    cookie_params=[],
                    request_body_schema=None,
                    response_schema=None,
                    auth_required=auth_required,
                    deprecated=doc.deprecated,
                    tags=[],
                    source_file=pr.source_file,
                    source_line=pr.source_line,
                )
            )

        # Phase 2: Claude enrichment
        if use_claude and route_infos:
            try:
                route_infos = await self._enrich_with_claude(route_infos, framework)
            except Exception:
                pass  # Graceful fallback: use local-only results

        return RouteTable(routes=route_infos, framework=framework)

    def _extract_params(self, pr) -> tuple[list[ParamInfo], list[ParamInfo]]:
        """Extract path and query params from parsed route."""
        import re
        path_params = []
        query_params = []

        # Path params from Flask pattern: <type:name> or <name>
        for match in re.finditer(r"<(?:(\w+):)?(\w+)>", pr.path):
            ptype = match.group(1) or "string"
            pname = match.group(2)
            json_type = ASTWalker.python_type_to_json(ptype)
            path_params.append(
                ParamInfo(
                    name=pname,
                    location="path",
                    python_type=ptype,
                    json_type=json_type,
                    required=True,
                )
            )

        # Path params from FastAPI pattern: {name}
        for match in re.finditer(r"\{(\w+)\}", pr.path):
            pname = match.group(1)
            py_type = pr.type_hints.get(pname, "str")
            json_type = ASTWalker.python_type_to_json(py_type)
            if not any(p.name == pname for p in path_params):
                path_params.append(
                    ParamInfo(
                        name=pname,
                        location="path",
                        python_type=py_type,
                        json_type=json_type,
                        required=True,
                    )
                )

        # Query params: function args not in path
        path_names = {p.name for p in path_params}
        for arg in pr.args or []:
            if arg in ("self", "cls", "request"):
                continue
            if arg in path_names:
                continue
            py_type = (pr.type_hints or {}).get(arg, "str")
            json_type = ASTWalker.python_type_to_json(py_type)
            required = not py_type.startswith("Optional")
            query_params.append(
                ParamInfo(
                    name=arg,
                    location="query",
                    python_type=py_type,
                    json_type=json_type,
                    required=required,
                )
            )

        return path_params, query_params

    def _detect_auth(self, pr) -> bool:
        """Heuristic auth detection."""
        auth_keywords = (
            "login", "auth", "token", "jwt", "oauth", "bearer",
            "current_user", "authenticated", "permission", "role",
        )
        combined = f"{pr.function_name} {pr.path} {pr.docstring or ''}".lower()
        return any(kw in combined for kw in auth_keywords)

    async def _enrich_with_claude(
        self, route_infos: list[RouteInfo], framework: str
    ) -> list[RouteInfo]:
        """Call Claude to enrich routes with descriptions and tags."""
        # Build minimal input for Claude
        items = [
            {
                "function_name": r.function_name,
                "path": r.path,
                "method": r.method,
                "docstring": r.docstring_raw,
            }
            for r in route_infos
        ]

        prompt = INTROSPECTOR_PROMPT.format(
            framework=framework, available_tags=", ".join(AVAILABLE_TAGS)
        )
        user_msg = f"Analyze these API routes:\n{self._format_routes_json(route_infos)}"

        result = await self._client.complete_structured(prompt, user_msg)

        # Merge Claude results back
        claude_routes = {r["function_name"]: r for r in result.get("routes", [])}
        for ri in route_infos:
            cr = claude_routes.get(ri.function_name, {})
            if cr.get("description"):
                ri.description = cr["description"]
            if cr.get("tags"):
                ri.tags = cr["tags"]
            ri.deprecated = cr.get("deprecated", ri.deprecated)
            if "auth_required" in cr:
                ri.auth_required = ri.auth_required or cr["auth_required"]

        return route_infos
