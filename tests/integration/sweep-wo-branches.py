"""Branch sweeps joined to real landing records, bare remotes, archives and checked-out worktrees.

Distinct dry/real/repeat, unreadable-remote and rejected-delete sequences retain every
original history outcome; the shared fast-import setup lives in conftest.py.
"""

import re
import sys

import pytest

GONE = {
    "wo/A/landed",
    "wo/A/older",
    "wo/A/rebased",
    "wo/A/remerged",
    "wo/A/squashed",
    "wo/A/retired",
    "wo/A/prerewrite",
}
KEPT = {"wo/A/beyond", "wo/A/noarchive", "wo/A/reject", "wo/A/open", "wo/A/busy", "wo/A/norecord"}


def test_wo_branches_go_by_the_landing_record_and_the_rest_stay(branch_sweep):
    with branch_sweep.fixture() as (origin, repo, root):
        team = {"lanes": {"A": {}}}
        before = branch_sweep.refs(origin, "refs/heads")
        assert GONE | KEPT <= before, before
        assert (
            branch_sweep.ct.sweep_landed_branches(branch_sweep.FakeTeam(repo, root), team, dry_run=True)
            == len(GONE) + 1
        )
        assert branch_sweep.refs(origin, "refs/heads") == before
        assert not branch_sweep.git(origin, "for-each-ref", "refs/archive")
        n = branch_sweep.ct.sweep_landed_branches(branch_sweep.FakeTeam(repo, root), team, dry_run=False)
        remote = branch_sweep.refs(origin, "refs/heads")
        local = branch_sweep.refs(repo, "refs/heads")
        assert not GONE & remote, GONE & remote
        assert KEPT <= remote, KEPT - remote
        assert {"wo/A/open", "wo/A/busy"} <= local, local
        assert {"main", "integration", "landing"} <= remote
        assert branch_sweep.git(origin, "rev-parse", "refs/archive/wo/retired") == branch_sweep.git(
            repo, "rev-parse", "refs/archive/wo/retired"
        )
        assert branch_sweep.git(origin, "for-each-ref", "--format=%(refname)", "refs/archive").split() == [
            "refs/archive/wo/retired"
        ]
        assert n == len(GONE)
        assert branch_sweep.ct.sweep_landed_branches(branch_sweep.FakeTeam(repo, root), team, dry_run=False) == 0


def test_a_github_that_cannot_be_read_is_said_not_taken_for_one_with_nothing_to_delete(branch_sweep):
    """Orc-Moot #4248, D446: from 2026-11-13 14:23 the hourly sweep deleted no team's landed branches on GitHub and
    printed nothing, because a failed `git ls-remote` read as an empty GitHub."""
    with branch_sweep.fixture() as (origin, repo, root):
        before = branch_sweep.refs(origin, "refs/heads")
        branch_sweep.git(repo, "remote", "set-url", "origin", str(origin.parent / "unreachable.git"))
        n, said = branch_sweep.sweep_output(branch_sweep.ct, repo, root)
        assert n == 0, said
        assert "WARN:" in said and "fatal:" in said, said
        assert branch_sweep.refs(origin, "refs/heads") == before


def test_a_refused_delete_keeps_the_branch_and_is_not_counted(branch_sweep):
    """The sweep printed "deleted" whatever `git push --delete` answered (D446)."""
    with branch_sweep.fixture() as (origin, repo, root):
        hook = origin / "hooks" / "pre-receive"
        hook.write_text(
            "#!/bin/sh\nin=$(cat)\n"
            'if echo "$in" | grep -q refs/archive/wo/reject; then echo refused >&2; exit 1; fi\n'
            "if echo \"$in\" | grep -q 'refs/heads/wo/A/landed$'; then echo protected >&2; exit 1; fi\n"
            "exit 0\n"
        )
        n, said = branch_sweep.sweep_output(branch_sweep.ct, repo, root)
        assert "wo/A/landed" in branch_sweep.refs(origin, "refs/heads")
        assert "wo/A/landed" in said and "remote rejected" in said, said
        assert not re.search(r"\bdeleted\b[^\n]*\bwo/A/landed(?!\w)", said), said
        assert n == len(GONE) - 1, said
        assert not GONE - {"wo/A/landed"} & branch_sweep.refs(origin, "refs/heads")


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
