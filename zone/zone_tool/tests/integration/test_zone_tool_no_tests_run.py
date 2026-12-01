"""Real zone-tool test records of runs that ran no test, of a comma-list DIR test-one refuses (FAIL, exit 2) and of the
group reaching a gated test, in a scratch repository."""
import json
import sys
from pathlib import Path

import pytest

SKIP = "import pytest\ndef test_skip(): pytest.skip('skip')\n"
MIXED = "import pytest\ndef test_pass(): pass\ndef test_skip(): pytest.skip('skip')\n"
TEST_ONE = [sys.executable, str(Path(__file__).resolve().parents[4] / "bin" / "zone-tool"), "test-one"]
PYTEST = [sys.executable, "-m", "pytest", "-q"]
NOISE = 'i=0; while [ "$i" -lt 100 ]; do echo noise; i=$((i+1)); done'


@pytest.mark.parametrize("files,scope,command,result,code,message", [
    pytest.param({"test_s.py": SKIP}, None, [*TEST_ONE, "test_s.py"], "NO TESTS", 0, "", id="test-one-all-skipped"),
    pytest.param({"test_m.py": "def test_present(): pass\n"}, None, [*TEST_ONE, "test_m.py::test_missing"], "NO TESTS", 0, "",
                 id="test-one-missing-test-id"),
    pytest.param({"test_x.py": MIXED}, None, [*TEST_ONE, "test_x.py"], "PASS", 0, "", id="test-one-mixed"),
    pytest.param({"a/test_a.py": "def test_a(): pass\n", "b/test_b.py": "def test_b(): pass\n"},
                 None, [*TEST_ONE, "a,b"], "FAIL", 2, "run each of a, b on its own", id="test-one-comma-list"),
    pytest.param({"a/test_a.py": "def test_a(): pass\n", "b/test_b.py": "def test_b(): pass\n"},
                 "a,b", [*TEST_ONE, "a,b"], "FAIL", 2, "run each of a, b on its own", id="test-one-comma-list-scoped"),
    pytest.param({"a,b/test_c.py": "def test_c(): pass\n"}, None, [*TEST_ONE, "a,b"], "PASS", 0, "",
                 id="test-one-comma-existing-path"),
    pytest.param({"pkg/test_s.py": SKIP, "pkg/conftest.py": "import atexit\natexit.register(print, 'bye')\n"},
                 None, [*TEST_ONE, "pkg"], "NO TESTS", 0, "", id="test-one-skipped-with-atexit-output"),
    pytest.param({"test_raw.py": SKIP}, None, [*PYTEST, "test_raw.py"], "NO TESTS", 0, "", id="raw-pytest-all-skipped"),
    pytest.param({"test_raw.py": MIXED}, None, [*PYTEST, "test_raw.py"], "PASS", 0, "", id="raw-pytest-mixed"),
    pytest.param({}, None, ["sh", "-c", 'echo "test result: ok. 2 passed; 0 failed"'], "PASS", 0, "", id="cargo-nonzero-count"),
    pytest.param({}, None, ["sh", "-c", f'echo "test-one: x: no tests"; {NOISE}'], "NO TESTS", 0, "",
                 id="empty-detection-reads-full-log-not-tail"),
    pytest.param({}, None, ["sh", "-c", 'echo "test-one: x: no tests"; exit 7'], "FAIL", 7, "", id="nonzero-exit-stays-failure"),
    # Shared's run_planned is outside this worktree, so feed its documented leg output through sh.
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
def test_record_result(cli_repo, files, scope, command, result, code, message):
    repo, env, tool, _ = cli_repo
    env["ZONE_PYTHON"] = sys.executable
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text)
    run = tool("test", "--key", "k", *(["--scope", scope] if scope is not None else []), "--", *command)
    assert run.returncode == code, run.stdout + run.stderr
    assert message in run.stdout
    record = json.loads(next(repo.glob(".test-record-*.json")).read_text())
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
def test_cargo_filtered_zero_record(cli_repo, variables, output, result, code):
    repo, env, tool, _ = cli_repo
    env.update(variables)
    env["ZONE_PYTHON"] = sys.executable
    run = tool("test", "--key", "k", "--", "sh", "-c", f'echo "{output}"')
    record = json.loads(next(repo.glob(".test-record-*.json")).read_text())
    assert (record["result"], record["exit"]) == (result, code)
    assert run.returncode == code, run.stdout + run.stderr
    if result == "FAIL":
        assert "no test" in record["reason"]
        assert "filtered out" in record["reason"]
        assert "3" in record["reason"]
        assert any(line.startswith("zone-test: FAIL: ") for line in run.stdout.splitlines())


@pytest.mark.parametrize("variables,command,expected", [
    pytest.param({"GROUP": "integration"}, [*TEST_ONE, "pkg"], ("PASS", 0), id="group-only"),
    pytest.param({"CODETEAM_TEST_GROUP": "integration"}, [*TEST_ONE, "pkg"], ("PASS", 0), id="test-group-only"),
    pytest.param({}, [*TEST_ONE, "pkg"], ("NO TESTS", 0), id="neither"),
    pytest.param({}, ["make", "--no-print-directory", "test-one", "DIR=pkg", "GROUP=integration"],
                 ("PASS", 0), id="make-group"),
])
def test_integration_group_reaches_pytest(cli_repo, root, variables, command, expected):
    repo, env, tool, _ = cli_repo
    env.update(ZONE_PYTHON=sys.executable, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
               MAKEFILES=str(root / "zone/zone.mk"), ZONE_TOOL=str(root / "bin/zone-tool"), **variables)
    (repo / "pkg/integration").mkdir(parents=True)
    (repo / "pkg/conftest.py").write_text(
        "import os\nimport pytest\n"
        "def pytest_collection_modifyitems(items):\n"
        "    if os.environ.get('CODETEAM_TEST_GROUP', 'unit') != 'integration':\n"
        "        for item in items:\n"
        "            if item.path.parent.name == 'integration':\n"
        "                item.add_marker(pytest.mark.skip(reason='integration only'))\n"
    )
    (repo / "pkg/integration/test_i.py").write_text("def test_i(): pass\n")
    run = tool("test", "--key", "k", "--", *command)
    assert run.returncode == 0, run.stdout + run.stderr
    record = json.loads(next(repo.glob(".test-record-*.json")).read_text())
    assert (record["result"], record["exit"]) == expected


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
def test_swift_integration_record_result(cli_repo, package, scope, integration_target, group, output, result, code):
    repo, env, tool, _ = cli_repo
    env["ZONE_PYTHON"] = sys.executable
    env["CODETEAM_TEST_GROUP"] = group
    env["GROUP"] = group
    (repo / package).mkdir(parents=True, exist_ok=True)
    (repo / scope).mkdir(parents=True, exist_ok=True)
    targets = '.testTarget(name: "XTests", dependencies: ["X"], path: "Tests/XTests"),\n'
    if integration_target:
        targets += '.testTarget(name: "XIntegrationTests", dependencies: ["X"], path: "Tests/Integration/XIntegrationTests"),\n'
    (repo / package / "Package.swift").write_text(
        '// swift-tools-version: 5.9\nimport PackageDescription\n'
        'let package = Package(name: "X", targets: [.target(name: "X"),\n' + targets + '])\n'
    )
    run = tool("test", "--key", "k", "--scope", scope, "--", "sh", "-c", 'printf "%s\\n" "$1"', "sh", output)
    record = json.loads(next(repo.glob(".test-record-*.json")).read_text())
    assert (record["result"], record["exit"]) == (result, code)
    assert run.returncode == code, run.stdout + run.stderr


def test_no_tests_record_is_not_a_failure(cli_repo):
    _, _, tool, _ = cli_repo
    assert tool("test", "--key", "a", "--", "true").returncode == 0
    assert tool("test", "--key", "b", "--", "sh", "-c", 'echo "test-one: x: no tests"').returncode == 0
    status = tool("test-status")
    assert status.returncode == 0
    assert any(line.startswith("NO TESTS ") and line.endswith("  b") for line in status.stdout.splitlines())
    assert tool("commit-record", "HEAD", "--key", "b").stdout.startswith("NO TESTS ")
    covered = tool("covered")
    assert covered.returncode == 0
    # covered lists records in their file order: b's is .test-record-3e23e8160039, a's .test-record-ca978112ca1b.
    assert covered.stdout.index("b (NO TESTS)") < covered.stdout.index("a (PASS)")
