import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share/claude-hooks"))
from orc_git_paths import orc_git_paths


@pytest.mark.parametrize("sub, rest, expected", [
    ("restore", ["-s", "HEAD", "a", "--source", "other", "b", "--", "-x"], ["a", "b", "-x"]),
    ("restore", ["--pathspec-from-file", "names", "x"], ["x"]),
    ("checkout", ["-b", "branch", "HEAD", "--", "a", "-b"], ["a", "-b"]),
    ("checkout", ["branch", "dir"], ["branch", "dir"]),
    ("restore", ["--source=HEAD", "x"], ["x"]),
    ("restore", [], []),
    ("restore", ["-S", "x"], []),
])
def test_orc_git_paths(sub, rest, expected):
    assert orc_git_paths(sub, rest) == expected
