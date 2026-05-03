"""Extract Pydantic models, dataclasses, and TypedDicts for schema inference."""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .core import ImportResolver


@dataclass
class ExtractedField:
    """A single field extracted from a model class."""

    name: str
    python_type: str  # "str", "int", "Optional[str]", "list[User]", etc.
    is_required: bool
    default: Any | None = None
    constraints: dict = field(default_factory=dict)
    description: str | None = None


@dataclass
class ExtractedModel:
    """A model extracted from Python source (Pydantic, dataclass, TypedDict)."""

    name: str
    base_classes: list[str]  # e.g., ["BaseModel"], ["TypedDict"], ["BaseModel", "Generic"]
    fields: list[ExtractedField]
    docstring: str | None = None
    source_file: str = ""
    source_line: int = 0


def extract_pydantic_models(files: list[Path]) -> list[ExtractedModel]:
    """Extract Pydantic v1/v2 models from source files."""
    models = []
    for file_path in files:
        if not file_path.name.endswith(".py"):
            continue
        try:
            source = file_path.read_text(encoding="utf-8")
            tree = ast.parse(source)
        except (SyntaxError, UnicodeDecodeError):
            continue

        for node in ast.walk(tree):
            if not isinstance(node, ast.ClassDef):
                continue

            bases = [ast.unparse(b) for b in node.bases]
            is_pydantic = any(
                b in ("BaseModel", "pydantic.BaseModel", "pydantic.main.BaseModel")
                for b in bases
            )
            if not is_pydantic:
                continue

            fields = _extract_class_fields(node)
            models.append(
                ExtractedModel(
                    name=node.name,
                    base_classes=bases,
                    fields=fields,
                    docstring=ast.get_docstring(node),
                    source_file=str(file_path),
                    source_line=node.lineno,
                )
            )
    return models


def extract_dataclasses(files: list[Path]) -> list[ExtractedModel]:
    """Extract stdlib dataclasses from source files."""
    models = []
    for file_path in files:
        if not file_path.name.endswith(".py"):
            continue
        try:
            source = file_path.read_text(encoding="utf-8")
            tree = ast.parse(source)
        except (SyntaxError, UnicodeDecodeError):
            continue

        for node in ast.walk(tree):
            if not isinstance(node, ast.ClassDef):
                continue
            if not _has_dataclass_decorator(node):
                continue

            fields = _extract_class_fields(node)
            models.append(
                ExtractedModel(
                    name=node.name,
                    base_classes=["dataclass"],
                    fields=fields,
                    docstring=ast.get_docstring(node),
                    source_file=str(file_path),
                    source_line=node.lineno,
                )
            )
    return models


def extract_typed_dicts(files: list[Path]) -> list[ExtractedModel]:
    """Extract TypedDicts from source files."""
    models = []
    for file_path in files:
        if not file_path.name.endswith(".py"):
            continue
        try:
            source = file_path.read_text(encoding="utf-8")
            tree = ast.parse(source)
        except (SyntaxError, UnicodeDecodeError):
            continue

        for node in ast.walk(tree):
            if not isinstance(node, ast.ClassDef):
                continue

            bases = [ast.unparse(b) for b in node.bases]
            is_typeddict = any(
                b in ("TypedDict", "typing.TypedDict", "typing_extensions.TypedDict")
                for b in bases
            )
            if not is_typeddict:
                continue

            fields = _extract_typeddict_fields(node)
            models.append(
                ExtractedModel(
                    name=node.name,
                    base_classes=bases,
                    fields=fields,
                    docstring=ast.get_docstring(node),
                    source_file=str(file_path),
                    source_line=node.lineno,
                )
            )
    return models


def _has_dataclass_decorator(node: ast.ClassDef) -> bool:
    """Check if a class has @dataclass decorator."""
    for decorator in node.decorator_list:
        if isinstance(decorator, ast.Name) and decorator.id == "dataclass":
            return True
        if isinstance(decorator, ast.Call):
            if isinstance(decorator.func, ast.Name) and decorator.func.id == "dataclass":
                return True
            if isinstance(decorator.func, ast.Attribute) and decorator.func.attr == "dataclass":
                return True
    return False


def _extract_class_fields(node: ast.ClassDef) -> list[ExtractedField]:
    """Extract fields from a Pydantic model or dataclass (typed assignments)."""
    fields = []
    for item in node.body:
        # Typed annotation: name: type
        if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
            field_name = item.target.id
            py_type = ast.unparse(item.annotation) if item.annotation else "Any"
            default = None
            constraints = {}
            description = None
            is_required = True

            # Detect default value => not required (unless Pydantic Field with ...)
            if item.value:
                if isinstance(item.value, ast.Constant) and item.value.value is ...:
                    is_required = True
                elif isinstance(item.value, ast.Call):
                    # Pydantic Field(...)
                    call = item.value
                    func_name = ""
                    if isinstance(call.func, ast.Name):
                        func_name = call.func.id
                    elif isinstance(call.func, ast.Attribute):
                        func_name = call.func.attr
                    if func_name in ("Field", "Query", "Body", "Header", "Cookie"):
                        for kw in call.keywords:
                            if kw.arg == "default":
                                if not (
                                    isinstance(kw.value, ast.Constant)
                                    and kw.value.value is ...
                                ):
                                    is_required = False
                                    default = ast.literal_eval(kw.value)
                            elif kw.arg == "description":
                                if isinstance(kw.value, ast.Constant):
                                    description = str(kw.value.value)
                            elif kw.arg == "ge":
                                if isinstance(kw.value, ast.Constant):
                                    constraints["minimum"] = kw.value.value
                            elif kw.arg == "gt":
                                if isinstance(kw.value, ast.Constant):
                                    constraints["exclusiveMinimum"] = kw.value.value
                            elif kw.arg == "le":
                                if isinstance(kw.value, ast.Constant):
                                    constraints["maximum"] = kw.value.value
                            elif kw.arg == "lt":
                                if isinstance(kw.value, ast.Constant):
                                    constraints["exclusiveMaximum"] = kw.value.value
                            elif kw.arg == "min_length":
                                if isinstance(kw.value, ast.Constant):
                                    constraints["minLength"] = kw.value.value
                            elif kw.arg == "max_length":
                                if isinstance(kw.value, ast.Constant):
                                    constraints["maxLength"] = kw.value.value
                            elif kw.arg == "pattern" or kw.arg == "regex":
                                if isinstance(kw.value, ast.Constant):
                                    constraints["pattern"] = str(kw.value.value)
                    # If has default with no Ellipsis
                    elif not any(
                        isinstance(k, ast.keyword) and k.arg == "default_factory"
                        for k in call.keywords
                    ):
                        is_required = False
                else:
                    is_required = False
                    try:
                        default = ast.literal_eval(item.value)
                    except (ValueError, TypeError):
                        default = None

            fields.append(
                ExtractedField(
                    name=field_name,
                    python_type=py_type,
                    is_required=is_required,
                    default=default,
                    constraints=constraints,
                    description=description,
                )
            )

        # Regular assignment without annotation (rare in models, but possible)
        elif isinstance(item, ast.Assign):
            # Skip dunder and class vars
            pass

    return fields


def _extract_typeddict_fields(node: ast.ClassDef) -> list[ExtractedField]:
    """Extract fields from a TypedDict (annotation-only, no defaults)."""
    fields = []
    for item in node.body:
        if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
            field_name = item.target.id
            py_type = ast.unparse(item.annotation) if item.annotation else "Any"
            fields.append(
                ExtractedField(
                    name=field_name,
                    python_type=py_type,
                    is_required=True,  # TypedDict fields are required by default
                    constraints={},
                )
            )
    return fields
