# codechi:test zit
"""Record classification for command output, including diagnostics outside the tail."""
import json
import shlex

import pytest
from dan.model.process import Result
from dan.zone.cmd_commit_record import cmd_commit_record
from dan.zone.cmd_covered import cmd_covered
from dan.zone.cmd_test_run import cmd_test
from dan.zone.cmd_test_status import cmd_test_status
from dan.zone.record_path import record_path

NOISE = 'i=0; while [ "$i" -lt 100 ]; do echo noise; i=$((i+1)); done'


@pytest.fixture
def output_repo(checkout):
    def output(call):
        if len(call.argv) == 5:
            return 0, Result(0, (call.argv[-1] + "\n").encode())
        script = call.argv[2]
        words = shlex.shlex(script.removesuffix(NOISE), posix=True, punctuation_chars=";")
        words.whitespace_split = True
        lines, status = [], 0
        for word in words:
            if word == "echo":
                lines.append(next(words))
            elif word == "exit":
                status = int(next(words))
            else:
                assert word == ";"
        if script.endswith(NOISE):
            lines.extend(["noise"] * 100)
        return 0, Result(status, ("\n".join(lines) + "\n").encode())

    checkout.ports.proc.programs.update({"sh": output, "true": lambda call: (0, Result(0))})
    return checkout


@pytest.mark.parametrize("files,scope,command,result,code,message", [
    pytest.param({}, None, ["sh", "-c", 'echo "test result: ok. 2 passed; 0 failed"'], "PASS", 0, "", id="cargo-nonzero-count"),
    pytest.param({}, None, ["sh", "-c", f'echo "test-one: x: no tests"; {NOISE}'], "NO TESTS", 0, "",
                 id="empty-detection-reads-full-log-not-tail"),
    pytest.param({}, None, ["sh", "-c", 'echo "test-one: x: no tests"; exit 7'], "FAIL", 7, "", id="nonzero-exit-stays-failure"),
    pytest.param({}, None, ["sh", "-c", 'echo "test-one: run tests/test_a.py"; '
                 'echo "FAIL tests/test_a.py (exit 5, ran no test, 0.2 s)"; '
                 'echo "test-one: 0 legs ok, 1 failed: tests/test_a.py"; exit 2'],
                 "FAIL", 1, "zone-test: FAIL: ran no test: tests/test_a.py", id="ran-no-test-file-leg"),
    pytest.param({}, None, ["sh", "-c", 'echo "test-one: run tests/test_a.py tests/test_b.py"; '
                 'echo "FAIL tests/test_a.py (exit 5, ran no test, 0.2 s)"; '
                 'echo "FAIL tests/test_b.py (exit 1, 0.3 s)"; '
                 'echo "test-one: 1 legs ok, 2 failed: tests/test_a.py tests/test_b.py"; exit 2'],
                 "FAIL", 2, "", id="ran-no-test-with-real-failure"),
    pytest.param({"crates/cli/.gitkeep": ""}, "crates/cli",
                 ["sh", "-c", 'echo "test-one: no crate manifest at crates/cli/Cargo.toml"; exit 2'],
                 "NO TESTS", 0, "", id="placeholder-only-folder"),
    pytest.param({"crates/cli/.gitkeep": "", "crates/cli/src/lib.rs": "pub fn f() {}\n"}, "crates/cli",
                 ["sh", "-c", 'echo "test-one: no crate manifest at crates/cli/Cargo.toml"; exit 2'],
                 "FAIL", 2, "", id="real-files-no-manifest"),
    pytest.param({"crates/cli/Cargo.toml": '[package]\nname = "cli"\n', "crates/cli/src/lib.rs": "pub fn f() {}\n"},
                 "crates/cli", ["sh", "-c", 'echo "test result: FAILED. 0 passed; 1 failed"; exit 101'],
                 "FAIL", 101, "", id="manifest-failing-code"),
])
def test_record_result(output_repo, files, scope, command, result, code, message):
    repo, env = output_repo.root, output_repo.ports.env
    for rel, text in files.items():
        output_repo.write(rel, text)
    run = output_repo.run(cmd_test, "--key", "k", *(["--scope", scope] if scope is not None else []), "--", *command)
    assert run.returncode == code, run.stdout + run.stderr
    assert message in run.stdout
    record = json.loads(output_repo.files.read_text(record_path(repo, "k")))
    assert (record["result"], record["exit"]) == (result, code)
    if "ran no test" in " ".join(command):
        if code == 1:
            assert record["reason"] == "ran no test: tests/test_a.py"
        else:
            assert "zone-test: FAIL: ran no test" not in run.stdout
            assert record["reason"] is None


@pytest.mark.parametrize("variables,output,result,code", [
    pytest.param({}, "test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 3 filtered out; finished in 0.00s",
                 "FAIL", 1, id="filtered-unselected"),
    pytest.param({"CODETEAM_RIT_SELECTOR": "rit_"},
                 "test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 3 filtered out; finished in 0.00s",
                 "NO TESTS", 0, id="filtered-rit"),
    pytest.param({}, "test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s",
                 "NO TESTS", 0, id="unfiltered-unselected"),
])
def test_cargo_filtered_zero_record(output_repo, variables, output, result, code):
    repo, env = output_repo.root, output_repo.ports.env
    env.update(variables)
    run = output_repo.run(cmd_test, "--key", "k", "--", "sh", "-c", f'echo "{output}"')
    record = json.loads(output_repo.files.read_text(record_path(repo, "k")))
    assert (record["result"], record["exit"]) == (result, code)
    assert run.returncode == code, run.stdout + run.stderr
    if result == "FAIL":
        assert "no test" in record["reason"]
        assert "filtered out" in record["reason"]
        assert "3" in record["reason"]
        assert any(line.startswith("zone-test: FAIL: ") for line in run.stdout.splitlines())


XCTEST_ZERO = "Executed 0 tests, with 0 failures (0 unexpected) in 0.000 (0.000) seconds"


@pytest.mark.parametrize("package,scope,integration_target,group,output,result,code", [
    pytest.param("pkg", "pkg", True, "integration", f"\t {XCTEST_ZERO}\n{XCTEST_ZERO}", "FAIL", 1, id="xctest-zero"),
    pytest.param("pkg", "pkg", True, "integration", "-- swift test: pkg: 0 integration tests", "FAIL", 1, id="swift-zero"),
    pytest.param("pkg", "pkg", True, "integration", f"{XCTEST_ZERO}\nTest run with 10 tests in 4 suites passed after 0.025 seconds.",
                 "PASS", 0, id="swift-testing-ran"),
    pytest.param("pkg", "pkg", True, "integration", f"{XCTEST_ZERO}\n3 passed in 0.10s", "PASS", 0, id="other-tests-ran"),
    pytest.param("pkg", "pkg", False, "integration", XCTEST_ZERO, "PASS", 0, id="unit-target-only"),
    pytest.param("pkg", "pkg", True, "unit", f"\t {XCTEST_ZERO}\n{XCTEST_ZERO}", "PASS", 0, id="unit-group"),
    pytest.param("", ".", True, "integration", XCTEST_ZERO, "FAIL", 1, id="root-scope-zero"),
    pytest.param("", ".", True, "integration", f"{XCTEST_ZERO}\nTest run with 10 tests in 4 suites passed after 0.025 seconds.",
                 "PASS", 0, id="root-scope-positive"),
    pytest.param("", "Sources/X", True, "integration", XCTEST_ZERO, "FAIL", 1, id="root-child-scope-zero"),
    pytest.param("", "Sources/X", True, "integration", f"{XCTEST_ZERO}\nTest run with 10 tests in 4 suites passed after 0.025 seconds.",
                 "PASS", 0, id="root-child-scope-positive"),
])
def test_swift_integration_record_result(output_repo, package, scope, integration_target, group, output, result, code):
    repo, env = output_repo.root, output_repo.ports.env
    env["CODETEAM_TEST_GROUP"] = group
    env["GROUP"] = group
    output_repo.files.ensure_folder(repo / package)
    output_repo.files.ensure_folder(repo / scope)
    targets = '.testTarget(name: "XTests", dependencies: ["X"], path: "Tests/XTests"),\n'
    if integration_target:
        targets += '.testTarget(name: "XIntegrationTests", dependencies: ["X"], path: "Tests/Integration/XIntegrationTests"),\n'
    output_repo.files.write_atomic(repo / package / "Package.swift",
        '// swift-tools-version: 5.9\nimport PackageDescription\n'
        'let package = Package(name: "X", targets: [.target(name: "X"),\n' + targets + '])\n'
    )
    run = output_repo.run(cmd_test, "--key", "k", "--scope", scope, "--", "sh", "-c", 'printf "%s\\n" "$1"', "sh", output)
    record = json.loads(output_repo.files.read_text(record_path(repo, "k")))
    assert (record["result"], record["exit"]) == (result, code)
    assert run.returncode == code, run.stdout + run.stderr


def test_no_tests_record_is_not_a_failure(output_repo):
    assert output_repo.run(cmd_test, "--key", "a", "--", "true").returncode == 0
    assert output_repo.run(cmd_test, "--key", "b", "--", "sh", "-c", 'echo "test-one: x: no tests"').returncode == 0
    status = output_repo.run(cmd_test_status)
    assert status.returncode == 0
    assert any(line.startswith("NO TESTS ") and line.endswith("  b") for line in status.stdout.splitlines())
    assert output_repo.run(cmd_commit_record, "HEAD", "--key", "b").stdout.startswith("NO TESTS ")
    covered = output_repo.run(cmd_covered)
    assert covered.returncode == 0
    # covered lists records in their file order: b's is .test-record-3e23e8160039, a's .test-record-ca978112ca1b.
    assert covered.stdout.index("b (NO TESTS)") < covered.stdout.index("a (PASS)")


@pytest.mark.parametrize("output,result,code,prefix", [
    pytest.param("= 3 passed, 2 skipped in 0.1s =", "PASS", 1, "not covered:", id="pass-skipped"),
    pytest.param("= 2 skipped in 0.1s =", "NO TESTS", 1, "not covered:", id="no-tests"),
])
def test_covered_skipped_record(output_repo, output, result, code, prefix):
    run = output_repo.run(cmd_test, "--key", "k", "--", "sh", "-c", f'echo "{output}"; exit 0')
    assert run.returncode == 0
    record = json.loads(output_repo.files.read_text(record_path(output_repo.root, "k")))
    assert record["result"] == result
    assert record["skipped"] == 2
    covered = output_repo.run(cmd_covered)
    assert covered.returncode == code
    assert covered.stdout.startswith(prefix)
