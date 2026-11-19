"""The final launch environment determines whether the inherited task list is unset."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.task_list_unset import task_list_unset  # noqa: E402


def test_on_keeps_task_list():
    assert task_list_unset({"CLAUDE_CODE_TASK_LIST_ID": "mortar-milestones", "OTHER": "x"}) == []


@pytest.mark.parametrize("env", [{"OTHER": "x"}, {}])
def test_off_unsets_inherited_task_list(env):
    assert task_list_unset(env) == ["unset CLAUDE_CODE_TASK_LIST_ID"]


def test_env_left_by_empty_overlay_unsets_task_list():
    # The env a session_env overlay of "" leaves: the task list key gone, the rest kept. That the overlay removes
    # the key is proved for real in integration/test_launch_task_list.py.
    assert task_list_unset({"CODETEAM_SESSION": "orc", "HERDR_AGENT": "claude"}) == ["unset CLAUDE_CODE_TASK_LIST_ID"]


def test_overlay_own_value_keeps_task_list():
    assert task_list_unset({"CLAUDE_CODE_TASK_LIST_ID": "own-list"}) == []


def test_present_empty_value_keeps_task_list():
    assert task_list_unset({"CLAUDE_CODE_TASK_LIST_ID": ""}) == []


@pytest.mark.parametrize("env", [{"CLAUDE_CODE_TASK_LIST_ID": "mortar-milestones", "OTHER": "x"}, {"OTHER": "x"}, {}])
def test_does_not_mutate_argument(env):
    before = env.copy()
    task_list_unset(env)
    assert env == before
