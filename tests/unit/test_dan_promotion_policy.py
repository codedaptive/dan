# codechi:test zut
import json

import pytest

from dan.model.wuji import PUBLISH_EVIDENCE
from dan.promotion.policy import policy


@pytest.mark.parametrize(
    ("integration_branch", "base_branch", "expected"),
    [
        ("integration", "develop-2.x", {
            "transitions": {
                "land": {"default": ["approval"], "parents": {"integration": ["approval"]}},
                "publish": {
                    "default": ["ccjin-proven|g7-passed|comments-only|g7-no-new-failure"],
                    "parents": {"develop-2.x": ["ccjin-proven|g7-passed|comments-only|g7-no-new-failure"]},
                },
            },
            "reporters": {"approval": ["kong", "codeteam-land"]},
        }),
        ("integration-2x", "main", {
            "transitions": {
                "land": {"default": ["approval"], "parents": {"integration-2x": ["approval"]}},
                "publish": {
                    "default": ["ccjin-proven|g7-passed|comments-only|g7-no-new-failure"],
                    "parents": {"main": ["ccjin-proven|g7-passed|comments-only|g7-no-new-failure"]},
                },
            },
            "reporters": {"approval": ["kong", "codeteam-land"]},
        }),
    ],
)
def test_policy(integration_branch, base_branch, expected):
    result = policy(integration_branch, base_branch)
    assert result == expected
    assert set(result) == {"transitions", "reporters"}
    assert "hotfix" not in result["transitions"]
    assert result["reporters"] == {"approval": ["kong", "codeteam-land"]}
    assert result["transitions"]["publish"]["default"] == ["|".join(PUBLISH_EVIDENCE)]
    assert json.loads(json.dumps(result)) == result
    for transition in result["transitions"].values():
        for items in [transition["default"], *transition["parents"].values()]:
            assert items
            assert all(isinstance(item, str) and item and all(item.split("|")) for item in items)
    for items in result["reporters"].values():
        assert items
        assert all(isinstance(item, str) and item and all(item.split("|")) for item in items)
