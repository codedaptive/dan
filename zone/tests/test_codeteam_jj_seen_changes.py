import importlib
from pathlib import Path
from unittest.mock import Mock

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def seen_changes(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "share"))
    return importlib.import_module("codeteam_jj_seen_changes").jj_seen_changes


@pytest.mark.parametrize(
    "status,sparse,untracked,expected",
    [
        pytest.param(" M src/a.txt\0", ("src",), ["src/new.txt"],
                     (["src/a.txt"], ["src/new.txt"]), id="git-status-call-and-result"),
        pytest.param(" M src/a.txt\0 D docs/b.txt\0", ("src",), [],
                     (["src/a.txt"], []), id="change-inside-sparse"),
        pytest.param(" M src/a b.txt\0", ("src",), [],
                     (["src/a b.txt"], []), id="tracked-path-with-spaces"),
        pytest.param(" M cargo-target/x\0", (".",), [],
                     (["cargo-target/x"], []), id="root-keeps-tracked-cargo-target"),
        pytest.param("", ("src",), ["cargo-target/debug/out", "src/new.txt", "", "docs/x"],
                     ([], ["src/new.txt"]), id="filter-untracked"),
        pytest.param("", (".",), ["cargo-target/debug/out", "src/new.txt", "", "docs/x"],
                     ([], ["src/new.txt", "docs/x"]), id="root-filters-untracked-cargo-target"),
        pytest.param("", ("src",), [], ([], []), id="empty-status"),
        pytest.param(" M src/z.txt\0\0 D docs/x\0 A src/a.txt\0", ("src",),
                     ["src/z-new", "docs/x", "src/a-new"],
                     (["src/z.txt", "src/a.txt"], ["src/z-new", "src/a-new"]),
                     id="order-and-empty-status-tokens"),
    ],
)
def test_seen_changes(seen_changes, status, sparse, untracked, expected):
    root = object()
    git = Mock(return_value=status)
    assert seen_changes(root, sparse, untracked, git) == expected
    git.assert_called_once_with(
        "status", "--porcelain", "-z", "--no-renames", "--untracked-files=no", cwd=root
    )
