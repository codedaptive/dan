from types import SimpleNamespace

import pytest


@pytest.fixture
def team_config(tmp_path):
    return SimpleNamespace(repo=tmp_path, base="main", integration="integration", lab=False)


@pytest.fixture
def host(runtime_codeteam, monkeypatch):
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
        monkeypatch.setattr(runtime_codeteam, name, fake(name, result))
    return state


def test_disabled_returns_none_without_other_host_calls(runtime_codeteam, team_config, host):
    host.enabled = False
    assert runtime_codeteam.v55_provision(team_config) is None
    assert host.calls == [("land_v55", (team_config,))]


def test_jj_checkout_checks_base(runtime_codeteam, team_config, host):
    (team_config.repo / ".jj").mkdir()
    plan = runtime_codeteam.v55_provision(team_config)
    assert plan.base_checked is True
    assert host.calls == [("land_v55", (team_config,)), ("jj_base_problem", (team_config,))]


def test_jj_base_problem_exits_with_exact_message(runtime_codeteam, team_config, host):
    (team_config.repo / ".jj").mkdir()
    host.problem = "the checkout is not at the base"
    with pytest.raises(SystemExit) as exc:
        runtime_codeteam.v55_provision(team_config)
    assert exc.value.code == "the checkout is not at the base"
    assert host.calls == [("land_v55", (team_config,)), ("jj_base_problem", (team_config,))]


def test_non_jj_checkout_skips_base_check(runtime_codeteam, team_config, host):
    plan = runtime_codeteam.v55_provision(team_config)
    assert plan.base_checked is False
    assert host.calls == [("land_v55", (team_config,))]


def test_non_lab_branch_line_creates_and_backs_up_integration(runtime_codeteam, team_config, host, monkeypatch):
    plan = runtime_codeteam.v55_provision(team_config)
    host.calls.clear()

    def unexpected(*args, **kwargs):
        pytest.fail("branch_line must not create or pin a worktree")

    monkeypatch.setattr(runtime_codeteam, "ensure_worktree", unexpected)
    monkeypatch.setattr(runtime_codeteam, "pin_codegraph", unexpected)
    team = object()
    plan.branch_line(team)
    assert host.calls == [
        ("ensure_branch", (team_config, team, "integration", "main")),
        ("backup", (team_config, "integration")),
    ]


def test_lab_branch_line_makes_no_host_calls(runtime_codeteam, team_config, host):
    team_config.lab = True
    plan = runtime_codeteam.v55_provision(team_config)
    host.calls.clear()
    plan.branch_line(object())
    assert host.calls == []


def test_lane_worktree_inverts_zone_folder_lane(runtime_codeteam, team_config, host):
    plan = runtime_codeteam.v55_provision(team_config)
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


def test_plan_is_truthy(runtime_codeteam, team_config, host):
    plan = runtime_codeteam.v55_provision(team_config)
    assert bool(plan) is True
