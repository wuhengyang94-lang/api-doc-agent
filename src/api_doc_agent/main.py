"""CLI entry point — typer commands for generate, diff, validate, and watch."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console

from .config import AppConfig
from .pipeline import Pipeline
from .diff.report import (
    format_text_report,
    format_markdown_report,
    format_json_report,
)
from .generator.openapi import OpenAPIGenerator
from .utils.logging import (
    console,
    log_info,
    log_success,
    log_warning,
    log_error,
)

app = typer.Typer(
    name="api-doc",
    help="API Documentation Auto-Generation + Consistency Check Agent System",
    rich_markup_mode="rich",
)


@app.command()
def generate(
    source: list[str] = typer.Argument(
        ...,
        help="Source directories or files to scan for API routes",
    ),
    framework: str = typer.Option(
        "auto",
        "--framework",
        "-f",
        help="Web framework to target: auto, flask, fastapi",
    ),
    output: str = typer.Option(
        "./docs",
        "--output",
        "-o",
        help="Output directory for generated docs",
    ),
    fmt: str = typer.Option(
        "both",
        "--format",
        help="Output format: openapi, markdown, both",
    ),
    name: str = typer.Option(
        None,
        "--name",
        help="API name (defaults to auto-detected)",
    ),
    version: str = typer.Option(
        None,
        "--version",
        "-v",
        help="API version",
    ),
    base_url: str = typer.Option(
        None,
        "--base-url",
        help="API base URL",
    ),
    no_claude: bool = typer.Option(
        False,
        "--no-claude",
        help="Disable Claude API calls — run in pure local mode",
    ),
    config_file: Optional[str] = typer.Option(
        None,
        "--config",
        "-c",
        help="Path to config YAML file",
    ),
) -> None:
    """Generate OpenAPI 3.0 and/or Markdown API documentation from Python source code."""
    cli_overrides = {
        "source.paths": source,
        "source.framework": framework,
        "output.openapi_path": str(Path(output) / "openapi.yaml"),
        "output.markdown_path": str(Path(output) / "api.md"),
        "project.name": name,
        "project.version": version,
        "project.base_url": base_url,
    }
    if no_claude:
        cli_overrides["claude.api_key"] = ""

    config = AppConfig.load(config_file, {k: v for k, v in cli_overrides.items() if v is not None})

    log_info(f"Scanning source: {', '.join(source)}")
    log_info(f"Framework: {config.source.framework}")
    log_info(f"Output directory: {output}")

    pipeline = Pipeline(config)
    spec = asyncio.run(pipeline.run_generate())

    # Write outputs
    if fmt in ("openapi", "both"):
        yaml_path = pipeline.generate_openapi(spec)
        log_success(f"OpenAPI spec written to: {yaml_path}")

    if fmt in ("markdown", "both"):
        md_path = pipeline.generate_markdown(spec)
        log_success(f"Markdown docs written to: {md_path}")

    # Summary
    if spec.routes:
        route_count = len(spec.routes.routes)
        schema_count = len(spec.schemas)
        log_success(f"Done! Generated docs for {route_count} endpoints, {schema_count} schemas.")


@app.command()
def diff(
    source: list[str] = typer.Argument(
        ...,
        help="Source directories or files to scan",
    ),
    existing: str = typer.Option(
        ...,
        "--existing",
        "-e",
        help="Path to existing OpenAPI spec to compare against",
    ),
    output: Optional[str] = typer.Option(
        None,
        "--output",
        "-o",
        help="Write diff report to file (prints to stdout if not specified)",
    ),
    fmt: str = typer.Option(
        "markdown",
        "--format",
        help="Report format: markdown, json, text",
    ),
    fail_on_breaking: bool = typer.Option(
        False,
        "--fail-on-breaking",
        help="Exit with code 1 if breaking changes are detected (for CI)",
    ),
    no_claude: bool = typer.Option(
        False,
        "--no-claude",
        help="Disable Claude API calls",
    ),
    config_file: Optional[str] = typer.Option(
        None,
        "--config",
        "-c",
        help="Path to config YAML file",
    ),
) -> None:
    """Compare generated docs against an existing OpenAPI spec and report changes."""
    cli_overrides = {
        "source.paths": source,
        "output.openapi_path": existing,
        "diff.fail_on_breaking": fail_on_breaking,
        "diff.output_format": fmt,
    }
    if no_claude:
        cli_overrides["claude.api_key"] = ""

    config = AppConfig.load(config_file, {k: v for k, v in cli_overrides.items() if v is not None})
    # Override so existing spec path is what user provided
    config.output.openapi_path = existing

    log_info("Generating spec from source code...")
    pipeline = Pipeline(config)
    spec = asyncio.run(pipeline.run_generate())

    log_info(f"Comparing against existing spec: {existing}")
    report = asyncio.run(pipeline.run_diff(spec))

    # Format output
    formatters = {
        "text": format_text_report,
        "markdown": format_markdown_report,
        "json": format_json_report,
    }
    formatter = formatters.get(fmt, format_markdown_report)
    report_text = formatter(report)

    if output:
        Path(output).write_text(report_text, encoding="utf-8")
        log_success(f"Diff report written to: {output}")
    else:
        sys.stdout.write(report_text + "\n")

    # Summary
    breaking_count = len(report.breaking_changes)
    total_count = len(report.changes)
    log_info(
        f"[{report.impact_level.value.upper()} impact] {total_count} changes ({breaking_count} breaking)"
    )

    if fail_on_breaking and breaking_count > 0:
        log_error(f"Breaking changes detected: {breaking_count}")
        raise typer.Exit(code=1)


@app.command()
def validate(
    spec_path: str = typer.Argument(
        ...,
        help="Path to OpenAPI spec file to validate",
    ),
) -> None:
    """Validate an existing OpenAPI 3.0 spec for structural correctness."""
    path = Path(spec_path)
    if not path.exists():
        log_error(f"File not found: {spec_path}")
        raise typer.Exit(code=1)

    try:
        spec = OpenAPIGenerator.load_yaml(path)
        log_success(f"Valid OpenAPI spec: {spec.title} v{spec.version}")
        if spec.routes:
            log_info(f"Contains {len(spec.routes.routes)} routes, {len(spec.schemas)} schemas")
        else:
            log_warning("Spec loaded but contains no routes or schemas")
    except Exception as e:
        log_error(f"Spec validation failed: {e}")
        raise typer.Exit(code=1)


@app.command()
def watch(
    source: list[str] = typer.Argument(
        ...,
        help="Source directories to watch for changes",
    ),
    output: str = typer.Option(
        "./docs",
        "--output",
        "-o",
        help="Output directory",
    ),
    framework: str = typer.Option(
        "auto",
        "--framework",
        "-f",
        help="Web framework: auto, flask, fastapi",
    ),
    debounce: int = typer.Option(
        2,
        "--debounce",
        "-d",
        help="Debounce delay in seconds after file change",
    ),
    no_claude: bool = typer.Option(
        False,
        "--no-claude",
        help="Disable Claude API calls",
    ),
) -> None:
    """Watch source files and re-generate docs on changes."""
    try:
        from watchfiles import awatch
    except ImportError:
        log_error("watch mode requires 'watchfiles' package: pip install watchfiles")
        raise typer.Exit(code=1)

    log_info(f"Watching {', '.join(source)} for changes (debounce: {debounce}s)")

    async def _watch_loop() -> None:
        paths = [Path(p) for p in source]
        watch_dirs = [p for p in paths if p.is_dir()] or [p.parent for p in paths if p.is_file()]

        async for _changes in awatch(*watch_dirs):
            log_info("File change detected — regenerating docs...")
            cli_overrides = {
                "source.paths": source,
                "source.framework": framework,
                "output.openapi_path": str(Path(output) / "openapi.yaml"),
                "output.markdown_path": str(Path(output) / "api.md"),
            }
            if no_claude:
                cli_overrides["claude.api_key"] = ""

            config = AppConfig.load(None, {k: v for k, v in cli_overrides.items() if v is not None})
            pipeline = Pipeline(config)
            spec = await pipeline.run_generate()
            pipeline.generate_openapi(spec)
            pipeline.generate_markdown(spec)
            log_success(f"Docs updated ({len(spec.routes.routes) if spec.routes else 0} routes)")

    try:
        asyncio.run(_watch_loop())
    except KeyboardInterrupt:
        log_info("Watch mode stopped.")


def main() -> None:
    """Entry point for the api-doc CLI."""
    app()


if __name__ == "__main__":
    main()
