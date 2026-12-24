# codechi:test zut
import pytest
from dan.paths.env_name import env_name
from dan.zone.narrowed_no_run import narrowed_no_run


@pytest.mark.parametrize("env,runs,expected,out", [
    pytest.param({"PYTEST_ARGS": "-k x"}, [], 6, "test-one: pkg: the filter selected no test\n", id="pytest-empty"),
    pytest.param({"SWIFT_TEST_ARGS": "--filter X"}, [], 6, "test-one: pkg: the filter selected no test\n", id="swift-empty"),
    pytest.param({"CARGO_TEST_ARGS": "x"}, [], 6, "test-one: pkg: the filter selected no test\n", id="cargo-empty"),
    pytest.param({"PYTEST_ARGS": "-k x"}, [("py", "x")], None, "", id="pytest-runs"),
    pytest.param({"SWIFT_TEST_ARGS": "--filter X"}, [("py", "x")], None, "", id="swift-runs"),
    pytest.param({"CARGO_TEST_ARGS": "x"}, [("py", "x")], None, "", id="cargo-runs"),
    pytest.param({"PYTEST_ARGS": " \t "}, [], None, "", id="blank-empty"),
    pytest.param({}, [], None, "", id="unnarrowed-empty"),
])
def test_narrowed_no_run(zone_ports, env, runs, expected, out, capsys):
    for name in ("PYTEST_ARGS", "SWIFT_TEST_ARGS", "CARGO_TEST_ARGS", env_name("CODETEAM_CCJIN_INNER")):
        zone_ports.env.pop(name, None)
    for name, value in env.items():
        zone_ports.env[name] = value
    assert narrowed_no_run(runs, "pkg", ports=zone_ports) == expected
    captured = capsys.readouterr()
    assert captured.out == out
    assert captured.err == ""
