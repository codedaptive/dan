"""A published ccwuji squash names its source request."""
import importlib
import json
import os
import sys

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_ccwuji_squash_wos", run=None)
no_seat = importlib.import_module("land-v55-setup").no_seat
pytestmark = [pytest.mark.usefixtures("no_seat"),
              pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")]


def invoke(manifest, *args):
    try:
        result = cl.main([str(manifest), *args])
    except SystemExit as exc:
        return exc.code
    return 0 if result is None else result


@pytest.mark.parametrize("request_name,expected", [("r-a", ["r-a"])], ids=["two-saves"])
def test_published_row_names_squash_requests(ccwuji_sandbox, tmp_path, monkeypatch, request_name, expected):
    _, command, ccwuji, make_repo = ccwuji_sandbox
    repo = make_repo("Test", ("a",), ("integration", "zone/a"), remote="remote.git")
    command(repo, "git", "config", "user.name", "Test")
    command(repo, "git", "config", "user.email", "test@example.invalid")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\nbase = "main"\n'
                        '[[lanes]]\nname = "a"\npath = "a"\ntest = "true"\n'
                        '[land]\nv55 = true\nhistory = "ccwuji"\nseed_index = false\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    team = cl.Team(manifest, create=True)
    cl.ensure_ccwuji_repo(team)
    base = command(repo, "git", "rev-parse", "main")
    request = tmp_path / request_name
    ccwuji(repo, "folder", "request", "a", f"rwt-{request_name}", str(request), "--paths", "a", "--actor", "test")
    for number in (1, 2):
        (request / "a/file").write_text(f"work {number}\n")
        ccwuji(request, "save", f"work {number}")
        assert "Wuji-Request: rwt-r-a" in command(request, "git", "log", "-1", "--format=%B").splitlines()
    ccwuji(request, "join")
    squash = ccwuji(repo, "squash", "a", "--message=change a", "--actor", "test")
    assert invoke(manifest, "approve", squash["change_id"], squash["commit"]) == 0
    cl.record_positions(team, {"refs/heads/main": base, "refs/heads/integration": base}, "test")
    assert invoke(manifest, "land-change", squash["change_id"]) == 0
    assert invoke(manifest, "land-verdict", "pass") == 0
    rows = [json.loads(line) for line in (team.dir / cl.PUBLISHED_FILE).read_text().splitlines()]
    row = next(row for row in rows if row["change_id"] == squash["change_id"])
    assert row.get("wos") == expected


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
