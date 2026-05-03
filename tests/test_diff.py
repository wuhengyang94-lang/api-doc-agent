"""Tests for the diff engine (comparator + report)."""

from __future__ import annotations

from api_doc_agent.models.route import RouteInfo, RouteTable
from api_doc_agent.models.schema import SchemaInfo
from api_doc_agent.models.spec import FullAPISpec
from api_doc_agent.models.diff import ChangeCategory, ImpactLevel
from api_doc_agent.diff.comparator import SpecComparator
from api_doc_agent.diff.report import (
    format_text_report,
    format_markdown_report,
    format_json_report,
)
from api_doc_agent.models.diff import DiffReport, DiffEntry


class TestSpecComparator:
    def test_empty_compare(self):
        cmp = SpecComparator()
        old = FullAPISpec(title="Old", version="1.0")
        new = FullAPISpec(title="New", version="2.0")
        changes = cmp.compare(old, new)
        assert len(changes) == 0

    def test_added_route(self):
        cmp = SpecComparator()
        old = FullAPISpec(title="Old", version="1.0")
        new = FullAPISpec(
            title="New", version="2.0",
            routes=RouteTable(
                routes=[RouteInfo(path="/test", method="GET", function_name="test", module="")],
                framework="fastapi",
            ),
        )
        changes = cmp.compare(old, new)
        added = [c for c in changes if c.change_category == ChangeCategory.ADDED]
        assert len(added) == 1
        assert added[0].endpoint_path == "/test"

    def test_removed_route(self):
        cmp = SpecComparator()
        old = FullAPISpec(
            title="Old", version="1.0",
            routes=RouteTable(
                routes=[RouteInfo(path="/test", method="GET", function_name="test", module="")],
                framework="fastapi",
            ),
        )
        new = FullAPISpec(title="New", version="2.0")
        changes = cmp.compare(old, new)
        removed = [c for c in changes if c.change_category == ChangeCategory.REMOVED]
        assert len(removed) == 1
        assert removed[0].endpoint_path == "/test"

    def test_description_change(self):
        cmp = SpecComparator()
        old_route = RouteInfo(
            path="/test", method="GET", function_name="test", module="",
            description="Old description",
        )
        new_route = RouteInfo(
            path="/test", method="GET", function_name="test", module="",
            description="New description",
        )
        old = FullAPISpec(
            title="Old", version="1.0",
            routes=RouteTable(routes=[old_route], framework="fastapi"),
        )
        new = FullAPISpec(
            title="New", version="2.0",
            routes=RouteTable(routes=[new_route], framework="fastapi"),
        )
        changes = cmp.compare(old, new)
        desc_changes = [c for c in changes if c.location == "description"]
        assert len(desc_changes) == 1
        assert desc_changes[0].change_category == ChangeCategory.NON_BREAKING

    def test_added_schema(self):
        cmp = SpecComparator()
        old = FullAPISpec(title="Old", version="1.0")
        new = FullAPISpec(
            title="New", version="2.0",
            schemas={"NewModel": SchemaInfo(name="NewModel", type="object", fields=[])},
        )
        changes = cmp.compare(old, new)
        schema_changes = [c for c in changes if "schema" in c.location]
        assert len(schema_changes) > 0


class TestDiffReportFormatters:
    def test_text_format(self):
        report = DiffReport(
            generated_spec_title="New",
            existing_spec_title="Old",
            changes=[
                DiffEntry(
                    change_category=ChangeCategory.ADDED,
                    endpoint_path="/users",
                    endpoint_method="GET",
                    location="endpoint",
                ),
            ],
            summary="One endpoint added.",
            impact_level=ImpactLevel.LOW,
        )
        text = format_text_report(report)
        assert "New" in text
        assert "Old" in text
        assert "/users" in text

    def test_markdown_format(self):
        report = DiffReport(
            generated_spec_title="New",
            existing_spec_title="Old",
            changes=[
                DiffEntry(
                    change_category=ChangeCategory.BREAKING,
                    endpoint_path="/users",
                    endpoint_method="POST",
                    location="response",
                    description="Response type changed",
                ),
            ],
            summary="Breaking change.",
            impact_level=ImpactLevel.HIGH,
        )
        md = format_markdown_report(report)
        assert "Breaking Changes" in md
        assert "/users" in md
        assert "HIGH" in md

    def test_json_format(self):
        import json
        report = DiffReport(
            generated_spec_title="New",
            changes=[],
            summary="No changes.",
            impact_level=ImpactLevel.LOW,
        )
        data = json.loads(format_json_report(report))
        assert data["impact_level"] == "low"
        assert data["total_changes"] == 0
