"""Join boundary and ended-folder history reads in plain git worktrees."""
import importlib
import json
import os
import shutil
from types import SimpleNamespace

import pytest


setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_ccwuji_join_real", run=None)
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")


@pytest.mark.parametrize("zone_state,extra,expected", [
    ("separate", {}, "zone"),
    ("own", {"joined": "2026-01-01T00:00:00+00:00"}, "boundary"),
    ("after-own", {"joined": "2026-01-01T00:00:00+00:00"}, "boundary"),
    ("own", {}, "zone"),
], ids=["own-not-on-zone", "own-on-zone", "zone-after-own", "zone-in-history-unjoined"])
def test_zone_boundary_ccwuji(ccwuji_sandbox, tmp_path, zone_state, extra, expected):
    _, command, _, make_repo = ccwuji_sandbox
    repo = make_repo("Test", ["app"], ["zone/app"])
    boundary = command(repo, "git", "rev-parse", "zone/app")
    tree = tmp_path / "request"
    command(repo, "git", "worktree", "add", "-b", "request", str(tree), "zone/app")
    (tree / "app/file").write_text("own work\n")
    command(tree, "git", "commit", "-am", "own work")
    if zone_state != "separate":
        command(repo, "git", "update-ref", "refs/heads/zone/app", command(tree, "git", "rev-parse", "HEAD"))
        if zone_state == "after-own":
            command(repo, "git", "checkout", "zone/app")
            command(repo, "git", "commit", "--allow-empty", "-m", "later zone work")
    else:
        command(repo, "git", "commit", "--allow-empty", "-m", "zone work")
        command(repo, "git", "update-ref", "refs/heads/zone/app", command(repo, "git", "rev-parse", "HEAD"))
    zone = command(repo, "git", "rev-parse", "zone/app")
    rec = {"tree": str(tree), "zone_boundary": boundary, **extra}
    actual = cl.zone_boundary(rec, zone)

    assert actual == {"zone": zone, "boundary": boundary}[expected]


@pytest.mark.parametrize("record,expected", [
    ("none", 3), ("other-tree", 3), ("newest-fails", 3),
    ("passing", 0), ("comment-only", 0), ("comment-no-record", 3), ("security", 0),
], ids=["no-record", "other-tree", "newest-fails", "passing", "comment-only", "comment-no-record", "security"])
def test_cmd_join_tool_check_gate(ccwuji_sandbox, tmp_path, monkeypatch, capsys, record, expected):
    _, command, ccwuji, make_repo = ccwuji_sandbox
    monkeypatch.setattr(cl.codeteam_jj.wuji, "binary", shutil.which("ccwuji"))
    repo = make_repo("Test", ["app"], ["integration", "zone/app"])
    ccwuji(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
           "--zone", "app=app", "--require-none", "--actor", "codeteam-land")
    root = tmp_path / "team"
    tree = root / "wo/app/w"
    tree.parent.mkdir(parents=True)
    ccwuji(repo, "folder", "request", "app", "w", str(tree), "--paths", "app", "--actor", "codeteam-land")
    path = tree / ("app/note.py" if record.startswith("comment") else "app/file")
    path.write_text("# comment only\n" if record.startswith("comment") else "own work\n")
    ccwuji(tree, "save", "own work")
    commit = command(tree, "git", "rev-parse", "HEAD")
    head_tree = command(tree, "git", "rev-parse", "HEAD^{tree}")
    zone = command(repo, "git", "rev-parse", "zone/app")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{root}"\n'
                        '[land]\nhistory = "ccwuji"\nv55 = true\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    team = cl.Team(manifest)
    team.wo_file("w").write_text(json.dumps({"wo": "w", "zone": "app", "tree": str(tree),
                                             "workspace": "w", "bookmark": "zone/app", "paths": ["app"]}))
    if record in ("security", "comment-only", "passing"):
        code = 4 if record == "security" else 0
        finding = ([{"severity": "error", "path": "app/file", "line": 1, "rule": "s1",
                     "what": "secret", "kind": "security"}] if code else [])
        script = tmp_path / "check"
        script.write_text(f"#!/bin/sh\nprintf '%s\\n' '{json.dumps({'exit': code, 'findings': finding})}'\nexit {code}\n")
        script.chmod(0o755)
        team.cfg["check_command"] = [str(script)]
        monkeypatch.chdir(tree)
        with pytest.raises(SystemExit) as checked:
            cl.cmd_tool_check(team, SimpleNamespace(wo="w", paths=[]))
        assert checked.value.code == 0
        check_file = team.dir / "checks/w.jsonl"
        assert check_file.exists()
        assert json.loads(check_file.read_text().splitlines()[-1])["exit"] == 0
    elif record not in ("none", "comment-no-record"):
        checks = team.dir / "checks"
        checks.mkdir()
        row = {"tree": "other" if record == "other-tree" else head_tree, "own_diff": "a" * 64,
               "exit": 0, "commit": commit, "time": "2026-01-01T00:00:00Z"}
        rows = [row, {**row, "exit": 1}] if record == "newest-fails" else [row]
        (checks / "w.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))
    capsys.readouterr()
    exit_code = 0
    try:
        cl.cmd_join(team, SimpleNamespace(wo="w"))
    except SystemExit as exc:
        exit_code = exc.code
    output = capsys.readouterr().out
    assert exit_code == expected
    if expected:
        assert "tool-check --wo w" in output
        assert command(repo, "git", "rev-parse", "zone/app") == zone
        assert team.wo_file("w").exists()
    else:
        assert command(repo, "git", "show", "zone/app:app/note.py" if record == "comment-only"
                       else "zone/app:app/file") == ("# comment only" if record == "comment-only" else "own work")


@pytest.mark.parametrize("changed_diff", ["none", "app", "outside"],
                         ids=["same-own-diff", "changed-own-diff", "changed-own-diff-outside-paths"])
def test_cmd_join_carries_tool_check(ccwuji_sandbox, tmp_path, monkeypatch, changed_diff):
    _, command, ccwuji, make_repo = ccwuji_sandbox
    monkeypatch.setattr(cl.codeteam_jj.wuji, "binary", shutil.which("ccwuji"))
    repo = make_repo("Test", ["app", "shared"], ["integration", "zone/app"])
    lines = [f"line {n}\n" for n in range(30)]
    (repo / "app/file").write_text("".join(lines))
    (repo / "shared/file").write_text("".join(lines))
    command(repo, "git", "commit", "-am", "seed")
    command(repo, "git", "update-ref", "refs/heads/zone/app", command(repo, "git", "rev-parse", "HEAD"))
    ccwuji(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
           "--zone", "app=app,shared", "--require-none", "--actor", "codeteam-land")
    root = tmp_path / "team"
    tree = root / "wo/app/w"
    tree.parent.mkdir(parents=True)
    ccwuji(repo, "folder", "request", "app", "w", str(tree), "--paths", "app", "--actor", "codeteam-land")
    lines[20] = "request change\n"
    (tree / "app/file").write_text("".join(lines))
    if changed_diff == "outside":
        command(tree, "git", "sparse-checkout", "add", "shared")
        (tree / "shared/file").write_text("".join(lines))
        # ccwuji save keeps to the request's paths; a file past them (SPEC v5.5 §18) is committed with git.
        command(tree, "git", "commit", "-am", "own work")
    else:
        ccwuji(tree, "save", "own work")
    old_tree = command(tree, "git", "rev-parse", "HEAD^{tree}")
    boundary = command(repo, "git", "rev-parse", "zone/app")
    if changed_diff == "outside":
        app_diff = command(tree, "git", "diff", boundary, "HEAD", "--", "app/file")
        shared_diff = command(tree, "git", "diff", boundary, "HEAD", "--", "shared/file")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{root}"\n'
                        '[land]\nhistory = "ccwuji"\nv55 = true\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    team = cl.Team(manifest)
    team.wo_file("w").write_text(json.dumps({"wo": "w", "zone": "app", "tree": str(tree),
                                             "workspace": "w", "bookmark": "zone/app", "paths": ["app"],
                                             "zone_boundary": boundary}))
    script = tmp_path / "check"
    script.write_text('#!/bin/sh\nprintf \'{"exit":0,"findings":[]}\\n\'\n')
    script.chmod(0o755)
    team.cfg["check_command"] = [str(script)]
    monkeypatch.chdir(tree)
    with pytest.raises(SystemExit) as checked:
        cl.cmd_tool_check(team, SimpleNamespace(wo="w", paths=[]))
    assert checked.value.code == 0
    check_file = team.dir / "checks/w.jsonl"
    assert check_file.exists()
    original = json.loads(check_file.read_text().splitlines()[-1])
    zone_tree = tmp_path / "zone"
    command(repo, "git", "worktree", "add", str(zone_tree), "zone/app")
    if changed_diff != "none":
        zone_file = zone_tree / ("shared/file" if changed_diff == "outside" else "app/file")
        zone_file.write_text("new zone line\n" + zone_file.read_text())
        command(zone_tree, "git", "commit", "-am", "zone work")
    else:
        (zone_tree / "app/other").write_text("zone work\n")
        command(zone_tree, "git", "add", "app/other")
        command(zone_tree, "git", "commit", "-m", "zone work")
    with pytest.raises(SystemExit) as moved:
        cl.cmd_join(team, SimpleNamespace(wo="w"))
    assert moved.value.code == 3
    if changed_diff == "outside":
        zone_head = command(repo, "git", "rev-parse", "zone/app")
        assert command(tree, "git", "diff", zone_head, "HEAD", "--", "app/file") == app_diff
        assert command(tree, "git", "diff", zone_head, "HEAD", "--", "shared/file") != shared_diff
    rows = [json.loads(line) for line in check_file.read_text().splitlines()]
    if changed_diff != "none":
        assert len(rows) == 1
    else:
        assert len(rows) == 2
        assert rows[-1]["tree"] == command(tree, "git", "rev-parse", "HEAD^{tree}")
        assert rows[-1]["tree"] != old_tree
        assert rows[-1]["carried_from"] == old_tree
        assert rows[-1]["own_diff"] == original["own_diff"]
        cl.cmd_join(team, SimpleNamespace(wo="w"))
        assert command(repo, "git", "show", "zone/app:app/file").splitlines()[20] == "request change"


@pytest.mark.parametrize("check_exit", [0, 1], ids=["passes", "fails"])
def test_finish_ended_folders_tool_check(ccwuji_sandbox, tmp_path, monkeypatch, capsys, check_exit):
    _, command, ccwuji, make_repo = ccwuji_sandbox
    monkeypatch.setattr(cl.codeteam_jj.wuji, "binary", shutil.which("ccwuji"))
    repo = make_repo("Test", ["app"], ["integration", "zone/app"])
    ccwuji(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
           "--zone", "app=app", "--require-none", "--actor", "codeteam-land")
    root = tmp_path / "team"
    tree = root / "wo/app/w"
    tree.parent.mkdir(parents=True)
    ccwuji(repo, "folder", "request", "app", "w", str(tree), "--paths", "app", "--actor", "codeteam-land")
    (tree / "app/file").write_text("own work\n")
    ccwuji(tree, "save", "own work")
    before = command(repo, "git", "rev-parse", "zone/app")
    script = tmp_path / "check"
    script.write_text(f'#!/bin/sh\nprintf \'{{"exit":{check_exit},"findings":[]}}\\n\'\nexit {check_exit}\n')
    script.chmod(0o755)
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{root}"\n'
                        '[land]\nhistory = "ccwuji"\nv55 = true\nidle_hours = 0\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    team = cl.Team(manifest)
    team.cfg["check_command"] = [str(script)]
    team.wo_file("w").write_text(json.dumps({"wo": "w", "zone": "app", "tree": str(tree),
                                             "workspace": "w", "bookmark": "zone/app", "paths": ["app"],
                                             "zone_boundary": before}))
    capsys.readouterr()
    cl.finish_ended_folders(team)
    output = capsys.readouterr().out
    if check_exit:
        assert "kept w:" in output and "tool-check" in output
        assert command(repo, "git", "rev-parse", "zone/app") == before
        assert tree.exists()
        assert "finish_moved" not in team.wo("w")
    else:
        assert command(repo, "git", "show", "zone/app:app/file") == "own work"
        assert not tree.exists()
        check_file = team.dir / "checks/w.jsonl"
        assert check_file.exists()
        rows = [json.loads(line) for line in check_file.read_text().splitlines()]
        assert rows[-1]["exit"] == 0


@pytest.mark.parametrize("has_own,held_set", [(True, False), (False, False), (False, True)],
                         ids=["own-commit", "no-own-commit", "earlier-open-set"])
def test_finish_ended_folders_ccwuji(ccwuji_sandbox, tmp_path, monkeypatch, has_own, held_set, capsys):
    _, command, _, make_repo = ccwuji_sandbox
    monkeypatch.setattr(cl.codeteam_jj.wuji, "binary", shutil.which("ccwuji"))  # the installed release, not the candidate
    repo = make_repo("Test", ["app", "held"], ["zone/app", "zone/held"])
    tree = tmp_path / "request"
    command(repo, "git", "worktree", "add", "-b", "request", str(tree), "zone/app")
    if has_own:
        (tree / "app/file").write_text("own work\n")
        command(tree, "git", "commit", "-am", "own work")
    (tree / "app/file").write_text("uncommitted work\n")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\n'
                        '[land]\nhistory = "ccwuji"\nv55 = true\nidle_hours = 0\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n'
                        '[[lanes]]\nname = "held"\npath = "held"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    team = cl.Team(manifest)
    if held_set:
        held_tree = tmp_path / "held-request"
        command(repo, "git", "worktree", "add", "-b", "held-request", str(held_tree), "zone/held")
        (team.dir / cl.SETS_FILE).write_text(json.dumps({"bundle": {"members": [{"zone": "held", "wo": "a"}]}}))
        team.wo_file("a").write_text(json.dumps({"wo": "a", "zone": "held", "tree": str(held_tree),
                                                 "workspace": "a", "v55_set": "bundle"}))
    team.wo_file("w").write_text(json.dumps({"wo": "w", "zone": "app", "tree": str(tree),
                                             "workspace": "w", "bookmark": "zone/app", "paths": ["app"]}))
    capsys.readouterr()

    exit_code = None
    try:
        cl.finish_ended_folders(team)
    except SystemExit as exc:
        exit_code = exc.code
    assert exit_code is None

    output = capsys.readouterr().out.splitlines()
    if held_set:
        assert any(line.startswith("kept a:") for line in output)
    expected = "kept w: commits and uncommitted changes" if has_own else f"kept w: uncommitted changes in {tree}"
    assert expected in output
    assert team.wo_file("w").exists()
    assert tree.is_dir()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
