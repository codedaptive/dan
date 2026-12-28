# codechi:test zit
"""Failed-run guards exercised through zone-tool job submit."""
import hashlib
import json
import shlex
from pathlib import Path

import pytest
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.zone.cmd_check import cmd_check
from dan.zone.cmd_job_submit import cmd_job_submit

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
    pytest.param("one pk/A", "boom", [], None, True, None, id="unnamed-failure"),
    pytest.param("one pk/A", "boom", FILES, None, False, CLEAR, id="failing-files-only"),
    pytest.param("one pk/A", "boom", FILES, "one pk/A/test_a.py", True, None, id="failing-files-only-cleared"),
    pytest.param("one pk/A group=integration test-group=integration", TAIL, [], None, False,
                 f"GROUP=integration {env_name('CODETEAM_TEST_GROUP')}=integration " + CLEAR, id="existing-failure-groups"),
    pytest.param("one pk/A env:MOOT_X=1", TAIL, [], None, False, "MOOT_X=1 " + CLEAR, id="env-word-is-whole"),
    pytest.param("one pk/A env:MOOT_X=1", TAIL, [], "one pk/A/test_a.py", False, "MOOT_X=1 " + CLEAR,
                 id="env-word-off-pass"),
    pytest.param("one pk/A --filter T env:MOOT_X=1", TAIL, [], None, True, None, id="filter-beside-env-word"),
    pytest.param("one pk/A env:MOOT_X=1", TAIL, [], "one pk/A   env:MOOT_X=1", False, "MOOT_X=1 " + CLEAR,
                 id="env-word-pass-is-not-a-filter"),
    pytest.param("one pk/A env:MOOT_X=1", TAIL, [], "one pk/A --filter T env:MOOT_X=1", True, None,
                 id="filtered-pass-with-env-word"),
    pytest.param("one pk/A group=integration env:MOOT_X=1", TAIL, [], "one pk/A/test_a.py env:MOOT_X=1 group=integration",
                 True, None, id="group-words-in-any-order"),
    pytest.param(f"one pk/A env:{env_name('CODETEAM_KINDS_BY_NAME')}=1", "FAIL pk/A/integration/test_i.py (exit 1)", [],
                 None, False, f"{env_name('CODETEAM_KINDS_BY_NAME')}=1 make zone-test-one DIR=pk/A PYTEST_ARGS=-x",
                 id="other-kind-with-kinds"),
    pytest.param(f"one pk/A env:{env_name('CODETEAM_KINDS_BY_NAME')}=1", "FAIL pk/A/integration/test_i.py (exit 1)", [],
                 f"one pk/A pytest=-x env:{env_name('CODETEAM_KINDS_BY_NAME')}=1", True, None, id="other-kind-cleared"),
    pytest.param("one pk/A", "FAIL pk/A/integration/test_i.py (exit 1)", [], None, False,
                 "make zone-test-one DIR=pk/A PYTEST_ARGS=-x", id="other-kind-without-kinds"),
    pytest.param(f"one pk/A group=integration env:{env_name('CODETEAM_KINDS_BY_NAME')}=1", "FAIL pk/A/tests/guard.sh (exit 1)", [],
                 None, False, f"{env_name('CODETEAM_KINDS_BY_NAME')}=1 GROUP=integration make zone-test-one DIR=pk/A/tests/guard.sh",
                 id="other-kind-group-script"),
    pytest.param("one crates/folders", "FAIL crates/folders/tests/folders/repeat.rs (exit 1)", [],
                 (None, True), False,
                 f"{env_name('CODETEAM_TEST_GROUP')}=unit make zone-test-one DIR=crates/folders GROUP=unit CARGO_TEST_ARGS='--test folders repeat::'",
                 id="rust-nested-own-makefile"),
    pytest.param("one crates/folders", "FAIL crates/folders/tests/folders/repeat.rs (exit 1)", [],
                 ("one crates/folders --test folders repeat::", True), True, None, id="rust-nested-cleared"),
    pytest.param("one crates/folders", "FAIL crates/folders/tests/folders/repeat.rs (exit 1)", [],
                 ("one crates/folders/tests/folders repeat:: test-group=integration", True), False,
                 f"{env_name('CODETEAM_TEST_GROUP')}=unit make zone-test-one DIR=crates/folders GROUP=unit CARGO_TEST_ARGS='--test folders repeat::'",
                 id="rust-nested-old-line-other-group"),
    pytest.param("one crates/folders", "FAIL crates/folders/tests/folders/smoke.rs (exit 1)", [],
                 (None, True), False, f"{env_name('CODETEAM_TEST_GROUP')}=unit make zone-test-one DIR=crates/folders GROUP=unit CARGO_TEST_ARGS='--test smoke'",
                 id="rust-test-root-own-makefile"),
    pytest.param("one crates/folders", "FAIL crates/folders/tests/folders/smoke.rs (exit 1)", [],
                 ("one crates/folders --test smoke", True), True, None, id="rust-test-root-cleared"),
    pytest.param("one crates/folders", "FAIL crates/folders/tests/folders/repeat.rs (exit 1)", [],
                 (None, False), True, None, id="rust-nested-no-makefile"),
    pytest.param("one crates/folders", "FAIL crates/folders/tests/repeat.rs (exit 1)", [],
                 (None, True), False, "make zone-test-one DIR=crates/folders/tests/repeat.rs",
                 id="rust-top-level-own-makefile"),
    pytest.param("one crates/folders/tests", "FAIL crates/folders/tests/repeat.rs (exit 1)", [],
                 (None, False), False, "make zone-test-one DIR=crates/folders/tests/repeat",
                 id="rust-top-level-non-own-unit-line"),
    pytest.param("one crates/folders/tests group=integration", "FAIL crates/folders/tests/repeat.rs (exit 1)", [],
                 (None, False), False, "GROUP=integration make zone-test-one DIR=crates/folders/tests/repeat",
                 id="rust-top-level-non-own-integration-line"),
    pytest.param("one crates/folders/tests group=validation", "FAIL crates/folders/tests/repeat.rs (exit 1)", [],
                 (None, False), False, "only a validation run clears crates/folders/tests/repeat.rs: validation runs after landing, not in the zone",
                 id="rust-top-level-non-own-validation-no-line"),
    pytest.param("one crates/folders/tests test-group=validation", "FAIL crates/folders/tests/repeat.rs (exit 1)", [],
                 (None, True), False, "only a validation run clears crates/folders/tests/repeat.rs: validation runs after landing, not in the zone",
                 id="rust-top-level-own-test-group-validation-no-line"),
    pytest.param("one crates/folders/tests", "FAIL crates/folders/tests/repeat.rs (exit 1)", [],
                 ("one crates/folders/tests/repeat", False), True, None,
                 id="rust-top-level-non-own-unit-cleared"),
    pytest.param("one . group=validation", "FAIL crates/folders/tests/folders/repeat.rs (exit 1)", [],
                 (None, True), False, "only a validation run clears crates/folders/tests/folders/repeat.rs: validation runs after landing, not in the zone",
                 id="rust-nested-validation-no-line"),
    pytest.param("one . group=validation", "FAIL crates/folders/tests/folders/smoke.rs (exit 1)", [],
                 (None, True), False, "only a validation run clears crates/folders/tests/folders/smoke.rs: validation runs after landing, not in the zone",
                 id="rust-test-root-validation-no-line"),
    pytest.param("one . test-group=validation", "FAIL crates/folders/tests/folders/repeat.rs (exit 1)", [],
                 (None, True), False, "only a validation run clears crates/folders/tests/folders/repeat.rs: validation runs after landing, not in the zone",
                 id="rust-nested-test-group-validation-no-line"),
    pytest.param("one . group=integration", "FAIL crates/folders/tests/folders/repeat.rs (exit 1)", [],
                 (None, True), False, "GROUP=integration make zone-test-one DIR=crates/folders/tests/folders/repeat.rs",
                 id="rust-nested-wider-integration-line"),
    pytest.param("one . group=integration", "FAIL crates/folders/tests/folders/smoke.rs (exit 1)", [],
                 (None, True), False, "GROUP=integration make zone-test-one DIR=crates/folders/tests/folders/smoke.rs",
                 id="rust-test-root-wider-integration-line"),
    pytest.param("one . test-group=integration", "FAIL crates/folders/tests/folders/repeat.rs (exit 1)", [],
                 (None, True), False, f"{env_name('CODETEAM_TEST_GROUP')}=integration make zone-test-one DIR=crates/folders/tests/folders/repeat.rs",
                 id="rust-nested-wider-test-group-line"),
    pytest.param("one . group=integration", "FAIL crates/folders/tests/folders/repeat.rs (exit 1)", [],
                 ("one crates/folders/tests/folders/repeat.rs test-group=integration", True), True, None,
                 id="rust-nested-wider-integration-cleared"),
    pytest.param("one . group=integration", "FAIL crates/folders/tests/folders/smoke.rs (exit 1)", [],
                 ("one crates/folders/tests/folders/smoke.rs test-group=integration", True), True, None,
                 id="rust-test-root-wider-integration-cleared"),
])
def test_submit_whole_after_failure(checkout, key, tail, files, passed, allowed, clearing):
    repo, env = checkout.root, checkout.ports.env
    env.update({"ZONE_CHECK": "0", env_name("CODETEAM_BUILDQ_LAUNCH"): "/nonexistent"})
    failure = repo / "pk/A/test_a.py"
    if isinstance(passed, tuple):
        passed, own_makefile = passed
        checkout.write(tail.split()[1], "test\n")
        if tail.split()[1] == "crates/folders/tests/repeat.rs" and not own_makefile:
            checkout.write("crates/folders/Cargo.toml", '[package]\nname = "folders"\n')
        if tail.split()[1] in ("crates/folders/tests/folders/repeat.rs", "crates/folders/tests/folders/smoke.rs"):
            manifest = '[package]\nname = "folders"\n'
            if tail.split()[1] == "crates/folders/tests/folders/smoke.rs":
                manifest += '\n[[test]]\nname = "smoke"\npath = "tests/folders/smoke.rs"\n'
            checkout.write("crates/folders/Cargo.toml", manifest)
            checkout.write("crates/folders/tests/folders/main.rs", "mod repeat;\n")
        if own_makefile:
            checkout.write("Makefile", "test-one:\n\t@true\n")
    if isinstance(tail, str) and "pk/A/integration/test_i.py" in tail:
        checkout.write("pk/A/integration/test_i.py", "test\n")
    if isinstance(tail, tuple) or "pk/A/tests/guard.sh" in tail:
        checkout.write("pk/A/tests/guard.sh",
            "exit 0\n" if isinstance(tail, tuple) else 'test "$GROUP" = integration\n')

    def save(record_key, result, time):
        path = repo / (".test-record-" + hashlib.sha256(record_key.encode()).hexdigest()[:12] + ".json")
        lines = (tail[0] if isinstance(tail, tuple) else [tail.format(abs=failure)]) if result == "FAIL" else []
        checkout.files.write_atomic(path, json.dumps({"key": record_key, "result": result, "time": time, "tail": lines,
                                    "failing_files": files if result == "FAIL" else []}))
        if result == "FAIL" and isinstance(tail, tuple):
            checkout.files.write_atomic(path.with_suffix(".log"), tail[1])

    save(key, "FAIL", "2026-11-06T10:00:00+00:00")
    if passed == "deleted":
        checkout.remove("pk/A/test_a.py")
    elif passed:
        save(passed.format(abs=failure), "PASS", "2026-11-06T10:05:00+00:00")
    result = checkout.run(cmd_job_submit, "--key", key, "--", "sh", "-c", "echo command-ran")
    assert result.returncode == (0 if allowed else 5), result.stdout + result.stderr
    assert ("REFUSED" in result.stdout) != allowed
    assert ("command-ran" in result.stdout.splitlines()) == allowed
    if clearing:
        assert f"  {clearing}" in result.stdout.splitlines(), result.stdout
        if key.split()[1] == "crates/folders/tests" and tail == "FAIL crates/folders/tests/repeat.rs (exit 1)":
            assert f"  {clearing}.rs" not in result.stdout.splitlines(), result.stdout
    if "group=validation" in key:
        assert result.stdout.splitlines().count(f"  {clearing}") == 1, result.stdout
        assert not any("make zone-test-one" in line for line in result.stdout.splitlines()), result.stdout
    if "group=integration" not in key and isinstance(tail, str) and any(path in tail for path in (
        "crates/folders/tests/folders/repeat.rs", "crates/folders/tests/folders/smoke.rs"
    )):
        assert f"DIR={tail.split()[1]}" not in result.stdout
    if clearing and isinstance(tail, str) and "pk/A/integration/test_i.py" in tail:
        narrow = "make zone-test-one DIR=pk/A/integration/test_i.py"
        if f"env:{env_name('CODETEAM_KINDS_BY_NAME')}=1" in key:
            assert not any(narrow in line for line in result.stdout.splitlines()), result.stdout
        else:
            assert f"  {narrow}" in result.stdout.splitlines(), result.stdout
    if isinstance(tail, tuple):
        assert "DIR=pk/A/tests/guard.sh" not in result.stdout
    elif "pk/A/tests/guard.sh" in tail:
        assert "PYTEST_ARGS=-x" not in result.stdout


@pytest.mark.parametrize("group_env, directory, key", [
    pytest.param({"GROUP": "integration"}, "crates/folders/tests/folders/repeat.rs",
                 "one crates/folders/tests/folders/repeat.rs group=integration", id="integration-module"),
    pytest.param({"GROUP": "integration"}, "crates/folders/tests/folders/smoke.rs",
                 "one crates/folders/tests/folders/smoke.rs group=integration", id="integration-test-root"),
    pytest.param({env_name("CODETEAM_TEST_GROUP"): "integration"}, "crates/folders/tests/folders/repeat.rs",
                 "one crates/folders/tests/folders/repeat.rs test-group=integration", id="test-group-module"),
    pytest.param({"GROUP": "unit"}, "crates/folders",
                 "one crates/folders --test folders repeat::", id="unit-crate"),
])
def test_submit_rust_clearing_line(checkout, tmp_path, group_env, directory, key):
    folder = tmp_path / "wo/zonetool/request"
    checkout.git.add_worktree(checkout.repo, str(folder), "HEAD", detached=True)
    git_dir = Path(checkout.git.git_dir(str(folder)))
    checkout.files.ensure_folder(git_dir)
    checkout.files.ensure_folder(folder)
    checkout.files.write_atomic(git_dir / "wuji-folder.json", '{"kind": "request", "zone": "zonetool"}')
    checkout.files.write_atomic(folder / ".git", f"gitdir: {git_dir}\n")
    checkout.root = checkout.ports.cwd = folder
    checkout.repo = str(folder)
    checkout.ports.env.update({"ZONE_CHECK": "0", env_name("CODETEAM_BUILDQ_LAUNCH"): "/nonexistent", **group_env})
    checkout.write("Makefile", "test-one:\n\t@true\n")
    checkout.write("crates/folders/Cargo.toml", '[package]\nname = "folders"\n[[test]]\nname = "smoke"\npath = "tests/folders/smoke.rs"\n')
    checkout.write("crates/folders/tests/folders/main.rs", "mod repeat;\n")
    checkout.write("crates/folders/tests/folders/repeat.rs", "test\n")
    checkout.write("crates/folders/tests/folders/smoke.rs", "test\n")
    result = checkout.run(cmd_job_submit, "--scope", directory, "--key", key, "--", "sh", "-c", "echo command-ran")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "REFUSED" not in result.stdout + result.stderr
    assert "command-ran" in result.stdout.splitlines()


def test_submit_check_exit_five_could_not_run(checkout, tmp_path):
    repo, env = checkout.root, checkout.ports.env
    script = tmp_path / "check-five"
    checkout.ports.proc.programs["sh"] = lambda call: (0, Result(5, b"last-out\n", b"last-err\n"))
    env.update({"ZONE_CHECK_CMD": shlex.quote(str(script)), env_name("CODETEAM_BUILDQ_LAUNCH"): "/nonexistent"})
    result = checkout.run(cmd_job_submit, "--wait", "auto", "--key", "one pk/A", "--", "sh", "-c", "echo command-ran")
    assert result.returncode == 7
    assert "REFUSED" in result.stdout
    assert "could not run" in result.stdout
    assert "fails on this code" not in result.stdout
    assert "pk/A" not in json.loads(checkout.read(".git/codeteam-test-guards.json"))["checks"]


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
def test_check_dir(checkout, tmp_path, verb, zone, args, expected):
    """The check's DIR: the argument or the key's DIR, else the lane's zone (the zone variable, . when it names none)."""
    env = checkout.ports.env
    log = tmp_path / "dir.log"
    env.update({
        env_name("CODETEAM_BUILDQ_LAUNCH"): "/nonexistent",
        "ZONE_CHECK_CMD": f"printf '%s\\n' \"$DIR\" > '{log}'; :",
    })
    if zone is not None:
        env[env_name("CODETEAM_ZONE")] = zone
    def check(call):
        checkout.files.write_atomic(log, call.env["DIR"] + "\n")
        return 0, Result(0)

    checkout.ports.proc.programs.update({"sh": check, "true": lambda call: (0, Result(0))})
    command = [cmd_check, *args] if verb == "check" else [cmd_job_submit, "--key", *args, "--", "true"]
    result = checkout.run(*command)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "REFUSED" not in result.stdout
    assert checkout.files.read_text(log).strip() == expected


def test_check_prints_verdict_and_full_output_path(checkout, tmp_path):
    repo, env = checkout.root, checkout.ports.env
    script = tmp_path / "check-output"
    def output(call):
        lines = "".join(f"line {i}\n" for i in range(1, 51))
        return 0, Result(1, (lines + "verdict-out\n\n\n").encode(), b"err-1\nverdict-err\n\n")

    checkout.ports.proc.programs["sh"] = output
    env["ZONE_CHECK_CMD"] = str(script)
    result = checkout.run(cmd_check, "pk/A")
    assert result.returncode == 1
    assert "verdict-out" in result.stdout and "verdict-err" in result.stdout
    assert result.stdout.index("verdict-out") < result.stdout.index("verdict-err")
    assert not any(f"line {i}" in result.stdout.splitlines() for i in range(1, 51))
    prefix = "zone-check: full output: "
    paths = [line.removeprefix(prefix) for line in result.stdout.splitlines() if line.startswith(prefix)]
    assert len(paths) == 1
    output = checkout.files.read_text(repo / Path(paths[0]))
    assert "line 1" in output and "err-1" in output
