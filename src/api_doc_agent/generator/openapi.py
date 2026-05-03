"""OpenAPI 3.0 YAML/JSON generator from FullAPISpec."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import yaml

from ..models.spec import FullAPISpec
from ..models.route import RouteInfo, ParamInfo
from ..models.schema import SchemaInfo, FieldInfo


class OpenAPIGenerator:
    """Converts FullAPISpec to OpenAPI 3.0 dict, then serializes to YAML/JSON."""

    def generate(self, spec: FullAPISpec) -> dict:
        """Build the complete OpenAPI 3.0 specification dict."""
        doc: dict[str, Any] = {
            "openapi": "3.0.3",
            "info": {
                "title": spec.title,
                "version": spec.version,
                "description": spec.description or "",
            },
            "servers": spec.servers or [{"url": spec.base_url}],
            "paths": {},
            "components": {"schemas": {}},
        }

        # Build schemas
        for name, schema in spec.schemas.items():
            doc["components"]["schemas"][name] = self._build_schema_object(schema)

        # Add security schemes
        if spec.security_schemes:
            doc["components"]["securitySchemes"] = spec.security_schemes

        # Add tags
        if spec.tags_metadata:
            doc["tags"] = spec.tags_metadata

        # Build paths
        if spec.routes:
            for route in spec.routes.routes:
                path_item = doc["paths"].setdefault(route.path, {})
                method = route.method.lower()
                operation = self._build_operation(route)

                # Add security if auth required
                if route.auth_required and spec.security_schemes:
                    scheme_name = next(iter(spec.security_schemes), "bearerAuth")
                    operation["security"] = [{scheme_name: []}]

                path_item[method] = operation

        return doc

    def _build_operation(self, route: RouteInfo) -> dict:
        op: dict[str, Any] = {
            "operationId": route.function_name,
            "summary": route.summary or route.description or route.function_name,
            "description": route.description or "",
            "parameters": [],
            "responses": {},
            "tags": route.tags or [],
        }

        if route.deprecated:
            op["deprecated"] = True

        # Path parameters
        for p in route.path_params:
            op["parameters"].append(self._build_parameter(p))

        # Query parameters
        for p in route.query_params:
            op["parameters"].append(self._build_parameter(p))

        # Header parameters
        for p in route.header_params:
            op["parameters"].append(self._build_parameter(p))

        # Request body (for POST, PUT, PATCH)
        if route.method in ("POST", "PUT", "PATCH") and route.request_body_schema:
            op["requestBody"] = {
                "required": True,
                "content": {
                    "application/json": {
                        "schema": {"$ref": f"#/components/schemas/{route.request_body_schema}"}
                    }
                },
            }

        # Response
        response_schema = route.response_schema or "object"
        response_content = {}
        if response_schema != "object":
            response_content = {
                "content": {
                    "application/json": {
                        "schema": {"$ref": f"#/components/schemas/{response_schema}"}
                    }
                }
            }
        op["responses"]["200"] = {
            "description": "Successful response",
            **response_content,
        }

        # Default error response
        op["responses"]["default"] = {
            "description": "Error response",
            "content": {
                "application/json": {
                    "schema": {"$ref": "#/components/schemas/Error"}
                }
            },
        }

        return op

    def _build_parameter(self, p: ParamInfo) -> dict:
        param: dict[str, Any] = {
            "name": p.name,
            "in": p.location,
            "required": p.required,
            "schema": {"type": p.json_type},
        }
        if p.description:
            param["description"] = p.description
        if p.format:
            param["schema"]["format"] = p.format
        if p.enum_values:
            param["schema"]["enum"] = p.enum_values
        if p.example is not None:
            param["example"] = p.example
        if p.constraints:
            param["schema"].update(p.constraints)
        return param

    def _build_schema_object(self, schema: SchemaInfo) -> dict:
        """Build a JSON Schema object for a SchemaInfo."""
        obj: dict[str, Any] = {"type": schema.type}

        if schema.description:
            obj["description"] = schema.description

        if schema.type == "object":
            props = {}
            required_fields = []
            for field in schema.fields:
                prop = self._build_field_schema(field)
                props[field.name] = prop
                if field.required:
                    required_fields.append(field.name)
            obj["properties"] = props
            if required_fields:
                obj["required"] = required_fields

        if schema.example:
            obj["example"] = schema.example

        return obj

    def _build_field_schema(self, field: FieldInfo) -> dict:
        """Build a JSON Schema for a single field."""
        prop: dict[str, Any] = {"type": field.json_type}

        if field.description:
            prop["description"] = field.description
        if field.format:
            prop["format"] = field.format
        if field.example is not None:
            prop["example"] = field.example
        if field.enum_values:
            prop["enum"] = field.enum_values
        if field.constraints:
            prop.update(field.constraints)

        # Array items
        if field.json_type == "array":
            if field.nested_schema_ref:
                prop["items"] = {"$ref": f"#/components/schemas/{field.nested_schema_ref}"}
            elif field.items_type:
                prop["items"] = {"type": field.items_type}

        # Nested object reference
        if field.nested_schema_ref and field.json_type != "array":
            prop = {"$ref": f"#/components/schemas/{field.nested_schema_ref}"}

        # Default value
        if field.default is not None:
            prop["default"] = field.default

        return prop

    def write_yaml(self, spec: FullAPISpec, path: Path) -> None:
        """Serialize spec to YAML file."""
        doc = self.generate(spec)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(yaml.dump(doc, default_flow_style=False, sort_keys=False, allow_unicode=True), encoding="utf-8")

    def write_json(self, spec: FullAPISpec, path: Path) -> None:
        """Serialize spec to JSON file."""
        doc = self.generate(spec)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")

    @staticmethod
    def load_yaml(path: Path) -> FullAPISpec:
        """Load an existing OpenAPI spec from YAML into FullAPISpec for diffing."""
        with open(path, encoding="utf-8") as f:
            raw = yaml.safe_load(f)

        if not raw:
            return FullAPISpec(title="(empty)", version="0.0.0")

        spec = FullAPISpec(
            title=raw.get("info", {}).get("title", "Untitled"),
            version=raw.get("info", {}).get("version", "0.0.0"),
            description=raw.get("info", {}).get("description", ""),
            base_url=raw.get("servers", [{}])[0].get("url", "") if raw.get("servers") else "",
            schemas={},
        )

        # Parse schemas
        raw_schemas = raw.get("components", {}).get("schemas", {})
        for name, rs in raw_schemas.items():
            fields = []
            props = rs.get("properties", {})
            required_list = rs.get("required", [])
            for prop_name, prop_schema in props.items():
                ref = prop_schema.get("$ref", "")
                if ref:
                    ref_name = ref.split("/")[-1]
                    fields.append(FieldInfo(
                        name=prop_name,
                        python_type=ref_name,
                        json_type="object",
                        required=prop_name in required_list,
                        nested_schema_ref=ref_name,
                        description=prop_schema.get("description", ""),
                    ))
                else:
                    json_type = prop_schema.get("type", "string")
                    fields.append(FieldInfo(
                        name=prop_name,
                        python_type=json_type,
                        json_type=json_type,
                        required=prop_name in required_list,
                        description=prop_schema.get("description", ""),
                        format=prop_schema.get("format"),
                        example=prop_schema.get("example"),
                        enum_values=prop_schema.get("enum"),
                        default=prop_schema.get("default"),
                    ))

            spec.schemas[name] = SchemaInfo(
                name=name,
                type=rs.get("type", "object"),
                fields=fields,
                description=rs.get("description", ""),
            )

        return spec
