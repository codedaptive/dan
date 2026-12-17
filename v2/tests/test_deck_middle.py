# codechi:test rit
"""Tests for render/_middle.py: the layout between the pinned rows at every width and height.
"""

import math
from functools import partial

import pytest

from dan.deck.render._build_box import _build_box
from dan.deck.render._focus import _focus
from dan.deck.render._left import _left
from dan.deck.render._middle import _middle
from dan.deck.render.render import render
from dan.deck.render.visible import visible
from dan.testing.deck import (
    KEY_LINE, LEFT_120, colour_at, coral_box, find_box, row_text, stress_snapshot, tall_snapshot
)
from deck_support import RenderCase


class RenderLayoutTests(RenderCase):
    """Columns by width, the cursor's team first, and pinning with a height."""

    def test_two_columns_at_120(self):
        texts = self.texts()
        self.assertTrue([t for t in texts if "alpha · 3 sessions" in t and "Opus 5.5 · Orc-Alpha" in t], texts)
        self.assertEqual(find_box(texts, "alpha · 3 sessions")[1:], (0, LEFT_120 - 1))
        self.assertEqual(find_box(texts, "Opus 5.5 · Orc-Alpha")[1:], (LEFT_120 + 1, 119))

    def test_team_boxes_go_two_across_at_180(self):
        texts = self.texts(width=180)
        left = 180 - 54
        self.assertTrue([t for t in texts if "alpha · 3 sessions" in t and "beta · 1 session" in t], texts)
        _, x0, x1 = find_box(texts, "alpha · 3 sessions")
        self.assertEqual(x1 - x0 + 1, (left - 1) // 2)
        _, x0, x1 = find_box(texts, "halted")
        self.assertEqual((x0, x1), (0, left - 1))
        _, x0, x1 = find_box(texts, "Opus 5.5 · Orc-Alpha")
        self.assertEqual((x0, x1), (left + 1, 179))

    def test_one_column_under_120(self):
        texts = self.texts(width=80)
        self.assertFalse([t for t in texts if "alpha · 3 sessions" in t and "Opus 5.5" in t])
        focus = find_box(texts, "Opus 5.5 · Orc-Alpha")
        self.assertEqual(focus[1:], (0, 79))
        for title in ("alpha · 3 sessions", "beta · 1 session", "halted"):
            y, x0, x1 = find_box(texts, title)
            self.assertLess(y, focus[0], title)
            self.assertEqual((x0, x1), (0, 79), title)

    def test_the_cursors_team_box_comes_first_with_a_blue_border(self):
        for cursor, first, second in ((0, "alpha · 3 sessions", "beta · 1 session"),
                                      (3, "beta · 1 session", "alpha · 3 sessions")):
            with self.subTest(cursor=cursor):
                rows = self.rows(cursor=cursor)
                texts = [row_text(r) for r in rows]
                y1, x1, _ = find_box(texts, first)
                y2, x2, _ = find_box(texts, second)
                self.assertLess(y1, y2)
                self.assertWord(colour_at(rows[y1], x1), "blue", "cursor's team")
                self.assertWord(colour_at(rows[y2], x2), "edge", "other team")

    def test_pinning_at_height_40_keeps_the_top_the_alerts_the_keys_and_the_cursor_row(self):
        for width in (120, 80):
            with self.subTest(width=width):
                texts = pinned(width, 40)
                self.assertLessEqual(len(texts), 40)
                self.assertIn("CODETEAM DECK", texts[0])
                self.assertEqual(texts[-1].strip(), KEY_LINE)
                fleet = "\n".join(texts[:12])
                for name in ("alpha", "beta", "gamma", "delta"):
                    self.assertIn(name, fleet)
                find_box(texts, "ALERTS")
                marked = [t for t in texts if "▸" in t]
                self.assertEqual(len(marked), 1, texts)
                self.assertIn("Coord-d29", marked[0])
        find_box(pinned(120, 40), "Opus 5.5 · Coord-d29")

    def deep(self, width, name, height=None):
        """tall_snapshot with the cursor on session `name` of delta (30 sessions)."""
        snap = tall_snapshot()
        cursor = [s["name"] for _, _, s in self.r.visible(snap)].index(name)
        return self.rows(snap, width, cursor=cursor, height=height)

    def assertFocusWhole(self, rows, name):
        """The focus box of `name` is on screen from its title to its bottom border, every field line in it."""
        box = self.box(rows, f"Opus 5.5 · {name}")
        texts = [text for _, text, _ in box]
        self.assertTrue(len(texts) > 1 and texts[-1].startswith("╰"), f"the focus box is cut: {texts}")
        for field in ("effort", "ctx", "session", "cache", "mail", "flags"):
            self.assertTrue([t for t in texts[1:-1] if field in t], f"{field!r} not in the focus box: {texts}")

    def test_under_120_with_a_height_the_focus_box_shows_with_the_cursor_row(self):
        for height in (30, 40):
            for name in ("Coord-d15", "Coord-d29"):
                with self.subTest(height=height, name=name):
                    rows = self.deep(80, name, height)
                    texts = [row_text(r) for r in rows]
                    self.assertLessEqual(len(texts), height)
                    marked = [t for t in texts if "▸" in t]
                    self.assertEqual(len(marked), 1, "\n".join(texts))
                    self.assertIn(name, marked[0])
                    self.assertFocusWhole(rows, name)

    def test_at_120_with_a_height_the_focus_box_shows_with_the_cursor_row(self):
        for name in ("Coord-d15", "Coord-d29"):
            with self.subTest(name=name):
                rows = self.deep(120, name, 40)
                self.assertLessEqual(len(rows), 40)
                self.assertIn(name, "".join(row_text(r) for r in rows if "▸" in row_text(r)))
                self.assertFocusWhole(rows, name)

    def test_without_a_height_one_column_keeps_the_focus_box_below_the_left_stack(self):
        texts = [row_text(r) for r in self.deep(80, "Coord-d15")]
        focus = find_box(texts, "Opus 5.5 · Coord-d15")[0]
        for title in ("delta · 30 sessions", "alpha · 3 sessions", "beta · 1 session", "halted"):
            self.assertLess(find_box(texts, title)[0], focus, title)


def pinned(width, height):
    snap = tall_snapshot()
    rows = render(snap, width, cursor=len(visible(snap)) - 1, height=height)
    return list(map(row_text, rows))


@pytest.mark.parametrize("width", [80, 120])
@pytest.mark.parametrize("height", [0, 1, 2, 5, 10])
def test_short_heights_never_give_more_rows_and_keep_the_header_and_key_line(width, height):
    texts = pinned(width, height)
    assert len(texts) <= height
    if height >= 2:
        assert "CODETEAM DECK" in texts[0]
        assert texts[-1].strip() == KEY_LINE


@pytest.fixture(scope="module", params=[(80, 80), (66, 53)], ids=["stack", "columns"])
def panels(request):
    """Render the invariant columns once. Only the space given to the middle changes with height."""
    snap = stress_snapshot()
    sessions = visible(snap)
    left_width, right_width = request.param
    jobs = _build_box(snap["builds"], right_width, False)
    cases = {}
    for pos, index in (("first", 0), ("middle", len(sessions) // 2), ("last", -1)):
        _, team, session = sessions[index]
        left = _left(snap["teams"], team, session, snap["at"], left_width, False, False, None)
        cursor = next(i for i, row in enumerate(left) if "▸" in row_text(row))
        focus = partial(_focus, session, team, snap["at"], right_width, motion=False)
        cases[pos] = (session["name"], left, cursor, focus)
    return request.param, jobs, cases


@pytest.mark.parametrize("position", ["first", "middle", "last"])
@pytest.mark.parametrize("expanded", [False, True])
@pytest.mark.parametrize("rooms", [range(16), range(16, 32), range(32, 61)], ids=["short", "medium", "tall"])
def test_middle_layout(panels, position, expanded, rooms):
    widths, jobs, cases = panels
    name, left, cursor, focus = cases[position]
    whole = focus(expanded, math.inf)

    def focus_rows(room):
        return whole if room >= len(whole) else focus(expanded, room)

    for room in rooms:
        rows = _middle(left, focus_rows, [(jobs, True, None)], cursor, room, widths)
        assert len(rows) <= room, room
        if room:
            marked = [text for text in map(row_text, rows) if "▸" in text]
            assert len(marked) == 1 and name[:11] in marked[0], room
        box = coral_box(rows)
        assert box is None or box[1], f"the focus box is cut open at {room} rows"
