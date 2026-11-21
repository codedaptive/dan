from pathlib import Path

import pytest

from deck_support import find_box, render_snapshot, row_text
from codeteam2.deck import render


SAVINGS_GOLDEN = Path(__file__).resolve().parent / "deck_golden_savings_120.txt"


def savings_snapshot():
    snap = render_snapshot()
    snap["savings"] = [
        {"day": "2026-11-20", "teams": [
            {"team": "alpha", "total": 1500, "tools": {"ts": 1200, "mr": 300}},
            {"team": "other", "total": -5300, "tools": {"tm": -5300}},
        ]},
        {"day": "2026-11-19", "teams": []},
        {"day": "2026-11-18", "teams": []},
        {"day": "2026-11-17", "teams": []},
        {"day": "2026-11-16", "teams": []},
        {"day": "2026-11-15", "teams": []},
        {"day": "2026-11-14", "teams": []},
    ]
    return snap


def spans(texts, title):
    """(top row, bottom row, left column, right column) of the box titled `title`."""
    top, left, right = find_box(texts, title)
    bottom = next(y for y in range(top + 1, len(texts)) if texts[y][left] == "╰" and texts[y][right] == "╯")
    return top, bottom, left, right


@pytest.mark.parametrize("milestones", [False, True], ids=["savings under halted", "halted, milestones, savings"])
def test_halted_milestones_and_savings_boxes_stack_in_order_on_one_column(milestones):
    snap = savings_snapshot()
    titles = ["halted", "tokens saved (upper bound)"]
    if milestones:
        snap["teams"][0]["milestones"] = [
            {"id": "1", "subject": "Ship the deck panel", "status": "completed"},
            {"id": "2", "subject": "Review the panel", "status": "in_progress"},
        ]
        titles.insert(1, "milestones")
    texts = [row_text(row) for row in render.render(snap, 120)]
    boxes = [spans(texts, title) for title in titles]
    for above, below in zip(boxes, boxes[1:]):
        assert below[2:] == above[2:]
        assert below[0] == above[1] + 1


def test_the_render_at_120_with_savings_matches_the_golden_file():
    assert SAVINGS_GOLDEN.exists(), f"{SAVINGS_GOLDEN} is missing: the coder writes it from the finished render"
    got = "\n".join(row_text(row) for row in render.render(savings_snapshot(), 120)) + "\n"
    assert got == SAVINGS_GOLDEN.read_text(encoding="utf-8")
