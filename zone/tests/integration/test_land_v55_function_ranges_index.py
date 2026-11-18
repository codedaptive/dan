"""Read function ranges from a file-backed CodeGraph index."""

import importlib.machinery
import importlib.util
import os
from pathlib import Path
import sqlite3
import sys
from types import SimpleNamespace

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)

ROOT = Path(__file__).resolve().parents[3]

# FTS triggers are omitted because this fixture does not create nodes_fts.
NODES_SCHEMA = """CREATE TABLE nodes (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    name TEXT NOT NULL,
    qualified_name TEXT NOT NULL,
    file_path TEXT NOT NULL,
    language TEXT NOT NULL,
    start_line INTEGER NOT NULL,
    end_line INTEGER NOT NULL,
    start_column INTEGER NOT NULL,
    end_column INTEGER NOT NULL,
    docstring TEXT,
    signature TEXT,
    visibility TEXT,
    is_exported INTEGER DEFAULT 0,
    is_async INTEGER DEFAULT 0,
    is_static INTEGER DEFAULT 0,
    is_abstract INTEGER DEFAULT 0,
    decorators TEXT, -- JSON array
    type_parameters TEXT, -- JSON array
    return_type TEXT, -- normalized return/result type name (e.g. C++ method return, for receiver-type inference)
    updated_at INTEGER NOT NULL
);"""


@pytest.fixture
def indexed_land(tmp_path, monkeypatch):
    for key in list(os.environ):
        if key.startswith(("GIT_", "JJ_", "CODETEAM_", "HERDR_")):
            monkeypatch.delenv(key)
    monkeypatch.setenv("SSH_AUTH_SOCK", str(tmp_path / "ssh.sock"))
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(tmp_path / "queue"))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_TERMINAL_PROMPT", "0")
    loader = importlib.machinery.SourceFileLoader("ranges_codeteam_land", str(ROOT / "bin/codeteam-land"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    cl = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, loader.name, cl)
    loader.exec_module(cl)

    index = tmp_path / ".codegraph"
    index.mkdir()
    with sqlite3.connect(index / "codegraph.db") as connection:
        connection.execute(NODES_SCHEMA)
        connection.executemany(
            """INSERT INTO nodes
               (id, kind, name, qualified_name, file_path, language,
                start_line, end_line, start_column, end_column, updated_at)
               VALUES (?, ?, ?, ?, 'a.py', 'python', ?, ?, 0, 0, 0)""",
            [
                ("file", "file", "a.py", "a.py", 1, 15),
                ("outer", "function", "outer", "outer", 1, 10),
                ("inner", "function", "inner", "outer.inner", 3, 4),
                ("class", "class", "Example", "Example", 11, 15),
                ("variable", "variable", "value", "Example.value", 12, 12),
            ],
        )
    return cl, tmp_path


def test_innermost_function_wins(indexed_land):
    cl, folder = indexed_land
    assert cl.function_ranges(None, folder, "a.py", 3) == [("inner", 3, 4)]


def test_outer_function_contains_line_outside_inner(indexed_land):
    cl, folder = indexed_land
    assert cl.function_ranges(None, folder, "a.py", 8) == [("outer", 1, 10)]


@pytest.mark.parametrize(
    ("line", "expected"),
    [(1, [("outer", 1, 10)]), (10, [("outer", 1, 10)]), (4, [("inner", 3, 4)])],
    ids=["outer-first", "outer-last", "inner-last"],
)
def test_function_boundaries_are_inclusive(indexed_land, line, expected):
    cl, folder = indexed_land
    assert cl.function_ranges(None, folder, "a.py", line) == expected


def test_non_function_line_returns_empty_list(indexed_land):
    cl, folder = indexed_land
    assert cl.function_ranges(None, folder, "a.py", 12) == []


def test_unindexed_path_returns_none(indexed_land):
    cl, folder = indexed_land
    assert cl.function_ranges(None, folder, "b.py", 3) is None


def test_repo_index_supplies_innermost_function_when_folder_has_none(indexed_land):
    cl, repo = indexed_land
    folder = repo / "folder"
    folder.mkdir()
    assert cl.function_ranges(SimpleNamespace(repo=repo), folder, "a.py", 3) == [("inner", 3, 4)]


def test_folder_index_wins_over_different_repo_rows(indexed_land):
    cl, folder = indexed_land
    repo = folder / "repo"
    index = repo / ".codegraph"
    index.mkdir(parents=True)
    with sqlite3.connect(index / "codegraph.db") as connection:
        connection.execute(NODES_SCHEMA)
        connection.execute(
            """INSERT INTO nodes
               (id, kind, name, qualified_name, file_path, language,
                start_line, end_line, start_column, end_column, updated_at)
               VALUES ('repo', 'function', 'repo_fn', 'repo_fn', 'a.py', 'python', 2, 5, 0, 0, 0)"""
        )
    assert cl.function_ranges(SimpleNamespace(repo=repo), folder, "a.py", 3) == [("inner", 3, 4)]


def test_symlinked_index_returns_none(indexed_land):
    cl, folder = indexed_land
    index = folder / ".codegraph"
    index.rename(folder / "index")
    index.symlink_to(folder / "index", target_is_directory=True)
    assert cl.function_ranges(None, folder, "a.py", 3) is None


@pytest.mark.parametrize("unusable", ["missing_db", "symlink", "broken_symlink"])
def test_unusable_folder_index_never_falls_back_to_repo(indexed_land, unusable):
    cl, repo = indexed_land
    folder = repo / "folder"
    folder.mkdir()
    index = folder / ".codegraph"
    if unusable == "missing_db":
        index.mkdir()
    else:
        target = repo / ".codegraph" if unusable == "symlink" else folder / "missing"
        index.symlink_to(target, target_is_directory=True)
    assert cl.function_ranges(SimpleNamespace(repo=repo), folder, "a.py", 3) is None


def test_symlinked_repo_index_is_refused(indexed_land):
    cl, repo = indexed_land
    index = repo / ".codegraph"
    index.rename(repo / "actual-index")
    index.symlink_to(repo / "actual-index", target_is_directory=True)
    folder = repo / "folder"
    folder.mkdir()
    assert cl.function_ranges(SimpleNamespace(repo=repo), folder, "a.py", 3) is None


def test_missing_both_databases_returns_none(indexed_land):
    cl, root = indexed_land
    folder = root / "folder"
    repo = root / "repo"
    folder.mkdir()
    repo.mkdir()
    assert cl.function_ranges(SimpleNamespace(repo=repo), folder, "a.py", 3) is None
