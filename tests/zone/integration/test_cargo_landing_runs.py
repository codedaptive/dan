# codechi:test zit
import pytest
from dan.failures.read_faults import read_faults
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.paths.fault_log import fault_log_path
from dan.zone.cmd_test_one import cmd_test_one


@pytest.mark.parametrize("layout,selector,failed,filtered,code,commands", [
    pytest.param("two", None, False, False, 0, [
        ["test", "--manifest-path", "crates/sink/Cargo.toml", "-p", "obs-sink", "--test", "a"],
        ["test", "--manifest-path", "crates/sink/Cargo.toml", "-p", "obs-sink", "--test", "b"],
    ], id="two-targets"),
    pytest.param("two", "flush_ok", False, False, 0, [
        ["test", "--manifest-path", "crates/sink/Cargo.toml", "-p", "obs-sink", "--test", "a", "flush_ok"],
        ["test", "--manifest-path", "crates/sink/Cargo.toml", "-p", "obs-sink", "--test", "b", "flush_ok"],
    ], id="selector"),
    pytest.param("two", None, True, False, 1, [
        ["test", "--manifest-path", "crates/sink/Cargo.toml", "-p", "obs-sink", "--test", "a"],
        ["test", "--manifest-path", "crates/sink/Cargo.toml", "-p", "obs-sink", "--test", "b"],
    ], id="target-fails"),
    pytest.param("directory", None, False, False, 0, [
        ["test", "--manifest-path", "crates/sink/Cargo.toml", "-p", "obs-sink", "--test", "json"],
    ], id="directory-target"),
    pytest.param("root", None, False, False, 0, [
        ["test", "--manifest-path", "Cargo.toml", "-p", "rootc", "--test", "flush"],
    ], id="root-crate"),
    pytest.param("two", "missing", False, True, 5, [
        ["test", "--manifest-path", "crates/sink/Cargo.toml", "-p", "obs-sink", "--test", "a", "missing"],
        ["test", "--manifest-path", "crates/sink/Cargo.toml", "-p", "obs-sink", "--test", "b", "missing"],
    ], id="selector-matches-nothing"),
    pytest.param("symlink", None, False, False, 5, [], id="external-symlink"),
    pytest.param("non-landing-symlink", None, False, False, 5, [], id="non-landing-external-symlink"),
    pytest.param("workspace", None, False, False, 5, [], id="workspace-only"),
    pytest.param("workspace-no-root-tests", None, False, False, 5, [], id="workspace-no-root-tests"),
    pytest.param("planned-no-cargo-target", None, False, False, 5, [], id="planned-no-cargo-target"),
    pytest.param("mixed", None, False, False, 0, [
        ["test", "--manifest-path", "crates/sink/Cargo.toml", "-p", "obs-sink", "--test", "a"],
        ["test", "--manifest-path", "crates/sink/Cargo.toml", "-p", "obs-sink", "--test", "b"],
    ], id="planned-and-cargo"),
])
def test_cargo_landing_runs(checkout, layout, selector, failed, filtered, code, commands):
    p = checkout.ports
    target = "." if layout in ("root", "workspace", "workspace-no-root-tests") else "crates/sink"
    if layout in ("symlink", "non-landing-symlink"):
        crate = p.root.parent / "external-sink"
        p.files.ensure_folder(crate / "tests")
        p.files.write_text(crate / "Cargo.toml", '[package]\nname = "obs-sink"\n')
        p.files.write_text(crate / "tests/flush.rs", "")
        p.files.ensure_folder(p.root / "crates")
        p.files.symlink(p.root / target, crate)
    elif layout == "root":
        checkout.write("Cargo.toml", '[package]\nname = "rootc"\n')
        checkout.write("src/lib.rs", "")
        checkout.write("tests/flush.rs", "")
        p.env[env_name("CODETEAM_OWNS")] = "src"
    elif layout in ("workspace", "workspace-no-root-tests"):
        checkout.write("Cargo.toml", '[workspace]\nmembers = ["crates/sink"]\n')
        if layout == "workspace":
            checkout.write("tests/x.rs", "")
        else:
            checkout.write("crates/sink/tests/flush.rs", "")
        checkout.write("crates/sink/Cargo.toml", '[package]\nname = "obs-sink"\n')
        checkout.write("crates/sink/src/lib.rs", "")
        p.env[env_name("CODETEAM_OWNS")] = "crates/sink"
    else:
        checkout.write("crates/sink/Cargo.toml", '[package]\nname = "obs-sink"\n')
        checkout.write("crates/sink/src/lib.rs", "")
        if layout == "directory":
            checkout.write("crates/sink/tests/json/main.rs", "")
            checkout.write("crates/sink/tests/json/helper.rs", "")
        elif layout != "planned-no-cargo-target":
            checkout.write("crates/sink/tests/b.rs", "")
            checkout.write("crates/sink/tests/a.rs", "")
        if layout in ("mixed", "planned-no-cargo-target"):
            checkout.write("crates/sink/tests/check.sh", "exit 0\n")
    if layout != "non-landing-symlink":
        p.env[env_name("CODETEAM_LANDING")] = "1"
    p.env[env_name("CODETEAM_TEST_GROUP")] = "integration"
    if selector:
        p.env[env_name("CODETEAM_RIT_SELECTOR")] = selector
    calls = []

    def cargo(call):
        calls.append(list(call.argv))
        if failed and call.argv[-1] == "b":
            return 0, Result(101, b"test result: FAILED. 1 passed; 1 failed; 0 ignored; 0 measured; 0 filtered out\n")
        if filtered:
            return 0, Result(0, b"test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 3 filtered out\n")
        return 0, Result(0, b"test result: ok. 2 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out\n")

    p.proc.programs[str(p.root / "bin/cargo")] = cargo
    shell_calls = []

    def shell(call):
        shell_calls.append(list(call.argv))
        return 0, Result(0)

    p.proc.programs["bash"] = shell
    result = checkout.run(cmd_test_one, target)
    assert result.returncode == code
    assert calls == [[str(p.root / "bin/cargo"), *command] for command in commands]
    if failed:
        assert "FAIL" in result.stdout
    if filtered or layout in ("symlink", "non-landing-symlink", "workspace",
                              "workspace-no-root-tests", "planned-no-cargo-target"):
        assert "REFUSED" in result.stderr
    if layout == "non-landing-symlink":
        assert "Traceback" not in result.stderr
        assert "ValueError" not in result.stderr
    if layout in ("workspace", "workspace-no-root-tests"):
        assert "crates/sink" in result.stderr
    if layout == "mixed":
        assert shell_calls == [["bash", "crates/sink/tests/check.sh"]]
    if layout == "planned-no-cargo-target":
        assert shell_calls == []
    assert read_faults(p.files, fault_log_path(p.home), 0, float("inf")) == []
