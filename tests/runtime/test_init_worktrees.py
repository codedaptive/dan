from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def scenario(load_session_module):
    state = SimpleNamespace(landing=False, existing=set())
    t = SimpleNamespace(
        lab=False, pins={"fixed": {}, "new": {}},
        tier_wt=lambda x: Path("/tiers") / x,
        tier_branch=lambda x: x,
        pin_path=lambda x: Path("/pins") / x,
        pin_branch=lambda: "pin/current",
    )
    host = SimpleNamespace(
        Path=Path,
        os=SimpleNamespace(path=SimpleNamespace(exists=lambda p: p in state.existing)),
        init_tiers=lambda t, v55: ["design"] if state.landing or v55 else ["design", "integration", "exchange"],
        lane_wt=lambda t, n, r: Path("/lanes") / n,
        lane_branch=lambda t, n, r: "lane/" + n,
    )
    team = {"lanes": {"alpha": {}}, "pins": {"fixed": {"path": "/saved/fixed"}}}
    module = load_session_module("init_worktrees", host)
    return state, t, team, module.init_worktrees


def test_factory_order_includes_tiers_lanes_and_pins(scenario):
    _, t, team, plan = scenario
    assert plan(t, team, {}, None) == [
        (Path("/tiers/integration"), "integration"), (Path("/tiers/exchange"), "exchange"),
        (Path("/lanes/alpha"), "lane/alpha"), (Path("/saved/fixed"), "pin/current"),
        (Path("/pins/new"), "pin/current"),
    ]


def test_landing_has_no_tier_checkouts(scenario):
    state, t, team, plan = scenario
    state.landing = True
    assert plan(t, team, {}, None) == [
        (Path("/lanes/alpha"), "lane/alpha"), (Path("/saved/fixed"), "pin/current"),
        (Path("/pins/new"), "pin/current"),
    ]


def test_existing_paths_are_skipped(scenario):
    state, t, team, plan = scenario
    state.existing = {Path("/tiers/integration"), Path("/lanes/alpha"), Path("/saved/fixed")}
    assert plan(t, team, {}, None) == [
        (Path("/tiers/exchange"), "exchange"), (Path("/pins/new"), "pin/current"),
    ]


def test_v55_excludes_nonstanding_lane(scenario):
    _, t, team, plan = scenario
    v55 = SimpleNamespace(standing_worktree=lambda r: r.get("standing", False))
    assert plan(t, team, {"beta": {"standing": True}}, v55) == [
        (Path("/lanes/beta"), "lane/beta"), (Path("/saved/fixed"), "pin/current"),
        (Path("/pins/new"), "pin/current"),
    ]


def test_chosen_lanes_merge_and_override_recorded(scenario):
    _, t, team, plan = scenario
    v55 = SimpleNamespace(standing_worktree=lambda r: r.get("standing", False))
    assert plan(t, team, {"alpha": {"standing": True}, "beta": {"standing": True}}, v55) == [
        (Path("/lanes/alpha"), "lane/alpha"), (Path("/lanes/beta"), "lane/beta"),
        (Path("/saved/fixed"), "pin/current"), (Path("/pins/new"), "pin/current"),
    ]
