"""Tests for render/_agents.py: the agents list's header, rows, lanes, badges, expanded detail and its cut.
"""
import copy
import re

from deck_support import (LEFT_120, NOW, RenderCase, a_session, broken_boxes, colour_of, coral_box, middle_rows,
                          render_agent, row_text, tall_snapshot)


class RenderAgentsTests(RenderCase):
    """The agents lines under the focus box: the cursor session's subagents, or every session's with all_agents."""

    def right(self, **kwargs):
        rows = self.rows(**kwargs)
        return rows, [row_text(r)[LEFT_120 + 1:] for r in rows]

    def one(self, texts, needle):
        found = [n for n, t in enumerate(texts) if needle in t]
        self.assertEqual(len(found), 1, f"{needle!r}: {texts}")
        return found[0]

    def test_the_header_counts_running_and_total(self):
        rows, right = self.right(cursor=1)
        n = self.one(right, "agents · ")
        self.assertInOrder(right[n], "agents · 1 running · 2 total", "⏎ expand")
        self.assertWord(colour_of(rows[n], "⏎ expand", LEFT_120 + 1), "faint", "expand")

    def test_rows_by_start_with_mark_number_description_lane_and_timer(self):
        rows, right = self.right(cursor=1)
        done, running = self.one(right, "1: baseline"), self.one(right, "2: port")
        self.assertLess(done, running)
        self.assertRegex(right[done], r"✓ 1: baseline tests")
        self.assertIn("3:20", right[done])
        self.assertRegex(right[running], r"●   2: port")
        self.assertIn("…", right[running])
        self.assertNotIn("failing tests", right[running])
        self.assertIn("15:00", right[running])
        self.assertWord(colour_of(rows[done], "✓", LEFT_120 + 1), "green", "finished")
        self.assertWord(colour_of(rows[running], "●", LEFT_120 + 1), "blue", "running")
        self.assertWord(colour_of(rows[running], "━", LEFT_120 + 1), "blue", "lane")
        self.assertWord(colour_of(rows[running], "·", LEFT_120 + 1), "faint", "track")

    def test_a_stalled_agent_and_the_other_badges(self):
        cases = (("stalled", True, "stalled", "salmon"),
                 ("waiting_on_finished_child", True, "child", "salmon"),
                 ("orphan", True, "orphan", "amber"),
                 ("waiting_on_lock", "zone/deck", "waiting on zone/deck", "amber"),
                 ("superseded_by", "a7c5f6a", "abandoned, superseded by a7c5f6a", "dim"))
        for flag, value, badge, colour in cases:
            with self.subTest(flag):
                snap = copy.deepcopy(self.snap)
                a_session(snap, "Coord-a")["agents"][0]["flags"][flag] = value
                if flag == "superseded_by":
                    rows = self.rows(snap=snap, cursor=1, width=100)
                    right = [row_text(row) for row in rows]
                    start = 0
                else:
                    rows, right = self.right(snap=snap, cursor=1)
                    start = LEFT_120 + 1
                n = self.one(right, "2: port")
                self.assertIn(badge, right[n])
                self.assertWord(colour_of(rows[n], badge, start + right[n].index("2: port")), colour, badge)
                if flag == "stalled":
                    self.assertWord(colour_of(rows[n], "■", start), "salmon", "stalled mark")
                if flag == "superseded_by":
                    self.assertWord(colour_of(rows[n], "○", start), "dim", "superseded mark")
                    self.assertNotIn("stalled", right[n])

    def test_expanded_adds_type_tokens_and_last_write(self):
        rows, right = self.right(cursor=1, expanded={"alpha/a"})
        detail = [t for t in right if "coder" in t]
        self.assertEqual(len(detail), 1, right)
        self.assertInOrder(detail[0], "coder", "token", "last write 40s ago")
        self.assertTrue("12345" in detail[0] or "12.3k" in detail[0], detail[0])
        self.assertIn("last write 16m ago", "\n".join(right))
        self.assertNotIn("last write", self.screen(cursor=1))
        command = "python3 /x/bin/codeteam-land /x/teams/t.toml join wo-b"
        cases = (("full", 119, command, f"held by 6001 {command}"),
                 ("cut", 119, command + "-" + "x" * 200, "held by 6001 python3"),
                 ("dock", 120, command + "-" + "x" * 200, "held by 6001"))
        for name, width, holder_command, expected in cases:
            with self.subTest(name=name):
                snap = copy.deepcopy(self.snap)
                flags = a_session(snap, "Coord-a")["agents"][0]["flags"]
                flags.update(waiting_on_lock="zone/deck", lock_holder=None)
                baseline = self.texts(snap, width, cursor=1, expanded={"alpha/a"})
                flags["lock_holder"] = {"pid": 6001, "command": holder_command}
                actual = self.texts(snap, width, cursor=1, expanded={"alpha/a"})
                for needle in ("1: baseli", "2: port"):
                    self.assertEqual(actual[self.one(actual, needle)], baseline[self.one(baseline, needle)])
                n = self.one(actual, "2: port")
                self.assertIn(" waiting on zone/deck ", actual[n])
                self.assertNotIn("held by", actual[n])
                self.assertLessEqual(len(actual[n + 1]), width)
                self.assertIn(expected, actual[n + 1])
                if name != "full":
                    self.assertNotIn(holder_command, actual[n + 1])

    def lane_columns(self, right, needle):
        """(first track cell, first ━, last ━) of the one agent row holding needle, in right-column columns."""
        text = right[self.one(right, needle)]
        at = text.index(needle)
        start = min(text.index(c, at) for c in "·━" if c in text[at:])
        return start, text.index("━", at), text.rindex("━")

    def badged(self):
        """Coord-a's agents plus a3: a3 starts and last writes when a1 does and carries two badges."""
        snap = copy.deepcopy(self.snap)
        a_session(snap, "Coord-a")["agents"].append(render_agent(
            "a3", description="badged twin", depth=1,
            flags={"stalled": False, "waiting_on_finished_child": True, "orphan": True}))
        return snap

    def test_every_lane_starts_at_one_column_with_or_without_badges(self):
        rows, right = self.right(snap=self.badged(), cursor=1)
        starts = {needle: self.lane_columns(right, needle)[0] for needle in ("1: basel", "2: port", "3: badge")}
        badged = self.one(right, "3: badge")
        self.assertIn("child", right[badged])
        self.assertWord(colour_of(rows[badged], "child", LEFT_120 + 1 + right[badged].index("3: badge")), "salmon",
                        "finished child")
        self.assertEqual(len(set(starts.values())), 1, f"{starts}\n" + "\n".join(right))
        # a3 starts and last writes when a1 does: the same lane columns, start to last ━.
        self.assertEqual(self.lane_columns(right, "2: port"), self.lane_columns(right, "3: badge"), "\n".join(right))

    def test_with_all_agents_every_lane_starts_at_one_column(self):
        snap = copy.deepcopy(self.snap)
        a_session(snap, "Orc-Alpha")["agents"] = [render_agent("o1", description="read the spec", depth=1,
                                                               started=NOW - 500)]
        a_session(snap, "Coord-a")["agents"][0]["flags"]["stalled"] = True
        rows, right = self.right(snap=snap, cursor=0, all_agents=True)
        starts = {needle: self.lane_columns(right, needle)[0]
                  for needle in (": basel", ": port", ": read")}
        self.assertEqual(len(set(starts.values())), 1, f"{starts}\n" + "\n".join(right))

    def test_all_agents_lists_every_sessions_agents_with_the_session_name(self):
        rows, right = self.right(cursor=0, all_agents=True)
        self.assertIn("all sessions", right[self.one(right, "agents · ")])
        n = self.one(right, "2: port")
        self.assertWord(colour_of(rows[n], "Coord-a", LEFT_120 + 1 + right[n].index("2: port")), "dim", "session")
        self.assertNotIn("agents · ", self.screen(cursor=0))


_AGENT_ROW = re.compile(r"^[✓■●] (\d+): (task-\d+)")
_MORE_ROW = re.compile(r"^\s*\+(\d+) more\s*$")


def many_agents(sessions, total):
    """tall_snapshot with `total` running depth-1 agents dealt round the named alpha sessions; agent g (0-based)
    starts g * 10 s after the first and is described `task-<g+1>`, so start order is task order."""
    snap = tall_snapshot()
    for name in sessions:
        a_session(snap, name)["agents"] = []
    for g in range(total):
        a_session(snap, sessions[g % len(sessions)])["agents"].append(render_agent(
            f"g{g}", description=f"task-{g + 1:02d}", depth=1, started=NOW - 3000 + 10 * g))
    return snap


class RenderAgentsCutTests(RenderCase):
    """Rework 3, T2: an unboxed agents list taller than the room shows its header, its first rows in order and a
    last `+n more` row counting the rest; it is dropped only when not even those two rows fit. Boxes stay whole."""

    ALL = ("Orc-Alpha", "Coord-a", "Coord-b")

    def column(self, rows, width):
        """The middle region's rows of the column the dock is in: the right column at 120, the one column below."""
        texts = middle_rows([row_text(row) for row in rows])
        return [t[LEFT_120 + 1:] for t in texts] if width >= 120 else texts

    def cut_faults(self, rows, width, height, total):
        """What breaks T2 on one screen whose agents list cannot fit: the header, the first rows 1..k in order, a
        last `+n more` with n = total - k, rows <= height, the `▸` row on screen, no box cut open."""
        texts, column = [row_text(row) for row in rows], self.column(rows, width)
        heads = [y for y, t in enumerate(column) if "agents · " in t]
        if len(heads) != 1:
            return [f"{len(heads)} agents headers"]
        listed = column[heads[0] + 1:]
        shown = [m.groups() for m in map(_AGENT_ROW.match, (t.strip() for t in listed)) if m]
        faults = [] if len(texts) <= height else [f"{len(texts)} rows"]
        if [n for n, _ in shown] != [str(i) for i in range(1, len(shown) + 1)] or \
                [d for _, d in shown] != [f"task-{i:02d}" for i in range(1, len(shown) + 1)]:
            faults.append(f"not the first rows in order: {shown}")
        more = _MORE_ROW.match(listed[len(shown)]) if len(listed) > len(shown) else None
        if more is None or int(more[1]) != total - len(shown):
            faults.append(f"after {len(shown)} rows, not `+{total - len(shown)} more`: {listed[len(shown):][:1]}")
        if len([t for t in texts if "▸" in t]) != 1:
            faults.append("no `▸` row")
        focus = coral_box(rows)
        if focus is not None and not focus[1]:
            faults.append("the focus box is cut open")
        boxed = column if width >= 120 else texts[texts.index(next(t for t in texts if "agents · " in t)):]
        return faults + broken_boxes(boxed)

    def test_long_lists_show_their_first_rows_and_count_the_rest(self):
        cases = ((many_agents(("Coord-a",), 40), 1, 40, {}), (many_agents(self.ALL, 42), 0, 42, {"all_agents": True}))
        for snap, cursor, total, kwargs in cases:
            for width, heights in ((80, (30, 40, 50)), (120, range(20, 51))):
                for height in heights:
                    with self.subTest(total=total, width=width, height=height):
                        rows = self.rows(snap, width, cursor=cursor, height=height, **kwargs)
                        if width == 120:
                            column, focus = self.column(rows, width), coral_box(rows)
                            room = len(column) - (len(focus[0]) + 1 if focus else 0)
                            if room < 2:
                                self.assertEqual([t for t in column if "agents · " in t], [])
                                continue
                            self.assertTrue(_MORE_ROW.match(column[-1]), f"list does not fill {room} rows")
                        self.assertEqual(self.cut_faults(rows, width, height, total), [])

    def test_a_list_with_room_shows_whole_without_more(self):
        for width in (120, 80):
            for kwargs in ({"cursor": 1}, {"cursor": 0, "all_agents": True}):
                snap = many_agents(("Coord-a",) if "all_agents" not in kwargs else self.ALL, 5)
                column = self.column(self.rows(snap, width, height=60, **kwargs), width)
                shown = [m[2] for m in map(_AGENT_ROW.match, (t.strip() for t in column)) if m]
                with self.subTest(width=width, **kwargs):
                    self.assertEqual(shown, [f"task-{i:02d}" for i in range(1, 6)], column)
                    self.assertEqual([t for t in column if _MORE_ROW.match(t)], [])
