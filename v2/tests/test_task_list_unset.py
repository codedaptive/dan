# codechi:test rit
"""The final launch environment determines whether the inherited task list is unset."""

import pytest

from dan.team.task_list_unset import task_list_unset


@pytest.mark.parametrize("env, expected, check_unchanged", [
    pytest.param({"CLAUDE_CODE_TASK_LIST_ID": "mortar-milestones", "OTHER": "x"}, [], True, id="on"),
    pytest.param({"OTHER": "x"}, ["unset CLAUDE_CODE_TASK_LIST_ID"], True, id="off-other"),
    pytest.param({}, ["unset CLAUDE_CODE_TASK_LIST_ID"], True, id="off-empty"),
    pytest.param({"CLAUDE_CODE_TASK_LIST_ID": ""}, [], False, id="present-empty"),
])
def test_task_list_unset(env, expected, check_unchanged):
    before = env.copy()
    assert task_list_unset(env) == expected
    if check_unchanged:
        assert env == before
