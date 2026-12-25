# codechi:test zit
"""Observe collection boundaries at the process port, without running pytest recursively."""
import pytest
from dan.failures.read_faults import read_faults
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.paths.fault_log import fault_log_path
from dan.zone.cmd_test_one import cmd_test_one


@pytest.mark.parametrize("target,group,extra,targets,ignored", [
    ("pkg", "unit", "", ["pkg"], ["pkg/tests/integration", "pkg/tests/unit/integration", "pkg/tests/validation"]),
    ("pkg", "integration", "", ["pkg", "pkg/tests/integration", "pkg/tests/unit/integration"],
     ["pkg/tests/integration", "pkg/tests/unit", "pkg/tests/unit/integration", "pkg/tests/validation"]),
    ("pkg", "unit", "pkg/tests/unit/test_u.py ./pkg/tests/unit/test_u.py", ["pkg/tests/unit/test_u.py"], []),
    ("pkg", "integration", "pkg/tests/integration/test_i.py", ["pkg/tests/integration/test_i.py"], []),
    ("pkg", "unit", "pkg/tests/integration/test_i.py", [], []),
    pytest.param("pkg/tests/unit/test_u.py", "unit", "", ["pkg/tests/unit/test_u.py"], [], id="single-file-non-jin"),
])
def test_selected_legs(checkout, target, group, extra, targets, ignored):
    for folder in ("", "unit/", "integration/", "unit/integration/", "validation/"):
        checkout.write(f"pkg/tests/{folder}test_{folder[:1] or 'n'}.py", "")
    checkout.write("pkg/tests/unit/test_other.py", "")
    p = checkout.ports
    p.env.update({
        "ZONE_PYTHON": "py3",
        env_name("CODETEAM_KINDS_BY_NAME"): "1",
        "GROUP": group,
        "PYTEST_ARGS": extra,
    })
    calls = []
    def collect(call):
        assert f"--codeteam-kind={group}" in call.argv
        assert sorted(a[9:] for a in call.argv if a.startswith("--ignore=")) == ignored
        if target == "pkg/tests/unit/test_u.py":
            assert [a for a in call.argv if a == "pkg" or a.startswith("pkg/")] == [target]
        calls.append(call.argv[-1])
        return 0, Result(0, b"1 passed in 0.01s\n")
    p.proc.programs["py3"] = collect
    if targets:
        assert checkout.run(cmd_test_one, target).returncode == 0
    else:
        with pytest.raises(SystemExit) as error:
            checkout.run(cmd_test_one, target)
        assert error.value.code == 2
    assert calls == targets


@pytest.mark.parametrize("target,group,code,command,token,absent", [
    pytest.param("crates/sink/tests/flush.rs", None, 0, True, None, [], id="flush-non-jin"),
    pytest.param("crates/sink/tests/flush.rs", "unit", 0, True, None, [], id="flush-unit"),
    pytest.param("crates/sink/src/lib.rs", "unit", 5, False,
                 "DIR=crates/sink GROUP=unit", [], id="lib-unit"),
    pytest.param("crates/sink/src/x_tests.rs", "integration", 5, False,
                 "DIR=crates/sink GROUP=unit", ["GROUP=integration"], id="in-crate-integration"),
    pytest.param("crates/sink", "integration", 5, False,
                 "DIR=crates/sink GROUP=unit", [], id="crate-integration"),
    pytest.param("crates/sink/tests/flush.rs", "integration", 5, False,
                 "DIR=crates/sink GROUP=unit", [], id="flush-integration"),
    pytest.param("crates/sink/tests/flush.rs", "validation", 5, False,
                 "DIR=crates/sink GROUP=unit", [], id="flush-validation"),
])
def test_cargo_test_one(checkout, target, group, code, command, token, absent):
    p = checkout.ports
    checkout.write("crates/sink/Cargo.toml", '[package]\nname = "obs-sink"\n')
    checkout.write("crates/sink/tests/flush.rs", "")
    checkout.write("crates/sink/src/lib.rs", "")
    checkout.write("crates/sink/src/x_tests.rs", "")
    if group:
        p.env[env_name("CODETEAM_TEST_GROUP")] = group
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
        assert "GROUP=unit." not in result.stderr
    for unwanted in absent:
        assert unwanted not in result.stderr


@pytest.mark.parametrize("landing,with_tests,group,runs,code,records,case", [
    pytest.param(True, True, "integration", 1, 0, 1, "normal", id="landing-crate-integration"),
    pytest.param(True, True, "integration", 2, 0, 1, "normal", id="landing-crate-twice"),
    pytest.param(False, True, "integration", 1, 5, 0, "normal", id="non-landing-with-tests"),
    pytest.param(False, False, "integration", 1, 5, 0, "normal", id="no-test-file-crate-integration"),
    pytest.param(True, True, "unit", 1, 0, 0, "normal", id="landing-unit"),
    pytest.param(True, False, "integration", 1, 0, 0, "normal", id="landing-no-tests"),
    pytest.param(True, True, "integration", 1, 0, 1, "symlink", id="landing-external-symlink"),
    pytest.param(True, True, "integration", 2, 0, 1, "long", id="landing-long-path-new-head"),
])
def test_cargo_crate_integration(checkout, landing, with_tests, group, runs, code, records, case):
    p = checkout.ports
    target = "/".join(["crates"] + ["longpath" * 4] * 7 + ["sink"]) if case == "long" else "crates/sink"
    if case == "symlink":
        crate = p.root.parent / "external-sink"
        p.files.ensure_folder(crate / "tests")
        p.files.write_text(crate / "Cargo.toml", '[package]\nname = "obs-sink"\n')
        p.files.write_text(crate / "tests/flush.rs", "")
        p.files.ensure_folder(p.root / "crates")
        p.files.symlink(p.root / target, crate)
    else:
        checkout.write(f"{target}/Cargo.toml", '[package]\nname = "obs-sink"\n')
        checkout.write(f"{target}/src/lib.rs", "")
        if with_tests:
            checkout.write(f"{target}/tests/flush.rs", "")
    p.env[env_name("CODETEAM_TEST_GROUP")] = group
    if landing:
        p.env[env_name("CODETEAM_LANDING")] = "1"
    calls = []
    def cargo(call):
        calls.append(list(call.argv))
        return 0, Result(0, b"test result: ok. 2 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out\n")
    p.proc.programs[str(p.root / "bin/cargo")] = cargo
    for _ in range(runs):
        result = checkout.run(cmd_test_one, target)
        assert result.returncode == code
        if landing and group == "integration":
            assert "no tests" in (result.stdout + result.stderr).lower()
            assert "REFUSED" not in result.stderr
            assert calls == []
        elif not landing:
            assert "REFUSED" in result.stderr
            if not with_tests:
                assert "There is no Rust test to run in crates/sink" in result.stderr
                assert "make zone-test-one" not in result.stderr
        faults = read_faults(p.files, fault_log_path(p.home), 0, float("inf"))
        assert len(faults) == records
        for fault in faults:
            assert fault.tool == "zone-tool"
            assert fault.minutes_lost == 0
            assert fault.folder == str(p.files.resolve(p.root / target))
            if case != "long":
                named = str(p.files.resolve(p.root / target)) if case == "symlink" else "crates/sink"
                assert f"in-crate integration tests of {named} are not planned" in fault.reason
    if case == "long":
        p.git.commit(str(p.root), "next landing", allow_empty=True)
        result = checkout.run(cmd_test_one, target)
        assert result.returncode == 0
        assert len(read_faults(p.files, fault_log_path(p.home), 0, float("inf"))) == 2


@pytest.mark.parametrize("workspace,landing", [
    pytest.param(True, False, id="workspace"),
    pytest.param(False, False, id="root-crate"),
    pytest.param(False, True, id="landing-root-crate"),
])
def test_cargo_root_integration(checkout, workspace, landing):
    p = checkout.ports
    if workspace:
        checkout.write("Cargo.toml", '[workspace]\nmembers = ["crates/sink"]\n')
        checkout.write("crates/sink/Cargo.toml", '[package]\nname = "obs-sink"\n')
        checkout.write("crates/sink/src/lib.rs", "")
        checkout.write("crates/sink/tests/flush.rs", "")
        p.env[env_name("CODETEAM_OWNS")] = "crates/sink"
    else:
        checkout.write("Cargo.toml", '[package]\nname = "rootc"\n')
        checkout.write("src/lib.rs", "")
        checkout.write("tests/flush.rs", "")
        p.env[env_name("CODETEAM_OWNS")] = "src"
    p.env[env_name("CODETEAM_TEST_GROUP")] = "integration"
    if landing:
        p.env[env_name("CODETEAM_LANDING")] = "1"
    calls = []
    def cargo(call):
        calls.append(list(call.argv))
        return 0, Result(0, b"test result: ok. 2 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out\n")
    p.proc.programs[str(p.root / "bin/cargo")] = cargo
    result = checkout.run(cmd_test_one, ".")
    assert result.returncode == (0 if landing else 5)
    assert calls == []
    if landing:
        faults = read_faults(p.files, fault_log_path(p.home), 0, float("inf"))
        assert len(faults) == 1
        assert f"in-crate integration tests of {p.files.resolve(p.root).name} are not planned" in faults[0].reason
    elif workspace:
        assert "Run: make zone-test-one DIR=crates/sink GROUP=unit" in result.stderr
    else:
        assert "There is no Rust test to run in ." in result.stderr
        assert "make zone-test-one" not in result.stderr


def test_cargo_jin_team(checkout):
    p = checkout.ports
    manifest = p.cwd / "team.toml"
    p.files.write_text(manifest, '[land]\njin = 2\nroot_files = ["jin.toml"]\n')
    p.env[env_name("CODETEAM_MANIFEST")] = str(manifest)
    checkout.write("crates/sink/Cargo.toml", '[package]\nname = "obs-sink"\n')
    checkout.write("crates/sink/tests/flush.rs", "")
    calls = []
    def cargo(call):
        calls.append(list(call.argv))
        return 0, Result(0, b"test result: ok. 2 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out\n")
    p.proc.programs[str(p.root / "bin/cargo")] = cargo
    result = checkout.run(cmd_test_one, "crates/sink/tests/flush.rs")
    assert result.returncode == 5
    assert calls == []
    assert "ccjin prove selects no single file" in result.stderr


def test_cargo_test_one_root_crate(checkout):
    p = checkout.ports
    checkout.write("Cargo.toml", '[package]\nname = "rootc"\n')
    checkout.write("src/lib.rs", "")
    p.env[env_name("CODETEAM_TEST_GROUP")] = "unit"
    result = checkout.run(cmd_test_one, "src/lib.rs")
    assert result.returncode == 5
    assert not p.proc.processes
    assert "no Cargo.toml" not in result.stderr
