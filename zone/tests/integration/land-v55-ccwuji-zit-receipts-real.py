"""G4 receipts through the installed ccwuji in a scratch repository."""
import importlib
import json
import os
import shutil
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_ccwuji_zit_receipts_real", run=None)
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")


def test_zit_ccwuji_receipts_real(ccwuji_sandbox, tmp_path, monkeypatch, capsys):
    _, command, ccwuji, make_repo = ccwuji_sandbox
    monkeypatch.setattr(cl.codeteam_jj, "CCWUJI", shutil.which("ccwuji"))
    repo = make_repo("Test", ["app"], ["integration", "zone/app"])
    monkeypatch.chdir(repo)
    receipts = repo / "validation/jin"
    receipts.mkdir(parents=True)
    (receipts / "old.json").write_text("old receipt\n")
    (repo / "jin.toml").write_text("")
    command(repo, "git", "add", "validation/jin/old.json", "jin.toml")
    command(repo, "git", "commit", "-m", "seed receipts")
    old = command(repo, "git", "rev-parse", "HEAD")
    command(repo, "git", "update-ref", "refs/heads/zone/app", old)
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

    def run_checks(team, checked_folder, zone):
        assert checked_folder == folder and zone == "app"
        (folder / "validation/jin/old.json").unlink()
        (folder / "validation/jin/new.json").write_text("new receipt\n")
        (folder / "app/file").write_text("outside\n")
        return 0

    monkeypatch.setattr(cl, "ccjin_zit", run_checks)
    monkeypatch.setattr(cl.codeteam_jj, "_jj", Mock(side_effect=AssertionError("jj must not run")))
    exit_code = 0
    try:
        cl.cmd_zit(team, SimpleNamespace(zone="app"))
    except SystemExit as error:
        exit_code = error.code
    assert exit_code == 0
    new = command(repo, "git", "rev-parse", "zone/app")
    assert new != old
    assert command(repo, "git", "rev-parse", f"{new}^") == old
    assert command(repo, "git", "log", "-1", "--format=%s", new) == "receipts: G4"
    assert command(repo, "git", "diff", "--name-status", old, new).splitlines() == [
        "A\tvalidation/jin/new.json", "D\tvalidation/jin/old.json"]
    assert command(repo, "git", "show", f"{new}:validation/jin/new.json") == "new receipt"
    row = json.loads((team.dir / "landed.log").read_text().splitlines()[-1])
    assert (row["zit"], row["commit"], row["ccjin"], row["receipts"]) == ("zone/app", old, 0, new)
    assert "app/file" in row["left_out"]
    out = capsys.readouterr().out
    assert f"zit app: receipts: G4 {new}" in out and "zit app: PASS" in out
    cl.codeteam_jj._jj.assert_not_called()
