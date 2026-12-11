"""Land a squash with build output or work in the integration folder."""
import importlib
import json
import os
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_ccwuji_integration_move", run=None)
no_seat = importlib.import_module("land-v55-setup").no_seat
pytestmark = [pytest.mark.usefixtures("no_seat"),
              pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")]


def invoke(manifest, *args):
    try:
        result = cl.main([str(manifest), *args])
    except SystemExit as exc:
        return exc.code
    return 0 if result is None else result


@pytest.mark.parametrize("case", ["lockfile", "other dirt"])
def test_land_change_integration_move(ccwuji_sandbox, tmp_path, monkeypatch, capsys, case):
    _, command, ccwuji, make_repo = ccwuji_sandbox
    repo = make_repo("Test", ("a",), (), remote="remote.git")
    (repo / "a/Cargo.lock").write_text("base lock\n")
    command(repo, "git", "add", "a/Cargo.lock")
    command(repo, "git", "commit", "-m", "track lockfile")
    for branch in ("integration", "zone/a"):
        command(repo, "git", "branch", branch)
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\nbase = "main"\n'
                        '[[lanes]]\nname = "a"\npath = "a"\ntest = "true"\n'
                        '[land]\nv55 = true\nhistory = "ccwuji"\nseed_index = false\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    team = cl.Team(manifest, create=True)
    team.notify = Mock()
    monkeypatch.setattr(cl, "Team", lambda *args, **kwargs: team)
    cl.ensure_ccwuji_repo(team)
    base = command(repo, "git", "rev-parse", "refs/heads/integration")
    request = tmp_path / "request-a"
    ccwuji(repo, "folder", "request", "a", "r-a", str(request), "--paths", "a", "--actor", "test")
    (request / "a/Cargo.lock").write_text("landed lock\n")
    (request / "a/file").write_text("landed work\n")
    ccwuji(request, "save", "a work")
    ccwuji(request, "join")
    squash = ccwuji(repo, "squash", "a", "--message=change a", "--actor", "test")
    change = squash["change_id"]
    assert invoke(manifest, "approve", change, squash["commit"]) == 0
    cl.record_positions(team, {"refs/heads/main": base, "refs/heads/integration": base}, "test")
    landing = team.dir / cl.LANDING_FILE
    positions = team.dir / cl.POSITIONS_FILE
    before_positions = positions.read_bytes()
    folder = cl.integration_folder(team)
    dirty = folder / ("a/Cargo.lock" if case == "lockfile" else "a/file")
    dirty.write_text("build output\n" if case == "lockfile" else "uncommitted work\n")
    capsys.readouterr()
    result = invoke(manifest, "land-change", change)
    output = capsys.readouterr()
    after = command(repo, "git", "rev-parse", "refs/heads/integration")
    details = (result, base, after, output.out, output.err)

    if case == "lockfile":
        assert result == 0, details
        record = json.loads(landing.read_text())
        assert record["change_id"] == change
        assert record["position"] == after
        assert json.loads(positions.read_text())["refs"]["refs/heads/integration"] == after
        assert not cl.positions_hold(team)
        assert dirty.read_text() == "landed lock\n"
        assert command(folder, "git", "status", "--porcelain") == ""
    else:
        assert after == base, details
        assert result == 5, details
        assert "a/file" in output.err
        assert not landing.exists()
        assert positions.read_bytes() == before_positions
        assert dirty.read_text() == "uncommitted work\n"
