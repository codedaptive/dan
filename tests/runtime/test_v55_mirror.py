import fnmatch
from types import SimpleNamespace

import pytest


@pytest.fixture
def module(load_session_module):
    return load_session_module("v55_mirror", SimpleNamespace(fnmatch=fnmatch))


@pytest.fixture
def lines():
    calls = []

    def read(*args):
        calls.append(args)
        if args != ("ls-remote", "origin", "refs/backup/*"):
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
REMOTE = ("ls-remote", "origin", "refs/backup/*")
MERGE = ("merge-base", "backup-sha", "local-sha")


@pytest.mark.parametrize(
    "heads,local,allow,keep,branch,mirror_expected,extra_expected,behind_sha,merge_answer,behind_expected,calls_expected",
    [
        pytest.param({}, {}, [], ["release"], None, None, ["refs/backup/feature/topic", "refs/backup/pin/tool"], None, [], None, [REMOTE], id="lists_orphan_backups"),
        pytest.param({}, LOCAL, [], ["release"], None, None, [], None, [], None, None, id="omits_local_backups"),
        pytest.param({}, {"feature/topic": "local"}, ["pin/*"], ["release"], None, None, [], None, [], None, None, id="omits_backups_of_heads_names"),
        pytest.param({"zeta": "z", "alpha": "a"}, {}, [], ["release"], None, None, ["alpha", "refs/backup/feature/topic", "refs/backup/pin/tool", "zeta"], None, [], None, None, id="sorts_orphans_with_heads_leftovers"),
        pytest.param({"feature/topic": "heads-sha"}, LOCAL, [], ["release"], "feature/topic", "backup-sha", None, None, [], None, None, id="uses_backup_for_ordinary_branch"),
        pytest.param({"orphan": "heads-sha"}, LOCAL, [], ["release"], "orphan", None, ["orphan"], None, [], None, None, id="heads_only_branch_is_missing_and_extra"),
        *[pytest.param(HEADS, LOCAL, ["pin/*"], ["release"], b, sha, [], None, [], None, None, id=f"heads_names_use_heads-{b}") for b, sha in HEADS.items()],
        pytest.param({"release": "heads-sha"}, LOCAL, [], None, "release", "wrong-keep", ["release"], None, [], None, None, id="missing_keep_defaults_empty"),
        *[pytest.param({}, LOCAL, [], ["release"], "feature/topic", None, None, "local-sha", answer, expected, [REMOTE, MERGE], id=f"behind_merge_base-{name}") for name, answer, expected in [("ancestor", ["backup-sha"], True), ("not-ancestor", ["other-sha"], False), ("object-not-local", [], False)]],
        pytest.param({}, LOCAL, [], ["release"], "feature/topic", None, None, "backup-sha", [], False, [REMOTE], id="behind_equal_skips_merge_base"),
        pytest.param({}, LOCAL, [], ["release"], "missing", None, None, "local-sha", [], False, [REMOTE], id="behind_missing_backup_skips_merge_base"),
        *[pytest.param(HEADS, LOCAL, ["pin/*"], ["release"], b, sha, None, "local-sha", ["backup-sha"], False, [REMOTE], id=f"behind_heads_names-{b}") for b, sha in HEADS.items()],
    ],
)
def test_v55_mirror(module, lines, heads, local, allow, keep, branch, mirror_expected, extra_expected,
                    behind_sha, merge_answer, behind_expected, calls_expected):
    team = SimpleNamespace(base="main", m={} if keep is None else {"branch_keep": keep})
    lines.merge_base = merge_answer
    mirror, extra, behind = module.v55_mirror(team, heads, local, allow, lines)
    if branch is not None and (behind_sha is None or mirror_expected is not None):
        assert mirror(branch) == mirror_expected
    if extra_expected is not None:
        assert extra == extra_expected
    if behind_sha is not None:
        assert behind(branch, behind_sha) is behind_expected
    if calls_expected is not None:
        assert lines.calls == calls_expected
