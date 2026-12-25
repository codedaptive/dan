# codechi:test rit
"""Branch selection and push destinations for backups."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from dan.model.git import Worktree
from dan.program.mirror import PUSH_THEN_SWEEP
from dan.testing import scheduler as loop

from loop_support import make_runtime

DISABLED_MANIFESTS = [{}, {"land": {}}, {"land": {"enabled": False}}, {"land": {"v55": True}}]


def backup_branches(manifest, *, prefix="lane/", lane_heads="lane/v2\nlane/cli\n",
                    zone_heads="zone/detached\nzone/v2\n", worktree_heads=("feature/wip", "zone/work")):
    team = SimpleNamespace(mirror=SimpleNamespace(
        repo=Path("/repo"), prefix=prefix, exchange="exchange",
        integration="integration", base="main", m=manifest, lab=False,
    ))
    rt = make_runtime(team)
    heads = set(lane_heads.split() + zone_heads.split() + list(worktree_heads) + ["exchange", "integration", "landing"])
    git = loop.repository("/repo", heads - {"main", "feature/missing"})
    trees = [Worktree("/repo/work", "", "refs/heads/" + head) for head in worktree_heads]
    with (patch.object(git, "short_heads", side_effect=lambda repo, key: (lane_heads if key == prefix else zone_heads).split()) as queries,
          patch.object(git, "worktrees", return_value=trees)):
        branches = rt.backup_branches()
        return branches, [call.args for call in queries.call_args_list]


@pytest.mark.parametrize("manifest, options, expected, calls_mode", [
    pytest.param({"land": {"enabled": True, "landing": "landing"}}, {
        "lane_heads": "lane/v2\nlane/cli\nmain\npin/other\nland/temp\nworktree-lead\nfeature/missing\n",
        "zone_heads": "zone/detached\nzone/v2\nlane/v2\nfeature/missing\n",
        "worktree_heads": ("feature/wip", "zone/work", "zone/v2", "main", "pin/work", "land/work", "worktree-1"),
    }, ["lane/v2", "lane/cli", "zone/detached", "zone/v2", "exchange", "integration", "landing", "feature/wip",
        "zone/work"], "zone-query", id="enabled-selection"),
    pytest.param({"land": {"enabled": True, "v55": False}}, {},
                 ["lane/v2", "lane/cli", "zone/detached", "zone/v2", "exchange", "integration", "landing",
                  "feature/wip", "zone/work"], "zone-query", id="enabled-v55-false"),
    pytest.param({"land": {"enabled": True}}, {"prefix": "zone/", "lane_heads": "zone/v2\nzone/cli\n",
                                               "worktree_heads": ("feature/wip",)},
                 ["zone/v2", "zone/cli", "exchange", "integration", "landing", "feature/wip"], None, id="zone-prefix"),
    *[pytest.param(manifest, {}, ["lane/v2", "lane/cli", "exchange", "integration", "feature/wip", "zone/work"],
                   "no-zone-query", id=f"disabled-{i}") for i, manifest in enumerate(DISABLED_MANIFESTS)],
])
def test_backup_branches_selection(manifest, options, expected, calls_mode):
    branches, calls = backup_branches(manifest, **options)
    if expected is not None:
        assert branches == expected
    zone_query = ("/repo", "zone/")
    if calls_mode == "zone-query":
        assert calls[:2] == [("/repo", "lane/"), zone_query]
    elif calls_mode == "no-zone-query":
        assert zone_query not in calls


def push_args(tmp_path, monkeypatch, manifest):
    team = SimpleNamespace(mirror_min=60, dir=tmp_path, manifest=tmp_path / "teams" / "t.toml",
                           mirror=SimpleNamespace(repo=Path("/repo"), m=manifest))
    rt = make_runtime(team, log=lambda *args: None)
    rt.backup_branches = lambda: ["lane/v2", "zone/v2", "integration", "landing"]
    calls = []
    git = loop.repository("/repo")
    git.set_config("/repo", "remote.origin.url", "/mirror")
    loop.capture_job(rt.ports.proc, "/bin/sh", calls)
    with patch.object(git, "has_remote", wraps=git.has_remote) as query:
        rt.backup({}, 7200)
        query.assert_called_once_with("/repo", "origin")
    return [list(job.argv) for job in calls]


@pytest.mark.parametrize("manifest, refs", [
    pytest.param({"land": {"enabled": True}}, [
        "refs/heads/lane/v2:refs/backup/lane/v2", "refs/heads/zone/v2:refs/backup/zone/v2",
        "refs/heads/integration:refs/backup/integration", "refs/heads/landing:refs/backup/landing",
    ], id="enabled"),
    *[pytest.param(manifest, [
        "refs/heads/lane/v2:refs/backup/lane/v2", "refs/heads/zone/v2:refs/backup/zone/v2",
        "refs/heads/integration:refs/backup/integration", "refs/heads/landing:refs/backup/landing",
    ], id=f"disabled-{i}") for i, manifest in enumerate(DISABLED_MANIFESTS)],
])
def test_backup_push_refs(tmp_path, monkeypatch, manifest, refs):
    assert push_args(tmp_path, monkeypatch, manifest) == [[
        "/bin/sh", "-c", PUSH_THEN_SWEEP, "backup", *refs,
    ]]
