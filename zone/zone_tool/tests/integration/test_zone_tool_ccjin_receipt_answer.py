import json
from pathlib import Path
import re

import pytest


@pytest.mark.parametrize("scope,edited", [
    pytest.param("pkg", False, id="zone-folder-proven"),
    pytest.param("pkg", True, id="zone-folder-unproven"),
    pytest.param("pkg/tests", False, id="non-zone-folder-proven"),
])
def test_ccjin_job_submit_ignores_whole_budget(jin_team, scope, edited):
    repo, env, tool, _, _ = jin_team
    key = f"one {scope}"
    env.pop("CODETEAM_BUILDQ_TICKET", None)
    env.update(ZONE_WHOLE_BUDGET="4", CODETEAM_BUILDQ_LAUNCH="/nonexistent")
    first = tool("test", "--key", key, "--scope", scope, "--", "true")
    assert first.returncode == 0, first.stdout + first.stderr
    if edited:
        (repo / "pkg/mod.py").write_text("value = 1\n# edited\n")
    guard = repo / ".git/codeteam-test-guards.json"
    guard.write_text(json.dumps({"checks": {}, "whole": {key: 4}, "grants": {}, "log": []}))

    result = tool("job", "submit", "--class", "dev", "--wait", "auto", "--key", key,
                  "--scope", scope, "--", "true")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "REFUSED" not in result.stdout
    if edited:
        assert any(line.startswith("ccjin run ") and "pkg-test" in line.split()
                   for line in result.stdout.splitlines())
    elif scope == "pkg":
        assert "pkg-test  test  proven  answered from receipt " in result.stdout
        assert not re.search(r"^\d{8}-\d{6}-[0-9a-f]+$", result.stdout, re.MULTILINE)
        assert not list(Path(env["CODETEAM_QUEUE_DIR"]).glob("*.json"))
    else:
        assert ("env CODETEAM_CCJIN_INNER=1 PYTHONDONTWRITEBYTECODE=1 true  command  proven  answered from receipt "
                in result.stdout)
        assert list(Path(env["CODETEAM_QUEUE_DIR"]).glob("*.json"))
    assert json.loads(guard.read_text())["whole"][key] == 4
