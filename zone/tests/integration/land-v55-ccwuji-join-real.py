"""Join boundary and ended-folder history reads in plain git worktrees."""
import importlib
import json
import os
import shutil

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
def test_zone_boundary_ccwuji(ccwuji_sandbox, tmp_path, monkeypatch, zone_state, extra, expected):
    cfg, command, _, make_repo = ccwuji_sandbox
    monkeypatch.setattr(cl.codeteam_jj, "CCWUJI", shutil.which("ccwuji"))  # the installed release, not the candidate
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\nhistory = "ccwuji"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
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
    actual = cl.zone_boundary(rec, zone, cfg)

    assert actual == {"zone": zone, "boundary": boundary}[expected]


@pytest.mark.parametrize("has_own,held_set", [(True, False), (False, False), (False, True)],
                         ids=["own-commit", "no-own-commit", "earlier-open-set"])
def test_finish_ended_folders_ccwuji(ccwuji_sandbox, tmp_path, monkeypatch, has_own, held_set, capsys):
    _, command, _, make_repo = ccwuji_sandbox
    monkeypatch.setattr(cl.codeteam_jj, "CCWUJI", shutil.which("ccwuji"))  # the installed release, not the candidate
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
    expected = "kept w: commits and uncommitted changes" if has_own else f"kept w: uncommitted changes in {tree}"
    assert expected in output
    assert team.wo_file("w").exists()
    assert tree.is_dir()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
