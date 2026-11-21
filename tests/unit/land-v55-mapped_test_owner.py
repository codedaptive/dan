"""Unit contracts for the optional validation test owner map."""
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
loader = importlib.machinery.SourceFileLoader("cl_v55_mapped_test_owner", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def make_team(zones, setting, text=None, error=None):
    repo = MagicMock()
    repo.__truediv__.return_value.read_text.return_value = text
    repo.__truediv__.return_value.read_text.side_effect = error
    return SimpleNamespace(zones=zones, repo=repo, c=lambda key, default: setting if key == "test_owners" else default)


@pytest.mark.parametrize("setting", [None, ""])
def test_unset_or_empty_map_never_reads(setting):
    team = make_team({"training": ["."]}, setting)
    assert cl.mapped_test_owner(team, "tests/x.py") is None
    team.repo.__truediv__.assert_not_called()


@pytest.mark.parametrize("lanes,name,expected", [
    ({"training": ["tests/x.py"]}, "tests/x.py", "training"),
    ({"training": ["tests/x.py"], "data": ["tests/x.py"]}, "tests/x.py", "orc"),
    ({"training": ["tests/x.py"]}, "tests/other.py", None),
    ({"training": ["tests/x.py"]}, "tests/x", None),
    ({"unknown": ["tests/x.py"]}, "tests/x.py", None),
    ({"training": ["tests/x.py"], "unknown": ["tests/x.py"]}, "tests/x.py", "training"),
    ({"training": ["tests/x.py", "tests/x.py"]}, "tests/x.py", "training"),
])
def test_map_selects_exact_matches_in_known_zones(lanes, name, expected):
    team = make_team({"training": ["."], "data": ["."]}, "tests/lanes.json", json.dumps({"lanes": lanes}))
    assert cl.mapped_test_owner(team, name) == expected
    team.repo.__truediv__.assert_called_once_with("tests/lanes.json")
    team.repo.__truediv__.return_value.read_text.assert_called_once_with()


@pytest.mark.parametrize("text,error", [
    (None, OSError("missing")),
    ("{", None),
    ("[]", None),
    ('{"lanes": []}', None),
    ('{}', None),
    ('{"lanes": {"training": "tests/x.py"}}', None),
    ('{"lanes": {"training": ["tests/x.py", 1]}}', None),
])
def test_bad_map_returns_none_and_reports_one_line(text, error, capsys):
    team = make_team({"training": ["."]}, "tests/lanes.json", text, error)
    assert cl.mapped_test_owner(team, "tests/x.py") is None
    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == 1
    assert "tests/lanes.json" in lines[0]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
