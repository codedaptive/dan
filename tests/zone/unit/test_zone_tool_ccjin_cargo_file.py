from pathlib import Path

import pytest
from dan.testing.zone import fake_tree
from dan.zone.ccjin_checks import ccjin_test
from dan.zone.ccjin_exit import NO_VERDICT


@pytest.mark.parametrize("target,exit_code,command,expected_rc,refusal,tests", [
    pytest.param("crates/demo/tests/widget.rs", 0,
                 ["test", "--manifest-path", "crates/demo/Cargo.toml", "-p", "demo-pkg", "--test", "widget"],
                 0, None, {"passed": 1, "failed": 0, "skipped": 0}, id="cargo-exit-zero"),
    pytest.param("crates/demo/tests/widget.rs", 0,
                 ["test", "--manifest-path", "crates/demo/Cargo.toml", "-p", "demo-pkg", "--test", "widget"],
                 NO_VERDICT, None, {"passed": 0, "failed": 0, "skipped": 3}, id="cargo-all-ignored"),
    pytest.param("crates/demo/tests/widget.rs", 1,
                 ["test", "--manifest-path", "crates/demo/Cargo.toml", "-p", "demo-pkg", "--test", "widget"],
                 1, None, None, id="cargo-exit-one"),
    pytest.param("crates/demo/src/lib.rs", 0, None, NO_VERDICT,
                 "test-one: crates/demo/src/lib.rs: a by-file run takes a .py or .sh file", None, id="crate-source-refused"),
    pytest.param("loose/x.rs", 0, None, NO_VERDICT,
                 "test-one: loose/x.rs: a by-file run takes a .py or .sh file", None, id="loose-rust-refused"),
])
def test_ccjin_test_cargo_file(zone_ports, target, exit_code, command, expected_rc, refusal, tests, tmp_path, capsys):
    zone_ports.root = Path(__file__).resolve().parents[3]
    fake_tree(zone_ports.files, tmp_path, {
        "crates/demo/Cargo.toml": '[package]\nname = "demo-pkg"\nversion = "0.1.0"\n',
        "jin.toml": '[[check]]\nid = "covering-whole"\nlevel = "unit"\ncovers = ["crates/"]\n',
        target: "",
    })
    calls = []

    def call(root, words):
        calls.append((root, words))
        check = {"id": "covering-whole", "kind": "test", "level": "unit", "verdict": "proven"}
        if tests is not None:
            check["tests"] = tests
        return {"verb": words[0], "checks": [check], "problems": [], "exit": exit_code, "next": ""}

    result = ccjin_test(tmp_path, target, "unit", call, {}, ports=zone_ports)
    if command is None:
        assert calls == []
        assert refusal in capsys.readouterr().out.splitlines()
    else:
        assert calls == [(tmp_path, ["run", "--", str(Path(__file__).resolve().parents[3] / "bin/cargo"), *command])]
    assert result == expected_rc
