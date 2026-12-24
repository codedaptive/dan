"""Compose the HookTeam contract with the program's real team and loop's light builder."""
import json

import pytest

from dan.fakes.hook_team import FakeHookTeam
from dan.model.team import Session

TEAM_JSON = {"lanes": {"alpha": {"path": "pkg/alpha"}}}


@pytest.fixture(params=["program", "fake", "team_hook"])
def hook_team(request, tmp_path, monkeypatch):
    if request.param == "fake":
        return FakeHookTeam([
            Session(key="alpha", display="Coord-alpha", kind="lane", agent="fixture-alpha", cwd=tmp_path / "base"),
            Session(key="orc", display="Orc-Fixture", kind="staff", agent="fixture-orc", cwd=tmp_path / "repo"),
            Session(key="Helper", display="Helper", kind="staff", agent="fixture-helper", cwd=tmp_path / "repo"),
            Session(key="Other", display="Other", kind="staff", agent="fixture-other", cwd=tmp_path / "base"),
        ])

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("CODETEAM_CLAUDE_JSON", "~/custom.json")
    monkeypatch.setenv("CT_LANE_CAP", "7")
    monkeypatch.delenv("CODETEAM_RC_OFF", raising=False)
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'''product = "fixture"
repo = "{tmp_path}/repo"
repo_name = "fixture"
worktree_root = "{tmp_path}/base"
base = "main"

[[assistants]]
name = "Helper"
tier = "design"

[[assistants]]
name = "Other"
home = "~/other"
external = true

[seats]
coordinator = "Coord"
''')

    if request.param == "team_hook":
        from dan.team.team_hook import team_hook
        from v2.codeteam2.machine import machine

        team_file = tmp_path / "base" / "team" / "team.json"
        team_file.parent.mkdir(parents=True)
        team_file.write_text(json.dumps(TEAM_JSON))
        return team_hook(machine.files, manifest)

    from v2.codeteam2.program import open_team

    team = open_team(manifest)
    team.ports.seats.session.team_file.write_text(json.dumps(TEAM_JSON))
    return team
