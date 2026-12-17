# codechi:test zit
"""Repository setup keeps zone paths narrow: init is given no check covers."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.folders.setup import ensure_ccwuji_repo
from dan.testing.landing_folders import folder_case
from dan.landing.folders import setup as folders_setup
from dan.testing.landing_jobs import isolate


def test_init_zone_paths_no_covers(tmp_path):
    repo = tmp_path / "repo"
    team = SimpleNamespace(repo=repo, dir=tmp_path, m={}, integration="integration", zones={"app": ["app"]},
                           c=lambda key, default: ["jin.toml"] if key == "root_files" else default)
    ports = folder_case(repo, lane_rec=lambda *args: {"path": "app"}, git=Mock(return_value=SimpleNamespace(returncode=0)),
                        build_dirs=lambda repo: [], save_record=Mock(), now=lambda: "now", v55_zones=lambda team: ["app"],
                        ccjin_answer=Mock(), find_tool=lambda tool: ("ccjin", None))
    ports.history.file_list = Mock(return_value=["app/a.py", "scripts/interface/i.sh", "other/o.py"])
    ports.history.setup_repo = Mock()
    ensure_ccwuji_repo(ports, team)
    assert ports.history.setup_repo.call_args.kwargs["zones"]["app"] == ["app"]
    ports.ccjin_answer.assert_not_called()


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, folders_setup, 'git', 'now', 'save_record')
