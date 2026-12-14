#!/opt/homebrew/bin/python3 -u
"""Reach of changed files outside every zone's scope."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))
sys.path.insert(0, str(ROOT / "share"))
from codeteam_unscoped_reach import unscoped_reach  # noqa: E402


@pytest.mark.parametrize(
    "path,base,expected",
    [
        pytest.param("Makefile", "HEAD", set(), id="root-script"),
        pytest.param("docs/lanes/tools.md", "HEAD", set(), id="document"),
        pytest.param("Cargo.lock", None, None, id="lock-without-base"),
    ],
)
def test_unscoped_reach(path, base, expected, worktree_history):
    assert unscoped_reach(Path("/nonexistent"), path, base, (".md",), lambda _: set(), ports=worktree_history) == expected


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
