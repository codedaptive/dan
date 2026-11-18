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


class FakePath:
    def __init__(self, text, state=None):
        self.text = text
        self.state = state if state is not None else {"symlink": False, "file": True}

    def __truediv__(self, part):
        return FakePath(f"{self.text}/{part}", self.state)

    def __str__(self):
        return self.text

    def is_symlink(self):
        return self.state["symlink"]

    def exists(self):
        return True

    def is_file(self):
        return self.state["file"]


@pytest.fixture
def tmp_path():
    return FakePath("/virtual/folder")


@pytest.fixture
def index(tmp_path, monkeypatch):
    db = tmp_path / ".codegraph" / "codegraph.db"
    monkeypatch.setattr(cl, "index_root", Mock(return_value=tmp_path), raising=False)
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
    tmp_path.state["file"] = False
    assert cl.function_ranges(None, tmp_path, "a.py", 3) is None
    index[1].assert_not_called()


def test_symlinked_index_returns_none(index, tmp_path):
    tmp_path.state["symlink"] = True
    assert cl.function_ranges(None, tmp_path, "a.py", 3) is None
    index[1].assert_not_called()


def test_selected_root_is_used_for_read_only_database(index, tmp_path):
    _, connect, connection = index
    selected = FakePath("/virtual/selected")
    team = SimpleNamespace(repo=FakePath("/virtual/repo"))
    cl.index_root.return_value = selected
    connection.execute.return_value = [("function", "run", 2, 7)]
    assert cl.function_ranges(team, tmp_path, "a.py", 3) == [("run", 2, 7)]
    cl.index_root.assert_called_once_with(team, tmp_path)
    connect.assert_called_once_with("file:/virtual/selected/.codegraph/codegraph.db?mode=ro", uri=True)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
