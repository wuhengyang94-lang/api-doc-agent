"""File discovery utilities using glob patterns."""

from __future__ import annotations

import fnmatch
from pathlib import Path


def discover_source_files(
    paths: list[str],
    exclude_patterns: list[str] | None = None,
) -> list[Path]:
    """Discover Python files given source paths and exclusion patterns.

    Args:
        paths: Directories or file paths to scan.
        exclude_patterns: glob patterns to exclude (e.g., "**/test_*", "**/__pycache__/**").

    Returns:
        Sorted list of absolute paths to .py files.
    """
    if exclude_patterns is None:
        exclude_patterns = []

    result: list[Path] = []
    for raw_path in paths:
        p = Path(raw_path).resolve()
        if not p.exists():
            continue

        if p.is_file():
            if p.suffix == ".py" and not _is_excluded(p, exclude_patterns):
                result.append(p)
        elif p.is_dir():
            for py_file in sorted(p.rglob("*.py")):
                if not _is_excluded(py_file, exclude_patterns):
                    result.append(py_file)

    return result


def _is_excluded(file_path: Path, patterns: list[str]) -> bool:
    path_str = str(file_path)
    for pattern in patterns:
        if fnmatch.fnmatch(path_str, pattern):
            return True
        # Also check relative components
        for part in file_path.parts:
            if fnmatch.fnmatch(part, pattern.strip("*/")):
                return True
    return False
