"""Sweep unit worktrees according to the team's landing mode and lane tree."""
import os
import subprocess

import pytest


@pytest.mark.parametrize(
    ("v55", "lane_tree", "unit_kept", "output_token"),
    [
        pytest.param(True, "missing", True, None, id="v55-missing"),
        pytest.param(True, "worktree", True, None, id="v55-worktree"),
        pytest.param(False, "missing", True, None, id="v1-missing"),
        pytest.param(False, "worktree", False, "data: removed merged unit worktree unit", id="v1-worktree"),
        pytest.param(False, "folder", True, "data: fatal:", id="v1-folder"),
    ],
)
def test_v55_sweep_quiet(runtime_codeteam, sweep_quiet_team, monkeypatch, capfd, v55, lane_tree, unit_kept,
                         output_token):
    setup = sweep_quiet_team(v55)
    repo, root, old = setup.repo, setup.root, setup.old
    ct = runtime_codeteam
    team = ct.Team(str(setup.manifest))
    monkeypatch.setattr(ct, "_CWDS", [])
    lane = ct.lane_wt(team, "data", {})
    unit = root / "workcrews" / "data" / "unit"
    unit.parent.mkdir(parents=True)
    subprocess.run(["git", "-C", str(repo), "worktree", "add", "-q", "-b", "feat/data-x",
                    str(unit), "main"], check=True)
    os.utime(unit / ".git", (old, old))
    if lane_tree == "worktree":
        subprocess.run(["git", "-C", str(repo), "worktree", "add", "-q", "-b", "lane/data",
                        str(lane), "main"], check=True)
    elif lane_tree == "folder":
        lane.mkdir(parents=True)

    ct.sweep_builds_and_units(team, {"lanes": {"data": {}}}, dry_run=False, builds_only=False)
    captured = capfd.readouterr()
    assert unit.is_dir() is unit_kept
    if output_token is not None:
        assert output_token in captured.out
    if lane_tree == "missing":
        assert "fatal:" not in captured.out + captured.err
    if v55 and lane_tree == "worktree":
        worktrees = subprocess.run(["git", "-C", str(repo), "worktree", "list", "--porcelain"],
                                   check=True, capture_output=True, text=True).stdout
        assert f"worktree {unit}" in worktrees
        assert "removed merged unit worktree" not in captured.out + captured.err
