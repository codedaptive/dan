import importlib.machinery
import importlib.util
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def codeteam():
    environment = os.environ.copy()
    dont_write_bytecode = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        if "herdr" in os.environ.get("SSH_AUTH_SOCK", ""):
            os.environ.pop("SSH_AUTH_SOCK")
        for name in ("CT_COMPACT_HOURS", "CT_EXIT_HOURS", "CT_SWAP_IDLE_MIN", "CT_API_RESUME_PER_RUN"):
            os.environ.pop(name, None)
        loader = importlib.machinery.SourceFileLoader("codeteam", str(ROOT / "bin" / "codeteam"))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        return module
    finally:
        sys.dont_write_bytecode = dont_write_bytecode
        os.environ.clear()
        os.environ.update(environment)


@pytest.fixture
def team_config(tmp_path):
    return SimpleNamespace(repo=tmp_path, base="main", integration="integration", lab=False)


@pytest.fixture
def host(codeteam, monkeypatch):
    state = SimpleNamespace(calls=[], enabled=True, problem="", zone_folder=False)

    def fake(name, result=None):
        def call(*args):
            state.calls.append((name, args))
            return getattr(state, result) if result else None
        return call

    for name, result in (
        ("land_v55", "enabled"),
        ("jj_base_problem", "problem"),
        ("ensure_branch", None),
        ("backup", None),
        ("_zone_folder_lane", "zone_folder"),
        ("ensure_worktree", None),
        ("pin_codegraph", None),
    ):
        monkeypatch.setattr(codeteam, name, fake(name, result))
    return state


def test_disabled_returns_none_without_other_host_calls(codeteam, team_config, host):
    host.enabled = False
    assert codeteam.v55_provision(team_config) is None
    assert host.calls == [("land_v55", (team_config,))]


def test_jj_checkout_checks_base(codeteam, team_config, host):
    (team_config.repo / ".jj").mkdir()
    plan = codeteam.v55_provision(team_config)
    assert plan.base_checked is True
    assert host.calls == [("land_v55", (team_config,)), ("jj_base_problem", (team_config,))]


def test_jj_base_problem_exits_with_exact_message(codeteam, team_config, host):
    (team_config.repo / ".jj").mkdir()
    host.problem = "the checkout is not at the base"
    with pytest.raises(SystemExit) as exc:
        codeteam.v55_provision(team_config)
    assert exc.value.code == "the checkout is not at the base"
    assert host.calls == [("land_v55", (team_config,)), ("jj_base_problem", (team_config,))]


def test_non_jj_checkout_skips_base_check(codeteam, team_config, host):
    plan = codeteam.v55_provision(team_config)
    assert plan.base_checked is False
    assert host.calls == [("land_v55", (team_config,))]


def test_plan_has_only_design_tier(codeteam, team_config, host):
    plan = codeteam.v55_provision(team_config)
    assert plan.tiers == ["design"]


def test_non_lab_branch_line_creates_and_backs_up_integration(codeteam, team_config, host, monkeypatch):
    plan = codeteam.v55_provision(team_config)
    host.calls.clear()

    def unexpected(*args, **kwargs):
        pytest.fail("branch_line must not create or pin a worktree")

    monkeypatch.setattr(codeteam, "ensure_worktree", unexpected)
    monkeypatch.setattr(codeteam, "pin_codegraph", unexpected)
    team = object()
    plan.branch_line(team)
    assert host.calls == [
        ("ensure_branch", (team_config, team, "integration", "main")),
        ("backup", (team_config, "integration")),
    ]


def test_lab_branch_line_makes_no_host_calls(codeteam, team_config, host):
    team_config.lab = True
    plan = codeteam.v55_provision(team_config)
    host.calls.clear()
    plan.branch_line(object())
    assert host.calls == []


def test_lane_worktree_inverts_zone_folder_lane(codeteam, team_config, host):
    plan = codeteam.v55_provision(team_config)
    host.calls.clear()
    rec = object()
    host.zone_folder = True
    assert plan.standing_worktree(rec) is False
    host.zone_folder = False
    assert plan.standing_worktree(rec) is True
    assert host.calls == [
        ("_zone_folder_lane", (team_config, rec)),
        ("_zone_folder_lane", (team_config, rec)),
    ]


def test_plan_is_truthy(codeteam, team_config, host):
    plan = codeteam.v55_provision(team_config)
    assert bool(plan) is True


def test_lane_start_uses_explicit_ref(codeteam, team_config, host):
    plan = codeteam.v55_provision(team_config)
    assert plan.lane_start({"ref": "feature"}) == "feature"


def test_lane_start_defaults_to_integration(codeteam, team_config, host):
    plan = codeteam.v55_provision(team_config)
    assert plan.lane_start({}) == "integration"


def test_lane_start_empty_ref_defaults_to_integration(codeteam, team_config, host):
    plan = codeteam.v55_provision(team_config)
    assert plan.lane_start({"ref": ""}) == "integration"


def test_lane_start_lab_defaults_to_base(codeteam, team_config, host):
    team_config.lab = True
    plan = codeteam.v55_provision(team_config)
    assert plan.lane_start({}) == "main"


def test_lane_start_makes_no_host_calls(codeteam, team_config, host):
    plan = codeteam.v55_provision(team_config)
    host.calls.clear()
    plan.lane_start({})
    assert host.calls == []
