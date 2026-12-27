# codechi:test rit
"""Launch scripts carry only the task list selected for their session."""
import shlex

import pytest

from dan.team.team import Team
from dan.testing.team import SAVE_PUSH_OFF


def script_lines(team_inputs, root, cfg, assistants, key, kind):
    team = Team(*team_inputs(root, product="mortar", lanes=["core"], assistants=assistants, cfg=cfg), SAVE_PUSH_OFF)
    session = team.session(key)
    assert session.kind == kind
    path, _ = team.write_launch_script(session)
    return team.ports.files.read_text(path).splitlines()


@pytest.mark.parametrize("cfg, assistants, key, kind, expected", [
    pytest.param({"status_lists": True}, {"kong": {"role": "guard"}}, "kong", "staff", "UNSET", id="guard"),
    pytest.param({"status_lists": True}, {}, "orc", "staff", "mortar-orc", id="orc"),
    pytest.param({}, None, "orc", "staff", "UNSET", id="off"),
    pytest.param({"status_lists": True, "session_env": {"orc": {"CLAUDE_CODE_TASK_LIST_ID": ""}}}, {},
                 "orc", "staff", "UNSET", id="empty-overlay"),
    pytest.param({"session_env": {"orc": {"CLAUDE_CODE_TASK_LIST_ID": "own-list"}}}, None,
                 "orc", "staff", "own-list", id="off-overlay"),
])
def test_launched_task_list(tmp_path, team_inputs, cfg, assistants, key, kind, expected):
    env = {"CLAUDE_CODE_TASK_LIST_ID": "loop-inherited"}
    for line in script_lines(team_inputs, tmp_path, cfg, assistants, key, kind):
        if line.startswith("unset "):
            env.pop(line.removeprefix("unset "), None)
        if line.startswith("export CLAUDE_CODE_TASK_LIST_ID="):
            name, value = shlex.split(line)[1].split("=", 1)
            env[name] = value
    task_list_matches = env.get("CLAUDE_CODE_TASK_LIST_ID", "UNSET") == expected
    assert task_list_matches


@pytest.mark.parametrize("cfg, assistants, key, kind, expected", [
    pytest.param({"status_lists": True}, {}, "orc", "staff",
                 "export CLAUDE_CODE_TASK_LIST_ID=mortar-orc", id="orc"),
    pytest.param({"status_lists": True}, {}, "core", "lane",
                 "export CLAUDE_CODE_TASK_LIST_ID=mortar-core", id="lane"),
    pytest.param({"status_lists": True}, {"kong": {"role": "guard"}}, "kong", "staff", None, id="guard"),
    pytest.param({"status_lists": True, "session_env": {"orc": {"CLAUDE_CODE_TASK_LIST_ID": ""}}}, {},
                 "orc", "staff", None, id="empty-overlay"),
    pytest.param({}, None, "orc", "staff", None, id="off-orc"),
    pytest.param({}, None, "core", "lane", None, id="off-lane"),
])
def test_launch_script_task_list(tmp_path, team_inputs, cfg, assistants, key, kind, expected):
    lines = script_lines(team_inputs, tmp_path, cfg, assistants, key, kind)
    if expected is None:
        assert not any(line.startswith("export CLAUDE_CODE_TASK_LIST_ID=") for line in lines)
    else:
        present = expected in lines
        assert present

