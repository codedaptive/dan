"""An approved squash survives another zone's real publish and move."""
import importlib
import os

import pytest


cl = importlib.import_module("land-v55-setup").load_entry("cl_approved_squash_kept_on_move", run=None)
no_seat = importlib.import_module("land-v55-setup").no_seat
pytestmark = [pytest.mark.usefixtures("no_seat"),
              pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")]


def invoke(manifest, *args):
    try:
        result = cl.main([str(manifest), *args])
    except SystemExit as exc:
        return exc.code
    return 0 if result is None else result


def test_approved_squash_survives_other_zone_publish(ccwuji_sandbox, tmp_path, monkeypatch, capsys):
    _, command, ccwuji, make_repo = ccwuji_sandbox
    repo = make_repo("Test", ("a", "b"), ("integration", "zone/a", "zone/b"), remote="remote.git")
    command(repo, "git", "config", "user.name", "Test")
    command(repo, "git", "config", "user.email", "test@example.invalid")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\nbase = "main"\n'
                        '[[lanes]]\nname = "a"\npath = "a"\ntest = "true"\n'
                        '[[lanes]]\nname = "b"\npath = "b"\ntest = "true"\n'
                        '[land]\nv55 = true\nhistory = "ccwuji"\nseed_index = false\nnotify = "true"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    team = cl.Team(manifest, create=True)
    cl.ensure_ccwuji_repo(team)
    (team.root / "zwt").mkdir(parents=True, exist_ok=True)
    for zone in ("a", "b"):
        ccwuji(repo, "folder", "zone", zone, str(team.root / "zwt" / zone), "--actor", "test")

    base = command(repo, "git", "rev-parse", "main")
    squashes = {}
    for zone in ("a", "b"):
        request = tmp_path / f"request-{zone}"
        ccwuji(repo, "folder", "request", zone, f"r-{zone}", str(request), "--paths", zone, "--actor", "test")
        (request / zone / "file").write_text(f"{zone} work\n")
        ccwuji(request, "save", f"{zone} work")
        ccwuji(request, "join")
        squashes[zone] = ccwuji(repo, "squash", zone, f"--message=change {zone}", "--actor", "test")
        cl.save_approval(team, zone, squashes[zone]["commit"], "review", None)
    cl.record_positions(team, {"refs/heads/main": base, "refs/heads/integration": base}, "test")

    assert invoke(manifest, "land-change", squashes["b"]["change_id"]) == 0, "b must land"
    assert invoke(manifest, "land-verdict", "pass") == 0, "b must publish and move a"
    output = capsys.readouterr()
    graph = command(repo, "git", "log", "--all", "--graph", "--oneline", "--decorate")
    diagnostic = f"land/ccwuji output:\n{output.out}\n{output.err}\ngit history:\n{graph}"
    new_origin = command(repo, "git", "rev-parse", "main")
    new_squash = command(repo, "git", "rev-parse", "refs/wuji/squash/a")
    assert new_origin != base, f"b's publish must advance origin\n{diagnostic}"
    assert command(repo, "git", "rev-parse", f"{new_squash}^") == new_origin, (
        f"a's squash must be directly on the new origin\n{diagnostic}"
    )
    # The squash lives at refs/wuji/squash/a, beside the zone's own work commit on zone/a.
    assert command(repo, "git", "rev-list", "--count", f"main..{new_squash}") == "1", (
        f"a's squash must be one commit on the new origin\n{diagnostic}"
    )
    assert command(repo, "git", "log", "-1", "--format=%(trailers:key=Wuji-Change-Id,valueonly)",
                   new_squash) == squashes["a"]["change_id"], f"a's change ID must survive\n{diagnostic}"
    approval = cl.approval_record(team, "a") or {}
    assert approval.get("commit_id") == new_squash, f"a's approval must name the moved squash: {approval}"
    assert approval.get("how") == "re-record", f"a's approval must be re-recorded: {approval}"
    assert cl.batch_queue(team).get(squashes["a"]["change_id"]) == "a", "a must be ready in the landing queue"
    assert invoke(manifest, "land-change", squashes["a"]["change_id"]) == 0, "a must land after the move"
    assert invoke(manifest, "land-verdict", "pass") == 0, "a must publish after the move"
    assert command(repo, "git", "ls-remote", "origin", "refs/heads/main").split()[0] == command(
        repo, "git", "rev-parse", "main"), "origin must contain the published main"
    assert command(repo, "git", "show", "main:a/file") == "a work", "origin must contain a's change"
