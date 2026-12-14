import json
import re

import pytest
from dan.zone.cmd_job_submit import cmd_job_submit
from dan.zone.cmd_test_run import cmd_test


@pytest.mark.parametrize("scope,edited", [
    pytest.param("pkg", False, id="zone-folder-proven"),
    pytest.param("pkg", True, id="zone-folder-unproven"),
    pytest.param("pkg/tests", False, id="non-zone-folder-proven"),
])
def test_ccjin_job_submit_ignores_whole_budget(fake_team_template, scope, edited):
    repo = fake_team_template()
    env = repo.ports.env
    key = f"one {scope}"
    env.pop("CODETEAM_BUILDQ_TICKET", None)
    env.update(ZONE_WHOLE_BUDGET="4", CODETEAM_BUILDQ_LAUNCH="/nonexistent")
    first = repo.run(cmd_test, "--key", key, "--scope", scope, "--", "true")
    assert first.returncode == 0, first.stdout + first.stderr
    if edited:
        repo.write("pkg/mod.py", "value = 1\n# edited\n")
    guard = repo.root / ".git/codeteam-test-guards.json"
    repo.files.write_atomic(guard, json.dumps({"checks": {}, "whole": {key: 4}, "grants": {}, "log": []}))

    result = repo.run(cmd_job_submit, "--class", "dev", "--wait", "auto", "--key", key,
                  "--scope", scope, "--", "true")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "REFUSED" not in result.stdout
    if edited:
        assert any(line.startswith("ccjin run ") and "pkg-test" in line.split()
                   for line in result.stdout.splitlines())
    elif scope == "pkg":
        assert "pkg-test  test  proven  answered from receipt " in result.stdout
        assert not re.search(r"^\d{8}-\d{6}-[0-9a-f]+$", result.stdout, re.MULTILINE)
        assert not repo.files.exists(repo.ports.queue)
    else:
        assert ("env CODETEAM_CCJIN_INNER=1 PYTHONDONTWRITEBYTECODE=1 true  command  proven  answered from receipt "
                in result.stdout)
        assert any(name.endswith(".json") for name in repo.files.list_folder(repo.ports.queue))
    assert json.loads(repo.files.read_text(guard))["whole"][key] == 4
