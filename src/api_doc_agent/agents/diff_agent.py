"""Agent 3: Diff Agent — enriches structural diffs with human-readable explanations."""

from __future__ import annotations

from ..models.diff import DiffEntry, DiffReport, ChangeCategory, ImpactLevel
from ..models.spec import FullAPISpec
from ..claude.client import ClaudeClient
from ..claude.prompts import DIFF_AGENT_PROMPT
from ..diff.comparator import SpecComparator
from .base import BaseAgent


class DiffAgent(BaseAgent):
    """Analyzes differences between two API specifications.

    Local (no Claude):
    - Full structural comparison via SpecComparator
    - Deterministic breaking/non-breaking classification

    Claude:
    - Human-readable change descriptions
    - Migration notes for breaking changes
    - Overall impact assessment
    """

    def __init__(self, client: ClaudeClient) -> None:
        super().__init__(client)
        self._comparator = SpecComparator()

    async def analyze(
        self,
        generated: FullAPISpec,
        existing: FullAPISpec | None = None,
        use_claude: bool = True,
    ) -> DiffReport:
        """Run the full diff analysis pipeline.

        If existing is None, compare against an empty spec (i.e., everything is "added").
        """
        # Phase 1: Local structural comparison (always runs)
        if existing is None:
            existing = FullAPISpec(
                title="(none)",
                version="0.0.0",
            )

        raw_changes = self._comparator.compare(existing, generated)

        # Build report
        changes = [
            DiffEntry(
                change_category=c.change_category,
                endpoint_path=c.endpoint_path,
                endpoint_method=c.endpoint_method,
                location=c.location,
                old_value=c.old_value,
                new_value=c.new_value,
            )
            for c in raw_changes
        ]

        breaking = [c for c in changes if c.change_category == ChangeCategory.BREAKING]
        impact = self._compute_impact(breaking, changes)

        report = DiffReport(
            generated_spec_title=generated.title,
            existing_spec_title=existing.title,
            changes=changes,
            breaking_changes=breaking,
            summary=self._build_local_summary(changes),
            impact_level=impact,
            generated_at="",  # filled in by pipeline
        )

        # Phase 2: Claude enrichment
        if use_claude and changes:
            try:
                report = await self._enrich_with_claude(report)
            except Exception:
                pass

        return report

    def _compute_impact(
        self, breaking: list[DiffEntry], all_changes: list[DiffEntry]
    ) -> ImpactLevel:
        if not breaking:
            return ImpactLevel.LOW
        if len(breaking) >= 5 or any(
            "response" in c.location and "removed" in c.change_category.value
            for c in breaking
        ):
            return ImpactLevel.HIGH
        return ImpactLevel.MEDIUM

    def _build_local_summary(self, changes: list[DiffEntry]) -> str:
        if not changes:
            return "No changes detected between the two API specifications."
        added = sum(1 for c in changes if c.change_category == ChangeCategory.ADDED)
        removed = sum(1 for c in changes if c.change_category == ChangeCategory.REMOVED)
        breaking = sum(1 for c in changes if c.change_category == ChangeCategory.BREAKING)
        non_breaking = sum(1 for c in changes if c.change_category == ChangeCategory.NON_BREAKING)
        parts = []
        if added:
            parts.append(f"{added} additions")
        if removed:
            parts.append(f"{removed} removals")
        if breaking:
            parts.append(f"{breaking} breaking changes")
        if non_breaking:
            parts.append(f"{non_breaking} non-breaking changes")
        return f"Found {', '.join(parts)} across the API specification."

    async def _enrich_with_claude(self, report: DiffReport) -> DiffReport:
        """Call Claude to generate human-readable descriptions and migration notes."""
        prompt = DIFF_AGENT_PROMPT
        user_msg = f"Analyze these API changes:\n{self._format_diff_changes_json(report.changes)}"

        result = await self._client.complete_structured(prompt, user_msg)

        # Merge Claude results
        claude_changes = result.get("changes", [])
        change_map = {
            (c.get("endpoint_path"), c.get("endpoint_method"), c.get("location")): c
            for c in claude_changes
        }

        for diff in report.changes:
            key = (diff.endpoint_path, diff.endpoint_method, diff.location)
            cc = change_map.get(key, {})
            if cc.get("description"):
                diff.description = cc["description"]
            if cc.get("migration_note"):
                diff.migration_note = cc["migration_note"]
            if cc.get("change_category"):
                try:
                    diff.change_category = ChangeCategory(cc["change_category"])
                except ValueError:
                    pass

        if result.get("summary"):
            report.summary = result["summary"]
        if result.get("impact_level"):
            try:
                report.impact_level = ImpactLevel(result["impact_level"])
            except ValueError:
                pass

        return report
