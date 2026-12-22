# codechi:test zit
"""Manifest and test-map ownership of validation failures."""
import json
from types import SimpleNamespace
from unittest.mock import Mock
import pytest
from dan.landing.validation.findings import validation_zone
from dan.testing.validation import validation_inputs


def make_team(zones, lanes=None):
    ports = validation_inputs()
    config = {}
    if lanes is not None:
        config["test_owners"] = "lanes.json"
        ports.files.write_text(ports.root / "lanes.json", json.dumps({"lanes": lanes}))
    ports.files.read_text = Mock(wraps=ports.files.read_text)
    return SimpleNamespace(ports=ports, repo=ports.root, zones=zones, c=lambda key, default: config.get(key, default))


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
    assert validation_zone(team.ports, team, name) == expected


def test_no_map_uses_path_without_reading():
    team = make_team({"data": ["."], "app": ["src/app"]})
    assert validation_zone(team.ports, team, "src/app/test_y.py") == "app"
    team.ports.files.read_text.assert_not_called()


@pytest.mark.parametrize("name", ["check.test.tsx", "app.spec.js", "tool.mjs", "Main.swift", "lib.rs", "run.sh",
                                  "a-b.test_x", "1pkg.test_x"])
def test_names_that_are_not_python_modules_are_read_as_given(name):
    # A file extension last part, or a part that is not a Python identifier: no dotted read, so "." owns it alone.
    team = make_team({"data": ["."], "trap": [name.split(".")[0]]})
    assert validation_zone(team.ports, team, name) == "data"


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
    assert validation_zone(team.ports, team, name) == expected
    team.ports.files.read_text.assert_not_called()
