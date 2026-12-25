# codechi:test zut
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def scenario(shared_files):
    state = SimpleNamespace(landing=False, existing=set())
    t = SimpleNamespace(
        lab=False, prefix="lane/", repo_name="demo", target="main", lane_dir=lambda n: Path("/lanes") / n, pins={"fixed": {}, "new": {}},
        tier_wt=lambda x: Path("/tiers") / x,
        tier_branch=lambda x: x,
        pin_path=lambda x: Path("/pins") / x,
        pin_branch=lambda: "pin/current",
    )
    session = SimpleNamespace()
    from dan.runtime.init.plan import init_worktrees
    session.ports = SimpleNamespace(files=shared_files)

    def plan(team, recorded, chosen, init_plan):
        for path in state.existing:
            shared_files.ensure_folder(path)
        team.m = {"land": {"enabled": state.landing}}
        team.tiers = lambda: ["design", "integration", "exchange"]
        return init_worktrees(session, team, recorded, chosen, plan=init_plan)

    team = {"lanes": {"alpha": {}}, "pins": {"fixed": {"path": "/saved/fixed"}}}
    return state, t, team, plan


def test_factory_order_includes_tiers_lanes_and_pins(scenario):
    _, t, team, plan = scenario
    assert plan(t, team, {}, None) == [
        (Path("/tiers/integration"), "integration"), (Path("/tiers/exchange"), "exchange"),
        (Path("/lanes/alpha/demo-main-alpha"), "lane/alpha"), (Path("/saved/fixed"), "pin/current"),
        (Path("/pins/new"), "pin/current"),
    ]


def test_landing_has_no_tier_checkouts(scenario):
    state, t, team, plan = scenario
    state.landing = True
    assert plan(t, team, {}, None) == [
        (Path("/lanes/alpha/demo-main-alpha"), "lane/alpha"), (Path("/saved/fixed"), "pin/current"),
        (Path("/pins/new"), "pin/current"),
    ]


def test_existing_paths_are_skipped(scenario):
    state, t, team, plan = scenario
    state.existing = {Path("/tiers/integration"), Path("/lanes/alpha/demo-main-alpha"), Path("/saved/fixed")}
    assert plan(t, team, {}, None) == [
        (Path("/tiers/exchange"), "exchange"), (Path("/pins/new"), "pin/current"),
    ]


def test_v55_excludes_nonstanding_lane(scenario):
    _, t, team, plan = scenario
    init_plan = SimpleNamespace(standing_worktree=lambda r: r.get("standing", False))
    assert plan(t, team, {"beta": {"standing": True}}, init_plan) == [
        (Path("/lanes/beta/demo-main-beta"), "lane/beta"), (Path("/saved/fixed"), "pin/current"),
        (Path("/pins/new"), "pin/current"),
    ]


def test_chosen_lanes_merge_and_override_recorded(scenario):
    _, t, team, plan = scenario
    init_plan = SimpleNamespace(standing_worktree=lambda r: r.get("standing", False))
    assert plan(t, team, {"alpha": {"standing": True}, "beta": {"standing": True}}, init_plan) == [
        (Path("/lanes/alpha/demo-main-alpha"), "lane/alpha"), (Path("/lanes/beta/demo-main-beta"), "lane/beta"),
        (Path("/saved/fixed"), "pin/current"), (Path("/pins/new"), "pin/current"),
    ]
