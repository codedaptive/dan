"""The ancestry predicate used to exclude landings already in a work order's tree."""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_merged_landing import merged_landing


@pytest.fixture
def commits(tmp_path):
    def checked(*args):
        result = subprocess.run(["git", *args], cwd=tmp_path, capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        return result.stdout.strip()

    checked("init", "-q")
    checked("config", "user.name", "Test")
    checked("config", "user.email", "test@example.invalid")
    checked("commit", "--allow-empty", "-qm", "base")
    base = checked("rev-parse", "HEAD")
    checked("commit", "--allow-empty", "-qm", "next")
    return tmp_path, {"base": base, "tip": checked("rev-parse", "HEAD")}


@pytest.mark.parametrize("commit, tips, expected, called", [
    ("base", ["tip"], True, [("base", "tip")]),
    ("tip", ["base"], False, [("tip", "base")]),
    ("tip", ["base", "tip"], True, [("tip", "base"), ("tip", "tip")]),
    ("tip", [], False, []),
    ("tip", ["tip"], True, [("tip", "tip")]),
], ids=["ancestor", "not-ancestor", "second-tip", "no-tips", "equal"])
def test_merged_landing(commits, commit, tips, expected, called):
    root, hashes = commits
    calls = []

    def git(*args):
        calls.append(args)
        return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)

    assert merged_landing(git, hashes[commit], iter(hashes[tip] for tip in tips)) is expected
    assert calls == [("merge-base", "--is-ancestor", hashes[a], hashes[b]) for a, b in called]


def test_oserror_from_git_propagates():
    calls = []

    def git(*args):
        calls.append(args)
        raise OSError("git unavailable")

    with pytest.raises(OSError):
        merged_landing(git, "commit", ["first", "second"])
    assert calls == [("merge-base", "--is-ancestor", "commit", "first")]
