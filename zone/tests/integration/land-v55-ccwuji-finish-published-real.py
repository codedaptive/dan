"""Finish a ccwuji batch whose base has already been published."""
import importlib
import json
import os
import sys

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_ccwuji_finish_published", run=None)
no_seat = importlib.import_module("land-v55-setup").no_seat
pytestmark = [pytest.mark.usefixtures("no_seat"),
              pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")]


def invoke(manifest, *args):
    try:
        result = cl.main([str(manifest), *args])
    except SystemExit as exc:
        return exc.code
    return 0 if result is None else result


def test_verdict_finishes_published_batch(ccwuji_sandbox, tmp_path, monkeypatch, capsys):
    _, command, ccwuji, make_repo = ccwuji_sandbox
    repo = make_repo("Test", ("a", "b"), ("integration", "zone/a", "zone/b"), remote="remote.git")
    command(repo, "git", "config", "user.name", "Test")
    command(repo, "git", "config", "user.email", "test@example.invalid")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\nbase = "main"\n'
                        '[[lanes]]\nname = "a"\npath = "a"\ntest = "true"\n'
                        '[[lanes]]\nname = "b"\npath = "b"\ntest = "true"\n'
                        '[land]\nv55 = true\nhistory = "ccwuji"\nseed_index = false\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    team = cl.Team(manifest, create=True)
    cl.ensure_ccwuji_repo(team)
    base = command(repo, "git", "rev-parse", "main")
    squashes = {}
    for zone in ("a", "b"):
        request = tmp_path / f"request-{zone}"
        ccwuji(repo, "folder", "request", zone, f"r-{zone}", str(request), "--paths", zone, "--actor", "test")
        (request / zone / "file").write_text(f"{zone} work\n")
        ccwuji(request, "save", f"{zone} work")
        ccwuji(request, "join")
        squashes[zone] = ccwuji(repo, "squash", zone, f"--message=change {zone}", "--actor", "test")
        assert invoke(manifest, "approve", squashes[zone]["change_id"], squashes[zone]["commit"]) == 0
    cl.record_positions(team, {"refs/heads/main": base, "refs/heads/integration": base}, "test")
    assert invoke(manifest, "land-change", "--all") == 0
    landing = team.dir / cl.LANDING_FILE
    record = json.loads(landing.read_text())
    assert {member["change_id"] for member in record["batch"]} == {s["change_id"] for s in squashes.values()}
    tip = command(repo, "git", "rev-parse", "integration")
    record["g7_no_checks"] = []
    record["g7_receipts"] = {"commit": tip, "held": []}
    landing.write_text(json.dumps(record))
    ccwuji(repo, "evidence", "add", "g7-passed", tip, "--actor", "codeteam-land")
    ccwuji(repo, "publish", "--actor", "codeteam-land")
    assert command(repo, "git", "rev-parse", "main") == tip
    assert command(repo, "git", "ls-remote", "origin", "refs/heads/main").split()[0] == tip
    evidence = ccwuji(repo, "evidence", "list", tip, "--actor", "codeteam-land")["records"]

    remote = str(repo.parent / "remote.git")
    published = team.dir / cl.PUBLISHED_FILE
    # Refusal rows: G7's receipts commit is not integration's; origin's main is not integration's.
    for g7, origin in ((base, tip), (tip, base)):
        record["g7_receipts"]["commit"] = g7
        landing.write_text(json.dumps(record))
        command(repo, "git", "--git-dir", remote, "update-ref", "refs/heads/main", origin)
        waiting = landing.read_text()
        capsys.readouterr()
        assert invoke(manifest, "land-verdict", "pass") == 3
        err = capsys.readouterr().err
        assert base[:7] in err and tip[:7] in err
        assert not published.exists() or not published.read_text().strip()
        assert landing.read_text() == waiting

    command(repo, "git", "--git-dir", remote, "update-ref", "refs/heads/main", tip)
    record["g7_receipts"]["commit"] = tip
    landing.write_text(json.dumps(record))
    moves = team.dir / cl.MOVES_FILE
    moves.write_text(json.dumps({"a": "later"}))
    assert invoke(manifest, "land-verdict", "pass") == 0
    rows = [json.loads(line) for line in published.read_text().splitlines()]
    assert len(rows) == 2
    assert {(row["change_id"], row["commit"]) for row in rows} == {
        (squash["change_id"], tip) for squash in squashes.values()}
    approvals = [record for _, record in cl.approval_files(team)]
    assert all(any(row.get("commit_id") == squash["commit"] and row.get("published") is True
                   for row in approvals) for squash in squashes.values())
    assert not landing.exists()
    assert not moves.exists() or "a" not in json.loads(moves.read_text())
    assert ccwuji(repo, "evidence", "list", tip, "--actor", "codeteam-land")["records"] == evidence


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
