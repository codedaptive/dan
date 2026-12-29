# codechi:test zut
import pytest

from dan.model.process import Result
from dan.zone.cmd_test_one import cmd_test_one


@pytest.mark.parametrize("target,owns,exit_code,expected_code,args", [
    pytest.param("crates/atlas/tests/api", None, 0, 0,
                 ["--test", "api"], id="api-success"),
    pytest.param("crates/atlas/tests/api", None, 101, 1,
                 ["--test", "api"], id="api-failure"),
    pytest.param("crates/atlas/tests/helpers", None, 0, 0,
                 None, id="rust-sources-no-target"),
    pytest.param(".", "crates/atlas/tests/api:crates/atlas/tests/db", 0, 0,
                 ["--test", "api", "--test", "db"], id="merged-targets"),
    pytest.param(".", "crates/atlas:crates/atlas/tests/api", 0, 0,
                 None, id="package-root-wins"),
])
def test_cmd_test_one_nested_cargo(zone_ports, cargo_tree, capsys, target, owns, exit_code, expected_code, args):
    zone_ports.env["CODETEAM_MANIFEST"] = str(cargo_tree / "team.toml")
    if owns is not None:
        zone_ports.env["CODETEAM_OWNS"] = owns
    calls = []

    def cargo(call):
        calls.append((list(call.argv), call.cwd))
        return 0, Result(exit_code)

    executable = str(zone_ports.root / "bin/cargo")
    zone_ports.proc.programs[executable] = cargo
    result = cmd_test_one([target], ports=zone_ports)
    expected = [] if args is None else [([executable, "test", "--manifest-path", "crates/atlas/Cargo.toml", *args], cargo_tree)]
    assert calls == expected
    assert len(zone_ports.proc.processes) == len(expected)
    assert result == expected_code
    assert (f"test-one: {target}: no tests" in capsys.readouterr().out) == (args is None)
