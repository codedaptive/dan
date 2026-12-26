# codechi:test rit
"""Branch selection and push destinations for v5.5 and v5.4 backups."""
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from dan.model.git import Worktree
from dan.testing import scheduler as loop

from loop_support import make_runtime

LEGACY_MANIFESTS = [{}, {"land": {}}, {"land": {"v55": False}}, {"land": {"v55": "true"}}]


def backup_branches(manifest, *, prefix="lane/", lane_heads="lane/v2\nlane/cli\n",
                    zone_heads="zone/detached\nzone/v2\n", replay_heads="", checkpoint_heads="",
                    worktree_heads=("feature/wip", "zone/work")):
    team = SimpleNamespace(mirror=SimpleNamespace(
        repo=Path("/repo"), prefix=prefix, exchange="exchange",
        integration="integration", base="main", m=manifest, lab=False,
    ))
    rt = make_runtime(team)
    heads = set(lane_heads.split() + zone_heads.split() + replay_heads.split() + checkpoint_heads.split()
                + list(worktree_heads) + ["exchange", "integration", "landing"])
    git = loop.repository("/repo", heads - {"main", "feature/missing"})
    trees = [Worktree("/repo/work", "", "refs/heads/" + head) for head in worktree_heads]
    heads_by_prefix = {"zone/": zone_heads, "zone-replay/": replay_heads, "checkpoint/": checkpoint_heads,
                       prefix: lane_heads}
    with (patch.object(git, "short_heads", side_effect=lambda repo, key: heads_by_prefix.get(key, "").split()) as queries,
          patch.object(git, "worktrees", return_value=trees)):
        branches = rt.backup_branches()
        return branches, [call.args for call in queries.call_args_list]


@pytest.mark.parametrize("manifest, options, expected, calls_mode", [
    pytest.param({"land": {"v55": True, "enabled": True, "landing": "landing"}}, {
        "lane_heads": "lane/v2\nlane/cli\nmain\npin/other\nland/temp\nworktree-lead\nfeature/missing\n",
        "zone_heads": "zone/detached\nzone/v2\nfeature/missing\n",
        "worktree_heads": ("feature/wip", "zone/work", "zone/v2", "main", "pin/work", "land/work", "worktree-1"),
    }, ["zone/detached", "zone/v2", "integration", "landing", "feature/wip", "zone/work"],
       None, id="v55-selection"),
    pytest.param({"land": {"v55": True}}, {
        "replay_heads": "zone-replay/gitio/bc8e7d632\nzone/v2\nfeature/missing\npin/other\n",
        "checkpoint_heads": "checkpoint/a\nzone-replay/gitio/bc8e7d632\nmain\nland/temp\nworktree-lead\n",
    }, ["zone/detached", "zone/v2", "zone-replay/gitio/bc8e7d632", "checkpoint/a",
        "integration", "feature/wip", "zone/work"], None, id="v55-replay-checkpoint"),
    pytest.param({"land": {"v55": True}}, {"worktree_heads": ("lane/x", "feature/wip")},
                 ["zone/detached", "zone/v2", "integration", "feature/wip"],
                 None, id="v55-checked-out-lane"),
    pytest.param({"land": {"v55": False}}, {"worktree_heads": ("lane/x", "feature/wip")},
                 ["lane/v2", "lane/cli", "exchange", "integration", "lane/x", "feature/wip"],
                 None, id="legacy-checked-out-lane"),
    pytest.param({"land": {"v55": True}}, {}, None, "zone-query", id="v55-zone-query"),
    pytest.param({"land": {"v55": True}}, {"prefix": "zone/", "lane_heads": "zone/v2\nzone/cli\n",
                                           "worktree_heads": ("feature/wip", "zone/work")},
                 ["zone/v2", "zone/cli", "integration", "feature/wip", "zone/work"], None, id="zone-prefix"),
    *[pytest.param(manifest, {}, ["lane/v2", "lane/cli", "exchange", "integration", "feature/wip", "zone/work"],
                   "no-zone-query", id=f"legacy-{i}") for i, manifest in enumerate(LEGACY_MANIFESTS)],
])
def test_backup_v55_selection(manifest, options, expected, calls_mode):
    branches, calls = backup_branches(manifest, **options)
    if expected is not None:
        assert branches == expected
    if calls_mode == "zone-query":
        assert calls == [("/repo", "zone/"), ("/repo", "zone-replay/"), ("/repo", "checkpoint/")]
    elif calls_mode == "no-zone-query":
        assert ("/repo", "lane/") in calls
        assert ("/repo", "zone/") not in calls
        assert ("/repo", "zone-replay/") not in calls
        assert ("/repo", "checkpoint/") not in calls


def push_args(tmp_path, monkeypatch, manifest):
    team = SimpleNamespace(mirror_min=60, dir=tmp_path, manifest=tmp_path / "teams" / "t.toml",
                           mirror=SimpleNamespace(repo=Path("/repo"), m=manifest))
    team.backup_remote = lambda: ("/mirror", "")
    rt = make_runtime(team, log=lambda *args: None)
    rt.backup_branches = lambda: ["lane/v2", "zone/v2", "integration", "landing"]
    calls = []
    git = loop.repository("/repo")
    git.set_config("/repo", "remote.origin.url", "/mirror")
    loop.capture_job(rt.ports.proc, sys.executable, calls)
    rt.backup({}, 7200)
    return [(list(job.argv), job.env["CT_REMOTE"]) for job in calls]


@pytest.mark.parametrize("manifest, refs", [
    pytest.param({"land": {"v55": True}}, [
        "refs/heads/lane/v2:refs/backup/lane/v2", "refs/heads/zone/v2:refs/backup/zone/v2",
        "refs/heads/integration:refs/backup/integration", "refs/heads/landing:refs/backup/landing",
    ], id="v55"),
    *[pytest.param(manifest, [
        "refs/heads/lane/v2:refs/backup/lane/v2", "refs/heads/zone/v2:refs/backup/zone/v2",
        "refs/heads/integration:refs/backup/integration", "refs/heads/landing:refs/backup/landing",
    ], id=f"legacy-{i}") for i, manifest in enumerate(LEGACY_MANIFESTS)],
])
def test_backup_v55_push_refs(tmp_path, monkeypatch, manifest, refs):
    assert push_args(tmp_path, monkeypatch, manifest) == [([
        sys.executable, "-m", "dan.program.mirror", *refs,
    ], "/mirror")]
