# codechi:test zut
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from dan.model.errors import GitError
from dan.patrol.covered_tree import covered_tree
from dan.patrol.ledgered_trees import ledgered_trees
from dan.patrol.parked_list import parked_list
from dan.patrol.stalled_work_orders import stalled_work_orders
from dan.testing.patrol_records import work_tree


@pytest.mark.parametrize("rec", [
    pytest.param({}, id="empty"),
    pytest.param({"zone": "alpha"}, id="missing-tree"),
    pytest.param({"tree": 5, "zone": "alpha"}, id="non-string-tree"),
    pytest.param({"tree": "/x", "zone": ""}, id="empty-zone"),
])
def test_covered_tree_missing_fields(patrol_inputs, tmp_path, rec):
    assert covered_tree(patrol_inputs(tmp_path), rec, frozenset()) is False


@pytest.mark.parametrize("case,expect_stalled", [
    pytest.param("covered", False, id="clean-rowless-covered"),
    pytest.param("unpicked", True, id="unpicked-commit"),
    pytest.param("dirty", True, id="untracked-file"),
    pytest.param("ledger", True, id="working-ledger-row"),
    pytest.param("cherry-error", True, id="failed-cherry-read"),
    pytest.param("status-error", True, id="failed-status-read"),
])
def test_covered_trees(patrol_inputs, tmp_path, case, expect_stalled):
    root = tmp_path / "team"
    tree = root / "wo" / "alpha" / "repair"
    ports = patrol_inputs(root / "land/wo")
    team = SimpleNamespace(root=root, m={"land": {"enabled": True, "v55": True}})
    now = ports.clock.now()
    base = work_tree(ports, tree, now - 7200, commits=0)
    git, repo = ports.git, str(tree)
    git.create_branch(repo, "zone/alpha", base)
    git.checkout(repo, "zone/alpha")
    ports.clock.wall_ns = round((now - 7200) * 1_000_000_000)
    git.working(repo).files["change"] = b"same patch"
    git.stage(repo)
    zone_commit = git.commit(repo, "zone change")
    git.checkout(repo, base, detached=True)
    git.working(repo).files["change"] = b"other patch" if case == "unpicked" else b"same patch"
    git.stage(repo)
    head_commit = git.commit(repo, "work change")
    ports.clock.wall_ns = round(now * 1_000_000_000)
    assert head_commit != zone_commit
    assert git.count_since(repo, "zone/alpha") == 1
    assert bool(git.unmatched_commits(repo, "zone/alpha", "HEAD")) == (case == "unpicked")
    if case == "dirty":
        git.working(repo).files["untracked"] = b"x"
    assert git.status(repo) == ({"untracked": "??"} if case == "dirty" else {})
    if case == "ledger":
        ports.files.ensure_folder(root / "workcrews/alpha")
        ports.files.write_text(root / "workcrews/alpha/.ledger.md", "repair · working · -\n")
    rec = {"tree": str(tree), "zone": "alpha", "wo": "repair", "v55": True}
    ledgered = ledgered_trees(ports, team, {"alpha": {}})
    assert ledgered == (frozenset({tree}) if case == "ledger" else frozenset())
    method = {"cherry-error": "unmatched_commits", "status-error": "status"}.get(case)
    failure = patch.object(git, method, side_effect=GitError("read failed")) if method else nullcontext()
    with failure:
        lines = stalled_work_orders(ports, root / "land", {"alpha": "absent"}, {}, {}, now,
                                    records=[rec], ledgered=ledgered)
        parked = parked_list([rec], None, now, covered=lambda r: covered_tree(ports, r, ledgered))
    if expect_stalled:
        assert len(lines) == 1
        assert lines[0].startswith("alpha: STALLED WORK ORDER repair,")
        assert parked is None
    else:
        assert lines == []
        assert parked == "HELD ON PURPOSE: repair (alpha): covered, kept"
