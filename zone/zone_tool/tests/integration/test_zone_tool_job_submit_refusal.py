import hashlib
import json
import os
import shlex

import pytest

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.mark.parametrize("case,key,clearing", [
    pytest.param("check", "one dirty", "make zone-check DIR=dirty", id="type-check"),
    pytest.param("failed", "one pk/A", "make zone-test-one DIR=pk/A/test_a.py", id="failed-whole"),
    pytest.param("failed", "one pk/A group=integration test-group=integration",
                 "GROUP=integration CODETEAM_TEST_GROUP=integration make zone-test-one DIR=pk/A/test_a.py",
                 id="failed-whole-groups"),
    pytest.param("budget", "one pk/A", None, id="whole-budget"),
])
def test_job_submit_refusal_names_its_clearing_command(cli_repo, tmp_path, case, key, clearing):
    repo, env, tool, _ = cli_repo
    env["CODETEAM_BUILDQ_LAUNCH"] = "/nonexistent"
    if case == "check":
        linter = tmp_path / "linter"
        linter.write_text("#!/bin/sh\necho 'warning: this looks wrong'\n"
                          "echo '  --> dirty/x.rs:1:1'\nexit 1\n")
        linter.chmod(0o755)
        env["ZONE_CHECK_CMD"] = shlex.quote(str(linter))
    else:
        env["ZONE_CHECK"] = "0"
        if case == "failed":
            record = repo / (".test-record-" + hashlib.sha256(key.encode()).hexdigest()[:12] + ".json")
            record.write_text(json.dumps({"key": key, "result": "FAIL", "time": "2026-11-06T10:00:00+00:00",
                                          "tail": ["FAIL pk/A/test_a.py (exit 1)"]}))
        else:
            (tmp_path / "wo").mkdir()
            request = tmp_path / "wo" / "repo"
            repo.rename(request)
            repo.symlink_to(request, target_is_directory=True)
            (request / ".git/codeteam-test-guards.json").write_text(json.dumps(
                {"checks": {}, "whole": {key: 4}, "grants": {}, "log": []}))
            clearing = f"zone-tool grant {request} '{key}' --reason"

    result = tool("job", "submit", "--class", "dev", "--key", key, "--", "sh", "-c", "true")
    assert result.returncode == 5, result.stdout + result.stderr
    assert "REFUSED" in result.stdout
    assert clearing in result.stdout
    if case == "check":
        assert "warning: this looks wrong" in result.stdout
        assert "--> dirty/x.rs:1:1" in result.stdout
    assert not (tmp_path / "queue").exists()
