"""G4 widens with check covers, while repository setup keeps zone paths narrow."""
import importlib
import os
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_zit_widen_covers")
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")


def _team(tmp_path, monkeypatch, ccjin):
    repo = tmp_path / "repo"
    repo.mkdir()
    folder = tmp_path / "zone"
    folder.mkdir()
    team = SimpleNamespace(repo=repo, dir=tmp_path, m={}, integration="integration", zones={"app": ["app"]},
                           c=lambda key, default: default, log=Mock())
    monkeypatch.setattr(cl, "runs_ccjin", Mock(return_value=ccjin))
    monkeypatch.setattr(cl, "lane_deps", Mock(return_value=[]))
    monkeypatch.setattr(cl, "lane_rec", Mock(return_value={"path": "app"}))
    monkeypatch.setattr(cl.codeteam_jj, "file_list", Mock(return_value=[
        "app/a.py", "scripts/interface/i.sh", "other/o.py"]))
    monkeypatch.setattr(cl, "git", Mock(return_value=SimpleNamespace(returncode=0, stdout="tip\n")))
    monkeypatch.setattr(cl, "find_tool", Mock(return_value=("ccjin", None)))
    monkeypatch.setattr(cl, "ccjin_answer", Mock(return_value=[
        {"id": "unit", "covers": ["app", "scripts/interface/"]},
        {"id": "other", "covers": ["other"]}, {"id": "all", "covers": []}]))
    return team, folder


@pytest.mark.parametrize("ccjin,expected", [
    (True, ["app", "scripts/interface"]),
    (False, ["app"]),
], ids=["ccjin", "non-ccjin"])
def test_zit_widen_covers(tmp_path, monkeypatch, ccjin, expected):
    team, folder = _team(tmp_path, monkeypatch, ccjin)
    monkeypatch.setattr(cl, "require_v55", Mock())
    monkeypatch.setattr(cl, "existing_zone_folder", Mock(return_value=folder))
    monkeypatch.setattr(cl, "zone_set", Mock())
    monkeypatch.setattr(cl, "remove_joined", Mock())
    monkeypatch.setattr(cl, "ccjin_zit", Mock(return_value=0))
    monkeypatch.setattr(cl, "zit_passes", Mock(return_value=True))
    monkeypatch.setattr(cl, "receipt_files", Mock(return_value={}))
    monkeypatch.setattr(cl.codeteam_jj, "_git", Mock(side_effect=lambda args, *_: SimpleNamespace(
        stdout="tip\n" if args[0] == "rev-parse" else "")))
    monkeypatch.setattr(cl.codeteam_jj, "zit_lock", Mock(return_value=nullcontext()))
    widen = Mock()
    monkeypatch.setattr(cl.codeteam_jj, "widen_folder", widen)
    monkeypatch.setattr(cl.codeteam_jj, "put_folder_on", Mock())

    cl.cmd_zit(team, SimpleNamespace(zone="app"))

    assert widen.call_args.args == (folder, expected)
    if ccjin:
        cl.ccjin_answer.assert_called_once_with("ccjin", ["checks", "--json"], folder, dict(os.environ))
    else:
        cl.ccjin_answer.assert_not_called()


def test_init_zone_paths_no_covers(tmp_path, monkeypatch):
    team, _ = _team(tmp_path, monkeypatch, True)
    setup_repo = Mock()
    monkeypatch.setattr(cl.codeteam_jj, "setup_repo", setup_repo)

    cl.ensure_ccwuji_repo(team)

    assert setup_repo.call_args.kwargs["zones"]["app"] == ["app"]
    cl.ccjin_answer.assert_not_called()
