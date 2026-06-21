"""YAML-backed metadata store for Toolbox."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Optional

import yaml

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

CONFIG_DIR = Path(os.environ.get("TOOLBOX_CONFIG_DIR", Path.home() / ".config" / "toolbox"))
TOOLS_FILE = CONFIG_DIR / "tools.yml"

EMPTY_STORE: dict[str, Any] = {
    "version": 2,
    "config": {
        "repo": {
            "path": "",
            "default_branch": "main",
            "auto_commit": True,
        }
    },
    "tools": [],
}


# ---------------------------------------------------------------------------
# Load / Save
# ---------------------------------------------------------------------------

def load() -> dict[str, Any]:
    """Load the tools.yml store, creating it if absent."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    if not TOOLS_FILE.exists():
        save(EMPTY_STORE.copy())
    with TOOLS_FILE.open() as fh:
        data = yaml.safe_load(fh) or {}
    # Ensure required top-level keys exist (forward-compat migration)
    data.setdefault("version", 2)
    data.setdefault("config", EMPTY_STORE["config"])
    data.setdefault("tools", [])
    return data


def save(data: dict[str, Any]) -> None:
    """Persist the store to disk."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with TOOLS_FILE.open("w") as fh:
        yaml.safe_dump(data, fh, default_flow_style=False, allow_unicode=True, sort_keys=False)


# ---------------------------------------------------------------------------
# Tool CRUD
# ---------------------------------------------------------------------------

def _empty_tool(name: str) -> dict[str, Any]:
    return {
        "name": name,
        "type": "bash",
        "description": "",
        "tags": [],
        "source_path_original": "",
        "source_path_repo": "",
        "managed_by_repo": False,
        "version_strategy": "external-authoritative",
        "onboarded_at": None,
        "aliases": [],
        "snippets": [],
        "recipes": [],
        "env": {
            "enabled": False,
            "path": "",
            "python_bin": "python3",
            "auto_install": False,
        },
    }


def get_tool(name: str, data: Optional[dict] = None) -> Optional[dict[str, Any]]:
    """Return tool dict by name, or None if not found."""
    if data is None:
        data = load()
    for tool in data["tools"]:
        if tool["name"] == name:
            return tool
    return None


def get_tool_by_alias(alias: str, data: Optional[dict] = None) -> Optional[dict[str, Any]]:
    """Return the tool that owns the given alias, or None."""
    if data is None:
        data = load()
    for tool in data["tools"]:
        if alias in tool.get("aliases", []):
            return tool
    return None


def resolve_tool(name_or_alias: str, data: Optional[dict] = None) -> Optional[dict[str, Any]]:
    """Resolve name or alias → tool dict. Exact name wins."""
    if data is None:
        data = load()
    tool = get_tool(name_or_alias, data)
    if tool:
        return tool
    return get_tool_by_alias(name_or_alias, data)


def all_tool_names(data: Optional[dict] = None) -> list[str]:
    if data is None:
        data = load()
    return [t["name"] for t in data["tools"]]


def all_aliases(data: Optional[dict] = None) -> dict[str, str]:
    """Return mapping {alias: tool_name} for all tools."""
    if data is None:
        data = load()
    result: dict[str, str] = {}
    for tool in data["tools"]:
        for alias in tool.get("aliases", []):
            result[alias] = tool["name"]
    return result


def add_tool(
    name: str,
    path: str,
    tool_type: str,
    description: str,
    tags: list[str],
) -> dict[str, Any]:
    """Add a new tool and return the created entry."""
    data = load()
    if get_tool(name, data):
        raise ValueError(f"Tool '{name}' already exists.")
    entry = _empty_tool(name)
    entry["type"] = tool_type
    entry["description"] = description
    entry["tags"] = list(tags)
    entry["source_path_original"] = str(Path(path).expanduser().resolve())
    data["tools"].append(entry)
    save(data)
    return entry


def update_tool(name: str, updates: dict[str, Any]) -> dict[str, Any]:
    """Apply key-value updates to a tool entry and save."""
    data = load()
    for tool in data["tools"]:
        if tool["name"] == name:
            _deep_update(tool, updates)
            save(data)
            return tool
    raise KeyError(f"Tool '{name}' not found.")


def remove_tool(name: str) -> None:
    """Remove a tool by name."""
    data = load()
    before = len(data["tools"])
    data["tools"] = [t for t in data["tools"] if t["name"] != name]
    if len(data["tools"]) == before:
        raise KeyError(f"Tool '{name}' not found.")
    save(data)


# ---------------------------------------------------------------------------
# Config helpers
# ---------------------------------------------------------------------------

def get_config(key: str, data: Optional[dict] = None) -> Any:
    """Get a dotted config key, e.g. 'repo.path'."""
    if data is None:
        data = load()
    parts = key.split(".")
    node: Any = data.get("config", {})
    for part in parts:
        if not isinstance(node, dict):
            return None
        node = node.get(part)
    return node


def set_config(key: str, value: Any) -> None:
    """Set a dotted config key, e.g. 'repo.path'."""
    data = load()
    parts = key.split(".")
    node: dict = data.setdefault("config", {})
    for part in parts[:-1]:
        node = node.setdefault(part, {})
    node[parts[-1]] = value
    save(data)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _deep_update(target: dict, source: dict) -> dict:
    for k, v in source.items():
        if isinstance(v, dict) and isinstance(target.get(k), dict):
            _deep_update(target[k], v)
        else:
            target[k] = v
    return target
