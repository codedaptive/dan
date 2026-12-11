"""Back out a waiting batch on a real, isolated ccwuji team (SPEC v5.5 §11)."""
import importlib
import json
import os
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_ccwuji_back_out", run=None)
no_seat = importlib.import_module("land-v55-setup").no_seat
pytestmark = [pytest.mark.usefixtures("no_seat"),
              pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")]


def invoke(manifest, *args):
    try:
        result = cl.main([str(manifest), *args])
    except SystemExit as exc:
        return exc.code
    return 0 if result is None else result


@pytest.mark.parametrize("case", ["reland", "no-landing", "g7-started", "hold-b", "hold-both", "unknown-second-hold",
                                  "reset-fails"])
def test_back_out(ccwuji_sandbox, tmp_path, monkeypatch, case):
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
    team.notify = Mock()
    monkeypatch.setattr(cl, "Team", lambda *args, **kwargs: team)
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
    a, b = squashes["a"]["change_id"], squashes["b"]["change_id"]
    landing, holds, positions = (team.dir / name for name in (cl.LANDING_FILE, cl.HOLDS_FILE, cl.POSITIONS_FILE))

    if case != "no-landing":
        assert invoke(manifest, "land-change", "--all") == 0
        record = json.loads(landing.read_text())
        assert [member["change_id"] for member in record["batch"]] == [a, b]
        assert record["base"] == base
    if case == "g7-started":
        record["g7"] = [{"step": "ok", "command": "true"}]
        landing.write_text(json.dumps(record))
        assert invoke(manifest, "g7-run") == 0
    if case == "reset-fails":
        record["base"] = record["position"]
        landing.write_text(json.dumps(record))

    before_tip = command(repo, "git", "rev-parse", "integration")
    before_landing = landing.read_bytes() if landing.exists() else None
    before_positions = positions.read_bytes()
    before_holds = holds.read_bytes() if holds.exists() else None
    options = []
    if case in ("g7-started", "hold-b", "hold-both"):
        options = ["--hold", b, "--because", "needs a fix"]
    if case == "hold-both":
        options += ["--hold", a, "--because", "needs review"]
    if case == "unknown-second-hold":
        options = ["--hold", b, "--because", "x", "--hold", "nonexistent-change", "--because", "y"]
    if case == "reset-fails":
        options = ["--hold", b, "--because", "x"]
    exit_code = invoke(manifest, "back-out", *options)
    if case == "reset-fails":
        assert exit_code == 1
        assert (holds.read_bytes() if holds.exists() else None) == before_holds
        assert b not in (json.loads(holds.read_text()) if holds.exists() else {})
        assert positions.read_bytes() == before_positions
        assert landing.read_bytes() == before_landing
        return
    if case in ("no-landing", "g7-started", "unknown-second-hold"):
        assert exit_code == 5
        assert (holds.read_bytes() if holds.exists() else None) == before_holds
        assert command(repo, "git", "rev-parse", "integration") == before_tip
        assert (landing.read_bytes() if landing.exists() else None) == before_landing
        assert positions.read_bytes() == before_positions
        if case == "g7-started":
            assert json.loads(landing.read_text())["g7_started"]
        return

    assert exit_code == 0
    assert command(repo, "git", "rev-parse", "integration") == base
    assert not landing.exists()
    recorded = json.loads(positions.read_text())
    assert recorded["refs"]["refs/heads/integration"] == base
    assert recorded["by"] == "back-out"
    if case == "reland":
        assert invoke(manifest, "land-change", a) == 0
        waiting = json.loads(landing.read_text())
        assert waiting["change_id"] == a
        assert waiting["position"] == command(repo, "git", "rev-parse", "integration")
        assert waiting["g7"]
        return

    held = json.loads(holds.read_text())
    assert held[b]["zone"] == "b"
    assert held[b]["because"] == "needs a fix"
    if case == "hold-both":
        assert held[a]["zone"] == "a"
        assert held[a]["because"] == "needs review"
        return
    assert invoke(manifest, "land-change", b) == 5
    assert command(repo, "git", "rev-parse", "integration") == base
    assert not landing.exists()
    assert invoke(manifest, "land-change", "--all") == 0
    waiting = json.loads(landing.read_text())
    assert waiting["change_id"] == a
    assert command(repo, "git", "show", "integration:a/file") == "a work"
    assert command(repo, "git", "show", "integration:b/file") == "b"


def test_back_out_split_batch(ccwuji_sandbox, tmp_path, monkeypatch, capsys):
    _, command, ccwuji, make_repo = ccwuji_sandbox
    repo = make_repo("Test", ("a",), ("integration", "zone/a", "zone/b"), remote="remote.git")
    command(repo, "git", "config", "user.name", "Test")
    command(repo, "git", "config", "user.email", "test@example.invalid")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\nbase = "main"\n'
                        '[[lanes]]\nname = "a"\npath = "a"\ntest = "true"\n'
                        '[[lanes]]\nname = "b"\npath = "a"\ntest = "true"\n'
                        '[land]\nv55 = true\nhistory = "ccwuji"\nseed_index = false\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    team = cl.Team(manifest, create=True)
    team.notify = Mock()
    monkeypatch.setattr(cl, "Team", lambda *args, **kwargs: team)
    cl.ensure_ccwuji_repo(team)
    base = command(repo, "git", "rev-parse", "main")
    changes = {}
    for zone in ("a", "b"):
        request = tmp_path / f"request-{zone}"
        ccwuji(repo, "folder", "request", zone, f"r-{zone}", str(request), "--paths", "a", "--actor", "test")
        (request / "a/file").write_text(f"{zone} work\n")
        ccwuji(request, "save", f"{zone} work")
        ccwuji(request, "join")
        squash = ccwuji(repo, "squash", zone, f"--message=change {zone}", "--actor", "test")
        changes[zone] = squash["change_id"]
        assert invoke(manifest, "approve", squash["change_id"], squash["commit"]) == 0
    cl.record_positions(team, {"refs/heads/main": base, "refs/heads/integration": base}, "test")
    landing, positions = (team.dir / name for name in (cl.LANDING_FILE, cl.POSITIONS_FILE))

    assert invoke(manifest, "land-change", "--all") == 0
    record = json.loads(landing.read_text())
    assert record["change_id"] == changes["a"]
    assert record["position"] == command(repo, "git", "rev-parse", "integration")
    output = capsys.readouterr().out.split()
    assert "conflicted" in output
    assert f'{changes["b"]}:' in output
    assert json.loads(landing.read_text())["changed"] == ["a/file"]

    assert invoke(manifest, "back-out") == 0
    assert command(repo, "git", "rev-parse", "integration") == base
    assert not landing.exists()
    recorded = json.loads(positions.read_text())
    assert recorded["refs"]["refs/heads/integration"] == base
    assert recorded["by"] == "back-out"
    assert invoke(manifest, "land-change", changes["a"]) == 0
    assert json.loads(landing.read_text())["change_id"] == changes["a"]
    assert command(repo, "git", "show", "integration:a/file") == "a work"
