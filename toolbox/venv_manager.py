"""Python virtual environment lifecycle manager for Toolbox."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

ENVS_DIR = Path(os.environ.get("TOOLBOX_ENVS_DIR", Path.home() / ".local" / "share" / "toolbox" / "envs"))


def env_path(tool_name: str) -> Path:
    return ENVS_DIR / tool_name


def env_exists(tool_name: str) -> bool:
    p = env_path(tool_name)
    return (p / "bin" / "python").exists()


def init_env(tool_name: str, python_bin: str = "python3") -> Path:
    """Create a venv for the tool. Returns the env path."""
    path = env_path(tool_name)
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([python_bin, "-m", "venv", str(path)], check=True)
    return path


def install_deps(tool_name: str, requirements: str | Path | None = None) -> None:
    """Install dependencies into the tool's venv."""
    pip = env_path(tool_name) / "bin" / "pip"
    if not pip.exists():
        raise RuntimeError(f"Venv for '{tool_name}' not initialized. Run: toolbox env init {tool_name}")
    if requirements:
        req_path = Path(requirements).expanduser().resolve()
        subprocess.run([str(pip), "install", "-r", str(req_path)], check=True)
    else:
        subprocess.run([str(pip), "install", "--upgrade", "pip"], check=True)


def update_deps(tool_name: str) -> None:
    """Upgrade all installed packages in the tool's venv."""
    pip = env_path(tool_name) / "bin" / "pip"
    if not pip.exists():
        raise RuntimeError(f"Venv for '{tool_name}' not initialized.")
    result = subprocess.run(
        [str(pip), "list", "--outdated", "--format=freeze"],
        capture_output=True, text=True, check=False,
    )
    pkgs = [line.split("==")[0] for line in result.stdout.splitlines() if "==" in line]
    if pkgs:
        subprocess.run([str(pip), "install", "--upgrade"] + pkgs, check=True)


def remove_env(tool_name: str) -> None:
    """Delete the venv for a tool."""
    path = env_path(tool_name)
    if path.exists():
        shutil.rmtree(path)


def env_status(tool_name: str) -> dict:
    """Return status info dict about the env."""
    path = env_path(tool_name)
    exists = env_exists(tool_name)
    python_bin = str(path / "bin" / "python") if exists else None
    version = None
    if exists:
        result = subprocess.run(
            [python_bin, "--version"], capture_output=True, text=True, check=False
        )
        version = result.stdout.strip() or result.stderr.strip()
    return {
        "exists": exists,
        "path": str(path),
        "python_version": version,
    }
