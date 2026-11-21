"""Tests for render/_middle.py: the layout between the pinned rows at every width and height.
"""
import unittest

from deck_support import (KEY_LINE, LEFT_120, RenderCase, colour_at, coral_box, find_box, middle_rows, row_text,
                          stress_snapshot, tall_snapshot)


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

    def pinned(self, width, height):
        snap = tall_snapshot()
        cursor = len(self.r.visible(snap)) - 1
        return self.texts(snap, width, cursor=cursor, height=height)

    def test_pinning_at_height_40_keeps_the_top_the_alerts_the_keys_and_the_cursor_row(self):
        for width in (120, 80):
            with self.subTest(width=width):
                texts = self.pinned(width, 40)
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
        find_box(self.pinned(120, 40), "Opus 5.5 · Coord-d29")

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

    def test_short_heights_never_give_more_rows_and_keep_the_header_and_key_line(self):
        for width in (120, 80):
            for height in (10, 5, 2):
                with self.subTest(width=width, height=height):
                    texts = self.pinned(width, height)
                    self.assertLessEqual(len(texts), height)
                    self.assertIn("CODETEAM DECK", texts[0])
                    self.assertEqual(texts[-1].strip(), KEY_LINE)
            for height in (1, 0):
                self.assertLessEqual(len(self.pinned(width, height)), height)


S3_HEIGHTS = range(6, 61)
S3_WIDTHS = (80, 120)
_S3_SCREENS = {}


def s3_screens(render):
    """{(width, cursor, expanded): (the cursor's name, {height: rows})} for every sample the middle-region tests
    take, rendered once per run (660 screens) from stress_snapshot: the cursor on the first, a middle and the last
    visible session, detail off and on."""
    if not _S3_SCREENS:
        snap = stress_snapshot()
        vis = render.visible(snap)
        for cursor in (0, len(vis) // 2, len(vis) - 1):
            sid, _, session = vis[cursor]
            for expanded in (None, {sid}):
                for width in S3_WIDTHS:
                    _S3_SCREENS[width, cursor, bool(expanded)] = (session["name"], {
                        height: render.render(snap, width, cursor=cursor, expanded=expanded, height=height)
                        for height in S3_HEIGHTS})
    return _S3_SCREENS


# slow: the first of these tests to run renders the 660 S3 samples (~7 ms each, about 4.6 s); the rest reuse them.
class RenderMiddleTests(RenderCase):
    """The middle region with a height (plan, Rework 2, S3): every height 6..60 at 80 and 120, the cursor first, in
    the middle and last, detail off and on. Each sample lists the heights that break the rule."""

    def screens(self):
        return s3_screens(self.r).items()

    def test_never_more_rows_than_the_height(self):
        for (width, cursor, expanded), (_, screens) in self.screens():
            with self.subTest(width=width, cursor=cursor, expanded=expanded):
                self.assertEqual([h for h, rows in screens.items() if len(rows) > h], [])

    def test_the_cursor_row_shows_once_whenever_the_middle_has_a_row(self):
        for (width, cursor, expanded), (name, screens) in self.screens():
            bad = []
            for height, rows in screens.items():
                texts = [row_text(row) for row in rows]
                marked = [t for t in texts if "▸" in t]
                if middle_rows(texts) and not (len(marked) == 1 and name[:11] in marked[0]):
                    bad.append(height)
            with self.subTest(width=width, cursor=cursor, expanded=expanded):
                self.assertEqual(bad, [], f"heights without the one `▸` row of {name}")

    def test_the_focus_box_is_whole_or_absent(self):
        for (width, cursor, expanded), (_, screens) in self.screens():
            with self.subTest(width=width, cursor=cursor, expanded=expanded):
                self.assertEqual([h for h, rows in screens.items() if (coral_box(rows) or (0, True))[1] is False], [],
                                 "heights where the focus box is cut open")


if __name__ == "__main__":
    unittest.main()
