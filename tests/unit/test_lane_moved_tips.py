"""Queue-time tips are compared to each member's current branch head."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from lane_moved_tips import lane_moved_tips


@pytest.mark.parametrize("members, heads, expected", [
    ([("one", "old-one"), ("same", "same-tip"), ("two", "old-two")],
     {"one": "new-one", "same": "same-tip", "two": "new-two"},
     [("one", "new-one", "old-one"), ("two", "new-two", "old-two")]),
    ([("missing", "old"), ("empty", "old")], {"missing": None, "empty": ""}, []),
    ([], {}, []),
], ids=["moved-in-order", "missing-empty", "no-members"])
def test_lane_moved_tips(members, heads, expected):
    def head_of(wo):
        if not members:
            raise AssertionError(f"unexpected lookup: {wo}")
        return heads.get(wo)

    assert lane_moved_tips(members, head_of) == expected
