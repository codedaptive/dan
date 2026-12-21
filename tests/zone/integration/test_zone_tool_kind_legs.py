# codechi:test zit
"""Observe collection boundaries at the process port, without running pytest recursively."""
import pytest
from dan.fakes.ccjin import Check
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


@pytest.mark.parametrize("mode,expected", [
    ("non-jin", True), ("unit", True), ("jin2", False),
])
def test_cargo_test_one(checkout, mode, expected):
    p = checkout.ports
    checkout.write("crates/sink/Cargo.toml", '[package]\nname = "obs-sink"\n')
    checkout.write("crates/sink/tests/flush.rs", "")
    checkout.write("crates/sink/src/lib.rs", "")
    if mode == "unit":
        p.env["CODETEAM_TEST_GROUP"] = "unit"
    if mode == "jin2":
        checkout.write("team.toml", "[land]\njin = 2\n")
        p.env["CODETEAM_MANIFEST"] = str(checkout.root / "team.toml")
        p.jin.tests["case"] = Check(("pkg",), lambda files: files["pkg/x"] == "ok")
        p.jin.files["pkg/x"] = "ok"
    calls = []
    def cargo(call):
        calls.append(list(call.argv))
        return 0, Result(0, b"test result: ok. 2 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out\n")
    p.proc.programs[str(p.root / "bin/cargo")] = cargo
    result = checkout.run(cmd_test_one, "crates/sink/tests/flush.rs")
    assert result.returncode == 0
    assert calls == ([[str(p.root / "bin/cargo"), "test", "--manifest-path", "crates/sink/Cargo.toml",
                       "-p", "obs-sink", "--test", "flush"]] if expected else [])
    if mode == "jin2":
        assert len(p.jin.calls) == 1 and p.jin.calls[0][0] == "prove"
