#!/usr/bin/env python3
"""Unit tests for the watchdog's pass (check): the order of its parts, its team checks and landing-runner checks, the
note to a team's orchestrator, and the disk floor's landing clones and other checkouts."""

import contextlib
import io
import json
import os
from pathlib import Path
import plistlib
import runpy
import tempfile
import unittest
from unittest.mock import patch


SETUP = runpy.run_path(str(Path(__file__).with_name("conftest.py")))
LAND = "com.bob.codeteam-land.demo"
RECHECK = "com.bob.codeteam-recheck.demo"
VALIDATE = "com.bob.codeteam-validate.demo"
DOWN = ["landing queue runner not running", "recheck runner not running", "validation runner not running"]
FULL = OSError(28, "No space left on device")


def team_tree(root, manifest):
    """A running team under root/scratch-team, its loop up with a fresh heartbeat, and its land-enabled manifest."""
    v2 = root / "scratch-team" / "team" / "v2"
    v2.mkdir(parents=True)
    (v2 / "up").touch()
    (v2 / "heartbeat").touch()
    manifest.write_text(f'worktree_root = "{root / "scratch-team"}"\n[land]\nenabled = true\n')
    return v2 / "heartbeat"


class FullState:
    """The state file on a full disk: never written yet, and it cannot be written."""

    def __init__(self, folder):
        self.parent = folder

    def read_text(self):
        raise FileNotFoundError(2, "No such file or directory")

    def write_text(self, text):
        raise FULL


class RunnerProblemsTests(unittest.TestCase):
    def setUp(self):
        self.watchdog, _ = SETUP["load_watchdog"]()
        self.check, self.teams = SETUP["module"]("check"), SETUP["module"]("check_teams")

    def test_import_has_no_side_effects(self):
        _, output = SETUP["load_watchdog"]()
        self.assertEqual(output, "")

    def test_runner_problems(self):
        # Each row: launchctl print's (returncode, output) for the runners it names (others: 0, state = running).
        rows = {"all-running-has-no-problems": ({}, []),
                "waiting-recheck-is-the-only-problem": ({RECHECK: (0, "state = waiting")}, DOWN[1:2]),
                "failed-print-is-a-problem-even-if-output-says-running": ({VALIDATE: (1, "state = running")},
                                                                          DOWN[2:]),
                "all-down-in-order": ({label: (0, "state = waiting") for label in (LAND, RECHECK, VALIDATE)}, DOWN)}
        for name, (answers, problems) in rows.items():
            with self.subTest(name):
                calls = []

                def run(argv, **kwargs):
                    calls.append(argv)
                    return SETUP["done"](*answers.get(argv[-1].rsplit("/", 1)[-1], (0, "state = running")))

                self.assertEqual(self.watchdog.runner_problems("demo", run=run, uid=1234), problems)
                self.assertEqual(calls, [["launchctl", "print", f"gui/1234/{label}"]
                                         for label in (LAND, RECHECK, VALIDATE)])

    def test_check_reports_all_runner_problems_for_land_enabled_team(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.ExitStack() as stack:
            root = Path(tmp)
            heartbeat = team_tree(root, root / "demo.toml")
            state = root / "state.json"
            SETUP["pass_parts"](stack, root / "queue", [])
            with (patch.object(self.teams, "STATE", state),
                  patch("time.time", return_value=heartbeat.stat().st_mtime),
                  patch.object(self.teams, "runner_problems", return_value=DOWN),
                  patch("subprocess.run", side_effect=AssertionError("loop restarted")),
                  patch.object(self.teams, "notify") as notify,
                  patch.object(self.check, "manifests", return_value=[root / "demo.toml"]),
                  patch.object(self.teams, "manifests", return_value=[root / "demo.toml"]),
                  patch.object(self.teams, "runs_from", return_value=None),
                  patch.object(self.teams, "tell_orchestrator") as tell,
                  contextlib.redirect_stdout(io.StringIO())):
                self.watchdog.check()
            self.assertEqual([call.args[1] for call in notify.call_args_list], DOWN)
            self.assertEqual([call.args[4] for call in tell.call_args_list], DOWN)
            episodes = {"demo: landing queue", "demo: recheck runner", "demo: validation runner"}
            self.assertEqual(set(json.loads(state.read_text())), episodes | {"told"})
            self.assertEqual(set(json.loads(state.read_text())["told"]), episodes)


class CheckTests(unittest.TestCase):
    """Orc-Moot #4108, D403: on a full disk the state file cannot be written, and the pass stopped there, before the
    disk floor ran. Each part of a pass runs, in order, whichever part fails."""

    def test_each_part_runs_in_order_when_one_fails(self):
        # Each row: the part that raises (none: the state write fails), the state file is a full disk's, and the
        # failure line logged.
        rows = {"emergency-fails": (("disk_emergency", FULL), False, "disk_emergency failed: OSError: [Errno 28]"),
                "state-write-fails-on-full-disk": (None, True, "check_teams failed: OSError: [Errno 28]"),
                "floor-fails": (("sweep_disk", FULL), False, "sweep_disk failed: OSError: [Errno 28]")}
        for name, (fail, full, logged) in rows.items():
            with (self.subTest(name), tempfile.TemporaryDirectory() as tmp, contextlib.ExitStack() as stack):
                watchdog, _ = SETUP["load_watchdog"]()
                check, in_teams = SETUP["module"]("check"), SETUP["module"]("check_teams")
                ran, out, state = [], io.StringIO(), Path(tmp) / "state.json"
                SETUP["pass_parts"](stack, Path(tmp) / "queue", ran, fail)
                teams = watchdog.check_teams
                with (patch.object(check, "check_teams", side_effect=lambda: (ran.append("teams"), teams())),
                      patch.object(in_teams, "STATE", FullState(Path(tmp)) if full else state),
                      patch.object(check, "manifests", return_value=[]),
                      patch.object(in_teams, "manifests", return_value=[]),
                      contextlib.redirect_stdout(out)):
                    watchdog.check()
                self.assertEqual(ran, ["queue", "emergency", "disk", "stale", "prune", "teams"])
                self.assertIn(logged, out.getvalue())
                if not full:
                    self.assertEqual(json.loads(state.read_text()), {})


class TellOrchestratorTests(unittest.TestCase):
    """D497 (codeteam-jj #4406): a runner that exits at start was told to Bob alone; the team's orchestrator is told
    too, at most once per runner in TELL_ORC_S, though a restarting runner opens a new episode in many passes."""

    def setUp(self):
        self.watchdog, _ = SETUP["load_watchdog"]()
        self.teams = SETUP["module"]("check_teams")

    def passes(self, problem_lists, times):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            heartbeat = team_tree(root, root / "demo.toml")
            told = []
            for problems, at in zip(problem_lists, times):
                os.utime(heartbeat, (at, at))
                with (patch.object(self.teams, "STATE", root / "state.json"),
                      patch.object(self.teams, "manifests", return_value=[root / "demo.toml"]),
                      patch.object(self.teams, "runs_from", return_value=None),
                      patch.object(self.teams, "runner_problems", return_value=problems),
                      patch("time.time", return_value=at),
                      patch("subprocess.run"), patch.object(self.teams, "notify"),
                      patch.object(self.teams, "tell_orchestrator",
                                   side_effect=lambda *a: told.append((at, a[4]))),
                      contextlib.redirect_stdout(io.StringIO())):
                    self.watchdog.check_teams()
            return told

    def test_check_teams_tells_the_orchestrator(self):
        later = 1000 + 6 * 3600 + 1
        rows = {"a-flapping-runner-is-told-once-in-six-hours": (
                    [DOWN[:1], [], DOWN[:1], [], DOWN[:1]], [1000, 1300, 1600, 1900, later],
                    [(1000, DOWN[0]), (later, DOWN[0])]),
                "the-loop-heartbeat-is-not-told": ([["loop heartbeat missing"]], [1000], [])}
        for name, (problem_lists, times, told) in rows.items():
            with self.subTest(name):
                self.assertEqual(self.passes(problem_lists, times), told)

    def test_the_note_goes_through_the_teams_own_codeteam2_to_its_orchestrator(self):
        printed = "com.bob.codeteam-land.demo = {\n\tstate = spawn scheduled\n\tlast exit code = 1\n}\n"
        started = []
        self.watchdog.tell_orchestrator(Path("/x/jj"), Path("/x/jj/teams/demo.toml"), Path("/x/team-demo"), "demo",
                                        DOWN[0], run=lambda argv, **kw: SETUP["done"](stdout=printed),
                                        popen=lambda argv, **kw: started.append(argv))
        argv = started[0]
        self.assertEqual(argv[:7], ["/x/jj/v2/bin/codeteam2", "say", "/x/jj/teams/demo.toml", "general", "codeteam",
                                    "NOTE", "orc"])
        self.assertIn("spawn scheduled", argv[7])
        self.assertIn("last exit code 1", argv[7])


class LandCloneFloorTests(unittest.TestCase):
    """Orc-Tessera #4139, D409: the landing tool's own clones (tessera's land/validate/target 50 GiB, land/itest/target
    23 GiB) are swept below the 50 GiB red line when no Stage 5 or 6 run holds them; codeteam-jj's manifest, which
    lives in its own clone, is checked too."""

    def setUp(self):
        self.watchdog, _ = SETUP["load_watchdog"]()
        self.busy, self.floor = SETUP["module"]("busy_land_clones"), SETUP["module"]("sweep_disk")

    def test_manifests_adds_an_up_team_whose_manifest_lives_in_its_own_clone(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            teams, devlop = root / "teams", root / "devlop"
            teams.mkdir()
            (teams / "a.toml").write_text("")
            for name in ("a", "jj"):
                (devlop / f"team-{name}" / "team" / "v2").mkdir(parents=True)
                (devlop / f"team-{name}" / "team" / "v2" / "up").touch()
            own = devlop / "team-jj" / "design" / "jj" / "teams"
            own.mkdir(parents=True)
            for name in ("aimodel", "jj"):          # jj's clone holds every team's manifest
                (own / f"{name}.toml").write_text("")
            (devlop / "team-down" / "design" / "down" / "teams").mkdir(parents=True)
            (devlop / "team-down" / "design" / "down" / "teams" / "down.toml").write_text("")
            self.assertEqual(self.watchdog.manifests(teams, devlop), [teams / "a.toml", own / "jj.toml"])

    def test_land_clones_follow_the_validation_tier(self):
        root = Path("/t")
        itest = {"itest": root / "land" / "itest"}
        rows = {"no-land-table": ({}, {}),
                "land-enabled-local-validate": ({"enabled": True}, {**itest, "validate": root / "land" / "validate"}),
                "alphallm-validates-elsewhere": ({"alphallm": {"host": "alphaLLM", "path": "~/x"}}, itest),
                "local-validate-path": ({"validate": {"local": True, "path": "/v"}}, {**itest, "validate": Path("/v")}),
                "validate-on-another-host": ({"validate": {"host": "box", "path": "/v"}}, itest)}
        for name, (land, clones) in rows.items():
            with self.subTest(name):
                self.assertEqual(self.watchdog.land_clones({"land": land} if land else {}, root), clones)

    def test_busy_land_clones_are_the_live_stage_5_and_6_runs_by_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            stages = Path(tmp)
            rows = {"1": {"stage": "Stage 6", "name": "validation at abc", "pid": 111},
                    "2": {"stage": "Stage 5", "name": "recheck of w at M 1", "pid": 222},     # dead
                    "3": {"stage": "Stage 2", "name": "check of w", "pid": 333},              # not a clone of its own
                    "4": {"stage": "Stage 5", "name": "recheck of v at M 2", "pid": 444}}     # command unreadable
            for name, row in rows.items():
                (stages / f"{name}.json").write_text(json.dumps(row))
            (stages / "5.json").write_text("{")
            commands = {111: "python3 /x/codeteam-land /m/teams/t.toml validate-run\n", 444: None}
            with patch.object(self.busy, "alive", side_effect=lambda pid: pid != 222):
                busy = self.watchdog.busy_land_clones(stages, command=commands.get)
            self.assertEqual(busy, {(os.path.realpath("/m/teams/t.toml"), "validate"), ("*", "itest")})

    def test_an_idle_land_clone_loses_its_build_output_only_below_the_red_line_and_never_while_held(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            teams, q, root = base / "teams", base / "queue", base / "team-t"
            teams.mkdir()
            q.mkdir()
            manifest = teams / "t.toml"
            manifest.write_text(f'worktree_root = "{root}"\n[land]\nenabled = true\n')
            for kind in ("itest", "validate"):
                (root / "land" / kind / "target" / "debug").mkdir(parents=True)
            stages = base / "restart" / "stages"
            stages.mkdir(parents=True)
            (stages / "9-0.json").write_text(json.dumps({"stage": "Stage 6", "name": "validation at abc", "pid": 9}))
            ran = {9: f"python3 codeteam-land {manifest} validate-run"}
            with (patch.object(self.floor, "last_active", return_value=0.0),
                  patch.object(self.busy, "alive", side_effect=lambda pid: pid in ran),
                  patch.object(self.busy, "command_of", side_effect=ran.get),
                  patch("subprocess.Popen"), patch.object(self.floor, "notify"),
                  contextlib.redirect_stdout(io.StringIO())):
                above = self.watchdog.sweep_disk(teams, q, min_gb=150, idle_s=1800, free=lambda: 100.0,
                                                 land_min_gb=53.7, devlop=base / "none")
                self.assertEqual(above, [])
                self.assertTrue((root / "land" / "itest" / "target").is_dir())
                below = self.watchdog.sweep_disk(teams, q, min_gb=150, idle_s=1800, free=lambda: 20.0,
                                                 land_min_gb=53.7, devlop=base / "none")
            self.assertEqual(len(below), 1, below)
            self.assertIn(str(root / "land" / "itest" / "target"), below[0])
            self.assertFalse((root / "land" / "itest" / "target").exists())
            self.assertTrue((root / "land" / "validate" / "target").is_dir(), "Stage 6 holds the validate clone")
            self.assertTrue((root / "land" / "itest").is_dir(), "the clone itself stays")


class RunsFromTests(unittest.TestCase):
    """creator #4155, D413: team-mortar runs codeteam-jj's loop and landing runners, so the watchdog starts its dead loop
    with that checkout's codeteam2 on that checkout's manifest, never production's, and leaves its landing clones,
    whose Stage 5 and 6 records that checkout keeps, alone."""

    def setUp(self):
        self.watchdog, _ = SETUP["load_watchdog"]()
        self.teams, self.floor = SETUP["module"]("check_teams"), SETUP["module"]("sweep_disk")

    def test_runs_from_reads_the_land_job(self):
        with tempfile.TemporaryDirectory() as tmp:
            agents, other = Path(tmp) / "agents", Path(tmp) / "jj"
            agents.mkdir()
            for stem, args in (("t", ["/py", str(other / "bin" / "codeteam-land"), str(other / "teams" / "t.toml"),
                                      "queue-run"]),
                               ("own", ["/py", str(SETUP["SCRIPT"].parent / "codeteam-land"), "/x/teams/t.toml",
                                        "queue-run"])):
                (agents / f"com.bob.codeteam-land.{stem}.plist").write_bytes(plistlib.dumps({"ProgramArguments": args}))
            (agents / "com.bob.codeteam-land.bad.plist").write_text("not a plist")
            rows = {"another-checkouts-tool": ("t", (other, other / "teams" / "t.toml")),
                    "no-land-job": ("none", None), "unreadable-plist": ("bad", None),
                    "this-checkouts-own-tool": ("own", None)}
            for name, (stem, found) in rows.items():
                with self.subTest(name):
                    self.assertEqual(self.watchdog.runs_from(stem, agents), found)

    def test_a_dead_loop_starts_with_the_checkout_its_runners_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root, other = base / "team-t", base / "jj"
            (root / "team" / "v2").mkdir(parents=True)
            (root / "team" / "v2" / "up").touch()
            (base / "teams").mkdir()
            prod = base / "teams" / "t.toml"
            prod.write_text(f'worktree_root = "{root}"\n')
            (other / "teams").mkdir(parents=True)
            theirs = other / "teams" / "t.toml"
            theirs.write_text(f'worktree_root = "{root}"\n')
            ran = []
            for elsewhere, want in ((None, [str(SETUP["SCRIPT"].parent.parent / "v2" / "bin" / "codeteam2"),
                                            "ensure-loop", str(prod)]),
                                    ((other, theirs), [str(other / "v2" / "bin" / "codeteam2"), "ensure-loop",
                                                       str(theirs)])):
                ran.clear()
                with (patch.object(self.teams, "manifests", return_value=[prod]),
                      patch.object(self.teams, "runs_from", return_value=elsewhere),
                      patch.object(self.teams, "STATE", base / "state.json"),
                      patch.object(self.teams, "notify"),
                      patch("subprocess.run", side_effect=lambda argv, **kw: ran.append(argv)),
                      contextlib.redirect_stdout(io.StringIO())):
                    self.watchdog.check_teams()
                self.assertEqual(ran, [want])

    def test_the_floor_leaves_another_checkouts_clones_and_queued_trees(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            teams, q, root, other = base / "teams", base / "queue", base / "team-t", base / "jj"
            teams.mkdir()
            q.mkdir()
            (teams / "t.toml").write_text(f'worktree_root = "{root}"\n[land]\nenabled = true\n')
            (root / "land" / "itest" / "target").mkdir(parents=True)
            for wo in ("busy", "idle"):
                (root / "wo" / "A" / wo / "target").mkdir(parents=True)
                (root / "wo" / "A" / wo / ".git").write_text("gitdir: x\n")
            (other / "run" / "queue").mkdir(parents=True)
            (other / "run" / "queue" / "1.json").write_text(json.dumps({"state": "running",
                                                                        "worktree": str(root / "wo" / "A" / "busy")}))
            with (patch.object(self.floor, "runs_from", return_value=(other, other / "teams" / "t.toml")),
                  patch.object(self.floor, "last_active", return_value=0.0),
                  patch("subprocess.Popen"), patch.object(self.floor, "notify"),
                  contextlib.redirect_stdout(io.StringIO())):
                done = self.watchdog.sweep_disk(teams, q, min_gb=150, idle_s=1800, free=lambda: 20.0,
                                                land_min_gb=53.7, devlop=base / "none")
            self.assertEqual(len(done), 1, done)
            self.assertIn(str(root / "wo" / "A" / "idle" / "target"), done[0])
            self.assertTrue((root / "wo" / "A" / "busy" / "target").is_dir(), "a build in the other checkout's queue")
            self.assertTrue((root / "land" / "itest" / "target").is_dir(), "the other checkout's landing clone")


if __name__ == "__main__":
    unittest.main()
