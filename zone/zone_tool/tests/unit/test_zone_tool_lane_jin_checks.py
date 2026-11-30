import pytest

from zone_tool.lane_jin_checks import lane_jin_checks


@pytest.mark.parametrize("variables,expected", [
    pytest.param({"CODETEAM_OWNS": "zone:bin", "CODETEAM_SESSION": "other"},
                 ("zonetool", {"unit": ["typecheck", "zonetool-unit"], "zone": ["zonetool-zone"]}), id="owns-wins"),
    pytest.param({"CODETEAM_OWNS": "missing", "CODETEAM_SESSION": "other"},
                 ("other", {"unit": ["other-unit"]}), id="session-fallback"),
    pytest.param({"CODETEAM_SESSION": "folder"}, None, id="folder-lane"),
    pytest.param(None, None, id="no-manifest"),
])
def test_lane_jin_checks(tmp_path, variables, expected):
    manifest = tmp_path / "team.toml"
    manifest.write_text('''\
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
''')
    environ = {} if variables is None else {"CODETEAM_MANIFEST": str(manifest), **variables}
    assert lane_jin_checks(environ) == expected
