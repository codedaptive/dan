"""Unit tests for the zone integration test command."""
import importlib
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, call

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_v55_cmd_zit")


MANY = tuple(f"long/path-{i:04d}" for i in range(1001))


@pytest.mark.parametrize("owns, own_files, tip_files, added, narrow_calls, fail_batch", [
    # The glob's match and the zone's own changed files, widened once each, glob matches first.
    (["tests/x/integration/test_*"], ["tests/x/integration/test_a.py", "tests/y/test_c.py"],
     ["tests/x/integration/test_a.py", "tests/y/test_c.py"], ("tests/x/integration/test_a.py",),
     [call.jj(["sparse", "set", "--remove", "tests/x/integration/test_a.py"],
              Path("zone-folder"), Path("config"), None)], None),
    # No glob: the zone's own changed files alone.
    (["tests/x/integration"], ["tests/y/test_c.py"], ["tests/y/test_c.py"], ("tests/y/test_c.py",),
     [call.jj(["sparse", "set", "--remove", "tests/y/test_c.py"], Path("zone-folder"), Path("config"), None)], None),
    # 1,001 added paths narrow in batches of 200; the second batch fails, so its JjError ends the narrow there.
    ([], list(MANY), list(MANY), MANY,
     [call.jj(["sparse", "set", *(arg for path in MANY[start:start + 200] for arg in ("--remove", path))],
              Path("zone-folder"), Path("config"), None) for start in (0, 200)], 2),
], ids=["glob", "own", "second-batch-fails"])
def test_zit_widens_zone_folder_under_lock_before_put(monkeypatch, capsys, owns, own_files, tip_files, added,
                                                      narrow_calls, fail_batch):
    team = SimpleNamespace(repo=Path("repo"), zones={"z": owns}, c=lambda key, default: default)
    folder = Path("zone-folder")
    cfg = Path("config")
    paths = ["crates/app", "Cargo.toml", "Makefile"]
    events = Mock()
    lock = MagicMock()
    events.attach_mock(lock, "lock")
    widen = Mock(side_effect=[(), added])
    put = Mock()
    run = Mock(return_value=True)

    listed = ["tests/x/integration/test_a.py", "tests/x/integration/other.py", "tests/x/integration/sub/test_b.py",
              "tests/y/test_c.py"]
    file_list = Mock(return_value=listed)
    own = Mock(return_value=own_files)
    jj_command = Mock()
    if fail_batch:
        jj_command.side_effect = [None, cl.codeteam_jj.JjError("batch failed")]
    events.attach_mock(widen, "widen")
    events.attach_mock(put, "put")
    events.attach_mock(run, "run")
    events.attach_mock(jj_command, "jj")
    events.attach_mock(file_list, "file_list")
    events.attach_mock(own, "own")
    monkeypatch.setattr(cl, "zone_own_files", own)
    monkeypatch.setattr(cl, "require_v55", Mock())
    monkeypatch.setattr(cl, "existing_zone_folder", Mock(return_value=folder))
    monkeypatch.setattr(cl, "zone_set", Mock(return_value=None))  # the zone is in no landing set
    monkeypatch.setattr(cl, "jj_config", Mock(return_value=cfg))
    zone_paths = Mock(return_value=paths)
    monkeypatch.setattr(cl, "zone_folder_paths", zone_paths)
    monkeypatch.setattr(cl, "zit_passes", run)
    monkeypatch.setattr(cl, "remove_joined", Mock())
    monkeypatch.setattr(cl.codeteam_jj, "zit_lock", Mock(return_value=lock))
    monkeypatch.setattr(cl.codeteam_jj, "widen_folder", widen, raising=False)
    monkeypatch.setattr(cl.codeteam_jj, "put_folder_on", put)
    monkeypatch.setattr(cl.codeteam_jj, "_jj", jj_command)
    monkeypatch.setattr(cl.codeteam_jj, "file_list", file_list, raising=False)

    if fail_batch:
        with pytest.raises(SystemExit) as error:
            cl.cmd_zit(team, SimpleNamespace(zone="z"))
        assert error.value.code == 1
        assert capsys.readouterr() == ("", "zit z: batch failed\n")
        assert events.jj.mock_calls == [call(*item.args, **item.kwargs) for item in narrow_calls]
        return
    cl.cmd_zit(team, SimpleNamespace(zone="z"))

    assert capsys.readouterr() == ("zit z: PASS\n", "")
    zone_paths.assert_called_once_with(team, "z")
    assert events.mock_calls == [call.lock.__enter__(), call.widen(folder, paths, config=cfg),
                                 call.put(folder, "zone/z", config=cfg),
                                 call.file_list(folder, "zone/z", config=cfg),
                                 call.own(team, folder, "z", cfg, listed), call.widen(folder, tip_files, config=cfg),
                                 call.run(team, folder, "z"), *narrow_calls, call.lock.__exit__(None, None, None)]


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
    monkeypatch.setattr(cl.codeteam_jj, "history", Mock(return_value="ccwuji"))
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
        events.append("widen" if paths == ["app"] else "tip-widen")
        if paths == ["app"] and first["widen"]:
            first["widen"] = False
            if failure.startswith("widen"):
                raise error
        return () if paths == ["app"] else ("tip",)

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
    monkeypatch.setattr(cl, "zone_own_files", Mock(return_value=["tip"]))
    monkeypatch.setattr(cl, "zit_passes", run)
    monkeypatch.setattr(cl, "remove_joined", Mock())
    monkeypatch.setattr(cl, "time", SimpleNamespace(sleep=sleep))
    monkeypatch.setattr(cl.codeteam_jj, "history", Mock(return_value="jj"))
    monkeypatch.setattr(cl.codeteam_jj, "zit_lock", Mock(return_value=lock))
    monkeypatch.setattr(cl.codeteam_jj, "widen_folder", widen)
    monkeypatch.setattr(cl.codeteam_jj, "put_folder_on", put)
    monkeypatch.setattr(cl.codeteam_jj, "file_list", Mock(return_value=["tip"]))
    monkeypatch.setattr(cl.codeteam_jj, "_jj", Mock(side_effect=lambda *args: events.append("narrow")))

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
    assert events == before_wait + ["exit", "sleep", "enter", "widen", "put", "tip-widen", "run", "narrow", "exit"]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
