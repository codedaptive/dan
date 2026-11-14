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
        return [
            "backup-sha\trefs/backup/feature/topic",
            "wrong-base refs/backup/main",
            "wrong-keep refs/backup/release",
            "wrong-allow refs/backup/pin/tool",
        ]

    read.calls = calls
    return read


@pytest.fixture
def team():
    return SimpleNamespace(base="main", m={"branch_keep": ["release"]})


def test_v55_mirror_uses_backup_for_ordinary_branch(module, team, lines):
    mirror, _ = module.v55_mirror(team, {"feature/topic": "heads-sha"}, [], lines)
    assert mirror("feature/topic") == "backup-sha"


def test_v55_mirror_heads_only_branch_is_missing_and_extra(module, team, lines):
    mirror, extra = module.v55_mirror(team, {"orphan": "heads-sha"}, [], lines)
    assert mirror("orphan") is None
    assert extra == ["orphan"]


@pytest.mark.parametrize(
    ("branch", "sha"),
    [("main", "base-sha"), ("release", "keep-sha"), ("pin/tool", "allow-sha")],
)
def test_v55_mirror_heads_names_use_heads_and_are_not_extra(module, team, lines, branch, sha):
    mirror, extra = module.v55_mirror(
        team, {"main": "base-sha", "release": "keep-sha", "pin/tool": "allow-sha"},
        ["pin/*"], lines,
    )
    assert mirror(branch) == sha
    assert extra == []


def test_v55_mirror_missing_keep_defaults_empty(module, lines):
    team = SimpleNamespace(base="main", m={})
    mirror, extra = module.v55_mirror(team, {"release": "heads-sha"}, [], lines)
    assert mirror("release") == "wrong-keep"
    assert extra == ["release"]


def test_v55_mirror_extra_remote_is_sorted(module, team, lines):
    _, extra = module.v55_mirror(team, {"zeta": "z", "main": "m", "alpha": "a"}, [], lines)
    assert extra == ["alpha", "zeta"]


def test_v55_mirror_reads_backup_refs_once(module, team, lines):
    module.v55_mirror(team, {}, [], lines)
    assert lines.calls == [("ls-remote", "origin", "refs/backup/*")]
