# codechi:test rit
"""Resolve bare manifest names while preserving the caller's original argv."""
from argparse import Namespace

import pytest

from dan.cli.resolve_and_route_away import resolve_and_route_away
from dan.testing.commands import commands


@pytest.mark.parametrize("name", ["moot", "ghost"])
def test_say_routes_bare_team_names(tmp_path, name):
    ports = commands()
    manifest = tmp_path / "placed/moot.toml"
    link = tmp_path / "teams/moot.toml"
    ports.files.ensure_folder(manifest.parent)
    ports.files.ensure_folder(link.parent)
    ports.files.write_text(manifest, "")
    ports.files.symlink(link, manifest)
    argv = ["say", name, "general", "Orc-Codeteam", "NOTE", "Kong", "hello"]
    expected = str(link) if name == "moot" else name
    ports.route_away.return_value = True
    args = Namespace(cmd="say", manifest=name)
    assert resolve_and_route_away(ports, args, tmp_path, argv.copy())
    assert args.manifest == expected
    ports.route_away.assert_called_once_with(tmp_path, expected, argv)
