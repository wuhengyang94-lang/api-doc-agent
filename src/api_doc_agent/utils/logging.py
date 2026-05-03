"""Rich console logging with progress indicators."""

from __future__ import annotations

import sys
from contextlib import asynccontextmanager
from typing import AsyncIterator

from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, TimeElapsedColumn

console = Console(file=sys.stderr)


def log_info(msg: str) -> None:
    console.print(f"[bold blue]ℹ[/] {msg}")


def log_success(msg: str) -> None:
    console.print(f"[bold green]✓[/] {msg}")


def log_warning(msg: str) -> None:
    console.print(f"[bold yellow]⚠[/] {msg}")


def log_error(msg: str) -> None:
    console.print(f"[bold red]✗[/] {msg}")


def log_step(step: int, total: int, msg: str) -> None:
    console.print(f"[dim][{step}/{total}][/dim] {msg}")


@asynccontextmanager
async def progress_spinner(description: str) -> AsyncIterator[None]:
    """Show a Rich spinner while an async operation runs."""
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        TimeElapsedColumn(),
        console=console,
    ) as progress:
        task = progress.add_task(f"[dim]{description}[/dim]", total=None)
        try:
            yield
        finally:
            progress.stop_task(task)
            progress.remove_task(task)
