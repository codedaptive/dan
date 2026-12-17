# codechi:test zit
"""Guard and push-up decisions for the same in-memory lane assignments."""

import json
from functools import partial
from types import SimpleNamespace

import pytest

from dan.hooks.session import Session
from dan.hooks.zone_guard.main import main
from dan.hooks.zone_guard.ownership import load_walls
from dan.runtime.doors.checks import walls_refusals
from dan.testing.hooks import hook_inputs


@pytest.mark.parametrize("lane", ["A", "whole"])
def test_guard_pretool_and_push_up_agree_with_real_lane_walls(tmp_path, shared_files, lane) -> None:
    """The comparison checks both callers on every lane and path with a fresh hook session per event."""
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
    checkout = tmp_path / "dan"
    reader = partial(load_walls, read_text=shared_files.read_text, expand=shared_files.expanduser,
                     read_manifest=partial(shared_files.read_manifest, binary=True))
    ports = SimpleNamespace(checkout=checkout, wall_reader=lambda: reader)
    home = tmp_path / "home"
    team = home / "devlop" / "team-fixture"
    team_file = team / "team" / "team.json"
    manifest = team / "fixture.toml"
    shared_files.ensure_folder(team_file.parent)
    shared_files.write(team_file, json.dumps({"lanes": lanes}))
    shared_files.write(manifest, 'orchestrator_owns = ["A/private", "teams"]\n')
    repo = team / "workcrews" / lane / "fixture-exchange"
    shared_files.ensure_folder(repo / ".git")
    for rel in paths:
        shared_files.ensure_folder((repo / rel).parent)
        shared_files.write(repo / rel, "fixture\n")
    refusals = walls_refusals(ports, team_file, lanes, lane, paths, manifest=manifest)
    assert refusals == list(expected[lane].items())
    guard_env = dict(HOME=str(home), CODETEAM_HOME=str(checkout), CODETEAM_SESSION=lane,
                     CODETEAM_ZONE=lanes[lane]["path"], CODETEAM_SWT=str(repo),
                     CODETEAM_OWNS=":".join(lanes[lane]["owns"]),
                     CODETEAM_MANIFEST=str(manifest))
    for rel in paths:
        event = {"tool_name": "Write", "cwd": str(repo),
                 "tool_input": {"file_path": str(repo / rel), "content": "replacement\n"}}
        ctx = Session(**hook_inputs(guard_env, json.dumps(event), cwd=str(repo), files=shared_files))
        git = ctx.ports.git
        git.init(str(repo))
        git.working(str(repo)).files.update({path: shared_files.read_bytes(repo / path) for path in paths})
        git.stage(str(repo))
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
