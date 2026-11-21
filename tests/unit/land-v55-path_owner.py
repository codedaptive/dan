"""Unit contracts for validation path ownership."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_v55_path_owner", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.mark.parametrize("zones,paths,expected", [
    pytest.param({"data": ["."], "training": ["."]}, ("tests/x.py",), "orc", id="root-tie"),
    pytest.param({"data": [""], "training": ["."]}, ("tests/x.py",), "orc", id="empty-root-tie"),
    pytest.param({"data": ["."], "app": ["src/app"]}, ("src/app/t.py",), "app", id="longer"),
    pytest.param({"a": ["tests"], "b": ["tests"]}, ("tests/a.py",), "orc", id="tie"),
    pytest.param({"a": ["tests/unit/land-*.py"], "b": ["tests"]}, ("tests/unit/land-x.py",), "a", id="glob"),
    pytest.param({"a": ["src"]}, ("lib/x",), None, id="unowned"),
    pytest.param({"a": ["tests", "tests"]}, ("tests/a.py",), "a", id="duplicate"),
    pytest.param({"a": ["src/a.py"], "b": ["src"]}, ("src/a.py",), "a", id="file"),
    pytest.param({"a": ["src/app"], "b": ["src"]}, ("src/apple/a.py",), "b", id="boundary"),
    pytest.param({"data": ["."], "app": ["tests/unit"]}, ("tests.unit.test_x", "tests/unit/test_x.py"), "app", id="multi-specific"),
    pytest.param({"a": ["x.py"], "b": ["."]}, ("x.py", "x/py.py"), "a", id="multi-file"),
    pytest.param({"a": ["tests"], "b": ["tests"]}, ("p", "tests/p.py"), "orc", id="multi-tie"),
    pytest.param({"a": ["src"]}, ("lib/x", "lib/x.py"), None, id="multi-unowned"),
])
def test_path_owner(zones, paths, expected):
    assert cl.path_owner(SimpleNamespace(zones=zones), *paths) == expected


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
