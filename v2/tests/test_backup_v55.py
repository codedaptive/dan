"""Branch selection for v5.5 backups."""
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2 import scheduler  # noqa: E402
from codeteam2.team import v1  # noqa: E402


def backup_branches(manifest, *, prefix="lane/", lane_heads="lane/v2\nlane/cli\n",
                    zone_heads="zone/v2\nzone/cli\n", worktree_heads=("feature/wip", "zone/v2")):
    rt = object.__new__(scheduler.Runtime)
    rt.team = SimpleNamespace(t=SimpleNamespace(
        repo=Path("/repo"), prefix=prefix, exchange="exchange",
        integration="integration", base="main", m=manifest, lab=False,
    ))

    def fake_git(repo, *args, check):
        if args == ("for-each-ref", "--format=%(refname:short)", f"refs/heads/{prefix}"):
            return SimpleNamespace(stdout=lane_heads, returncode=0)
        if args == ("for-each-ref", "--format=%(refname:short)", "refs/heads/zone/"):
            return SimpleNamespace(stdout=zone_heads, returncode=0)
        if args == ("worktree", "list", "--porcelain"):
            return SimpleNamespace(stdout="".join(
                f"worktree /repo/work\nbranch refs/heads/{head}\n" for head in worktree_heads
            ), returncode=0)
        if args[:3] == ("rev-parse", "--verify", "-q"):
            return SimpleNamespace(stdout="", returncode=int(args[3] == "refs/heads/feature/missing"))
        raise AssertionError(f"unexpected git arguments: {args}")

    with patch.object(v1, "git", side_effect=fake_git):
        return rt.backup_branches()


def test_backup_v55_excludes_zone_heads_and_worktree_branches():
    assert backup_branches({"land": {"v55": True}}) == [
        "lane/v2", "lane/cli", "exchange", "integration", "feature/wip",
    ]


def test_backup_v55_excludes_zone_from_worktree_without_zone_heads():
    assert backup_branches({"land": {"v55": True}}, zone_heads="") == [
        "lane/v2", "lane/cli", "exchange", "integration", "feature/wip",
    ]


def test_backup_v55_excludes_zone_matching_lane_prefix():
    assert backup_branches(
        {"land": {"v55": True}}, prefix="zone/", lane_heads="zone/v2\nzone/cli\n",
        worktree_heads=("feature/wip",),
    ) == ["exchange", "integration", "feature/wip"]


def test_backup_v55_preserves_other_branches_order_and_filtering():
    assert backup_branches(
        {"land": {"v55": True, "enabled": True, "landing": "release"}},
        lane_heads="lane/v2\nlane/cli\nmain\npin/other\nland/temp\nworktree-lead\nfeature/missing\n",
        zone_heads="", worktree_heads=("feature/wip", "lane/v2", "main", "pin/work", "land/work", "worktree-1", "feature/missing"),
    ) == ["lane/v2", "lane/cli", "exchange", "integration", "release", "feature/wip"]


@pytest.mark.parametrize("manifest", [{}, {"land": {}}, {"land": {"v55": False}}, {"land": {"v55": "true"}}])
def test_backup_v55_not_boolean_true_keeps_worktree_zone_branch(manifest):
    assert backup_branches(manifest) == [
        "lane/v2", "lane/cli", "exchange", "integration", "feature/wip", "zone/v2",
    ]
