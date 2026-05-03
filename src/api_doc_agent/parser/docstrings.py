"""Parse Python docstrings (Google, NumPy, Sphinx styles)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class ParsedDocstring:
    short_description: str = ""
    long_description: str = ""
    params: dict[str, str] = field(default_factory=dict)
    returns: str = ""
    raises: list[tuple[str, str]] = field(default_factory=list)  # (type, description)
    deprecated: bool = False


def parse_docstring(raw: str | None) -> ParsedDocstring:
    """Parse a docstring into structured components.

    Handles Google, NumPy, and Sphinx styles via heuristics.
    """
    if not raw:
        return ParsedDocstring()

    lines = _clean_lines(raw)
    if not lines:
        return ParsedDocstring()

    result = ParsedDocstring()

    # Detect deprecation
    full_text = " ".join(lines).lower()
    if any(kw in full_text for kw in ("deprecated", "deprecation warning", ".. deprecated::")):
        result.deprecated = True

    # Short description: first non-empty line
    result.short_description = lines[0]

    # Find section boundaries
    sections = _split_sections(lines)

    # Long description: everything before the first section
    section_start = min(sections.values()) if sections else len(lines)
    if section_start > 1:
        long_lines = lines[1:section_start]
        result.long_description = " ".join(l for l in long_lines if l).strip()

    # Parse Args / Parameters
    for key in ("args:", "arguments:", "parameters:", "params:"):
        if key in sections:
            result.params = _parse_param_section(lines, sections[key])
            break

    # Parse Returns
    for key in ("returns:", "return:"):
        if key in sections:
            result.returns = _parse_returns_section(lines, sections[key])
            break

    # Parse Raises
    for key in ("raises:", "raise:"):
        if key in sections:
            result.raises = _parse_raises_section(lines, sections[key])
            break

    # Check for deprecation in Sphinx directive
    if ".. deprecated::" in raw:
        result.deprecated = True

    return result


def _clean_lines(raw: str) -> list[str]:
    lines = raw.strip().split("\n")
    # Strip leading whitespace uniformly
    lines = [line.strip() for line in lines]
    return lines


def _split_sections(lines: list[str]) -> dict[str, int]:
    """Find section headers and return {section_name: line_index}."""
    sections = {}
    section_names = {
        "args:", "arguments:", "parameters:", "params:",
        "returns:", "return:",
        "raises:", "raise:",
        "yields:", "yield:",
        "note:", "notes:",
        "example:", "examples:",
        "warns:", "warning:", "warnings:",
        "see also:", "see:",
        "todo:", "todos:",
    }
    for i, line in enumerate(lines):
        lower = line.lower().strip(" :")
        if lower in section_names:
            sections[lower] = i
    return sections


def _parse_param_section(lines: list[str], start: int) -> dict[str, str]:
    """Parse Google/NumPy-style parameter section."""
    params = {}
    # Google style: "    name (type): description"
    # NumPy style: "    name : type\n        description"
    i = start + 1
    while i < len(lines):
        line = lines[i]
        if not line:
            i += 1
            continue
        if line.lower().strip(" :") in {
            "returns:", "return:", "raises:", "raise:", "yields:", "yield:",
            "note:", "notes:", "example:", "examples:", "warns:", "warning:",
            "see also:", "todo:", "todos:", "args:", "arguments:", "parameters:",
        }:
            break
        match = re.match(r"^(\w+)\s*\(?([^)]*)\)?\s*:\s*(.*)", line)
        if match:
            name = match.group(1)
            desc = match.group(3)
            params[name] = desc
        else:
            match2 = re.match(r"^(\w+)\s*:\s*(.*)", line)
            if match2:
                name = match2.group(1)
                desc = match2.group(2)
                params[name] = desc
        i += 1
    return params


def _parse_returns_section(lines: list[str], start: int) -> str:
    parts = []
    i = start + 1
    while i < len(lines):
        line = lines[i]
        if not line:
            i += 1
            continue
        lower = line.lower().strip(" :")
        if lower in {
            "raises:", "raise:", "args:", "arguments:", "parameters:", "params:",
            "yields:", "yield:", "note:", "notes:", "example:", "examples:",
            "warns:", "warning:", "see also:", "todo:", "todos:",
        }:
            break
        # Skip type annotation like "    str: description"
        cleaned = re.sub(r"^\w+\s*:\s*", "", line)
        if cleaned:
            parts.append(cleaned)
        i += 1
    return " ".join(parts)


def _parse_raises_section(lines: list[str], start: int) -> list[tuple[str, str]]:
    raises = []
    i = start + 1
    while i < len(lines):
        line = lines[i]
        if not line:
            i += 1
            continue
        lower = line.lower().strip(" :")
        if lower in {
            "returns:", "return:", "args:", "arguments:", "parameters:", "params:",
            "yields:", "yield:", "note:", "notes:", "example:", "examples:",
            "warns:", "warning:", "see also:", "todo:", "todos:",
        }:
            break
        match = re.match(r"^(\w+)\s*:\s*(.*)", line)
        if match:
            raises.append((match.group(1), match.group(2)))
        i += 1
    return raises
