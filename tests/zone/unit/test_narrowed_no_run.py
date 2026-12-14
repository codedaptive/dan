import pytest
from dan.zone.narrowed_no_run import narrowed_no_run
from dan.zone.narrowed_zone_refused import narrowed_zone_refused


@pytest.mark.parametrize("env,runs,expected,out", [
    pytest.param({"PYTEST_ARGS": "-k x"}, [], 6, "test-one: pkg: the filter selected no test\n", id="pytest-empty"),
    pytest.param({"SWIFT_TEST_ARGS": "--filter X"}, [], 6, "test-one: pkg: the filter selected no test\n", id="swift-empty"),
    pytest.param({"CARGO_TEST_ARGS": "x"}, [], 6, "test-one: pkg: the filter selected no test\n", id="cargo-empty"),
    pytest.param({"PYTEST_ARGS": "-k x"}, [("py", "x")], None, "", id="pytest-runs"),
    pytest.param({"SWIFT_TEST_ARGS": "--filter X"}, [("py", "x")], None, "", id="swift-runs"),
    pytest.param({"CARGO_TEST_ARGS": "x"}, [("py", "x")], None, "", id="cargo-runs"),
    pytest.param({"PYTEST_ARGS": " \t "}, [], None, "", id="blank-empty"),
    pytest.param({}, [], None, "", id="unnarrowed-empty"),
    pytest.param({"CODETEAM_CCJIN_INNER": "1"}, [], 6,
                 "test-one: pkg: no test, and the folder is no zone\n", id="inner-empty"),
    pytest.param({"CODETEAM_CCJIN_INNER": "1"}, [("py", "x")], None, "", id="inner-runs"),
])
def test_narrowed_no_run(zone_ports, env, runs, expected, out, capsys):
    for name in ("PYTEST_ARGS", "SWIFT_TEST_ARGS", "CARGO_TEST_ARGS", "CODETEAM_CCJIN_INNER"):
        zone_ports.env.pop(name, None)
    for name, value in env.items():
        zone_ports.env[name] = value
    assert narrowed_no_run(runs, "pkg", ports=zone_ports) == expected
    captured = capsys.readouterr()
    assert captured.out == out
    assert captured.err == ""


@pytest.mark.parametrize("target,narrowed,expected", [
    pytest.param(".", True, True, id="root"),
    pytest.param("pkg", True, True, id="lane"),
    pytest.param("pkg/sub", True, False, id="subfolder"),
    pytest.param("pkg/sub/t.py", True, False, id="file"),
    pytest.param("pkg", False, False, id="unnarrowed-lane"),
])
def test_narrowed_zone_refused(zone_ports, target, narrowed, expected, tmp_path, capsys):
    for name in ("PYTEST_ARGS", "SWIFT_TEST_ARGS", "CARGO_TEST_ARGS", "CODETEAM_CCJIN_INNER"):
        zone_ports.env.pop(name, None)
    zone_ports.env.pop("CODETEAM_SESSION", None)
    zone_ports.env.pop("CODETEAM_ZONE", None)
    zone_ports.files.ensure_folder(tmp_path / "pkg/sub")
    zone_ports.files.write_atomic(tmp_path / "pkg/sub/t.py", "x = 1\n")
    manifest = tmp_path / "team.toml"
    zone_ports.files.write_atomic(manifest, '[[lanes]]\nname = "pkg"\npath = "pkg"\n')
    zone_ports.env["CODETEAM_MANIFEST"] = str(manifest)
    if narrowed:
        zone_ports.env["SWIFT_TEST_ARGS"] = "--filter X"
    assert narrowed_zone_refused(tmp_path, target, ports=zone_ports) is expected
    captured = capsys.readouterr()
    assert captured.out == ""
    if expected:
        assert len(captured.err.splitlines()) == 1
        assert target in captured.err
        assert "DIR" in captured.err
    else:
        assert captured.err == ""
