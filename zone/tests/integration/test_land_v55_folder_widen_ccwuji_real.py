"""folder-widen on a real ccwuji request folder skips a cut path its HEAD commit lacks and adds the rest (--check
lists them), and skips the paths the cone folder already checks out, so with no uncovered path it widens nothing (--check
finds nothing missing)."""
import importlib
import json
import os
from pathlib import Path
import shutil
import socket
import threading
import time
from types import SimpleNamespace

import pytest


setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_folder_widen_ccwuji_real", run=None)
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")


@pytest.mark.parametrize("gone,existing,check,exit_want,sparse,locked", [
    ("gone", "other", False, None, ["app", "other"], False),
    ("gone", "other", True, 1, ["app"], False),
    ("gone", "other", False, None, ["app", "other"], True),
], ids=["missing-literal", "check-lists-existing-only", "folders-lock"])
def test_folder_widen_skips_gone_literal(ccwuji_sandbox, tmp_path, monkeypatch, capsys, gone, existing, check,
                                         exit_want, sparse, locked):
    _, command, ccwuji, make_repo = ccwuji_sandbox
    monkeypatch.setattr(cl.codeteam_jj.wuji, "binary", shutil.which("ccwuji"))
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

    if locked:
        marker = tmp_path / "holder"
        marker.write_text(f"pid={os.getpid()}\nhost={socket.gethostname()}\nkey=test\nsince={int(time.time())}\n")
        lock = repo / ".git/wuji/locks/folders.lock"
        os.link(marker, lock)
        timer = threading.Timer(3, lock.unlink)
        timer.start()
    exit_code = None
    try:
        try:
            cl.cmd_folder_widen(team, SimpleNamespace(wo="w", tree=str(folder), check=check))
        except SystemExit as exc:
            exit_code = exc.code
    finally:
        if locked:
            timer.join()
            lock.unlink(missing_ok=True)
    output = capsys.readouterr()
    assert exit_code == exit_want, f"folder-widen exited {exit_code}: {output.out}\n{output.err}"
    if locked:
        lines = output.err.splitlines()
        assert len(lines) == 1 and lines[0].startswith("folder-widen w: waiting for ccwuji's lock:") and "folders.lock" in lines[0]
    assert command(folder, "git", "sparse-checkout", "list").splitlines() == sparse
    if check:
        missing = output.out.split("paths missing: ", 1)[1].strip().split(", ")
        assert existing in missing and gone not in missing
    else:
        assert (folder / "other/file").read_text() == "other"


def test_folder_widen_ccjin_covers(ccwuji_sandbox, tmp_path, monkeypatch):
    if cl.find_tool("ccjin")[0] is None:
        pytest.skip("ccjin not found")
    _, command, ccwuji, make_repo = ccwuji_sandbox
    monkeypatch.setattr(cl.codeteam_jj.wuji, "binary", shutil.which("ccwuji"))
    repo = make_repo("Test", ("app",), ())
    for name in ("tests/unit/x.py", "scripts/interface/i.sh"):
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("pass\n")
    (repo / "jin.toml").write_text('[[check]]\nid = "unit"\nkind = "command"\nlevel = "unit"\n'
                                   'run = "true"\ncovers = ["scripts/interface", "tests/unit"]\n')
    command(repo, "git", "add", ".")
    command(repo, "git", "commit", "-m", "add checks and files")
    for branch in ("integration", "zone/app"):
        command(repo, "git", "branch", branch)
    ccwuji(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
           "--zone", "app=tests/unit,scripts/interface", "--root-file", "jin.toml", "--require-none",
           "--actor", "codeteam-land")
    ccwuji(repo, "folder", "zone", "app", str(tmp_path / "zone"), "--actor", "codeteam-land")
    folder = tmp_path / "request"
    ccwuji(repo, "folder", "request", "app", "w", str(folder), "--paths", "tests/unit/x.py",
           "--actor", "codeteam-land")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\n'
                        '[land]\nhistory = "ccwuji"\nv55 = true\nroot_files = ["jin.toml"]\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n')
    team = cl.Team(manifest)
    team.save_wo({"wo": "w", "zone": "app", "tree": str(folder), "workspace": "w",
                  "cut_paths": ["tests/unit/x.py"], "paths": ["tests/unit/x.py"]})
    cl.cmd_folder_widen(team, SimpleNamespace(wo="w", tree=str(folder), check=False))
    assert "scripts/interface" in command(folder, "git", "sparse-checkout", "list").splitlines()
    assert (folder / "scripts/interface/i.sh").read_text() == "pass\n"


# cut: the paths the request was cut with (land's record holds the same); a covered path the record lacks (a root file
# added after the cut) is still needed once, so ccwuji's save accepts an edit to it.
@pytest.mark.parametrize("cut,check,exit_want,needed", [
    (["app", "app/notes.md", "README"], True, None, []),
    (["app", "app/notes.md", "README"], False, None, []),
    (["app", "app/notes.md"], True, 1, []),
    (["app", "app/notes.md"], False, None, ["README"]),
], ids=["check", "widen", "check-unrecorded-root-file", "widen-unrecorded-root-file"])
def test_folder_widen_cone_already_contains_files(ccwuji_sandbox, tmp_path, monkeypatch, capsys, cut, check,
                                                  exit_want, needed):
    _, command, ccwuji, make_repo = ccwuji_sandbox
    monkeypatch.setattr(cl.codeteam_jj.wuji, "binary", shutil.which("ccwuji"))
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
    ccwuji(repo, "folder", "request", "app", "w", str(folder), "--paths", *cut, "--actor", "codeteam-land")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\n'
                        '[land]\nhistory = "ccwuji"\nv55 = true\nroot_files = ["README"]\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    team = cl.Team(manifest)
    team.save_wo({"wo": "w", "zone": "app", "tree": str(folder), "workspace": "w",
                  "cut_paths": ["app", "app/notes.md"], "paths": cut})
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
    assert exit_code == exit_want, f"folder-widen exited {exit_code}: {output.out}\n{output.err}"
    if check:
        assert output.out == ("w: paths missing: README\n" if exit_want else "w: nothing missing: checked 3 paths\n")
    assert json.loads(record.read_text())["needed_paths"] == needed
    assert command(folder, "git", "sparse-checkout", "list").splitlines() == ["app"]
