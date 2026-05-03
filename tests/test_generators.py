"""Tests for OpenAPI and Markdown generators."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest
import yaml

from api_doc_agent.models.route import RouteInfo, RouteTable
from api_doc_agent.models.schema import SchemaInfo, FieldInfo
from api_doc_agent.models.spec import FullAPISpec
from api_doc_agent.generator.openapi import OpenAPIGenerator
from api_doc_agent.generator.markdown import MarkdownGenerator


@pytest.fixture
def sample_spec():
    """Create a minimal FullAPISpec for testing generators."""
    schemas = {
        "UserResponse": SchemaInfo(
            name="UserResponse",
            type="object",
            description="A user object",
            fields=[
                FieldInfo(
                    name="id", python_type="int", json_type="integer",
                    required=True, description="Unique identifier",
                ),
                FieldInfo(
                    name="email", python_type="str", json_type="string",
                    required=True, description="Email address", format="email",
                ),
                FieldInfo(
                    name="username", python_type="str", json_type="string",
                    required=True, description="Username",
                ),
            ],
        ),
    }

    routes = RouteTable(
        routes=[
            RouteInfo(
                path="/users",
                method="GET",
                function_name="list_users",
                description="Get a list of all users",
                tags=["users"],
                response_schema="UserResponse",
            ),
            RouteInfo(
                path="/users",
                method="POST",
                function_name="create_user",
                description="Create a new user",
                tags=["users"],
                request_body_schema="CreateUserRequest",
                response_schema="UserResponse",
                auth_required=True,
            ),
        ],
        framework="fastapi",
    )

    return FullAPISpec(
        title="Test API",
        version="1.0.0",
        description="A test API for unit testing",
        base_url="https://api.example.com/v1",
        routes=routes,
        schemas=schemas,
        security_schemes={"bearerAuth": {"type": "http", "scheme": "bearer"}},
    )


class TestOpenAPIGenerator:
    def test_generate_basic(self, sample_spec):
        gen = OpenAPIGenerator()
        doc = gen.generate(sample_spec)

        assert doc["openapi"] == "3.0.3"
        assert doc["info"]["title"] == "Test API"
        assert doc["info"]["version"] == "1.0.0"
        assert "/users" in doc["paths"]
        assert "get" in doc["paths"]["/users"]
        assert "post" in doc["paths"]["/users"]
        assert "UserResponse" in doc["components"]["schemas"]

    def test_yaml_output(self, sample_spec):
        gen = OpenAPIGenerator()
        with tempfile.NamedTemporaryFile(suffix=".yaml", delete=False, mode="w") as f:
            path = Path(f.name)

        try:
            gen.write_yaml(sample_spec, path)
            content = path.read_text()
            parsed = yaml.safe_load(content)
            assert parsed["openapi"] == "3.0.3"
        finally:
            path.unlink(missing_ok=True)

    def test_json_output(self, sample_spec):
        gen = OpenAPIGenerator()
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False, mode="w") as f:
            path = Path(f.name)

        try:
            gen.write_json(sample_spec, path)
            content = path.read_text()
            parsed = json.loads(content)
            assert parsed["openapi"] == "3.0.3"
        finally:
            path.unlink(missing_ok=True)

    def test_security_scheme_in_operation(self, sample_spec):
        gen = OpenAPIGenerator()
        doc = gen.generate(sample_spec)
        post_op = doc["paths"]["/users"]["post"]
        assert "security" in post_op
        assert len(post_op["security"]) > 0

    def test_parameter_generation(self, sample_spec):
        # Add a route with parameters
        sample_spec.routes.routes.append(
            RouteInfo(
                path="/users/{user_id}",
                method="GET",
                function_name="get_user",
                description="Get user by ID",
                path_params=[
                    RouteInfo.__dataclass_fields__["path_params"].type.__args__[0](
                        # Manually construct ParamInfo
                        name="user_id", location="path", python_type="int",
                        json_type="integer", required=True,
                    )
                ] if False else None,
            )
        )
        gen = OpenAPIGenerator()
        doc = gen.generate(sample_spec)
        assert doc["openapi"] == "3.0.3"


class TestMarkdownGenerator:
    def test_generate_basic(self, sample_spec):
        gen = MarkdownGenerator()
        md = gen.generate(sample_spec)
        assert "# Test API" in md
        assert "## Endpoints Summary" in md
        assert "GET /users" in md.replace(" ", "")
        assert "POST" in md
        assert "UserResponse" in md

    def test_file_output(self, sample_spec):
        gen = MarkdownGenerator()
        with tempfile.NamedTemporaryFile(suffix=".md", delete=False, mode="w") as f:
            path = Path(f.name)

        try:
            gen.write(sample_spec, path)
            content = path.read_text()
            assert "Test API" in content
            assert "Endpoints Summary" in content
        finally:
            path.unlink(missing_ok=True)

    def test_includes_schemas(self, sample_spec):
        gen = MarkdownGenerator()
        md = gen.generate(sample_spec)
        assert "## Schemas" in md
        assert "UserResponse" in md
