"""Tests for render/_left.py: the team boxes' masonry at 180 columns and the halted, milestones and savings boxes
under them.
"""
import unittest
from pathlib import Path

import pytest

from deck_support import (RenderCase, box_span, broken_boxes, find_box, plain_snapshot, plain_team, render_snapshot,
                          row_text)
from codeteam2.deck import render


class RenderMasonryTests(RenderCase):
    """deck-fixes item 1: at 180 columns each team box goes at the foot of the shorter column, the left on a tie."""

    def test_at_180_each_box_goes_under_the_shorter_column_and_under_180_one_column_is_unchanged(self):
        # Box heights 10, 4, 4, 4 (4 is the shortest a team box can be): the left column takes the 10, and the
        # right column, shorter until it reaches 12, takes the other three, as the contract's 10, 3, 3, 3 does.
        snap = plain_snapshot([plain_team("tall", 6), plain_team("m2", 0), plain_team("m3", 0), plain_team("m4", 0)])
        titles = ("tall · 6 sessions", "m2 · 0 sessions", "m3 · 0 sessions", "m4 · 0 sessions")
        texts = self.texts(snap, 180)
        self.assertEqual(broken_boxes(texts), [])
        spans = [box_span(texts, title) for title in titles]
        self.assertEqual([y1 - y0 + 1 for y0, y1, _, _ in spans], [10, 4, 4, 4], "\n".join(texts))
        box_width = (180 - 54 - 1) // 2
        self.assertEqual([x0 for _, _, x0, _ in spans], [0] + [box_width + 1] * 3, "\n".join(texts))
        self.assertEqual(spans[1][0], spans[0][0], "\n".join(texts))
        for above, below in zip(spans[1:], spans[2:]):
            self.assertEqual(below[0], above[1] + 1, "no blank row between stacked boxes:\n" + "\n".join(texts))
        for i, a in enumerate(spans):
            for b in spans[i + 1:]:
                apart = a[1] < b[0] or b[1] < a[0] or a[3] < b[2] or b[3] < a[2]
                self.assertTrue(apart, f"{a} overlaps {b}:\n" + "\n".join(texts))
        texts = self.texts(snap, 150)
        spans = [box_span(texts, title) for title in titles]
        self.assertEqual([(x0, x1) for _, _, x0, x1 in spans], [(0, 150 - 54 - 1)] * 4, "\n".join(texts))
        for above, below in zip(spans, spans[1:]):
            self.assertEqual(below[0], above[1] + 1, "\n".join(texts))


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


if __name__ == "__main__":
    unittest.main()
