"""Unit tests for the zone integration test command."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, call, patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_v55_cmd_zit", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def test_zit_widens_zone_folder_under_lock_before_put(monkeypatch, capsys):
    team = SimpleNamespace(repo=Path("repo"))
    folder = Path("zone-folder")
    cfg = Path("config")
    paths = ["crates/app", "Cargo.toml", "Makefile"]
    events = Mock()
    lock = MagicMock()
    events.attach_mock(lock, "lock")
    widen = Mock(return_value=())
    put = Mock()
    events.attach_mock(widen, "widen")
    events.attach_mock(put, "put")
    monkeypatch.setattr(cl, "require_v55", Mock())
    monkeypatch.setattr(cl, "existing_zone_folder", Mock(return_value=folder))
    monkeypatch.setattr(cl, "jj_config", Mock(return_value=cfg))
    zone_paths = Mock(return_value=paths)
    monkeypatch.setattr(cl, "zone_folder_paths", zone_paths)
    monkeypatch.setattr(cl, "zit_passes", Mock(return_value=True))
    monkeypatch.setattr(cl, "remove_joined", Mock())
    monkeypatch.setattr(cl.codeteam_jj, "zit_lock", Mock(return_value=lock))
    monkeypatch.setattr(cl.codeteam_jj, "widen_folder", widen, raising=False)
    monkeypatch.setattr(cl.codeteam_jj, "put_folder_on", put)

    cl.cmd_zit(team, SimpleNamespace(zone="z"))

    assert capsys.readouterr() == ("zit z: PASS\n", "")
    zone_paths.assert_called_once_with(team, "z")
    widen.assert_called_once_with(folder, paths, config=cfg)
    put.assert_called_once_with(folder, "zone/z", config=cfg)
    assert events.mock_calls == [call.lock.__enter__(), call.widen(folder, paths, config=cfg),
                                 call.put(folder, "zone/z", config=cfg), call.lock.__exit__(None, None, None)]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
