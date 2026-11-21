"""Tests for render/_disk.py: DISK's teams, worktrees and build parts, and how it fits the room left.
"""
import copy
import re
import unittest

from deck_support import (NOW, RenderCase, WRAP_PARTS, a_team, box_bodies, box_span, colour_of, disk_blocks, find_box,
                          plain_snapshot, plain_team, render_agent, render_queue, row_text)
from codeteam2.deck.render._disk import _disk


class RenderDiskTests(RenderCase):
    """The DISK box's build parts: whole, largest first, wrapped onto their worktree's rows."""

    def test_every_build_part_shows_whole_largest_first_on_its_worktrees_rows_at_every_width(self):
        # Rework 3, T1: together the six parts are far wider than any body, so they wrap onto continuation rows.
        snap = copy.deepcopy(self.snap)
        a_team(snap, "alpha")["disk"]["worktrees"] = [
            {"path": "/t/alpha/wt-all-parts", "size_gb": 4000.0, "parts": dict(WRAP_PARTS)},
            {"path": "/t/alpha/wt-other", "size_gb": 6.0, "parts": {"target": 2.0}}]
        expected = [f"{p} {WRAP_PARTS[p]:.1f}G" for p in sorted(WRAP_PARTS, key=lambda p: -WRAP_PARTS[p])]
        for width in (120, 80, 30):
            body = (53 if width >= 120 else width) - 4
            bodies = box_bodies(self.texts(snap, width), "DISK")
            blocks = disk_blocks(bodies)
            with self.subTest(width=width):
                self.assertEqual([b for b in bodies if re.search(r"\+\d", b)], [], "no +n on the DISK rows")
                self.assertIn("wt-all-parts", blocks, bodies)
                head, shown = blocks["wt-all-parts"]
                self.assertEqual(head, "4000.0G", bodies)
                self.assertEqual(shown, [item for item in expected if len(item) <= body - 2], bodies)
                self.assertEqual(blocks.get("wt-other"), ("6.0G", ["target 2.0G"]), bodies)


def has_box(texts, title):
    try:
        find_box(texts, title)
    except AssertionError:
        return False
    return True


DISK_TEAMS = ("moot", "codegraph", "aimodel", "forge", "bench", "codeteam", "fulcrum", "nagatha")
DISK_PARTS = {"node_modules": 12.3, "target": 8.8, ".codegraph": 1.2, "scratchpad": 0.4}


def disk_fleet_snapshot():
    """The live shape of item 3: 8 up teams, each measured with 5 worktrees whose build parts wrap onto a second
    row, and 3 sessions per team so the team column is taller than any screen; the cursor's team is moot."""
    teams = []
    for i, name in enumerate(DISK_TEAMS):
        worktrees = [{"path": f"/t/{name}/{name[:5]}-wt{n}", "size_gb": 50.0 - n, "parts": dict(DISK_PARTS)}
                     for n in range(5)]
        teams.append(plain_team(name, 3, {"size_gb": 400.0 - 40 * i, "worktrees": worktrees}))
    return plain_snapshot(teams, [{"path": "/t/moot/moot-wt0", "part": "node_modules", "size_gb": 12.3},
                                  {"path": "/t/forge/forge-wt0", "part": "target", "size_gb": 8.8}])


def disk_room(texts):
    """The rows the screen leaves for DISK under the log box: from the row after the log's bottom border to the row
    above the key line (the screen has no alerts)."""
    return len(texts) - 1 - (box_span(texts, "log · ")[1] + 1)


def disk_names(bodies):
    """The team names of the DISK rows: the rows that start at the box's first column, other than `largest`."""
    return [body.split()[0] for body in bodies if body and not body.startswith((" ", "largest"))]


def disk_order_fixture():
    """(teams, snapshot) for _disk: beta (200G, 2 one-row worktrees) listed before alpha (300G, 6 worktrees, the
    first with every WRAP_PARTS so it wraps, the rest one row each), then gamma, not measured; 3 largest rows."""
    def worktree(path, parts):
        return {"path": path, "size_gb": 10.0, "parts": parts}

    teams = [{"name": "beta", "disk": {"size_gb": 200.0, "worktrees": [worktree("/t/b/b-wt0", {"target": 3.0}),
                                                                       worktree("/t/b/b-wt1", {"target": 2.0})]}},
             {"name": "alpha", "disk": {"size_gb": 300.0, "worktrees": [worktree("/t/a/a-wt0", dict(WRAP_PARTS))] + [
                 worktree(f"/t/a/a-wt{n}", {"target": 1.0}) for n in range(1, 6)]}},
             {"name": "gamma", "disk": None}]
    largest = [{"path": f"/t/a/a-wt{n}", "part": "target", "size_gb": 9.0 - n} for n in range(3)]
    return teams, {"volume": {"free_gb": 300.0}, "builds": {"largest": largest}, "disk_at": NOW - 600}


def cells(row):
    """Each cell of a row as (character, colour), so two rows compare equal only in text and colour alike."""
    return [(ch, colour) for text, colour in row for ch in text]


class RenderDiskEveryTeamTests(RenderCase):
    """deck-fixes item 3: DISK lists every team of the snapshot and, at a fixed height, fits the room left for it."""

    def test_an_unmeasured_team_follows_the_measured_ones_as_not_measured_yet(self):
        rows = self.rows()
        box = self.box(rows, "DISK")
        text = "\n".join(t for _, t, _ in box)
        self.assertInOrder(text, "gamma", "95.0G", "alpha", "80.0G", "beta", "not measured yet")
        row, line, x0 = self.line(box, "beta")
        self.assertEqual(line.index("beta"), self.line(box, "gamma")[1].index("gamma"), text)
        self.assertWord(colour_of(row, "not measured yet", x0), "dim", "not measured yet")
        self.assertEqual(sorted(disk_blocks(box_bodies(self.texts(), "DISK"))), ["wt", "wt2"], text)

    def test_disk_shows_every_team_as_not_measured_yet_when_none_is_measured(self):
        snap = copy.deepcopy(self.snap)
        for t in snap["teams"]:
            t["disk"] = None
        snap["builds"]["largest"] = []
        snap["disk_at"] = None
        texts = self.texts(snap)
        self.assertTrue(has_box(texts, "DISK"), "\n".join(texts))
        bodies = box_bodies(texts, "DISK")
        self.assertEqual(disk_names(bodies), ["alpha", "beta", "gamma"], bodies)
        self.assertEqual(len(bodies), 3, bodies)
        self.assertEqual([b for b in bodies if "not measured yet" not in b], [], bodies)
        self.assertInOrder(texts[find_box(texts, "DISK")[0]], "DISK", "300G free", "? ago")

    def test_at_a_fixed_height_disk_fits_the_room_left_team_rows_last_and_without_one_every_worktree_shows(self):
        snap = disk_fleet_snapshot()
        whole = [f"{p} {DISK_PARTS[p]:.1f}G" for p in sorted(DISK_PARTS, key=lambda p: -DISK_PARTS[p])]
        texts = self.texts(snap, 120, height=60)
        self.assertTrue(has_box(texts, "DISK"), "\n".join(texts))
        bodies = box_bodies(texts, "DISK")
        self.assertEqual(disk_names(bodies), list(DISK_TEAMS), bodies)
        self.assertEqual([b for b in bodies if re.search(r"\+\d", b)], [], "no +n on a DISK row")
        self.assertEqual({tail: parts for tail, (_, parts) in disk_blocks(bodies).items() if parts != whole}, {},
                         "a worktree is whole or left out")
        # The room DISK has at each height, measured from the screen: the panels above it keep today's layout.
        rooms = {}
        for height in range(60, 20, -1):
            texts = self.texts(snap, 120, height=height)
            self.assertEqual(len(texts), height)
            rooms[disk_room(texts)] = texts
            if min(rooms) < 9:
                break
        # Ten rows hold the 8 team rows and the borders and nothing more; nine cannot hold them.
        self.assertIn(10, rooms)
        self.assertIn(9, rooms)
        bodies = box_bodies(rooms[10], "DISK")
        self.assertEqual(bodies, [b for b in bodies if not b.startswith(" ")], "no worktree rows")
        self.assertEqual(disk_names(bodies), list(DISK_TEAMS), bodies)
        self.assertEqual(len(bodies), len(DISK_TEAMS), bodies)
        self.assertFalse(has_box(rooms[9], "DISK"), "\n".join(rooms[9]))
        tails = {f"{name[:5]}-wt{n}" for name in DISK_TEAMS for n in range(5)}
        blocks = disk_blocks(box_bodies(self.texts(snap, 120), "DISK"))
        self.assertEqual(set(blocks), tails)
        self.assertEqual({tail: parts for tail, (_, parts) in blocks.items() if parts != whole}, {})

    def test_disk_takes_the_first_layout_that_fits_the_room_k_5_to_1_then_largest_cut_then_team_rows(self):
        # alpha (300G) has 6 worktrees, a-wt0 wrapped over 5 rows and the rest one row each; beta (200G) has 2
        # one-row worktrees; gamma is not measured. Rows with borders: k=5 19, k=4 18, k=3 17, k=2 16, k=1 14;
        # then k=1 with 2, 1, 0 largest rows at 13, 12, 11; team rows only from 10 down to 5; nothing below.
        teams, snap = disk_order_fixture()
        alpha = [f"a-wt{n}" for n in range(5)]
        beta = ["b-wt0", "b-wt1"]
        wrapped = [f"{p} {WRAP_PARTS[p]:.1f}G" for p in sorted(WRAP_PARTS, key=lambda p: -WRAP_PARTS[p])]
        largest = [f"largest {9.0 - n:.1f}G target a-wt{n}" for n in range(3)]
        expected = {19: (5, 2, 3), 18: (4, 2, 3), 17: (3, 2, 3), 16: (2, 2, 3), 15: (1, 1, 3), 14: (1, 1, 3),
                    13: (1, 1, 2), 12: (1, 1, 1), 11: (1, 1, 0), **{room: (0, 0, 0) for room in range(5, 11)}}
        for room in [float("inf"), 40, 20, *range(19, -1, -1)]:
            with self.subTest(room=room):
                texts = [row_text(row) for row in _disk(teams, snap, NOW, 53, room)]
                if room < 5:
                    self.assertEqual(texts, [])
                    continue
                k_alpha, k_beta, n_largest = expected.get(room, (5, 2, 3))
                self.assertLessEqual(len(texts), room)
                bodies = box_bodies(texts, "DISK")
                self.assertEqual(disk_names(bodies), ["alpha", "beta", "gamma"], bodies)
                blocks = disk_blocks(bodies)
                self.assertEqual(list(blocks), alpha[:k_alpha] + beta[:k_beta], bodies)
                if k_alpha:
                    self.assertEqual(blocks["a-wt0"][1], wrapped, "a wrapped worktree keeps every part row")
                self.assertEqual([b for b in bodies if b.startswith("largest")], largest[:n_largest], bodies)
                self.assertEqual(len(texts), 3 + k_alpha + 4 * (k_alpha > 0) + k_beta + n_largest + 2, bodies)

    def test_disk_fitting_its_room_leaves_the_focus_agents_builds_and_log_as_they_are_without_worktrees(self):
        snap = disk_fleet_snapshot()
        snap["builds"]["queue"] = render_queue()
        snap["teams"][0]["sessions"][0]["agents"] = [render_agent("a1"), render_agent("a2", started=NOW - 300)]
        # The other input: the same fleet with no worktrees. The contract is the relation (fitting DISK leaves the
        # panels above the log's bottom and the team column as they are); the literal facts below anchor it.
        bare = copy.deepcopy(snap)
        for t in bare["teams"]:
            t["disk"]["worktrees"] = []
        shown = {}
        # The floor of 52 leaves DISK room under the focus box's tools and turns rows (deck-motion B3-B5).
        for height in range(200, 51, -2):
            with self.subTest(height=height):
                rows, bare_rows = self.rows(snap, 120, height=height), self.rows(bare, 120, height=height)
                texts = [row_text(row) for row in rows]
                for title in ("Opus 5.5 · moot-s0", "BUILDS · queue", "log · moot", "DISK"):
                    self.assertTrue(has_box(texts, title), f"{title}\n" + "\n".join(texts))
                self.assertTrue([t for t in texts if "agents · 2 running" in t], "\n".join(texts))
                # Written from the fixture: the right column (columns 67-119 at 120) stacks the focus box, the agents,
                # BUILDS and moot's quiet log (title, from and to rows, bottom: 4 rows), and DISK starts on the row
                # under the log, so its worktrees take room below the log and from nothing above it.
                spans = [box_span(texts, title) for title in ("Opus 5.5 · moot-s0", "BUILDS · queue", "log · moot",
                                                              "DISK")]
                self.assertEqual([(x0, x1) for _, _, x0, x1 in spans], [(67, 119)] * 4)
                self.assertEqual([top for top, _, _, _ in spans], sorted(top for top, _, _, _ in spans))
                (log_top, log_bottom), disk_top = spans[2][:2], spans[3][0]
                self.assertEqual(log_bottom - log_top + 1, 4)
                self.assertEqual(disk_top, log_bottom + 1)
                # The team column (columns 0-65) holds the team boxes, moot's first (7 rows: 4 plus one per session),
                # and none of DISK's text.
                self.assertEqual(box_span(texts, "moot · 3 sessions")[2:], (0, 65))
                moot_top, moot_bottom, _, _ = box_span(texts, "moot · 3 sessions")
                self.assertEqual(moot_bottom - moot_top + 1, 7)
                self.assertEqual([t[:66] for t in texts if re.search(r"-wt\d|DISK|not measured", t[:66])], [])
                self.assertEqual([cells(row) for row in rows[:log_bottom + 1]],
                                 [cells(row) for row in bare_rows[:log_bottom + 1]])
                # The team column beside DISK, down to the bare screen's key line (a screen ends where its
                # columns end, so the bare one is shorter where DISK was the longer column).
                end = min(len(rows), len(bare_rows)) - 1
                self.assertEqual([cells(row)[:66] for row in rows[:end]],
                                 [cells(row)[:66] for row in bare_rows[:end]])
                self.assertEqual(disk_blocks(box_bodies([row_text(row) for row in bare_rows], "DISK")), {})
                shown[height] = len(disk_blocks(box_bodies(texts, "DISK")))
        # Not vacuous: DISK shows all 40 worktrees at the tallest heights and fewer, then none, as the room shrinks,
        # while the rest of the screen keeps the layout above.
        self.assertEqual(shown[200], 40, shown)
        self.assertIn(0, shown.values(), shown)
        self.assertTrue([n for n in shown.values() if 0 < n < 40], shown)


if __name__ == "__main__":
    unittest.main()
