# codechi:test rit
from dan.testing import scheduler as loop
import pytest

from dan.deck.collect.team_milestones import team_milestones


class ForbiddenRoot:
    def __truediv__(self, name):
        raise AssertionError("disabled switch must not touch tasks root")


ENABLED = {"status_lists": True}


@pytest.mark.parametrize(("cfg", "root", "want"), [
    *(pytest.param(cfg, ForbiddenRoot(), {}, id=f"disabled_does_not_touch_root_{cfg}")
      for cfg in ({}, {"status_lists": False}, {"status_lists": "false"}, {"status_lists": "true"})),
    pytest.param(ENABLED, ["mortar-milestones"],
                 {"milestones": [{"id": "1", "subject": "Ship", "status": "in_progress"}]}, id="enabled_gives_tasks"),
    pytest.param(ENABLED, [], {}, id="enabled_missing_list_is_empty"),
    pytest.param(ENABLED, ["other-milestones", "mortar"], {},
                 id="the_product_list_not_another"),
])
def test_team_milestones(cfg, root, want):
    if isinstance(root, list):
        for name in root:
            loop.write(loop.root / name / "1.json", '{"id":"1", "subject":"Ship", "status":"in_progress"}')
        root = loop.root
    assert team_milestones(loop.machine, cfg, "mortar", root) == want
