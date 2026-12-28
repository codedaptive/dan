# codechi:test rit
"""Plugin paths expand relative to the current home."""
import json

from dan.paths.install_root import install_root
from dan.plugin.config_path import config_path
from dan.plugin.configured_teams import configured_teams
from dan.plugin.cmd_startup import cmd_startup
from dan.testing.commands import plugin_inputs
from dan.testing.team import SAVE_PUSH_OFF


def test_plugin_config_path_expands_home():
    ports = plugin_inputs(environ={"HERDR_PLUGIN_CONFIG_DIR": "~/cfg"})
    assert config_path(ports) == ports.files.home / "cfg/teams.toml"


def test_plugin_startup_log_expands_home():
    ports = plugin_inputs(environ={"HERDR_PLUGIN_STATE_DIR": "~/s", "HERDR_PLUGIN_CONFIG_DIR": "~/empty"})
    assert cmd_startup(ports, None) == 0
    assert "0 autostart teams" in ports.files.read_text(ports.files.home / "s/startup.log")


def test_approve_dirs_claude_json_expands_home(tmp_path, team_inputs):
    from dan.team.team import Team
    team = Team(*team_inputs(tmp_path, manifest={"repo": str(tmp_path / "session")}, config="~/c.json",
                             record={"exists": True, "harness": {"claude_code": True}}), SAVE_PUSH_OFF)
    files = team.ports.files
    files.write_text(tmp_path / "c.json", '{"marker": "home"}')
    files.ensure_folder("~")
    files.write_text("~/c.json", '{"marker": "wrong"}')
    team.approve_dirs()
    config = json.loads(files.read_text(tmp_path / "c.json"))
    assert config["marker"] == "home"
    assert config["projects"][str(tmp_path / "session")]["hasTrustDialogAccepted"] is True


def test_configured_teams_example_uses_default_install_root():
    ports = plugin_inputs(environ={"HERDR_PLUGIN_CONFIG_DIR": "~/fresh"})
    assert configured_teams(ports) == []
    root = install_root({}, str)
    assert f'# manifest = "{root}/teams/forge.toml"' in ports.files.read_text(
        ports.files.home / "fresh/teams.toml").splitlines()
