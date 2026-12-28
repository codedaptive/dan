# codechi:test zut
import io
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.runtime.session import Session


@pytest.mark.parametrize("lanes, config_name, env, paths", [
    ({}, ".claude.json", {}, ["/home/owner/team", "/home/owner/repo", "/home/owner/director"]),
    ({"runtime": {"workdir": "/home/owner/lane"}}, "custom.json",
     {"CODETEAM_CLAUDE_JSON": "/home/owner/custom.json"},
     ["/home/owner/team", "/home/owner/repo", "/home/owner/director", "/home/owner/lane"]),
], ids=["no-lanes-home", "workdir-lane-override"])
def test_cmd_trust_launch_dirs(lanes, config_name, env, paths):
    home = Path("/home/owner")
    clock = FakeClock()
    files = FakeFiles(home, clock=clock, home=home)
    config = home / config_name
    files.write_text(config, json.dumps({"other": {"keep": True}, "projects": {"/prior": {"custom": 7}}}))
    files.write_text(home / "team.json", json.dumps({"lanes": lanes}))
    team = SimpleNamespace(root=home / "team", repo=home / "repo", team_file=home / "team.json",
                           product="example", m={}, staff=lambda: ["orc", "director"],
                           assistant_cwd=lambda name: home / "director")
    output = io.StringIO()
    ports = SimpleNamespace(files=files, clock=clock, env=env, checkout=home, stdout=lambda: output)
    Session(ports).cmd_trust(team, None)

    approved = {"hasTrustDialogAccepted": True, "hasCompletedProjectOnboarding": True}
    assert json.loads(files.read_text(config)) == {
        "other": {"keep": True},
        "projects": {"/prior": {"custom": 7}, **{path: approved for path in paths}},
    }
