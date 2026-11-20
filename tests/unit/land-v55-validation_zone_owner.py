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


def test_tied_path_goes_to_orchestrator():
    team = make_team({"data": ["."], "packaging": ["."], "training": ["."]})
    assert cl.validation_zone(team, "tests/validation/test_x.py") == "orc"


def test_mapped_test_goes_to_mapped_zone_before_path():
    team = make_team({"data": ["."], "training": ["."]},
                     {"training": ["tests/validation/test_x.py"]})
    assert cl.validation_zone(team, "tests/validation/test_x.py") == "training"


def test_unmapped_test_falls_back_to_most_specific_path():
    team = make_team({"data": ["."], "app": ["src/app"]}, {"app": ["another/test.py"]})
    assert cl.validation_zone(team, "src/app/test_y.py") == "app"


def test_no_map_uses_path_without_reading():
    team = make_team({"data": ["."], "app": ["src/app"]})
    assert cl.validation_zone(team, "src/app/test_y.py") == "app"
    team.repo.__truediv__.assert_not_called()


def test_dotted_test_name_falls_back_to_python_path():
    team = make_team({"app": ["src/app/test_y.py"]})
    assert cl.validation_zone(team, "src.app.test_y") == "app"


def test_dotted_name_tied_as_is_goes_to_its_python_path_owner():
    team = make_team({"data": ["."], "training": ["."], "app": ["tests/unit"]})
    assert cl.validation_zone(team, "tests.unit.test_x") == "app"


def test_dotted_name_more_specific_as_python_path_beats_raw_name_owner():
    team = make_team({"data": ["."], "app": ["tests/unit"]})
    assert cl.validation_zone(team, "tests.unit.test_x") == "app"


def test_dotted_name_tied_in_both_forms_goes_to_orchestrator():
    team = make_team({"data": ["."], "training": ["."]})
    assert cl.validation_zone(team, "tests.unit.test_x") == "orc"


def test_slashed_name_is_not_read_in_its_dotted_form():
    team = make_team({"data": ["."], "foo": ["lib/foo"], "lib": ["lib"]})
    assert cl.validation_zone(team, "lib/foo.py") == "lib"


def test_root_python_file_name_is_not_read_in_its_dotted_form():
    team = make_team({"data": ["."], "foo": ["foo"]})
    assert cl.validation_zone(team, "foo.py") == "data"


def test_file_like_name_keeps_its_glob_owner():
    # Orc ruling #6998: the last part is a file extension, so the name is a file, never a module path.
    team = make_team({"web": ["*.ts"], "python": ["check/test/ts.py"]})
    assert cl.validation_zone(team, "check.test.ts") == "web"


def test_dotted_module_name_goes_to_its_python_path_owner():
    team = make_team({"data": ["."], "pkg": ["pkg/mod"]})
    assert cl.validation_zone(team, "pkg.mod.test_x") == "pkg"


@pytest.mark.parametrize("name", ["check.test.tsx", "app.spec.js", "tool.mjs", "Main.swift", "lib.rs", "run.sh",
                                  "a-b.test_x", "1pkg.test_x"])
def test_names_that_are_not_python_modules_are_read_as_given(name):
    # A file extension last part, or a part that is not a Python identifier: no dotted read, so "." owns it alone.
    team = make_team({"data": ["."], "trap": [name.split(".")[0]]})
    assert cl.validation_zone(team, name) == "data"


def test_unowned_test_goes_to_orchestrator():
    team = make_team({"app": ["src/app"]})
    assert cl.validation_zone(team, "other/test_y.py") == "orc"


@pytest.mark.parametrize("name,expected", [
    ("app", "app"),
    ("tests training (failed)", "training"),
    ("suite", "orc"),
    ("tests/validation", "orc"),
    ("validation tests (failed)", "orc"),
])
def test_special_names_take_precedence_over_map_and_path(name, expected):
    team = make_team({"data": ["."], "app": ["."]}, {"data": [name]})
    assert cl.validation_zone(team, name) == expected
    team.repo.__truediv__.assert_not_called()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
