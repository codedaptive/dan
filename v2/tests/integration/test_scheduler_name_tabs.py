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
    pytest.param("error", "a", [("available",), ("name_space", "fake", "fake"),
                                 ("name_tab", "fake", "fake.Staff", "Staff")], id="app-error"),
    pytest.param("retry", "a", [("available",), ("name_space", "fake", "fake"),
                                 ("name_tab", "fake", "fake.Staff", "Staff"), ("name_space", "fake", "fake"),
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
        app.error = None
        rt.name_tabs(["Orc"])
    assert app.calls == expected
    if case in ("unavailable", "error"):
        baseline_team = FakeTeam(tmp_path / "baseline", ["a"])
        baseline_team.session("a").kind = "staff"
        baseline_logs = []
        baseline = make_runtime(baseline_team, log=baseline_logs.append, herdr_app=fake_herdr_app(baseline_team))
        assert baseline.start(baseline_team.session("a"), baseline_team.load_state()) is True
        assert len(logs) == len(baseline_logs) + 1
        [extra] = (Counter(logs) - Counter(baseline_logs)).elements()
        assert "fake" in extra
        if case == "error":
            assert "boom" in extra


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
    pytest.param("deadline", id="unknown-until-deadline"),
    pytest.param("boom", id="other-error-not-retried"),
    pytest.param("boom-tabs", id="other-error-tries-every-tab"),
    pytest.param("space-adopted", id="space-unknown-then-adopted"),
    pytest.param("space-deadline", id="space-unknown-until-deadline"),
])
def test_runtime_tick_reconciles_naming_failures(tmp_path, case):
    team = FakeTeam(tmp_path / "team", ["a"])
    team.session("a").kind = "staff"
    app = fake_herdr_app(team)
    logs = []
    rt = make_runtime(team, log=logs.append, herdr_app=app)
    if case in ("deadline", "boom-tabs"):
        rt.name_tabs(["Team"])
    elif case == "boom":
        rt.name_tabs(["Orc"])
    if case in ("boom", "boom-tabs"):
        app.error = "boom"
    elif case in ("space-adopted", "space-deadline"):
        app.error = 'no space "fake"'
    else:
        app.error = 'no tab "fake.Staff"'
    if case == "boom-tabs":
        rt.name_tabs(["Orc", "Staff"])
        assert ("name_tab", "fake", "fake.Orc", "Orc") in app.calls
        assert ("name_tab", "fake", "fake.Staff", "Staff") in app.calls
        assert len([line for line in logs if "boom" in line]) == 1
        return
    assert rt.start(team.session("a"), team.load_state()) is True

    if case == "adopted":
        assert not any("herdr app naming failed" in line for line in logs)
        app.error = None
        rt.tick()
        assert app.spaces["fake"] == "fake"
        assert app.tabs["fake.Staff"] == "Staff"
        assert app.tabs["fake.Team"] == "Team"
    elif case == "deadline":
        from dan.scheduler.constants import HERDR_NAME_DEADLINE_S

        assert not any("fake.Staff" in line for line in logs)
        calls_before_tick = app.calls.count(("name_tab", "fake", "fake.Staff", "Staff"))
        rt.tick()
        assert app.calls.count(("name_tab", "fake", "fake.Staff", "Staff")) == calls_before_tick + 1
        assert not any("fake.Staff" in line for line in logs)
        rt.clock.sleep(HERDR_NAME_DEADLINE_S + 1)
        rt.tick()
        assert [line for line in logs if "fake.Staff" in line] == [
            "fake: herdr app never adopted fake.Staff; not named"]
        calls_at_deadline = app.calls.count(("name_tab", "fake", "fake.Staff", "Staff"))
        rt.tick()
        assert app.calls.count(("name_tab", "fake", "fake.Staff", "Staff")) == calls_at_deadline
        assert len([line for line in logs if "fake.Staff" in line]) == 1
    elif case == "boom":
        assert len([line for line in logs if "boom" in line]) == 1
        app.error = None
        rt.tick()
        assert app.calls.count(("name_tab", "fake", "fake.Staff", "Staff")) == 1
        assert ("name_tab", "fake", "fake.Team", "Team") in app.calls
        assert len([line for line in logs if "boom" in line]) == 1
    elif case == "space-adopted":
        assert not any("herdr app" in line for line in logs)
        assert not any(call[0] == "name_tab" for call in app.calls)
        app.error = None
        rt.tick()
        assert app.spaces["fake"] == "fake"
        assert app.tabs["fake.Staff"] == "Staff"
    else:
        from dan.scheduler.constants import HERDR_NAME_DEADLINE_S

        assert not any("herdr app" in line for line in logs)
        calls_before_tick = app.calls.count(("name_space", "fake", "fake"))
        rt.tick()
        assert app.calls.count(("name_space", "fake", "fake")) == calls_before_tick + 1
        assert not any(call[0] == "name_tab" for call in app.calls)
        assert not any("herdr app" in line for line in logs)
        rt.clock.sleep(HERDR_NAME_DEADLINE_S + 1)
        rt.tick()
        assert [line for line in logs if "never adopted space fake" in line] == [
            "fake: herdr app never adopted space fake; not named"]
        assert not any("fake.Staff" in line for line in logs)
        calls_at_deadline = app.calls.count(("name_space", "fake", "fake"))
        rt.tick()
        assert app.calls.count(("name_space", "fake", "fake")) == calls_at_deadline
        assert len([line for line in logs if "never adopted space fake" in line]) == 1
