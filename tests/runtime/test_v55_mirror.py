# codechi:test zut
from types import SimpleNamespace

import pytest
from dan.runtime.worktrees import Worktrees


@pytest.fixture
def module():
    return Worktrees


@pytest.fixture
def lines():
    calls = []

    def read(*args):
        calls.append(args)
        if args != ("ls-remote", "mirror", "refs/backup/*"):
            assert args == ("merge-base", "backup-sha", "local-sha")
            return read.merge_base
        return [
            "backup-sha\trefs/backup/feature/topic",
            "wrong-base refs/backup/main",
            "wrong-keep refs/backup/release",
            "wrong-allow refs/backup/pin/tool",
        ]

    read.calls = calls
    read.merge_base = []
    return read


LOCAL = {"feature/topic": "local-sha", "main": "local-sha", "release": "local-sha", "pin/tool": "local-sha"}
HEADS = {"main": "base-sha", "release": "keep-sha", "pin/tool": "allow-sha"}
REMOTE = ("ls-remote", "mirror", "refs/backup/*")
MERGE = ("merge-base", "backup-sha", "local-sha")


@pytest.mark.parametrize(
    "heads,local,allow,keep,branch,mirror_expected,extra_expected,behind_sha,merge_answer,behind_expected,calls_expected,target",
    [
        pytest.param({}, {}, [], [], "feature/topic", None, [], "local-sha", [], False, [], "", id="off"),
        pytest.param({}, {}, [], ["release"], None, None, ["refs/backup/feature/topic", "refs/backup/pin/tool"], None, [], None, [REMOTE], "mirror", id="lists_orphan_backups"),
        pytest.param({}, LOCAL, [], ["release"], None, None, [], None, [], None, None, "mirror", id="omits_local_backups"),
        pytest.param({}, {"feature/topic": "local"}, ["pin/*"], ["release"], None, None, [], None, [], None, None, "mirror", id="omits_backups_of_heads_names"),
        pytest.param({"zeta": "z", "alpha": "a"}, {}, [], ["release"], None, None, ["alpha", "refs/backup/feature/topic", "refs/backup/pin/tool", "zeta"], None, [], None, None, "mirror", id="sorts_orphans_with_heads_leftovers"),
        pytest.param({"feature/topic": "heads-sha"}, LOCAL, [], ["release"], "feature/topic", "backup-sha", None, None, [], None, None, "mirror", id="uses_backup_for_ordinary_branch"),
        pytest.param({"orphan": "heads-sha"}, LOCAL, [], ["release"], "orphan", None, ["orphan"], None, [], None, None, "mirror", id="heads_only_branch_is_missing_and_extra"),
        *[pytest.param(HEADS, LOCAL, ["pin/*"], ["release"], b, sha, [], None, [], None, None, "mirror", id=f"heads_names_use_heads-{b}") for b, sha in HEADS.items()],
        pytest.param({"release": "heads-sha"}, LOCAL, [], None, "release", "wrong-keep", ["release"], None, [], None, None, "mirror", id="missing_keep_defaults_empty"),
        *[pytest.param({}, LOCAL, [], ["release"], "feature/topic", None, None, "local-sha", answer, expected, [REMOTE, MERGE], "mirror", id=f"behind_merge_base-{name}") for name, answer, expected in [("ancestor", ["backup-sha"], True), ("not-ancestor", ["other-sha"], False), ("object-not-local", [], False)]],
        pytest.param({}, LOCAL, [], ["release"], "feature/topic", None, None, "backup-sha", [], False, [REMOTE], "mirror", id="behind_equal_skips_merge_base"),
        pytest.param({}, LOCAL, [], ["release"], "missing", None, None, "local-sha", [], False, [REMOTE], "mirror", id="behind_missing_backup_skips_merge_base"),
        *[pytest.param(HEADS, LOCAL, ["pin/*"], ["release"], b, sha, None, "local-sha", ["backup-sha"], False, [REMOTE], "mirror", id=f"behind_heads_names-{b}") for b, sha in HEADS.items()],
    ],
)
def test_v55_mirror(module, lines, heads, local, allow, keep, branch, mirror_expected, extra_expected,
                    behind_sha, merge_answer, behind_expected, calls_expected, target):
    team = SimpleNamespace(base="main", m={} if keep is None else {"branch_keep": keep})
    lines.merge_base = merge_answer
    mirror, extra, behind = module.v55_mirror(team, heads, local, allow, lines, target, heads_enabled=True, save_push=False)
    if branch is not None and (behind_sha is None or mirror_expected is not None or target == ""):
        assert mirror(branch) == mirror_expected
    if extra_expected is not None:
        assert extra == extra_expected
    if behind_sha is not None:
        assert behind(branch, behind_sha) is behind_expected
    if calls_expected is not None:
        assert lines.calls == calls_expected


@pytest.mark.parametrize("manifest,save_push,expected", [
    pytest.param({}, False, "backup-sha", id="mirror-on"),
    pytest.param({"mirror_remote": "none"}, False, "local-sha", id="mirror-none"),
    pytest.param({"local_only": True}, False, "local-sha", id="local-only"),
    pytest.param({}, True, "local-sha", id="save-push"),
])
def test_v55_mirror_backup_policy(module, lines, manifest, save_push, expected):
    team = SimpleNamespace(base="main", m=manifest)
    mirror, _, _ = module.v55_mirror(
        team, {}, {"feature/topic": "local-sha"}, [], lines, "mirror", heads_enabled=True, save_push=save_push
    )
    assert mirror("feature/topic") == expected
