"""Repository setup keeps zone paths narrow: init is given no check covers."""
import importlib
from types import SimpleNamespace
from unittest.mock import Mock


setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_init_no_covers")


def test_init_zone_paths_no_covers(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    team = SimpleNamespace(repo=repo, dir=tmp_path, m={}, integration="integration", zones={"app": ["app"]},
                           c=lambda key, default: default, log=Mock())
    monkeypatch.setattr(cl, "runs_ccjin", Mock(return_value=True))
    monkeypatch.setattr(cl, "lane_deps", Mock(return_value=[]))
    monkeypatch.setattr(cl, "lane_rec", Mock(return_value={"path": "app"}))
    monkeypatch.setattr(cl.codeteam_jj, "file_list", Mock(return_value=[
        "app/a.py", "scripts/interface/i.sh", "other/o.py"]))
    monkeypatch.setattr(cl, "git", Mock(return_value=SimpleNamespace(returncode=0, stdout="tip\n")))
    monkeypatch.setattr(cl, "find_tool", Mock(return_value=("ccjin", None)))
    monkeypatch.setattr(cl, "ccjin_answer", Mock(return_value=[
        {"id": "unit", "covers": ["app", "scripts/interface/"]},
        {"id": "other", "covers": ["other"]}, {"id": "all", "covers": []}]))
    setup_repo = Mock()
    monkeypatch.setattr(cl.codeteam_jj, "setup_repo", setup_repo)

    cl.ensure_ccwuji_repo(team)

    assert setup_repo.call_args.kwargs["zones"]["app"] == ["app"]
    cl.ccjin_answer.assert_not_called()
