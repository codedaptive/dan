import importlib
import json
import os

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_publish_fix_forwards_real", run=None)
no_seat = setup.no_seat
pytestmark = [pytest.mark.usefixtures("no_seat"),
              pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")]


def invoke(manifest, *args):
    try:
        result = cl.main([str(manifest), *args])
    except SystemExit as exc:
        return exc.code
    return 0 if result is None else result


@pytest.mark.parametrize("case", ["resume", "retry-next-publish"])
def test_publish_files_squash_fix_forwards(ccwuji_sandbox, tmp_path, monkeypatch, case):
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
    monkeypatch.setattr(cl, "jin2_proven", lambda folder, tip: {"exit": 0}, raising=False)
    notifications = []
    monkeypatch.setattr(cl.Team, "notify", lambda self, *args: notifications.append(args))
    base = command(repo, "git", "rev-parse", "main")
    cl.record_positions(team, {"refs/heads/main": base, "refs/heads/integration": base}, "test")
    lines = ["a/file:12 sev 2 (a): the thing is wrong.",
             "b/file:3, sev 1 boundary (a): an interface flaw."]
    change = None
    for zone in ("a", "b") if case == "retry-next-publish" else ("a",):
        request = tmp_path / f"request-{zone}"
        ccwuji(repo, "folder", "request", zone, f"r-{zone}", str(request), "--paths", zone, "--actor", "test")
        (request / zone / "file").write_text(f"{zone} work\n")
        ccwuji(request, "save", f"{zone} work")
        ccwuji(request, "join")
        message = "change " + zone
        if zone == "a":
            message += "\n\n" + "\n".join("FIX-FORWARD: " + line for line in lines)
        squash = ccwuji(repo, "squash", zone, f"--message={message}", "--actor", "test")
        assert invoke(manifest, "approve", squash["change_id"], squash["commit"]) == 0
        assert invoke(manifest, "land-change", squash["change_id"]) == 0
        landing = team.dir / cl.LANDING_FILE
        record = json.loads(landing.read_text())
        if zone == "a":
            change = squash["change_id"]
            findings = team.dir / "findings" / f"{change}.json"
            if case == "retry-next-publish":
                findings.parent.mkdir(parents=True, exist_ok=True)
                findings.write_text("not json")
        assert invoke(manifest, "land-verdict", "pass") == 0
        if zone == "a" and case == "retry-next-publish":
            assert findings.read_text() == "not json"
            findings.write_text("[]")
        elif zone == "a":
            rows = json.loads(findings.read_text()) if findings.exists() else []
            assert len([row for row in rows if row["by"] == "squash-fix-forward"]) == 2
            landing.write_text(json.dumps(record))
            cl.publish_landing(team, change, record, repo, published=command(repo, "git", "rev-parse", "main"),
                               recheck=False, moves=False)
    rows = json.loads(findings.read_text()) if findings.exists() else []
    filed = [row for row in rows if row["by"] == "squash-fix-forward"]
    assert len(filed) == 2
    assert [{key: row[key] for key in ("change_id", "feature", "zone", "where", "severity", "kind", "what", "line")}
            for row in filed] == [
        {"change_id": change, "feature": change, "zone": "a", "where": "a/file:12", "severity": 2,
         "kind": "other","what": "the thing is wrong.", "line": lines[0]},
        {"change_id": change, "feature": change, "zone": "a", "where": "b/file:3","severity": 1,
         "kind": "boundary", "what": "an interface flaw.", "line": lines[1]},
    ]
    requests = [args for args in notifications if args[1] == "REQUEST" and "FIX-FORWARD" in args[2]]
    assert len(requests) == 2
    assert all(args[0] == "Coord-a" for args in requests)
    assert all(row["id"] in str(requests) for row in filed)
