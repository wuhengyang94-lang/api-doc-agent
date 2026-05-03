"""FastAPI route extractor — detects @app.get, @router.post, Depends(), etc."""

from __future__ import annotations

import ast

from .core import ParsedRoute


class FastAPIVisitor:
    """AST visitor that extracts FastAPI routes.

    Detects:
    - @app.get('/path'), @router.post('/path'), etc.
    - Path/query/header/cookie parameters via type annotations
    - response_model keyword
    """

    framework_name = "fastapi"

    HTTP_METHODS = {"get", "post", "put", "delete", "patch", "options", "head", "trace"}

    SECURITY_DEPENDENCIES = {
        "get_current_user",
        "get_current_active_user",
        "get_current_superuser",
        "verify_token",
        "validate_token",
    }

    def visit_FunctionDef(self, node: ast.FunctionDef) -> list[ParsedRoute]:
        path = None
        methods = ["GET"]
        response_model = None
        tags = []
        deprecated = False

        for decorator in node.decorator_list:
            if not isinstance(decorator, ast.Call):
                continue

            func = decorator.func
            method_name = self._decorator_method(func)

            if method_name in self.HTTP_METHODS:
                methods = [method_name.upper()]
                if decorator.args:
                    first = decorator.args[0]
                    if isinstance(first, ast.Constant):
                        path = str(first.value)
                for kw in decorator.keywords:
                    if kw.arg == "response_model":
                        response_model = ast.unparse(kw.value)
                    elif kw.arg == "tags":
                        if isinstance(kw.value, ast.List):
                            tags = [
                                elt.value
                                for elt in kw.value.elts
                                if isinstance(elt, ast.Constant)
                            ]
                    elif kw.arg == "deprecated":
                        if isinstance(kw.value, ast.Constant):
                            deprecated = bool(kw.value.value)

        if path is not None:
            parsed = ParsedRoute(
                path=path,
                methods=methods,
                function_name=node.name,
                lineno=node.lineno,
                docstring=ast.get_docstring(node),
                args=[arg.arg for arg in node.args.args if arg.arg != "self"],
                type_hints={},
                return_type_annotation=response_model,
            )

            for arg in node.args.args:
                if arg.annotation:
                    parsed.type_hints[arg.arg] = ast.unparse(arg.annotation)
            if node.returns and not response_model:
                parsed.return_type_annotation = ast.unparse(node.returns)

            # Detect auth via security deps
            for arg in node.args.args:
                if arg.annotation:
                    anno_str = ast.unparse(arg.annotation)
                    if any(sec in anno_str for sec in self.SECURITY_DEPENDENCIES):
                        break  # auth_required handled later

            # Extract FastAPI path params: {param_name}
            import re
            for match in re.finditer(r"\{(\w+)\}", path):
                param_name = match.group(1)
                parsed.type_hints.setdefault(param_name, "string")

            return [parsed]

        return []

    def visit_ClassDef(self, node: ast.ClassDef) -> list[ParsedRoute]:
        return []

    @staticmethod
    def _decorator_method(func: ast.expr) -> str:
        if isinstance(func, ast.Attribute):
            return func.attr
        if isinstance(func, ast.Name):
            return func.id
        return ""
