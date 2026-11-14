import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def module(monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "local_leftovers", ROOT / "bin" / "land_v55" / "session" / "local_leftovers.py"
    )
    module = importlib.util.module_from_spec(spec)
    module.host = SimpleNamespace(land_v55=lambda t: False, Path=Path)
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    spec.loader.exec_module(module)
    return module


def test_local_leftovers_v55_flag_hides_zone_branches(module, tmp_path):
    module.host.land_v55 = lambda t: True
    team = SimpleNamespace(repo=tmp_path)
    assert module.local_leftovers(team, {"zone/cli": "a", "feature": "b"}, lambda b: False) == ["feature"]


def test_local_leftovers_jj_directory_hides_zone_branches(module, tmp_path):
    (tmp_path / ".jj").mkdir()
    team = SimpleNamespace(repo=tmp_path)
    assert module.local_leftovers(team, {"zone/cli": "a", "feature": "b"}, lambda b: False) == ["feature"]


def test_local_leftovers_without_v55_includes_zone_branches(module, tmp_path):
    team = SimpleNamespace(repo=tmp_path)
    assert module.local_leftovers(team, {"zone/cli": "a"}, lambda b: False) == ["zone/cli"]


def test_local_leftovers_excludes_ok_branches(module, tmp_path):
    team = SimpleNamespace(repo=tmp_path)
    assert module.local_leftovers(team, {"kept": "a", "other": "b"}, lambda b: b == "kept") == ["other"]


def test_local_leftovers_sorts_branches(module, tmp_path):
    team = SimpleNamespace(repo=tmp_path)
    assert module.local_leftovers(team, {"zeta": "a", "alpha": "b", "middle": "c"}, lambda b: False) == [
        "alpha", "middle", "zeta",
    ]
