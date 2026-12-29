# codechi:test zit
import pytest

from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.zone.cmd_test_one import cmd_test_one


@pytest.mark.parametrize("crate,package,target,group,landing,code,commands", [
    pytest.param("tessera", "tessera", "crates/tessera/tests/server", None, False, 0,
                 [["test", "--manifest-path", "crates/tessera/Cargo.toml", "-p", "tessera", "--test", "server"]],
                 id="server-folder"),
    pytest.param("tessera", "tessera", "crates/tessera/tests/declared", None, False, 0,
                 [["test", "--manifest-path", "crates/tessera/Cargo.toml", "-p", "tessera", "--test", "declared_it"]],
                 id="declared-folder"),
    pytest.param("ring", "ring-engine", "crates/ring/tests/server", None, False, 0,
                 [["test", "--manifest-path", "crates/ring/Cargo.toml", "-p", "ring-engine", "--test", "server"]],
                 id="other-crate-and-package"),
    pytest.param("tessera", "tessera", "crates/tessera/tests/server/handlers.rs", "integration", False, 0,
                 [["test", "--manifest-path", "crates/tessera/Cargo.toml", "-p", "tessera", "--test", "server"]],
                 id="module-integration"),
    pytest.param("tessera", "tessera", "crates/tessera", "integration", False, 5, [], id="crate-refused"),
    pytest.param("tessera", "tessera", "crates/tessera/tests/flat.rs", "integration", False, 5, [], id="flat-refused"),
    pytest.param("tessera", "tessera", "crates/tessera/tests/loose", None, False, 5, [], id="loose-refused"),
    pytest.param("tessera", "tessera", "crates/tessera", "integration", True, 0, [
        ["test", "--manifest-path", "crates/tessera/Cargo.toml", "-p", "tessera", "--test", "client"],
        ["test", "--manifest-path", "crates/tessera/Cargo.toml", "-p", "tessera", "--test", "declared_it"],
        ["test", "--manifest-path", "crates/tessera/Cargo.toml", "-p", "tessera", "--test", "flat"],
        ["test", "--manifest-path", "crates/tessera/Cargo.toml", "-p", "tessera", "--test", "server"],
    ], id="landing-crate"),
])
def test_cargo_nested_folder(checkout, crate, package, target, group, landing, code, commands):
    p = checkout.ports
    checkout.write("Makefile", "test-one:\n\t@true\n")
    checkout.write(f"crates/{crate}/Cargo.toml", f'[package]\nname = "{package}"\n'
                   '[[test]]\nname = "declared_it"\npath = "tests/declared/entry.rs"\n')
    for path in ("src/lib.rs", "tests/flat.rs", "tests/server/main.rs", "tests/server/handlers.rs",
                 "tests/server/routes/mod.rs", "tests/client/main.rs", "tests/client/util.rs",
                 "tests/declared/entry.rs", "tests/declared/helper.rs", "tests/loose/x.rs"):
        checkout.write(f"crates/{crate}/{path}", "")
    for name in (env_name("CODETEAM_TEST_GROUP"), "GROUP", env_name("CODETEAM_LANDING")):
        p.env.pop(name, None)
    if group:
        p.env["GROUP"] = group
    if landing:
        p.env[env_name("CODETEAM_LANDING")] = "1"
    calls = []

    def cargo(call):
        calls.append(list(call.argv))
        return 0, Result(0, b"test result: ok. 2 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out\n")

    p.proc.programs[str(p.root / "bin/cargo")] = cargo
    result = checkout.run(cmd_test_one, target)
    assert result.returncode == code, result.stdout + result.stderr
    assert calls == [[str(p.root / "bin/cargo"), *command] for command in commands]
