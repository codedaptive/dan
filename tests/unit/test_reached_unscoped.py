# codechi:test zut
from pathlib import Path
import pytest
from dan.integration.unscoped_reach import unscoped_reach

@pytest.mark.parametrize(
    "path,base,expected",
    [
        pytest.param("Makefile", "HEAD", (set(), None), id="root-script"),
        pytest.param("docs/lanes/tools.md", "HEAD", (set(), None), id="document"),
        pytest.param("Cargo.lock", None, (None, "no-base"), id="lock-without-base"),
    ],
)
def test_unscoped_defaults(path, base, expected, worktree_history):
    assert unscoped_reach(Path("/nonexistent"), path, base, (".md",), lambda _: set(), ports=worktree_history) == expected
