# codechi:test rit
"""own_since: the ref from which a work order's own commits are counted."""

import pytest
from dan.policy.own_since import own_since


@pytest.mark.parametrize("record, expected", [
    pytest.param({"bookmark": "zone/custom", "base": "abc"}, "zone/custom", id="bookmark-over-base"),
    pytest.param({"base": "abc"}, "zone/eventlog", id="base-without-bookmark"),
    pytest.param({}, "zone/eventlog", id="missing-bookmark"),
    pytest.param({"bookmark": ""}, "zone/eventlog", id="empty-bookmark"),
    pytest.param({"v55": False, "bookmark": "zone/custom"}, "zone/custom", id="v55-false-bookmark"),
])
def test_own_since(record, expected):
    assert own_since(record, "eventlog") == expected
