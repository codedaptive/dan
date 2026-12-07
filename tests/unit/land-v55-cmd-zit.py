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


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
