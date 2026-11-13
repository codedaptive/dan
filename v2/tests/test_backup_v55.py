"""Branch selection for v5.5 backups."""
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2 import scheduler  # noqa: E402
from codeteam2.team import v1  # noqa: E402


def backup_branches(manifest, *, base="main", zone_heads="zone/v2\nzone/cli\n"):
    rt = object.__new__(scheduler.Runtime)
    rt.team = SimpleNamespace(t=SimpleNamespace(
        repo=Path("/repo"), prefix="lane/", exchange="exchange",
        integration="integration", base=base, m=manifest, lab=False,
    ))

    def fake_git(repo, *args, check):
        if args == ("for-each-ref", "--format=%(refname:short)", "refs/heads/lane/"):
            return SimpleNamespace(stdout="lane/v2\nlane/cli\n", returncode=0)
        if args == ("for-each-ref", "--format=%(refname:short)", "refs/heads/zone/"):
            return SimpleNamespace(stdout=zone_heads, returncode=0)
        if args == ("worktree", "list", "--porcelain"):
            return SimpleNamespace(stdout="worktree /repo/work\nbranch refs/heads/feature/wip\n", returncode=0)
        if args[:3] == ("rev-parse", "--verify", "-q"):
            return SimpleNamespace(stdout="", returncode=int(args[3] == "refs/heads/zone/missing"))
        raise AssertionError(f"unexpected git arguments: {args}")

    with patch.object(v1, "git", side_effect=fake_git):
        return rt.backup_branches()


def test_backup_v55_true_includes_zone_branches():
    assert sorted(backup_branches({"land": {"v55": True}})) == [
        "exchange", "feature/wip", "integration", "lane/cli", "lane/v2", "zone/cli", "zone/v2",
    ]


@pytest.mark.parametrize("manifest", [{}, {"land": {}}, {"land": {"v55": False}}])
def test_backup_v55_off_or_absent_keeps_existing_branches(manifest):
    assert sorted(backup_branches(manifest)) == [
        "exchange", "feature/wip", "integration", "lane/cli", "lane/v2",
    ]


def test_backup_v55_string_true_does_not_include_zone_branches():
    assert sorted(backup_branches({"land": {"v55": "true"}})) == [
        "exchange", "feature/wip", "integration", "lane/cli", "lane/v2",
    ]


def test_backup_v55_zone_branches_still_exclude_base_and_unverified_refs():
    assert sorted(backup_branches(
        {"land": {"v55": True}}, base="zone/v2", zone_heads="zone/v2\nzone/cli\nzone/missing\n",
    )) == [
        "exchange", "feature/wip", "integration", "lane/cli", "lane/v2", "zone/cli",
    ]
