"""Flask route extractor — detects @app.route, @bp.route, MethodView subclasses."""

from __future__ import annotations

import ast

from .core import ParsedRoute


class FlaskVisitor:
    """AST visitor that extracts Flask routes.

    Detects:
    - @app.route('/path', methods=[...])
    - @blueprint.route('/path', methods=[...])
    - MethodView subclasses
    """

    framework_name = "flask"

    AUTH_DECORATORS = {
        "login_required",
        "jwt_required",
        "auth_required",
        "requires_auth",
        "authenticated",
        "token_required",
    }

    def visit_FunctionDef(self, node: ast.FunctionDef) -> list[ParsedRoute]:
        routes = []
        path = None
        methods = ["GET"]

        for decorator in node.decorator_list:
            deco_name = self._decorator_name(decorator)
            if deco_name in self.AUTH_DECORATORS:
                continue

            if deco_name == "route" or deco_name.endswith(".route"):
                path, methods = self._extract_route_args(decorator)

        if path is not None:
            parsed = ParsedRoute(
                path=path,
                methods=methods,
                function_name=node.name,
                lineno=node.lineno,
                docstring=ast.get_docstring(node),
                args=[arg.arg for arg in node.args.args if arg.arg != "self"],
                type_hints={},
                return_type_annotation=None,
            )
            for arg in node.args.args:
                if arg.annotation:
                    parsed.type_hints[arg.arg] = ast.unparse(arg.annotation)
            if node.returns:
                parsed.return_type_annotation = ast.unparse(node.returns)

            # Extract Flask-style path parameters: <type:name> or <name>
            import re
            for match in re.finditer(r"<(?:(\w+):)?(\w+)>", path):
                param_type = match.group(1) or "string"
                param_name = match.group(2)
                parsed.type_hints[param_name] = param_type

            routes.append(parsed)

        return routes

    def visit_ClassDef(self, node: ast.ClassDef) -> list[ParsedRoute]:
        is_method_view = any(
            isinstance(base, ast.Name) and base.id == "MethodView"
            for base in node.bases
        )
        if not is_method_view:
            return []

        routes = []
        http_methods = {"get", "post", "put", "delete", "patch", "options", "head"}
        for item in node.body:
            if isinstance(item, ast.FunctionDef) and item.name.lower() in http_methods:
                routes.append(
                    ParsedRoute(
                        path="{class_path}",
                        methods=[item.name.upper()],
                        function_name=f"{node.name}.{item.name}",
                        lineno=item.lineno,
                        docstring=ast.get_docstring(item),
                        args=[arg.arg for arg in item.args.args if arg.arg != "self"],
                        type_hints={},
                        return_type_annotation=None,
                    )
                )
        return routes

    @staticmethod
    def _decorator_name(node: ast.expr) -> str:
        if isinstance(node, ast.Name):
            return node.id
        if isinstance(node, ast.Attribute):
            parts = []
            curr: ast.expr = node
            while isinstance(curr, ast.Attribute):
                parts.append(curr.attr)
                curr = curr.value
            if isinstance(curr, ast.Name):
                parts.append(curr.id)
            return ".".join(reversed(parts))
        if isinstance(node, ast.Call):
            return FlaskVisitor._decorator_name(node.func)
        return ""

    @staticmethod
    def _extract_route_args(decorator: ast.expr) -> tuple[str | None, list[str]]:
        path = None
        methods = ["GET"]

        call = decorator
        if isinstance(call, ast.Call):
            call = decorator
        else:
            return None, ["GET"]

        if not isinstance(call, ast.Call):
            return None, ["GET"]

        if call.args:
            first = call.args[0]
            if isinstance(first, ast.Constant):
                path = str(first.value)

        for kw in call.keywords:
            if kw.arg == "methods" and isinstance(kw.value, ast.List):
                methods = [
                    elt.value.upper() if isinstance(elt.value, str) else str(elt.value).upper()
                    for elt in kw.value.elts
                    if isinstance(elt, ast.Constant)
                ]

        return path, methods
