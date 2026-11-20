import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.deck.two_across_columns import two_across_columns  # noqa: E402


def test_empty_input_returns_two_empty_columns():
    assert two_across_columns([]) == ([], [])


def test_equal_height_columns_choose_left():
    assert two_across_columns([["a"], ["b"], ["c"]]) == (
        ["a", "c"], ["b"],
    )


def test_tall_box_then_short_boxes_follow_row_count_without_splitting():
    assert two_across_columns([
        ["a1", "a2", "a3", "a4"],
        ["b1"],
        ["c1", "c2"],
        ["d1", "d2"],
        ["e1"],
    ]) == (
        ["a1", "a2", "a3", "a4", "e1"],
        ["b1", "c1", "c2", "d1", "d2"],
    )


def test_empty_box_adds_no_rows_and_preserves_tie():
    assert two_across_columns([[], ["a"], ["b"]]) == (["a"], ["b"])
