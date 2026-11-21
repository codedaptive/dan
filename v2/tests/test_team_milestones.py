import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.deck.team_milestones import team_milestones


class FakeFile:
    stem = "1"

    def read_text(self):
        return '{"id":"1", "subject":"Ship", "status":"in_progress"}'


class FakeList:
    def __init__(self, files):
        self.files = files

    def is_dir(self):
        return self.files is not None

    def glob(self, pattern):
        assert pattern == "*.json"
        return self.files


class FakeRoot:
    def __init__(self, folders):
        self.folders = folders

    def __truediv__(self, name):
        return FakeList(self.folders.get(name))


class ForbiddenRoot:
    def __truediv__(self, name):
        raise AssertionError("disabled switch must not touch tasks root")


@pytest.mark.parametrize("cfg", [{}, {"status_lists": False}, {"status_lists": "false"}, {"status_lists": "true"}])
def test_team_milestones_disabled_does_not_touch_root(cfg):
    assert team_milestones(cfg, "mortar", ForbiddenRoot()) == {}


def test_team_milestones_enabled_returns_tasks():
    root = FakeRoot({"mortar-milestones": [FakeFile()]})
    assert team_milestones({"status_lists": True}, "mortar", root) == {
        "milestones": [{"id": "1", "subject": "Ship", "status": "in_progress"}]
    }


def test_team_milestones_enabled_missing_list_is_empty():
    assert team_milestones({"status_lists": True}, "mortar", FakeRoot({})) == {}


def test_team_milestones_uses_product_list_not_other_list():
    root = FakeRoot({"other-milestones": [FakeFile()], "mortar": [FakeFile()]})
    assert team_milestones({"status_lists": True}, "mortar", root) == {}
