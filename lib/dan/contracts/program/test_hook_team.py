"""Compose the HookTeam contract with the program's real team."""
import json

import pytest

from v2.codeteam2.program import open_team


@pytest.fixture(params=["program"])
def hook_team(tmp_path, monkeypatch):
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
''')
    team = open_team(manifest)
    team.ports.seats.session.team_file.write_text(json.dumps({"lanes": {"alpha": {"path": "pkg/alpha"}}}))
    return team
