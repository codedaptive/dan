"""Land's ccwuji contracts against real git and ccwuji: repository setup and the zone cones it gives, the zone
folder's add lock and a folder's last activity read from git history."""
import importlib
import json
import os
import shutil
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


cl = importlib.import_module("land-v55-setup").load_entry("cl_ccwuji_layer", run=None)
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")
# Newest ccwuji that still has the Wuji gaps 10 and 11 the rows below name; the rows skip on it and older.
LAST_REFUSING_CCWUJI = (0, 8, 0)


@pytest.mark.parametrize("zone,ccjin,empty,expected,absent,gap", [
    ("app", True, False, ["app/file", "app/jin.toml", "jin.toml", "root.ini"], ["lib/file"], None),
    ("orc", True, False, ["app/file", "lib/file"], [], 'Wuji gap 10: folder zone refuses "."'),
    ("lib", False, True, ["root.ini", "shared.ini"], ["app/file", "lib/file"],
     "Wuji gap 11: init refuses an empty path list"),
], ids=["ccjin-app-cone", "orc-whole-tree", "empty-zone-root-files"])
def test_ensure_jj_repo_ccwuji_real(ccwuji_sandbox, tmp_path, monkeypatch, zone, ccjin, empty, expected, absent, gap):
    cfg, command, _, make_repo = ccwuji_sandbox
    ccwuji = shutil.which("ccwuji")
    monkeypatch.setattr(cl.codeteam_jj, "CCWUJI", ccwuji)
    version = json.loads(command(tmp_path, ccwuji, "--version", "--json"))["version"]
    if gap and tuple(map(int, version.split("-")[0].split(".")[:3])) <= LAST_REFUSING_CCWUJI:
        pytest.skip(gap)
    repo = make_repo("Test", ["app", "lib"], [])
    root_files = ["jin.toml", "root.ini"] if ccjin else ["root.ini", "shared.ini"]
    for path in [*root_files, "app/jin.toml"]:
        (repo / path).write_text(path + "\n")
    command(repo, "git", "add", ".")
    command(repo, "git", "commit", "-m", "add root and lane files")
    for branch in ["integration", "zone/app", "zone/lib", "zone/orc"]:
        command(repo, "git", "branch", branch)
    land = tmp_path / "land"
    land.mkdir()
    team = SimpleNamespace(repo=repo, root=tmp_path / "team", dir=land, integration="integration",
                           zones={"app": ["app"], "lib": root_files if empty else ["lib"]},
                           m={"base": "main", "lanes": [{"name": "app", "path": "app"},
                                                          {"name": "lib", "path": "lib"}]},
                           c=lambda key, default: root_files if key == "root_files" else default)

    cl.ensure_jj_repo(team, cfg)
    folder = tmp_path / "folder"
    cl.codeteam_jj.add_zone_folder(repo, folder, f"zwt-{zone}", f"zone/{zone}", [], config=cfg)

    assert all((folder / path).is_file() for path in expected)
    assert all(not (folder / path).exists() for path in absent)


@pytest.mark.parametrize("dirty", [False, True], ids=["clean", "unsaved-edit"])
def test_ensure_jj_repo_migrates_folders(ccwuji_sandbox, tmp_path, monkeypatch, dirty):
    cfg, command, _, make_repo = ccwuji_sandbox
    monkeypatch.setattr(cl.codeteam_jj, "CCWUJI", shutil.which("ccwuji"))
    repo = make_repo("Test", ["app", "lib"], ["integration", "zone/app", "zone/lib"])
    command(repo, "git", "config", "user.name", "Test")
    command(repo, "git", "config", "user.email", "test@example.invalid")
    command(repo, cl.codeteam_jj.JJ, "git", "init", "--colocate")
    root = tmp_path / "team"
    (root / "zwt").mkdir(parents=True)
    land = root / "land"
    land.mkdir()
    folders = [root / "zwt" / "app", root / "zwt" / "lib", root / "jj-integration"]
    names = ["zwt-app", "zwt-lib", "jj-integration"]
    for folder, name in zip(folders, names):
        command(repo, cl.codeteam_jj.JJ, "workspace", "add", str(folder), "--name", name)
    team = SimpleNamespace(repo=repo, root=root, dir=land, integration="integration",
                           zones={"app": ["app"], "lib": ["lib"]},
                           m={"base": "main", "lanes": [{"name": "app", "path": "app"},
                                                          {"name": "lib", "path": "lib"}]},
                           c=lambda key, default: False if key == "seed_index" else default)
    marker = land / "ccwuji-setup.json"
    if dirty:
        edit = folders[1] / "unsaved"
        edit.write_text("unsaved work\n")
        with pytest.raises(cl.codeteam_jj.JjError) as caught:
            cl.ensure_jj_repo(team, cfg)
        assert str(folders[1]) in str(caught.value)
        assert all((folder / ".jj").exists() for folder in folders)
        assert edit.read_text() == "unsaved work\n"
        assert not marker.exists()
    else:
        cl.ensure_jj_repo(team, cfg)
        assert all(not (folder / ".jj").exists() for folder in folders)
        assert (folders[0] / "app/file").is_file()
        assert (folders[1] / "lib/file").is_file()
        for folder, branch in zip(folders, ["zone/app", "zone/lib", "integration"]):
            assert command(folder, "git", "rev-parse", "--abbrev-ref", "HEAD") == branch
        workspaces = command(repo, cl.codeteam_jj.JJ, "workspace", "list")
        assert all(f"{name}:" not in workspaces for name in names)
        assert marker.is_file()


def test_ensure_zone_folder_ccwuji(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-b", "main", str(repo)], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=Test", "-c", "user.email=test@local",
                    "commit", "--allow-empty", "-m", "initial"], check=True, capture_output=True)
    land = tmp_path / "land"
    land.mkdir()
    team = SimpleNamespace(repo=repo, root=tmp_path / "team", dir=land, m={"base": "main"},
                           zones={"app": ["app"]}, c=lambda key, default: False if key == "seed_index" else default)
    monkeypatch.setattr(cl.codeteam_jj, "history", Mock(return_value="ccwuji"))
    monkeypatch.setattr(cl.codeteam_jj, "add_zone_folder", Mock(side_effect=lambda repo, folder, *a, **kw: folder.mkdir()))
    monkeypatch.setattr(cl.codeteam_tm, "build_dirs", Mock(return_value=[]))
    monkeypatch.setattr(cl.codeteam_tm, "exclude", Mock())
    result = cl.ensure_zone_folder(team, "app", tmp_path / "config.toml")

    assert result == (team.root / "zwt" / "app", "zone/app")
    assert (repo / ".git" / "codeteam-folder-add.lock").is_file()


def test_folder_last_activity_ccwuji(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-b", "main", str(repo)], check=True, capture_output=True)
    env = dict(os.environ, GIT_AUTHOR_DATE="2000-01-01T00:00:00+0000", GIT_COMMITTER_DATE="2000-01-01T00:00:00+0000")
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=Test", "-c", "user.email=test@local",
                    "commit", "--allow-empty", "-m", "initial"], check=True, capture_output=True, env=env)
    jj = Mock(return_value=SimpleNamespace(stdout="2000000000"))
    monkeypatch.setattr(cl.codeteam_jj, "history", Mock(return_value="ccwuji"))
    monkeypatch.setattr(cl.codeteam_jj, "_jj", jj)

    result = cl.folder_last_activity(repo, tmp_path / "config.toml")

    assert (result, jj.call_count) == (946684800.0, 0)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
