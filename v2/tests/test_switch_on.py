# codechi:test rit
"""v5.5 launch environment and script compatibility."""
from dan.team.constants import CT_HOME, V2_DIR
from dan.team.team import Team
from dan.testing.team import SAVE_PUSH_OFF


def script_lines(team_inputs, root, *, remove=True):
    manifest = {"land": {"v55": True}, "env": {"BASE_ONLY": "/x/base.toml", "JJ_CONFIG": "/x/jj.toml",
                                               "FAKE_ONLY": "{root}/from-session"}}
    cfg = {"session_env": {"orc": {"BASE_ONLY": ""}}} if remove else {}
    team = Team(*team_inputs(root, product="Test", manifest=manifest, cfg=cfg), SAVE_PUSH_OFF)
    team.ports.seats.path_head.insert(0, str(CT_HOME / "share/head"))
    path, _ = team.write_launch_script(team.session("orc"))
    return team.ports.files.read_text(path).splitlines()


def test_base_environment_comes_from_session_env_and_is_expanded(tmp_path, team_inputs):
    exports_base = "export BASE_ONLY=/x/base.toml" in script_lines(team_inputs, tmp_path, remove=False)
    assert exports_base
    lines = script_lines(team_inputs, tmp_path)
    omits_base = "export BASE_ONLY=/x/base.toml" not in lines
    assert omits_base
    assert not any(line.startswith(("export BASE_ONLY=", "export JJ_CONFIG=")) for line in lines)
    expanded = f"export FAKE_ONLY={tmp_path}/from-session" in lines
    assert expanded


def test_path_puts_session_path_head_before_codeteam_bin(tmp_path, team_inputs):
    expected = (f'export PATH="{CT_HOME}/share/head:{CT_HOME}/bin:'
                f'{V2_DIR}/bin:/opt/homebrew/bin:$HOME/.local/bin:$PATH"')
    path_matches = expected in script_lines(team_inputs, tmp_path)
    assert path_matches


def test_v55_script_unsets_only_the_task_list(tmp_path, team_inputs):
    unsets = [line for line in script_lines(team_inputs, tmp_path) if line.startswith("unset ")]
    only_task_list = unsets == ["unset CLAUDE_CODE_TASK_LIST_ID"]
    assert only_task_list
