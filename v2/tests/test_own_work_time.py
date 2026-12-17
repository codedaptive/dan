# codechi:test rit
"""own_work_time: when a work order's tree last moved, by its own commits (D580's extraction from
patrol.stalled_work_orders). Unit tests: observe the history reads on a fake repository."""
from pathlib import Path
from unittest.mock import Mock, call

import pytest
from dan.patrol.own_work_time import own_work_time
from dan.testing.patrol_records import work_tree


def test_git_failing_is_none(patrol_inputs):
    assert own_work_time(patrol_inputs().git, Path("/tree"), "abc") is None


@pytest.mark.parametrize("base, count, expected, expected_calls", [
    pytest.param("", "2", None, [], id="no-base"),
    pytest.param("abc", "0", None, [call.count_since("/tree", "abc")], id="no-commits"),
    pytest.param("abc", "", None, [call.count_since("/tree", "abc")], id="empty-count"),
    pytest.param("abc", "2", 1700000000.0, [call.count_since("/tree", "abc"), call.tip_time("/tree")],
                 id="own-commits"),
])
def test_own_work_time(patrol_inputs, base, count, expected, expected_calls):
    ports = patrol_inputs()
    if count:
        ref = work_tree(ports, Path("/tree"), 1700000000, int(count))
        ports.git.create_branch("/tree", "abc", ref)
    history = Mock(wraps=ports.git)
    assert own_work_time(history, Path("/tree"), base) == expected
    assert history.mock_calls == expected_calls
