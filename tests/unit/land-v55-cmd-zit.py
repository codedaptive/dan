"""Unit tests for the zone integration test command."""
import importlib
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_v55_cmd_zit")


def test_zit_ccwuji_commits_receipts(monkeypatch, capsys):
    folder = Path("zone-folder")
    team = SimpleNamespace(repo=Path("repo"), zones={"z": ["app"]}, c=lambda key, default: default, log=Mock())
    monkeypatch.setattr(cl, "require_v55", Mock())
    monkeypatch.setattr(cl, "runs_ccjin", Mock(return_value=True))
    monkeypatch.setattr(cl, "existing_zone_folder", Mock(return_value=folder))
    monkeypatch.setattr(cl, "zone_set", Mock(return_value=None))
    monkeypatch.setattr(cl, "zone_folder_paths", Mock(return_value=["app"]))
    monkeypatch.setattr(cl, "ccjin_zit", Mock(return_value=0))
    monkeypatch.setattr(cl, "receipt_files", Mock(side_effect=[{}, {"validation/jin/new.json": b"new"}]))
    replay = Mock()
    monkeypatch.setattr(cl, "replay_receipts", replay)
    monkeypatch.setattr(cl, "remove_joined", Mock())
    monkeypatch.setattr(cl.codeteam_jj, "zit_lock", Mock(return_value=MagicMock()))
    monkeypatch.setattr(cl.codeteam_jj, "widen_folder", Mock(return_value=()))
    monkeypatch.setattr(cl.codeteam_jj, "widen_for_run", Mock(return_value=()))
    monkeypatch.setattr(cl.codeteam_jj, "narrow_folder", Mock(return_value=()))
    monkeypatch.setattr(cl.codeteam_jj, "_git", Mock(side_effect=lambda args, *a, **kw: SimpleNamespace(
        stdout=" M app/file\n" if args[0] == "status" else "old-tip\n")))
    commit = Mock(return_value="new-tip")
    monkeypatch.setattr(cl.codeteam_jj, "commit_files", commit)

    exit_code = None
    try:
        cl.cmd_zit(team, SimpleNamespace(zone="z", fresh=False))
    except SystemExit as error:
        exit_code = error.code
    assert exit_code is None
    replay.assert_called_once_with(folder, {"validation/jin/new.json": b"new"})
    assert commit.call_count == 1
    args, kwargs = commit.call_args
    assert args[0] == folder and set(args[1]) == {"validation/jin/new.json"} and args[2] == "receipts: G4"
    row = team.log.call_args.args[0]
    assert {key: row[key] for key in ("zit", "commit", "ccjin", "left_out", "receipts")} == {
        "zit": "zone/z", "commit": "old-tip", "ccjin": 0, "left_out": ["app/file"], "receipts": "new-tip"}
    assert "zit z: PASS" in capsys.readouterr().out


@pytest.mark.parametrize("failure", ["widen-busy", "widen-other", "widen_for_run-busy", "narrow-busy"])
def test_zit_folder_refresh_waits_outside_lock(monkeypatch, capsys, failure):
    team = SimpleNamespace(repo=Path("repo"), zones={"z": []}, c=lambda key, default: default, log=Mock())
    folder = Path("zone-folder")
    events = []
    error = cl.codeteam_jj.JjError("list failed" if failure == "widen-other" else "ccwuji folder busy")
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
    monkeypatch.setattr(cl, "standing_zit_pass", Mock(return_value=None))

    sleep = Mock(side_effect=lambda *_: events.append("sleep"))
    ccjin = failure in ("widen_for_run-busy", "narrow-busy")
    run = Mock(side_effect=lambda *args: events.append("run") or (0 if ccjin else True))
    monkeypatch.setattr(cl, "require_v55", Mock())
    monkeypatch.setattr(cl, "runs_ccjin", Mock(return_value=ccjin))
    monkeypatch.setattr(cl, "existing_zone_folder", Mock(return_value=folder))
    monkeypatch.setattr(cl, "zone_set", Mock(return_value=None))
    monkeypatch.setattr(cl, "zone_folder_paths", Mock(return_value=["app"]))
    monkeypatch.setattr(cl, "zit_passes", run)
    monkeypatch.setattr(cl, "ccjin_zit", run)
    monkeypatch.setattr(cl, "receipt_files", Mock(return_value={}))
    monkeypatch.setattr(cl, "remove_joined", Mock())
    monkeypatch.setattr(cl, "time", SimpleNamespace(sleep=sleep))
    monkeypatch.setattr(cl.codeteam_jj, "zit_lock", Mock(return_value=lock))
    monkeypatch.setattr(cl.codeteam_jj, "widen_folder", widen)
    monkeypatch.setattr(cl.codeteam_jj, "widen_for_run", widen_for_run)
    monkeypatch.setattr(cl.codeteam_jj, "narrow_folder", narrow)
    monkeypatch.setattr(cl.codeteam_jj, "_git", Mock(side_effect=lambda args, *a, **kw: SimpleNamespace(
        stdout="" if args[0] == "status" else "old-tip\n")))
    monkeypatch.setattr(cl.codeteam_jj, "put_folder_on", put)

    exit_code = None
    try:
        cl.cmd_zit(team, SimpleNamespace(zone="z", fresh=False))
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


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
