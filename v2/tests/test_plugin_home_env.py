"""A path read from the environment resolves ~ under the home folder where it is read (order loop-home-neutral
point 1). Each test runs with HOME at a tmp folder and the cwd beside it, so an unexpanded ~ lands in ./~."""
import importlib
import json
import re
import subprocess
import sys
from pathlib import Path

from conftest import integration_module
from codeteam2.plugin_ports import plugin_ports
from dan.plugin.config_path import config_path
from dan.plugin.cmd_startup import cmd_startup

def test_plugin_herdr_bin_expands_home(tilde_home, monkeypatch):
    monkeypatch.setenv("HERDR_BIN_PATH", "~/b/herdr")
    assert plugin_ports().herdr == str(tilde_home / "b/herdr")


def test_herdr_bin_constant_expands_home(tilde_home, monkeypatch):
    from codeteam2.herdr import constants
    monkeypatch.setenv("CODETEAM_HERDR_BIN", "~/b/herdr")
    monkeypatch.setattr(constants, "HERDR_BIN", constants.HERDR_BIN)
    assert importlib.reload(constants).HERDR_BIN == str(tilde_home / "b/herdr")


def test_plugin_config_path_expands_home(tilde_home, monkeypatch):
    monkeypatch.setenv("HERDR_PLUGIN_CONFIG_DIR", "~/cfg")
    assert config_path(plugin_ports()) == tilde_home / "cfg/teams.toml"


def test_approve_dirs_claude_json_expands_home(tmp_path, team_inputs):
    from dan.team.team import Team
    team = Team(*team_inputs(tmp_path, manifest={"repo": str(tmp_path / "session")}, config="~/c.json",
                             record={"exists": True, "harness": {"claude_code": True}}))
    files = team.ports.files
    files.write_text(tmp_path / "c.json", '{"marker": "home"}')
    files.ensure_folder("~")
    files.write_text("~/c.json", '{"marker": "wrong"}')
    team.approve_dirs()
    config = json.loads(files.read_text(tmp_path / "c.json"))
    assert config["marker"] == "home"
    assert config["projects"][str(tmp_path / "session")]["hasTrustDialogAccepted"] is True


@integration_module
def test_plugin_startup_log_expands_home(tilde_home, monkeypatch):
    monkeypatch.setenv("HERDR_PLUGIN_STATE_DIR", "~/s")
    monkeypatch.setenv("HERDR_PLUGIN_CONFIG_DIR", str(tilde_home / "empty-config"))
    cmd_startup(plugin_ports(), None)
    assert (tilde_home / "s/startup.log").is_file()


@integration_module
def test_agentgap_reads_transcripts_under_home(tilde_home):
    # Claude Code names a project folder for its cwd with every character but a letter or digit made "-" (the rule
    # bin/land_v55/session/runtime/transcript_of.py resumes by); tmp_path's name carries "_", which tells it apart.
    folder = re.sub(r"[^A-Za-z0-9]", "-", str(tilde_home / "devlop" / "team-x-alpha"))
    transcript = tilde_home / ".claude" / "projects" / folder / "s.jsonl"
    transcript.parent.mkdir(parents=True)
    call = {"type": "tool_use", "name": "Agent", "id": "t1", "input": {"subagent_type": "request-lead"}}
    reply = {"type": "tool_result", "tool_use_id": "t1", "content": "done"}
    transcript.write_text(json.dumps({"timestamp": "2026-11-30T10:00:00Z", "message": {"content": [call]}}) + "\n"
                          + json.dumps({"timestamp": "2026-11-30T10:01:00Z", "message": {"content": [reply]}}) + "\n")
    tool = Path(__file__).resolve().parents[1] / "tools" / "agentgap.py"
    out = subprocess.run([sys.executable, "-I", str(tool), "x", "2026-11-30T00:00"], env={"HOME": str(tilde_home)},
                         check=True, capture_output=True, text=True).stdout
    assert "calls 1;" in out
