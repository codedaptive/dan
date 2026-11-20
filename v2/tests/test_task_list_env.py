"""The task list variable is a pure function of the switch, the session and its assistant role."""
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.task_list_env import task_list_env  # noqa: E402

ON = {"status_lists": True}


def team(**assistants):
    return SimpleNamespace(assistants=assistants)


def test_orchestrator_uses_milestones():
    assert task_list_env(ON, "mortar", "orc", "staff", team()) == {"CLAUDE_CODE_TASK_LIST_ID": "mortar-milestones"}


@pytest.mark.parametrize("role", ["designer", "Designer"])
def test_designer_uses_milestones_case_insensitively(role):
    t = team(design={"role": role})
    assert task_list_env(ON, "mortar", "design", "staff", t) == {"CLAUDE_CODE_TASK_LIST_ID": "mortar-milestones"}


def test_lane_uses_its_own_list():
    assert task_list_env(ON, "mortar", "core", "lane", team()) == {"CLAUDE_CODE_TASK_LIST_ID": "mortar-core"}


def test_guard_staff_has_no_list():
    assert task_list_env(ON, "mortar", "kong", "staff", team(kong={"role": "guard"})) == {}


def test_builder_staff_has_no_list():
    assert task_list_env(ON, "mortar", "nagatha", "staff", team(nagatha={"role": "builder"})) == {}


@pytest.mark.parametrize("cfg", [{}, {"status_lists": False}, {"status_lists": "false"}, {"status_lists": "true"}])
@pytest.mark.parametrize("key,kind", [("orc", "staff"), ("design", "staff"), ("core", "lane")])
def test_off_adds_nothing_and_reads_no_assistants(cfg, key, kind):
    # No `assistants` attribute: reading it would raise AttributeError.
    assert task_list_env(cfg, "mortar", key, kind, SimpleNamespace()) == {}
