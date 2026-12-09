"""folder-widen on a real ccwuji request folder skips a cut path its HEAD commit lacks and adds the rest (--check
lists them), and skips the paths the cone folder already checks out, so with no uncovered path it widens nothing (--check
finds nothing missing)."""
import importlib
import json
import os
from pathlib import Path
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


@pytest.mark.parametrize("check", [True, False], ids=["check", "widen"])
def test_folder_widen_cone_already_contains_files(ccwuji_sandbox, tmp_path, monkeypatch, capsys, check):
    _, command, ccwuji, make_repo = ccwuji_sandbox
    monkeypatch.setattr(cl.codeteam_jj, "CCWUJI", shutil.which("ccwuji"))
    repo = make_repo("Test", ("app",), ())
    (repo / "README").write_text("root file\n")
    (repo / "app/notes.md").write_text("nested file\n")
    command(repo, "git", "add", "README", "app/notes.md")
    command(repo, "git", "commit", "-m", "add target files")
    command(repo, "git", "update-ref", "refs/heads/integration", "HEAD")
    command(repo, "git", "update-ref", "refs/heads/zone/app", "HEAD")
    ccwuji(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
           "--zone", "app=app", "--require-none", "--actor", "codeteam-land")
    ccwuji(repo, "folder", "zone", "app", str(tmp_path / "zone"), "--actor", "codeteam-land")
    folder = tmp_path / "request"
    ccwuji(repo, "folder", "request", "app", "w", str(folder), "--paths", "app", "--actor", "codeteam-land")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\n'
                        '[land]\nhistory = "ccwuji"\nv55 = true\nroot_files = ["README"]\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    team = cl.Team(manifest)
    team.save_wo({"wo": "w", "zone": "app", "tree": str(folder), "workspace": "w",
                  "cut_paths": ["app", "app/notes.md"], "paths": ["app", "app/notes.md"]})
    record = folder / Path(command(folder, "git", "rev-parse", "--git-dir")) / "wuji-folder.json"
    assert json.loads(record.read_text())["needed_paths"] == []
    assert command(folder, "git", "sparse-checkout", "list").splitlines() == ["app"]
    assert (folder / "README").read_text() == "root file\n"
    assert (folder / "app/notes.md").read_text() == "nested file\n"

    exit_code = None
    try:
        cl.cmd_folder_widen(team, SimpleNamespace(wo="w", tree=str(folder), check=check))
    except SystemExit as exc:
        exit_code = exc.code
    output = capsys.readouterr()
    assert exit_code is None or exit_code == 0, f"folder-widen exited {exit_code}: {output.out}\n{output.err}"
    if check:
        assert "nothing missing" in output.out
    assert json.loads(record.read_text())["needed_paths"] == []
    assert command(folder, "git", "sparse-checkout", "list").splitlines() == ["app"]
