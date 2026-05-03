"""Structural comparison engine for two FullAPISpec instances."""

from __future__ import annotations

from ..models.spec import FullAPISpec
from ..models.diff import DiffEntry, ChangeCategory


class SpecComparator:
    """Deep structural comparison of two FullAPISpec instances.

    Comparison strategy:
    1. Index both specs by (method, path) for O(1) lookup
    2. Detect added routes: in new but not old
    3. Detect removed routes: in old but not new
    4. For matched routes, compare schemas, params, descriptions, etc.
    5. Classify each change as ADDED/REMOVED/BREAKING/NON_BREAKING
    """

    def compare(self, old: FullAPISpec, new: FullAPISpec) -> list[DiffEntry]:
        changes: list[DiffEntry] = []

        old_routes = old.routes.routes if old.routes else []
        new_routes = new.routes.routes if new.routes else []

        old_index = {(r.method, r.path): r for r in old_routes}
        new_index = {(r.method, r.path): r for r in new_routes}

        old_keys = set(old_index.keys())
        new_keys = set(new_index.keys())

        # Added routes
        for key in sorted(new_keys - old_keys):
            method, path = key
            changes.append(
                DiffEntry(
                    change_category=ChangeCategory.ADDED,
                    endpoint_path=path,
                    endpoint_method=method,
                    location="endpoint",
                    new_value=path,
                    description=f"New endpoint: {method} {path}",
                )
            )

        # Removed routes
        for key in sorted(old_keys - new_keys):
            method, path = key
            changes.append(
                DiffEntry(
                    change_category=ChangeCategory.REMOVED,
                    endpoint_path=path,
                    endpoint_method=method,
                    location="endpoint",
                    old_value=path,
                    description=f"Removed endpoint: {method} {path}",
                )
            )

        # Matched routes: compare details
        for key in sorted(new_keys & old_keys):
            method, path = key
            old_route = old_index[key]
            new_route = new_index[key]
            changes.extend(self._compare_routes(old_route, new_route))

        # Schema changes
        for name in set(new.schemas.keys()) - set(old.schemas.keys()):
            changes.append(
                DiffEntry(
                    change_category=ChangeCategory.ADDED,
                    endpoint_path="N/A",
                    endpoint_method="N/A",
                    location=f"schema.{name}",
                    new_value=name,
                    description=f"New schema: {name}",
                )
            )

        for name in set(old.schemas.keys()) - set(new.schemas.keys()):
            changes.append(
                DiffEntry(
                    change_category=ChangeCategory.REMOVED,
                    endpoint_path="N/A",
                    endpoint_method="N/A",
                    location=f"schema.{name}",
                    old_value=name,
                    description=f"Removed schema: {name}",
                )
            )

        return changes

    def _compare_routes(self, old_route, new_route) -> list[DiffEntry]:
        changes = []
        method = new_route.method
        path = new_route.path

        # Compare description
        if old_route.description != new_route.description:
            changes.append(
                DiffEntry(
                    change_category=ChangeCategory.NON_BREAKING,
                    endpoint_path=path,
                    endpoint_method=method,
                    location="description",
                    old_value=old_route.description,
                    new_value=new_route.description,
                )
            )

        # Compare auth
        if old_route.auth_required != new_route.auth_required:
            category = ChangeCategory.BREAKING if new_route.auth_required else ChangeCategory.NON_BREAKING
            changes.append(
                DiffEntry(
                    change_category=category,
                    endpoint_path=path,
                    endpoint_method=method,
                    location="auth_required",
                    old_value=old_route.auth_required,
                    new_value=new_route.auth_required,
                )
            )

        # Compare deprecation
        if old_route.deprecated != new_route.deprecated:
            changes.append(
                DiffEntry(
                    change_category=ChangeCategory.DEPRECATION,
                    endpoint_path=path,
                    endpoint_method=method,
                    location="deprecated",
                    old_value=old_route.deprecated,
                    new_value=new_route.deprecated,
                )
            )

        # Compare parameters
        old_params = {(p.name, p.location): p for p in (
            old_route.path_params + old_route.query_params +
            old_route.header_params + old_route.cookie_params
        )}
        new_params = {(p.name, p.location): p for p in (
            new_route.path_params + new_route.query_params +
            new_route.header_params + new_route.cookie_params
        )}

        for key in set(new_params.keys()) - set(old_params.keys()):
            p = new_params[key]
            changes.append(
                DiffEntry(
                    change_category=ChangeCategory.NON_BREAKING if not p.required else ChangeCategory.BREAKING,
                    endpoint_path=path,
                    endpoint_method=method,
                    location=f"param.{p.location}.{p.name}",
                    new_value={"type": p.json_type, "required": p.required},
                )
            )

        for key in set(old_params.keys()) - set(new_params.keys()):
            p = old_params[key]
            changes.append(
                DiffEntry(
                    change_category=ChangeCategory.BREAKING if p.required else ChangeCategory.NON_BREAKING,
                    endpoint_path=path,
                    endpoint_method=method,
                    location=f"param.{p.location}.{p.name}",
                    old_value={"type": p.json_type, "required": p.required},
                )
            )

        for key in set(old_params.keys()) & set(new_params.keys()):
            op = old_params[key]
            np = new_params[key]
            if op.json_type != np.json_type:
                changes.append(
                    DiffEntry(
                        change_category=ChangeCategory.BREAKING,
                        endpoint_path=path,
                        endpoint_method=method,
                        location=f"param.{op.location}.{op.name}.type",
                        old_value=op.json_type,
                        new_value=np.json_type,
                    )
                )

        # Compare request/response schemas
        if old_route.request_body_schema != new_route.request_body_schema:
            changes.append(
                DiffEntry(
                    change_category=ChangeCategory.BREAKING,
                    endpoint_path=path,
                    endpoint_method=method,
                    location="request_body",
                    old_value=old_route.request_body_schema,
                    new_value=new_route.request_body_schema,
                )
            )

        if old_route.response_schema != new_route.response_schema:
            changes.append(
                DiffEntry(
                    change_category=ChangeCategory.BREAKING,
                    endpoint_path=path,
                    endpoint_method=method,
                    location="response",
                    old_value=old_route.response_schema,
                    new_value=new_route.response_schema,
                )
            )

        return changes
