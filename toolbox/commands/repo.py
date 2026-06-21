"""Repo, backup, sync, status, history, restore, gc, doctor commands."""

from __future__ import annotations

import datetime
import shutil
import shlex
import subprocess
from pathlib import Path

import click
from rich.console import Console
from rich.table import Table

from toolbox import git_ops, store

console = Console()

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _repo_path_or_exit() -> Path:
    path = store.get_config("repo.path")
    if not path:
        console.print(
            "[red]Error:[/red] No repo path configured.\n"
            "  Run: toolbox repo init --path <path>  or  toolbox config set repo.path <path>"
        )
        raise SystemExit(1)
    return Path(path).expanduser().resolve()


def _ext_for_type(tool_type: str) -> str:
    return {"bash": "sh", "python": "py", "php": "php"}.get(tool_type, "sh")


def _backup_single(tool: dict, repo: Path, mode: str, data: dict) -> None:
    """Copy or move a tool's script into the repo. Mutates tool dict."""
    if tool.get("managed_by_repo"):
        console.print(f"[yellow]  '{tool['name']}' is already managed by repo, skipping.[/yellow]")
        return

    src = Path(tool.get("source_path_original", ""))
    if not src.exists():
        console.print(f"[red]  Error:[/red] Source not found: {src}")
        return

    ext = _ext_for_type(tool.get("type", "bash"))
    dest_dir = repo / "tools" / tool["name"]
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"script.{ext}"

    if mode == "move":
        shutil.move(str(src), str(dest))
    else:
        shutil.copy2(str(src), str(dest))

    # Update metadata
    tool["managed_by_repo"] = True
    tool["source_path_repo"] = str(dest)
    tool["version_strategy"] = "repo-authoritative"
    tool["onboarded_at"] = datetime.datetime.utcnow().isoformat() + "Z"

    # Git add + commit
    repo_str = str(repo)
    git_ops.git_add(repo_str, str(dest))

    # Also update catalog
    _write_catalog(repo, data)
    catalog_path = repo / "catalog" / "tools.yml"
    git_ops.git_add(repo_str, str(catalog_path))

    try:
        git_ops.git_commit(repo_str, f"onboard(tool): {tool['name']} into managed repository")
    except subprocess.CalledProcessError as exc:
        console.print(f"[red]  Git commit failed:[/red] {exc.stderr}")
        console.print("  [dim]Tip: Manually commit or rollback changes in the repo.[/dim]")
        return

    console.print(f"[green]  ✓[/green] '{tool['name']}' backed up → {dest}")


def _write_catalog(repo: Path, data: dict) -> None:
    import yaml
    catalog_dir = repo / "catalog"
    catalog_dir.mkdir(parents=True, exist_ok=True)
    with (catalog_dir / "tools.yml").open("w") as fh:
        yaml.safe_dump(data, fh, default_flow_style=False, allow_unicode=True, sort_keys=False)


# ---------------------------------------------------------------------------
# repo group
# ---------------------------------------------------------------------------

@click.group("repo")
def repo_group() -> None:
    """Initialize and manage the tool repository."""


@repo_group.command("init")
@click.option("--path", "repo_path", required=True, help="Local path for the repo.")
@click.option("--branch", default="main", show_default=True, help="Default branch name.")
def repo_init(repo_path: str, branch: str) -> None:
    """Initialize a git repository for tool storage."""
    path = Path(repo_path).expanduser().resolve()
    if git_ops.is_git_repo(path):
        console.print(f"[yellow]Repo already initialized at {path}[/yellow]")
    else:
        git_ops.git_init(path, branch)
        console.print(f"[green]✓[/green] Git repo initialized at {path} (branch: {branch})")

    store.set_config("repo.path", str(path))
    store.set_config("repo.default_branch", branch)
    console.print(f"[green]✓[/green] Config updated: repo.path={path}")


# ---------------------------------------------------------------------------
# config group
# ---------------------------------------------------------------------------

@click.group("config")
def config_group() -> None:
    """Get or set Toolbox configuration values."""


@config_group.command("set")
@click.argument("key")
@click.argument("value")
def config_set(key: str, value: str) -> None:
    """Set a configuration key (e.g. repo.path)."""
    store.set_config(key, value)
    console.print(f"[green]✓[/green] config {key} = {value}")


@config_group.command("get")
@click.argument("key")
def config_get(key: str) -> None:
    """Get a configuration value."""
    val = store.get_config(key)
    if val is None:
        console.print(f"[dim](not set)[/dim]")
    else:
        console.print(str(val))


# ---------------------------------------------------------------------------
# backup
# ---------------------------------------------------------------------------

@click.command("backup")
@click.argument("target")  # tool name or 'all'
@click.option("--copy", "mode", flag_value="copy", default=True, help="Copy the script (default).")
@click.option("--move", "mode", flag_value="move", help="Move the script.")
def cmd_backup(target: str, mode: str) -> None:
    """Back up a tool (or all tools) into the managed repository."""
    repo = _repo_path_or_exit()
    if not git_ops.is_git_repo(repo):
        console.print(f"[red]Error:[/red] {repo} is not a git repo. Run: toolbox repo init --path {repo}")
        raise SystemExit(1)

    data = store.load()

    if target == "all":
        tools = [t for t in data["tools"] if not t.get("managed_by_repo")]
        if not tools:
            console.print("[dim]All tools are already managed by repo.[/dim]")
            return
        for tool in tools:
            _backup_single(tool, repo, mode, data)
    else:
        tool = store.get_tool(target, data)
        if not tool:
            console.print(f"[red]Error:[/red] Tool '{target}' not found.")
            raise SystemExit(1)
        _backup_single(tool, repo, mode, data)

    store.save(data)


# ---------------------------------------------------------------------------
# sync
# ---------------------------------------------------------------------------

@click.command("sync")
@click.argument("tool")
def cmd_sync(tool: str) -> None:
    """Sync (git add + commit) the latest state of a managed tool."""
    data = store.load()
    t = store.get_tool(tool, data)
    if not t:
        console.print(f"[red]Error:[/red] Tool '{tool}' not found.")
        raise SystemExit(1)
    if not t.get("managed_by_repo"):
        console.print(f"[yellow]'{tool}' is not managed by repo. Use 'toolbox backup {tool}' first.[/yellow]")
        raise SystemExit(1)

    repo = _repo_path_or_exit()
    script = t["source_path_repo"]
    git_ops.git_add(str(repo), script)
    try:
        git_ops.git_commit(str(repo), f"sync(tool): {tool}")
        console.print(f"[green]✓[/green] '{tool}' synced to repo.")
    except subprocess.CalledProcessError:
        console.print("[yellow]Nothing to commit (working tree clean).[/yellow]")


# ---------------------------------------------------------------------------
# status
# ---------------------------------------------------------------------------

@click.command("status")
@click.argument("tool", required=False, default=None)
def cmd_status(tool: str | None) -> None:
    """Show version-control status for a tool or all tools."""
    repo_path = store.get_config("repo.path")
    repo = Path(repo_path).expanduser().resolve() if repo_path else None

    data = store.load()
    tools = [store.get_tool(tool, data)] if tool else data["tools"]

    if tool and not tools[0]:
        console.print(f"[red]Error:[/red] Tool '{tool}' not found.")
        raise SystemExit(1)

    table = Table(show_header=True, header_style="bold cyan")
    table.add_column("Tool")
    table.add_column("Managed")
    table.add_column("Script exists")
    table.add_column("Git dirty")

    for t in tools:
        if not t:
            continue
        managed = "[green]yes[/green]" if t.get("managed_by_repo") else "no"
        script_path = t.get("source_path_repo") if t.get("managed_by_repo") else t.get("source_path_original")
        exists = "[green]yes[/green]" if script_path and Path(script_path).exists() else "[red]no[/red]"
        dirty = "—"
        if t.get("managed_by_repo") and repo and git_ops.is_git_repo(repo):
            dirty = "[yellow]dirty[/yellow]" if git_ops.git_is_dirty(repo) else "[green]clean[/green]"
        table.add_row(t["name"], managed, exists, dirty)

    console.print(table)
    if repo and git_ops.is_git_repo(repo):
        ahead_behind = git_ops.git_ahead_behind(repo)
        if ahead_behind:
            console.print(f"\n  Remote: {ahead_behind}")


# ---------------------------------------------------------------------------
# history
# ---------------------------------------------------------------------------

@click.command("history")
@click.argument("tool")
@click.option("-n", default=10, show_default=True, help="Number of commits to show.")
def cmd_history(tool: str, n: int) -> None:
    """Show git commit history for a tool."""
    data = store.load()
    t = store.get_tool(tool, data)
    if not t:
        console.print(f"[red]Error:[/red] Tool '{tool}' not found.")
        raise SystemExit(1)
    if not t.get("managed_by_repo"):
        console.print(f"[yellow]'{tool}' is not managed by repo.[/yellow]")
        raise SystemExit(1)

    repo = _repo_path_or_exit()
    log = git_ops.git_log(str(repo), t.get("source_path_repo"), n=n)
    if not log:
        console.print("[dim]No commits found.[/dim]")
    else:
        console.print(log)


# ---------------------------------------------------------------------------
# restore
# ---------------------------------------------------------------------------

@click.command("restore")
@click.argument("tool")
@click.option("--rev", required=True, help="Git commit hash or tag to restore.")
def cmd_restore(tool: str, rev: str) -> None:
    """Restore a tool's script to a specific git revision."""
    data = store.load()
    t = store.get_tool(tool, data)
    if not t:
        console.print(f"[red]Error:[/red] Tool '{tool}' not found.")
        raise SystemExit(1)
    if not t.get("managed_by_repo"):
        console.print(f"[yellow]'{tool}' is not managed by repo.[/yellow]")
        raise SystemExit(1)

    repo = _repo_path_or_exit()
    try:
        git_ops.git_restore(str(repo), t["source_path_repo"], rev)
        console.print(f"[green]✓[/green] '{tool}' restored to {rev}.")
    except subprocess.CalledProcessError as exc:
        console.print(f"[red]Error:[/red] {exc.stderr}")
        raise SystemExit(1)


# ---------------------------------------------------------------------------
# gc originals
# ---------------------------------------------------------------------------

@click.command("gc")
@click.argument("target")  # only 'originals' supported
@click.option("--yes", is_flag=True, help="Skip confirmation.")
def cmd_gc(target: str, yes: bool) -> None:
    """Garbage collect original script files for managed tools (rename to .legacy)."""
    if target != "originals":
        console.print("[red]Error:[/red] Only 'originals' target is supported.")
        raise SystemExit(1)

    data = store.load()
    candidates = [
        t for t in data["tools"]
        if t.get("managed_by_repo") and t.get("source_path_original")
        and Path(t["source_path_original"]).exists()
    ]

    if not candidates:
        console.print("[dim]No original files to clean up.[/dim]")
        return

    console.print(f"Will rename {len(candidates)} original file(s) to .legacy:")
    for t in candidates:
        console.print(f"  {t['source_path_original']}")

    if not yes:
        click.confirm("Proceed?", abort=True)

    for t in candidates:
        src = Path(t["source_path_original"])
        legacy = src.with_suffix(src.suffix + ".legacy")
        src.rename(legacy)
        console.print(f"  [green]✓[/green] {src} → {legacy}")


# ---------------------------------------------------------------------------
# doctor
# ---------------------------------------------------------------------------

@click.command("doctor")
def cmd_doctor() -> None:
    """Check Toolbox health: metadata, paths, interpreters, git repo."""
    import shutil as _shutil
    issues: list[str] = []
    data = store.load()
    tools = data["tools"]

    # Duplicate names
    names = [t["name"] for t in tools]
    if len(names) != len(set(names)):
        issues.append("Duplicate tool names detected.")

    # Duplicate aliases
    all_aliases: list[str] = []
    for t in tools:
        all_aliases.extend(t.get("aliases", []))
    if len(all_aliases) != len(set(all_aliases)):
        issues.append("Duplicate aliases detected.")

    for t in tools:
        name = t["name"]

        # Missing script
        script = t.get("source_path_repo") if t.get("managed_by_repo") else t.get("source_path_original")
        if not script or not Path(script).exists():
            issues.append(f"[{name}] Script file missing: {script}")

        # Managed but no repo path
        if t.get("managed_by_repo") and not t.get("source_path_repo"):
            issues.append(f"[{name}] managed_by_repo=true but source_path_repo is empty.")

        # Interpreter check
        tool_type = t.get("type", "bash")
        interpreter = {"bash": "bash", "python": "python3", "php": "php"}.get(tool_type)
        if interpreter and not _shutil.which(interpreter):
            issues.append(f"[{name}] Interpreter '{interpreter}' not found in PATH.")

    # Repo health
    repo_path = store.get_config("repo.path")
    if repo_path:
        repo = Path(repo_path).expanduser().resolve()
        if not repo.exists():
            issues.append(f"Configured repo path does not exist: {repo}")
        elif not git_ops.is_git_repo(repo):
            issues.append(f"Configured repo path is not a git repo: {repo}")

    if issues:
        console.print("[bold red]✗ Doctor found issues:[/bold red]")
        for issue in issues:
            console.print(f"  • {issue}")
        raise SystemExit(1)
    else:
        console.print("[bold green]✓ All checks passed.[/bold green]")
