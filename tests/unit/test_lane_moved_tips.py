"""Queue-time tips are compared to each member's current branch head."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from lane_moved_tips import lane_moved_tips


def test_moved_members_are_returned_in_order_with_head_then_queued_tip():
    heads = {"one": "new-one", "same": "same-tip", "two": "new-two"}
    assert lane_moved_tips(
        [("one", "old-one"), ("same", "same-tip"), ("two", "old-two")], heads.get
    ) == [("one", "new-one", "old-one"), ("two", "new-two", "old-two")]


def test_missing_and_empty_heads_are_not_moved():
    heads = {"missing": None, "empty": ""}
    assert lane_moved_tips([("missing", "old"), ("empty", "old")], heads.get) == []


def test_empty_members_need_no_head_lookup():
    def head_of(wo):
        raise AssertionError(f"unexpected lookup: {wo}")

    assert lane_moved_tips([], head_of) == []
