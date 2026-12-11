"""The per-run temporary environment, with filesystem calls faked."""
import os

import pytest

import lane_run_tmpdir as module


@pytest.fixture
def operations(monkeypatch):
    calls = []
    monkeypatch.setattr(module.tempfile, "mkdtemp", lambda **kwargs: calls.append(("make", kwargs)) or "/caller/zt-fresh")
    monkeypatch.setattr(module.tempfile, "gettempdir", lambda: "/default")
    monkeypatch.setattr(module.shutil, "rmtree", lambda folder, **kwargs: calls.append(("remove", folder, kwargs)))
    monkeypatch.setattr(os.path, "isdir", lambda path: str(path) == "/caller")
    return calls


def test_caller_parent_fresh_environment_and_normal_cleanup(operations):
    environ = {"TMPDIR": "/caller", "HOME": "/home", "OTHER": "value"}
    with module.lane_run_tmpdir(environ) as result:
        assert result == {"TMPDIR": "/caller/zt-fresh", "HOME": "/home", "OTHER": "value"}
        assert result is not environ
        assert environ == {"TMPDIR": "/caller", "HOME": "/home", "OTHER": "value"}
        assert operations == [("make", {"prefix": "zt-", "dir": "/caller"})]
    assert operations == [("make", {"prefix": "zt-", "dir": "/caller"}),
                          ("remove", "/caller/zt-fresh", {"ignore_errors": True})]
    assert environ == {"TMPDIR": "/caller", "HOME": "/home", "OTHER": "value"}


def test_exception_propagates_after_cleanup(operations):
    with pytest.raises(ValueError, match="sentinel"):
        with module.lane_run_tmpdir({"TMPDIR": "/caller"}):
            raise ValueError("sentinel")
    assert operations == [("make", {"prefix": "zt-", "dir": "/caller"}),
                          ("remove", "/caller/zt-fresh", {"ignore_errors": True})]



def test_home_caller_parent_is_read_from_home(operations, monkeypatch):
    monkeypatch.setenv("HOME", "/")
    with module.lane_run_tmpdir({"TMPDIR": "~/caller"}):
        pass
    assert operations[0] == ("make", {"prefix": "zt-", "dir": "/caller"})


@pytest.mark.parametrize("environ", [{}, {"TMPDIR": ""}, {"TMPDIR": "/missing"}], ids=["missing", "empty", "not-directory"])
def test_invalid_caller_parent_uses_gettempdir(operations, environ):
    with module.lane_run_tmpdir(environ) as result:
        assert result == {"TMPDIR": "/caller/zt-fresh"}
    assert operations == [("make", {"prefix": "zt-", "dir": "/default"}),
                          ("remove", "/caller/zt-fresh", {"ignore_errors": True})]
