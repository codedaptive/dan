"""A clean move with competing, non-superseded approvals for the same zone."""
import importlib
import json
import os
from datetime import datetime, timedelta

import pytest


cl = importlib.import_module("land-v55-setup").load_entry("cl_approval_newer_record_on_move", run=None)
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")


@pytest.mark.parametrize("case", ["replaced", "newest"])
def test_move_zones_onto_competing_approvals(ccwuji_sandbox, tmp_path, monkeypatch, capsys, case):
    _, command, ccwuji, make_repo = ccwuji_sandbox
    repo = make_repo("Test", ("orc", "b"), ("integration", "zone/orc", "zone/b"), remote="remote.git")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\nbase = "main"\n'
                        '[[lanes]]\nname = "orc"\npath = "orc"\ntest = "true"\n'
                        '[[lanes]]\nname = "b"\npath = "b"\ntest = "true"\n'
                        '[land]\nv55 = true\nhistory = "ccwuji"\nseed_index = false\nnotify = "true"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    team = cl.Team(manifest, create=True)
    cl.ensure_ccwuji_repo(team)
    (team.root / "zwt").mkdir(parents=True, exist_ok=True)
    for zone in ("orc", "b"):
        ccwuji(repo, "folder", "zone", zone, str(team.root / "zwt" / zone), "--actor", "test")
    request = tmp_path / "request-orc"
    ccwuji(repo, "folder", "request", "orc", "r-orc", str(request), "--paths", "orc", "--actor", "test")
    (request / "orc" / "file").write_text("orc work\n")
    ccwuji(request, "save", "orc work")
    ccwuji(request, "join")
    squash = ccwuji(repo, "squash", "orc", "--message=change orc", "--actor", "test")
    old_commit = squash["commit"]
    other_commit = command(repo, "git", "rev-parse", "main")
    committed = datetime.fromisoformat(command(repo, "git", "show", "-s", "--format=%cI", old_commit))
    approvals = team.dir / "approvals"
    approvals.mkdir(parents=True, exist_ok=True)
    for commit, seconds in ((old_commit, 60), (other_commit, 120 if case == "replaced" else -60)):
        record = {"commit_id": commit, "zone": "orc", "approved": (committed + timedelta(seconds=seconds)).isoformat(),
                  "how": "review", "previous": None}
        (approvals / f"{commit}.json").write_text(json.dumps(record))

    b_request = tmp_path / "request-b"
    ccwuji(repo, "folder", "request", "b", "r-b", str(b_request), "--paths", "b", "--actor", "test")
    (b_request / "b" / "file").write_text("b published work\n")
    ccwuji(b_request, "save", "b work")
    ccwuji(b_request, "join")
    b_squash = ccwuji(repo, "squash", "b", "--message=change b", "--actor", "test")
    cl.add_evidence(team, "approval", b_squash["commit"])
    ccwuji(repo, "land", b_squash["commit"], "--actor", "test")
    cl.add_evidence(team, "g7-passed", command(repo, "git", "rev-parse", "integration"))
    ccwuji(repo, "publish", "--no-push", "--actor", "test")
    base = command(repo, "git", "rev-parse", "main")
    cl.move_zones_onto(team, "main", ["orc"], published="b")
    output = capsys.readouterr().out
    new_commit = command(repo, "git", "rev-parse", "refs/wuji/squash/orc")
    assert new_commit != old_commit
    assert command(repo, "git", "rev-parse", f"{new_commit}^") == base
    new_approval = approvals / f"{new_commit}.json"
    lines = [line for line in output.splitlines() if line.startswith("zone/orc: approval not re-recorded:")]
    diagnostic = f"output: {output}; approvals: {[(p.name, p.read_text()) for p in approvals.glob('*.json')]}"
    if case == "replaced":
        assert not new_approval.exists(), diagnostic
        assert len(lines) == 1, diagnostic
        assert all(token in lines[0] for token in ("standing_approval", f"found none for {old_commit}",
                                                    f"the approval names {other_commit}", "made before")), diagnostic
        assert lines[0].endswith("; the move left it pending"), diagnostic
    else:
        assert new_approval.exists(), f"missing {new_approval}; {diagnostic}"
        record = json.loads(new_approval.read_text())
        assert record["zone"] == "orc"
        assert record["previous"] == old_commit
        assert not lines
