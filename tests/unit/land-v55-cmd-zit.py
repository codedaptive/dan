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
    folder, cfg = Path("zone-folder"), Path("config")
    team = SimpleNamespace(repo=Path("repo"), zones={"z": ["app"]}, c=lambda key, default: default, log=Mock())
    monkeypatch.setattr(cl, "require_v55", Mock())
    monkeypatch.setattr(cl, "runs_ccjin", Mock(return_value=True))
    monkeypatch.setattr(cl, "existing_zone_folder", Mock(return_value=folder))
    monkeypatch.setattr(cl, "zone_set", Mock(return_value=None))
    monkeypatch.setattr(cl, "jj_config", Mock(return_value=cfg))
    monkeypatch.setattr(cl, "zone_folder_paths", Mock(return_value=["app"]))
    monkeypatch.setattr(cl, "ccjin_zit", Mock(return_value=0))
    monkeypatch.setattr(cl, "receipt_files", Mock(side_effect=[{}, {"validation/jin/new.json": b"new"}]))
    replay = Mock()
    monkeypatch.setattr(cl, "replay_receipts", replay)
    monkeypatch.setattr(cl, "remove_joined", Mock())
    monkeypatch.setattr(cl.codeteam_jj, "zit_lock", Mock(return_value=MagicMock()))
    monkeypatch.setattr(cl.codeteam_jj, "widen_folder", Mock(return_value=()))
    monkeypatch.setattr(cl.codeteam_jj, "put_folder_on", Mock())
    monkeypatch.setattr(cl.codeteam_jj, "_jj", Mock())
    monkeypatch.setattr(cl.codeteam_jj, "_git", Mock(side_effect=lambda args, *a, **kw: SimpleNamespace(
        stdout=" M app/file\n" if args[0] == "status" else "old-tip\n")))
    commit = Mock(return_value="new-tip")
    monkeypatch.setattr(cl.codeteam_jj, "commit_files", commit)

    exit_code = None
    try:
        cl.cmd_zit(team, SimpleNamespace(zone="z"))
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
    cl.codeteam_jj._jj.assert_not_called()


@pytest.mark.parametrize("failure", ["widen-busy", "put-busy", "widen-other"])
def test_zit_folder_refresh_waits_outside_lock(monkeypatch, capsys, failure):
    team = SimpleNamespace(repo=Path("repo"), zones={"z": []}, c=lambda key, default: default)
    folder, cfg = Path("zone-folder"), Path("config")
    events = []
    error = cl.codeteam_jj.JjError("list failed" if failure == "widen-other" else "ccwuji folder busy")
    if failure != "widen-other":
        error.answer = {"verb": "folder", "ok": False, "outcome": "busy", "exit": 4,
                        "lines": ["the lock /repo/.git/wuji/locks/folders.lock is held by pid 4242"]}
    lock = MagicMock()
    lock.__enter__.side_effect = lambda: events.append("enter")
    lock.__exit__.side_effect = lambda *args: events.append("exit")
    first = {"widen": True, "put": True}

    def widen(_folder, paths, *, config):
        events.append("widen")
        if first["widen"]:
            first["widen"] = False
            if failure.startswith("widen"):
                raise error
        return ()

    def put(*args, **kwargs):
        events.append("put")
        if first["put"]:
            first["put"] = False
            if failure == "put-busy":
                raise error

    sleep = Mock(side_effect=lambda *_: events.append("sleep"))
    run = Mock(side_effect=lambda *args: events.append("run") or True)
    monkeypatch.setattr(cl, "require_v55", Mock())
    monkeypatch.setattr(cl, "existing_zone_folder", Mock(return_value=folder))
    monkeypatch.setattr(cl, "zone_set", Mock(return_value=None))
    monkeypatch.setattr(cl, "jj_config", Mock(return_value=cfg))
    monkeypatch.setattr(cl, "zone_folder_paths", Mock(return_value=["app"]))
    monkeypatch.setattr(cl, "zit_passes", run)
    monkeypatch.setattr(cl, "remove_joined", Mock())
    monkeypatch.setattr(cl, "time", SimpleNamespace(sleep=sleep))
    monkeypatch.setattr(cl.codeteam_jj, "zit_lock", Mock(return_value=lock))
    monkeypatch.setattr(cl.codeteam_jj, "widen_folder", widen)
    monkeypatch.setattr(cl.codeteam_jj, "put_folder_on", put)

    exit_code = None
    try:
        cl.cmd_zit(team, SimpleNamespace(zone="z"))
    except SystemExit as exc:
        exit_code = exc.code
    out, err = capsys.readouterr()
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
    assert "waiting for ccwuji's folders lock" in err and "zit z" in err
    sleep.assert_called_once()
    before_wait = ["enter", "widen"] + (["put"] if failure == "put-busy" else [])
    assert events == before_wait + ["exit", "sleep", "enter", "widen", "put", "run", "exit"]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
