"""land-verdict fail on a two-member batch on a real ccwuji team: the whole batch backs out to the base in one reset
(SPEC v5.5 §11, To the base), and the standing member lands again and waits for a full G7."""
import importlib
import json
import os
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_ccwuji_verdict_fail", run=None)
no_seat = importlib.import_module("land-v55-setup").no_seat
pytestmark = [pytest.mark.usefixtures("no_seat"),
              pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")]


def invoke(manifest, *args):
    try:
        result = cl.main([str(manifest), *args])
    except SystemExit as exc:
        return exc.code
    return 0 if result is None else result


def test_verdict_fail_backs_out_whole_batch(ccwuji_sandbox, tmp_path, monkeypatch, capsys):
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

    assert invoke(manifest, "land-change", "--all") == 0
    landing = team.dir / cl.LANDING_FILE
    record = json.loads(landing.read_text())
    assert [member["change_id"] for member in record["batch"]] == [a, b]
    # G7's run of b's lane failed on b's file (what g7-run records).
    record["g7_failures"] = [{"step": "tests b", "check": None, "tests": ["b/file:1 boom"]}]
    landing.write_text(json.dumps(record))
    team.notify.reset_mock()
    capsys.readouterr()
    # Spies that pass through to the real back-out and the real positions record.
    back_out = Mock(wraps=cl.codeteam_jj.reset_integration)
    monkeypatch.setattr(cl.codeteam_jj, "reset_integration", back_out)
    recorded = Mock(wraps=cl.record_positions)
    monkeypatch.setattr(cl, "record_positions", recorded)

    assert invoke(manifest, "land-verdict", "fail", "--failure", "b/file:1 boom") == 0

    assert f"failed {b}: integration back on {base}; back to zone/b" in capsys.readouterr().out
    assert [call.args[2] for call in back_out.call_args_list] == [base]
    assert recorded.call_args_list[0].args[1:] == ({"refs/heads/integration": base}, "land-verdict")
    waiting = json.loads(landing.read_text())
    assert (waiting["change_id"], "batch" in waiting, "g7_check_again" in waiting) == (a, False, False)
    assert waiting["g7"]
    tip = command(repo, "git", "rev-parse", "integration")
    assert waiting["position"] == tip
    assert command(repo, "git", "rev-parse", f"{tip}^1") == base
    assert command(repo, "git", "show", "integration:a/file") == "a work"
    assert command(repo, "git", "show", "integration:b/file") == "b"  # the seed's text: b's work is off
    assert [call.args[0] for call in team.notify.call_args_list if call.args[1] == "REQUEST"] == ["Coord-b"]
    assert invoke(manifest, "land-change", "--all") == 5
    refusal = capsys.readouterr().err
    assert f"land-change: {a} is landed and waits for its verdict" in refusal and b not in refusal

if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
