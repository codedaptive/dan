# codechi:test zut
from types import SimpleNamespace

from dan.runtime.api_resume.local_leftovers import local_leftovers


def test_local_leftovers_v55_flag_hides_zone_branches():
    team = SimpleNamespace(m={"land": {"enabled": True}})
    assert local_leftovers(team, {"zone/cli": "a", "feature": "b"}, lambda b: False) == ["feature"]


def test_local_leftovers_non_landing_includes_zone_branches():
    team = SimpleNamespace(m={})
    assert local_leftovers(team, {"zone/cli": "a"}, lambda b: False) == ["zone/cli"]


def test_local_leftovers_excludes_ok_branches():
    team = SimpleNamespace(m={})
    assert local_leftovers(team, {"kept": "a", "other": "b"}, lambda b: b == "kept") == ["other"]


def test_local_leftovers_sorts_branches():
    team = SimpleNamespace(m={})
    assert local_leftovers(team, {"zeta": "a", "alpha": "b", "middle": "c"}, lambda b: False) == [
        "alpha", "middle", "zeta",
    ]
