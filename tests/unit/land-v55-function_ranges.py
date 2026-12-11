"""function_ranges over stubbed rows of the index's nodes table (kind, name, start_line, end_line): the innermost
function or method enclosing the line, both ends inclusive; None when the index cannot answer. The filesystem checks
(host.os.path.islink, isfile) and sqlite are faked."""
import importlib
import sqlite3
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_function_ranges", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.fixture
def virtual_folder():
    return Path("/virtual/folder")


@pytest.fixture
def index(virtual_folder, monkeypatch):
    db = virtual_folder / ".codegraph" / "codegraph.db"
    monkeypatch.setattr(cl, "index_root", Mock(return_value=virtual_folder), raising=False)
    paths = SimpleNamespace(islink=Mock(side_effect=lambda path: str(path) != "/virtual/folder/.codegraph"),
                            isfile=Mock(side_effect=lambda path: str(path) == "/virtual/folder/.codegraph/codegraph.db"))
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


@pytest.mark.parametrize(("rows", "line", "expected"), [
    pytest.param([("function", "run", 2, 7)], 1, [], id="before"),
    pytest.param([("function", "run", 2, 7)], 2, [("run", 2, 7)], id="first"),
    pytest.param([("function", "run", 2, 7)], 7, [("run", 2, 7)], id="last"),
    pytest.param([("function", "run", 2, 7)], 8, [], id="after"),
    pytest.param([("function", "outer", 1, 10), ("function", "inner", 3, 4)], 8, [("outer", 1, 10)], id="outer"),
    pytest.param([("function", "outer", 3, 10), ("function", "inner", 3, 4)], 3, [("inner", 3, 4)], id="same-start"),
    pytest.param([("function", "inner", 3, 4), ("function", "outer", 1, 10)], 3, [("inner", 3, 4)], id="reverse-inner"),
    pytest.param([("function", "inner", 3, 4), ("function", "outer", 1, 10)], 8, [("outer", 1, 10)], id="reverse-outer"),
    pytest.param([("function", "inner", 3, 4), ("function", "outer", 3, 10)], 3, [("inner", 3, 4)], id="reverse-same-start"),
    pytest.param([("file", "a.py", 1, 20), ("function", "run", 5, 8)], 3, [], id="module-level"),
    *[pytest.param([(kind, "symbol", 1, 10)], 3, [], id=kind)
      for kind in ("class", "variable", "file", "import", "constant")],
    pytest.param([("method", "run", 2, 7)], 3, [("run", 2, 7)], id="method"),
])
def test_function_ranges_boundaries_and_nesting(index, virtual_folder, rows, line, expected):
    index[2].execute.return_value = rows
    assert cl.function_ranges(None, virtual_folder, "a.py", line) == expected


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


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
