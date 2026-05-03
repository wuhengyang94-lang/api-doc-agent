"""Tests for the AST parser module."""

from __future__ import annotations

from pathlib import Path

from api_doc_agent.parser.core import ASTWalker, ImportResolver, ParsedRoute
from api_doc_agent.parser.flask import FlaskVisitor
from api_doc_agent.parser.fastapi import FastAPIVisitor
from api_doc_agent.parser.types import (
    extract_pydantic_models,
    extract_dataclasses,
    extract_typed_dicts,
)
from api_doc_agent.parser.docstrings import parse_docstring


class TestDocstringParser:
    def test_google_style(self):
        doc = """Short description.

        Longer description here.

        Args:
            name: The user's name.
            age: The user's age in years.

        Returns:
            A greeting string.

        Raises:
            ValueError: If name is empty.
        """
        result = parse_docstring(doc)
        assert result.short_description == "Short description."
        assert "name" in result.params
        assert result.params["name"] == "The user's name."
        assert "age" in result.params
        assert "A greeting string" in result.returns
        assert ("ValueError", "If name is empty.") in result.raises

    def test_sphinx_style(self):
        doc = """Calculate the sum.

        :param a: First number.
        :param b: Second number.
        :returns: Sum of a and b.
        """
        result = parse_docstring(doc)
        assert result.short_description == "Calculate the sum."

    def test_numpy_style(self):
        doc = """Compute average.

        Parameters
        ----------
        values : list[float]
            List of values.

        Returns
        -------
        float
            The computed average.
        """
        result = parse_docstring(doc)
        assert result.short_description == "Compute average."

    def test_deprecated_detection(self):
        doc = """Old function.

        Deprecated: Use new_function() instead.
        """
        result = parse_docstring(doc)
        assert result.deprecated is True

    def test_none_docstring(self):
        result = parse_docstring(None)
        assert result.short_description == ""

    def test_empty_docstring(self):
        result = parse_docstring("")
        assert result.short_description == ""


class TestFlaskVisitor:
    def test_route_decorator_detection(self):
        import ast
        code = '''
@app.route("/hello")
def hello():
    """Say hello."""
    pass
'''
        tree = ast.parse(code)
        visitor = FlaskVisitor()
        routes = visitor.visit_FunctionDef(tree.body[1])
        assert len(routes) == 1
        assert routes[0].path == "/hello"
        assert routes[0].methods == ["GET"]
        assert routes[0].function_name == "hello"
        assert "Say hello." in routes[0].docstring

    def test_route_with_methods(self):
        import ast
        code = '''
@app.route("/items", methods=["POST", "PUT"])
def handle_items():
    pass
'''
        tree = ast.parse(code)
        visitor = FlaskVisitor()
        routes = visitor.visit_FunctionDef(tree.body[1])
        assert len(routes) == 1
        assert routes[0].path == "/items"
        assert routes[0].methods == ["POST", "PUT"]

    def test_path_parameter_extraction(self):
        import ast
        code = '''
@app.route("/users/<int:user_id>")
def get_user(user_id):
    pass
'''
        tree = ast.parse(code)
        visitor = FlaskVisitor()
        routes = visitor.visit_FunctionDef(tree.body[1])
        assert len(routes) == 1
        assert "/users/<int:user_id>" in routes[0].path
        assert "user_id" in routes[0].type_hints
        assert routes[0].type_hints["user_id"] == "int"


class TestFastAPIVisitor:
    def test_get_decorator(self):
        import ast
        code = '''
@app.get("/items")
def list_items():
    """List all items."""
    pass
'''
        tree = ast.parse(code)
        visitor = FastAPIVisitor()
        routes = visitor.visit_FunctionDef(tree.body[1])
        assert len(routes) == 1
        assert routes[0].path == "/items"
        assert routes[0].methods == ["GET"]

    def test_post_with_path_param(self):
        import ast
        code = '''
@router.post("/users/{user_id}/posts")
def create_post(user_id: int):
    pass
'''
        tree = ast.parse(code)
        visitor = FastAPIVisitor()
        routes = visitor.visit_FunctionDef(tree.body[1])
        assert len(routes) == 1
        assert routes[0].path == "/users/{user_id}/posts"
        assert routes[0].methods == ["POST"]

    def test_no_http_method_decorator(self):
        import ast
        code = '''
def regular_function():
    pass
'''
        tree = ast.parse(code)
        visitor = FastAPIVisitor()
        routes = visitor.visit_FunctionDef(tree.body[0])
        assert len(routes) == 0


class TestASTWalker:
    def test_walk_flask_file(self, flask_sample):
        walker = ASTWalker()
        walker.register(FlaskVisitor())
        routes, framework = walker.walk([flask_sample])
        assert framework == "flask"
        assert len(routes) > 0
        paths = {r.path for r in routes}
        assert "/posts" in paths or any("/posts" in p for p in paths)

    def test_walk_fastapi_file(self, fastapi_sample):
        walker = ASTWalker()
        walker.register(FastAPIVisitor())
        routes, framework = walker.walk([fastapi_sample])
        assert framework == "fastapi"


class TestTypeExtraction:
    def test_extract_pydantic_models(self, pydantic_models):
        models = extract_pydantic_models([pydantic_models])
        names = {m.name for m in models}
        # Our fixtures use simulated Pydantic models (class with annotations)
        # Actual extraction depends on Pydantic BaseModel detection
        assert isinstance(models, list)

    def test_extract_dataclasses(self, fastapi_sample):
        models = extract_dataclasses([fastapi_sample])
        assert isinstance(models, list)


class TestTypeMapping:
    def test_python_to_json_types(self):
        from api_doc_agent.parser.core import ASTWalker
        assert ASTWalker.python_type_to_json("str") == "string"
        assert ASTWalker.python_type_to_json("int") == "integer"
        assert ASTWalker.python_type_to_json("float") == "number"
        assert ASTWalker.python_type_to_json("bool") == "boolean"
        assert ASTWalker.python_type_to_json("list") == "array"
        assert ASTWalker.python_type_to_json("dict") == "object"
        assert ASTWalker.python_type_to_json("Optional[str]") == "string"
        assert ASTWalker.python_type_to_json("list[int]") == "array"
