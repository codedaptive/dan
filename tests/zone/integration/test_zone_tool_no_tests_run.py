# codechi:test zit
"""Classify skipped, mixed and refused test runs from the child's output."""
import ast
import json
import sys
from pathlib import Path

import pytest
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.zone.cmd_test_one import cmd_test_one
from dan.zone.cmd_test_run import cmd_test
from dan.zone.record_path import record_path

SKIP = "import pytest\ndef test_skip(): pytest.skip('skip')\n"
MIXED = "import pytest\ndef test_pass(): pass\ndef test_skip(): pytest.skip('skip')\n"
TEST_ONE = [sys.executable, str(Path(__file__).resolve().parents[3] / "bin" / "zone-tool"), "test-one"]
PYTEST = [sys.executable, "-m", "pytest", "-q"]
@pytest.mark.parametrize("files,scope,command,result,code,message", [
    pytest.param({"crates/x/Cargo.toml": '[package]\nname = "x"\n', "crates/x/src/lib.rs": ""},
                 None, [*TEST_ONE, "crates/x"], "REFUSED", 5, "", id="crate-integration-refused"),
    pytest.param({"crates/x/Cargo.toml": '[package]\nname = "x"\n', "crates/x/src/lib.rs": ""},
                 None, [*TEST_ONE, "crates/x/src/lib.rs"], "REFUSED", 5, "REFUSED:", id="cargo-source-refused"),
    pytest.param({"crates/x/Cargo.toml": '[package]\nname = "x"\n', "crates/x/tests/flush.rs": ""},
                 None, [*TEST_ONE, "crates/x/tests/flush.rs"], "REFUSED", 5, "REFUSED:", id="cargo-test-source-integration-refused"),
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
])
def test_record_result(checkout, files, scope, command, result, code, message):
    for name, source in files.items():
        checkout.write(name, source)
    install_python(checkout, files)
    if command[-1] in ("crates/x", "crates/x/tests/flush.rs"):
        checkout.ports.env[env_name("CODETEAM_TEST_GROUP")] = "integration"
    run = checkout.run(cmd_test, "--key", "k", *(["--scope", scope] if scope is not None else []), "--", *command)
    assert run.returncode == code, run.stdout + run.stderr
    assert message in run.stdout
    record = json.loads(checkout.read(record_path(checkout.root, "k")))
    assert (record["result"], record["exit"]) == (result, code)
    if command[-1] == "crates/x":
        assert record["reason"] == (
            "REFUSED: integration has no run for crates/x, since Rust tests run only in the unit group. "
            "There is no Rust test to run in crates/x under the unit group either."
        )
    if command[-1] == "crates/x/tests/flush.rs":
        assert ("integration has no run for crates/x/tests/flush.rs, since Rust tests run only in the unit group."
                in record["reason"])
    if command[-1] == "crates/x/src/lib.rs":
        assert "crates/x/src/lib.rs" in record["reason"]
        assert "tests/<stem>.rs" in record["reason"]
        assert record["reason"].startswith("REFUSED:")
        assert record["reason"] in run.stdout.splitlines()
    if "ran no test" in " ".join(command):
        if code == 1:
            assert record["reason"] == "ran no test: tests/test_a.py"
        else:
            assert "zone-test: FAIL: ran no test" not in run.stdout
            assert record["reason"] is None


@pytest.mark.parametrize("guard,token", [
    pytest.param("whole-set", "integration", id="whole-set-refused"),
    pytest.param("ccjin", "ccjin prove", id="ccjin-unselected"),
])
def test_outer_refusal_has_no_record(checkout, guard, token):
    checkout.write("pkg/test_x.py", "def test_x(): pass\n")
    if guard == "whole-set":
        checkout.files.remove_tree(checkout.root / ".git")
        checkout.files.ensure_folder(checkout.root / "request-git")
        checkout.files.write_atomic(checkout.root / ".git", "gitdir: request-git\n")
        checkout.files.write_atomic(checkout.root / "request-git/wuji-folder.json", '{"kind": "request"}')
        checkout.ports.env[env_name("CODETEAM_TEST_GROUP")] = "integration"
    else:
        checkout.write("team.toml", "[land]\njin = 2\n")
        checkout.ports.env[env_name("CODETEAM_MANIFEST")] = str(checkout.root / "team.toml")
    run = checkout.run(cmd_test, "--key", "k", "--scope", "pkg", "--", *TEST_ONE, "pkg/test_x.py")
    assert run.returncode == 5, run.stdout + run.stderr
    assert run.stderr.startswith("REFUSED:")
    assert token in run.stderr
    assert not checkout.files.exists(record_path(checkout.root, "k"))


@pytest.mark.parametrize("variables,command,expected", [
    pytest.param({"GROUP": "integration"}, [*TEST_ONE, "pkg"], ("PASS", 0), id="group-only"),
    pytest.param({env_name("CODETEAM_TEST_GROUP"): "integration"}, [*TEST_ONE, "pkg"], ("PASS", 0), id="test-group-only"),
    pytest.param({}, [*TEST_ONE, "pkg"], ("NO TESTS", 0), id="neither"),
])
def test_integration_group_reaches_pytest(checkout, variables, command, expected):
    files = {"pkg/integration/test_i.py": "def test_i(): pass\n"}
    checkout.ports.env.update(variables)
    for name, text in files.items():
        checkout.write(name, text)
    install_python(checkout, files)
    run = checkout.run(cmd_test, "--key", "k", "--", *command)
    assert run.returncode == 0, run.stdout + run.stderr
    record = json.loads(checkout.read(record_path(checkout.root, "k")))
    assert (record["result"], record["exit"]) == expected


def install_python(checkout, files):
    """Run test-one in the fake checkout. Count the fixture's simple pass/skip tests on each selected path."""
    def python(call):
        if call.argv[1:3] == tuple(TEST_ONE[1:]):
            child = checkout.run(cmd_test_one, *call.argv[3:])
            return 0, Result(child.returncode, (child.stdout + child.stderr).encode())
        assert call.argv[1:3] == ("-m", "pytest")
        selected = Path(call.argv[-1])
        counts = {"passed": 0, "skipped": 0}
        after = []
        for name in files:
            path = Path(name)
            if not path.is_relative_to(selected):
                continue
            tree = ast.parse(checkout.read(name))
            if path.name == "conftest.py":
                for node in ast.walk(tree):
                    if isinstance(node, ast.Call) and ast.unparse(node.func) == "atexit.register":
                        after.append(ast.literal_eval(node.args[1]))
                continue
            for node in tree.body:
                if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
                    gated = "integration" in path.parts and call.env.get(env_name("CODETEAM_TEST_GROUP")) != "integration"
                    skipped = any(isinstance(n, ast.Call) and ast.unparse(n.func) == "pytest.skip" for n in ast.walk(node))
                    counts["skipped" if gated or skipped else "passed"] += 1
        stats = ", ".join(f"{count} {key}" for key, count in counts.items() if count)
        lines = [f"{stats or 'no tests ran'} in 0.01s", *after, ""]
        return 0, Result(0 if stats else 5, "\n".join(lines).encode())

    checkout.ports.env["ZONE_PYTHON"] = sys.executable
    checkout.ports.proc.programs[sys.executable] = python
