"""Unit tests for the zone integration test command."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import pytest
from dan.landing.folders import validation, zit
from dan.fakes.team import RequestTeam
from dan.model.errors import JjError
from dan.testing.landing_folders import folder_case
from dan.testing.landing_jobs import isolate


def test_zit_ccwuji_commits_receipts(monkeypatch, capsys):
    folder = Path("zone-folder")
    ports = folder_case(now=lambda: "now", zone_set=lambda team, zone: None)
    team = RequestTeam(ports)
    team.zones = {"z": ["app"]}
    team.m = {"land":{"root_files":["jin.toml"]}}
    team.log = Mock()
    monkeypatch.setattr(zit, "runs_ccjin", Mock(return_value=True))
    monkeypatch.setattr(zit, "existing_zone_folder", Mock(return_value=folder))
    monkeypatch.setattr(zit, "zone_folder_paths", Mock(return_value=["app"]))
    monkeypatch.setattr(zit, "ccjin_zit", Mock(return_value=0))
    monkeypatch.setattr(zit, "receipt_files", Mock(side_effect=[{}, {"validation/jin/new.json": b"new"}]))
    ports.commit_receipts = Mock(return_value="new-tip")
    monkeypatch.setattr(zit, "remove_joined", Mock())
    ports.history.zit_lock = Mock(return_value=MagicMock())
    ports.history.widen_folder = Mock(return_value=())
    ports.history.widen_for_run = Mock(return_value=())
    ports.history.narrow_folder = Mock(return_value=())
    ports.history_report = Mock(side_effect=lambda args, *a, **kw: SimpleNamespace(
        stdout=" M app/file\n" if args[0] == "status" else "old-tip\n"))


    exit_code = None
    try:
        zit.cmd_zit(ports, team, SimpleNamespace(zone="z", fresh=False))
    except SystemExit as error:
        exit_code = error.code
    assert exit_code is None
    ports.commit_receipts.assert_called_once_with(folder, "G4", {"validation/jin/new.json": b"new"})
    row = team.log.call_args.args[0]
    assert {key: row[key] for key in ("zit", "commit", "ccjin", "left_out", "receipts")} == {
        "zit": "zone/z", "commit": "old-tip", "ccjin": 0, "left_out": ["app/file"], "receipts": "new-tip"}
    assert "zit z: PASS" in capsys.readouterr().out


@pytest.mark.parametrize("failure", ["widen-busy", "widen-other", "widen_for_run-busy", "narrow-busy"])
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
    ports.commit_receipts = Mock(return_value=None)
    monkeypatch.setattr(validation, "standing_zit_pass", Mock(return_value=None))

    sleep = Mock(side_effect=lambda *_: events.append("sleep"))
    ccjin = failure in ("widen_for_run-busy", "narrow-busy")
    run = Mock(side_effect=lambda *args: events.append("run") or (0 if ccjin else True))
    monkeypatch.setattr(zit, "runs_ccjin", Mock(return_value=ccjin))
    monkeypatch.setattr(zit, "existing_zone_folder", Mock(return_value=folder))
    monkeypatch.setattr(zit, "zone_folder_paths", Mock(return_value=["app"]))
    monkeypatch.setattr(validation, "zit_passes", run)
    monkeypatch.setattr(zit, "ccjin_zit", run)
    monkeypatch.setattr(zit, "receipt_files", Mock(return_value={}))
    monkeypatch.setattr(zit, "remove_joined", Mock())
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


@pytest.mark.parametrize("result", ["pass", "fail", "error", "restore-refused"])
def test_set_refresh_and_restore_hold_one_lock(monkeypatch, result, capsys):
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
        if result == "restore-refused":
            raise JjError("cannot restore")

    def run(bundle, owner, path, zone, merge):
        assert (bundle, owner, path, zone, merge) == (ports, team, folder, "app", "merge-tip")
        events.append("test")
        if result == "error":
            raise ValueError("suite error")
        return result != "fail"

    ports.history.zit_lock = lock
    ports.history.refresh_with = refresh
    monkeypatch.setattr(zit, "runs_ccjin", lambda _: False)
    monkeypatch.setattr(zit, "existing_zone_folder", Mock(return_value=folder))
    monkeypatch.setattr(zit, "plain_zit_run", run)
    monkeypatch.setattr(zit, "remove_joined", lambda *_: events.append("remove"))
    args = SimpleNamespace(zone="app", fresh=False)
    if result == "pass":
        zit.cmd_zit(ports, team, args)
        assert "zit app: PASS" in capsys.readouterr().out
    elif result == "error":
        with pytest.raises(SystemExit) as failure:
            zit.cmd_zit(ports, team, args)
        assert failure.value.code == 1
        assert "zit app: suite error" in capsys.readouterr().err
    else:
        with pytest.raises(SystemExit) as failure:
            zit.cmd_zit(ports, team, args)
        assert failure.value.code == 3
        if result == "restore-refused":
            assert "run zit again" in capsys.readouterr().err
    assert events == ["lock", "merge", "test", "restore", *(["remove"] if result == "pass" else []), "unlock"]
