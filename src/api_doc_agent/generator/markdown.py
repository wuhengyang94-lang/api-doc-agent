"""Markdown documentation generator from FullAPISpec."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from ..models.spec import FullAPISpec
from ..models.route import RouteInfo


class MarkdownGenerator:
    """Converts FullAPISpec to a structured Markdown API reference document."""

    def generate(self, spec: FullAPISpec) -> str:
        """Produce a complete Markdown API reference."""
        lines = []

        # Header
        lines.append(f"# {spec.title} — API Reference")
        lines.append("")
        lines.append(f"> **Version:** {spec.version} | **Generated:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} | **Base URL:** {spec.base_url}")
        lines.append("")
        lines.append(spec.description or "")
        lines.append("")

        # TOC
        lines.append("## Table of Contents")
        lines.append("")
        if spec.routes:
            lines.append("- [Endpoints Summary](#endpoints-summary)")
            for route in sorted(spec.routes.routes, key=lambda r: (r.path, r.method)):
                anchor = f"{route.method.lower()}-{route.path.strip('/').replace('/', '-')}"
                lines.append(f"  - [{route.method} {route.path}](#{anchor})")
        if spec.schemas:
            lines.append("- [Schemas](#schemas)")
            for name in sorted(spec.schemas.keys()):
                anchor = f"schema-{name.lower()}"
                lines.append(f"  - [{name}](#{anchor})")
        lines.append("")

        # Endpoints Summary Table
        if spec.routes:
            lines.append("## Endpoints Summary")
            lines.append("")
            lines.append("| Method | Path | Description | Auth |")
            lines.append("|--------|------|-------------|------|")
            for route in sorted(spec.routes.routes, key=lambda r: (r.path, r.method)):
                desc = (route.description or route.summary or "").replace("\n", " ")[:80]
                auth = "Yes" if route.auth_required else "No"
                lines.append(f"| {route.method} | `{route.path}` | {desc} | {auth} |")
            lines.append("")

            # Detail per endpoint
            lines.append("## Endpoints")
            lines.append("")
            for route in sorted(spec.routes.routes, key=lambda r: (r.path, r.method)):
                lines.extend(self._render_endpoint(route))

        # Schemas
        if spec.schemas:
            lines.append("## Schemas")
            lines.append("")
            for name in sorted(spec.schemas.keys()):
                schema = spec.schemas[name]
                lines.extend(self._render_schema(name, schema))

        return "\n".join(lines)

    def _render_endpoint(self, route: RouteInfo) -> list[str]:
        lines = []
        lines.append(f"### {route.method} {route.path}")
        lines.append("")

        if route.description:
            lines.append(f"**Description:** {route.description}")
            lines.append("")

        if route.deprecated:
            lines.append("> **Deprecated:** This endpoint is deprecated.")
            lines.append("")

        if route.auth_required:
            lines.append("**Authentication:** Required")
            lines.append("")

        if route.tags:
            tags_str = ", ".join(f"`{t}`" for t in route.tags)
            lines.append(f"**Tags:** {tags_str}")
            lines.append("")

        # Parameters
        all_params = (
            route.path_params + route.query_params + route.header_params + route.cookie_params
        )
        if all_params:
            lines.append("**Parameters:**")
            lines.append("")
            lines.append("| Name | In | Type | Required | Default | Description |")
            lines.append("|------|-----|------|----------|---------|-------------|")
            for p in all_params:
                default = str(p.default) if p.default is not None else "-"
                req = "Yes" if p.required else "No"
                desc = (p.description or "").replace("\n", " ")[:60]
                lines.append(f"| {p.name} | {p.location} | {p.json_type} | {req} | {default} | {desc} |")
            lines.append("")

        # Request body
        if route.request_body_schema:
            lines.append(f"**Request Body:** `{route.request_body_schema}`")
            lines.append("")

        # Response
        if route.response_schema:
            lines.append(f"**Response:** `{route.response_schema}`")
            lines.append("")

        lines.append("---")
        lines.append("")
        return lines

    def _render_schema(self, name: str, schema) -> list[str]:
        lines = []
        lines.append(f"### {name} {{#schema-{name.lower()}}}")
        lines.append("")

        if schema.description:
            lines.append(schema.description)
            lines.append("")

        if schema.fields:
            lines.append("| Field | Type | Required | Description | Example |")
            lines.append("|-------|------|----------|-------------|---------|")
            for field in schema.fields:
                req = "Yes" if field.required else "No"
                desc = (field.description or "").replace("\n", " ")[:60]
                example = json.dumps(field.example) if field.example is not None else "-"
                type_str = field.json_type
                if field.format:
                    type_str += f" ({field.format})"
                lines.append(f"| {field.name} | {type_str} | {req} | {desc} | {example} |")

            lines.append("")

        return lines

    def write(self, spec: FullAPISpec, path: Path) -> None:
        """Generate and write Markdown to file."""
        content = self.generate(spec)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
