# codechi:test zit
"""The default validation tier, lane test keys and work order holds."""
from pathlib import Path
from types import SimpleNamespace

import pytest
from dan.landing.queue import units
from dan.landing.review import orders
from dan.landing.validation.tier import alpha_cfg
from dan.testing.landing_review import review_case


def test_default_validation_runs_in_separate_local_clone(shared_files):
    team, ports = review_case(shared_files)
    team.m["land"] = {"enabled": True}
    ports.python, ports.entry = "python", "/bin/codeteam-land"
    tier = alpha_cfg(ports, team)
    assert tier["local"] and tier["steps"] and tier["suite"].endswith(" validate-suite")
    assert Path(tier["path"]) == team.dir / "validate"


def test_lane_test_key_names_its_group():
    assert units.lane_test_key("A", "unit") == "lane A"
    assert units.lane_test_key("A", "integration") == "lane A test-group=integration"


def test_hold_list_release_clears_the_record(shared_files, capsys):
    team, ports = review_case(shared_files)
    team.save_wo({"wo": "w", "zone": "A"})
    args = SimpleNamespace(wo="w", because=" waiting ", release=False)
    orders.cmd_wo_hold(team, args, ports=ports)
    assert team.wo("w")["held"]["because"] == "waiting"
    orders.cmd_wo_hold(team, SimpleNamespace(wo=None), ports=ports)
    assert "w  A  held" in capsys.readouterr().out
    args.release = True
    orders.cmd_wo_hold(team, args, ports=ports)
    assert "held" not in team.wo("w")
    with pytest.raises(SystemExit) as exc:
        orders.cmd_wo_hold(team, args, ports=ports)
    assert exc.value.code == 2


@pytest.mark.parametrize("because", [None, "", "  "])
def test_hold_requires_reason(shared_files, because):
    team, ports = review_case(shared_files)
    team.save_wo({"wo": "w"})
    with pytest.raises(SystemExit) as exc:
        orders.cmd_wo_hold(team, SimpleNamespace(wo="w", because=because, release=False), ports=ports)
    assert exc.value.code == 2 and "held" not in team.wo("w")
