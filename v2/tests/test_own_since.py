# codechi:test rit
"""own_since: the ref from which a work order's own commits are counted."""

import pytest
from dan.policy.own_since import own_since


@pytest.mark.parametrize("record, expected", [
    pytest.param({"v55": True, "bookmark": "zone/custom", "base": "abc"}, "zone/custom", id="bookmark-over-base"),
    pytest.param({"v55": True}, "zone/eventlog", id="missing-bookmark"),
    pytest.param({"v55": True, "bookmark": ""}, "zone/eventlog", id="empty-bookmark"),
    pytest.param({"v55": "true", "bookmark": "zone/custom", "base": "base-commit"}, "base-commit", id="string-true"),
    pytest.param({"v55": 1, "bookmark": "zone/custom", "base": "base-commit"}, "base-commit", id="integer-one"),
    pytest.param({"base": "abc"}, "abc", id="missing-v55"),
    pytest.param({}, "", id="missing-v55-and-base"),
    pytest.param({"base": None}, "", id="none-base"),
])
def test_own_since(record, expected):
    assert own_since(record, "eventlog") == expected
