# codechi:test zit
"""Observe collection boundaries at the process port, without running pytest recursively."""
import pytest
from dan.model.process import Result
from dan.zone.cmd_test_one import cmd_test_one


@pytest.mark.parametrize("group,extra,targets,ignored", [
    ("unit", "", ["pkg"], ["pkg/tests/integration", "pkg/tests/unit/integration", "pkg/tests/validation"]),
    ("integration", "", ["pkg", "pkg/tests/integration", "pkg/tests/unit/integration"],
     ["pkg/tests/integration", "pkg/tests/unit", "pkg/tests/unit/integration", "pkg/tests/validation"]),
    ("unit", "pkg/tests/unit/test_u.py ./pkg/tests/unit/test_u.py", ["pkg/tests/unit/test_u.py"], []),
    ("integration", "pkg/tests/integration/test_i.py", ["pkg/tests/integration/test_i.py"], []),
    ("unit", "pkg/tests/integration/test_i.py", [], []),
])
def test_selected_legs(checkout, group, extra, targets, ignored):
    for folder in ("", "unit/", "integration/", "unit/integration/", "validation/"):
        checkout.write(f"pkg/tests/{folder}test_{folder[:1] or 'n'}.py", "")
    p = checkout.ports
    p.env.update(ZONE_PYTHON="py3", CODETEAM_KINDS_BY_NAME="1", GROUP=group, PYTEST_ARGS=extra)
    calls = []
    def collect(call):
        assert f"--codeteam-kind={group}" in call.argv
        assert sorted(a[9:] for a in call.argv if a.startswith("--ignore=")) == ignored
        calls.append(call.argv[-1])
        return 0, Result(0, b"1 passed in 0.01s\n")
    p.proc.programs["py3"] = collect
    if targets:
        assert checkout.run(cmd_test_one, "pkg").returncode == 0
    else:
        with pytest.raises(SystemExit) as error:
            checkout.run(cmd_test_one, "pkg")
        assert error.value.code == 2
    assert calls == targets


@pytest.mark.parametrize("target,group,code,command,token", [
    pytest.param("crates/sink/tests/flush.rs", None, 0, True, None, id="flush-non-jin"),
    pytest.param("crates/sink/tests/flush.rs", "unit", 0, True, None, id="flush-unit"),
    pytest.param("crates/sink/src/lib.rs", "unit", 5, False,
                 "make zone-test-one DIR=crates/sink GROUP=unit", id="lib-unit"),
    pytest.param("crates/sink/src/x_tests.rs", "integration", 5, False,
                 "make zone-test-one DIR=crates/sink GROUP=integration", id="in-crate-integration"),
])
def test_cargo_test_one(checkout, target, group, code, command, token):
    p = checkout.ports
    checkout.write("crates/sink/Cargo.toml", '[package]\nname = "obs-sink"\n')
    checkout.write("crates/sink/tests/flush.rs", "")
    checkout.write("crates/sink/src/lib.rs", "")
    checkout.write("crates/sink/src/x_tests.rs", "")
    if group:
        p.env["CODETEAM_TEST_GROUP"] = group
    calls = []
    def cargo(call):
        calls.append(list(call.argv))
        return 0, Result(0, b"test result: ok. 2 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out\n")
    p.proc.programs[str(p.root / "bin/cargo")] = cargo
    result = checkout.run(cmd_test_one, target)
    assert result.returncode == code
    assert calls == ([[str(p.root / "bin/cargo"), "test", "--manifest-path", "crates/sink/Cargo.toml",
                       "-p", "obs-sink", "--test", "flush"]] if command else [])
    if token:
        assert not p.proc.processes
        assert token in result.stderr
