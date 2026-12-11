"""Unit contracts for routing validation failures to a finding owner."""
import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_v55_validation_zone_owner", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def make_team(zones, lanes=None):
    repo = MagicMock()
    repo.__truediv__.return_value.read_text.return_value = json.dumps({"lanes": lanes})
    config = {"test_owners": "tests/lanes.json"} if lanes is not None else {}
    return SimpleNamespace(zones=zones, repo=repo, c=lambda key, default: config.get(key, default))


@pytest.mark.parametrize("zones, lanes, name, expected", [
    pytest.param({"data": ["."], "packaging": ["."], "training": ["."]}, None, "tests/validation/test_x.py", "orc", id="tied-path"),
    pytest.param({"data": ["."], "training": ["."]}, {"training": ["tests/validation/test_x.py"]}, "tests/validation/test_x.py", "training", id="mapped"),
    pytest.param({"data": ["."], "app": ["src/app"]}, {"app": ["another/test.py"]}, "src/app/test_y.py", "app", id="unmapped"),
    pytest.param({"app": ["src/app/test_y.py"]}, None, "src.app.test_y", "app", id="dotted-path"),
    pytest.param({"data": ["."], "training": ["."], "app": ["tests/unit"]}, None, "tests.unit.test_x", "app", id="raw-tie"),
    pytest.param({"data": ["."], "app": ["tests/unit"]}, None, "tests.unit.test_x", "app", id="python-more-specific"),
    pytest.param({"data": ["."], "training": ["."]}, None, "tests.unit.test_x", "orc", id="both-tied"),
    pytest.param({"data": ["."], "foo": ["lib/foo"], "lib": ["lib"]}, None, "lib/foo.py", "lib", id="slashed"),
    pytest.param({"data": ["."], "foo": ["foo"]}, None, "foo.py", "data", id="root-file"),
    pytest.param({"web": ["*.ts"], "python": ["check/test/ts.py"]}, None, "check.test.ts", "web", id="extension"),
    pytest.param({"data": ["."], "pkg": ["pkg/mod"]}, None, "pkg.mod.test_x", "pkg", id="module"),
    pytest.param({"app": ["src/app"]}, None, "other/test_y.py", "orc", id="unowned"),
])
def test_validation_zone_ownership(zones, lanes, name, expected):
    team = make_team(zones, lanes)
    assert cl.validation_zone(team, name) == expected


def test_no_map_uses_path_without_reading():
    team = make_team({"data": ["."], "app": ["src/app"]})
    assert cl.validation_zone(team, "src/app/test_y.py") == "app"
    team.repo.__truediv__.assert_not_called()


@pytest.mark.parametrize("name", ["check.test.tsx", "app.spec.js", "tool.mjs", "Main.swift", "lib.rs", "run.sh",
                                  "a-b.test_x", "1pkg.test_x"])
def test_names_that_are_not_python_modules_are_read_as_given(name):
    # A file extension last part, or a part that is not a Python identifier: no dotted read, so "." owns it alone.
    team = make_team({"data": ["."], "trap": [name.split(".")[0]]})
    assert cl.validation_zone(team, name) == "data"


@pytest.mark.parametrize("name,expected", [
    ("app", "app"),
    ("tests training (failed)", "training"),
    ("suite", "orc"),
    ("tests/validation", "orc"),
    ("validation tests (failed)", "orc"),
    ("integration tests (tests/integration)", "orc"),
])
def test_special_names_take_precedence_over_map_and_path(name, expected):
    team = make_team({"data": ["."], "app": ["."]}, {"data": [name]})
    assert cl.validation_zone(team, name) == expected
    team.repo.__truediv__.assert_not_called()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
