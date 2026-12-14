"""RIT: cli's orc_package_refusal joins zone's real lane_walls ownership and file loading."""

import json
import os
from pathlib import Path
import tempfile

import pytest


ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="repo integration group only",
)


@pytest.mark.parametrize(
    "lanes, orchestrator_owns, team_state, expected",
    [
        pytest.param(
            {"orc": {"path": "."}, "by-path": {"path": "packages/example"}},
            [], "present",
            "`packages/example` is a code package folder, lane by-path's (R-41): the orc zone holds only "
            "root files, docs, manifests and scripts; send the change to lane by-path",
            id="lane-path",
        ),
        pytest.param(
            {"orc": {"path": "."}, "by-owns": {"path": "elsewhere", "owns": ["packages/example"]}},
            [], "present",
            "`packages/example` is a code package folder, lane by-owns's (R-41): the orc zone holds only "
            "root files, docs, manifests and scripts; send the change to lane by-owns",
            id="lane-owns",
        ),
        pytest.param(
            {"orc": {"path": "."}, "whole": {"path": "."}},
            [], "present",
            "`packages/example` is a code package folder, lane whole's (R-41): the orc zone holds only "
            "root files, docs, manifests and scripts; send the change to lane whole",
            id="whole-repo-lane-not-orc",
        ),
        pytest.param(
            {"orc": {"path": "."}, "by-path": {"path": "packages/example"}},
            ["packages/example/item.py"], "present",
            "`packages/example` is a code package folder, lane by-path's (R-41): the orc zone holds only "
            "root files, docs, manifests and scripts; send the change to lane by-path",
            id="manifest-orchestrator-owns-path",
        ),
        pytest.param(
            {}, [], "missing",
            "`packages/example` has no lane; its code would fall to the orc zone (R-41)",
            id="missing-team-json",
        ),
        pytest.param(
            {}, [], "unreadable",
            "`packages/example` has no lane; its code would fall to the orc zone (R-41)",
            id="unreadable-team-json",
        ),
    ],
)
def test_orc_package_refusal_joins_real_lane_walls(
    tmp_path, lanes: dict, orchestrator_owns: list[str], team_state: str, expected: str | None,
) -> None:
    with tempfile.TemporaryDirectory(prefix="orc-package-walls-rit-", dir=tmp_path) as folder:
        team = Path(folder)
        repo = team / "repo"
        (repo / ".git").mkdir(parents=True)
        package = repo / "packages" / "example"
        package.mkdir(parents=True)
        (package / "pyproject.toml").write_text("")
        (package / "item.py").write_text("fixture = True\n")
        team_json = team / "team" / "team.json"
        team_json.parent.mkdir()
        if team_state == "present":
            team_json.write_text(json.dumps({"lanes": lanes}))
        elif team_state == "unreadable":
            # A directory makes the real read raise OSError even when run with elevated permissions.
            team_json.mkdir()
        manifest = team / "fixture.toml"
        manifest.write_text(
            f"worktree_root = {json.dumps(str(team))}\nrepo = {json.dumps(str(repo))}\n"
            f"orchestrator_owns = {json.dumps(orchestrator_owns)}\n"
        )
        (team / "zone").mkdir()
        (team / "zone" / "zone-docs.json").write_text("{}")
        from dan.hooks.zone_guard.orc_package_refusal import orc_package_refusal
        from dan.hooks.session import Session
        from dan.testing.hooks import tree_inputs
        ctx = Session(**tree_inputs(team))
        result = orc_package_refusal(ctx, package / "item.py", manifest, team)
        assert result == expected
        assert "lane orc" not in str(result)
