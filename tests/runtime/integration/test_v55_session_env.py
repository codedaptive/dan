# codechi:test zit
import pytest


ON = {"land": {"v55": True, "history": "ccwuji"}}
LANDING_V55 = {"land": {"enabled": True, "v55": True, "history": "ccwuji"}}
OFF = [{}, {"land": {"v55": False}}, {"land": {"v55": "true"}}, {"land": {"v55": 1}}]
OFF_IDS = ["absent", "false", "string", "integer"]


@pytest.mark.parametrize("manifest", OFF, ids=OFF_IDS)
def test_session_path_head_v55_off(runtime_session, team, manifest):
    team.m = manifest
    assert runtime_session.session_path_head(team) == [f"{runtime_session.TOOL_DIR}/bin"]


@pytest.mark.parametrize("manifest", [ON, *OFF], ids=["on", *OFF_IDS])
def test_session_env_keeps_defaults_and_overrides(runtime_session, team, manifest):
    team.m = manifest
    team.env = {"BASH_DEFAULT_TIMEOUT_MS": "123", "CUSTOM": "value"}
    assert runtime_session.session_env(team) == {
        **runtime_session.SESSION_ENV_DEFAULTS, "BASH_DEFAULT_TIMEOUT_MS": "123", "CUSTOM": "value",
    }


def test_session_env_v55_removes_jj_config(runtime_session, team):
    team.m = ON
    team.env = {"JJ_CONFIG": "/x/jj.toml", "CUSTOM": "value"}
    assert runtime_session.session_env(team) == {**runtime_session.SESSION_ENV_DEFAULTS, "CUSTOM": "value"}


@pytest.mark.parametrize("manifest", OFF, ids=OFF_IDS)
def test_session_env_off_keeps_jj_config(runtime_session, team, manifest):
    team.m = manifest
    team.env = {"JJ_CONFIG": "/x/jj.toml", "CUSTOM": "value"}
    assert runtime_session.session_env(team) == {
        **runtime_session.SESSION_ENV_DEFAULTS, "JJ_CONFIG": "/x/jj.toml", "CUSTOM": "value",
    }


@pytest.mark.parametrize("manifest", [{}], ids=["absent"])
def test_launch_off_preserves_path_and_jj_config(runtime_session, team, manifest):
    team.m = manifest
    team.env = {"JJ_CONFIG": "/x/jj.toml"}
    script = script_text(runtime_session, team)
    assert f'export PATH="{runtime_session.TOOL_DIR}/bin:$PATH"' in script.splitlines()
    assert "unset JJ_CONFIG" not in script
    assert "export JJ_CONFIG='/x/jj.toml'" in script.splitlines()


@pytest.mark.parametrize("manifest", [ON, {}, {"land": {"enabled": True}}], ids=["on", "off", "landing"])
def test_launch_always_includes_homebrew_path(runtime_session, team, manifest):
    team.m = manifest
    assert 'export PATH="/opt/homebrew/bin:$HOME/.local/bin:$PATH"' in script_text(runtime_session, team).splitlines()


@pytest.mark.parametrize("lab,has_exchange", [(True, False), (False, True)], ids=["lab", "non-lab"])
def test_launch_exports_lane_exchange(runtime_session, team, tmp_path, lab, has_exchange):
    team.lab, team.repo_name, team.target = lab, "repo", "main"
    runtime_session.ports.files.write_text(team.team_file, '{"lanes": {"z": {"path": "zz"}}}')
    exports = runtime_session.launch_exports(team, "z", "Z-Test", "model")
    assert [v for k, v in exports if k == "CODETEAM_EXCHANGE"] == ([str(tmp_path)] if has_exchange else [])


@pytest.mark.parametrize(
    "manifest,expected",
    [(LANDING_V55, "perkins-v55.md"), ({"land": {"enabled": True}}, "perkins-v55.md"), ({}, None), (ON, None)],
    ids=["landing-v55", "landing-enabled", "no-land", "v55-without-enabled"],
)
def test_land_template_selects_by_manifest(runtime_session, team, tmp_path, manifest, expected):
    team.m = manifest
    runtime_session.ports.files.write_text(tmp_path / "perkins-v55.md", "v55")
    assert runtime_session.land_template(team, tmp_path, "perkins") == (tmp_path / expected if expected else None)


def test_land_template_v55_falls_back_to_land(runtime_session, team, tmp_path):
    team.m = LANDING_V55
    runtime_session.ports.files.write_text(tmp_path / "perkins-land.md", "land")
    assert runtime_session.land_template(team, tmp_path, "perkins") == tmp_path / "perkins-land.md"


def test_land_template_missing_files_returns_none(runtime_session, team, tmp_path):
    team.m = LANDING_V55
    assert runtime_session.land_template(team, tmp_path, "perkins") is None



def script_text(session, team):
    path = session.write_launch_script(
        team, "orc", team.root, "Orc-Test", "", team.root / "role.md", "", "model", "sid", False,
    )
    return session.ports.files.read_text(path)


def test_v55_path_and_jj_config(runtime_session, team):
    team.m, team.env = ON, {"JJ_CONFIG": "/x/jj.toml"}
    lines = script_text(runtime_session, team).splitlines()
    paths = [line for line in lines if line.startswith('export PATH=')]
    assert paths[-1] == 'export PATH="/tools/bin:$PATH"'
    assert "unset JJ_CONFIG" in lines
    assert lines.index("unset JJ_CONFIG") > lines.index(paths[-1])
    assert not any(line.startswith("export JJ_CONFIG=") for line in lines)
