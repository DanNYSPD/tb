"""Git subprocess helpers for Toolbox."""

from __future__ import annotations

import subprocess
from pathlib import Path


def _run(args: list[str], cwd: str | Path | None = None, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(args, cwd=str(cwd) if cwd else None, check=check, capture_output=True, text=True)


def is_git_repo(path: str | Path) -> bool:
    result = _run(["git", "-C", str(path), "rev-parse", "--is-inside-work-tree"], check=False)
    return result.returncode == 0


def git_init(path: str | Path, branch: str = "main") -> None:
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    _run(["git", "init", "-b", branch, str(path)])


def git_add(repo: str | Path, filepath: str | Path) -> None:
    _run(["git", "-C", str(repo), "add", str(filepath)])


def git_commit(repo: str | Path, message: str) -> None:
    # Configure a default identity if not set (CI/fresh environments)
    env_check = _run(["git", "-C", str(repo), "config", "user.email"], check=False)
    if not env_check.stdout.strip():
        _run(["git", "-C", str(repo), "config", "user.email", "toolbox@localhost"])
        _run(["git", "-C", str(repo), "config", "user.name", "Toolbox"])
    _run(["git", "-C", str(repo), "commit", "-m", message])


def git_status(repo: str | Path, filepath: str | Path | None = None) -> str:
    args = ["git", "-C", str(repo), "status", "--short"]
    if filepath:
        args.append(str(filepath))
    result = _run(args, check=False)
    return result.stdout.strip()


def git_log(repo: str | Path, filepath: str | Path | None = None, n: int = 10) -> str:
    args = ["git", "-C", str(repo), "log", f"-{n}", "--oneline"]
    if filepath:
        args += ["--", str(filepath)]
    result = _run(args, check=False)
    return result.stdout.strip()


def git_restore(repo: str | Path, filepath: str | Path, rev: str) -> None:
    _run(["git", "-C", str(repo), "checkout", rev, "--", str(filepath)])


def git_ahead_behind(repo: str | Path) -> str:
    """Return a short string like '+2 -1' or '' if no remote."""
    result = _run(
        ["git", "-C", str(repo), "rev-list", "--left-right", "--count", "HEAD...@{u}"],
        check=False,
    )
    if result.returncode != 0:
        return "(no remote)"
    parts = result.stdout.strip().split()
    if len(parts) == 2:
        return f"+{parts[0]} ahead, -{parts[1]} behind"
    return ""


def git_is_dirty(repo: str | Path) -> bool:
    result = _run(["git", "-C", str(repo), "status", "--porcelain"], check=False)
    return bool(result.stdout.strip())
