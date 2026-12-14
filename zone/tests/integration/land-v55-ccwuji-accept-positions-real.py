"""Accept externally moved positions on a real, isolated ccwuji team."""
import importlib
import json
import os

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_ccwuji_accept_positions", run=None)
no_seat = importlib.import_module("land-v55-setup").no_seat
pytestmark = [pytest.mark.usefixtures("no_seat"),
              pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")]


def invoke(manifest, *args):
    try:
        result = cl.main([str(manifest), *args])
    except SystemExit as exc:
        return exc.code
    return 0 if result is None else result


@pytest.mark.parametrize("publish", [True, False], ids=["base-moved", "integration-only"])
def test_accept_positions(ccwuji_sandbox, tmp_path, monkeypatch, publish):
    _, command, ccwuji, make_repo = ccwuji_sandbox
    repo = make_repo("Test", ("a",), ("integration", "zone/a"), remote="remote.git")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\nbase = "main"\n'
                        '[[lanes]]\nname = "a"\npath = "a"\ntest = "true"\n'
                        '[land]\nv55 = true\nhistory = "ccwuji"\nseed_index = false\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    team = cl.Team(manifest, create=True)
    cl.ensure_ccwuji_repo(team)
    base = command(repo, "git", "rev-parse", "main")
    request = tmp_path / "request-a"
    ccwuji(repo, "folder", "request", "a", "r-a", str(request), "--paths", "a", "--actor", "test")
    (request / "a/file").write_text("a work\n")
    ccwuji(request, "save", "a work")
    ccwuji(request, "join")
    squash = ccwuji(repo, "squash", "a", "--message=change a", "--actor", "test")
    change = squash["change_id"]
    assert invoke(manifest, "approve", change, squash["commit"]) == 0
    (team.dir / "findings").mkdir(exist_ok=True)
    cl.save_findings(team, "previous", [{"id": "previous#1", "state": "open", "fixed_by": None}])
    cl.record_fixes(team, change, ["previous#1"], "a", squash["commit"])
    cl.record_positions(team, {"refs/heads/main": base, "refs/heads/integration": base}, "test")
    assert invoke(manifest, "land-change", change) == 0
    landed = command(repo, "git", "rev-parse", "integration")
    if publish:
        ccwuji(repo, "evidence", "add", "g7-passed", landed, "--actor", "codeteam-land")
        ccwuji(repo, "publish", "--actor", "test")
    (team.dir / cl.LANDING_FILE).unlink()

    for _ in range(2):
        assert invoke(manifest, "accept-positions") == 0
    positions = json.loads((team.dir / cl.POSITIONS_FILE).read_text())
    assert positions["refs"]["refs/heads/main"] == (landed if publish else base)
    assert positions["refs"]["refs/heads/integration"] == landed
    published = team.dir / cl.PUBLISHED_FILE
    rows = [json.loads(line) for line in published.read_text().splitlines()] if published.exists() else []
    if publish:
        assert len(rows) == 1
        assert {key: rows[0][key] for key in ("change_id", "zone", "commit", "landed")} == {
            "change_id": change, "zone": "a", "commit": landed, "landed": landed}
        assert cl.find_finding(team, "previous#1")["state"] == "closed"
        assert cl.find_finding(team, "previous#1")["fixed_by"] == change
        assert change not in json.loads((team.dir / cl.FIXES_FILE).read_text())
    else:
        assert rows == []
        assert cl.find_finding(team, "previous#1")["state"] == "open"
        assert cl.find_finding(team, "previous#1")["fixed_by"] is None
        assert json.loads((team.dir / cl.FIXES_FILE).read_text())[change] == ["previous#1"]
