# codechi:test zit
import pytest


@pytest.mark.parametrize("dry_run,expected_branches,expected_message", [
    pytest.param(True, ["checkpoint/a", "main", "worktree-x", "zone-replay/1.x/cli/base", "zone/1.x/cli"],
                 "would delete landed branch worktree-x (here)", id="dry-run"),
    pytest.param(False, ["checkpoint/a", "main", "zone-replay/1.x/cli/base", "zone/1.x/cli"],
                 "deleted landed branch worktree-x (here)", id="delete"),
])
def test_sweep_landed_branches_keeps_zone_heads(init_git_team, capsys, dry_run, expected_branches, expected_message):
    _, git, make = init_git_team
    session, team = make(branch="main", base="main", extra="local_only = true\n")
    git("branch", "zone/1.x/cli")
    git("branch", "zone-replay/1.x/cli/base")
    git("branch", "checkpoint/a")
    git("branch", "worktree-x")

    assert session.sweep_landed_branches(team, {"lanes": {"cli": {}}}, dry_run) == 1
    assert capsys.readouterr().out.strip() == expected_message
    assert git("for-each-ref", "--format=%(refname:short)", "refs/heads").splitlines() == expected_branches
