"""Tests for render/palette.py and render/_placements.py: the colour palettes and where draw puts each segment.
"""
import unittest

from deck_support import RenderCase, tall_snapshot
from codeteam2.deck.render._placements import _placements
from codeteam2.deck.render.palette import palette


class RenderDrawTests(RenderCase):
    """palette() and _placements(): what draw puts on the screen, without curses."""

    def test_palette_256_gives_the_xterm_numbers(self):
        words = {"coral": 173, "purple": 183, "teal": 80, "blue": 111, "green": 114, "sky": 117, "amber": 221,
                 "salmon": 210, "dim": 243, "edge": 241, "faint": 238, "orange": 215, "pulse2": 72, "pulse3": 65}
        got = palette(256)
        self.assertEqual({word: got.get(word) for word in words}, words)

    def test_palette_under_256_gives_the_16_colour_fallback(self):
        import curses
        fallback = {"coral": curses.COLOR_RED, "purple": curses.COLOR_MAGENTA, "teal": curses.COLOR_CYAN,
                    "blue": curses.COLOR_BLUE, "green": curses.COLOR_GREEN, "sky": curses.COLOR_CYAN,
                    "amber": curses.COLOR_YELLOW, "salmon": curses.COLOR_RED}
        for colours, extra in ((8, {}), (16, {"orange": curses.COLOR_YELLOW, "pulse2": curses.COLOR_GREEN})):
            with self.subTest(colours=colours):
                want = fallback | extra
                got = palette(colours)
                self.assertEqual({word: got.get(word) for word in want}, want)
                for grey in ("dim", "edge", "faint"):
                    self.assertNotIn(got.get(grey), (243, 241, 238), grey)
                if colours == 16:
                    self.assertEqual(got["pulse3"], got["dim"])

    def covered(self, placements, y):
        return {x + n for py, x, text, _ in placements if py == y for n in range(len(text))}

    def test_placements_keep_the_last_column_on_every_row_but_the_last_screen_row(self):
        rows = [[("a" * 6, "green"), ("b" * 4, None)] for _ in range(5)]
        got = _placements(rows, 3, 10)
        self.assertEqual({y for y, _, _, _ in got}, {0, 1, 2})
        self.assertEqual(self.covered(got, 0), set(range(10)))
        self.assertEqual(self.covered(got, 1), set(range(10)))
        self.assertEqual(self.covered(got, 2), set(range(9)))
        self.assertIn((0, 0, "a" * 6, "green"), got)

    def test_placements_clip_text_to_the_width(self):
        got = _placements([[("x" * 15, None)], [("y", None)]], 2, 10)
        self.assertEqual(self.covered(got, 0), set(range(10)))
        self.assertFalse([p for p in got if p[1] + len(p[2]) > 10], got)

    def test_placements_never_place_more_rows_than_the_height(self):
        rows = self.rows(tall_snapshot())
        got = _placements(rows, 40, 120)
        self.assertEqual(max(y for y, _, _, _ in got), 39)


if __name__ == "__main__":
    unittest.main()
