# API Doc Agent

> Claude-powered API documentation auto-generation + consistency check agent system.

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

## Problem

Backend APIs change constantly. Documentation rots. Traditional approaches fail:

- **Manual docs** — developers skip them under deadline pressure; accuracy decays within weeks
- **Regex/comment-based tools** — fragile, miss type constraints, produce generic descriptions
- **Pure LLM** — hallucinates endpoints, lacks structural guarantees

**API Doc Agent** solves this with a hybrid architecture: **local AST parsing guarantees structural correctness; Claude agents provide semantic enrichment** (descriptions, examples, migration notes).

## Architecture: Three-Agent Pipeline

```
Source Code → AST Parser (local) → Agent 1: Introspector → Agent 2: Schema Inferrer → Generator → OpenAPI + Markdown
                                                                              ↓
                                                        Agent 3: Diff Agent → Diff Report
```

| Agent | Local (always runs) | Claude (optional) |
|-------|---------------------|-------------------|
| **Introspector** | Route extraction, docstring parsing, param detection | Endpoint descriptions, tags, deprecation flags |
| **Schema Inferrer** | Python→JSON Schema type mapping, Pydantic constraint translation | Field descriptions, realistic examples, format hints |
| **Diff Agent** | Deep structural comparison, breaking/non-breaking classification | Human-readable change summaries, migration notes |

**Key design decision:** Claude only handles the reasoning layer. Without an API key (`--no-claude`), the system still produces structurally valid OpenAPI 3.0 — just with weaker descriptions.

## Quick Start

### 1. Install

```bash
pip install -e ".[dev]"
```

### 2. Set API Key (optional)

```bash
export ANTHROPIC_API_KEY=sk-ant-...
```

Skip this for local-only mode (`--no-claude`).

### 3. Generate Docs

```bash
# Full pipeline (AST + Claude)
api-doc generate ./src --framework fastapi

# Local-only mode (no API calls, no cost)
api-doc generate ./src --framework fastapi --no-claude
```

### 4. Diff Against Existing Spec

```bash
api-doc diff ./src --existing ./docs/openapi.yaml
```

### 5. CI Integration

```bash
# Fail CI if breaking changes detected
api-doc diff ./src --existing ./docs/openapi.yaml --fail-on-breaking
```

### 6. Watch Mode

```bash
api-doc watch ./src --output ./docs
```

## Configuration

Copy and customize `.api-doc-agent.yaml` in your project root:

```yaml
project:
  name: "My API"
  version: "1.0.0"
  base_url: "https://api.example.com/v1"

source:
  paths: ["./src"]
  exclude: ["**/test_*", "**/migrations/**"]
  framework: "auto"  # auto | flask | fastapi

output:
  openapi_path: "./docs/openapi.yaml"
  markdown_path: "./docs/api.md"

claude:
  model: "claude-sonnet-4-20250514"
  max_tokens: 4096
  cache_responses: true
```

Three-tier precedence: **defaults < YAML file < CLI flags < env vars**

## Supported Frameworks

- **Flask** — `@app.route()`, `@bp.route()`, MethodView subclasses
- **FastAPI** — `@app.get()`, `@router.post()`, path params, query params, Depends
- **Auto-detect** — registers both visitors, first match claims the file

## Supported Model Types

- Pydantic v1/v2 (`BaseModel`, `Field()` with constraints)
- stdlib `dataclasses`
- `TypedDict` (typing + typing_extensions)

## Output Formats

### OpenAPI 3.0 (YAML/JSON)
- Validates against the official OpenAPI 3.0 schema
- `$ref` deduplication for shared schemas
- Security schemes, tags, deprecation markers

### Markdown
- Endpoints summary table
- Full parameter tables (name, type, required, default, description)
- Schema reference section with field-level detail

## Project Structure

```
src/api_doc_agent/
├── main.py              # CLI entry (typer): generate, diff, validate, watch
├── config.py            # Three-tier config loading
├── pipeline.py          # Orchestrator: sequences agents + generators
├── models/              # Data structures: RouteInfo, SchemaInfo, FullAPISpec
├── parser/              # Pure-local AST analysis (zero API calls)
│   ├── core.py          # ASTWalker, ImportResolver, ParsedRoute
│   ├── flask.py         # Flask @route extractor
│   ├── fastapi.py       # FastAPI @get/@post extractor
│   ├── types.py         # Pydantic/dataclass/TypedDict field extraction
│   └── docstrings.py    # Google/NumPy/Sphinx docstring parser
├── agents/              # Three Claude agents
│   ├── introspector.py  # Agent 1: route descriptions + tags
│   ├── schema_infer.py  # Agent 2: JSON Schema + examples
│   └── diff_agent.py    # Agent 3: diff analysis + migration notes
├── claude/              # Claude API integration
│   ├── client.py        # Async wrapper (retry, cache, structured output)
│   └── prompts.py       # System prompt templates
├── generator/           # Output generators
│   ├── openapi.py       # FullAPISpec → OpenAPI 3.0 YAML/JSON
│   └── markdown.py      # FullAPISpec → Markdown
├── diff/                # Diff engine
│   ├── comparator.py    # Deep structural comparison
│   └── report.py        # text/markdown/json report formatters
└── utils/               # file discovery, logging, cache
```

## Testing

```bash
pytest tests/ -v
```

43 tests covering: docstring parsing, Flask/FastAPI route extraction, type extraction, agent introspection, schema inference, diff comparison, OpenAPI generation, and Markdown generation.

## License

MIT
