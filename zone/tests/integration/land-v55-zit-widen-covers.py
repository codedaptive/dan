"""G4 widens with check covers, while repository setup keeps zone paths narrow."""
import importlib
import os
import shutil
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_zit_widen_covers", run=None)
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


def test_zit_widen_covers(ccwuji_sandbox, tmp_path, monkeypatch):
    if cl.find_tool("ccjin")[0] is None:
        pytest.skip("ccjin not found")
    _, command, ccwuji, make_repo = ccwuji_sandbox
    monkeypatch.setattr(cl.codeteam_jj, "CCWUJI", shutil.which("ccwuji"))
    repo = make_repo("Test", ["app"], ["integration", "zone/app"])
    monkeypatch.chdir(repo)
    (repo / "shared").mkdir()
    (repo / "shared/s.txt").write_text("shared\n")
    (repo / "jin.toml").write_text('[[check]]\nid = "unit"\nkind = "command"\nlevel = "unit"\n'
                                   'run = "true"\ncovers = ["app", "shared"]\n')
    command(repo, "git", "add", "shared/s.txt", "jin.toml")
    command(repo, "git", "commit", "-m", "add check and shared file")
    command(repo, "git", "update-ref", "refs/heads/zone/app", "HEAD")
    ccwuji(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
           "--zone", "app=app,validation/jin", "--root-file", "jin.toml", "--require-none", "--actor", "codeteam-land")
    root = tmp_path / "team"
    (root / "zwt").mkdir(parents=True)
    folder = root / "zwt/app"
    ccwuji(repo, "folder", "zone", "app", str(folder), "--actor", "codeteam-land")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{root}"\n'
                        '[land]\nhistory = "ccwuji"\nv55 = true\nroot_files = ["jin.toml"]\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    team = cl.Team(manifest)
    seen = []

    def run_checks(team, checked_folder, zone):
        seen.append((checked_folder / "shared/s.txt").exists())
        return 0

    monkeypatch.setattr(cl, "ccjin_zit", run_checks)
    cl.cmd_zit(team, SimpleNamespace(zone="app"))

    assert seen == [True]
    assert not (folder / "shared/s.txt").exists()


def test_init_zone_paths_no_covers(tmp_path, monkeypatch):
    team, _ = _team(tmp_path, monkeypatch, True)
    setup_repo = Mock()
    monkeypatch.setattr(cl.codeteam_jj, "setup_repo", setup_repo)

    cl.ensure_ccwuji_repo(team)

    assert setup_repo.call_args.kwargs["zones"]["app"] == ["app"]
    cl.ccjin_answer.assert_not_called()
