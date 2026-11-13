"""Time Machine exclusions at v5.5 folder creation."""
import fcntl
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_v55_folder_tm", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def folders(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    (repo / ".jj").mkdir(parents=True)
    record = tmp_path / "record.json"
    record.touch()
    team = SimpleNamespace(repo=repo, root=tmp_path, dir=tmp_path / "land", m={"base": "main"},
                           integration="integration", zones={"app": ["app"]}, save_wo=Mock(),
                           wo_file=lambda name: record)
    tm = SimpleNamespace(build_dirs=Mock(side_effect=lambda path: [path / "DerivedData"]), exclude=Mock())
    monkeypatch.setattr(cl, "codeteam_tm", tm)
    monkeypatch.setattr(cl, "git", Mock(return_value=SimpleNamespace(returncode=0)))
    monkeypatch.setattr(cl, "jj_config", Mock(return_value=tmp_path / "config"))
    monkeypatch.setattr(cl, "ensure_jj_repo", Mock())
    monkeypatch.setattr(cl, "zone_folder_paths", Mock(return_value=["app"]))
    monkeypatch.setattr(cl, "root_links", Mock())
    monkeypatch.setattr(cl, "now", Mock(return_value="now"))
    monkeypatch.setattr(cl, "out", Mock(return_value="base"))
    monkeypatch.setattr(cl, "link_team_skills", Mock(return_value=([], [])))
    monkeypatch.setattr(cl.codeteam_jj, "add_zone_folder",
                        Mock(side_effect=lambda repo, path, *args, **kwargs: path.mkdir()))
    monkeypatch.setattr(cl.codeteam_jj, "add_request_folder",
                        Mock(side_effect=lambda repo, zone, path, *args, **kwargs: path.mkdir()))
    return SimpleNamespace(team=team, tm=tm, cfg=tmp_path / "config")


def test_zone_creation_excludes_build_output_once(folders, tmp_path):
    result = cl.ensure_zone_folder(folders.team, "app", folders.cfg)
    assert result == (tmp_path / "zwt" / "app", "zone/app")
    folders.tm.build_dirs.assert_called_once_with(tmp_path / "zwt" / "app")
    folders.tm.exclude.assert_called_once_with([tmp_path / "zwt" / "app" / "DerivedData"])


def test_zone_exclusion_runs_after_lock_release(folders):
    def check_lock(paths):
        with open(folders.team.repo / ".jj" / cl.codeteam_jj.LOCK_NAME, "a") as lock:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)

    folders.tm.exclude.side_effect = check_lock
    cl.ensure_zone_folder(folders.team, "app", folders.cfg)
    assert folders.tm.exclude.call_count == 1


def test_existing_zone_has_no_exclusion(folders, tmp_path):
    (tmp_path / "zwt" / "app").mkdir(parents=True)
    assert cl.ensure_zone_folder(folders.team, "app", folders.cfg) == (tmp_path / "zwt" / "app", "zone/app")
    folders.tm.build_dirs.assert_not_called()
    folders.tm.exclude.assert_not_called()


def test_integration_creation_excludes_build_output_once(folders, tmp_path):
    assert cl.integration_folder(folders.team, folders.cfg) == tmp_path / "jj-integration"
    folders.tm.build_dirs.assert_called_once_with(tmp_path / "jj-integration")
    folders.tm.exclude.assert_called_once_with([tmp_path / "jj-integration" / "DerivedData"])


def test_existing_integration_has_no_exclusion(folders, tmp_path):
    (tmp_path / "jj-integration").mkdir()
    assert cl.integration_folder(folders.team, folders.cfg) == tmp_path / "jj-integration"
    folders.tm.build_dirs.assert_not_called()
    folders.tm.exclude.assert_not_called()


def test_request_creation_excludes_request_build_output_once(folders, tmp_path, monkeypatch):
    monkeypatch.setattr(cl, "ensure_zone_folder", Mock(return_value=(tmp_path / "zwt" / "app", "zone/app")))
    assert cl.wo_cut_folder(folders.team, "app", "ticket", ["app"]) == tmp_path / "wo" / "app" / "ticket"
    folders.tm.build_dirs.assert_called_once_with(tmp_path / "wo" / "app" / "ticket")
    folders.tm.exclude.assert_called_once_with([tmp_path / "wo" / "app" / "ticket" / "DerivedData"])


def test_failed_request_add_has_no_exclusion(folders, tmp_path, monkeypatch):
    monkeypatch.setattr(cl, "ensure_zone_folder", Mock(return_value=(tmp_path / "zwt" / "app", "zone/app")))
    monkeypatch.setattr(cl.codeteam_jj, "add_request_folder", Mock(side_effect=cl.codeteam_jj.JjError("add failed")))
    with pytest.raises(cl.codeteam_jj.JjError, match="add failed"):
        cl.wo_cut_folder(folders.team, "app", "ticket", ["app"])
    folders.tm.build_dirs.assert_not_called()
    folders.tm.exclude.assert_not_called()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
