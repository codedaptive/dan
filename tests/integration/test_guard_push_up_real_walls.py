"""RIT: real guard pretool and CLI walls_refusals join the shared lane_walls rule."""

import json
import os
from pathlib import Path
from dan.hooks.session import Session
from dan.hooks.zone_guard.main import main
from dan.testing.hooks import tree_inputs

import pytest


ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="repo integration group only",
)


def test_guard_pretool_and_push_up_agree_with_real_lane_walls(tmp_path, monkeypatch) -> None:
    paths = ["A/item.py", "shared/A/item.py", "shared/whole/item.py", "B/item.py",
             "A/private/key", "teams/fixture.toml", "docs/reference/A_SPEC.md",
             "docs/reference/B_SPEC.md", "B/Cargo.lock"]
    expected = {
        "A": {"shared/whole/item.py": "whole", "B/item.py": "B",
              "A/private/key": "orchestrator", "teams/fixture.toml": "orchestrator",
              "docs/reference/B_SPEC.md": "B"},
        "whole": {"A/item.py": "A", "shared/A/item.py": "A", "B/item.py": "B",
                  "A/private/key": "orchestrator", "teams/fixture.toml": "orchestrator",
                  "docs/reference/A_SPEC.md": "A", "docs/reference/B_SPEC.md": "B"},
    }
    lanes = {"A": {"path": "A", "owns": ["shared/A"]},
             "B": {"path": "B"},
             "whole": {"path": ".", "owns": ["shared/whole"]}}
    # HOME/devlop makes these real protected paths, not the guard's free-path exemption.
    monkeypatch.syspath_prepend(str(ROOT / "share"))
    monkeypatch.syspath_prepend(str(ROOT / "bin" / "land_v55" / "session" / "doors"))
    import walls_refusals as cli
    import sys
    from types import SimpleNamespace
    monkeypatch.setattr(cli, "host", SimpleNamespace(TOOL_DIR=ROOT, sys=sys), raising=False)
    home = tmp_path / "home"
    team = home / "devlop" / "team-fixture"
    (team / "team").mkdir(parents=True)
    team_file = team / "team" / "team.json"
    team_file.write_text(json.dumps({"lanes": lanes}))
    manifest = team / "fixture.toml"
    manifest.write_text('orchestrator_owns = ["A/private", "teams"]\n')
    env = {"HOME": str(home)}
    for lane in expected:
        repo = team / "workcrews" / lane / "fixture-exchange"
        repo.mkdir(parents=True)
        (repo / ".git").mkdir()
        for rel in paths:
            (repo / rel).parent.mkdir(parents=True, exist_ok=True)
            (repo / rel).write_text("fixture\n")
        refusals = cli.walls_refusals(team_file, lanes, lane, paths, manifest=manifest)
        assert refusals == list(expected[lane].items())
        guard_env = dict(env, CODETEAM_HOME=str(ROOT), CODETEAM_SESSION=lane,
                         CODETEAM_ZONE=lanes[lane]["path"], CODETEAM_SWT=str(repo),
                         CODETEAM_OWNS=":".join(lanes[lane]["owns"]),
                         CODETEAM_MANIFEST=str(manifest))
        for rel in paths:
            event = {"tool_name": "Write", "cwd": str(repo),
                     "tool_input": {"file_path": str(repo / rel), "content": "replacement\n"}}
            ctx = Session(**tree_inputs(home, guard_env, json.dumps(event), cwd=str(repo)))
            assert ctx.ports.git.tracks_top(str(repo), rel.split("/")[0])
            try:
                code = main(ctx, "pretool") or 0
            except SystemExit as e:
                code = e.code
            refused = rel in expected[lane]
            assert code == (2 if refused else 0), (lane, rel, ctx.stderr.getvalue())
            assert bool(code) == any(path == rel for path, _ in refusals)
            if refused:
                assert "Zone guard:" in ctx.stderr.getvalue()
            files = ctx.ports.files
            assert files.read_text(repo / rel) == "fixture\n"
            if files.exists(ctx.LOG):
                assert "error_fail_open" not in files.read_text(ctx.LOG)
            assert json.loads(files.read_text(team_file)) == {"lanes": lanes}
            assert not files.exists(team / "team" / "general.log")
