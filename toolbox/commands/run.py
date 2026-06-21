"""toolbox run command."""

from __future__ import annotations

import difflib
import sys

import click
from rich.console import Console

from toolbox import executor, store

console = Console()


@click.command("run")
@click.argument("name")
@click.argument("extra_args", nargs=-1)
def cmd_run(name: str, extra_args: tuple[str, ...]) -> None:
    """Run a tool by name or alias, forwarding extra args."""
    data = store.load()
    tool = store.resolve_tool(name, data)
    if not tool:
        names = store.all_tool_names(data) + list(store.all_aliases(data).keys())
        suggestions = difflib.get_close_matches(name, names, n=3, cutoff=0.4)
        msg = f"[red]Error:[/red] No tool or alias named '{name}'."
        if suggestions:
            msg += f"\n  Did you mean: {', '.join(suggestions)}?"
        console.print(msg)
        raise SystemExit(1)

    try:
        code = executor.run_tool(tool, extra_args)
        sys.exit(code)
    except ValueError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise SystemExit(1)
