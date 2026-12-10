"""G4 widens the zone folder by its checks' covers for the run and narrows it after."""
import importlib
import os
import shutil
from types import SimpleNamespace

import pytest


setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_zit_widen_covers", run=None)
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")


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

