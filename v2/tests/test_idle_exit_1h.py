# codechi:test rit
"""Idle exit deadlines, affected lane folders and the detached make invocation."""
import importlib
import tomllib

import pytest
from dan.team.constants import CT_HOME
from dan.team.team import Team
from dan.testing import scheduler as loop
from dan.testing.team import team_inputs, SAVE_PUSH_OFF

from loop_support import ExitDialogPane, FakeHerdr, FakeStore, FakeTeam, make_runtime, owned


@pytest.mark.parametrize("setting, expected", [("", 60.0), ("idle_exit_h = 3\n", 180.0)], ids=["default", "override"])
def test_team_idle_exit_min(tmp_path, monkeypatch, setting, expected):
    team = Team(*team_inputs(tmp_path, cfg=tomllib.loads(setting)), SAVE_PUSH_OFF)
    assert team.idle_exit_min == expected


@pytest.mark.parametrize("reason, kind, cancel, expected", [
    pytest.param("idle", "lane", False, 1, id="idle-lane"),
    pytest.param("swap", "lane", False, 0, id="swap-lane"),
    pytest.param("asked", "lane", False, 0, id="asked-lane"),
    pytest.param("sleep", "lane", False, 0, id="sleep-lane"),
    pytest.param("agents", "lane", False, 0, id="agents-lane"),
    pytest.param("idle", "staff", False, 0, id="idle-staff"),
    pytest.param("idle", "lane", True, 0, id="idle-cancelled"),
])
def test_tick_cleans_only_idle_exited_lanes(tmp_path, monkeypatch, reason, kind, cancel, expected):
    tick = importlib.import_module("dan.scheduler.runtime_tick")
    team = FakeTeam(tmp_path, ["a"])
    session = team.sessions()[0]
    session.kind = kind
    herdr = FakeHerdr({"a": "idle"})
    herdr.screen = "❯ "
    herdr.births["a"] = 1000.0
    team.save_state({"a": {}})
    owned(herdr, team.state, "a")           # the process in its pane is the one its start recorded
    logs, cleans = [], []
    rt = make_runtime(team, log=logs.append, herdr=herdr, store=FakeStore())
    actions = [("stop", "a", reason)]
    monkeypatch.setattr(tick, "plan", lambda *a, **k: actions)
    monkeypatch.setattr(tick, "clean_idle_lane", lambda ports, t, s, log: cleans.append((t, s, log)), raising=False)
    rt.tick()
    assert herdr.prompts == [("a", "/exit")]
    assert cleans == []
    actions.clear()
    if cancel:
        herdr.pane = ExitDialogPane(1, "close")
        herdr.screen = herdr.pane.screen()
        rt.tick()
        assert herdr.keys == [("a", "3")]
        assert cleans == []
    herdr.status["a"] = "absent"
    rt.tick()
    assert cleans == [(team, session, rt.log)] * expected
    rt.tick()
    assert cleans == [(team, session, rt.log)] * expected


@pytest.mark.parametrize("v55, relative", [
    pytest.param(True, "zwt/alpha", id="v55-zone-folder"),
    pytest.param(False, "workcrews/alpha/fixture-exchange-alpha", id="standing-tree"),
])
def test_clean_idle_lane_folder(tmp_path, monkeypatch, v55, relative):
    module = importlib.import_module("dan.scheduler.clean_idle_lane")
    team = Team(*team_inputs(tmp_path / "team", lanes=["alpha"], manifest={"land": {"v55": v55}}), SAVE_PUSH_OFF)
    folder = team.data.root / relative
    rt = make_runtime(team)
    rt.files.ensure_folder(folder)
    loop.repository(folder)
    starts = []
    monkeypatch.setattr(module, "start_zone_clean", lambda ports, path, home: starts.append((path, home)) or True)
    module.clean_idle_lane(rt.ports, team, team.session("alpha"), lambda *_: None)
    assert starts == [(folder, CT_HOME)]


@pytest.mark.parametrize("exists", [True, False], ids=["detached-clean", "missing-folder"])
def test_start_zone_clean(tmp_path, monkeypatch, exists):
    from dan.scheduler.start_zone_clean import start_zone_clean

    folder, home = tmp_path / "tree with spaces", tmp_path / "home with spaces"
    rt = make_runtime(FakeTeam(tmp_path, []))
    calls = []
    loop.capture_job(rt.ports.proc, "make", calls)
    if exists:
        rt.files.ensure_folder(folder)
    assert start_zone_clean(rt.ports, folder, home) is exists
    assert len(calls) == int(exists)
    if exists:
        job, = calls
        assert job.argv == ("make", "--no-print-directory", "zone-clean")
        assert job.cwd == str(folder)
        assert job.env["MAKEFILES"] == str(home / "zone" / "zone.mk")
        assert job.env.get("CODETEAM_HOME") == str(home)
        assert job.env.get("ZONE_CLEAN_NO_WAIT") == "1"
        assert job.new_session and not job.stdin
        assert rt.ports.proc.pid_alive(next(iter(rt.ports.proc.processes)))
        assert rt.clock.monotonic() == 0
