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
    ("partner-outside-own-past-paths", 3),
    ("partner-outside-own-past-paths-unchanged", 0),
    ("partner-outside-stored-fingerprint-differs", 3),
    ("partner-inside", 3),
    ("own-zone", 3),
], ids=["joins-own-commits", "partner-conflicts", "partner-moved-outside-reach",
        "partner-outside-own-past-paths", "partner-outside-own-past-paths-unchanged",
        "partner-outside-stored-fingerprint-differs",
        "partner-moved-inside-reach", "own-zone-moved"])
def test_cmd_join_set_member(ccwuji_sandbox, tmp_path, monkeypatch, capsys, move, expected_exit):
    _, command, ccwuji, make_repo = ccwuji_sandbox
    monkeypatch.setattr(cl.codeteam_jj.wuji, "binary", shutil.which("ccwuji"))
    past_paths = move in ("partner-outside-own-past-paths", "partner-outside-own-past-paths-unchanged")
    content = "".join(f"line {n}\n" for n in range(30)) if past_paths else None
    repo = make_repo("Test", ["app", "web", "shared"], ["integration", "zone/app", "zone/web"], content=content)
    monkeypatch.chdir(repo)
    ccwuji(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
           "--zone", "app=app,shared", "--zone", "web=web,shared", "--require-none", "--actor", "codeteam-land")
    web = tmp_path / "web-zone"
    command(repo, "git", "worktree", "add", str(web), "zone/web")
    (web / "web/file").write_text(
        content.replace("line 10\n", "web work\n") if content is not None else "web work\n")
    command(web, "git", "commit", "-am", "web work")
    root = tmp_path / "team"
    tree = root / "wo/app/w"
    tree.parent.mkdir(parents=True)
    ccwuji(repo, "folder", "request", "app", "w", str(tree), "--paths", "app", "--with", "web",
           "--actor", "codeteam-land")
    (tree / "app/file").write_text("own work\n")
    ccwuji(tree, "save", "own work")
    if past_paths:
        if not (tree / "web/file").exists():
            command(tree, "git", "sparse-checkout", "add", "web")
        lines = (tree / "web/file").read_text().splitlines(keepends=True)
        lines[20] = "own web work\n"
        (tree / "web/file").write_text("".join(lines))
        command(tree, "git", "add", "web/file")
        command(tree, "git", "commit", "-m", "own web work")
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
    if move in ("partner-outside", "partner-outside-own-past-paths", "partner-outside-own-past-paths-unchanged",
                "partner-outside-stored-fingerprint-differs", "partner-inside", "own-zone"):
        path = ("app/from-web" if move == "partner-inside" else
                "web/other" if move == "partner-outside-own-past-paths-unchanged" else "web/file")
        if move == "partner-outside-own-past-paths":
            lines = (web / path).read_text().splitlines(keepends=True)
            lines[0] = "new web work\n"
            (web / path).write_text("".join(lines))
        else:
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
    cl.record_tool_check(team, tree, "w", [], 0)
    checks = team.dir / "checks" / "w.jsonl"
    recorded = json.loads(checks.read_text().splitlines()[-1])
    if move == "partner-outside-stored-fingerprint-differs":
        # This is a passing check of a different own diff.
        with checks.open("a") as file:
            file.write(json.dumps({**recorded, "own_diff": "a" * 64, "exit": 0}) + "\n")
    exit_code = 0
    try:
        cl.cmd_join(team, SimpleNamespace(wo="w"))
    except SystemExit as error:
        exit_code = error.code
    output = capsys.readouterr()
    assert (exit_code if exit_code is not None else 0) == expected_exit, output.out + output.err
    assert command(repo, "git", "rev-parse", "zone/web") == before_web
    if expected_exit == 3:
        assert command(repo, "git", "rev-parse", "zone/app") == before_app
        if move == "partner-outside-own-past-paths":
            assert all("carried_from" not in json.loads(row) for row in checks.read_text().splitlines())
        if move == "conflict":
            assert "web" in output.out + output.err
            assert "shared/file" in output.out + output.err
    else:
        assert command(repo, "git", "show", "zone/app:app/file") == "own work"
        if not past_paths:
            assert command(repo, "git", "show", "zone/app:web/file") == "web"
        if move in ("partner-outside", "partner-outside-own-past-paths-unchanged"):
            carried = json.loads(checks.read_text().splitlines()[-1])
            assert carried.get("carried_from") == recorded["tree"]
            assert carried["exit"] == 0


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
