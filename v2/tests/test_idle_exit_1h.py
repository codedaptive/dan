# codechi:test rit
"""Idle exit deadlines, affected lane folders and the detached make invocation."""
import importlib
import tomllib
from dataclasses import replace

import pytest
from dan.fakes.terminals import FakeTerminals
from dan.team.constants import CT_HOME
from dan.team.team import Team
from dan.testing import scheduler as loop
from dan.testing.team import team_inputs
from dan.testing.scheduler_put_seat import put_seat

from loop_support import ExitDialogPane, FakeHerdr, FakeStore, FakeTeam, make_runtime


@pytest.mark.parametrize("setting, expected", [("", 60.0), ("idle_exit_h = 3\n", 180.0)], ids=["default", "override"])
def test_team_idle_exit_min(tmp_path, monkeypatch, setting, expected):
    team = Team(*team_inputs(tmp_path, cfg=tomllib.loads(setting), env={"HOME": str(tmp_path)}))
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
    logs, cleans, inputs = [], [], []
    pane = None

    def on_input(target, text):
        inputs.append((target, text))
        if pane is not None:
            rt.terminals.set_screen(target, pane.press(text))

    rt = make_runtime(team, log=logs.append, herdr=herdr, store=FakeStore(),
                      terminals=FakeTerminals(on_input=on_input))
    address = put_seat(rt, session, "a")
    rt.terminals.report(address, "idle")
    actions = [("stop", "a", reason)]
    monkeypatch.setattr(tick, "plan", lambda *a, **k: actions)
    monkeypatch.setattr(tick, "clean_idle_lane", lambda ports, t, s, log: cleans.append((t, s, log)), raising=False)
    rt.tick()
    assert inputs == [(address, "/exit\r")]
    assert cleans == []
    actions.clear()
    if cancel:
        pane = ExitDialogPane(1, "close")
        rt.terminals.write(address, pane.screen())
        rt.terminals.report(address, "blocked", "question")
        rt.tick()
        assert inputs == [(address, "/exit\r"), (address, "3")]
        assert herdr.keys == []
        assert cleans == []
    rt.terminals.exit(address, 0)
    rt.tick()
    assert cleans == [(team, session, rt.log)] * expected
    rt.tick()
    assert cleans == [(team, session, rt.log)] * expected


@pytest.mark.parametrize("manifest, relative", [
    pytest.param({"land": {"enabled": True}}, "zwt/alpha", id="enabled-zone-folder"),
    pytest.param({"land": {"enabled": True, "v55": False}}, "zwt/alpha", id="enabled-v55-false"),
    pytest.param({}, "workcrews/alpha/fixture-exchange-alpha", id="standing-tree"),
])
def test_clean_idle_lane_folder(tmp_path, manifest, relative):
    module = importlib.import_module("dan.scheduler.clean_idle_lane")
    team = Team(*team_inputs(tmp_path / "team", lanes=["alpha"], manifest=manifest,
                             env={"HOME": str(tmp_path / "team")}))
    folder = team.data.root / relative
    rt = make_runtime(team)
    rt.files.ensure_folder(folder)
    loop.repository(folder)
    jobs = []
    loop.capture_job(rt.ports.proc, "make", jobs)
    module.clean_idle_lane(rt.ports, team, team.session("alpha"), lambda *_: None)
    assert len(jobs) == 1
    assert jobs[0].cwd == str(folder)
    assert jobs[0].argv == ("make", "--no-print-directory", "-C", str(folder), "-f", str(CT_HOME / "zone" / "zone.mk"),
                            "zone-clean")
    assert "MAKEFILES" not in jobs[0].env
    assert "CODETEAM_HOME" not in jobs[0].env


@pytest.mark.parametrize("exists, caller_env", [
    pytest.param(True, None, id="detached-clean"),
    pytest.param(False, None, id="missing-folder"),
    pytest.param(True, {"MAKEFILES": "caller.mk", "CODETEAM_HOME": "stale-home", "HOME": "caller-home"},
                 id="caller-makefiles"),
])
def test_start_zone_clean(tmp_path, monkeypatch, exists, caller_env):
    from dan.scheduler.start_zone_clean import start_zone_clean

    folder, home = tmp_path / "tree with spaces", tmp_path / "home with spaces"
    rt = make_runtime(FakeTeam(tmp_path, []))
    calls = []
    loop.capture_job(rt.ports.proc, "make", calls)
    if exists:
        rt.files.ensure_folder(folder)
    ports = replace(rt.ports, child_env=lambda: caller_env) if caller_env is not None else rt.ports
    assert start_zone_clean(ports, folder, home) is exists
    assert len(calls) == int(exists)
    if exists:
        job, = calls
        assert job.argv == ("make", "--no-print-directory", "-C", str(folder), "-f", str(home / "zone" / "zone.mk"), "zone-clean")
        assert job.cwd == str(folder)
        assert "MAKEFILES" not in job.env
        assert "CODETEAM_HOME" not in job.env
        if caller_env is not None:
            assert job.env["HOME"] == "caller-home"
        assert job.new_session and not job.stdin
        assert rt.ports.proc.pid_alive(next(iter(rt.ports.proc.processes)))
        assert rt.clock.monotonic() == 0
