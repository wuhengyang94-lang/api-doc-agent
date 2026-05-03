"""Formatted diff report output (text, markdown, json)."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from ..models.diff import DiffReport, DiffEntry, ChangeCategory


def format_text_report(report: DiffReport) -> str:
    lines = [
        f"═" * 60,
        f"API Diff Report",
        f"═" * 60,
        f"",
        f"Generated: {report.generated_spec_title}",
        f"Existing:  {report.existing_spec_title or '(none)'}",
        f"Impact:    {report.impact_level.value.upper()}",
        f"Changes:   {len(report.changes)} total ({len(report.breaking_changes)} breaking)",
        f"",
        report.summary,
        f"",
    ]

    for change in report.changes:
        icon = _icon(change.change_category)
        lines.append(f"  {icon} [{change.change_category.value}] {change.endpoint_method} {change.endpoint_path}")
        lines.append(f"     Location: {change.location}")
        if change.description:
            lines.append(f"     {change.description}")
        if change.old_value is not None:
            lines.append(f"     Old: {change.old_value}")
        if change.new_value is not None:
            lines.append(f"     New: {change.new_value}")
        if change.migration_note:
            lines.append(f"     Migration: {change.migration_note}")
        lines.append("")

    return "\n".join(lines)


def format_markdown_report(report: DiffReport) -> str:
    lines = [
        f"# API Diff Report",
        f"",
        f"| | |",
        f"|---|---|",
        f"| **Generated** | {report.generated_spec_title} |",
        f"| **Existing** | {report.existing_spec_title or '(none)'} |",
        f"| **Impact** | **{report.impact_level.value.upper()}** |",
        f"| **Changes** | {len(report.changes)} total ({len(report.breaking_changes)} breaking) |",
        f"| **Generated at** | {report.generated_at or datetime.now(timezone.utc).isoformat()} |",
        f"",
        f"## Summary",
        f"",
        report.summary,
        f"",
    ]

    if report.breaking_changes:
        lines.append("## Breaking Changes")
        lines.append("")
        for c in report.breaking_changes:
            lines.append(f"- **{c.endpoint_method} {c.endpoint_path}** — `{c.location}`")
            if c.description:
                lines.append(f"  - {c.description}")
            if c.migration_note:
                lines.append(f"  - *Migration:* {c.migration_note}")
        lines.append("")

    lines.append("## All Changes")
    lines.append("")
    lines.append("| Category | Endpoint | Location | Description |")
    lines.append("|----------|----------|----------|-------------|")
    for c in report.changes:
        ep = f"{c.endpoint_method} {c.endpoint_path}"
        desc = (c.description or "").replace("\n", " ")[:80]
        lines.append(f"| {c.change_category.value} | {ep} | `{c.location}` | {desc} |")

    return "\n".join(lines)


def format_json_report(report: DiffReport) -> str:
    data = {
        "generated_spec_title": report.generated_spec_title,
        "existing_spec_title": report.existing_spec_title,
        "impact_level": report.impact_level.value,
        "summary": report.summary,
        "generated_at": report.generated_at,
        "total_changes": len(report.changes),
        "breaking_changes": len(report.breaking_changes),
        "changes": [
            {
                "category": c.change_category.value,
                "endpoint": f"{c.endpoint_method} {c.endpoint_path}",
                "location": c.location,
                "old_value": c.old_value,
                "new_value": c.new_value,
                "description": c.description,
                "migration_note": c.migration_note,
            }
            for c in report.changes
        ],
    }
    return json.dumps(data, indent=2, ensure_ascii=False)


def _icon(category: ChangeCategory) -> str:
    return {
        ChangeCategory.ADDED: "+",
        ChangeCategory.REMOVED: "-",
        ChangeCategory.BREAKING: "!",
        ChangeCategory.NON_BREAKING: "~",
        ChangeCategory.DEPRECATION: "D",
    }.get(category, "?")
