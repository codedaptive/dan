"""The per-run temporary environment, with filesystem calls faked."""
import importlib.util
import os
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("lane_run_tmpdir", ROOT / "share" / "lane_run_tmpdir.py")
module = importlib.util.module_from_spec(spec)
dont_write_bytecode = sys.dont_write_bytecode
try:
    sys.dont_write_bytecode = True
    spec.loader.exec_module(module)
finally:
    sys.dont_write_bytecode = dont_write_bytecode


@pytest.fixture
def operations(monkeypatch):
    calls = []
    monkeypatch.setattr(module.tempfile, "mkdtemp", lambda **kwargs: calls.append(("make", kwargs)) or "/caller/zt-fresh")
    monkeypatch.setattr(module.tempfile, "gettempdir", lambda: "/default")
    monkeypatch.setattr(module.shutil, "rmtree", lambda folder, **kwargs: calls.append(("remove", folder, kwargs)))
    monkeypatch.setattr(os.path, "isdir", lambda path: str(path) == "/caller")
    monkeypatch.setattr(Path, "is_dir", lambda path: str(path) == "/caller")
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


@pytest.mark.parametrize("environ", [{}, {"TMPDIR": ""}, {"TMPDIR": "/missing"}], ids=["missing", "empty", "not-directory"])
def test_invalid_caller_parent_uses_gettempdir(operations, environ):
    with module.lane_run_tmpdir(environ) as result:
        assert result == {"TMPDIR": "/caller/zt-fresh"}
    assert operations == [("make", {"prefix": "zt-", "dir": "/default"}),
                          ("remove", "/caller/zt-fresh", {"ignore_errors": True})]
