"""Alias management commands."""

from __future__ import annotations

import click
from rich.console import Console
from rich.table import Table

from toolbox import store

console = Console()


@click.group("alias")
def alias_group() -> None:
    """Manage aliases for tools."""


@alias_group.command("add")
@click.argument("alias")
@click.argument("tool")
@click.option("--force", is_flag=True, help="Overwrite existing alias.")
def alias_add(alias: str, tool: str, force: bool) -> None:
    """Map ALIAS to TOOL."""
    data = store.load()
    existing = store.get_tool_by_alias(alias, data)
    if existing and not force:
        console.print(
            f"[red]Error:[/red] Alias '{alias}' already maps to '{existing['name']}'."
            " Use --force to overwrite."
        )
        raise SystemExit(1)

    target = store.get_tool(tool, data)
    if not target:
        console.print(f"[red]Error:[/red] Tool '{tool}' not found.")
        raise SystemExit(1)

    # Remove alias from any previous owner
    if existing and force:
        existing["aliases"].remove(alias)

    if alias not in target["aliases"]:
        target["aliases"].append(alias)
    store.save(data)
    console.print(f"[green]✓[/green] Alias '[bold]{alias}[/bold]' → '{tool}'")


@alias_group.command("remove")
@click.argument("alias")
def alias_remove(alias: str) -> None:
    """Remove an alias."""
    data = store.load()
    tool = store.get_tool_by_alias(alias, data)
    if not tool:
        console.print(f"[red]Error:[/red] Alias '{alias}' not found.")
        raise SystemExit(1)
    tool["aliases"].remove(alias)
    store.save(data)
    console.print(f"[green]✓[/green] Alias '[bold]{alias}[/bold]' removed.")


@alias_group.command("list")
def alias_list() -> None:
    """List all aliases."""
    data = store.load()
    aliases = store.all_aliases(data)
    if not aliases:
        console.print("[dim]No aliases defined.[/dim]")
        return
    table = Table(show_header=True, header_style="bold cyan")
    table.add_column("Alias")
    table.add_column("Tool")
    for alias, tool_name in sorted(aliases.items()):
        table.add_row(alias, tool_name)
    console.print(table)
