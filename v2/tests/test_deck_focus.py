# codechi:test rit
"""Tests for render/_focus.py (and its gauges, _bar and _ctx_colour, SPEC-deck-motion §B): the focus box's
flags, held mail, expanded detail, heat colours, eighth-block bars, tool trace, turns sparkline and turns left. The
facts one gauge row shows are the rows of gauge_cases(), each a deck_support.case reported on its own.
"""
import copy
import pytest
import re

from dan.testing.deck import (
    A3, LEFT_120, LONG_TRACE, NOW, TURNS, a_session, broken_boxes, case, colour_at, colour_of, hhmm, row_text,
    set_session
)
from deck_support import RenderCase
from dan.deck.render._bar import _bar
from dan.deck.render._ctx_colour import _ctx_colour


CURSOR = {"Orc-Alpha": 0, "Coord-a": 1, "Coord-b": 2, "Kong": 3}


class RenderFocusTests(RenderCase):
    """The focus box: every flag whole, and the expanded detail in the right column."""

    def test_every_flag_and_held_mail_show_whole_in_the_focus_box(self):
        snap = copy.deepcopy(self.snap)
        s = a_session(snap, "Coord-a")
        s["flags"].update(waiting_on_finished_child=True, permission_prompt=True, permission_prompt_for_s=720,
                          api_error=True)
        s.update(prompt_since=NOW - 720, api_error="overloaded", idle_exit_in_s=18000)
        rows = self.rows(snap, cursor=CURSOR["Coord-a"])
        self.assertEqual(broken_boxes([row_text(r) for r in rows]), [])
        body = [text for _, text, _ in self.box(rows, "Opus 5.5 · Coord-a")[1:-1]]
        idle_rows = self.rows(snap, cursor=CURSOR["Coord-b"])
        idle_body = [text for _, text, _ in self.box(idle_rows, "Sonnet 4.6 · Coord-b")[1:-1]]
        self.assertNotIn("typing", " ".join(idle_body))
        for word in ("child done", "blocked 3m", "permission prompt 12m", "api error", "exit 5h", "held 2"):
            with self.subTest(word=word):
                found = [line for line in body if word in line]
                self.assertTrue(found, f"{word!r} not in the focus box: {body}")
                self.assertNotIn("…", found[0], word)

    def test_expanded_adds_the_recent_tools_and_messages(self):
        right = [t[LEFT_120 + 1:] for t in self.texts(cursor=0, expanded={"alpha/orc"})]
        tool = [t for t in right if "tool" in t and "render.py" in t]
        self.assertEqual(len(tool), 1, right)
        self.assertInOrder(tool[0], "tool", "Read", "render.py")
        msg = [t for t in right if "msg" in t and "look again" in t]
        self.assertEqual(len(msg), 1, right)
        self.assertInOrder(msg[0], "msg", "→", hhmm(NOW - 120), "Coord-a", "REQUEST", "look again")


SPARK = "▁▂▃▄▅▆▇█"
ORC = "Opus 5.5 · Orc-Alpha"
HEAT = ((29, "green"), (30, "amber"), (40, "orange"), (50, "salmon"))


def set_context(pct):
    return lambda snap: a_session(snap, "Orc-Alpha")["context"].update(used_pct=pct)


def set_trace(names):
    return lambda snap: a_session(snap, "Orc-Alpha")["recent"].update(trace=list(names))


def gauge_cases():
    turns_left = ((31, "green"), (30, "amber"), (16, "amber"), (15, "orange"), (6, "orange"), (5, "salmon"))
    return [
        *(case(f"row heat at {pct}%", A3, "Orc-Alpha", cursor=0, tweak=set_context(pct),
               colours=(("█", colour), (f"{pct}%", colour))) for pct, colour in HEAT),
        *(case(f"focus heat at {pct}%", ORC, "ctx ", cursor=0, tweak=set_context(pct),
               colours=(("█", colour), (f"{pct}%", f"{colour} bold"))) for pct, colour in HEAT),
        # 42% of 6 cells is 20 eighths; of 10 cells 34.
        case("row context bar", A3, "Orc-Alpha", cursor=0, has=("▕██▌   ▏ 42%",)),
        case("focus context bar", ORC, cursor=0, has=("ctx ▕████▎     ▏ 42%",)),
        case("lanes keep pips", None, None, cursor=0, has=("▰▰▰▰▰▱▱▱▱▱ 1/2 lanes", "▰▰▰▱▱▱ 1/2")),
        case("trace lower-cased oldest first", ORC, "tools ", cursor=0, tweak=set_trace(["Read", "Edit", "Bash"]),
             has=("tools read → edit → bash",)),
        case("recent tool names without a trace", ORC, "tools ", cursor=0, has=("tools read",)),
        case("the trace wins over the recent tools", ORC, "tools ", cursor=0, tweak=set_trace(["Grep"]),
             has=("tools grep",), absent=("read",)),
        case("no tools", "Sonnet 4.6 · Coord-b", "tools ", cursor=2, has=("tools –",), colours=(("–", "dim"),)),
        case("expanded detail lists every tool", ORC, cursor=0, expanded={"alpha/orc"},
             tweak=set_trace(["Grep", "Edit"]), has=("tool Read render.py",)),
        case("missing turns", ORC, "turns ", cursor=0, has=("turns ?",), colours=(("?", "amber", "turns "),)),
        case("no turns yet", ORC, "turns ", cursor=0, tweak=set_session("Orc-Alpha", turns=[]), has=("turns –",),
             colours=(("–", "dim", "turns "),)),
        *(case(f"{left} turns left", ORC, "turns ", cursor=0, tweak=set_session("Orc-Alpha", turns=TURNS,
                                                                                 turns_left=left),
               has=(f"~{left} turns left",), colours=((f"~{left}", colour),)) for left, colour in turns_left),
        case("no estimate", ORC, "turns ", cursor=0, tweak=set_session("Orc-Alpha", turns=TURNS, turns_left=None),
             absent=("turns left",)),
    ]


@pytest.mark.parametrize("row", gauge_cases(), ids=lambda row: row["name"])
def test_each_gauge_row_shows_its_facts_and_colours(row):
    screen = RenderCase()
    screen.setUp()
    screen.check_case(row)


class GaugeTests(RenderCase):
    """B1-B5 on screen: heat colours, bars, the tool trace and the turns row (gauge_cases), and what the table cannot
    hold."""

    def test_ctx_colour_between_and_without_the_thresholds(self):
        # The thresholds themselves are rows of gauge_cases (HEAT); these two values are not on screen.
        for pct, colour in ((39.9, "amber"), (None, "amber")):
            with self.subTest(pct=pct):
                self.assertEqual(_ctx_colour(pct), colour)

    def test_bar_text(self):
        """_bar(value, maximum, cells, colour): `▕` + cells eighth-block cells + `▏`; an unreadable bar is an amber
        `?`."""
        for value, maximum, text in ((0, 80, "▕" + " " * 10 + "▏"), (1, 80, "▕▏" + " " * 9 + "▏"),
                                     (79, 80, "▕" + "█" * 9 + "▉▏"), (80, 80, "▕" + "█" * 10 + "▏"),
                                     (500, 80, "▕" + "█" * 10 + "▏"), (0.01, 80, "▕▏" + " " * 9 + "▏"),
                                     (None, 80, "?"), (5, None, "?"), (5, 0, "?"), (float("nan"), 80, "?")):
            with self.subTest(value=value, maximum=maximum):
                row = _bar(value, maximum, 10, "green")
                self.assertEqual(row_text(row), text)
                if text == "?":
                    self.assertWord(colour_at(row, 0), "amber", "unreadable")

    def test_filled_cells_are_in_the_colour_and_spaces_and_edges_are_faint(self):
        for value in (1, 41, 79):
            row = _bar(value, 80, 10, "green")
            text = row_text(row)
            with self.subTest(value=value):
                for col, char in enumerate(text):
                    edge = col in (0, len(text) - 1)
                    expected = "faint" if edge or char == " " else "green"
                    self.assertWord(colour_at(row, col), expected, f"cell {col} {char!r} of {text!r}")

    def test_the_oldest_tools_give_way_at_a_narrow_width_behind_a_leading_ellipsis(self):
        snap = copy.deepcopy(self.snap)
        a_session(snap, "Orc-Alpha")["recent"]["trace"] = list(LONG_TRACE)
        names = [n.lower() for n in LONG_TRACE]
        for width in (60, 120):
            with self.subTest(width=width):
                text = self.line(self.box(self.rows(snap, width, cursor=0), ORC), "tools ")[1]
                body, room = text[2:-2].rstrip(), len(text) - 4
                self.assertTrue(body.startswith("tools … → "), body)
                self.assertLessEqual(len(body), room, body)
                shown = body[len("tools … → "):].split(" → ")
                self.assertEqual(shown, names[-len(shown):], body)
                longer = "tools … → " + " → ".join(names[-len(shown) - 1:])
                self.assertGreater(len(longer), room, f"{body!r} gave way more than the width needs")

    def test_the_turns_sparkline_scales_turns_to_the_largest_and_marks_a_compaction(self):
        snap = copy.deepcopy(self.snap)
        a_session(snap, "Orc-Alpha")["turns"] = TURNS
        row, text, x0 = self.line(self.box(self.rows(snap, cursor=0), ORC), "turns ")
        spark = re.search(r"turns (\S+)", text)[1]
        self.assertEqual(len(spark), len(TURNS), text)
        self.assertEqual(spark[4], "↓", text)
        self.assertWord(colour_of(row, "↓", x0), "sky", "compaction")
        bars = spark[:4] + spark[5:]
        self.assertTrue(set(bars) <= set(SPARK), text)
        self.assertEqual(spark[3], "█", "the largest turn is a full block")
        levels = [SPARK.index(c) for c in spark[:4]]
        self.assertEqual(levels, sorted(levels), text)
        self.assertLess(levels[0], levels[3], text)
        self.assertEqual(spark[0], spark[5], "equal turns draw equal glyphs")
