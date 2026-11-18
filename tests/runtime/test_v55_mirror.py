import fnmatch
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def module(monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "v55_mirror", ROOT / "bin" / "land_v55" / "session" / "v55_mirror.py"
    )
    module = importlib.util.module_from_spec(spec)
    module.host = SimpleNamespace(fnmatch=fnmatch)
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    spec.loader.exec_module(module)
    return module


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


@pytest.fixture
def team():
    return SimpleNamespace(base="main", m={"branch_keep": ["release"]})


def test_v55_mirror_lists_orphan_backups(module, team, lines):
    _, extra, _ = module.v55_mirror(team, {}, {}, [], lines)
    assert extra == ["refs/backup/feature/topic", "refs/backup/pin/tool"]
    assert lines.calls == [("ls-remote", "origin", "refs/backup/*")]


def test_v55_mirror_omits_local_backups(module, team, lines):
    _, extra, _ = module.v55_mirror(team, {}, LOCAL, [], lines)
    assert extra == []


def test_v55_mirror_omits_backups_of_heads_names(module, team, lines):
    _, extra, _ = module.v55_mirror(team, {}, {"feature/topic": "local"}, ["pin/*"], lines)
    assert extra == []


def test_v55_mirror_sorts_orphans_with_heads_leftovers(module, team, lines):
    _, extra, _ = module.v55_mirror(team, {"zeta": "z", "alpha": "a"}, {}, [], lines)
    assert extra == ["alpha", "refs/backup/feature/topic", "refs/backup/pin/tool", "zeta"]


def test_v55_mirror_uses_backup_for_ordinary_branch(module, team, lines):
    mirror, _, _ = module.v55_mirror(team, {"feature/topic": "heads-sha"}, LOCAL, [], lines)
    assert mirror("feature/topic") == "backup-sha"


def test_v55_mirror_heads_only_branch_is_missing_and_extra(module, team, lines):
    mirror, extra, _ = module.v55_mirror(team, {"orphan": "heads-sha"}, LOCAL, [], lines)
    assert mirror("orphan") is None
    assert extra == ["orphan"]


@pytest.mark.parametrize(
    ("branch", "sha"),
    [("main", "base-sha"), ("release", "keep-sha"), ("pin/tool", "allow-sha")],
)
def test_v55_mirror_heads_names_use_heads_and_are_not_extra(module, team, lines, branch, sha):
    mirror, extra, _ = module.v55_mirror(
        team, {"main": "base-sha", "release": "keep-sha", "pin/tool": "allow-sha"},
        LOCAL, ["pin/*"], lines,
    )
    assert mirror(branch) == sha
    assert extra == []


def test_v55_mirror_missing_keep_defaults_empty(module, lines):
    team = SimpleNamespace(base="main", m={})
    mirror, extra, _ = module.v55_mirror(team, {"release": "heads-sha"}, LOCAL, [], lines)
    assert mirror("release") == "wrong-keep"
    assert extra == ["release"]


def test_v55_mirror_extra_remote_is_sorted(module, team, lines):
    _, extra, _ = module.v55_mirror(team, {"zeta": "z", "main": "m", "alpha": "a"}, LOCAL, [], lines)
    assert extra == ["alpha", "zeta"]


def test_v55_mirror_reads_backup_refs_once(module, team, lines):
    module.v55_mirror(team, {}, LOCAL, [], lines)
    assert lines.calls == [("ls-remote", "origin", "refs/backup/*")]


@pytest.mark.parametrize(
    ("answer", "expected"),
    [(["backup-sha"], True), (["other-sha"], False), ([], False)],
    ids=["ancestor", "not-ancestor", "object-not-local"],
)
def test_v55_behind_merge_base_result(module, team, lines, answer, expected):
    lines.merge_base = answer
    _, _, behind = module.v55_mirror(team, {}, LOCAL, [], lines)
    assert behind("feature/topic", "local-sha") is expected
    assert lines.calls == [
        ("ls-remote", "origin", "refs/backup/*"),
        ("merge-base", "backup-sha", "local-sha"),
    ]


def test_v55_behind_equal_skips_merge_base(module, team, lines):
    _, _, behind = module.v55_mirror(team, {}, LOCAL, [], lines)
    assert behind("feature/topic", "backup-sha") is False
    assert lines.calls == [("ls-remote", "origin", "refs/backup/*")]


def test_v55_behind_missing_backup_skips_merge_base(module, team, lines):
    _, _, behind = module.v55_mirror(team, {}, LOCAL, [], lines)
    assert behind("missing", "local-sha") is False
    assert lines.calls == [("ls-remote", "origin", "refs/backup/*")]


@pytest.mark.parametrize(
    ("branch", "sha"),
    [("main", "base-sha"), ("release", "keep-sha"), ("pin/tool", "allow-sha")],
    ids=["base", "keep", "allow"],
)
def test_v55_behind_heads_names_skip_merge_base(module, team, lines, branch, sha):
    lines.merge_base = ["backup-sha"]
    mirror, _, behind = module.v55_mirror(
        team, {"main": "base-sha", "release": "keep-sha", "pin/tool": "allow-sha"},
        LOCAL, ["pin/*"], lines,
    )
    assert mirror(branch) == sha
    assert behind(branch, "local-sha") is False
    assert lines.calls == [("ls-remote", "origin", "refs/backup/*")]
