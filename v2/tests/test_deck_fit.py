"""Tests for render/_fit.py's space budget: every row keeps its required fields whole and its optional ones whole
or absent.
"""
import re
import unittest

from deck_support import (BUDGET_WIDTHS, NOW, RenderCase, STRESS_HOLDS, STRESS_PARTS, STRESS_TEAM, box_bodies,
                          coral_box, disk_blocks, hhmm, stress_name, stress_snapshot)


DAY = "23h59m"
# One session per badge, first-that-applies order; Lane01 has every flag set. Names are 20 cells, distinct in their
# first 11 (what a name column at its floor of 12 keeps before the `…`).
STRESS_BADGES = {1: "child done", 2: "blocked", 3: "held 123", 4: "typing", 5: "api error", 6: f"✉123 {DAY}",
                 7: f"exit {DAY}"}
STRESS_STATE = {1: "■ blocked", 2: "■ blocked", 3: "● working", 4: "● working", 5: "○ idle", 6: "● working",
                7: "○ idle"}


class RenderBudgetTests(RenderCase):
    """The space budget (plan, Rework 2, S1-S2) on the worst case at every width: required fields whole, optional
    fields whole or absent, never cut mid-field. Each width's faults are listed in one assertion."""

    def setUp(self):
        super().setUp()
        self.stress = stress_snapshot()

    def stress_texts(self, width, cursor=0, **kwargs):
        return self.texts(self.stress, width, cursor=cursor, expanded={f"{STRESS_TEAM}/s1"}, **kwargs)

    def test_every_session_row_keeps_its_badge_age_context_and_cost_whole(self):
        for width in BUDGET_WIDTHS:
            texts, faults = self.stress_texts(width), []
            for n, badge in STRESS_BADGES.items():
                prefix = stress_name(n)[:11]
                found = [m.group() for m in (re.search(rf"│ [▸ ][●◐○✓·■?] {re.escape(prefix)}[^│]*", t) for t in texts)
                         if m]
                if len(found) != 1:
                    faults.append(f"{len(found)} team box rows for {prefix!r}")
                    continue
                faults += [f"{fact!r} cut in {found[0]!r}" for fact in (DAY, "100%", "$123.45", badge)
                           if fact not in found[0]]
            with self.subTest(width=width):
                self.assertEqual(faults, [])

    def test_a_running_job_keeps_pid_gone_and_its_timer_and_its_optional_fields_whole_or_absent(self):
        for width in BUDGET_WIDTHS:
            running = [b for b in box_bodies(self.stress_texts(width), "BUILDS") if b.startswith("● ")]
            gone = [b for b in running if "pid gone" in b]
            faults = [] if len(gone) == 1 and "23h59" in gone[0] else [f"pid gone and the timer, whole: {running}"]
            faults += [f"cut: {b!r}" for b in running if b.endswith("…")]
            faults += [f"cost cut: {b!r}" for b in running if "cost" in b and not re.search(r"cost \d+\.\d(\s|$)", b)]
            with self.subTest(width=width):
                self.assertEqual(len(running), 2, running)
                self.assertEqual(faults, [])

    def test_a_queued_job_keeps_its_position_hold_and_wait_and_its_optional_fields_whole_or_absent(self):
        start = rf"start ({re.escape(hhmm(NOW + 1800))}|\?)(\s|$)"
        for width in BUDGET_WIDTHS:
            bodies, faults = [b for b in box_bodies(self.stress_texts(width), "BUILDS") if b.startswith("#")], []
            for n in range(10, 22):
                found = [b for b in bodies if b.startswith(f"#{n} ")]
                if len(found) != 1:
                    faults.append(f"{len(found)} rows for #{n}")
                    continue
                body, hold = found[0], STRESS_HOLDS[n % 4]
                faults += [f"{fact!r} cut in {body!r}" for fact in ([f"held {hold}"] if hold else []) + [f"wait {DAY}"]
                           if fact not in body]
                if body.endswith("…") or ("start" in body and not re.search(start, body)):
                    faults.append(f"an optional field cut: {body!r}")
            with self.subTest(width=width):
                self.assertEqual(faults, [])

    def test_the_waits_row_keeps_med_and_max_whole(self):
        for width in BUDGET_WIDTHS:
            with self.subTest(width=width):
                waits = [b for b in box_bodies(self.stress_texts(width), "BUILDS") if b.startswith("waits")]
                self.assertEqual(waits, [f"waits 24h · full · 123 · med {DAY} · max {DAY}"])

    def test_the_focus_caption_keeps_the_state_word_and_age_for_every_cursor(self):
        for width in BUDGET_WIDTHS:
            faults = []
            for n, state in STRESS_STATE.items():
                found = coral_box(self.rows(self.stress, width, cursor=n - 1))
                if found is None or f"{state} {DAY}" not in found[0][0]:
                    faults.append(f"{state} {DAY} not whole in {found and found[0][0]!r}")
            with self.subTest(width=width):
                self.assertEqual(faults, [])

    def test_the_focus_first_line_keeps_effort_and_role_and_its_team_whole_or_absent(self):
        for width in BUDGET_WIDTHS:
            with self.subTest(width=width):
                box, _ = coral_box(self.rows(self.stress, width, cursor=0))
                lines = [line for line in box if "effort" in line]
                self.assertEqual(len(lines), 1, box)
                self.assertIn("effort ▮▮▮▮▯ xhigh", lines[0])
                self.assertIn("role designer", lines[0])
                self.assertNotIn("…", lines[0], "the team is optional: whole or absent")

    def test_the_team_box_caption_keeps_the_loop_age(self):
        for width in BUDGET_WIDTHS:
            texts = self.stress_texts(width)
            with self.subTest(width=width):
                self.assertEqual([age for age in (DAY, "5s") if not [t for t in texts if f"● up · loop {age}" in t]], [])

    def test_the_log_caption_keeps_held(self):
        caption = "↓123 held 123 queued 123 bcast 123"
        for width in BUDGET_WIDTHS:
            with self.subTest(width=width):
                self.assertTrue([t for t in self.stress_texts(width) if caption in t], f"{caption!r} cut")

    def test_a_halted_row_keeps_its_state_loop_and_mail_whole(self):
        for width in BUDGET_WIDTHS:
            bodies = box_bodies(self.stress_texts(width), "halted")
            for parts in (("halted", f"loop off {DAY}", "✉ 123 waiting"),
                          ("down", "loop off never started", "✉ 456 waiting")):
                with self.subTest(width=width, parts=parts):
                    found = [b for b in bodies if all(p in b for p in parts)]
                    self.assertEqual(len(found), 1, bodies)
                    self.assertInOrder(found[0], *parts)

    def test_every_disk_worktree_keeps_its_size_and_shows_every_build_part_whole_largest_first_on_its_rows(self):
        expected = {"234.5G": STRESS_PARTS, "6.0G": {"target": 2.0}}
        for width in BUDGET_WIDTHS:
            bodies = box_bodies(self.stress_texts(width), "DISK")
            text = "\n".join(bodies)
            faults = [f"{size!r} cut" for size in ("456.7G", "789.0G", "234.5G", "6.0G", "largest 111.1G")
                      if size not in text]
            faults += [f"+n on a DISK row: {b!r}" for b in bodies if re.search(r"\+\d", b)]
            blocks = disk_blocks(bodies)
            sizes = sorted(size for size, _ in blocks.values())
            if sizes != sorted(expected):
                faults.append(f"worktree rows {sizes}, not {sorted(expected)}")
            for size, shown in blocks.values():
                parts = expected.get(size, {})
                whole = [f"{p} {parts[p]:.1f}G" for p in sorted(parts, key=lambda p: -parts[p])]
                if shown != whole:
                    faults.append(f"the {size} worktree's parts, whole and largest first: {shown} not {whole}")
            with self.subTest(width=width):
                self.assertEqual(faults, [], "\n".join(bodies))

    def test_the_header_keeps_its_counts_whole_and_drops_the_clock_and_lanes_whole(self):
        # With a team filter the required fields alone take 90 cells, so that case starts at 120.
        cases = [(width, None) for width in BUDGET_WIDTHS] + [(width, STRESS_TEAM) for width in BUDGET_WIDTHS[1:]]
        for width, team_filter in cases:
            header = self.texts(self.stress, width, team_filter=team_filter)[0]
            required = ["CODETEAM DECK", "1 UP", "0 HALTED", "▲ 123 ALERTS", "123 source errors",
                        f"team {team_filter}"] if team_filter else [
                        "CODETEAM DECK", "2 UP", "2 HALTED", "▲ 123 ALERTS", "123 source errors"]
            with self.subTest(width=width, team_filter=team_filter):
                self.assertEqual([fact for fact in required if fact not in header], [], header)
                self.assertNotIn("…", header, "the clock and LANES WORKING are whole or absent")


if __name__ == "__main__":
    unittest.main()
