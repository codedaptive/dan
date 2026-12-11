"""Publishing a batch moves each published zone named as published, and the other zone plain."""
import importlib
import json
import os

import pytest


cl = importlib.import_module("land-v55-setup").load_entry("cl_batch_publish_moves_real", run=None)
no_seat = importlib.import_module("land-v55-setup").no_seat
pytestmark = [pytest.mark.usefixtures("no_seat"),
              pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")]


def invoke(manifest, *args):
    try:
        result = cl.main([str(manifest), *args])
    except SystemExit as exc:
        return exc.code
    return 0 if result is None else result


def test_batch_publish_moves_each_published_zone(ccwuji_sandbox, tmp_path, monkeypatch):
    _, command, ccwuji, make_repo = ccwuji_sandbox
    repo = make_repo("Test", ("a", "b", "c"), ("integration", "zone/a", "zone/b", "zone/c"),
                     remote="remote.git")
    command(repo, "git", "config", "user.name", "Test")
    command(repo, "git", "config", "user.email", "test@example.invalid")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\nbase = "main"\n'
                        + ''.join(f'[[lanes]]\nname = "{z}"\npath = "{z}"\ntest = "true"\n'
                                  for z in ("a", "b", "c"))
                        + '[land]\nv55 = true\nhistory = "ccwuji"\nseed_index = false\nnotify = "true"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    team = cl.Team(manifest, create=True)
    cl.ensure_ccwuji_repo(team)
    (team.root / "zwt").mkdir(parents=True, exist_ok=True)
    for zone in ("a", "b", "c"):
        ccwuji(repo, "folder", "zone", zone, str(team.root / "zwt" / zone), "--actor", "test")

    base = command(repo, "git", "rev-parse", "main")
    squashes = {}
    for zone in ("a", "b"):
        request = tmp_path / f"request-{zone}"
        ccwuji(repo, "folder", "request", zone, f"r-{zone}", str(request), "--paths", zone, "--actor", "test")
        (request / zone / "file").write_text(f"{zone} published\n")
        ccwuji(request, "save", f"{zone} published")
        ccwuji(request, "join")
        squashes[zone] = ccwuji(repo, "squash", zone, f"--message=change {zone}", "--actor", "test")
        assert invoke(manifest, "approve", squashes[zone]["change_id"], squashes[zone]["commit"]) == 0
    cl.record_positions(team, {"refs/heads/main": base, "refs/heads/integration": base}, "test")
    assert invoke(manifest, "land-change", "--all") == 0
    landing = team.dir / cl.LANDING_FILE
    record = json.loads(landing.read_text())
    assert {member["zone"] for member in record["batch"]} == {"a", "b"}

    for zone in ("a", "b"):
        request = tmp_path / f"newer-{zone}"
        ccwuji(repo, "folder", "request", zone, f"newer-{zone}", str(request), "--paths", zone, "--actor", "test")
        (request / zone / "file").write_text(f"{zone} newer\n")
        ccwuji(request, "save", f"{zone} newer")
        ccwuji(request, "join")

    tip = command(repo, "git", "rev-parse", "integration")
    record["g7_no_checks"] = []
    record["g7_receipts"] = {"commit": tip, "held": []}
    landing.write_text(json.dumps(record))
    moves = team.dir / cl.MOVES_FILE
    snapshots = []
    calls = []
    move_zones = cl.codeteam_jj.move_zones

    def snapshot_moves(*args, **kwargs):
        if not snapshots:
            snapshots.append(json.loads(moves.read_text()))
        calls.append((set(args[2]), kwargs["published"]))
        return move_zones(*args, **kwargs)

    monkeypatch.setattr(cl.codeteam_jj, "move_zones", snapshot_moves)
    assert invoke(manifest, "land-verdict", "pass") == 0
    assert command(repo, "git", "rev-parse", "main") == tip
    assert command(repo, "git", "ls-remote", "origin", "refs/heads/main").split()[0] == tip
    assert not moves.exists()
    assert next(call for call in calls if "zone/b" in call[0]) == ({"zone/b"}, "zone/b"), calls
    assert next(call for call in calls if "zone/a" in call[0])[1] == "zone/a", calls
    assert next(call for call in calls if "zone/c" in call[0])[1] != "zone/c", calls
    for zone in ("a", "b"):
        assert command(repo, "git", "rev-parse", f"zone/{zone}^") == tip
        assert command(repo, "git", "rev-list", "--count", f"main..zone/{zone}") == "1"
        assert command(repo, "git", "show", f"zone/{zone}:{zone}/file") == f"{zone} newer"
    assert command(repo, "git", "rev-parse", "zone/c") == tip
    assert snapshots and all(snapshots[0].get(zone, "").startswith(cl.PUBLISHED_MARK) for zone in ("a", "b")), snapshots
    assert "c" in snapshots[0] and not snapshots[0]["c"].startswith(cl.PUBLISHED_MARK)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
