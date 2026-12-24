# codechi:test zit
"""Unit tests for the zone integration test command."""
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import pytest
from dan.landing.folders import validation, zit
from dan.fakes.team import RequestTeam
from dan.model.errors import JjError
from dan.testing.landing_folders import folder_case
from dan.testing.landing_jobs import isolate


@pytest.mark.parametrize("failure", ["widen-busy", "widen-other"])
def test_zit_folder_refresh_waits_outside_lock(monkeypatch, capsys, failure):
    ports = folder_case(now=lambda: "now", zone_set=lambda team, zone: None)
    team = RequestTeam(ports)
    team.zones = {"z": []}
    team.log = Mock()
    folder = Path("zone-folder")
    events = []
    error = JjError("list failed" if failure == "widen-other" else "ccwuji folder busy")
    if failure != "widen-other":
        error.answer = {"verb": "folder", "ok": False, "outcome": "busy", "exit": 4,
                        "lines": ["the lock /repo/.git/wuji/locks/folders.lock is held by pid 4242"]}
    lock = MagicMock()
    lock.__enter__.side_effect = lambda: events.append("enter")
    lock.__exit__.side_effect = lambda *args: events.append("exit")
    first = True
    waits = []

    def widen(_folder, paths, *, wait=True):
        nonlocal first
        assert wait is False
        events.append("widen")
        if first and failure in ("widen-busy", "widen-other"):
            first = False
            raise error
        return ()

    def widen_for_run(_folder, paths, *, wait=True):
        nonlocal first
        waits.append(("widen_for_run", wait))
        events.append("widen_for_run")
        if wait is False and first and failure == "widen_for_run-busy":
            first = False
            raise error
        return ()

    def narrow(_folder, *, wait=True):
        nonlocal first
        waits.append(("narrow", wait))
        events.append("narrow")
        if wait is False and first and failure == "narrow-busy":
            first = False
            raise error
        return ()

    put = Mock()
    monkeypatch.setattr(validation, "standing_zit_pass", Mock(return_value=None))

    sleep = Mock(side_effect=lambda *_: events.append("sleep"))
    ccjin = failure in ("widen_for_run-busy", "narrow-busy")
    run = Mock(side_effect=lambda *args: events.append("run") or (0 if ccjin else True))
    monkeypatch.setattr(zit, "existing_zone_folder", Mock(return_value=folder))
    monkeypatch.setattr(zit, "zone_folder_paths", Mock(return_value=["app"]))
    monkeypatch.setattr(validation, "zit_passes", run)
    monkeypatch.setattr(ports.clock, "sleep", sleep)
    ports.history.zit_lock = Mock(return_value=lock)
    ports.history.widen_folder = widen
    ports.history.widen_for_run = widen_for_run
    ports.history.narrow_folder = narrow
    ports.history_report = Mock(side_effect=lambda args, *a, **kw: SimpleNamespace(
        stdout="" if args[0] == "status" else "old-tip\n"))
    monkeypatch.setattr(ports.history.wuji, "refresh", put)

    exit_code = None
    try:
        zit.cmd_zit(ports, team, SimpleNamespace(zone="z", fresh=False))
    except SystemExit as exc:
        exit_code = exc.code
    out, err = capsys.readouterr()
    put.assert_not_called()
    if ccjin:
        assert waits == ([('widen_for_run', False), ('narrow', False), ('narrow', False)]
                         if failure == "narrow-busy" else
                         [('widen_for_run', False), ('widen_for_run', False), ('narrow', False)])
    if failure == "narrow-busy":
        assert exit_code is None
        assert out == "zit z: PASS\n"
        assert events == ["enter", "widen", "widen_for_run", "run", "narrow", "exit", "sleep", "enter", "narrow", "exit"]
        sleep.assert_called_once()
        return
    if failure == "widen_for_run-busy":
        assert exit_code is None
        assert out == "zit z: PASS\n"
        assert events == ["enter", "widen", "widen_for_run", "exit", "sleep", "enter", "widen",
                          "widen_for_run", "run", "narrow", "exit"]
        sleep.assert_called_once()
        return
    if failure == "widen-other":
        assert exit_code == 1
        assert (out, err) == ("", "zit z: list failed\n")
        assert events == ["enter", "widen", "exit"]
        sleep.assert_not_called()
        run.assert_not_called()
        return
    assert exit_code is None
    assert out == "zit z: PASS\n"
    assert len(err.splitlines()) == 1
    assert "folders.lock" in err and "zit z" in err
    sleep.assert_called_once()
    assert events == ["enter", "widen", "exit", "sleep", "enter", "widen", "run", "exit"]


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, validation, 'now')
    isolate(monkeypatch, zit, 'now')


@pytest.mark.parametrize("result,jin", [
    ("pass", False), ("fail", False), ("error", False),
    ("restore-refused", False), ("restore-waits", False),
    ("fail-restore-refused", False), ("error-restore-refused", False),
    pytest.param("restore-refused", True, id="jin-restore-refused"),
    pytest.param("restore-waits", True, id="jin-restore-waits"),
])
def test_set_refresh_and_restore_hold_one_lock(monkeypatch, result, jin, capsys, tmp_path):
    from contextlib import contextmanager

    folder = Path("zone-folder")
    members = [{"zone": zone} for zone in ("web", "app", "db")]
    ports = folder_case(zone_set=lambda *_: dict(members=members))
    team = RequestTeam(ports)
    events = []

    @contextmanager
    def lock(repo, bookmark):
        assert (repo, bookmark) == (team.repo, "zone/app")
        events.append("lock")
        try:
            yield
        finally:
            events.append("unlock")

    def refresh(path, partners, *, wait):
        assert path == folder and not wait
        if partners:
            assert partners == ["web", "db"]
            events.append("merge")
            return "merge-tip", (("web", "w"), ("db", "d"))
        events.append("restore")
        if result in ("restore-refused", "fail-restore-refused", "error-restore-refused"):
            raise JjError("cannot restore")
        if result == "restore-waits" and events.count("restore") == 1:
            error = JjError("ccwuji folder busy")
            error.answer = {"verb": "folder", "ok": False, "outcome": "busy", "exit": 4,
                            "lines": ["the lock /repo/.git/wuji/locks/folders.lock is held by pid 4242"]}
            raise error

    def run(bundle, owner, path, zone, merge):
        assert (bundle, owner, path, zone, merge) == (ports, team, folder, "app", "merge-tip")
        events.append("test")
        if result in ("error", "error-restore-refused"):
            raise ValueError("suite error")
        return result not in ("fail", "fail-restore-refused")

    ports.history.zit_lock = lock
    ports.history.refresh_with = refresh
    monkeypatch.setattr(zit, "existing_zone_folder", Mock(return_value=folder))
    if jin:
        def prove(path, *, level, base, env):
            assert (path, level, base) == (folder, "zit", None)
            events.append("test")
            return {"exit": 0, "tests": []}

        team.m = {"land": {"jin": 2}, "env": {"TMPDIR": str(tmp_path)}}
        ports.here = tmp_path / "bin"
        ports.jin = SimpleNamespace(prove=prove)
    else:
        monkeypatch.setattr(zit, "plain_zit_run", run)
    args = SimpleNamespace(zone="app", fresh=False)
    if result == "pass":
        zit.cmd_zit(ports, team, args)
        assert "zit app: PASS" in capsys.readouterr().out
    elif result in ("error", "error-restore-refused"):
        with pytest.raises(SystemExit) as failure:
            zit.cmd_zit(ports, team, args)
        assert failure.value.code == 1
        out, err = capsys.readouterr()
        assert "zit app: suite error" in err
        if result == "error-restore-refused":
            assert "zit app: zone folder not brought back to its zone: cannot restore" in err
    elif result == "restore-waits":
        exit_code = None
        try:
            zit.cmd_zit(ports, team, args)
        except SystemExit as exc:
            exit_code = exc.code
        assert exit_code is None
        assert capsys.readouterr().out == "zit app: PASS\n"
    else:
        with pytest.raises(SystemExit) as failure:
            zit.cmd_zit(ports, team, args)
        assert failure.value.code == (5 if result == "restore-refused" else 3)
        if result == "restore-refused":
            assert capsys.readouterr().out == "zit app: REFUSED: zone folder not brought back to its zone: cannot restore\n"
        elif result == "fail-restore-refused":
            out, err = capsys.readouterr()
            assert out == "zit app: FAIL\n"
            assert "zit app: zone folder not brought back to its zone: cannot restore" in err
    assert events == (["lock", "merge", "test", "restore", "unlock", "lock", "restore", "unlock"]
                      if result == "restore-waits" else ["lock", "merge", "test", "restore", "unlock"])
    if jin:
        rows = [json.loads(line) for line in ports.files.read_text(team.dir / "landed.log").splitlines()]
        assert len(rows) == 1
        assert (rows[0]["zit"], rows[0]["commit"]) == ("zone/app", "merge-tip")
