"""Pipeline orchestrator — sequences the three agents and generators."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from .config import AppConfig
from .models.spec import FullAPISpec
from .models.diff import DiffReport
from .claude.client import ClaudeClient, ClaudeConfig
from .parser.core import ASTWalker, ImportResolver
from .parser.flask import FlaskVisitor
from .parser.fastapi import FastAPIVisitor
from .parser.types import extract_pydantic_models, extract_dataclasses, extract_typed_dicts
from .agents.introspector import IntrospectorAgent
from .agents.schema_infer import SchemaInferenceAgent
from .agents.diff_agent import DiffAgent
from .generator.openapi import OpenAPIGenerator
from .generator.markdown import MarkdownGenerator
from .diff.report import (
    format_text_report,
    format_markdown_report,
    format_json_report,
)
from .utils.files import discover_source_files
from .utils.logging import log_info, log_success, log_warning, log_error, log_step


class Pipeline:
    """Orchestrates the full API doc generation and diff workflow."""

    def __init__(self, config: AppConfig) -> None:
        self._config = config
        self._claude = ClaudeClient(
            ClaudeConfig(
                api_key=config.claude.api_key,
                base_url=config.claude.base_url,
                model=config.claude.model,
                max_tokens=config.claude.max_tokens,
                temperature=config.claude.temperature,
                cache_responses=config.claude.cache_responses,
                cache_dir=config.claude.cache_dir,
            )
        )

    async def run_generate(self) -> FullAPISpec:
        """Run full generation pipeline: parse -> introspect -> infer schemas."""
        use_claude = bool(self._config.claude.api_key)
        if not use_claude:
            log_warning("No ANTHROPIC_API_KEY set — running in local-only mode")

        framework = self._config.source.framework

        # Step 1: Discover source files
        log_step(1, 3, "Discovering source files...")
        files = discover_source_files(
            self._config.source.paths,
            self._config.source.exclude,
        )
        log_success(f"Found {len(files)} Python files")

        # Step 2: AST Parsing
        log_step(2, 3, "Parsing routes and type definitions...")
        walker = ASTWalker()
        walker.register(FlaskVisitor())
        walker.register(FastAPIVisitor())
        parsed_routes, detected_framework = walker.walk(files)

        if not parsed_routes:
            log_warning("No routes detected in source files")
        else:
            log_success(f"Detected {len(parsed_routes)} routes ({detected_framework})")

        if framework == "auto":
            framework = detected_framework

        # Step 3: Introspection (Agent 1)
        log_step(3, 3, "Running Code Introspector agent..." + (" (Claude)" if use_claude else " (local)"))
        introspector = IntrospectorAgent(self._claude)
        route_table = await introspector.introspect(parsed_routes, framework, use_claude)

        # Step 4: Type extraction (local only)
        models = (
            extract_pydantic_models(files)
            + extract_dataclasses(files)
            + extract_typed_dicts(files)
        )
        if models:
            log_success(f"Extracted {len(models)} models/entities")

        # Step 5: Schema inference (Agent 2)
        schema_agent = SchemaInferenceAgent(self._claude)
        spec = await schema_agent.infer(
            route_table,
            models,
            title=self._config.project.name,
            version=self._config.project.version,
            use_claude=use_claude,
        )
        spec.description = self._config.project.description or spec.description
        spec.base_url = self._config.project.base_url

        log_success("API specification generated successfully")
        return spec

    def generate_openapi(self, spec: FullAPISpec) -> Path:
        """Generate OpenAPI YAML file from spec."""
        output_path = Path(self._config.output.openapi_path)
        generator = OpenAPIGenerator()
        generator.write_yaml(spec, output_path)
        return output_path

    def generate_markdown(self, spec: FullAPISpec) -> Path:
        """Generate Markdown API doc from spec."""
        output_path = Path(self._config.output.markdown_path)
        generator = MarkdownGenerator()
        generator.write(spec, output_path)
        return output_path

    async def run_diff(self, source_spec: FullAPISpec) -> DiffReport:
        """Run diff analysis against an existing OpenAPI spec."""
        existing_path = Path(self._config.output.openapi_path)
        if not existing_path.exists():
            log_warning(f"No existing spec found at {existing_path} — comparing against empty")
            existing = None
        else:
            existing = OpenAPIGenerator.load_yaml(existing_path)

        diff_agent = DiffAgent(self._claude)
        report = await diff_agent.analyze(source_spec, existing)
        report.generated_at = datetime.now(timezone.utc).isoformat()
        return report

    def validate_spec(self, spec_path: Path) -> bool:
        """Validate an OpenAPI spec file."""
        try:
            spec = OpenAPIGenerator.load_yaml(spec_path)
            return True
        except Exception as e:
            log_error(f"Spec validation failed: {e}")
            return False
