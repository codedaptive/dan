# codechi:test zit
from collections import Counter
from types import SimpleNamespace

import pytest

from dan.cli.cmd_up import cmd_up
from dan.fakes.terminals import FakeTerminals
from dan.testing.commands import commands
from loop_support import FakeTeam, fake_herdr_app, make_runtime


@pytest.mark.parametrize("case, first, expected", [
    pytest.param("first", "orc", [("available",), ("name_space", "fake", "fake"),
                                   ("name_tab", "fake", "fake.Orc", "Orc")], id="first-orc"),
    pytest.param("first", "lead", [("available",), ("name_space", "fake", "fake"),
                                    ("name_tab", "fake", "fake.Leads", "Leads")], id="first-leads"),
    pytest.param("first", "a", [("available",), ("name_space", "fake", "fake"),
                                 ("name_tab", "fake", "fake.Staff", "Staff")], id="first-staff"),
    pytest.param("first", "alpha", [("available",), ("name_space", "fake", "fake"),
                                     ("name_tab", "fake", "fake.alpha", "alpha")], id="first-lane"),
    pytest.param("same", "a", [("available",), ("name_space", "fake", "fake"),
                                ("name_tab", "fake", "fake.Staff", "Staff")], id="same-tab"),
    pytest.param("different", "a", [("available",), ("name_space", "fake", "fake"),
                                     ("name_tab", "fake", "fake.Staff", "Staff"),
                                     ("name_tab", "fake", "fake.Orc", "Orc")], id="different-tab"),
    pytest.param("restart", "a", [("available",), ("name_space", "fake", "fake"),
                                   ("name_tab", "fake", "fake.Staff", "Staff"),
                                   ("available",), ("name_space", "fake", "fake"),
                                   ("name_tab", "fake", "fake.Staff", "Staff")], id="new-runtime"),
    pytest.param("unavailable", "a", [("available",)], id="unavailable"),
    pytest.param("error", "a", [("available",), ("name_space", "fake", "fake")], id="app-error"),
    pytest.param("retry", "a", [("available",), ("name_space", "fake", "fake"),
                                 ("name_space", "fake", "fake"),
                                 ("name_tab", "fake", "fake.Staff", "Staff")], id="retry-after-error"),
    pytest.param("tab-retry", "a", [("available",), ("name_space", "fake", "fake"),
                                     ("name_tab", "fake", "fake.Staff", "Staff"),
                                     ("name_tab", "fake", "fake.Orc", "Orc"),
                                     ("name_tab", "fake", "fake.Orc", "Orc")], id="refused-tab-retried"),
])
def test_runtime_start_names_tabs(tmp_path, case, first, expected):
    team = FakeTeam(tmp_path / "team", ["orc", "lead", "a", "b", "alpha"])
    team.t.m["assistants"] = [{"name": "lead", "role": "designer"}]
    for seat in team.sessions():
        seat.kind = "lane" if seat.key == "alpha" else "staff"
    app = fake_herdr_app(team, available=case != "unavailable", error="boom" if case in ("error", "retry") else None)
    logs = []
    terminals = FakeTerminals()
    rt = make_runtime(team, log=logs.append, terminals=terminals, herdr_app=app)
    state = team.load_state()
    assert rt.start(team.session(first), state) is True
    assert state[first]["address"]
    if case in ("same", "different", "restart"):
        assert app.calls == [("available",), ("name_space", "fake", "fake"),
                             ("name_tab", "fake", "fake.Staff", "Staff")]
        if case == "restart":
            rt = make_runtime(team, log=logs.append, terminals=terminals, herdr_app=app)
        assert rt.start(team.session("orc" if case == "different" else "b"), state) is True
    if case == "retry":
        app.error = None
        assert rt.start(team.session("b"), state) is True
    if case == "tab-retry":
        app.error = "boom"
        assert rt.start(team.session("orc"), state) is True
        assert not any("boom" in line for line in logs)
        app.error = None
        rt.name_tabs(["Orc"])
    assert app.calls == expected
    if case in ("unavailable", "error"):
        baseline_team = FakeTeam(tmp_path / "baseline", ["a"])
        baseline_team.session("a").kind = "staff"
        baseline_logs = []
        baseline = make_runtime(baseline_team, log=baseline_logs.append, herdr_app=fake_herdr_app(baseline_team))
        assert baseline.start(baseline_team.session("a"), baseline_team.load_state()) is True
        if case == "error":
            assert Counter(logs) == Counter(baseline_logs)
        else:
            assert len(logs) == len(baseline_logs) + 1
            [extra] = (Counter(logs) - Counter(baseline_logs)).elements()
            assert "fake" in extra


@pytest.mark.parametrize("kind, expected_tab", [
    pytest.param("staff", ("name_tab", "demo", "demo.Staff", "Staff"), id="running-staff"),
    pytest.param("lane", ("name_tab", "demo", "demo.extract", "extract"), id="running-lane"),
])
def test_cmd_up_names_tabs_in_use(exit_dialog_setup, kind, expected_tab):
    team = exit_dialog_setup.team
    team.product = "demo"
    exit_dialog_setup.session.kind = kind
    terminals = FakeTerminals()
    before = make_runtime(team, terminals=terminals, herdr_app=fake_herdr_app(team))
    assert before.start(exit_dialog_setup.session, team.load_state()) is True
    app = fake_herdr_app(team)
    rt = make_runtime(team, terminals=terminals, herdr_app=app)

    cmd_up(commands(), team, rt,
           SimpleNamespace(if_was_up=False, loop_only=False, targets=[], resume=False, no_loop=False))

    assert app.calls.count(("available",)) == 1
    assert app.calls.count(("name_space", "demo", "demo")) == 1
    tabs = [call for call in app.calls if call[0] == "name_tab"]
    assert len(tabs) == 2
    assert set(tabs) == {expected_tab, ("name_tab", "demo", "demo.Team", "Team")}


@pytest.mark.parametrize("kind, expected_tab", [
    pytest.param("staff", ("name_tab", "demo", "demo.Staff", "Staff"), id="running-staff"),
    pytest.param("lane", ("name_tab", "demo", "demo.extract", "extract"), id="running-lane"),
])
def test_runtime_tick_names_tabs_in_use(exit_dialog_setup, kind, expected_tab):
    team = exit_dialog_setup.team
    team.product = "demo"
    exit_dialog_setup.session.kind = kind
    terminals = FakeTerminals()
    before = make_runtime(team, terminals=terminals, herdr_app=fake_herdr_app(team))
    assert before.start(exit_dialog_setup.session, team.load_state()) is True
    app = fake_herdr_app(team)
    rt = make_runtime(team, terminals=terminals, herdr_app=app)

    rt.tick()
    assert app.calls.count(("name_space", "demo", "demo")) == 1
    assert {call for call in app.calls if call[0] == "name_tab"} == {
        expected_tab, ("name_tab", "demo", "demo.Team", "Team")}
    rt.tick()
    assert app.calls.count(expected_tab) == 1
    assert app.calls.count(("name_tab", "demo", "demo.Team", "Team")) == 1


@pytest.mark.parametrize("case", [
    pytest.param("adopted", id="unknown-then-adopted"),
    pytest.param("no-window", id="no-window-then-cleared"),
    pytest.param("hung", id="hung-window-then-cleared"),
    pytest.param("space-error-deadline", id="space-error-until-deadline"),
    pytest.param("tab-error-deadline", id="tab-error-until-deadline"),
    pytest.param("boom-tabs", id="tab-errors-retried"),
    pytest.param("space-adopted", id="space-unknown-then-adopted"),
])
def test_runtime_tick_reconciles_naming_failures(tmp_path, case):
    team = FakeTeam(tmp_path / "team", ["a"])
    team.session("a").kind = "staff"
    app = fake_herdr_app(team)
    logs = []
    rt = make_runtime(team, log=logs.append, herdr_app=app)
    if case == "tab-error-deadline":
        rt.name_tabs(["Team"])
    elif case == "boom-tabs":
        rt.name_tabs(["Orc"])
    if case in ("boom-tabs", "space-error-deadline", "tab-error-deadline", "no-window"):
        app.error = "no window"
    elif case == "hung":
        app.error = "herdr-app timed out"
    elif case == "space-adopted":
        app.known_spaces.discard("fake")
    else:
        app.known_tabs.discard("fake.Staff")
    assert rt.start(team.session("a"), team.load_state()) is True

    if case == "adopted":
        app.know_tab("fake.Staff")
        rt.tick()
        assert app.spaces["fake"] == "fake"
        assert app.tabs["fake.Staff"] == "Staff"
        assert app.tabs["fake.Team"] == "Team"
    elif case in ("no-window", "hung"):
        error = app.error
        assert app.calls.count(("name_space", "fake", "fake")) == 1
        assert not any(call[0] == "name_tab" for call in app.calls)
        assert not any(error in line for line in logs)
        app.error = None
        rt.tick()
        assert app.calls.count(("name_space", "fake", "fake")) == 2
        assert app.spaces["fake"] == "fake"
        assert app.tabs["fake.Staff"] == "Staff"
        assert app.tabs["fake.Team"] == "Team"
    elif case == "boom-tabs":
        assert not any("no window" in line for line in logs)
        rt.tick()
        assert app.calls.count(("name_tab", "fake", "fake.Staff", "Staff")) == 2
        assert app.calls.count(("name_tab", "fake", "fake.Team", "Team")) == 1
        assert not any("no window" in line for line in logs)
        app.error = None
        rt.tick()
        assert app.calls.count(("name_tab", "fake", "fake.Staff", "Staff")) == 3
        assert app.tabs["fake.Staff"] == "Staff"
        assert app.tabs["fake.Team"] == "Team"
    elif case in ("space-error-deadline", "tab-error-deadline"):
        from dan.scheduler.constants import HERDR_NAME_DEADLINE_S

        call = (("name_space", "fake", "fake") if case == "space-error-deadline"
                else ("name_tab", "fake", "fake.Staff", "Staff"))
        target = "fake" if case == "space-error-deadline" else "fake.Staff"
        assert not any("no window" in line for line in logs)
        rt.tick()
        assert app.calls.count(call) == 2
        assert not any("no window" in line for line in logs)
        rt.clock.sleep(HERDR_NAME_DEADLINE_S - 1)
        rt.tick()
        assert app.calls.count(call) == 3
        assert not any("no window" in line for line in logs)
        rt.clock.sleep(2)
        before_deadline = len(logs)
        rt.tick()
        lines = [line for line in logs[before_deadline:] if "no window" in line]
        assert len(lines) == 1 and target in lines[0]
        assert app.calls.count(call) == 3
        rt.tick()
        assert app.calls.count(call) == 3
        assert len([line for line in logs[before_deadline:] if "no window" in line]) == 1
    elif case == "space-adopted":
        assert not any("herdr app" in line for line in logs)
        assert not any(call[0] == "name_tab" for call in app.calls)
        app.know_space("fake")
        rt.tick()
        assert app.spaces["fake"] == "fake"
        assert app.tabs["fake.Staff"] == "Staff"
