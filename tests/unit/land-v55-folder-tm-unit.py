"""Unit contracts for Time Machine exclusions at v5.5 integration and request folder creation."""
import importlib
import sys
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_v55_folder_tm_unit")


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
def test_integration_folder_exclusion(folders, tmp_path, exists):
    folder = tmp_path / "jj-integration"
    if exists:
        folder.mkdir()
    assert cl.integration_folder(folders.team, folders.cfg) == folder
    assert folders.tm.build_dirs.call_args_list == ([] if exists else [call(folder)])
    assert folders.tm.exclude.call_args_list == ([] if exists else [call([folder / "DerivedData"])])


@pytest.mark.parametrize("fails", [False, True], ids=["created-excludes-once", "failed-add-no-exclusion"])
def test_request_folder_exclusion(folders, tmp_path, monkeypatch, fails):
    folder = tmp_path / "wo" / "app" / "ticket"
    monkeypatch.setattr(cl, "ensure_zone_folder", Mock(return_value=(tmp_path / "zwt" / "app", "zone/app")))
    if fails:
        monkeypatch.setattr(cl.codeteam_jj, "add_request_folder", Mock(side_effect=cl.codeteam_jj.JjError("add failed")))
        with pytest.raises(cl.codeteam_jj.JjError, match="add failed"):
            cl.wo_cut_folder(folders.team, "app", "ticket", ["app"])
    else:
        assert cl.wo_cut_folder(folders.team, "app", "ticket", ["app"]) == folder
    assert folders.tm.build_dirs.call_args_list == ([] if fails else [call(folder)])
    assert folders.tm.exclude.call_args_list == ([] if fails else [call([folder / "DerivedData"])])


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
