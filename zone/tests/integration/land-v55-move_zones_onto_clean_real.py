"""A previously failed move at base must leave its real zone folder clean."""
import importlib
import json
import os
import shutil

import pytest


cl = importlib.import_module("land-v55-setup").load_entry("cl_move_zones_clean_real", run=None)
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")


@pytest.mark.parametrize("previous", ["failed: boom"], ids=["failed-move-folder-behind"])
def test_move_zones_onto_refreshes_previously_failed_folder(ccwuji_sandbox, tmp_path, monkeypatch, previous):
    _, command, ccwuji, make_repo = ccwuji_sandbox
    monkeypatch.setattr(cl.codeteam_jj.wuji, "binary", shutil.which("ccwuji"))
    repo = make_repo("Test", ("app", "web"), ("integration", "zone/app", "zone/web"), remote="origin.git")
    command(repo, "git", "push", "origin", "integration", "zone/app", "zone/web")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\nbase = "main"\n'
                        '[[lanes]]\nname = "app"\npath = "app"\ntest = "true"\n'
                        '[[lanes]]\nname = "web"\npath = "web"\ntest = "true"\n'
                        '[land]\nv55 = true\nhistory = "ccwuji"\nnotify = "true"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    team = cl.Team(manifest, create=True)
    ccwuji(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
           "--zone", "app=app", "--zone", "web=web", "--require-none", "--actor", "codeteam-land")
    (team.root / "zwt").mkdir(parents=True, exist_ok=True)
    for zone in ("app", "web"):
        ccwuji(repo, "folder", "zone", zone, str(team.root / "zwt" / zone), "--actor", "codeteam-land")
    app = team.root / "zwt" / "app"
    web = team.root / "zwt" / "web"
    for zone, folder in (("app", app), ("web", web)):
        (folder / zone / "file").write_text(f"{zone} work\n")
        command(folder, "git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                "commit", "-am", f"{zone} work")
    command(repo, "git", "merge", "--ff-only", "zone/web")
    command(repo, "git", "push", "origin", "main")
    ccwuji(repo, "after-publish", "web", "--move", "app", "--actor", "codeteam-land")
    assert command(app, "git", "status", "--porcelain") == ""
    extra = command(repo, "git", "commit-tree", "-p", "zone/app", "-m", "extra",
                    command(repo, "git", "rev-parse", "main^{tree}"))
    command(repo, "git", "update-ref", "-m", "move", "refs/heads/zone/app", extra)
    assert command(app, "git", "status", "--porcelain") != ""
    command(repo, "git", "merge-base", "--is-ancestor", "main", "zone/app")
    moves = team.dir / cl.MOVES_FILE
    moves.write_text(json.dumps({"app": previous}))

    cl.move_zones_onto(team, "main", ["app"], published="web")

    assert command(app, "git", "status", "--porcelain") == ""
    assert "app" not in (json.loads(moves.read_text()) if moves.exists() else {})
