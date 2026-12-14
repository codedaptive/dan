"""The installed ccjin is selected on PATH when ZONE_CCJIN is absent."""
import os
from pathlib import Path


def test_ccjin_team_test(jin_team):
    repo, env, tool, _, _ = jin_team
    env.pop("CODETEAM_TEST_GROUP")
    env["PATH"] = str(Path(env.pop("ZONE_CCJIN")).parent) + os.pathsep + env["PATH"]
    selected = "pkg-test"
    result = tool("test", "--key", "one pkg", "--scope", "pkg", "--", "sh", "-c", "touch ran; exit 7")
    assert result.returncode == 0, result.stdout + result.stderr
    lines = result.stdout.splitlines()
    assert any(line.startswith("ccjin run ") and selected in line.split() and "--json" not in line for line in lines)
    assert f"{selected}  test  proven  ran " in result.stdout
    assert not (repo / "ran").exists()
    assert not list(repo.rglob(".test-record*"))
    assert not (repo / ".git/zone-test-commits.jsonl").exists()
