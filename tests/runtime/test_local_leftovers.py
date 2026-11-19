from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def module(load_session_module):
    return load_session_module("local_leftovers", SimpleNamespace(land_v55=lambda t: False, Path=Path))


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
