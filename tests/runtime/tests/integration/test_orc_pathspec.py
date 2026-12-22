# codechi:test zit
"""Git pathspecs under the coordinator contract for R-41 item 2."""
from dan.hooks.session import Session
from dan.testing.hooks import tree_inputs

import pytest

from dan.hooks.zone_guard.orc_pathspec import orc_pathspec


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    (root / ".git").mkdir(parents=True)
    (root / "docs").mkdir()
    return root.resolve()


@pytest.mark.parametrize("arg, cwd, expected", [
    ("crates/cli/src/main.rs", ".", "crates/cli/src/main.rs"),
    (".", "docs", "docs"),
    (":/", "docs", "."),
    (":(top)", "docs", "."),
    (":/crates/cli", "docs", "crates/cli"),
    (":(top)crates/cli", "docs", "crates/cli"),
    (":(literal)crates/cli/src/main.rs", ".", "crates/cli/src/main.rs"),
    (":(glob)crates/*", ".", "crates"),
    ("crates/*/main.rs", ".", "crates"),
    (":(literal)crates/*", ".", "crates/*"),
    (":(glob)*.rs", "docs", "docs"),
    (":(top,glob)crates/cli/**", "docs", "crates/cli"),
    (":!crates/cli", ".", None),
    (":^crates/cli", ".", None),
    (":(exclude)crates/cli", ".", None),
])
def test_orc_pathspec(repo, arg, cwd, expected):
    assert orc_pathspec(Session(**tree_inputs(repo)), arg, str(repo / cwd)) == (str(repo / expected) if expected is not None else None)


def test_top_without_repository_returns_cwd(tmp_path):
    cwd = tmp_path / "no-repo/docs"
    cwd.mkdir(parents=True)
    assert orc_pathspec(Session(**tree_inputs(tmp_path)), ":/", str(cwd)) == str(cwd.resolve())
