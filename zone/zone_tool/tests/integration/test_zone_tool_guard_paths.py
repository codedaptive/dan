"""Failed-run guards exercised through zone-tool job submit."""
import hashlib
import json
import shlex
from pathlib import Path

import pytest

TAIL = "FAIL pk/A/test_a.py (exit 1)"
CLEAR = "make zone-test-one DIR=pk/A/test_a.py"
FILES = ["pk/A/test_a.py"]
MULTI_TAIL = [
    "FAIL pk/A (exit 1, 2.0 s)",
    "test-one: run bash pk/A/tests/guard.sh",
    "ok   pk/A/tests/guard.sh (0.1 s)",
    "test-one: 1 legs ok, 1 failed: pk/A",
]
MULTI_LOG = "FAILED pk/A/test_a.py::test_a - assert False\n" + "\n".join(MULTI_TAIL) + "\n"


# files: the FAIL record's failing_files. clearing: the command a refused submit prints on a line of its own.
@pytest.mark.parametrize("key,tail,files,passed,allowed,clearing", [
    pytest.param("one pk/A group=unit", "FAIL {abs} (exit 1)", [], "one pk/A/test_a.py group=unit", True, None,
                 id="absolute-tail-relative-pass"),
    pytest.param("one pk/A", TAIL, [], "one {abs}", True, None, id="relative-tail-absolute-pass"),
    pytest.param("one pk/A", TAIL, [], "one ./pk/A/test_a.py", True, None, id="relative-tail-dot-pass"),
    pytest.param("one pk/A", TAIL, [], "deleted", True, None, id="deleted-failure"),
    pytest.param("one pk/A", TAIL, [], None, False, CLEAR, id="existing-failure"),
    pytest.param("one pk/A", (MULTI_TAIL, MULTI_LOG), [], None, False, CLEAR, id="pytest-failure-in-log"),
    pytest.param("one pk/A", (MULTI_TAIL, MULTI_LOG), [], "one pk/A/test_a.py", True, None,
                 id="pytest-failure-in-log-cleared"),
    pytest.param("one pk/A", (MULTI_TAIL, MULTI_LOG), [], "one pk/A/tests/guard.sh", False, CLEAR,
                 id="passing-script-pass-does-not-clear"),
    # A FAIL that names no existing path under DIR does not lock: no clearing command could be printed for it.
    pytest.param("one pk/A", "boom", [], None, True, None, id="unnamed-failure"),
    # failing_files name paths too, and a pass of the one printed clears it.
    pytest.param("one pk/A", "boom", FILES, None, False, CLEAR, id="failing-files-only"),
    pytest.param("one pk/A", "boom", FILES, "one pk/A/test_a.py", True, None, id="failing-files-only-cleared"),
    pytest.param("one pk/A group=integration test-group=integration", TAIL, [], None, False,
                 "GROUP=integration CODETEAM_TEST_GROUP=integration " + CLEAR, id="existing-failure-groups"),
    # D353: an env: word is not a filter, so the run is still whole, and a pass without it unlocks nothing.
    pytest.param("one pk/A env:MOOT_X=1", TAIL, [], None, False, "MOOT_X=1 " + CLEAR, id="env-word-is-whole"),
    pytest.param("one pk/A env:MOOT_X=1", TAIL, [], "one pk/A/test_a.py", False, "MOOT_X=1 " + CLEAR,
                 id="env-word-off-pass"),
    pytest.param("one pk/A --filter T env:MOOT_X=1", TAIL, [], None, True, None, id="filter-beside-env-word"),
    # A pass of the same DIR whose only extra word is env: is whole too (no filter), so it unlocks nothing.
    pytest.param("one pk/A env:MOOT_X=1", TAIL, [], "one pk/A   env:MOOT_X=1", False, "MOOT_X=1 " + CLEAR,
                 id="env-word-pass-is-not-a-filter"),
    pytest.param("one pk/A env:MOOT_X=1", TAIL, [], "one pk/A --filter T env:MOOT_X=1", True, None,
                 id="filtered-pass-with-env-word"),
    # The group words compare sorted: the same words in another order are the same groups.
    pytest.param("one pk/A group=integration env:MOOT_X=1", TAIL, [], "one pk/A/test_a.py env:MOOT_X=1 group=integration",
                 True, None, id="group-words-in-any-order"),
    pytest.param("one pk/A env:CODETEAM_KINDS_BY_NAME=1", "FAIL pk/A/integration/test_i.py (exit 1)", [],
                 None, False, "CODETEAM_KINDS_BY_NAME=1 make zone-test-one DIR=pk/A PYTEST_ARGS=-x",
                 id="other-kind-with-kinds"),
    pytest.param("one pk/A env:CODETEAM_KINDS_BY_NAME=1", "FAIL pk/A/integration/test_i.py (exit 1)", [],
                 "one pk/A pytest=-x env:CODETEAM_KINDS_BY_NAME=1", True, None, id="other-kind-cleared"),
    pytest.param("one pk/A", "FAIL pk/A/integration/test_i.py (exit 1)", [], None, False,
                 "make zone-test-one DIR=pk/A PYTEST_ARGS=-x", id="other-kind-without-kinds"),
    pytest.param("one pk/A group=integration env:CODETEAM_KINDS_BY_NAME=1", "FAIL pk/A/tests/guard.sh (exit 1)", [],
                 None, False, "CODETEAM_KINDS_BY_NAME=1 GROUP=integration make zone-test-one DIR=pk/A/tests/guard.sh",
                 id="other-kind-group-script"),
])
def test_submit_whole_after_failure(cli_repo, key, tail, files, passed, allowed, clearing):
    repo, env, tool, _ = cli_repo
    env.update(ZONE_CHECK="0", CODETEAM_BUILDQ_LAUNCH="/nonexistent")
    failure = repo / "pk/A/test_a.py"
    if isinstance(tail, str) and "pk/A/integration/test_i.py" in tail:
        (repo / "pk/A/integration").mkdir()
        (repo / "pk/A/integration/test_i.py").write_text("test\n")
    if isinstance(tail, tuple) or "pk/A/tests/guard.sh" in tail:
        (repo / "pk/A/tests").mkdir()
        (repo / "pk/A/tests/guard.sh").write_text(
            "exit 0\n" if isinstance(tail, tuple) else 'test "$GROUP" = integration\n')

    def save(record_key, result, time):
        path = repo / (".test-record-" + hashlib.sha256(record_key.encode()).hexdigest()[:12] + ".json")
        lines = (tail[0] if isinstance(tail, tuple) else [tail.format(abs=failure)]) if result == "FAIL" else []
        path.write_text(json.dumps({"key": record_key, "result": result, "time": time, "tail": lines,
                                    "failing_files": files if result == "FAIL" else []}))
        if result == "FAIL" and isinstance(tail, tuple):
            path.with_suffix(".log").write_text(tail[1])

    save(key, "FAIL", "2026-11-06T10:00:00+00:00")
    if passed == "deleted":
        failure.unlink()
    elif passed:
        save(passed.format(abs=failure), "PASS", "2026-11-06T10:05:00+00:00")
    result = tool("job", "submit", "--key", key, "--", "sh", "-c", "echo command-ran")
    assert result.returncode == (0 if allowed else 5), result.stdout + result.stderr
    assert ("REFUSED" in result.stdout) != allowed
    assert ("command-ran" in result.stdout.splitlines()) == allowed
    if clearing:
        assert f"  {clearing}" in result.stdout.splitlines(), result.stdout
    if clearing and isinstance(tail, str) and "pk/A/integration/test_i.py" in tail:
        narrow = "make zone-test-one DIR=pk/A/integration/test_i.py"
        if "env:CODETEAM_KINDS_BY_NAME=1" in key:
            assert not any(narrow in line for line in result.stdout.splitlines()), result.stdout
        else:
            assert f"  {narrow}" in result.stdout.splitlines(), result.stdout
    if isinstance(tail, tuple):
        assert "DIR=pk/A/tests/guard.sh" not in result.stdout
    elif "pk/A/tests/guard.sh" in tail:
        assert "PYTEST_ARGS=-x" not in result.stdout


def test_submit_check_exit_five_could_not_run(cli_repo, tmp_path):
    repo, env, tool, _ = cli_repo
    script = tmp_path / "check-five"
    script.write_text("#!/bin/sh\nprintf 'last-out\\n'\nprintf 'last-err\\n' >&2\nexit 5\n")
    script.chmod(0o755)
    env.update(ZONE_CHECK_CMD=shlex.quote(str(script)), CODETEAM_BUILDQ_LAUNCH="/nonexistent")
    result = tool("job", "submit", "--wait", "auto", "--key", "one pk/A", "--", "sh", "-c", "echo command-ran")
    assert result.returncode == 7
    assert "REFUSED" in result.stdout
    assert "could not run" in result.stdout
    assert "fails on this code" not in result.stdout
    assert "pk/A" not in json.loads((repo / ".git/codeteam-test-guards.json").read_text())["checks"]


@pytest.mark.parametrize("verb,zone,args,expected", [
    pytest.param("check", "Packages/VaultKit/", [], "Packages/VaultKit", id="check-lane-zone"),
    pytest.param("check", "", [], ".", id="check-empty-zone"),
    pytest.param("check", "Packages/VaultKit", [""], "Packages/VaultKit", id="check-empty-argument"),
    pytest.param("check", None, [], ".", id="check-no-zone"),
    pytest.param("check", "Packages/VaultKit", ["Packages/Other"], "Packages/Other", id="check-explicit-dir"),
    pytest.param("submit", "Packages/VaultKit/", [""], "Packages/VaultKit", id="submit-zone-empty-key"),
    pytest.param("submit", "Packages/VaultKit/", ["suite test-test-times"], "Packages/VaultKit", id="submit-zone-suite-key"),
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


def test_check_prints_verdict_and_full_output_path(cli_repo, tmp_path):
    repo, env, tool, _ = cli_repo
    script = tmp_path / "check-output"
    script.write_text("#!/bin/sh\ni=1\nwhile [ $i -le 50 ]; do echo line $i; i=$((i+1)); done\n"
                      "printf 'verdict-out\\n\\n\\n'\nprintf 'err-1\\nverdict-err\\n\\n' >&2\nexit 1\n")
    script.chmod(0o755)
    env["ZONE_CHECK_CMD"] = str(script)
    result = tool("check", "pk/A")
    assert result.returncode == 1
    assert "verdict-out" in result.stdout and "verdict-err" in result.stdout
    assert result.stdout.index("verdict-out") < result.stdout.index("verdict-err")
    assert not any(f"line {i}" in result.stdout.splitlines() for i in range(1, 51))
    prefix = "zone-check: full output: "
    paths = [line.removeprefix(prefix) for line in result.stdout.splitlines() if line.startswith(prefix)]
    assert len(paths) == 1
    output = (repo / Path(paths[0])).read_text()
    assert "line 1" in output and "err-1" in output
