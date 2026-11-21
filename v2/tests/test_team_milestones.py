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


ENABLED = {"status_lists": True}


@pytest.mark.parametrize(("cfg", "root", "want"), [
    *(pytest.param(cfg, ForbiddenRoot(), {}, id=f"disabled_does_not_touch_root_{cfg}")
      for cfg in ({}, {"status_lists": False}, {"status_lists": "false"}, {"status_lists": "true"})),
    pytest.param(ENABLED, FakeRoot({"mortar-milestones": [FakeFile()]}),
                 {"milestones": [{"id": "1", "subject": "Ship", "status": "in_progress"}]}, id="enabled_gives_tasks"),
    pytest.param(ENABLED, FakeRoot({}), {}, id="enabled_missing_list_is_empty"),
    pytest.param(ENABLED, FakeRoot({"other-milestones": [FakeFile()], "mortar": [FakeFile()]}), {},
                 id="the_product_list_not_another"),
])
def test_team_milestones(cfg, root, want):
    assert team_milestones(cfg, "mortar", root) == want
