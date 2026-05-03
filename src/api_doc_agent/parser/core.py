"""AST walker and import resolver for Python source analysis."""

from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, runtime_checkable


@dataclass
class ParsedRoute:
    """Raw route data extracted from AST before Claude enrichment."""

    path: str
    methods: list[str]
    function_name: str
    module: str = ""
    lineno: int = 0
    docstring: str | None = None
    decorators: list[str] | None = None
    args: list[str] | None = None
    return_type_annotation: str | None = None
    type_hints: dict[str, str] | None = None
    source_file: str = ""
    source_line: int = 0

    def __post_init__(self):
        if self.decorators is None:
            self.decorators = []
        if self.args is None:
            self.args = []
        if self.type_hints is None:
            self.type_hints = {}


@runtime_checkable
class RouteVisitor(Protocol):
    """Protocol for framework-specific route visitors."""

    def visit_FunctionDef(self, node: ast.FunctionDef) -> list[ParsedRoute]: ...
    def visit_ClassDef(self, node: ast.ClassDef) -> list[ParsedRoute]: ...

    @property
    def framework_name(self) -> str: ...


class ImportResolver:
    """Resolves imports within a project to locate class/function definitions.

    Builds a mapping: (module_name -> file_path) during initialization.
    """

    def __init__(self, root_paths: list[Path]) -> None:
        self._root_paths = root_paths
        self._module_map: dict[str, Path] = {}
        self._build_index()

    def _build_index(self) -> None:
        for root in self._root_paths:
            if not root.exists():
                continue
            for py_file in root.rglob("*.py"):
                rel = py_file.relative_to(root)
                parts = list(rel.parts)
                parts[-1] = parts[-1].replace(".py", "")
                if parts[-1] == "__init__":
                    parts.pop()
                if parts:
                    module_name = ".".join(parts)
                    self._module_map[module_name] = py_file

    def resolve_file(self, module_name: str) -> Path | None:
        return self._module_map.get(module_name)

    def resolve_module(self, file_path: Path) -> str | None:
        for mod_name, mod_path in self._module_map.items():
            if mod_path == file_path:
                return mod_name
        return None


class ASTWalker:
    """Walks Python files and calls registered visitors for relevant AST nodes."""

    PYTHON_TO_JSON_TYPE = {
        "str": "string",
        "int": "integer",
        "float": "number",
        "bool": "boolean",
        "list": "array",
        "dict": "object",
        "NoneType": "null",
        "None": "null",
        "bytes": "string",
        "any": "string",
    }

    def __init__(self, resolver: ImportResolver | None = None) -> None:
        self._visitors: list[RouteVisitor] = []
        self._resolver = resolver

    def register(self, visitor: RouteVisitor) -> None:
        self._visitors.append(visitor)

    def walk(self, files: list[Path]) -> tuple[list[ParsedRoute], str]:
        """Walk files and return (parsed_routes, detected_framework)."""
        all_routes: list[ParsedRoute] = []
        detected_framework = "auto"

        for file_path in files:
            if not file_path.exists():
                continue
            try:
                source = file_path.read_text(encoding="utf-8")
                tree = ast.parse(source)
            except (SyntaxError, UnicodeDecodeError):
                continue

            for visitor in self._visitors:
                file_routes = self._walk_tree(tree, visitor, str(file_path))
                if file_routes:
                    all_routes.extend(file_routes)
                    detected_framework = visitor.framework_name
                    break

        return all_routes, detected_framework

    def _walk_tree(
        self, tree: ast.AST, visitor: RouteVisitor, file_path: str
    ) -> list[ParsedRoute]:
        routes: list[ParsedRoute] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                fn_routes = visitor.visit_FunctionDef(node)
                if fn_routes:
                    for r in fn_routes:
                        r.source_file = file_path
                        r.source_line = node.lineno
                    routes.extend(fn_routes)
            elif isinstance(node, ast.ClassDef):
                cls_routes = visitor.visit_ClassDef(node)
                if cls_routes:
                    for r in cls_routes:
                        r.source_file = file_path
                        r.source_line = node.lineno
                    routes.extend(cls_routes)
        return routes

    @staticmethod
    def python_type_to_json(py_type: str) -> str:
        """Map Python type annotation string to JSON Schema type."""
        py_type = py_type.strip()
        if py_type.startswith("Optional["):
            inner = py_type[9:-1].strip()
            return ASTWalker.python_type_to_json(inner)
        if py_type.startswith("Union["):
            args = py_type[6:-1].split(",")
            for arg in args:
                arg = arg.strip()
                if arg.lower() not in ("none", "nonetype"):
                    return ASTWalker.python_type_to_json(arg)
            return "string"
        if py_type.lower().startswith("list[") or py_type.lower().startswith("list["):
            return "array"
        if py_type.lower().startswith("dict[") or py_type.lower().startswith("dict["):
            return "object"
        return ASTWalker.PYTHON_TO_JSON_TYPE.get(
            py_type.split("[")[0].strip(), "string"
        )

    @staticmethod
    def extract_type_hints(node: ast.FunctionDef) -> dict[str, str]:
        hints = {}
        for arg in node.args.args:
            if arg.annotation:
                hints[arg.arg] = ast.unparse(arg.annotation)
        return hints

    @staticmethod
    def extract_return_type(node: ast.FunctionDef) -> str | None:
        if node.returns:
            return ast.unparse(node.returns)
        return None
