"""Failed-run guards exercised through zone-tool job submit."""
import hashlib
import json
import os
import shlex

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration", reason="integration group only",
)


@pytest.mark.parametrize("case,allowed", [
    pytest.param("absolute-tail", True, id="absolute-tail-relative-pass"),
    pytest.param("absolute-pass", True, id="relative-tail-absolute-pass"),
    pytest.param("dot-pass", True, id="relative-tail-dot-pass"),
    pytest.param("deleted", True, id="deleted-failure"),
    pytest.param("existing", False, id="existing-failure"),
    pytest.param("unnamed", True, id="unnamed-failure"),
    pytest.param("failing-files-only", False, id="failing-files-only"),
    pytest.param("failing-files-only-cleared", True, id="failing-files-only-cleared"),
])
def test_submit_whole_after_failure(cli_repo, case, allowed):
    repo, env, tool, _ = cli_repo
    env["ZONE_CHECK"] = "0"
    env["CODETEAM_BUILDQ_LAUNCH"] = "/nonexistent"
    failure = repo / "pk/A/test_a.py"
    if case == "deleted":
        failure.unlink()
    key = "one pk/A group=unit" if case == "absolute-tail" else "one pk/A"
    tail = "boom" if case in ("unnamed", "failing-files-only", "failing-files-only-cleared") else f"FAIL {failure if case == 'absolute-tail' else 'pk/A/test_a.py'} (exit 1)"

    def save(record_key, result, time, lines):
        path = repo / (".test-record-" + hashlib.sha256(record_key.encode()).hexdigest()[:12] + ".json")
        failing_files = ["pk/A/test_a.py"] if case.startswith("failing-files-only") and result == "FAIL" else []
        path.write_text(json.dumps({"key": record_key, "result": result, "time": time, "tail": lines,
                                    **({"failing_files": failing_files} if case == "unnamed" or failing_files else {})}))

    save(key, "FAIL", "2026-11-06T10:00:00+00:00", [tail])
    if case in ("absolute-tail", "absolute-pass", "dot-pass", "failing-files-only-cleared"):
        narrow = str(failure) if case == "absolute-pass" else "./pk/A/test_a.py" if case == "dot-pass" else "pk/A/test_a.py"
        pass_key = f"one {narrow}" + (" group=unit" if case == "absolute-tail" else "")
        save(pass_key, "PASS", "2026-11-06T10:05:00+00:00", [])
    result = tool("job", "submit", "--key", key, "--", "sh", "-c", "echo command-ran")
    assert result.returncode == (0 if allowed else 5), result.stdout + result.stderr
    assert ("REFUSED" in result.stdout) != allowed
    if case == "failing-files-only":
        assert "make zone-test-one DIR=pk/A/test_a.py" in result.stdout
    assert ("command-ran" in result.stdout.splitlines()) == allowed


@pytest.mark.parametrize("zone,key,expected", [
    pytest.param("Packages/VaultKit/", "", "Packages/VaultKit", id="zone-empty-key"),
    pytest.param("Packages/VaultKit/", "suite test-test-times", "Packages/VaultKit", id="zone-suite-key"),
    pytest.param(".", "", ".", id="root-empty-key"),
    pytest.param(".", "suite test-test-times", ".", id="root-suite-key"),
    pytest.param("", "", ".", id="unset-empty-key"),
    pytest.param("", "suite test-test-times", ".", id="unset-suite-key"),
    pytest.param("Packages/VaultKit", "one Packages/VaultKit/Tests/Integration group=integration",
                 "Packages/VaultKit/Tests/Integration", id="key-dir"),
])
def test_submit_check_dir(cli_repo, tmp_path, zone, key, expected):
    _, env, tool, _ = cli_repo
    log = tmp_path / "dir.log"
    env["CODETEAM_BUILDQ_LAUNCH"] = "/nonexistent"
    env["ZONE_CHECK_CMD"] = f"printf '%s\\n' \"$DIR\" > {shlex.quote(str(log))}; :"
    if zone:
        env["CODETEAM_ZONE"] = zone
    result = tool("job", "submit", "--key", key, "--", "true")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "REFUSED" not in result.stdout
    assert log.read_text().strip() == expected
