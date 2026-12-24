# codechi:test zut
"""Unit contracts for the optional validation test owner map."""

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import dan.landing.owners.tests_map as subject
import pytest
from dan.testing.landing_review import review_ports  # noqa: F401


def make_team(ports, zones, setting, text=None, error=None):
    repo = MagicMock()
    path = Path("/repo/tests/lanes.json")
    repo.__truediv__.return_value = path
    ports.files.ensure_folder(path.parent)
    if error is None and text is not None:
        ports.files.write_text(path, text)
    ports.files.read_text = MagicMock(wraps=ports.files.read_text)
    return SimpleNamespace(zones=zones, repo=repo, c=lambda key, default: setting if key == "test_owners" else default)


@pytest.mark.parametrize("setting", [None, ""])
def test_unset_or_empty_map_never_reads(ports, setting):
    team = make_team(ports, {"training": ["."]}, setting)
    assert subject.mapped_test_owner(ports, team, "tests/x.py") is None
    team.repo.__truediv__.assert_not_called()


@pytest.mark.parametrize(
    "lanes,name,expected",
    [
        ({"training": ["tests/x.py"]}, "tests/x.py", "training"),
        ({"training": ["tests/x.py"], "data": ["tests/x.py"]}, "tests/x.py", "orc"),
        ({"training": ["test_x"]}, "tests.test_x", "training"),
        ({"training": ["test_x"], "data": ["test_x"]}, "tests.test_x", "orc"),
        ({"training": ["tests/x.py"]}, "tests/other.py", None),
        ({"training": ["tests/x.py"]}, "tests/x", None),
        ({"unknown": ["tests/x.py"]}, "tests/x.py", None),
        ({"training": ["tests/x.py"], "unknown": ["tests/x.py"]}, "tests/x.py", "training"),
        ({"training": ["tests/x.py", "tests/x.py"]}, "tests/x.py", "training"),
    ],
)
def test_map_selects_matches_in_known_zones(ports, lanes, name, expected):
    team = make_team(ports, {"training": ["."], "data": ["."]}, "tests/lanes.json", json.dumps({"lanes": lanes}))
    assert subject.mapped_test_owner(ports, team, name) == expected
    team.repo.__truediv__.assert_called_once_with("tests/lanes.json")
    ports.files.read_text.assert_called_once_with(Path("/repo/tests/lanes.json"))


@pytest.mark.parametrize(
    "text,error",
    [
        (None, OSError("missing")),
        ("{", None),
        ("[]", None),
        ('{"lanes": []}', None),
        ("{}", None),
        ('{"lanes": {"training": "tests/x.py"}}', None),
        ('{"lanes": {"training": ["tests/x.py", 1]}}', None),
    ],
)
def test_bad_map_returns_none_and_reports_one_line(ports, text, error, capsys):
    team = make_team(ports, {"training": ["."]}, "tests/lanes.json", text, error)
    assert subject.mapped_test_owner(ports, team, "tests/x.py") is None
    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == 1
    assert "tests/lanes.json" in lines[0]
