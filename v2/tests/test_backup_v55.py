"""Branch selection and push destinations for v5.5 and v5.4 backups."""
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2 import scheduler  # noqa: E402
from codeteam2.team import v1  # noqa: E402


LEGACY_MANIFESTS = [{}, {"land": {}}, {"land": {"v55": False}}, {"land": {"v55": "true"}}]


def backup_branches(manifest, *, prefix="lane/", lane_heads="lane/v2\nlane/cli\n",
                    zone_heads="zone/detached\nzone/v2\n", worktree_heads=("feature/wip", "zone/work")):
    rt = object.__new__(scheduler.Runtime)
    rt.team = SimpleNamespace(t=SimpleNamespace(
        repo=Path("/repo"), prefix=prefix, exchange="exchange",
        integration="integration", base="main", m=manifest, lab=False,
    ))
    calls = []

    def fake_git(repo, *args, check):
        calls.append(args)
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
        return rt.backup_branches(), calls


@pytest.mark.parametrize("manifest,expected", [({"land": {"v55": True}}, True),
                                              *[(m, False) for m in LEGACY_MANIFESTS]])
def test_backup_v55_manifest_boolean_predicate(manifest, expected):
    assert v1.land_v55(SimpleNamespace(m=manifest)) is expected


@pytest.mark.parametrize("manifest, options, expected, calls_mode", [
    pytest.param({"land": {"v55": True, "enabled": True, "landing": "landing"}}, {
        "lane_heads": "lane/v2\nlane/cli\nmain\npin/other\nland/temp\nworktree-lead\nfeature/missing\n",
        "zone_heads": "zone/detached\nzone/v2\nlane/v2\nfeature/missing\n",
        "worktree_heads": ("feature/wip", "zone/work", "zone/v2", "main", "pin/work", "land/work", "worktree-1"),
    }, ["lane/v2", "lane/cli", "zone/detached", "zone/v2", "exchange", "integration", "landing", "feature/wip",
        "zone/work"], None, id="v55-selection"),
    pytest.param({"land": {"v55": True}}, {}, None, "zone-query", id="v55-zone-query"),
    pytest.param({"land": {"v55": True}}, {"prefix": "zone/", "lane_heads": "zone/v2\nzone/cli\n",
                                           "worktree_heads": ("feature/wip",)},
                 ["zone/v2", "zone/cli", "exchange", "integration", "feature/wip"], None, id="zone-prefix"),
    *[pytest.param(manifest, {}, ["lane/v2", "lane/cli", "exchange", "integration", "feature/wip", "zone/work"],
                   "no-zone-query", id=f"legacy-{i}") for i, manifest in enumerate(LEGACY_MANIFESTS)],
])
def test_backup_v55_selection(manifest, options, expected, calls_mode):
    branches, calls = backup_branches(manifest, **options)
    if expected is not None:
        assert branches == expected
    zone_query = ("for-each-ref", "--format=%(refname:short)", "refs/heads/zone/")
    if calls_mode == "zone-query":
        assert calls[:2] == [("for-each-ref", "--format=%(refname:short)", "refs/heads/lane/"), zone_query]
    elif calls_mode == "no-zone-query":
        assert zone_query not in calls


def push_args(tmp_path, monkeypatch, manifest):
    rt = object.__new__(scheduler.Runtime)
    # A manifest outside CT_HOME/teams: the job pushes and runs no sweep (D454), so only the refspecs differ.
    rt.team = SimpleNamespace(backup_min=60, dir=tmp_path, manifest=tmp_path / "teams" / "t.toml",
                              t=SimpleNamespace(repo=Path("/repo"), backup=True, m=manifest))
    rt.log = lambda *args: None
    rt.backup_branches = lambda: ["lane/v2", "zone/v2", "integration", "landing"]
    calls = []

    def fake_git(repo, *args, check):
        assert (repo, args, check) == ("/repo", ("remote", "get-url", "origin"), False)
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(v1, "git", fake_git)
    monkeypatch.setattr(subprocess, "Popen", lambda argv, **kwargs: calls.append(argv))
    rt.backup({}, 7200)
    return calls


@pytest.mark.parametrize("manifest, refs", [
    pytest.param({"land": {"v55": True}}, [
        "refs/heads/lane/v2:refs/backup/lane/v2", "refs/heads/zone/v2:refs/backup/zone/v2",
        "refs/heads/integration:refs/backup/integration", "refs/heads/landing:refs/backup/landing",
    ], id="v55"),
    *[pytest.param(manifest, [
        "refs/heads/lane/v2:refs/heads/lane/v2", "refs/heads/zone/v2:refs/heads/zone/v2",
        "refs/heads/integration:refs/heads/integration", "refs/heads/landing:refs/heads/landing",
    ], id=f"legacy-{i}") for i, manifest in enumerate(LEGACY_MANIFESTS)],
])
def test_backup_v55_push_refs(tmp_path, monkeypatch, manifest, refs):
    assert push_args(tmp_path, monkeypatch, manifest) == [[
        "/bin/sh", "-c", scheduler.Runtime.PUSH_THEN_SWEEP, "backup", *refs,
    ]]
