"""Task list selection is a pure function of the session and switch."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.task_list_id import task_list_id  # noqa: E402


def test_orchestrator_uses_milestones():
    assert task_list_id(True, "mortar", "orc", "staff", "") == "mortar-milestones"


@pytest.mark.parametrize("role", ["designer", "Designer"])
def test_designer_uses_milestones_case_insensitively(role):
    assert task_list_id(True, "mortar", "design", "staff", role) == "mortar-milestones"


def test_lane_uses_its_own_list():
    assert task_list_id(True, "mortar", "core", "lane", "") == "mortar-core"


def test_guard_staff_has_no_list():
    assert task_list_id(True, "mortar", "kong", "staff", "guard") is None


def test_builder_staff_has_no_list():
    assert task_list_id(True, "mortar", "nagatha", "staff", "builder") is None


@pytest.mark.parametrize("key,kind,role", [
    ("orc", "staff", ""),
    ("design", "staff", "designer"),
    ("core", "lane", ""),
])
def test_off_disables_every_session_list(key, kind, role):
    assert task_list_id(False, "mortar", key, kind, role) is None
