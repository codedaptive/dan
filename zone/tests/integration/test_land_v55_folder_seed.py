"""Folder creation and reuse seed their indexes without holding the jj folder lock."""
import fcntl
import importlib.machinery
import importlib.util
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

ROOT = Path(__file__).resolve().parents[3]
pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="zone integration group only",
)
loader = importlib.machinery.SourceFileLoader("cl_v55_folder_seed_zit", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def folders(tmp_path, monkeypatch):
    root = tmp_path / "team"
    root.mkdir()
    repo = tmp_path / "repo"
    (repo / ".jj").mkdir(parents=True)
    here = tmp_path / "bin"
    here.mkdir()
    script = here / "codeteam-seed-index"
    script.write_text("#!/bin/sh\nexit 0\n")
    script.chmod(0o755)
    config = {}
    team = SimpleNamespace(repo=repo, root=root, dir=root / "land", m={"base": "main"},
                           integration="integration", zones={"app": ["app"]},
                           c=lambda key, default: config.get(key, default))
    process = Mock()
    popen = Mock(return_value=process)
    monkeypatch.setattr(cl, "HERE", here)
    monkeypatch.setattr(cl, "subprocess", SimpleNamespace(
        Popen=popen, DEVNULL=subprocess.DEVNULL, TimeoutExpired=subprocess.TimeoutExpired))
    monkeypatch.setattr(cl, "codeteam_tm", SimpleNamespace(build_dirs=Mock(return_value=[]), exclude=Mock()))
    monkeypatch.setattr(cl, "git", Mock(return_value=SimpleNamespace(returncode=0)))
    monkeypatch.setattr(cl, "ensure_jj_repo", Mock())
    monkeypatch.setattr(cl, "zone_folder_paths", Mock(return_value=["app"]))
    monkeypatch.setattr(cl.codeteam_jj, "add_zone_folder",
                        Mock(side_effect=lambda repo, path, *args, **kwargs: path.mkdir()))
    monkeypatch.setattr(cl.codeteam_jj, "widen_folder", Mock())
    return SimpleNamespace(team=team, cfg=tmp_path / "config", config=config, here=here,
                           script=script, popen=popen, process=process)


def call_folder(folders, kind):
    if kind == "integration":
        return cl.integration_folder(folders.team, folders.cfg)
    return cl.ensure_zone_folder(folders.team, "app", folders.cfg)


def expected(folders, kind):
    if kind == "integration":
        return folders.team.root / "jj-integration"
    return (folders.team.root / "zwt" / "app", "zone/app")


def path_for(folders, kind):
    if kind == "integration":
        return folders.team.root / "jj-integration"
    return folders.team.root / "zwt" / "app"


def assert_seed_command(folders, kind):
    folders.popen.assert_called_once_with(
        [str(folders.here / "codeteam-seed-index"), str(path_for(folders, kind))],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        start_new_session=True, close_fds=True)


@pytest.mark.parametrize("kind", ["integration", "zone"])
def test_existing_index_is_not_seeded(folders, kind):
    index = path_for(folders, kind) / ".codegraph" / "codegraph.db"
    index.parent.mkdir(parents=True)
    index.touch()
    assert call_folder(folders, kind) == expected(folders, kind)
    folders.popen.assert_not_called()


@pytest.mark.parametrize("kind", ["integration", "zone"])
def test_missing_index_is_seeded_on_creation_and_reuse(folders, kind):
    assert call_folder(folders, kind) == expected(folders, kind)
    assert path_for(folders, kind).is_dir()
    assert_seed_command(folders, kind)
    folders.popen.reset_mock()
    assert call_folder(folders, kind) == expected(folders, kind)
    assert_seed_command(folders, kind)


@pytest.mark.parametrize("kind", ["integration", "zone"])
def test_disabled_seed_does_not_spawn(folders, kind):
    folders.config["seed_index"] = False
    assert call_folder(folders, kind) == expected(folders, kind)
    folders.popen.assert_not_called()


@pytest.mark.parametrize("kind", ["integration", "zone"])
def test_spawn_failure_still_returns_folder(folders, kind):
    folders.popen.side_effect = OSError("cannot spawn")
    assert call_folder(folders, kind) == expected(folders, kind)
    assert_seed_command(folders, kind)


@pytest.mark.parametrize("kind", ["integration", "zone"])
def test_missing_seed_script_still_returns_folder(folders, kind):
    folders.script.unlink()
    assert call_folder(folders, kind) == expected(folders, kind)
    folders.popen.assert_not_called()


def test_integration_seed_never_waits(folders):
    assert call_folder(folders, "integration") == folders.team.root / "jj-integration"
    assert_seed_command(folders, "integration")
    folders.process.wait.assert_not_called()


def test_zone_seed_waits_with_default_timeout(folders):
    assert call_folder(folders, "zone") == (folders.team.root / "zwt" / "app", "zone/app")
    assert_seed_command(folders, "zone")
    folders.process.wait.assert_called_once_with(timeout=20.0)


def test_zone_seed_timeout_still_returns_folder(folders):
    folders.process.wait.side_effect = subprocess.TimeoutExpired("seed", 20)
    assert call_folder(folders, "zone") == (folders.team.root / "zwt" / "app", "zone/app")
    assert_seed_command(folders, "zone")
    folders.process.wait.assert_called_once_with(timeout=20.0)


def test_zone_seed_starts_after_folder_lock_is_released(folders):
    def check_lock(*args, **kwargs):
        with open(folders.team.repo / ".jj" / cl.codeteam_jj.LOCK_NAME, "a") as lock:
            try:
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                pytest.fail("seed started while the jj folder lock was held")
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
        return folders.process

    folders.popen.side_effect = check_lock
    assert call_folder(folders, "zone") == (folders.team.root / "zwt" / "app", "zone/app")
    assert_seed_command(folders, "zone")
