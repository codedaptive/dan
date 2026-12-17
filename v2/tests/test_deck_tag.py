# codechi:test rit
"""Tests for render/_tag.py: the `~` tags render(motion=True) puts on animated segments (SPEC-deck-motion, plan
deck-motion "The contract between units (tags)"), draw ignoring them, and every row fitting the width with motion
off and on. Fixtures come from deck_support; nothing here reads a file, a team or a terminal.
"""
from dan.deck.motion.strip import strip as motion_strip
from dan.deck.render._alerts import _alerts
from dan.deck.render.draw import draw
from dan.deck.render._colour_attrs import _colour_attrs
import copy
import pytest
from dan.deck.render.render import render
import curses
from unittest.mock import patch

from dan.testing.deck import (
    A3, LONG_TRACE, NOW, TURNS, a_session, a_team, find_box, fleet_snapshot, render_snapshot, row_text,
    stress_snapshot
)
from deck_support import RenderCase


WIDTHS = (60, 80, 120, 200)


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
    """Exercise long traces and alert text. Header counts and alert truncation have their own cases."""
    # The repeated stress alerts differ only in their number and timestamp.
    # Keep all digit widths and both ends of the log in each motion comparison.
    if len(snap["alerts"]) == 123:
        snap["alerts"] = [snap["alerts"][i] for i in (0, 1, 9, 10, 99, 100, 122)]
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

    def test_flow_on_an_unfinished_agents_lane(self):
        for stalled in (False, True):
            with self.subTest(stalled=stalled):
                snap = copy.deepcopy(self.snap)
                a_session(snap, "Coord-a")["agents"][0]["flags"]["stalled"] = stalled
                rows = self.moving(snap, cursor=1)
                flows = carrying(rows, "~flow")
                if stalled:
                    self.assertEqual(flows, [])
                else:
                    self.assertEqual(len(flows), 1, flows)
                    y, x, text, _ = flows[0]
                    self.assertEqual(set(text), {"━"}, text)
                    self.assertIn("2: port", row_text(rows[y]), "the running agent's row, not the finished one's")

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
                    "builds:codeteam:budget": "▕███   ▏", "builds:codeteam:swap": "▕██▌  ▏",
                    "lanes:alpha:fleet": "▰▰▰▱▱▱", "lanes:alpha:box": "▰▰▰▰▰▱▱▱▱▱"}
        for key, text in expected.items():
            with self.subTest(key=key):
                self.assertEqual(gauge(rows, key), text)
        for key, pattern in (("row:alpha/orc:ctx:n", r"42%"), ("focus:alpha/orc:ctx:n", r"42%"),
                             ("row:alpha/a:ctx:n", r"85%"), ("builds:codeteam:budget:n", r"3(/6)?"),
                             ("builds:codeteam:swap:n", r"50%")):
            with self.subTest(key=key):
                self.assertRegex(gauge(rows, key).strip(), f"^{pattern}$")

    def test_a_segment_can_carry_several_tags_with_the_palette_word_first(self):
        snap = working(copy.deepcopy(self.snap))
        a_team(snap, "alpha")["messages"]["last"][0]["recipient"] = "Orc-Alpha"
        rows = self.moving(snap, cursor=0, flash={("alpha", 9)})
        both = [p for p in carrying(rows, "~pulse") if "~flash:alpha:9" in words(p[3])]
        self.assertEqual(len(both), 1, "the row's glyph pulses and flashes; the caption only pulses")
        self.assertEqual(words(both[0][3])[0], "green", both[0])

    def test_draw_ignores_tilde_words(self):
        plain = [[("● ", "green"), ("x", None)]]
        tagged = [[("● ", "green ~pulse ~flash:alpha:9"), ("x", "~flash:alpha:9")]]
        screens = []
        # The attributes are set up once per process: start from none, and leave none built on the fake curses.
        _colour_attrs.cache_clear()
        self.addCleanup(_colour_attrs.cache_clear)
        with patch("curses.start_color"), patch("curses.use_default_colors"), patch("curses.init_pair"), \
                patch("curses.color_pair", side_effect=lambda n: n << 8), patch("curses.COLORS", 256, create=True):
            for rows in (plain, tagged):
                screen = FakeScreen(3, 10)
                try:
                    draw(curses, screen, rows)
                except KeyError as e:
                    self.fail(f"draw looked up a ~ word: {e}")
                screens.append(screen.calls)
        # Written from the rows: "● " at column 0 in green's attribute alone, "x" at column 2 with no attribute; a `~`
        # word adds nothing to either. green is the fifth word of the 256-colour palette (coral, purple, teal, blue,
        # green), so pair 5, which the patched color_pair gives as 5 << 8 = 1280.
        self.assertEqual(screens, [[(0, 0, "● ", 1280), (0, 2, "x", curses.A_NORMAL)]] * 2)


@pytest.mark.parametrize("width", WIDTHS)
def test_full_alert_log_fits_without_motion_tags(width):
    alerts = stress_snapshot()["alerts"]
    rows = _alerts(alerts, width)
    assert len(rows) == 123 + 2
    assert all(len(row_text(row)) <= width for row in rows)
    assert strip_tags(rows) == rows


@pytest.mark.parametrize("label,snap,width,kwargs", list(motion_screens()))
def test_motion_tags(label, snap, width, kwargs):
    still = render(snap, width, motion=False, **kwargs)
    assert not [p for p in placed(still) if any(w.startswith("~") for w in words(p[3]))]
    moving = render(snap, width, motion=True, **kwargs)
    assert strip_tags(moving) == still
    assert motion_strip(moving) == still


@pytest.mark.parametrize("source", [render_snapshot, stress_snapshot])
@pytest.mark.parametrize("width", WIDTHS)
@pytest.mark.parametrize("motion", [False, True])
@pytest.mark.parametrize("view", [{}, {"cursor": 1, "expanded": {"alpha/a"}}, {"height": 40}],
                         ids=["default", "expanded", "fixed-height"])
def test_every_row_fits_the_width_with_motion_off_and_on(source, width, motion, view):
    snap = enrich(source())
    if source is render_snapshot:
        working(snap)
    for row in render(snap, width, motion=motion, **view):
        assert len(row_text(row)) <= width, row_text(row)
