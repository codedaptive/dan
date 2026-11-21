"""Tests for SPEC-deck-motion §B and the motion tags in render.py: heat colours, eighth-block bars, the focus box's
tool trace, turns sparkline and turns left, and the `~` tags render(motion=True) puts on animated segments (plan
deck-motion, "The contract between units (tags)" and Unit 2). The facts one screen row shows are the rows of
gauge_cases(), each a deck_support.case reported on its own.

Fixtures come from deck_support; nothing here reads a file, a team or a terminal.
"""
import copy
import re
import unittest
from unittest.mock import patch

from deck_support import (NOW, RenderCase, a_session, a_team, case, colour_at, colour_of, fleet_snapshot, find_box,
                          render_snapshot, row_text, set_session, stress_snapshot)

SPARK = "▁▂▃▄▅▆▇█"
WIDTHS = (60, 80, 120, 200)
# Twelve tool names, far wider together than any focus box body.
LONG_TRACE = ["Read", "Grep", "Edit", "Bash", "Read", "MultiEdit", "Bash", "Write", "Read", "Edit", "Bash",
              "TodoWrite"]
TURNS = [100, 200, 400, 800, {"compacted": True}, 100, 300]
ORC = "Opus 5.5 · Orc-Alpha"
A3 = "alpha · 3 sessions"
HEAT = ((29, "green"), (30, "amber"), (40, "orange"), (50, "salmon"))


def words(colour):
    return (colour or "").split()


def placed(rows):
    """(y, x, text, colour) for every segment, x counted in cells from the row's start."""
    out = []
    for y, row in enumerate(rows):
        x = 0
        for text, colour in row:
            out.append((y, x, text, colour))
            x += len(text)
    return out


def carrying(rows, word):
    return [p for p in placed(rows) if word in words(p[3])]


def strip_tags(rows):
    """rows with every `~` colour word removed; a colour left empty becomes None."""
    def clean(colour):
        if not any(w.startswith("~") for w in words(colour)):
            return colour
        return " ".join(w for w in words(colour) if not w.startswith("~")) or None
    return [[(text, clean(colour)) for text, colour in row] for row in rows]


def gauge(rows, key):
    """The joined text of the segments carrying `~ease:<key>`, checked to be one run on one row."""
    found = sorted(carrying(rows, f"~ease:{key}"), key=lambda p: (p[0], p[1]))
    assert found, f"no segment carries ~ease:{key}"
    assert len({p[0] for p in found}) == 1, f"~ease:{key} spans rows: {found}"
    for a, b in zip(found, found[1:]):
        assert a[1] + len(a[2]) == b[1], f"~ease:{key} is not one run: {found}"
    return "".join(p[2] for p in found)


def enrich(snap):
    """Every session gets a long tool trace, turns with a compaction, and a turns-left estimate."""
    for t in snap["teams"]:
        for s in t.get("sessions") or []:
            s["recent"] = {**(s.get("recent") or {}), "trace": list(LONG_TRACE)}
            s["turns"] = TURNS * 2
            s["turns_left"] = 123
    return snap


def working(snap, name="Orc-Alpha"):
    s = a_session(snap, name)
    s["herdr"]["status"] = "working"
    s["flags"]["between_turns"] = False
    return snap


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
        # 42% of 6 cells is 20 eighths; of 10 cells 34; budget 3/6 of 6 is 24; swap 0.5 of 5 is 20;
        # DISK alpha 80/95 of 12 cells is 81.
        case("row context bar", A3, "Orc-Alpha", cursor=0, has=("▕██▌   ▏ 42%",)),
        case("focus context bar", ORC, cursor=0, has=("ctx ▕████▎     ▏ 42%",)),
        case("budget and swap bars", "BUILDS · queue", cursor=0, has=("budget ▕███   ▏ 3/6", "swap ▕██▌  ▏ 50%")),
        case("disk bar", "DISK", "alpha", cursor=0, has=("▕" + "█" * 10 + "▏ ▏",)),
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


class GaugeTests(RenderCase):
    """B1-B5 on screen: heat colours, bars, the tool trace and the turns row (gauge_cases), and what the table cannot
    hold."""

    def test_each_gauge_row_shows_its_facts_and_colours(self):
        self.check_cases(gauge_cases())

    def test_ctx_colour_between_and_without_the_thresholds(self):
        # The thresholds themselves are rows of gauge_cases (HEAT); these two values are not on screen.
        for pct, colour in ((39.9, "amber"), (None, "amber")):
            with self.subTest(pct=pct):
                self.assertEqual(self.r._ctx_colour(pct), colour)

    def test_bar_text(self):
        """_bar(value, maximum, cells, colour): `▕` + cells eighth-block cells + `▏`; an unreadable bar is an amber
        `?`."""
        for value, maximum, text in ((0, 80, "▕" + " " * 10 + "▏"), (1, 80, "▕▏" + " " * 9 + "▏"),
                                     (79, 80, "▕" + "█" * 9 + "▉▏"), (80, 80, "▕" + "█" * 10 + "▏"),
                                     (500, 80, "▕" + "█" * 10 + "▏"), (0.01, 80, "▕▏" + " " * 9 + "▏"),
                                     (None, 80, "?"), (5, None, "?"), (5, 0, "?"), (float("nan"), 80, "?")):
            with self.subTest(value=value, maximum=maximum):
                row = self.r._bar(value, maximum, 10, "green")
                self.assertEqual(row_text(row), text)
                if text == "?":
                    self.assertWord(colour_at(row, 0), "amber", "unreadable")

    def test_filled_cells_are_in_the_colour_and_spaces_and_edges_are_faint(self):
        for value in (1, 41, 79):
            row = self.r._bar(value, 80, 10, "green")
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


class FakeScreen:
    def __init__(self, height, width):
        self.size, self.calls = (height, width), []

    def getmaxyx(self):
        return self.size

    def erase(self):
        pass

    def refresh(self):
        pass

    def addstr(self, y, x, text, attr):
        self.calls.append((y, x, text, attr))


# (case, recipient, target or None for no target key, the session row lit or None, a log line lit or None, the
# session rows left dark) for a new message 10 from Orc-Alpha.
FLASH_ROUTES = (("a recipient named by its key", "b", None, "Coord-b", None, ()),
                ("a broadcast", "all", "b", "Coord-b", None, ("Orc-Alpha", "Coord-a")),
                ("a comma list", "Coord-a,Coord-b", "a", "Coord-a", None, ("Orc-Alpha", "Coord-b")),
                ("no target, by name", "Coord-a", None, "Coord-a", None, ("Orc-Alpha", "Coord-b")),
                ("no target, by key", "a", None, "Coord-a", None, ("Orc-Alpha", "Coord-b")),
                ("an unknown target", "Coord-a", "missing", None, "and a", ("Orc-Alpha", "Coord-a", "Coord-b")))


def motion_screens():
    """(label, snapshot, width, render kwargs) for the motion on/off comparison."""
    for label, snap in (("render", working(enrich(render_snapshot()))), ("stress", enrich(stress_snapshot()))):
        for width in WIDTHS:
            for height in (None, 40):
                yield label, snap, width, {"cursor": 1, "height": height, "flash": {("alpha", 9)}}
    for label, snap, flash in (("plain render", render_snapshot(), {("alpha", 9)}),
                               ("fleet", fleet_snapshot(), {("team-0", 9)})):
        for width in (80, 120, 200):
            for height in (None, 60):
                yield label, snap, width, {"height": height, "flash": flash}


class MotionTagTests(RenderCase):
    """render(motion=True) tags animated segments with `~` words; motion=False carries none."""

    def moving(self, snap=None, **kwargs):
        return self.rows(snap, motion=True, **kwargs)

    def test_pulse_sits_on_a_working_sessions_glyph_in_its_row_and_the_focus_caption(self):
        rows = self.moving(working(copy.deepcopy(self.snap)), cursor=0)
        texts = [row_text(r) for r in rows]
        y_row = next(y for y, t in enumerate(texts) if "▸● Orc-Alpha" in t)
        y_cap, x0, _ = find_box(texts, "Opus 5.5 · Orc-Alpha")
        expected = {(y_row, texts[y_row].index("● Orc-Alpha")), (y_cap, texts[y_cap].index("● working", x0))}
        pulses = carrying(rows, "~pulse")
        self.assertEqual({(y, x) for y, x, _, _ in pulses}, expected, pulses)
        for _, _, text, colour in pulses:
            self.assertTrue(text.startswith("●"), text)
            self.assertEqual(words(colour)[0], "green", colour)

    def test_no_pulse_when_idle_done_between_turns_or_blocked(self):
        for status, between in (("idle", False), ("done", False), ("working", True), ("blocked", False)):
            snap = copy.deepcopy(self.snap)
            s = a_session(snap, "Orc-Alpha")
            s["herdr"]["status"] = status
            s["flags"]["between_turns"] = between
            with self.subTest(status=status, between=between):
                self.assertEqual(carrying(self.moving(snap, cursor=0), "~pulse"), [])

    def test_sweep_sits_on_the_running_strip_segment_only(self):
        rows = self.moving()
        sweeps = carrying(rows, "~sweep")
        self.assertEqual(len(sweeps), 1, sweeps)
        y, x, text, colour = sweeps[0]
        self.assertEqual(text, "███", "three running jobs")
        self.assertEqual(words(colour)[0], "green", colour)
        y_box, x0, _ = find_box([row_text(r) for r in rows], "BUILDS · queue")
        self.assertEqual((y, x), (y_box + 1, x0 + 2), "the strip is the box's first body row")

    def test_flow_sits_on_an_unfinished_agents_lane_only(self):
        rows = self.moving(cursor=1)
        texts = [row_text(r) for r in rows]
        flows = carrying(rows, "~flow")
        self.assertEqual(len(flows), 1, flows)
        y, x, text, _ = flows[0]
        self.assertEqual(set(text), {"━"}, text)
        self.assertIn("2: port", texts[y], "the running agent's row, not the finished one's")

    def test_a_stalled_agent_does_not_flow(self):
        snap = copy.deepcopy(self.snap)
        a_session(snap, "Coord-a")["agents"][0]["flags"]["stalled"] = True
        self.assertEqual(carrying(self.moving(snap, cursor=1), "~flow"), [])

    def inner(self, rows, title, needle):
        """(y, x0 + 2, x1 - 1): the body columns of the box line holding needle."""
        box = self.box(rows, title)
        y = next(y for y, r in enumerate(rows) if r is self.line(box, needle)[0])
        _, x0, x1 = find_box([row_text(r) for r in rows], title)
        return y, x0 + 2, x1 - 1

    def flashed(self, rows, tag, where):
        """Every non-blank segment inside where carries tag; the borders do not."""
        y, start, end = where
        inside = [p for p in placed(rows) if p[0] == y and start <= p[1] < end and p[2].strip()]
        self.assertTrue(inside)
        for p in inside:
            self.assertIn(tag, words(p[3]), p)
        border = [p for p in placed(rows) if p[0] == y and p[1] in (start - 2, end)]
        for p in border:
            self.assertNotIn(tag, words(p[3]), p)

    def test_flash_lights_the_log_line_and_the_recipients_row_and_nothing_else(self):
        rows = self.moving(cursor=0, flash={("alpha", 9)})
        log = self.inner(rows, "log · alpha", "REQUEST")
        row = self.inner(rows, "alpha · 3 sessions", "Coord-a")
        self.flashed(rows, "~flash:alpha:9", log)
        self.flashed(rows, "~flash:alpha:9", row)
        for y, x, text, colour in placed(rows):
            if any(w.startswith("~flash") for w in words(colour)):
                self.assertTrue(any(y == wy and s <= x < e for wy, s, e in (log, row)), (y, x, text, colour))

    def test_no_flash_without_a_flash_set(self):
        for flash in (None, set()):
            with self.subTest(flash=flash):
                rows = self.moving(cursor=0, flash=flash)
                self.assertEqual([p for p in placed(rows) if any(w.startswith("~flash") for w in words(p[3]))],
                                 [])

    def newer(self, recipient):
        snap = copy.deepcopy(self.snap)
        a_team(snap, "alpha")["messages"]["last"].insert(
            0, {"id": 10, "ts": NOW - 30, "sender": "Orc-Alpha", "kind": "NOTE", "recipient": recipient,
                "text": "and another"})
        return snap

    def test_a_new_message_flashes_only_its_resolved_target_row(self):
        for name, recipient, target, lit, log, dark in FLASH_ROUTES:
            with self.subTest(name):
                snap = self.newer(recipient)
                if target:
                    a_team(snap, "alpha")["messages"]["last"][0]["target"] = target
                rows = self.moving(snap, cursor=0, flash={("alpha", 10)})
                if lit:
                    self.flashed(rows, "~flash:alpha:10", self.inner(rows, A3, lit))
                if log:
                    self.flashed(rows, "~flash:alpha:10", self.inner(rows, "log · alpha", log))
                for session in dark:
                    y, start, end = self.inner(rows, A3, session)
                    self.assertFalse([p for p in carrying(rows, "~flash:alpha:10")
                                      if p[0] == y and start <= p[1] < end], session)

    def test_a_row_named_by_several_flashed_messages_carries_the_newest(self):
        rows = self.moving(self.newer("Coord-a"), cursor=0, flash={("alpha", 9), ("alpha", 10)})
        where = self.inner(rows, "alpha · 3 sessions", "Coord-a")
        self.flashed(rows, "~flash:alpha:10", where)
        y, start, end = where
        self.assertFalse([p for p in placed(rows) if p[0] == y and start <= p[1] < end
                          and "~flash:alpha:9" in words(p[3])])

    def test_every_gauge_carries_its_ease_key_on_its_whole_gauge(self):
        rows = self.moving(cursor=0)
        expected = {"row:alpha/orc:ctx": "▕██▌   ▏", "focus:alpha/orc:ctx": "▕████▎     ▏",
                    "row:alpha/a:ctx": "▕█████▏▏",
                    "builds:budget": "▕███   ▏", "builds:swap": "▕██▌  ▏",
                    "disk:alpha": "▕" + "█" * 10 + "▏ ▏", "disk:gamma": "▕" + "█" * 12 + "▏",
                    "lanes:alpha:fleet": "▰▰▰▱▱▱", "lanes:alpha:box": "▰▰▰▰▰▱▱▱▱▱"}
        for key, text in expected.items():
            with self.subTest(key=key):
                self.assertEqual(gauge(rows, key), text)
        for key, pattern in (("row:alpha/orc:ctx:n", r"42%"), ("focus:alpha/orc:ctx:n", r"42%"),
                             ("row:alpha/a:ctx:n", r"85%"), ("builds:budget:n", r"3(/6)?"),
                             ("builds:swap:n", r"50%")):
            with self.subTest(key=key):
                self.assertRegex(gauge(rows, key).strip(), f"^{pattern}$")

    def test_a_segment_can_carry_several_tags_with_the_palette_word_first(self):
        snap = working(copy.deepcopy(self.snap))
        a_team(snap, "alpha")["messages"]["last"][0]["recipient"] = "Orc-Alpha"
        rows = self.moving(snap, cursor=0, flash={("alpha", 9)})
        both = [p for p in carrying(rows, "~pulse") if "~flash:alpha:9" in words(p[3])]
        self.assertEqual(len(both), 1, "the row's glyph pulses and flashes; the caption only pulses")
        self.assertEqual(words(both[0][3])[0], "green", both[0])

    def test_motion_off_carries_no_tilde_word_and_motion_on_stripped_is_motion_off(self):
        from codeteam2.deck import motion
        for label, snap, width, kwargs in motion_screens():
            with self.subTest(snap=label, width=width, height=kwargs["height"]):
                still = self.rows(snap, width, motion=False, **kwargs)
                self.assertEqual([p for p in placed(still) if any(w.startswith("~") for w in words(p[3]))], [])
                moving = self.rows(snap, width, motion=True, **kwargs)
                self.assertEqual(strip_tags(moving), still)
                self.assertEqual(motion.strip(moving), still)

    def test_draw_ignores_tilde_words(self):
        plain = [[("● ", "green"), ("x", None)]]
        tagged = [[("● ", "green ~pulse ~flash:alpha:9"), ("x", "~flash:alpha:9")]]
        screens = []
        with patch("curses.start_color"), patch("curses.use_default_colors"), patch("curses.init_pair"), \
                patch("curses.color_pair", side_effect=lambda n: n << 8), patch("curses.COLORS", 256, create=True):
            for rows in (plain, tagged):
                screen = FakeScreen(3, 10)
                try:
                    self.r.draw(screen, rows)
                except KeyError as e:
                    self.fail(f"draw looked up a ~ word: {e}")
                screens.append(screen.calls)
        self.assertEqual(screens[1], screens[0])


class WidthTests(RenderCase):
    """Bars and the new focus rows still fit: no row is wider than the screen."""

    def test_every_row_fits_the_width_with_motion_off_and_on(self):
        for name, snap in (("render", working(enrich(render_snapshot()))), ("stress", enrich(stress_snapshot()))):
            for width in WIDTHS:
                for motion in (False, True):
                    for view in ({}, {"cursor": 1, "expanded": {"alpha/a"}}, {"height": 40}):
                        with self.subTest(snap=name, width=width, motion=motion, view=view):
                            for row in self.rows(snap, width, motion=motion, **view):
                                self.assertLessEqual(sum(len(t) for t, _ in row), width, row_text(row))


if __name__ == "__main__":
    unittest.main()
