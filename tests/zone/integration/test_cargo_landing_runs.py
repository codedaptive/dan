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
    pytest.param("two", "flush_ok flush_err", False, False, 0, [
        ["test", "--manifest-path", "crates/sink/Cargo.toml", "-p", "obs-sink", "--test", "a", "--", "flush_ok", "flush_err"],
        ["test", "--manifest-path", "crates/sink/Cargo.toml", "-p", "obs-sink", "--test", "b", "--", "flush_ok", "flush_err"],
    ], id="selector-words"),
    pytest.param("flattened", None, False, False, 0, [
        ["test", "--manifest-path", "crates/sink/Cargo.toml", "-p", "obs-sink", "--test", "a"],
    ], id="flattened"),
    pytest.param("swift", None, False, False, 0, [
        ["test", "--manifest-path", "crates/sink/Cargo.toml", "-p", "obs-sink", "--test", "a"],
        ["test", "--manifest-path", "crates/sink/Cargo.toml", "-p", "obs-sink", "--test", "b"],
    ], id="swift"),
    pytest.param("pytest-narrowed", None, False, False, 0, [
        ["test", "--manifest-path", "crates/sink/Cargo.toml", "-p", "obs-sink", "--test", "a"],
        ["test", "--manifest-path", "crates/sink/Cargo.toml", "-p", "obs-sink", "--test", "b"],
    ], id="pytest-narrowed"),
    pytest.param("custom-test", None, False, False, 0, [
        ["test", "--manifest-path", "crates/sink/Cargo.toml", "-p", "obs-sink", "--test", "smoke"],
        ["test", "--manifest-path", "crates/sink/Cargo.toml", "-p", "obs-sink", "--test", "a"],
    ], id="custom-test"),
    pytest.param("workspace-with-python", None, False, False, 5, [], id="workspace-with-python"),
    pytest.param("non-landing-symlink-source", None, False, False, 5, [], id="non-landing-symlink-source"),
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
    target = "." if layout in ("root", "workspace", "workspace-no-root-tests", "workspace-with-python") else "crates/sink"
    if layout == "non-landing-symlink-source":
        target = "crates/sink/build.rs"
    if layout in ("symlink", "non-landing-symlink", "non-landing-symlink-source"):
        crate = p.root.parent / "external-sink"
        p.files.ensure_folder(crate / "tests")
        p.files.write_text(crate / "Cargo.toml", '[package]\nname = "obs-sink"\n')
        p.files.write_text(crate / "tests/flush.rs", "")
        p.files.write_text(crate / "build.rs", "")
        p.files.ensure_folder(p.root / "crates")
        p.files.symlink(p.root / "crates/sink", crate)
    elif layout == "root":
        checkout.write("Cargo.toml", '[package]\nname = "rootc"\n')
        checkout.write("src/lib.rs", "")
        checkout.write("tests/flush.rs", "")
        p.env[env_name("CODETEAM_OWNS")] = "src"
    elif layout in ("workspace", "workspace-no-root-tests", "workspace-with-python"):
        checkout.write("Cargo.toml", '[workspace]\nmembers = ["crates/sink"]\n')
        if layout == "workspace":
            checkout.write("tests/x.rs", "")
        else:
            checkout.write("crates/sink/tests/flush.rs", "")
        if layout == "workspace-with-python":
            checkout.write("test_root.py", "def test_root(): pass\n")
        checkout.write("crates/sink/Cargo.toml", '[package]\nname = "obs-sink"\n')
        checkout.write("crates/sink/src/lib.rs", "")
        p.env[env_name("CODETEAM_OWNS")] = "crates/sink"
    else:
        manifest = '[package]\nname = "obs-sink"\n'
        if layout == "custom-test":
            manifest += '[[test]]\nname = "smoke"\npath = "it/smoke.rs"\n'
            checkout.write("crates/sink/it/smoke.rs", "")
        checkout.write("crates/sink/Cargo.toml", manifest)
        checkout.write("crates/sink/src/lib.rs", "")
        if layout == "directory":
            checkout.write("crates/sink/tests/json/main.rs", "")
            checkout.write("crates/sink/tests/json/helper.rs", "")
        elif layout != "planned-no-cargo-target":
            if layout not in ("flattened", "custom-test"):
                checkout.write("crates/sink/tests/b.rs", "")
            checkout.write("crates/sink/tests/a.rs", "")
        if layout == "flattened":
            checkout.write("crates/sink/vendor/copy/Cargo.toml", '[package]\nname = "obs-sink"\n')
        if layout == "swift":
            checkout.write("crates/sink/Package.swift", '.testTarget(name: "SinkTests")\n')
            checkout.write("crates/sink/Tests/SinkTests/Suite.swift", "struct SinkSuite {}\n")
            p.env["SWIFT_TEST_ARGS"] = "--filter SinkSuite"
        if layout == "pytest-narrowed":
            checkout.write("crates/sink/tests/integration/test_x.py", "def test_x(): pass\n")
            p.env["PYTEST_ARGS"] = "crates/sink/tests/integration/test_x.py"
        if layout in ("mixed", "planned-no-cargo-target"):
            checkout.write("crates/sink/tests/check.sh", "exit 0\n")
    if layout not in ("non-landing-symlink", "non-landing-symlink-source"):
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
    swift_calls = []

    def swift(call):
        swift_calls.append(list(call.argv))
        return 0, Result(0, b"Test run with 1 tests\n")

    p.proc.programs[str(p.root / "bin/swift")] = swift
    p.env["ZONE_PYTHON"] = "fixture-python"
    p.proc.programs["fixture-python"] = lambda call: (0, Result(0, b"1 passed in 0.01s\n"))
    result = checkout.run(cmd_test_one, target)
    assert result.returncode == code
    assert calls == [[str(p.root / "bin/cargo"), *command] for command in commands]
    if failed:
        assert "FAIL" in result.stdout
    if code == 5:
        assert "REFUSED" in result.stderr
    if filtered:
        assert "the selector missing filtered out every test" in result.stderr
    if layout in ("symlink", "non-landing-symlink", "non-landing-symlink-source"):
        assert (f"{target} resolves to {p.files.resolve(crate)}, outside the worktree "
                f"{p.files.resolve(p.root)}, so test-one runs no test for it.") in result.stderr
        assert "external-sink" in result.stderr
    if layout in ("non-landing-symlink", "non-landing-symlink-source"):
        assert "Traceback" not in result.stderr
        assert "ValueError" not in result.stderr
    if layout in ("workspace", "workspace-no-root-tests", "workspace-with-python"):
        assert "is a Cargo workspace with no package of its own" in result.stderr
        assert "crates/sink" in result.stderr
    if layout == "planned-no-cargo-target":
        assert "has no integration target" in result.stderr
    if layout == "flattened":
        assert "not a cargo test file" not in result.stdout
    if layout == "swift":
        assert swift_calls == [[str(p.root / "bin/swift"), "test", "--package-path", "crates/sink",
                                "--filter", "^SinkTests[./]SinkSuite[./]"]]
    if layout == "mixed":
        assert shell_calls == [["bash", "crates/sink/tests/check.sh"]]
    if layout == "planned-no-cargo-target":
        assert shell_calls == []
    assert read_faults(p.files, fault_log_path(p.home), 0, float("inf")) == []
