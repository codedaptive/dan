# codechi:test zut
from types import SimpleNamespace

import pytest


@pytest.fixture
def team_config(tmp_path):
    return SimpleNamespace(repo=tmp_path, base="main", integration="integration", lab=False, m={"land": {"v55": True}})


@pytest.fixture
def effects(runtime_session, monkeypatch):
    state = SimpleNamespace(calls=[], zone_folder=False)

    def fake(name, result=None):
        def call(*args):
            state.calls.append((name, args))
            return getattr(state, result) if result else None
        return call

    for name, result in (
        ("ensure_branch", None),
        ("backup", None),
        ("_zone_folder_lane", "zone_folder"),
        ("ensure_worktree", None),
    ):
        monkeypatch.setattr(runtime_session, name, fake(name, result))
    return state


def test_disabled_returns_none_without_other_effects_calls(runtime_session, team_config, effects):
    team_config.m = {}
    assert runtime_session.v55_provision(team_config) is None
    assert effects.calls == []


def test_enabled_returns_plan_reading_only_land_v55(runtime_session, team_config, effects):
    assert runtime_session.v55_provision(team_config) is not None
    assert effects.calls == []


def test_non_lab_branch_line_creates_and_backs_up_integration(runtime_session, team_config, effects, monkeypatch):
    plan = runtime_session.v55_provision(team_config)
    effects.calls.clear()

    def unexpected(*args, **kwargs):
        pytest.fail("branch_line must not create a worktree")

    monkeypatch.setattr(runtime_session, "ensure_worktree", unexpected)
    team = object()
    plan.branch_line(team)
    assert effects.calls == [
        ("ensure_branch", (team_config, team, "integration", "main")),
        ("backup", (team_config, "integration")),
    ]


def test_lab_branch_line_makes_no_effects_calls(runtime_session, team_config, effects):
    team_config.lab = True
    plan = runtime_session.v55_provision(team_config)
    effects.calls.clear()
    plan.branch_line(object())
    assert effects.calls == []


def test_lane_worktree_inverts_zone_folder_lane(runtime_session, team_config, effects):
    plan = runtime_session.v55_provision(team_config)
    effects.calls.clear()
    rec = object()
    effects.zone_folder = True
    assert plan.standing_worktree(rec) is False
    effects.zone_folder = False
    assert plan.standing_worktree(rec) is True
    assert effects.calls == [
        ("_zone_folder_lane", (team_config, rec)),
        ("_zone_folder_lane", (team_config, rec)),
    ]


def test_plan_is_truthy(runtime_session, team_config, effects):
    plan = runtime_session.v55_provision(team_config)
    assert bool(plan) is True
