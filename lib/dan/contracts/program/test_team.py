"""Run the same manifest through v1 and an isolated in-memory seat source."""
import json
from pathlib import Path

import pytest

from dan.manifest import reader
from dan.testing.team import team_inputs


@pytest.fixture(params=["program", "memory"])
def sessions(request, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("CODETEAM_CLAUDE_JSON", "~/custom.json")
    monkeypatch.setenv("CT_LANE_CAP", "7")
    monkeypatch.delenv("CODETEAM_RC_OFF", raising=False)
    tool = Path(__file__).resolve().parents[4]

    def build(*, v55=True):
        land = (f"v55 = {str(v55).lower()}\n" if v55 is not None else "") + f"enabled = {str(v55 is not False).lower()}"
        source = f'''product = "fixture"
repo = "{tmp_path}/repo"
worktree_root = "{tmp_path}/base"
repo_name = "fixture"
base = "main"
model = "model"
gpt_context_tokens = 400000
orc_agent = "agent"
effort = "high"
permission_mode = "acceptEdits"
isolate = true
orc_compact_window = 123456
[[assistants]]
name = "Helper"
tier = "design"
agent = "helper"
model = "alternate"
effort = "low"
[[assistants]]
name = "Other"
home = "~/other"
external = true
[[lanes]]
name = "alpha"
path = "pkg/alpha"
test = "make check"
owns = ["pkg/a", "pkg/b"]
[lane_class.fast]
lanes = ["alpha"]
coder = "worker"
model = "lane-model"
effort = "medium"
[land]
{land}
[env]
CLAUDE_AUTOCOMPACT_PCT_OVERRIDE = "50"
EXAMPLE = "~/base"
TEAM_HOME = "{{home}}/work"
TEAM_ROOT = "{{root}}/bin"
JJ_CONFIG = "/ignored"
GIT_AUTHOR_NAME = "original"
BASH_DEFAULT_TIMEOUT_MS = "123"
'''
        if request.param == "memory":
            warnings = []
            _, settings, ports = team_inputs(tmp_path, manifest=reader.loads(source), cap="7",
                                              config="~/custom.json", log=warnings.append, tool=tool)
            return ports, settings, lambda: warnings
        from v2.codeteam2.program import open_team

        path = tmp_path / "team.toml"
        path.write_text(source)
        team = open_team(path)
        team.ports.seats.session.team_file.write_text(json.dumps({"lanes": {"alpha": {
            "path": "pkg/alpha", "test": "make check", "owns": ["pkg/a", "pkg/b"]}}}))
        assert team.ports.seats.session.cmd("say") == f"{tool}/v2/bin/codeteam2 say {path}"
        assert team.ports.seats.session.cmd("sweep") == f"{tool}/bin/codeteam sweep {path}"
        capsys.readouterr()
        return team.ports, team.settings, lambda: capsys.readouterr().err.splitlines()

    return build


@pytest.mark.parametrize("manifest,exchange_name", [
    pytest.param({"land": {"integration": "int-line"}}, "fixture-int-line-exchange", id="land-integration"),
    pytest.param({"mode": "lab"}, None, id="lab"),
])
def test_fake_exchange_integration_branch(tmp_path, manifest, exchange_name):
    _, _, ports = team_inputs(tmp_path, lanes=("alpha",), manifest=manifest)
    seats = ports.seats
    team = seats.team_json()
    paths = seats.lane_paths("alpha", team["lanes"]["alpha"])
    if exchange_name is None:
        assert paths.exchange is None
        rows = seats.launch_config("alpha", seats.launch_target(team, "alpha")).exports
        assert [value for key, value in rows if key == "CODETEAM_EXCHANGE"] == []
        assert [key for key, _ in rows if key in ("CODETEAM_SWT", "MAKEFILES")] == ["CODETEAM_SWT", "MAKEFILES"]
    else:
        assert paths.exchange == tmp_path / "exchange" / exchange_name
