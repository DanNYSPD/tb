"""Script execution engine for Toolbox."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from toolbox import venv_manager


def execution_path(tool: dict[str, Any]) -> str:
    """Return the correct script path respecting repo-authoritative policy."""
    if tool.get("managed_by_repo") and tool.get("source_path_repo"):
        return tool["source_path_repo"]
    return tool.get("source_path_original", "")


def build_command(tool: dict[str, Any], extra_args: tuple[str, ...]) -> list[str]:
    """Build the command list to execute a tool."""
    script = execution_path(tool)
    if not script:
        raise ValueError(f"No executable path found for tool '{tool['name']}'.")

    tool_type = tool.get("type", "bash")
    env_cfg = tool.get("env", {})

    if tool_type == "bash":
        return ["bash", script] + list(extra_args)

    if tool_type == "python":
        python_bin = _resolve_python(tool, env_cfg)
        return [python_bin, script] + list(extra_args)

    if tool_type == "php":
        return ["php", script] + list(extra_args)

    raise ValueError(f"Unsupported tool type '{tool_type}'.")


def _resolve_python(tool: dict[str, Any], env_cfg: dict[str, Any]) -> str:
    """Return the python interpreter to use for a python tool."""
    if env_cfg.get("enabled") and env_cfg.get("path"):
        venv_python = Path(env_cfg["path"]) / "bin" / "python"
        if venv_python.exists():
            return str(venv_python)
    # fallback: check if venv exists on disk even if metadata not set
    if venv_manager.env_exists(tool["name"]):
        return str(venv_manager.env_path(tool["name"]) / "bin" / "python")
    return env_cfg.get("python_bin", "python3")


def run_tool(tool: dict[str, Any], extra_args: tuple[str, ...]) -> int:
    """Execute a tool and return its exit code."""
    cmd = build_command(tool, extra_args)
    result = subprocess.run(cmd)
    return result.returncode


def run_recipe(tool: dict[str, Any], recipe: dict[str, Any], extra_args: tuple[str, ...]) -> int:
    """Execute a recipe and return its exit code."""
    cmd_str = recipe.get("cmd", "")
    if not cmd_str:
        raise ValueError(f"Recipe '{recipe['name']}' has no cmd defined.")

    # Append extra args
    if extra_args:
        cmd_str = cmd_str + " " + " ".join(extra_args)

    cwd = recipe.get("cwd") or None
    env_overrides: dict[str, str] = recipe.get("env") or {}

    env = os.environ.copy()
    env.update({k: str(v) for k, v in env_overrides.items()})

    result = subprocess.run(cmd_str, shell=True, cwd=cwd, env=env)
    return result.returncode
