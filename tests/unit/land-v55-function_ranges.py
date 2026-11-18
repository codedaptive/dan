"""function_ranges over stubbed rows of the index's nodes table (kind, name, start_line, end_line): the innermost
function or method enclosing the line, both ends inclusive; None when the index cannot answer. The filesystem checks
(host.os.path.islink, isfile) and sqlite are faked."""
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
def virtual_folder():
    return Path("/virtual/folder")


@pytest.fixture
def index(virtual_folder, monkeypatch):
    db = virtual_folder / ".codegraph" / "codegraph.db"
    monkeypatch.setattr(cl, "index_root", Mock(return_value=virtual_folder), raising=False)
    paths = SimpleNamespace(
        islink=Mock(side_effect=lambda path: str(path) not in {
            "/virtual/folder/.codegraph", "/virtual/selected/.codegraph",
        }),
        isfile=Mock(side_effect=lambda path: str(path) in {
            "/virtual/folder/.codegraph/codegraph.db",
            "/virtual/selected/.codegraph/codegraph.db",
        }),
    )
    monkeypatch.setattr(cl, "os", SimpleNamespace(path=paths))
    connection = Mock()
    connection.execute.return_value = []
    sqlite = SimpleNamespace(connect=Mock(return_value=connection), Error=sqlite3.Error)
    monkeypatch.setattr(cl, "sqlite3", sqlite, raising=False)
    monkeypatch.setattr(cl.subprocess, "run", Mock(side_effect=AssertionError("CLI called")))
    return db, sqlite.connect, connection


def test_index_is_read_only_queried_for_path_and_closed(index, virtual_folder):
    db, connect, connection = index
    connection.execute.return_value = [("function", "run", 2, 7)]
    assert cl.function_ranges(None, virtual_folder, "absent-source.py", 3) == [("run", 2, 7)]
    connect.assert_called_once_with(f"file:{db}?mode=ro", uri=True)
    connection.execute.assert_called_once_with("SELECT kind, name, start_line, end_line FROM nodes WHERE file_path = ?", ("absent-source.py",))
    connection.close.assert_called_once_with()


@pytest.mark.parametrize(("line", "expected"), [(1, []), (2, [("run", 2, 7)]), (7, [("run", 2, 7)]), (8, [])])
def test_function_inclusive_boundaries(index, virtual_folder, line, expected):
    index[2].execute.return_value = [("function", "run", 2, 7)]
    assert cl.function_ranges(None, virtual_folder, "a.py", line) == expected


@pytest.mark.parametrize(("line", "expected"), [(8, [("outer", 1, 10)]), (3, [("inner", 3, 4)])])
def test_nested_enclosing_function_is_innermost(index, virtual_folder, line, expected):
    index[2].execute.return_value = [("function", "outer", 1, 10), ("function", "inner", 3, 4)]
    assert cl.function_ranges(None, virtual_folder, "a.py", line) == expected


def test_same_start_selects_shorter_enclosing_function(index, virtual_folder):
    index[2].execute.return_value = [("function", "outer", 3, 10), ("function", "inner", 3, 4)]
    assert cl.function_ranges(None, virtual_folder, "a.py", 3) == [("inner", 3, 4)]


@pytest.mark.parametrize(("rows", "line", "expected"), [
    ([("function", "inner", 3, 4), ("function", "outer", 1, 10)], 3, [("inner", 3, 4)]),
    ([("function", "inner", 3, 4), ("function", "outer", 1, 10)], 8, [("outer", 1, 10)]),
    ([("function", "inner", 3, 4), ("function", "outer", 3, 10)], 3, [("inner", 3, 4)]),
])
def test_innermost_does_not_depend_on_row_order(index, virtual_folder, rows, line, expected):
    index[2].execute.return_value = rows
    assert cl.function_ranges(None, virtual_folder, "a.py", line) == expected


def test_module_level_line_is_not_a_function(index, virtual_folder):
    index[2].execute.return_value = [("file", "a.py", 1, 20), ("function", "run", 5, 8)]
    assert cl.function_ranges(None, virtual_folder, "a.py", 3) == []


@pytest.mark.parametrize("kind", ["class", "variable", "file", "import", "constant"])
def test_non_function_kind_does_not_enclose_line(index, virtual_folder, kind):
    index[2].execute.return_value = [(kind, "symbol", 1, 10)]
    assert cl.function_ranges(None, virtual_folder, "a.py", 3) == []


def test_method_encloses_line(index, virtual_folder):
    index[2].execute.return_value = [("method", "run", 2, 7)]
    assert cl.function_ranges(None, virtual_folder, "a.py", 3) == [("run", 2, 7)]


def test_unindexed_file_returns_none(index, virtual_folder):
    assert cl.function_ranges(None, virtual_folder, "a.py", 3) is None
    index[2].close.assert_called_once_with()


def test_connect_sqlite_error_returns_none(index, virtual_folder):
    index[1].side_effect = sqlite3.OperationalError("unavailable")
    assert cl.function_ranges(None, virtual_folder, "a.py", 3) is None


@pytest.mark.parametrize("error", [sqlite3.OperationalError("unavailable"), OSError("unavailable")])
def test_query_error_returns_none_and_closes_connection(index, virtual_folder, error):
    index[2].execute.side_effect = error
    assert cl.function_ranges(None, virtual_folder, "a.py", 3) is None
    index[2].close.assert_called_once_with()


def test_missing_database_returns_none(index, virtual_folder):
    cl.os.path.isfile.side_effect = lambda path: str(path) != "/virtual/folder/.codegraph/codegraph.db"
    assert cl.function_ranges(None, virtual_folder, "a.py", 3) is None
    cl.os.path.isfile.assert_called_once_with(virtual_folder / ".codegraph" / "codegraph.db")
    index[1].assert_not_called()


def test_symlinked_index_returns_none(index, virtual_folder):
    cl.os.path.islink.side_effect = lambda path: str(path) == "/virtual/folder/.codegraph"
    assert cl.function_ranges(None, virtual_folder, "a.py", 3) is None
    cl.os.path.islink.assert_called_once_with(virtual_folder / ".codegraph")
    index[1].assert_not_called()


def test_selected_root_is_used_for_read_only_database(index, virtual_folder):
    _, connect, connection = index
    selected = Path("/virtual/selected")
    team = SimpleNamespace(repo=Path("/virtual/repo"))
    cl.index_root.return_value = selected
    connection.execute.return_value = [("function", "run", 2, 7)]
    assert cl.function_ranges(team, virtual_folder, "a.py", 3) == [("run", 2, 7)]
    cl.index_root.assert_called_once_with(team, virtual_folder)
    connect.assert_called_once_with("file:/virtual/selected/.codegraph/codegraph.db?mode=ro", uri=True)


def test_filesystem_checks_use_selected_index_paths(index, virtual_folder):
    selected = Path("/virtual/selected")
    cl.index_root.return_value = selected
    index[2].execute.return_value = [("function", "run", 2, 7)]
    assert cl.function_ranges(None, virtual_folder, "a.py", 3) == [("run", 2, 7)]
    cl.os.path.islink.assert_called_once_with(selected / ".codegraph")
    cl.os.path.isfile.assert_called_once_with(selected / ".codegraph" / "codegraph.db")


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
