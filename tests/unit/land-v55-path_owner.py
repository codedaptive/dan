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


@pytest.mark.parametrize("zones,path,expected", [
    ({"data": ["."], "training": ["."]}, "tests/x.py", "orc"),
    ({"data": [""], "training": ["."]}, "tests/x.py", "orc"),
    ({"data": ["."], "app": ["src/app"]}, "src/app/t.py", "app"),
    ({"a": ["tests"], "b": ["tests"]}, "tests/a.py", "orc"),
    ({"a": ["tests/unit/land-*.py"], "b": ["tests"]}, "tests/unit/land-x.py", "a"),
    ({"a": ["src"]}, "lib/x", None),
    ({"a": ["tests", "tests"]}, "tests/a.py", "a"),
    ({"a": ["src/a.py"], "b": ["src"]}, "src/a.py", "a"),
    ({"a": ["src/app"], "b": ["src"]}, "src/apple/a.py", "b"),
])
def test_path_owner_uses_longest_holding_entry_and_distinct_zone_ties(zones, path, expected):
    assert cl.path_owner(SimpleNamespace(zones=zones), path) == expected


@pytest.mark.parametrize("zones,paths,expected", [
    ({"data": ["."], "app": ["tests/unit"]}, ("tests.unit.test_x", "tests/unit/test_x.py"), "app"),
    ({"a": ["x.py"], "b": ["."]}, ("x.py", "x/py.py"), "a"),
    ({"a": ["tests"], "b": ["tests"]}, ("p", "tests/p.py"), "orc"),
    ({"a": ["src"]}, ("lib/x", "lib/x.py"), None),
])
def test_path_owner_takes_most_specific_entry_holding_any_path(zones, paths, expected):
    assert cl.path_owner(SimpleNamespace(zones=zones), *paths) == expected


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
