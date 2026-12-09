"""folder-widen on a real ccwuji request folder skips a cut path its HEAD commit lacks and adds the rest
(--check lists them)."""
import importlib
import os
import shutil
from types import SimpleNamespace

import pytest


setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_folder_widen_ccwuji_real", run=None)
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")


@pytest.mark.parametrize("gone,existing,check,exit_want,sparse", [
    ("gone", "other", False, None, ["app", "other"]),
    ("gone", "other", True, 1, ["app"]),
], ids=["missing-literal", "check-lists-existing-only"])
def test_folder_widen_skips_gone_literal(ccwuji_sandbox, tmp_path, monkeypatch, capsys, gone, existing, check,
                                         exit_want, sparse):
    _, command, ccwuji, make_repo = ccwuji_sandbox
    monkeypatch.setattr(cl.codeteam_jj, "CCWUJI", shutil.which("ccwuji"))
    repo = make_repo("Test", ("app", "other"), ("integration", "zone/app"))
    ccwuji(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
           "--zone", "app=app", "--require-none", "--actor", "codeteam-land")
    ccwuji(repo, "folder", "zone", "app", str(tmp_path / "zone"), "--actor", "codeteam-land")
    folder = tmp_path / "request"
    ccwuji(repo, "folder", "request", "app", "w", str(folder), "--paths", "app", "--actor", "codeteam-land")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\n'
                        '[land]\nhistory = "ccwuji"\nv55 = true\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    team = cl.Team(manifest)
    team.save_wo({"wo": "w", "zone": "app", "tree": str(folder), "workspace": "w",
                  "cut_paths": ["app", gone, existing], "paths": ["app", gone, existing]})
    assert command(folder, "git", "sparse-checkout", "list").splitlines() == ["app"]
    assert command(folder, "git", "ls-tree", "--name-only", "HEAD", gone) == ""
    assert command(folder, "git", "ls-tree", "--name-only", "HEAD", existing) == "other"

    exit_code = None
    try:
        cl.cmd_folder_widen(team, SimpleNamespace(wo="w", tree=str(folder), check=check))
    except SystemExit as exc:
        exit_code = exc.code
    output = capsys.readouterr()
    assert exit_code == exit_want, f"folder-widen exited {exit_code}: {output.out}\n{output.err}"
    assert command(folder, "git", "sparse-checkout", "list").splitlines() == sparse
    if check:
        missing = output.out.split("paths missing: ", 1)[1].strip().split(", ")
        assert existing in missing and gone not in missing
    else:
        assert (folder / "other/file").read_text() == "other"
