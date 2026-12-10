"""Landing-set joins through the installed ccwuji and real git branches."""
import importlib
import json
import os
import shutil
from types import SimpleNamespace

import pytest


cl = importlib.import_module("land-v55-setup").load_entry("cl_ccwuji_set_join_real", run=None)
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")


@pytest.mark.parametrize("move, expected_exit", [
    ("none", 0),
    ("conflict", 3),
    ("partner-outside", 0),
    ("partner-inside", 3),
    ("own-zone", 3),
], ids=["joins-own-commits", "partner-conflicts", "partner-moved-outside-reach",
        "partner-moved-inside-reach", "own-zone-moved"])
def test_cmd_join_set_member(ccwuji_sandbox, tmp_path, monkeypatch, capsys, move, expected_exit):
    _, command, ccwuji, make_repo = ccwuji_sandbox
    monkeypatch.setattr(cl.codeteam_jj, "CCWUJI", shutil.which("ccwuji"))
    repo = make_repo("Test", ["app", "web", "shared"], ["integration", "zone/app", "zone/web"])
    monkeypatch.chdir(repo)
    ccwuji(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
           "--zone", "app=app,shared", "--zone", "web=web,shared", "--require-none", "--actor", "codeteam-land")
    web = tmp_path / "web-zone"
    command(repo, "git", "worktree", "add", str(web), "zone/web")
    (web / "web/file").write_text("web work\n")
    command(web, "git", "commit", "-am", "web work")
    root = tmp_path / "team"
    tree = root / "wo/app/w"
    tree.parent.mkdir(parents=True)
    ccwuji(repo, "folder", "request", "app", "w", str(tree), "--paths", "app", "--with", "web",
           "--actor", "codeteam-land")
    (tree / "app/file").write_text("own work\n")
    ccwuji(tree, "save", "own work")
    if move in ("conflict", "own-zone"):
        app = tmp_path / "app-zone"
        command(repo, "git", "worktree", "add", str(app), "zone/app")
        if move == "conflict":
            (app / "shared/file").write_text("app version\n")
            command(app, "git", "commit", "-am", "app shared change")
            (web / "shared/file").write_text("web version\n")
            command(web, "git", "commit", "-am", "web shared change")
        else:
            (app / "app/other").write_text("other app work\n")
            command(app, "git", "add", "app/other")
            command(app, "git", "commit", "-m", "other app work")
    # own-zone also moves the partner outside the reach, so only the zone's own move keeps the pass from standing.
    if move in ("partner-outside", "partner-inside", "own-zone"):
        path = "app/from-web" if move == "partner-inside" else "web/file"
        (web / path).write_text("new web work\n")
        command(web, "git", "add", path)
        command(web, "git", "commit", "-m", "new web work")
    before_app = command(repo, "git", "rev-parse", "zone/app")
    before_web = command(repo, "git", "rev-parse", "zone/web")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{root}"\n'
                        '[land]\nhistory = "ccwuji"\nv55 = true\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n'
                        '[[lanes]]\nname = "web"\npath = "web"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    team = cl.Team(manifest)
    (team.dir / cl.SETS_FILE).write_text(json.dumps({"bundle": {"members": [
        {"zone": "app", "wo": "w"}, {"zone": "web", "wo": "w2"}], "partners": []}}))
    team.wo_file("w").write_text(json.dumps({"wo": "w", "zone": "app", "tree": str(tree),
                                            "workspace": "w", "bookmark": "zone/app", "paths": ["app"],
                                            "v55_set": "bundle"}))
    checks = team.dir / "checks"
    checks.mkdir()
    (checks / "w.jsonl").write_text(json.dumps({"tree": command(tree, "git", "rev-parse", "HEAD^{tree}"),
        "own_diff": "a" * 64, "exit": 0, "commit": command(tree, "git", "rev-parse", "HEAD"),
        "time": "2026-01-01T00:00:00Z"}) + "\n")
    exit_code = 0
    try:
        cl.cmd_join(team, SimpleNamespace(wo="w"))
    except SystemExit as error:
        exit_code = error.code
    output = capsys.readouterr()
    assert (exit_code if exit_code is not None else 0) == expected_exit
    assert command(repo, "git", "rev-parse", "zone/web") == before_web
    if expected_exit == 3:
        assert command(repo, "git", "rev-parse", "zone/app") == before_app
        if move == "conflict":
            assert "web" in output.out + output.err
            assert "shared/file" in output.out + output.err
    else:
        assert command(repo, "git", "show", "zone/app:app/file") == "own work"
        assert command(repo, "git", "show", "zone/app:web/file") == "web"


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
