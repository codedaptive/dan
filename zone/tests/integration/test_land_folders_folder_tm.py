# codechi:test zit
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.folders import cut, zones
from dan.model.errors import JjError
from dan.testing.landing_folders import folder_case
from dan.testing.landing_jobs import isolate


@pytest.fixture
def folders(monkeypatch):
    ports = folder_case(build_dirs=Mock(side_effect=lambda path: [path / "DerivedData"]), exclude=Mock(),
                        ensure_zone_branch=lambda team, zone: "zone/" + zone, prepare=Mock(), root_links=Mock(),
                        seed_folder=Mock(), link_team_skills=Mock(return_value=([], [])), now=lambda: "now",
                        out=lambda *args: "base")
    team = RequestTeam(ports)
    ports.git_history.init(str(team.repo))
    ports.files.ensure_folder(team.repo / ".git")
    @contextmanager
    def exclusive(path):
        ports.lock = path
        token = ports.files.lock(path)
        try:
            yield
        finally:
            ports.files.unlock(token)
    ports.history.exclusive = exclusive
    ports.history.add_zone_folder = Mock(side_effect=lambda repo, path, *args, **kwargs: ports.files.ensure_folder(path))
    ports.history.add_request_folder = Mock(side_effect=lambda repo, z, path, *args, **kw: ports.files.ensure_folder(path))
    monkeypatch.setattr(zones, "zone_folder_paths", Mock(return_value=["app"]))
    monkeypatch.setattr(zones, "widen_zone_folder", Mock())
    monkeypatch.setattr(cut, "ensure_ccwuji_repo", Mock())
    monkeypatch.setattr(cut, "zone_folder_paths", Mock(return_value=["app"]))
    return SimpleNamespace(team=team, ports=ports)


@pytest.mark.parametrize("exists", [False, True], ids=["created-excludes-once", "existing-no-exclusion"])
def test_zone_folder_exclusion(folders, tmp_path, monkeypatch, exists):
    folder = folders.team.root / "zwt" / "app"
    if exists:
        folders.ports.files.ensure_folder(folder)
    assert zones.ensure_zone_folder(folders.ports, folders.team, "app") == (folder, "zone/app")
    assert folders.ports.build_dirs.call_args_list == ([] if exists else [call(folder)])
    assert folders.ports.exclude.call_args_list == ([] if exists else [call([folder / "DerivedData"])])


def test_zone_exclusion_runs_after_lock_release(folders):

    def check_lock(paths):
        token = folders.ports.files.lock(folders.ports.lock, timeout=0)
        assert token is not None
        folders.ports.files.unlock(token)

    folders.ports.exclude.side_effect = check_lock
    zones.ensure_zone_folder(folders.ports, folders.team, "app")
    assert folders.ports.exclude.call_count == 1


@pytest.mark.parametrize("fails", [False, True], ids=["created-excludes-once", "failed-add-no-exclusion"])
def test_request_folder_exclusion(folders, tmp_path, monkeypatch, fails):
    folder = folders.team.root / "wo" / "app" / "ticket"
    monkeypatch.setattr(cut, "ensure_zone_folder", Mock(return_value=(tmp_path / "zwt" / "app", "zone/app")))
    if fails:
        monkeypatch.setattr(folders.ports.history, "add_request_folder", Mock(side_effect=JjError("add failed")))
        with pytest.raises(JjError, match="add failed"):
            cut.wo_cut_folder(folders.ports, folders.team, "app", "ticket", ["app"])
    else:
        assert cut.wo_cut_folder(folders.ports, folders.team, "app", "ticket", ["app"]) == folder
    assert folders.ports.build_dirs.call_args_list == ([] if fails else [call(folder)])
    assert folders.ports.exclude.call_args_list == ([] if fails else [call([folder / "DerivedData"])])


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, cut, 'link_team_skills', 'now', 'out', 'prepare', 'root_links')
    isolate(monkeypatch, zones, 'git', 'prepare', 'root_links', 'seed_folder')
