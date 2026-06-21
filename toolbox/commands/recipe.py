"""Recipe management commands."""

from __future__ import annotations

import sys

import click
from rich.console import Console
from rich.table import Table

from toolbox import executor, store

console = Console()


def _resolve_tool_or_exit(name: str) -> tuple[dict, dict]:
    data = store.load()
    tool = store.get_tool(name, data)
    if not tool:
        console.print(f"[red]Error:[/red] Tool '{name}' not found.")
        raise SystemExit(1)
    return tool, data


@click.group("recipe")
def recipe_group() -> None:
    """Manage and run recipes (predefined invocations) for tools."""


@recipe_group.command("add")
@click.argument("tool")
@click.argument("recipe_name")
@click.option("--cmd", required=True, help="Command string to execute.")
@click.option("--cwd", default="", help="Working directory for the recipe.")
@click.option("--env", "env_pairs", multiple=True, metavar="KEY=VAL", help="Environment variable(s).")
def recipe_add(tool: str, recipe_name: str, cmd: str, cwd: str, env_pairs: tuple[str, ...]) -> None:
    """Add a recipe to TOOL."""
    t, data = _resolve_tool_or_exit(tool)
    recipes: list[dict] = t.setdefault("recipes", [])

    if any(r["name"] == recipe_name for r in recipes):
        console.print(f"[red]Error:[/red] Recipe '{recipe_name}' already exists in '{tool}'.")
        raise SystemExit(1)

    env_dict: dict[str, str] = {}
    for pair in env_pairs:
        if "=" not in pair:
            console.print(f"[red]Error:[/red] Invalid env format '{pair}'. Expected KEY=VAL.")
            raise SystemExit(1)
        k, v = pair.split("=", 1)
        env_dict[k] = v

    recipes.append({"name": recipe_name, "cmd": cmd, "cwd": cwd or None, "env": env_dict})
    store.save(data)
    console.print(f"[green]✓[/green] Recipe '[bold]{recipe_name}[/bold]' added to '{tool}'.")


@recipe_group.command("remove")
@click.argument("tool")
@click.argument("recipe_name")
def recipe_remove(tool: str, recipe_name: str) -> None:
    """Remove a recipe from TOOL."""
    t, data = _resolve_tool_or_exit(tool)
    before = len(t.get("recipes", []))
    t["recipes"] = [r for r in t.get("recipes", []) if r["name"] != recipe_name]
    if len(t["recipes"]) == before:
        console.print(f"[red]Error:[/red] Recipe '{recipe_name}' not found in '{tool}'.")
        raise SystemExit(1)
    store.save(data)
    console.print(f"[green]✓[/green] Recipe '{recipe_name}' removed from '{tool}'.")


@recipe_group.command("list")
@click.argument("tool")
def recipe_list(tool: str) -> None:
    """List recipes for TOOL."""
    t, _ = _resolve_tool_or_exit(tool)
    recipes = t.get("recipes", [])
    if not recipes:
        console.print(f"[dim]No recipes for '{tool}'.[/dim]")
        return
    table = Table(show_header=True, header_style="bold cyan")
    table.add_column("Name")
    table.add_column("Command")
    table.add_column("CWD")
    table.add_column("Env")
    for r in recipes:
        env_str = ", ".join(f"{k}={v}" for k, v in (r.get("env") or {}).items())
        table.add_row(r["name"], r.get("cmd", ""), r.get("cwd") or "", env_str)
    console.print(table)


@recipe_group.command("run")
@click.argument("target")  # format: <tool>:<recipe>
@click.argument("extra_args", nargs=-1)
def recipe_run(target: str, extra_args: tuple[str, ...]) -> None:
    """Run a recipe as TOOL:RECIPE_NAME [-- extra args]."""
    if ":" not in target:
        console.print("[red]Error:[/red] Target must be in format <tool>:<recipe>.")
        raise SystemExit(1)

    tool_name, recipe_name = target.split(":", 1)
    data = store.load()
    tool = store.get_tool(tool_name, data)
    if not tool:
        console.print(f"[red]Error:[/red] Tool '{tool_name}' not found.")
        raise SystemExit(1)

    recipe = next((r for r in tool.get("recipes", []) if r["name"] == recipe_name), None)
    if not recipe:
        console.print(f"[red]Error:[/red] Recipe '{recipe_name}' not found in '{tool_name}'.")
        raise SystemExit(1)

    try:
        code = executor.run_recipe(tool, recipe, extra_args)
        sys.exit(code)
    except ValueError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise SystemExit(1)
