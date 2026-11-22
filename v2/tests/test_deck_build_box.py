"""Tests for render/_build_box.py and render/_build_rows.py: the BUILDS box. _build_rows with no width
bound (math.inf) gives the body rows (no border); each row of the builds_*_cases tables is a deck_support.case
reported on its own.
"""
import copy
import math
import re

import pytest

from deck_support import (NOW, RenderCase, WARM, box_bodies, case, colour_at, colour_of, has, hhmm, queue_class,
                          render_class, render_empty_queue, render_job, render_queue, render_runner, render_snapshot,
                          row_text, two_queue_builds)
from codeteam2.deck.render._build_box import _build_box
from codeteam2.deck.render._build_rows import _build_rows


LARGEST = {"path": "/t/alpha/wt", "part": "cargo-target", "size_gb": 12.0}


class NoLoadRunner(dict):
    """A runner whose load fields must never be read (R-16)."""

    def __getitem__(self, key):
        if key in ("load", "load_max", "load_hold"):
            raise AssertionError(f"read {key}")
        return super().__getitem__(key)

    def get(self, key, default=None):
        if key in ("load", "load_max", "load_hold"):
            raise AssertionError(f"read {key}")
        return super().get(key, default)


F_RUN, D_RUN2, D_RUN = (re.compile(rf"{ticket}\s*$") for ticket in ("f-run", "d-run2", "d-run"))
D_Q1, D_Q2, D_Q3 = (re.compile(rf"d-q{n}\s*$") for n in (1, 2, 3))


def panel(queue, warms=(), largest=()):
    return {"queues": [{"label": "codeteam", **queue}] if isinstance(queue, dict) and queue else [],
            "warms": list(warms), "largest": list(largest), "procs": {}}


def live(**fields):
    """The empty queue with a live runner: the box shows, with no job, wait or warm under it."""
    return {**render_empty_queue(), "runner": render_runner(**fields)}


def changed(queue, name, change):
    """queue with change applied to its class `name`."""
    change(queue_class(queue, name))
    return queue


def one_running(**fields):
    running = render_job("f-run", "full", "running", session="Coord-a", **fields)
    return {**render_empty_queue(), "classes": [render_class("full", 1, [running])]}


def junk_jobs():
    queue = render_queue()
    queue_class(queue, "full")["running"].insert(0, "junk")
    queue_class(queue, "dev")["queued"].insert(0, 7)
    return queue


def builds_runner_cases():
    stale = {**render_empty_queue(), "runner": render_runner(state="stale", beat_age_s=125)}
    queued = {**render_empty_queue(), "classes": [render_class(
        "full", 1, queued=[render_job("q", "full", "queued", position=1, waiting_s=30)])]}
    unknown = ((dict(used=None), "?/6"), (dict(budget=None), "3/?"), (dict(swap=None), "swap ?"))
    return [
        case("live runner budget and swap", line="budget", builds=panel(render_queue()),
             has=("budget ▕███   ▏ 3/6", "swap ▕██▌  ▏ 50%")),
        case("live runner, no load reading", builds=panel(render_queue()), lower=True, absent=("load",)),
        *(case(f"unknown {changes}", line="budget", builds=panel(live(**changes)), has=(shown,), absent=("nan",))
          for changes, shown in unknown),
        case("every runner number unknown", line="budget",
             builds=panel(live(used=None, budget=None, swap=None, swap_max=None)), has=("?/?", "swap ?"),
             absent=("nan",)),
        case("restored stale runner", line="no live runner", builds=panel({**queued, "runner": stale["runner"]}),
             has=("no live runner (last beat 2m ago)",), colours=(("no live runner", "amber"),)),
        case("restored stale runner, no numbers", builds=panel({**queued, "runner": stale["runner"]}),
             has=("no live runner",), absent=("budget",)),
        *(case(f"restored {state} runner", line="no live runner", absent=("last beat",), colours=(("no live runner", "amber"),),
               builds=panel({**queued, "runner": render_runner(state=state)})) for state in ("none", "?")),
        *(case(f"restored no teams row for a {state} active queue runner", has=("no live runner",), absent=("teams", "moot"),
               builds=panel({**queued, "runner": render_runner(state=state, teams={"moot": {"running": 8, "waiting": 3}})}))
          for state in ("stale", "none", "?")),
        case("stale runner with only a warm", builds=panel(stale, [WARM]),
             has=("warm held",), absent=("budget", "no live runner")),
        *(case(f"no teams row for a {state} runner", has=("warm held",), absent=("teams", "moot", "no live runner"),
               builds=panel(live(state=state, teams={"moot": {"running": 8, "waiting": 3}}), [WARM]))
          for state in ("stale", "none", "?")),
        *(row for runner in ("junk", None, [1, 2], 7) for row in (
            case(f"runner {runner!r}, queued rows still render", line=D_Q1,
                 builds=panel({**render_queue(), "runner": runner}), has=("#1 alpha · Coord-b",)),
            case(f"runner {runner!r} is no live runner", builds=panel({**render_queue(), "runner": runner}),
                 has=("no live runner",)))),
    ]


def builds_job_cases():
    six_hours = {**render_empty_queue(), "classes": [render_class("full", 1, n=3, median_s=120.0, max_s=600.0,
                                                                  window_h=6),
                                                     render_class("pre", 2, broken=1, window_h=6)]}
    return [
        *(case(f"counts without broken {broken}", line="running", exact="■ 3 running   ■ 3 queued",
               builds=panel(changed(render_queue(), "pre", lambda c, n=broken: c.update(broken=n))))
          for broken in (1, 0, 7)),
        case("running longest first", builds=panel(render_queue()), before=(F_RUN, D_RUN2, D_RUN)),
        case("running row", line=F_RUN, builds=panel(render_queue()),
             order=("●", "alpha · Coord-a", "10:00", "run", "cost 4.0", "f-run"), colours=(("cost 4.0", "dim"),)),
        case("running slot whose pid is gone", line=D_RUN, builds=panel(render_queue()),
             order=("●", "alpha · Coord-b", "pid gone", "1:00", "slot", "cost 1.0", "d-run"),
             colours=(("pid gone", "salmon"),)),
        case("live pid", line=F_RUN, builds=panel(render_queue()), absent=("pid gone",)),
        case("pid alive unknown", line=D_RUN, absent=("pid gone",), builds=panel(changed(
            render_queue(), "dev", lambda c: c["running"][0].update(pid_alive=None)))),
        *(case(f"cost {cost}", line=F_RUN, has=(shown,), builds=panel(one_running(
            started=NOW - 600, pid=4242, cost=cost, running_s=600, pid_alive=True)))
          for cost, shown in ((0.0, "cost 0.0"), (None, "cost ?"))),
        case("no kind", line=F_RUN, builds=panel(one_running(kind=None, running_s=60)),
             order=("alpha · Coord-a", "1:00", "?")),
        case("queued in the order given", builds=panel(render_queue()), before=(D_Q1, D_Q2, D_Q3)),
        case("queued with a hold", line=D_Q1, builds=panel(render_queue()),
             order=("#1 alpha · Coord-b", "held warm", "wait 3m", f"start {hhmm(NOW + 1800)}", "d-q1"),
             colours=(("held warm", "amber"),)),
        case("queued without a start", line=D_Q2, builds=panel(render_queue()),
             order=("#2 alpha · Orc-Alpha", "wait 1m", "start ?", "d-q2"), colours=(("wait ", "dim"),),
             absent=("held",)),
        case("queued without a position", line=D_Q3, builds=panel(render_queue()),
             order=("#? alpha · Coord-c", "wait 50s", "start ?", "d-q3")),
        case("waits per class", line=re.compile(r"waits \d+h ·"), builds=panel(render_queue()),
             has=("waits 24h · full · 3 · med 2m · max 10m",), colours=(("waits", "dim"),)),
        case("waits over a shorter window", builds=panel(six_hours),
             has=("waits 6h · full · 3 · med 2m · max 10m",), absent=("· pre ·",)),
        case("no broken row", builds=panel(render_queue()), absent=("× pre broken 1",)),
        case("warm row", line="warm held", builds=panel({}, [WARM]), order=("warm", "held", "1m", "wt2"),
             colours=(("warm", "dim"),)),
        case("no largest row", builds=panel(render_queue(), largest=[LARGEST]), absent=("largest",)),
        case("junk jobs skipped", line=F_RUN, builds=panel(junk_jobs()), order=("alpha · Coord-a", "10:00"),
             before=(D_Q1, D_Q2)),
        case("junk classes skipped", line=F_RUN, builds=panel({**render_queue(),
                                                               "classes": ["junk", None, *render_queue()["classes"]]})),
        case("no slot names", builds=render_snapshot()["builds"],
             absent=("slot0", "slot1", "slot2", "slot3", "slots")),
    ]


def builds_shown_cases():
    return [
        case("broken jobs alone", empty=True,
             builds=panel(changed(render_empty_queue(), "pre", lambda c: c.update(broken=1)))),
        case("an unreadable file alone", empty=True, builds=panel({**render_empty_queue(), "unknown": 1})),
        *(case(f"nothing active, queue {state}", empty=True, builds=panel({**render_empty_queue(), "state": state}))
          for state in ("ok", "?")),
        case("a warm alone", empty=False, builds=panel(render_empty_queue(), [WARM])),
        case("a largest row alone", empty=True, builds=panel(render_empty_queue(), largest=[LARGEST])),
        case("the old list shape", empty=True, builds=panel([{"pid": 555, "since": NOW - 30, "waiting_s": 30}])),
        case("no queue", empty=True, builds=panel(None)),
    ]


@pytest.mark.parametrize("motion", [False, True], ids=["still", "motion"])
def test_build_rows_multiple_queues(motion):
    rows = _build_rows(two_queue_builds(), math.inf, motion)
    texts = [row_text(row) for row in rows]
    assert "■ 2 running   ■ 2 queued" in texts
    alpha, beta = texts.index("codeteam"), texts.index("codeteam-jj")
    for label_index in (alpha, beta):
        assert has(colour_of(rows[label_index], texts[label_index]), "teal")
        assert has(colour_of(rows[label_index], texts[label_index]), "bold")
    assert alpha < next(i for i, text in enumerate(texts) if "alpha-run" in text)
    assert next(i for i, text in enumerate(texts) if "alpha-wait" in text) < beta
    assert beta < next(i for i, text in enumerate(texts) if "beta-run" in text)
    assert beta < next(i for i, text in enumerate(texts) if "beta-wait" in text)


@pytest.mark.parametrize("row", [row for row in builds_runner_cases() if row["name"].startswith("restored ")],
                         ids=lambda row: row["name"])
def test_restored_runner_cases(row):
    check = RenderCase()
    check.setUp()
    check.check_case(row)


class BuildsPanelTests(RenderCase):
    """The BUILDS box. _build_rows with no width bound gives the body rows (no border), before render fits them to
    the box and drops what does not fit, so its rows are checked whole here; the title and its right side come from render()
    (builds_screen_cases)."""

    def setUp(self):
        super().setUp()
        self.queue = render_queue()

    def test_each_builds_row_shows_its_facts_and_colours(self):
        self.check_cases([row for row in builds_runner_cases() if not row["name"].startswith("restored ")]
                         + builds_job_cases() + builds_shown_cases())

    def test_strip_is_running_then_queued_without_broken(self):
        strip = _build_rows(panel(self.queue), math.inf)[0]
        self.assertEqual(row_text(strip), "█" * 6)
        colours = [colour_at(strip, n) for n in range(6)]
        self.assertEqual([has(c, "green") for c in colours], [True] * 3 + [False] * 3)
        self.assertEqual([has(c, "faint") for c in colours], [False] * 3 + [True] * 3)
        self.assertFalse(any(has(c, "salmon") for c in colours))

    def test_teamslot_terminal_row_is_after_runner_and_busiest_first(self):
        queue = live(teams={"zeta": {"running": 1, "waiting": 2},
                            "tessera": {"running": 1, "waiting": 0},
                            "moot": {"running": 8, "waiting": 3},
                            "alpha": {"running": 1, "waiting": 2}})
        rows = _build_rows(panel(queue), math.inf)
        texts = [row_text(row) for row in rows]
        runner = next(i for i, text in enumerate(texts) if "budget" in text)
        self.assertEqual(texts[runner + 1], "teams  moot 8 run 3 wait  alpha 1 run 2 wait  "
                                            "zeta 1 run 2 wait  tessera 1 run 0 wait")
        self.assertWord(colour_of(rows[runner + 1], "teams"), "dim", "teams")
        box = _build_box(panel(queue), 140, False)
        self.assertIn("teams  moot 8 run 3 wait  alpha 1 run 2 wait  zeta 1 run 2 wait  tessera 1 run 0 wait",
                      "\n".join(row_text(row) for row in box))

    def test_the_swap_bar_is_salmon_only_while_the_swap_hold_is_set_and_swap_is_known(self):
        for fields, salmon in ((dict(swap_hold=True), True), (dict(swap_hold=False), False),
                               (dict(swap_hold=True, swap=None), False)):
            with self.subTest(**fields):
                rows = _build_rows(panel(live(**fields)), math.inf)
                row = rows[self.pick([(r, row_text(r), 0) for r in rows], "budget")]
                at = row_text(row).index("swap")
                self.assertEqual(any(has(colour_at(row, n), "salmon") for n in range(at, len(row_text(row)))),
                                 salmon)

    def test_a_runner_without_load_fields_renders_and_they_are_never_read(self):
        bare = {k: v for k, v in render_runner().items() if k not in ("load", "load_max", "load_hold")}
        nones = render_runner(load=None, load_max=None, load_hold=None)
        for runner in (bare, nones, NoLoadRunner(bare), NoLoadRunner(render_runner())):
            with self.subTest(runner=dict(runner)):
                queue = {**self.queue, "runner": runner}
                self.assertIn("budget", "\n".join(row_text(row) for row in _build_rows(panel(queue), math.inf)))
                snap = copy.deepcopy(self.snap)
                snap["builds"]["queues"] = [{"label": "codeteam", **queue}]
                self.assertIn("BUILDS", "\n".join(row_text(r) for r in self.r.render(snap, 120)))

    def test_env_and_command_never_reach_the_screen_at_120_or_80_columns(self):
        snap = render_snapshot()
        jobs = [job for c in snap["builds"]["queues"][0]["classes"] for job in c["running"] + c["queued"]]
        for job in jobs:
            job.update(env={"ZONE_TOKEN": "env-marker-4417"}, command="make zone-test-one DIR=cmd-marker-9021")
        for width in (120, 80):
            text = self.screen(snap, width)
            self.assertNotIn("env-marker-4417", text, width)
            self.assertNotIn("cmd-marker-9021", text, width)


class RenderBudgetUsedTests(RenderCase):
    """deck-fixes item 2: the BUILDS used budget is the nearest whole number, halves up; its gauge is a six-cell
    eighth-block bar of the unrounded value (deck-motion B2)."""

    def budget_body(self, used):
        snap = copy.deepcopy(self.snap)
        snap["builds"] = panel({**render_empty_queue(), "runner": render_runner(used=used, budget=6)})
        return next(body for body in box_bodies(self.texts(snap), "BUILDS · queue") if "budget" in body)

    def test_the_used_budget_is_rounded_halves_up_and_a_missing_one_is_a_question_mark(self):
        # 6 cells are 48 eighths: 5.00926/6 is 40, 3.5/6 is 28, 2.5/6 is 20.
        for used, shown, bar in ((5.00926, "5/6", "█████ "), (3.5, "4/6", "███▌  "), (2.5, "3/6", "██▌   "),
                                 (None, "?/6", None)):
            with self.subTest(used=used):
                body = self.budget_body(used)
                gauge = re.search(r"budget (\?|▕.{6}▏) (\S+)   swap", body)
                self.assertIsNotNone(gauge, body)
                self.assertEqual(gauge[2], shown, body)
                self.assertEqual(gauge[1], "?" if bar is None else f"▕{bar}▏", body)
