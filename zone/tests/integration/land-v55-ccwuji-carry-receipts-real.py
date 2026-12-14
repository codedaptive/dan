"""Join unsaved ccjin receipts through the installed ccwuji."""
import importlib
import json
import os
import shutil
from types import SimpleNamespace

import pytest


cl = importlib.import_module("land-v55-setup").load_entry("cl_ccwuji_carry_receipts_real", run=None)
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")


@pytest.mark.parametrize("root_record", [False, True], ids=["receipt", "root-record"])
def test_join_carries_receipts(ccwuji_sandbox, tmp_path, monkeypatch, capsys, root_record):
    _, command, ccwuji, make_repo = ccwuji_sandbox
    binary = shutil.which("ccwuji")
    monkeypatch.setattr(cl.codeteam_jj.wuji, "binary", binary)
    repo = make_repo("Test", ["app"], ["integration", "zone/app"])
    monkeypatch.chdir(repo)
    (repo / "validation/jin").mkdir(parents=True)
    (repo / "validation/jin/old.json").write_text("old receipt\n")
    (repo / "jin.toml").write_text("")
    command(repo, "git", "add", "validation/jin/old.json", "jin.toml")
    command(repo, "git", "commit", "-m", "seed receipts")
    command(repo, "git", "update-ref", "refs/heads/zone/app", command(repo, "git", "rev-parse", "HEAD"))
    ccwuji(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
           "--zone", "app=app,validation/jin", "--root-file", "jin.toml", "--require-none", "--actor", "codeteam-land")
    root = tmp_path / "team"
    tree = root / "wo/app/w"
    tree.parent.mkdir(parents=True)
    ccwuji(repo, "folder", "request", "app", "w", str(tree), "--paths", "app", "validation/jin", "--actor", "codeteam-land")
    (tree / "app/file").write_text("own work\n")
    ccwuji(tree, "save", "own work")
    (tree / "validation/jin/old.json").write_text("modified receipt\n")
    (tree / "validation/jin/new.json").write_text("new receipt\n")
    if root_record:
        (tree / ".test-record-unit.json").write_text("record\n")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{root}"\n'
                        '[land]\nhistory = "ccwuji"\nv55 = true\nroot_files = ["jin.toml"]\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    team = cl.Team(manifest)
    team.wo_file("w").write_text(json.dumps({"wo": "w", "zone": "app", "tree": str(tree),
                                            "workspace": "w", "bookmark": "zone/app",
                                            "paths": ["app", "validation/jin"]}))
    checks = team.dir / "checks"
    checks.mkdir()
    (checks / "w.jsonl").write_text(json.dumps({"tree": command(tree, "git", "rev-parse", "HEAD^{tree}"),
        "own_diff": "a" * 64, "exit": 0, "commit": command(tree, "git", "rev-parse", "HEAD"),
        "time": "2026-01-01T00:00:00Z"}) + "\n")
    if root_record:
        with pytest.raises(SystemExit):
            cl.cmd_join(team, SimpleNamespace(wo="w"))
        assert f"join w: uncommitted changes in {tree}" in capsys.readouterr().err
        assert (tree / ".test-record-unit.json").read_text() == "record\n"
        assert command(repo, "git", "show", "zone/app:app/file") == "app"
        return
    cl.cmd_join(team, SimpleNamespace(wo="w"))
    assert "joined w: zone/app" in capsys.readouterr().out
    assert command(repo, "git", "show", "zone/app:validation/jin/new.json") == "new receipt"
    assert command(repo, "git", "show", "zone/app:validation/jin/old.json") == "modified receipt"
    assert command(repo, "git", "show", "zone/app:app/file") == "own work"
