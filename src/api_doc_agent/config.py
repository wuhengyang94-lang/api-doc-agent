"""Three-tier config loading: defaults < YAML file < CLI flags < env vars."""

from __future__ import annotations

import os
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any

import yaml


@dataclass
class ProjectConfig:
    name: str = "API"
    version: str = "0.1.0"
    description: str = ""
    base_url: str = "http://localhost:8000"


@dataclass
class SourceConfig:
    paths: list[str] = field(default_factory=lambda: ["./src"])
    exclude: list[str] = field(
        default_factory=lambda: ["**/test_*", "**/__pycache__/**", "**/alembic/**", "**/migrations/**"]
    )
    framework: str = "auto"


@dataclass
class OutputConfig:
    openapi_path: str = "./docs/openapi.yaml"
    markdown_path: str = "./docs/api.md"
    include_examples: bool = True
    include_error_responses: bool = True


@dataclass
class ClaudeConfig:
    api_key: str = ""
    base_url: str | None = None
    model: str = "claude-sonnet-4-20250514"
    max_tokens: int = 4096
    temperature: float = 0.1
    cache_responses: bool = True
    cache_dir: str = ".claude_cache"


@dataclass
class DiffConfig:
    fail_on_breaking: bool = False
    output_format: str = "markdown"


@dataclass
class AppConfig:
    project: ProjectConfig = field(default_factory=ProjectConfig)
    source: SourceConfig = field(default_factory=SourceConfig)
    output: OutputConfig = field(default_factory=OutputConfig)
    claude: ClaudeConfig = field(default_factory=ClaudeConfig)
    diff: DiffConfig = field(default_factory=DiffConfig)

    @classmethod
    def load(
        cls,
        config_path: str | None = None,
        cli_overrides: dict[str, Any] | None = None,
    ) -> AppConfig:
        """Load with precedence: defaults < YAML file < CLI args < env vars."""
        config = cls()

        # 1. YAML file
        yaml_config = cls._find_and_load_yaml(config_path)
        if yaml_config:
            config = cls._merge_yaml(config, yaml_config)

        # 2. CLI overrides
        if cli_overrides:
            config = cls._apply_cli_overrides(config, cli_overrides)

        # 3. Environment variables (secrets)
        config.claude.api_key = os.environ.get("ANTHROPIC_API_KEY", config.claude.api_key)
        config.claude.base_url = os.environ.get("ANTHROPIC_BASE_URL") or config.claude.base_url

        return config

    @staticmethod
    def _find_and_load_yaml(config_path: str | None) -> dict | None:
        paths_to_try = []
        if config_path:
            paths_to_try.append(Path(config_path))
        paths_to_try.append(Path(".api-doc-agent.yaml"))
        paths_to_try.append(Path.home() / ".config" / "api-doc-agent" / "config.yaml")

        for p in paths_to_try:
            if p.exists():
                try:
                    with open(p, encoding="utf-8") as f:
                        return yaml.safe_load(f) or {}
                except Exception:
                    pass
        return None

    @staticmethod
    def _merge_yaml(config: AppConfig, yaml_data: dict) -> AppConfig:
        section_map = {
            "project": config.project,
            "source": config.source,
            "output": config.output,
            "claude": config.claude,
            "diff": config.diff,
        }
        for section_name, section_obj in section_map.items():
            if section_name in yaml_data:
                section_data = yaml_data[section_name]
                if isinstance(section_data, dict):
                    for f in fields(section_obj):
                        if f.name in section_data:
                            setattr(section_obj, f.name, section_data[f.name])
        return config

    @staticmethod
    def _apply_cli_overrides(config: AppConfig, overrides: dict) -> AppConfig:
        section_map = {
            "project": config.project,
            "source": config.source,
            "output": config.output,
            "claude": config.claude,
            "diff": config.diff,
        }
        for key, value in overrides.items():
            if value is None:
                continue
            # key format: section.field or just field
            if "." in key:
                section_name, field_name = key.split(".", 1)
                section = section_map.get(section_name)
                if section and hasattr(section, field_name):
                    setattr(section, field_name, value)
            else:
                # Try each section
                for section in section_map.values():
                    if hasattr(section, key):
                        setattr(section, key, value)
                        break
        return config
