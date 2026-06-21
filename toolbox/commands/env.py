"""Python virtual environment management commands."""

from __future__ import annotations

import click
from rich.console import Console

from toolbox import store, venv_manager

console = Console()


def _resolve_tool_or_exit(name: str) -> tuple[dict, dict]:
    data = store.load()
    tool = store.get_tool(name, data)
    if not tool:
        console.print(f"[red]Error:[/red] Tool '{name}' not found.")
        raise SystemExit(1)
    if tool.get("type") != "python":
        console.print(f"[yellow]Warning:[/yellow] '{name}' is type '{tool.get('type')}', not 'python'.")
    return tool, data


@click.group("env")
def env_group() -> None:
    """Manage per-tool Python virtual environments."""


@env_group.command("init")
@click.argument("tool")
@click.option("--python", "python_bin", default="python3", show_default=True,
              help="Python interpreter to create the venv with.")
def env_init(tool: str, python_bin: str) -> None:
    """Create a Python venv for TOOL."""
    t, data = _resolve_tool_or_exit(tool)
    console.print(f"Creating venv for '[bold]{tool}[/bold]' using {python_bin} ...")
    try:
        path = venv_manager.init_env(tool, python_bin)
    except Exception as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise SystemExit(1)

    store.update_tool(tool, {
        "env": {
            "enabled": True,
            "path": str(path),
            "python_bin": python_bin,
            "auto_install": t.get("env", {}).get("auto_install", False),
        }
    })
    console.print(f"[green]✓[/green] Venv created at {path}")


@env_group.command("install")
@click.argument("tool")
@click.option("--requirements", default="", help="Path to requirements.txt.")
def env_install(tool: str, requirements: str) -> None:
    """Install dependencies into TOOL's venv."""
    _resolve_tool_or_exit(tool)
    if not venv_manager.env_exists(tool):
        console.print(f"[red]Error:[/red] Venv not initialized. Run: toolbox env init {tool}")
        raise SystemExit(1)
    try:
        venv_manager.install_deps(tool, requirements or None)
        console.print(f"[green]✓[/green] Dependencies installed for '{tool}'.")
    except Exception as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise SystemExit(1)


@env_group.command("update")
@click.argument("tool")
def env_update(tool: str) -> None:
    """Upgrade outdated packages in TOOL's venv."""
    _resolve_tool_or_exit(tool)
    if not venv_manager.env_exists(tool):
        console.print(f"[red]Error:[/red] Venv not initialized. Run: toolbox env init {tool}")
        raise SystemExit(1)
    try:
        venv_manager.update_deps(tool)
        console.print(f"[green]✓[/green] Packages updated for '{tool}'.")
    except Exception as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise SystemExit(1)


@env_group.command("remove")
@click.argument("tool")
@click.option("--yes", is_flag=True, help="Skip confirmation.")
def env_remove(tool: str, yes: bool) -> None:
    """Delete TOOL's venv."""
    _resolve_tool_or_exit(tool)
    if not yes:
        click.confirm(f"Remove venv for '{tool}'?", abort=True)
    venv_manager.remove_env(tool)
    store.update_tool(tool, {"env": {"enabled": False, "path": ""}})
    console.print(f"[green]✓[/green] Venv removed for '{tool}'.")


@env_group.command("status")
@click.argument("tool")
def env_status(tool: str) -> None:
    """Show venv status for TOOL."""
    _resolve_tool_or_exit(tool)
    status = venv_manager.env_status(tool)
    console.print(f"[bold]{tool}[/bold] venv status:")
    console.print(f"  Exists  : {'[green]yes[/green]' if status['exists'] else '[red]no[/red]'}")
    console.print(f"  Path    : {status['path']}")
    if status["python_version"]:
        console.print(f"  Python  : {status['python_version']}")
