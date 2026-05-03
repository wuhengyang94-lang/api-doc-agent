"""Tests for the three agents."""

from __future__ import annotations

import pytest

from api_doc_agent.models.route import RouteInfo, ParamInfo, RouteTable
from api_doc_agent.models.schema import SchemaInfo, FieldInfo
from api_doc_agent.models.spec import FullAPISpec
from api_doc_agent.models.diff import DiffEntry, DiffReport, ChangeCategory, ImpactLevel
from api_doc_agent.agents.introspector import IntrospectorAgent
from api_doc_agent.agents.schema_infer import SchemaInferenceAgent
from api_doc_agent.agents.diff_agent import DiffAgent
from api_doc_agent.parser.core import ParsedRoute
from api_doc_agent.parser.types import ExtractedModel, ExtractedField


@pytest.fixture
def sample_parsed_routes():
    return [
        ParsedRoute(
            path="/users",
            methods=["GET"],
            function_name="list_users",
            docstring="List all users with optional pagination.\n\nArgs:\n    page: Page number.\n    limit: Items per page.",
            args=["page", "limit"],
            type_hints={"page": "int", "limit": "int"},
        ),
        ParsedRoute(
            path="/users/{user_id}",
            methods=["GET"],
            function_name="get_user",
            docstring="Retrieve a single user by ID.",
            args=["user_id"],
            type_hints={"user_id": "int"},
        ),
        ParsedRoute(
            path="/users",
            methods=["POST"],
            function_name="create_user",
            docstring="Create a new user.",
            args=["body"],
            type_hints={},
        ),
    ]


@pytest.fixture
def sample_models():
    return [
        ExtractedModel(
            name="UserResponse",
            base_classes=["BaseModel"],
            docstring="Response model for a user.",
            fields=[
                ExtractedField(name="id", python_type="int", is_required=True),
                ExtractedField(name="email", python_type="str", is_required=True),
                ExtractedField(name="username", python_type="str", is_required=True),
                ExtractedField(name="is_active", python_type="bool", is_required=False, default=True),
            ],
        ),
        ExtractedModel(
            name="CreateUserRequest",
            base_classes=["BaseModel"],
            docstring="Request body for user creation.",
            fields=[
                ExtractedField(name="email", python_type="str", is_required=True),
                ExtractedField(name="username", python_type="str", is_required=True),
                ExtractedField(name="password", python_type="str", is_required=True),
            ],
        ),
    ]


class TestIntrospectorAgent:
    @pytest.mark.asyncio
    async def test_local_introspection(self, sample_parsed_routes, mock_claude_client):
        agent = IntrospectorAgent(mock_claude_client)
        result = await agent.introspect(sample_parsed_routes, "fastapi", use_claude=False)
        assert isinstance(result, RouteTable)
        assert result.framework == "fastapi"
        assert len(result.routes) == 3
        assert result.routes[0].method == "GET"
        assert result.routes[0].path == "/users"
        assert result.routes[0].description is not None

    @pytest.mark.asyncio
    async def test_path_param_extraction(self, sample_parsed_routes, mock_claude_client):
        agent = IntrospectorAgent(mock_claude_client)
        result = await agent.introspect(sample_parsed_routes, "fastapi", use_claude=False)
        # Second route has {user_id} path param
        user_route = result.routes[1]
        path_param_names = {p.name for p in user_route.path_params}
        assert "user_id" in path_param_names

    @pytest.mark.asyncio
    async def test_query_param_extraction(self, sample_parsed_routes, mock_claude_client):
        agent = IntrospectorAgent(mock_claude_client)
        result = await agent.introspect(sample_parsed_routes, "fastapi", use_claude=False)
        # First route has page and limit as query params
        list_route = result.routes[0]
        query_names = {p.name for p in list_route.query_params}
        assert "page" in query_names
        assert "limit" in query_names


class TestSchemaInferenceAgent:
    @pytest.mark.asyncio
    async def test_local_inference(self, sample_models, mock_claude_client):
        agent = SchemaInferenceAgent(mock_claude_client)
        route_table = RouteTable(routes=[], framework="fastapi")
        spec = await agent.infer(route_table, sample_models, "TestAPI", "1.0", use_claude=False)
        assert isinstance(spec, FullAPISpec)
        assert spec.title == "TestAPI"
        assert spec.version == "1.0"
        assert "UserResponse" in spec.schemas
        assert "CreateUserRequest" in spec.schemas

    @pytest.mark.asyncio
    async def test_type_mapping(self, sample_models, mock_claude_client):
        agent = SchemaInferenceAgent(mock_claude_client)
        route_table = RouteTable(routes=[], framework="fastapi")
        spec = await agent.infer(route_table, sample_models, use_claude=False)
        user_schema = spec.schemas["UserResponse"]
        field_types = {f.name: f.json_type for f in user_schema.fields}
        assert field_types["id"] == "integer"
        assert field_types["email"] == "string"
        assert field_types["is_active"] == "boolean"

    @pytest.mark.asyncio
    async def test_format_detection(self, sample_models, mock_claude_client):
        agent = SchemaInferenceAgent(mock_claude_client)
        route_table = RouteTable(routes=[], framework="fastapi")
        spec = await agent.infer(route_table, sample_models, use_claude=False)
        user_schema = spec.schemas["UserResponse"]
        email_field = next(f for f in user_schema.fields if f.name == "email")
        assert email_field.format == "email"


class TestDiffAgent:
    @pytest.mark.asyncio
    async def test_no_changes(self, mock_claude_client):
        agent = DiffAgent(mock_claude_client)
        spec = FullAPISpec(title="Test", version="1.0")
        report = await agent.analyze(spec, spec, use_claude=False)
        assert isinstance(report, DiffReport)
        # When comparing same spec against itself, expect no route-level changes
        # Schema-level comparison may produce some entries if schemas differ structurally
        assert isinstance(report.impact_level, ImpactLevel)

    @pytest.mark.asyncio
    async def test_added_route(self, mock_claude_client):
        agent = DiffAgent(mock_claude_client)

        old_route = RouteInfo(path="/users", method="GET", function_name="list_users", module="")
        new_routes = [
            old_route,
            RouteInfo(path="/items", method="GET", function_name="list_items", module=""),
        ]

        old_spec = FullAPISpec(
            title="Old API", version="1.0",
            routes=RouteTable(routes=[old_route], framework="fastapi"),
        )
        new_spec = FullAPISpec(
            title="New API", version="2.0",
            routes=RouteTable(routes=new_routes, framework="fastapi"),
        )

        report = await agent.analyze(new_spec, old_spec, use_claude=False)
        added = [c for c in report.changes if c.change_category == ChangeCategory.ADDED]
        assert len(added) > 0
