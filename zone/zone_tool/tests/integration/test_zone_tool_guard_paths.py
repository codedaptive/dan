"""Failed-run guards exercised through zone-tool job submit."""
import hashlib
import json

import pytest

TAIL = "FAIL pk/A/test_a.py (exit 1)"


@pytest.mark.parametrize("key,tail,passed,allowed", [
    pytest.param("one pk/A group=unit", "FAIL {abs} (exit 1)", "one pk/A/test_a.py group=unit", True,
                 id="absolute-tail-relative-pass"),
    pytest.param("one pk/A", TAIL, "one {abs}", True, id="relative-tail-absolute-pass"),
    pytest.param("one pk/A", TAIL, "one ./pk/A/test_a.py", True, id="relative-tail-dot-pass"),
    pytest.param("one pk/A", TAIL, "deleted", True, id="deleted-failure"),
    pytest.param("one pk/A", TAIL, None, False, id="existing-failure"),
    pytest.param("one pk/A", "boom", None, False, id="unnamed-failure"),
    # D353: an env: word is not a filter, so the run is still whole, and a pass without it unlocks nothing.
    pytest.param("one pk/A env:MOOT_X=1", TAIL, None, False, id="env-word-is-whole"),
    pytest.param("one pk/A env:MOOT_X=1", TAIL, "one pk/A/test_a.py", False, id="env-word-off-pass"),
    pytest.param("one pk/A --filter T env:MOOT_X=1", TAIL, None, True, id="filter-beside-env-word"),
    # A pass of the same DIR whose only extra word is env: is whole too (no filter), so it unlocks nothing.
    pytest.param("one pk/A env:MOOT_X=1", TAIL, "one pk/A   env:MOOT_X=1", False, id="env-word-pass-is-not-a-filter"),
    pytest.param("one pk/A env:MOOT_X=1", TAIL, "one pk/A --filter T env:MOOT_X=1", True, id="filtered-pass-with-env-word"),
    # The group words compare sorted: the same words in another order are the same groups.
    pytest.param("one pk/A group=integration env:MOOT_X=1", TAIL, "one pk/A/test_a.py env:MOOT_X=1 group=integration",
                 True, id="group-words-in-any-order"),
])
def test_submit_whole_after_failure(cli_repo, key, tail, passed, allowed):
    repo, env, tool, _ = cli_repo
    env.update(ZONE_CHECK="0", CODETEAM_BUILDQ_LAUNCH="/nonexistent")
    failure = repo / "pk/A/test_a.py"

    def save(record_key, result, time):
        path = repo / (".test-record-" + hashlib.sha256(record_key.encode()).hexdigest()[:12] + ".json")
        lines = [tail.format(abs=failure)] if result == "FAIL" else []
        path.write_text(json.dumps({"key": record_key, "result": result, "time": time, "tail": lines}))

    save(key, "FAIL", "2026-11-06T10:00:00+00:00")
    if passed == "deleted":
        failure.unlink()
    elif passed:
        save(passed.format(abs=failure), "PASS", "2026-11-06T10:05:00+00:00")
    result = tool("job", "submit", "--key", key, "--", "sh", "-c", "echo command-ran")
    assert result.returncode == (0 if allowed else 5), result.stdout + result.stderr
    assert ("REFUSED" in result.stdout) != allowed
    assert ("command-ran" in result.stdout.splitlines()) == allowed


@pytest.mark.parametrize("verb,zone,args,expected", [
    pytest.param("check", "Packages/VaultKit/", [], "Packages/VaultKit", id="check-lane-zone"),
    pytest.param("check", ".", [], ".", id="check-root-zone"),
    pytest.param("check", "", [], ".", id="check-empty-zone"),
    pytest.param("check", "Packages/VaultKit", [""], "Packages/VaultKit", id="check-empty-argument"),
    pytest.param("check", None, [], ".", id="check-no-zone"),
    pytest.param("check", "Packages/VaultKit", ["Packages/Other"], "Packages/Other", id="check-explicit-dir"),
    pytest.param("submit", "Packages/VaultKit/", [""], "Packages/VaultKit", id="submit-zone-empty-key"),
    pytest.param("submit", "Packages/VaultKit/", ["suite test-test-times"], "Packages/VaultKit", id="submit-zone-suite-key"),
    pytest.param("submit", ".", [""], ".", id="submit-root-empty-key"),
    pytest.param("submit", ".", ["suite test-test-times"], ".", id="submit-root-suite-key"),
    pytest.param("submit", None, [""], ".", id="submit-unset-empty-key"),
    pytest.param("submit", None, ["suite test-test-times"], ".", id="submit-unset-suite-key"),
    pytest.param("submit", "Packages/VaultKit", ["one Packages/VaultKit/Tests/Integration group=integration"],
                 "Packages/VaultKit/Tests/Integration", id="submit-key-dir"),
])
def test_check_dir(cli_repo, tmp_path, verb, zone, args, expected):
    """The check's DIR: the argument or the key's DIR, else the lane's zone (CODETEAM_ZONE, . when it names none)."""
    _, env, tool, _ = cli_repo
    log = tmp_path / "dir.log"
    env.update(CODETEAM_BUILDQ_LAUNCH="/nonexistent", ZONE_CHECK_CMD=f"printf '%s\\n' \"$DIR\" > '{log}'; :")
    if zone is not None:
        env["CODETEAM_ZONE"] = zone
    command = ["check", *args] if verb == "check" else ["job", "submit", "--key", *args, "--", "true"]
    result = tool(*command)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "REFUSED" not in result.stdout
    assert log.read_text().strip() == expected
