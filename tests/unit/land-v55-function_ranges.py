"""function_ranges over stubbed rows of the index's nodes table (kind, name, start_line, end_line): the innermost
function or method enclosing the line, both ends inclusive; None when the index cannot answer."""
import importlib.machinery
import importlib.util
import sqlite3
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_function_ranges", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.dict("os.environ", {"SSH_AUTH_SOCK": "/tmp/test-agent.sock"}), patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def index(tmp_path, monkeypatch):
    directory = tmp_path / ".codegraph"
    directory.mkdir()
    db = directory / "codegraph.db"
    db.touch()
    connection = Mock()
    connection.execute.return_value = []
    sqlite = SimpleNamespace(connect=Mock(return_value=connection), Error=sqlite3.Error)
    monkeypatch.setattr(cl, "sqlite3", sqlite, raising=False)
    monkeypatch.setattr(cl.subprocess, "run", Mock(side_effect=AssertionError("CLI called")))
    return db, sqlite.connect, connection


def test_index_is_read_only_queried_for_path_and_closed(index, tmp_path):
    db, connect, connection = index
    connection.execute.return_value = [("function", "run", 2, 7)]
    assert cl.function_ranges(None, tmp_path, "absent-source.py", 3) == [("run", 2, 7)]
    connect.assert_called_once_with(f"file:{db}?mode=ro", uri=True)
    connection.execute.assert_called_once_with("SELECT kind, name, start_line, end_line FROM nodes WHERE file_path = ?", ("absent-source.py",))
    connection.close.assert_called_once_with()


@pytest.mark.parametrize(("line", "expected"), [(1, []), (2, [("run", 2, 7)]), (7, [("run", 2, 7)]), (8, [])])
def test_function_inclusive_boundaries(index, tmp_path, line, expected):
    index[2].execute.return_value = [("function", "run", 2, 7)]
    assert cl.function_ranges(None, tmp_path, "a.py", line) == expected


@pytest.mark.parametrize(("line", "expected"), [(8, [("outer", 1, 10)]), (3, [("inner", 3, 4)])])
def test_nested_enclosing_function_is_innermost(index, tmp_path, line, expected):
    index[2].execute.return_value = [("function", "outer", 1, 10), ("function", "inner", 3, 4)]
    assert cl.function_ranges(None, tmp_path, "a.py", line) == expected


def test_same_start_selects_shorter_enclosing_function(index, tmp_path):
    index[2].execute.return_value = [("function", "outer", 3, 10), ("function", "inner", 3, 4)]
    assert cl.function_ranges(None, tmp_path, "a.py", 3) == [("inner", 3, 4)]


@pytest.mark.parametrize(("rows", "line", "expected"), [
    ([("function", "inner", 3, 4), ("function", "outer", 1, 10)], 3, [("inner", 3, 4)]),
    ([("function", "inner", 3, 4), ("function", "outer", 1, 10)], 8, [("outer", 1, 10)]),
    ([("function", "inner", 3, 4), ("function", "outer", 3, 10)], 3, [("inner", 3, 4)]),
])
def test_innermost_does_not_depend_on_row_order(index, tmp_path, rows, line, expected):
    index[2].execute.return_value = rows
    assert cl.function_ranges(None, tmp_path, "a.py", line) == expected


def test_module_level_line_is_not_a_function(index, tmp_path):
    index[2].execute.return_value = [("file", "a.py", 1, 20), ("function", "run", 5, 8)]
    assert cl.function_ranges(None, tmp_path, "a.py", 3) == []


@pytest.mark.parametrize("kind", ["class", "variable", "file", "import", "constant"])
def test_non_function_kind_does_not_enclose_line(index, tmp_path, kind):
    index[2].execute.return_value = [(kind, "symbol", 1, 10)]
    assert cl.function_ranges(None, tmp_path, "a.py", 3) == []


def test_method_encloses_line(index, tmp_path):
    index[2].execute.return_value = [("method", "run", 2, 7)]
    assert cl.function_ranges(None, tmp_path, "a.py", 3) == [("run", 2, 7)]


def test_unindexed_file_returns_none(index, tmp_path):
    assert cl.function_ranges(None, tmp_path, "a.py", 3) is None
    index[2].close.assert_called_once_with()


def test_connect_sqlite_error_returns_none(index, tmp_path):
    index[1].side_effect = sqlite3.OperationalError("unavailable")
    assert cl.function_ranges(None, tmp_path, "a.py", 3) is None


@pytest.mark.parametrize("error", [sqlite3.OperationalError("unavailable"), OSError("unavailable")])
def test_query_error_returns_none_and_closes_connection(index, tmp_path, error):
    index[2].execute.side_effect = error
    assert cl.function_ranges(None, tmp_path, "a.py", 3) is None
    index[2].close.assert_called_once_with()


def test_missing_database_returns_none(index, tmp_path):
    index[0].unlink()
    assert cl.function_ranges(None, tmp_path, "a.py", 3) is None
    index[1].assert_not_called()


def test_symlinked_index_returns_none(tmp_path, monkeypatch):
    target = tmp_path / "real-index"
    target.mkdir()
    (target / "codegraph.db").touch()
    (tmp_path / ".codegraph").symlink_to(target, target_is_directory=True)
    connect = Mock()
    monkeypatch.setattr(cl, "sqlite3", SimpleNamespace(connect=connect, Error=sqlite3.Error), raising=False)
    assert cl.function_ranges(None, tmp_path, "a.py", 3) is None
    connect.assert_not_called()


def test_folder_index_precedes_repo_index(index, tmp_path):
    db, connect, connection = index
    repo = tmp_path / "repo"
    (repo / ".codegraph").mkdir(parents=True)
    (repo / ".codegraph" / "codegraph.db").touch()
    connection.execute.return_value = [("function", "folder_fn", 2, 7)]
    assert cl.function_ranges(SimpleNamespace(repo=repo), tmp_path, "a.py", 3) == [("folder_fn", 2, 7)]
    connect.assert_called_once_with(f"file:{db}?mode=ro", uri=True)


def test_repo_index_used_when_folder_has_none(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    (repo / ".codegraph").mkdir(parents=True)
    db = repo / ".codegraph" / "codegraph.db"
    db.touch()
    connection = Mock()
    connection.execute.return_value = [("function", "repo_fn", 2, 7)]
    connect = Mock(return_value=connection)
    monkeypatch.setattr(cl, "sqlite3", SimpleNamespace(connect=connect, Error=sqlite3.Error), raising=False)
    assert cl.function_ranges(SimpleNamespace(repo=repo), tmp_path, "a.py", 3) == [("repo_fn", 2, 7)]
    connect.assert_called_once_with(f"file:{db}?mode=ro", uri=True)


def test_neither_index_returns_none_without_connecting(tmp_path, monkeypatch):
    connect = Mock()
    monkeypatch.setattr(cl, "sqlite3", SimpleNamespace(connect=connect, Error=sqlite3.Error), raising=False)
    assert cl.function_ranges(SimpleNamespace(repo=tmp_path / "repo"), tmp_path, "a.py", 3) is None
    connect.assert_not_called()


@pytest.mark.parametrize("folder_index", ["missing_db", "symlink", "broken_symlink"])
def test_unusable_folder_index_does_not_fall_back(tmp_path, monkeypatch, folder_index):
    repo = tmp_path / "repo"
    (repo / ".codegraph").mkdir(parents=True)
    (repo / ".codegraph" / "codegraph.db").touch()
    index = tmp_path / ".codegraph"
    if folder_index == "missing_db":
        index.mkdir()
    else:
        target = tmp_path / "target"
        if folder_index == "symlink":
            target.mkdir()
            (target / "codegraph.db").touch()
        index.symlink_to(target, target_is_directory=True)
    connect = Mock()
    monkeypatch.setattr(cl, "sqlite3", SimpleNamespace(connect=connect, Error=sqlite3.Error), raising=False)
    assert cl.function_ranges(SimpleNamespace(repo=repo), tmp_path, "a.py", 3) is None
    connect.assert_not_called()


def test_symlinked_repo_index_returns_none(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    target = tmp_path / "target"
    target.mkdir()
    (target / "codegraph.db").touch()
    (repo / ".codegraph").symlink_to(target, target_is_directory=True)
    connect = Mock()
    monkeypatch.setattr(cl, "sqlite3", SimpleNamespace(connect=connect, Error=sqlite3.Error), raising=False)
    assert cl.function_ranges(SimpleNamespace(repo=repo), tmp_path, "a.py", 3) is None
    connect.assert_not_called()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
