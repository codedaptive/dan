"""Unit contracts for the best-effort folder index seed."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_v55_seed_folder_unit", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


class FakePath:
    def __init__(self, value, exists):
        self.value = value
        self.exists_for = exists

    def __truediv__(self, part):
        return FakePath(f"{self.value}/{part}", self.exists_for)

    def __str__(self):
        return self.value

    def exists(self):
        return self.exists_for(self.value)


@pytest.fixture
def seed(monkeypatch):
    index_exists = Mock(return_value=False)
    script_exists = Mock(return_value=True)
    folder = FakePath("/test/folder", index_exists)
    here = FakePath("/test/bin", script_exists)
    process = Mock()
    popen = Mock(return_value=process)
    monkeypatch.setattr(cl, "HERE", here)
    monkeypatch.setattr(cl, "subprocess", SimpleNamespace(
        Popen=popen, DEVNULL=subprocess.DEVNULL, TimeoutExpired=subprocess.TimeoutExpired))
    team = SimpleNamespace(c=lambda key, default: default)
    return SimpleNamespace(team=team, folder=folder, index=index_exists, script=script_exists,
                           process=process, popen=popen)


def test_disabled_does_not_check_index_or_spawn(seed):
    seed.team.c = lambda key, default: False if key == "seed_index" else default
    assert cl.seed_folder(seed.team, seed.folder) is None
    seed.index.assert_not_called()
    seed.script.assert_not_called()
    seed.popen.assert_not_called()


def test_existing_index_does_not_spawn(seed):
    seed.index.return_value = True
    assert cl.seed_folder(seed.team, seed.folder) is None
    seed.index.assert_called_once_with("/test/folder/.codegraph/codegraph.db")
    seed.popen.assert_not_called()


def test_missing_script_does_not_spawn(seed):
    seed.script.return_value = False
    assert cl.seed_folder(seed.team, seed.folder) is None
    seed.script.assert_called_once_with("/test/bin/codeteam-seed-index")
    seed.popen.assert_not_called()


def test_missing_index_spawns_exact_detached_command(seed):
    assert cl.seed_folder(seed.team, seed.folder) is None
    seed.popen.assert_called_once_with(
        ["/test/bin/codeteam-seed-index", "/test/folder"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        start_new_session=True, close_fds=True)


def test_default_wait_uses_twenty_seconds(seed):
    assert cl.seed_folder(seed.team, seed.folder) is None
    seed.process.wait.assert_called_once_with(timeout=20.0)


def test_configured_wait_uses_seven_seconds(seed):
    seed.team.c = lambda key, default: 7 if key == "seed_wait_s" else default
    assert cl.seed_folder(seed.team, seed.folder) is None
    seed.process.wait.assert_called_once_with(timeout=7.0)


def test_wait_false_does_not_wait(seed):
    assert cl.seed_folder(seed.team, seed.folder, wait=False) is None
    seed.popen.assert_called_once()
    seed.process.wait.assert_not_called()


def test_spawn_oserror_is_best_effort(seed):
    seed.popen.side_effect = OSError("cannot spawn")
    assert cl.seed_folder(seed.team, seed.folder) is None
    seed.popen.assert_called_once()


def test_wait_timeout_is_best_effort(seed):
    seed.process.wait.side_effect = subprocess.TimeoutExpired("seed", 20)
    assert cl.seed_folder(seed.team, seed.folder) is None
    seed.process.wait.assert_called_once_with(timeout=20.0)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
