import importlib
import os
import subprocess
import threading
import time

import pytest

from codeteam2.scheduler import Runtime
from dan.team.constants import CT_HOME
from codeteam2.program import open_team as Team
from conftest import (ExitDialogPane, FakeHerdr, FakeStore, FakeTeam, _halt_team, integration_module, isolated_git,
                      owned)

pytestmark = integration_module


@pytest.mark.parametrize("setting, expected", [("", 60.0), ("idle_exit_h = 3\n", 180.0)], ids=["default", "override"])
def test_team_idle_exit_min(tmp_path, monkeypatch, setting, expected):
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(tmp_path / "queue"))
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'product = "scratch"\nrepo = "{tmp_path / "repo"}"\nbase = "main"\n'
                        f'worktree_root = "{tmp_path / "root"}"\n[v2]\n{setting}')
    assert Team(manifest).idle_exit_min == expected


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
    tick = importlib.import_module("codeteam2.scheduler.runtime_tick")
    team = FakeTeam(tmp_path, ["a"])
    session = team.sessions()[0]
    session.kind = kind
    herdr = FakeHerdr({"a": "idle"})
    herdr.screen = "❯ "
    herdr.births["a"] = 1000.0
    team.save_state({"a": {}})
    owned(herdr, team.state, "a")           # the process in its pane is the one its start recorded
    logs, cleans = [], []
    rt = Runtime(team, log=logs.append, herdr=herdr, store=FakeStore())
    actions = [("stop", "a", reason)]
    monkeypatch.setattr(tick, "plan", lambda *a, **k: actions)
    monkeypatch.setattr(tick, "clean_idle_lane", lambda t, s, log: cleans.append((t, s, log)), raising=False)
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
    module = importlib.import_module("codeteam2.scheduler.clean_idle_lane")
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(tmp_path / "queue"))
    team, _ = _halt_team(tmp_path / "team", v55)
    folder = team.t.root / relative
    folder.mkdir(parents=True)
    starts = []
    monkeypatch.setattr(module, "start_zone_clean", lambda path, home: starts.append((path, home)) or True)
    monkeypatch.setattr(module.v1, "_someone_inside", lambda _path: False)   # the real one runs lsof over every process
    with isolated_git(tmp_path / "scratch"):
        subprocess.run(["git", "init", "-q", str(folder)], check=True, capture_output=True)
        module.clean_idle_lane(team, team.session("alpha"), lambda *_: None)
    assert starts == [(folder, CT_HOME)]


@pytest.mark.parametrize("exists", [True, False], ids=["detached-clean", "missing-folder"])
def test_start_zone_clean(tmp_path, monkeypatch, exists):
    from codeteam2.scheduler.start_zone_clean import start_zone_clean

    folder, home = tmp_path / "tree with spaces", tmp_path / "home with spaces"
    record, release, finished = (tmp_path / name for name in ("record", "release", "finished"))
    if exists:
        folder.mkdir()
    make = tmp_path / "make"
    make.write_text('#!/bin/sh\nprintf "%s\\n" "$@" "$PWD" "$MAKEFILES" "$CODETEAM_HOME" > "$RECORD.tmp"\n'
                    'mv "$RECORD.tmp" "$RECORD"\nwhile [ ! -e "$RELEASE" ]; do sleep 0.05; done\n'
                    ': > "$FINISHED"\n')
    make.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path) + os.pathsep + os.environ.get("PATH", ""))
    for name, path in (("RECORD", record), ("RELEASE", release), ("FINISHED", finished)):
        monkeypatch.setenv(name, str(path))
    result = []
    thread = threading.Thread(target=lambda: result.append(start_zone_clean(folder, home)), daemon=True)
    try:
        thread.start()
        thread.join(timeout=10)
        assert not thread.is_alive(), "start_zone_clean waited for make to finish"
        assert result == [exists]
        if exists:
            deadline = time.monotonic() + 10
            while not record.exists() and time.monotonic() < deadline:
                time.sleep(0.02)
            assert record.read_text().splitlines() == ["--no-print-directory", "zone-clean", str(folder),
                                                        str(home / "zone" / "zone.mk"), str(home)]
            assert not finished.exists()
        else:
            assert not record.exists()
    finally:
        release.touch()
        thread.join(timeout=10)
        if record.exists():
            deadline = time.monotonic() + 10
            while not finished.exists() and time.monotonic() < deadline:
                time.sleep(0.02)
