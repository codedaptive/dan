# codechi:test zit
from collections import Counter
from types import SimpleNamespace

import pytest

from dan.cli.cmd_up import cmd_up
from dan.fakes.herdr_app import FakeHerdrApp
from dan.fakes.terminals import FakeTerminals
from dan.testing.commands import commands
from loop_support import FakeTeam, make_runtime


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
    pytest.param("retry", "a", [("available",), ("name_space", "fake", "fake"), ("name_space", "fake", "fake"),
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
    app = FakeHerdrApp(available=case != "unavailable", error="boom" if case in ("error", "retry") else None)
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
        baseline = make_runtime(baseline_team, log=baseline_logs.append, herdr_app=FakeHerdrApp())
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
    before = make_runtime(team, terminals=terminals, herdr_app=FakeHerdrApp())
    assert before.start(exit_dialog_setup.session, team.load_state()) is True
    app = FakeHerdrApp()
    rt = make_runtime(team, terminals=terminals, herdr_app=app)

    cmd_up(commands(), team, rt,
           SimpleNamespace(if_was_up=False, loop_only=False, targets=[], resume=False, no_loop=False))

    assert app.calls.count(("available",)) == 1
    assert app.calls.count(("name_space", "demo", "demo")) == 1
    tabs = [call for call in app.calls if call[0] == "name_tab"]
    assert len(tabs) == 2
    assert set(tabs) == {expected_tab, ("name_tab", "demo", "demo.Team", "Team")}
