"""Core inventory commands: add, list, show, remove, edit, search."""

from __future__ import annotations

import difflib
import os
import subprocess
import tempfile
from pathlib import Path

import click
import yaml
from rich.console import Console
from rich.table import Table

from toolbox import store

console = Console()


_EXT_TO_TYPE: dict[str, str] = {
    ".sh": "bash",
    ".bash": "bash",
    ".zsh": "bash",
    ".py": "python",
    ".php": "php",
}


def _detect_type(path: Path) -> str | None:
    return _EXT_TO_TYPE.get(path.suffix.lower())


@click.command("add")
@click.argument("name")
@click.option("--path", "script_path", required=True, help="Path to the script file.")
@click.option(
    "--type", "tool_type",
    default=None,
    type=click.Choice(["bash", "python", "php"]),
    help="Script type. Auto-detected from extension if omitted (.sh/.bash→bash, .py→python, .php→php).",
)
@click.option("--desc", "description", default="", help="Short description of the tool.")
@click.option("--tags", default="", help="Comma-separated tags.")
def cmd_add(name: str, script_path: str, tool_type: str | None, description: str, tags: str) -> None:
    """Add a new tool to the inventory."""
    tag_list = [t.strip() for t in tags.split(",") if t.strip()] if tags else []
    resolved = Path(script_path).expanduser().resolve()
    if not resolved.exists():
        console.print(f"[yellow]Warning:[/yellow] Script path does not exist: {resolved}")

    # Auto-detect type from extension if not supplied
    if tool_type is None:
        tool_type = _detect_type(resolved)
        if tool_type is None:
            console.print(
                "[red]Error:[/red] Cannot detect script type from extension "
                f"'{resolved.suffix}'. Use --type bash|python|php."
            )
            raise SystemExit(1)
        console.print(f"[dim]Detected type:[/dim] {tool_type}")

    try:
        store.add_tool(name, str(resolved), tool_type, description, tag_list)
        console.print(f"[green]✓[/green] Tool '[bold]{name}[/bold]' added.")
    except ValueError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise SystemExit(1)


@click.command("list")
@click.option("--tag", default="", help="Filter by tag.")
def cmd_list(tag: str) -> None:
    """List all tools in the inventory."""
    data = store.load()
    tools = data["tools"]
    if tag:
        tools = [t for t in tools if tag in t.get("tags", [])]

    if not tools:
        console.print("[dim]No tools found.[/dim]")
        return

    table = Table(show_header=True, header_style="bold cyan")
    table.add_column("Name")
    table.add_column("Type")
    table.add_column("Managed")
    table.add_column("Description")
    table.add_column("Tags")

    for tool in tools:
        managed = "[green]✓[/green]" if tool.get("managed_by_repo") else "—"
        table.add_row(
            tool["name"],
            tool.get("type", "?"),
            managed,
            tool.get("description", ""),
            ", ".join(tool.get("tags", [])),
        )
    console.print(table)


@click.command("show")
@click.argument("name")
def cmd_show(name: str) -> None:
    """Show detailed info about a tool."""
    data = store.load()
    tool = store.resolve_tool(name, data)
    if not tool:
        _suggest_and_exit(name, data)

    console.print(f"\n[bold cyan]{tool['name']}[/bold cyan]")
    console.print(f"  Type        : {tool.get('type', '?')}")
    console.print(f"  Description : {tool.get('description', '')}")
    console.print(f"  Tags        : {', '.join(tool.get('tags', []))}")
    console.print(f"  Managed     : {tool.get('managed_by_repo', False)}")
    console.print(f"  Original    : {tool.get('source_path_original', '')}")
    if tool.get("source_path_repo"):
        console.print(f"  Repo path   : {tool['source_path_repo']}")
    console.print(f"  Aliases     : {', '.join(tool.get('aliases', []))}")

    snippets = tool.get("snippets", [])
    if snippets:
        console.print(f"\n  [bold]Snippets[/bold]")
        for s in snippets:
            console.print(f"    [{s['id']}] {s['title']}")
            console.print(f"         {s['cmd']}")

    recipes = tool.get("recipes", [])
    if recipes:
        console.print(f"\n  [bold]Recipes[/bold]")
        for r in recipes:
            env_str = ""
            if r.get("env"):
                env_str = " env=" + str(r["env"])
            console.print(f"    {r['name']:15} {r.get('cmd', '')}  cwd={r.get('cwd', '')} {env_str}")

    env_cfg = tool.get("env", {})
    if env_cfg.get("enabled"):
        console.print(f"\n  [bold]Python env[/bold]")
        console.print(f"    path       : {env_cfg.get('path', '')}")
        console.print(f"    python_bin : {env_cfg.get('python_bin', 'python3')}")
        console.print(f"    auto_install: {env_cfg.get('auto_install', False)}")
    console.print()


@click.command("remove")
@click.argument("name")
@click.option("--yes", is_flag=True, help="Skip confirmation.")
def cmd_remove(name: str, yes: bool) -> None:
    """Remove a tool from the inventory."""
    data = store.load()
    tool = store.get_tool(name, data)
    if not tool:
        _suggest_and_exit(name, data)

    if not yes:
        click.confirm(f"Remove tool '{name}'?", abort=True)
    try:
        store.remove_tool(name)
        console.print(f"[green]✓[/green] Tool '[bold]{name}[/bold]' removed.")
    except KeyError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise SystemExit(1)


@click.command("edit")
@click.argument("name")
def cmd_edit(name: str) -> None:
    """Open a tool's YAML entry in $EDITOR."""
    data = store.load()
    tool = store.get_tool(name, data)
    if not tool:
        _suggest_and_exit(name, data)

    editor = os.environ.get("EDITOR", "vi")
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yml", delete=False) as tmp:
        yaml.dump(tool, tmp, default_flow_style=False, allow_unicode=True, sort_keys=False)
        tmp_path = tmp.name

    subprocess.run([editor, tmp_path])

    with open(tmp_path) as fh:
        updated = yaml.safe_load(fh)
    os.unlink(tmp_path)

    if updated and isinstance(updated, dict):
        store.update_tool(name, updated)
        console.print(f"[green]✓[/green] Tool '[bold]{name}[/bold]' updated.")
    else:
        console.print("[yellow]No changes applied.[/yellow]")


@click.command("search")
@click.argument("query")
def cmd_search(query: str) -> None:
    """Search tools by name, description, or tags."""
    data = store.load()
    q = query.lower()
    results = []
    for tool in data["tools"]:
        haystack = " ".join([
            tool.get("name", ""),
            tool.get("description", ""),
            " ".join(tool.get("tags", [])),
        ]).lower()
        if q in haystack:
            results.append(tool)

    if not results:
        console.print(f"[dim]No tools matching '{query}'.[/dim]")
        return

    table = Table(show_header=True, header_style="bold cyan")
    table.add_column("Name")
    table.add_column("Type")
    table.add_column("Description")
    table.add_column("Tags")
    for tool in results:
        table.add_row(
            tool["name"],
            tool.get("type", "?"),
            tool.get("description", ""),
            ", ".join(tool.get("tags", [])),
        )
    console.print(table)


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _suggest_and_exit(name: str, data: dict) -> None:
    names = store.all_tool_names(data)
    suggestions = difflib.get_close_matches(name, names, n=3, cutoff=0.4)
    msg = f"[red]Error:[/red] Tool '{name}' not found."
    if suggestions:
        msg += f"\n  Did you mean: {', '.join(suggestions)}?"
    console.print(msg)
    raise SystemExit(1)
