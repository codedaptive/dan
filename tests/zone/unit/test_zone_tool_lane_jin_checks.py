import pytest
from dan.zone.lane_jin_checks import lane_jin_checks


@pytest.mark.parametrize("variables,expected,stderr_parts,orc_checks", [
    pytest.param({"CODETEAM_OWNS": "zone:bin", "CODETEAM_SESSION": "other"},
                 ("zonetool", {"unit": ["typecheck", "zonetool-unit"], "zone": ["zonetool-zone"]}), (), False, id="owns-wins"),
    pytest.param({"CODETEAM_OWNS": "missing", "CODETEAM_SESSION": "other"},
                 ("other", {"unit": ["other-unit"]}), (), False, id="session-fallback"),
    pytest.param({"CODETEAM_SESSION": "folder"}, None, (), False, id="folder-lane"),
    pytest.param(None, None, (), False, id="no-manifest"),
    pytest.param({"CODETEAM_OWNS": "nameless-zone:nameless-bin"}, None,
                 ("nameless-zone", "nameless-bin"), False, id="nameless"),
    pytest.param({"CODETEAM_SESSION": "orc"},
                 ("orc", {"unit": ["orc-unit"], "zone": ["tests-integration"]}), (), True, id="orc-with-checks"),
    pytest.param({"CODETEAM_SESSION": "orc"}, None, (), False, id="orc-without-checks"),
    pytest.param({"CODETEAM_SESSION": "zonetool"},
                 ("zonetool", {"unit": ["typecheck", "zonetool-unit"], "zone": ["zonetool-zone"]}),
                 (), True, id="orc-table-lane-name-wins"),
    pytest.param({"CODETEAM_OWNS": "zone:bin", "CODETEAM_SESSION": "orc"},
                 ("zonetool", {"unit": ["typecheck", "zonetool-unit"], "zone": ["zonetool-zone"]}),
                 (), True, id="orc-table-lane-owns-wins"),
])
def test_lane_jin_checks(zone_ports, tmp_path, capsys, variables, expected, stderr_parts, orc_checks):
    manifest = tmp_path / "team.toml"
    zone_ports.files.write_atomic(manifest, ('orchestrator_jin_checks = { unit = ["orc-unit"], zone = ["tests-integration"] }\n'
                         if orc_checks else '') + '''\
[[lanes]]
name = "zonetool"
path = "."
owns = ["zone", "bin"]
jin_checks = { unit = ["typecheck", "zonetool-unit"], zone = ["zonetool-zone"] }
[[lanes]]
name = "other"
path = "."
owns = ["other"]
jin_checks = { unit = ["other-unit"] }
[[lanes]]
name = "folder"
path = "pkg"
owns = ["pkg"]
[[lanes]]
owns = ["nameless-zone", "nameless-bin"]
jin_checks = { unit = ["nameless-unit"] }
''')
    environ = {} if variables is None else {"CODETEAM_MANIFEST": str(manifest), **variables}
    assert lane_jin_checks(environ, ports=zone_ports) == expected
    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == (1 if stderr_parts else 0)
    assert all(part in lines[0] for part in stderr_parts)
