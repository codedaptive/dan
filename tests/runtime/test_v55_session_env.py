# codechi:test zit
import pytest


ON = {"land": {"enabled": True, "history": "ccwuji"}}
OFF = [{}]
OFF_IDS = ["absent"]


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


def test_launch_off_preserves_path_and_jj_config(runtime_session, team):
    team.m = {}
    team.env = {"JJ_CONFIG": "/x/jj.toml"}
    script = script_text(runtime_session, team)
    assert f'export PATH="{runtime_session.TOOL_DIR}/bin:$PATH"' in script.splitlines()
    assert "unset JJ_CONFIG" not in script
    assert "export JJ_CONFIG='/x/jj.toml'" in script.splitlines()


@pytest.mark.parametrize("manifest", [ON, {}], ids=["landing", "off"])
def test_launch_always_includes_homebrew_path(runtime_session, team, manifest):
    team.m = manifest
    assert 'export PATH="/opt/homebrew/bin:$HOME/.local/bin:$PATH"' in script_text(runtime_session, team).splitlines()


@pytest.mark.parametrize(
    "manifest,files,expected",
    [pytest.param(ON, ("perkins-v55.md", "perkins-land.md"), "perkins-v55.md", id="landing"),
     pytest.param({}, ("perkins-v55.md",), None, id="no-land"),
     pytest.param({"land": {"enabled": True, "approval": "scripted"}},
                  ("perkins-v55-scripted.md", "perkins-v55.md"), "perkins-v55-scripted.md", id="scripted"),
     pytest.param({"land": {"enabled": True, "approval": "scripted"}},
                  ("perkins-v55.md",), "perkins-v55.md", id="scripted-fallback"),
     pytest.param(ON, ("perkins-land.md",), None, id="no-legacy-fallback"),
     pytest.param(ON, (), None, id="missing")],
)
def test_land_template_selects_by_manifest(runtime_session, team, tmp_path, manifest, files, expected):
    team.m = manifest
    for name in files:
        runtime_session.ports.files.write_text(tmp_path / name, "template")
    assert runtime_session.land_template(team, tmp_path, "perkins") == (tmp_path / expected if expected else None)



def script_text(session, team, recover=False):
    path = session.write_launch_script(
        team, "orc", team.root, "Orc-Test", "", team.root / "role.md", "", "claude-opus-5-5", "sid", False, recover,
    )
    return session.ports.files.read_text(path)


def test_recover_launch_prompt_reads_handoff(runtime_session, team):
    script = script_text(runtime_session, team, recover=True)
    assert f"{runtime_session.TOOL_DIR / 'v2' / 'bin' / 'codeteam2'} handoff {team.manifest} --read" in script
    assert "reports/handoff.md" not in script


def test_v55_path_and_jj_config(runtime_session, team):
    team.m, team.env = ON, {"JJ_CONFIG": "/x/jj.toml"}
    lines = script_text(runtime_session, team).splitlines()
    paths = [line for line in lines if line.startswith('export PATH=')]
    assert paths[-1] == 'export PATH="/tools/bin:$PATH"'
    assert "unset JJ_CONFIG" in lines
    assert lines.index("unset JJ_CONFIG") > lines.index(paths[-1])
    assert not any(line.startswith("export JJ_CONFIG=") for line in lines)
