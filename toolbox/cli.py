"""Toolbox CLI entry point."""

from __future__ import annotations

import click

from toolbox.commands.inventory import cmd_add, cmd_list, cmd_show, cmd_remove, cmd_edit, cmd_search
from toolbox.commands.run import cmd_run
from toolbox.commands.alias import alias_group
from toolbox.commands.snippet import snippet_group
from toolbox.commands.recipe import recipe_group
from toolbox.commands.env import env_group
from toolbox.commands.repo import (
    repo_group,
    config_group,
    cmd_backup,
    cmd_sync,
    cmd_status,
    cmd_history,
    cmd_restore,
    cmd_gc,
    cmd_doctor,
)


@click.group()
@click.version_option(package_name="toolbox")
def cli() -> None:
    """Toolbox — manage your custom scripts and utility tools."""


# Core inventory
cli.add_command(cmd_add, name="add")
cli.add_command(cmd_list, name="list")
cli.add_command(cmd_show, name="show")
cli.add_command(cmd_remove, name="remove")
cli.add_command(cmd_edit, name="edit")
cli.add_command(cmd_search, name="search")

# Execution
cli.add_command(cmd_run, name="run")

# Groups
cli.add_command(alias_group)
cli.add_command(snippet_group)
cli.add_command(recipe_group)
cli.add_command(env_group)
cli.add_command(repo_group)
cli.add_command(config_group)

# Repo-adjacent top-level commands
cli.add_command(cmd_backup, name="backup")
cli.add_command(cmd_sync, name="sync")
cli.add_command(cmd_status, name="status")
cli.add_command(cmd_history, name="history")
cli.add_command(cmd_restore, name="restore")
cli.add_command(cmd_gc, name="gc")
cli.add_command(cmd_doctor, name="doctor")
