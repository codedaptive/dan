"""Unit tests for the zone integration test command."""
import importlib
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, call

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_v55_cmd_zit")


@pytest.mark.parametrize("owns, glob_dirs, added, narrow_calls", [
    (["tests/x/integration/test_*"], ["tests/x/integration"], ("tests/x/integration",),
     [call.narrow(["sparse", "set", "--remove", "tests/x/integration"], Path("zone-folder"), Path("config"), None)]),
    (["tests/x/integration"], [], (), []),
])
def test_zit_widens_zone_folder_under_lock_before_put(monkeypatch, capsys, owns, glob_dirs, added, narrow_calls):
    team = SimpleNamespace(repo=Path("repo"), zones={"z": owns})
    folder = Path("zone-folder")
    cfg = Path("config")
    paths = ["crates/app", "Cargo.toml", "Makefile"]
    events = Mock()
    lock = MagicMock()
    events.attach_mock(lock, "lock")
    widen = Mock(side_effect=[(), added])
    put = Mock()
    run = Mock(return_value=True)
    narrow = Mock()
    events.attach_mock(widen, "widen")
    events.attach_mock(put, "put")
    events.attach_mock(run, "run")
    events.attach_mock(narrow, "narrow")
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
    monkeypatch.setattr(cl.codeteam_jj, "_jj", narrow)

    cl.cmd_zit(team, SimpleNamespace(zone="z"))

    assert capsys.readouterr() == ("zit z: PASS\n", "")
    zone_paths.assert_called_once_with(team, "z")
    assert events.mock_calls == [call.lock.__enter__(), call.widen(folder, paths, config=cfg),
                                 call.put(folder, "zone/z", config=cfg), call.widen(folder, glob_dirs, config=cfg),
                                 call.run(team, folder, "z"), *narrow_calls, call.lock.__exit__(None, None, None)]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
