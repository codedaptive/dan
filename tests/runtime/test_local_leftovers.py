# codechi:test zut
from types import SimpleNamespace

import pytest
from dan.runtime.backups import Backups


@pytest.fixture
def module():
    command = Backups(SimpleNamespace())
    return command


def test_local_leftovers_v55_flag_hides_zone_branches(module):
    team = SimpleNamespace(m={"land": {"enabled": True}})
    assert module.local_leftovers(team, {"zone/cli": "a", "feature": "b"}, lambda b: False) == ["feature"]


def test_local_leftovers_non_landing_includes_zone_branches(module):
    team = SimpleNamespace(m={})
    assert module.local_leftovers(team, {"zone/cli": "a"}, lambda b: False) == ["zone/cli"]


def test_local_leftovers_excludes_ok_branches(module):
    team = SimpleNamespace(m={})
    assert module.local_leftovers(team, {"kept": "a", "other": "b"}, lambda b: b == "kept") == ["other"]


def test_local_leftovers_sorts_branches(module):
    team = SimpleNamespace(m={})
    assert module.local_leftovers(team, {"zeta": "a", "alpha": "b", "middle": "c"}, lambda b: False) == [
        "alpha", "middle", "zeta",
    ]
