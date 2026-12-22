# codechi:test rit
"""The task list variable is a pure function of the switch, the session and its assistant role."""
from types import SimpleNamespace

import pytest

from dan.team.task_list_env import task_list_env

ON = {"status_lists": True}


def team(**assistants):
    return SimpleNamespace(assistants=assistants)


@pytest.mark.parametrize("cfg, key, kind, t, expected", [
    pytest.param(ON, "orc", "staff", team(), {"CLAUDE_CODE_TASK_LIST_ID": "mortar-orc"}, id="orc"),
    *[pytest.param(ON, "design", "staff", team(design={"role": role}),
                   {"CLAUDE_CODE_TASK_LIST_ID": "mortar-milestones"}, id=f"designer-{role}")
      for role in ("designer", "Designer")],
    pytest.param(ON, "core", "lane", team(), {"CLAUDE_CODE_TASK_LIST_ID": "mortar-core"}, id="lane"),
    pytest.param(ON, "kong", "staff", team(kong={"role": "guard"}), {}, id="guard"),
    pytest.param(ON, "nagatha", "staff", team(nagatha={"role": "builder"}), {}, id="builder"),
    *[pytest.param(cfg, key, kind, SimpleNamespace(), {}, id=f"off-{i}-{key}")
      for i, cfg in enumerate(({}, {"status_lists": False}, {"status_lists": "false"}, {"status_lists": "true"}))
      for key, kind in (("orc", "staff"), ("design", "staff"), ("core", "lane"))],
])
def test_task_list_env(cfg, key, kind, t, expected):
    matches = task_list_env(cfg, "mortar", key, kind, t) == expected
    assert matches
