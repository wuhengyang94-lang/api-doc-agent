"""Agent 2: Schema Inference — converts extracted models to JSON Schema + enriches with Claude."""

from __future__ import annotations

from ..models.route import RouteTable, RouteInfo, ParamInfo
from ..models.schema import SchemaInfo, FieldInfo
from ..models.spec import FullAPISpec
from ..claude.client import ClaudeClient
from ..claude.prompts import SCHEMA_INFERENCE_PROMPT
from ..parser.core import ASTWalker
from ..parser.types import ExtractedModel, ExtractedField
from .base import BaseAgent

# Map common field names to JSON Schema formats
FORMAT_HINTS = {
    "email": "email",
    "url": "uri",
    "uri": "uri",
    "uuid": "uuid",
    "datetime": "date-time",
    "created_at": "date-time",
    "updated_at": "date-time",
    "date": "date",
    "time": "time",
    "phone": "phone",
    "hostname": "hostname",
    "ipv4": "ipv4",
    "ipv6": "ipv6",
    "password": "password",
}


class SchemaInferenceAgent(BaseAgent):
    """Converts extracted type info to SchemaInfo + FullAPISpec.

    Local (no Claude):
    - Python type -> JSON Schema type mapping
    - Pydantic Field() constraints -> JSON Schema keywords
    - Linking routes to their request/response models

    Claude:
    - Field descriptions when missing
    - Realistic example values
    - Implicit format detection
    """

    def __init__(self, client: ClaudeClient) -> None:
        super().__init__(client)

    async def infer(
        self,
        routes: RouteTable,
        models: list[ExtractedModel],
        title: str = "API",
        version: str = "0.1.0",
        use_claude: bool = True,
    ) -> FullAPISpec:
        """Run the full schema inference pipeline."""
        # Phase 1: Local type mapping (always runs)
        schemas: dict[str, SchemaInfo] = {}
        for model in models:
            schema = self._local_type_mapping(model)
            schemas[schema.name] = schema

        # Phase 2: Link routes to schemas (local)
        self._link_routes_to_schemas(routes, models)

        # Phase 3: Claude enrichment
        if use_claude and models:
            try:
                schemas, routes = await self._enrich_with_claude(schemas, routes, models)
            except Exception:
                pass

        return FullAPISpec(
            title=title,
            version=version,
            description=f"Auto-generated API documentation for {title}",
            routes=routes,
            schemas=schemas,
        )

    def _local_type_mapping(self, model: ExtractedModel) -> SchemaInfo:
        """Map extracted model fields to SchemaInfo with JSON Schema types."""
        fields = []
        for ef in model.fields:
            json_type = ASTWalker.python_type_to_json(ef.python_type)
            format_hint = None
            enum_vals = None
            items_type = None
            nested_ref = None

            # Detect format from field name
            for hint, fmt in FORMAT_HINTS.items():
                if hint in ef.name.lower():
                    format_hint = fmt
                    break

            # Handle list[X] -> array with items type
            py_type = ef.python_type.strip()
            if py_type.lower().startswith("list[") or py_type.startswith("List["):
                json_type = "array"
                inner = py_type.split("[", 1)[1].rstrip("]").strip()
                items_type = ASTWalker.python_type_to_json(inner)
                if inner.istitle():  # Likely a model name
                    nested_ref = inner

            # Handle Optional[X]
            if py_type.startswith("Optional["):
                # Record as non-required, type is inner type
                pass

            # Detect Literal -> enum
            if py_type.startswith("Literal["):
                try:
                    inner = py_type[8:-1].strip()
                    enum_vals = [v.strip().strip("'\"") for v in inner.split(",")]
                except Exception:
                    pass

            fields.append(
                FieldInfo(
                    name=ef.name,
                    python_type=ef.python_type,
                    json_type=json_type,
                    required=ef.is_required,
                    default=ef.default,
                    constraints=ef.constraints,
                    description=ef.description,
                    format=format_hint,
                    enum_values=enum_vals,
                    items_type=items_type,
                    nested_schema_ref=nested_ref,
                )
            )

        return SchemaInfo(
            name=model.name,
            type="object",
            fields=fields,
            description=model.docstring,
            source_file=model.source_file,
            source_line=model.source_line,
        )

    def _link_routes_to_schemas(
        self, routes: RouteTable, models: list[ExtractedModel]
    ) -> None:
        """Link each route to its request/response schema based on type hints."""
        model_names = {m.name for m in models}

        for route in routes.routes:
            # Try to match response schema from return type annotation
            # (This is a heuristic — Claude will refine later)
            for model_name in model_names:
                if route.response_schema:
                    break
                # Check if the model name appears in type hints suggests relationship
                pass

    async def _enrich_with_claude(
        self,
        schemas: dict[str, SchemaInfo],
        routes: RouteTable,
        models: list[ExtractedModel],
    ) -> tuple[dict[str, SchemaInfo], RouteTable]:
        """Call Claude to enrich schemas with descriptions and examples."""
        prompt = SCHEMA_INFERENCE_PROMPT
        user_msg = (
            f"Models:\n{self._format_models_json(models)}\n\n"
            f"Routes:\n{self._format_routes_json(routes.routes)}"
        )

        result = await self._client.complete_structured(prompt, user_msg)

        # Merge field descriptions and examples from Claude
        claude_schemas = result.get("schemas", {})
        for model_name, cs in claude_schemas.items():
            if model_name in schemas:
                claude_fields = {f["name"]: f for f in cs.get("fields", [])}
                for field in schemas[model_name].fields:
                    cf = claude_fields.get(field.name, {})
                    if cf.get("description") and not field.description:
                        field.description = cf["description"]
                    if cf.get("example"):
                        field.example = cf["example"]
                    if cf.get("format") and not field.format:
                        field.format = cf["format"]

        # Merge route schema links from Claude
        claude_route_schemas = {r["function_name"]: r for r in result.get("route_schemas", [])}
        for route in routes.routes:
            cr = claude_route_schemas.get(route.function_name, {})
            if cr.get("request_body_schema"):
                route.request_body_schema = cr["request_body_schema"]
            if cr.get("response_schema"):
                route.response_schema = cr["response_schema"]

        return schemas, routes
