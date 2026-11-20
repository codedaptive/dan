"""Foreign commits in one open work order, with git answers faked."""
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
import codeteam_carried_order
import codeteam_carried_foreign_commits as foreign

TEAM = SimpleNamespace(landing="landing")
H = {"wo": "r370", "tree": "/x/wo/orc/r370", "branch": "wo/orc/r370",
     "cut": "2026-11-17T10:00:00+00:00"}
T = {"wo": "agent", "tree": "/x/wo/tooling/agent-a321", "branch": "wo/tooling/agent-a321",
     "cut": "2026-11-17T09:00:00+00:00"}
TRAILERS = {"h2": "wo/orc/r370", "h1": "wo/orc/r370"}


def run_foreign(rec, records, commits):
    def unlanded(tree, landing):
        assert landing == "landing"
        return commits.get(tree, [])

    def worktrees(tree, landing):
        assert landing == "landing"
        return TRAILERS

    with patch.object(codeteam_carried_order, "unlanded_commits", unlanded), \
         patch.object(foreign, "unlanded_commits", unlanded, create=True), \
         patch.object(foreign, "commit_worktrees", worktrees):
        return foreign.foreign_commits(TEAM, rec, lambda team: [(Path(r["wo"]), r) for r in records])


def test_fast_forward_borrower_has_both_foreign_commits():
    commits = {H["tree"]: ["h2", "h1"], T["tree"]: ["h2", "h1"]}
    assert run_foreign(T, [H, T], commits) == ["h2", "h1"]


def test_fast_forward_owner_has_no_foreign_commits():
    commits = {H["tree"]: ["h2", "h1"], T["tree"]: ["h2", "h1"]}
    assert run_foreign(H, [H, T], commits) == []


def test_own_commit_on_top_is_not_foreign_and_passed_record_replaces_disk():
    updated = {**T, "tree": "/x/new-agent"}
    commits = {H["tree"]: ["h2", "h1"], T["tree"]: ["stale"], updated["tree"]: ["t1", "h2", "h1"]}
    assert run_foreign(updated, [H, T], commits) == ["h2", "h1"]


def test_no_other_order_returns_empty_without_git():
    with patch.object(codeteam_carried_order, "unlanded_commits") as order_git, \
         patch.object(foreign, "unlanded_commits", create=True) as foreign_git, \
         patch.object(foreign, "commit_worktrees") as trailers:
        assert foreign.foreign_commits(TEAM, T, lambda team: [(Path("agent"), T)]) == []
        order_git.assert_not_called()
        foreign_git.assert_not_called()
        trailers.assert_not_called()
