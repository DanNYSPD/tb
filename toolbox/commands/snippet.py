"""Snippet management commands."""

from __future__ import annotations

import click
from rich.console import Console
from rich.table import Table

from toolbox import store

console = Console()


def _next_snippet_id(snippets: list[dict]) -> str:
    existing = {s["id"] for s in snippets}
    n = 1
    while f"snip-{n}" in existing:
        n += 1
    return f"snip-{n}"


def _resolve_tool_or_exit(name: str) -> tuple[dict, dict]:
    data = store.load()
    tool = store.get_tool(name, data)
    if not tool:
        console.print(f"[red]Error:[/red] Tool '{name}' not found.")
        raise SystemExit(1)
    return tool, data


@click.group("snippet")
def snippet_group() -> None:
    """Manage usage snippets for tools."""


@snippet_group.command("add")
@click.argument("tool")
@click.option("--title", required=True, help="Snippet title.")
@click.option("--cmd", required=True, help="Example command/usage string.")
def snippet_add(tool: str, title: str, cmd: str) -> None:
    """Add a usage snippet to TOOL."""
    t, data = _resolve_tool_or_exit(tool)
    snippets: list[dict] = t.setdefault("snippets", [])
    snip_id = _next_snippet_id(snippets)
    snippets.append({"id": snip_id, "title": title, "cmd": cmd})
    store.save(data)
    console.print(f"[green]✓[/green] Snippet \\[{snip_id}] added to '{tool}'.")


@snippet_group.command("remove")
@click.argument("tool")
@click.argument("snippet_id")
def snippet_remove(tool: str, snippet_id: str) -> None:
    """Remove a snippet from TOOL."""
    t, data = _resolve_tool_or_exit(tool)
    before = len(t.get("snippets", []))
    t["snippets"] = [s for s in t.get("snippets", []) if s["id"] != snippet_id]
    if len(t["snippets"]) == before:
        console.print(f"[red]Error:[/red] Snippet '{snippet_id}' not found in '{tool}'.")
        raise SystemExit(1)
    store.save(data)
    console.print(f"[green]✓[/green] Snippet '{snippet_id}' removed from '{tool}'.")


@snippet_group.command("list")
@click.argument("tool")
def snippet_list(tool: str) -> None:
    """List snippets for TOOL."""
    t, _ = _resolve_tool_or_exit(tool)
    snippets = t.get("snippets", [])
    if not snippets:
        console.print(f"[dim]No snippets for '{tool}'.[/dim]")
        return
    table = Table(show_header=True, header_style="bold cyan")
    table.add_column("ID")
    table.add_column("Title")
    table.add_column("Command")
    for s in snippets:
        table.add_row(s["id"], s["title"], s["cmd"])
    console.print(table)
