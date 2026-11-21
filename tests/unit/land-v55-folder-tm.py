"""Time Machine exclusions at v5.5 folder creation."""
import fcntl
import importlib
import sys
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_v55_folder_tm")


@pytest.fixture
def folders(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    (repo / ".jj").mkdir(parents=True)
    record = tmp_path / "record.json"
    record.touch()
    team = SimpleNamespace(repo=repo, root=tmp_path, dir=tmp_path / "land", m={"base": "main"},
                           integration="integration", zones={"app": ["app"]}, save_wo=Mock(),
                           wo_file=lambda name: record,
                           c=lambda key, default: False if key == "seed_index" else default)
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


@pytest.mark.parametrize("exists", [False, True], ids=["created-excludes-once", "existing-no-exclusion"])
def test_zone_folder_exclusion(folders, tmp_path, monkeypatch, exists):
    folder = tmp_path / "zwt" / "app"
    if exists:
        monkeypatch.setattr(cl.codeteam_jj, "widen_folder", Mock())
        folder.mkdir(parents=True)
    assert cl.ensure_zone_folder(folders.team, "app", folders.cfg) == (folder, "zone/app")
    assert folders.tm.build_dirs.call_args_list == ([] if exists else [call(folder)])
    assert folders.tm.exclude.call_args_list == ([] if exists else [call([folder / "DerivedData"])])


def test_zone_exclusion_runs_after_lock_release(folders):
    def check_lock(paths):
        with open(folders.team.repo / ".jj" / cl.codeteam_jj.LOCK_NAME, "a") as lock:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)

    folders.tm.exclude.side_effect = check_lock
    cl.ensure_zone_folder(folders.team, "app", folders.cfg)
    assert folders.tm.exclude.call_count == 1


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
