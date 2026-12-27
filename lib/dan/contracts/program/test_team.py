"""Run the same manifest through v1 and an isolated in-memory seat source."""
import json
from pathlib import Path

import pytest

from dan.manifest import reader
from dan.testing.team import team_inputs


@pytest.fixture(params=["program", "memory"])
def sessions(request, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "cfg"))
    monkeypatch.setenv("CODETEAM_CLAUDE_JSON", "~/custom.json")
    monkeypatch.setenv("CT_LANE_CAP", "7")
    monkeypatch.delenv("CODETEAM_RC_OFF", raising=False)
    tool = Path(__file__).resolve().parents[4]

    def build(*, enabled=True, product="fixture"):
        source = (f'product = "{product}"\n' if product is not None else "") + f'''repo = "{tmp_path}/repo"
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
enabled = {str(enabled).lower()}
[seats]
orchestrator = "Orc-Fixture"
coordinator = "Coord"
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
            _, settings, ports = team_inputs(tmp_path, product=product, manifest=reader.loads(source), cap="7",
                                              config="~/custom.json", log=warnings.append, tool=tool,
                                              env={"HOME": str(tmp_path), "CLAUDE_CONFIG_DIR": str(tmp_path / "cfg")})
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
