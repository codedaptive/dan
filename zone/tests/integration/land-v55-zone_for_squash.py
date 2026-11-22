"""Contracts for looking up the zone that owns an out squash, over real zone folders in a scratch team."""
from types import SimpleNamespace
from unittest.mock import Mock, call

import importlib
import pytest

setup = importlib.import_module("land-v55-setup")


cl = setup.load_entry("cl_zone_for_squash_integration")


@pytest.fixture
def unit(tmp_path, monkeypatch):
    team = SimpleNamespace(root=tmp_path / "team")
    for name in ("first", "second", "third"):
        (team.root / "zwt" / name).mkdir(parents=True)
    cfg = object()
    monkeypatch.setattr(cl, "v55_zones", Mock(return_value=["missing", "first", "second", "third"]))
    monkeypatch.setattr(cl, "zone_squash", Mock(side_effect=lambda team, zone, cfg: {
        "first": "otherchange", "second": "targetchange", "third": "targetchange",
    }[zone]))
    return SimpleNamespace(team=team, cfg=cfg)


def test_picks_first_matching_existing_zone(unit):
    assert cl.zone_for_squash(unit.team, "targetchange", unit.cfg, "fix-folder ref") == "second"
    assert cl.zone_squash.call_args_list == [call(unit.team, "first", unit.cfg), call(unit.team, "second", unit.cfg)]


def test_no_matching_zone_dies_with_context(unit, capsys):
    with pytest.raises(SystemExit) as caught:
        cl.zone_for_squash(unit.team, "unknownchange", unit.cfg, "fix-folder ref")
    assert caught.value.code == 5
    assert capsys.readouterr().err == "fix-folder ref: no zone's squash record holds unknownchange\n"


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
