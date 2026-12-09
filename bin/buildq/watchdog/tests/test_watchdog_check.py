#!/usr/bin/env python3
"""Unit tests for the watchdog's pass (check): the order of its parts, its team checks and landing-runner checks, and
the note to a team's orchestrator."""

import contextlib
import io
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import Mock, call, patch


SETUP = runpy.run_path(str(Path(__file__).with_name("conftest.py")))
sys.path.insert(0, str(SETUP["SCRIPT"].parents[1] / "share"))
from codeteam_runner_jobs import LABEL_PREFIX, OLD_LABEL_PREFIX

LAND = f"{LABEL_PREFIX}.codeteam-land.demo"
RECHECK = f"{LABEL_PREFIX}.codeteam-recheck.demo"
VALIDATE = f"{LABEL_PREFIX}.codeteam-validate.demo"
OLD_LAND = f"{OLD_LABEL_PREFIX}.codeteam-land.demo"
OLD_RECHECK = f"{OLD_LABEL_PREFIX}.codeteam-recheck.demo"
OLD_VALIDATE = f"{OLD_LABEL_PREFIX}.codeteam-validate.demo"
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
        running = (0, "state = running")
        rows = {
            "new-only": ({LAND: running, RECHECK: running, VALIDATE: running}, [],
                         [LAND, RECHECK, VALIDATE]),
            "old-only": ({OLD_LAND: running, OLD_RECHECK: running, OLD_VALIDATE: running}, [],
                         [LAND, OLD_LAND, RECHECK, OLD_RECHECK, VALIDATE, OLD_VALIDATE]),
            "both": ({LAND: running, RECHECK: running, VALIDATE: running,
                      OLD_LAND: running, OLD_RECHECK: running, OLD_VALIDATE: running}, [],
                     [LAND, RECHECK, VALIDATE]),
            "neither": ({}, DOWN, [LAND, OLD_LAND, RECHECK, OLD_RECHECK, VALIDATE, OLD_VALIDATE]),
            "new-waiting-old-running": ({LAND: running, RECHECK: (0, "state = waiting"),
                                         OLD_RECHECK: running, VALIDATE: running},
                                        ["recheck runner not running"], [LAND, RECHECK, VALIDATE]),
            "failed-print": ({LAND: running, RECHECK: running, VALIDATE: (1, "state = running")},
                             ["validation runner not running"], [LAND, RECHECK, VALIDATE, OLD_VALIDATE]),
        }
        for name, (answers, problems, labels) in rows.items():
            with self.subTest(name):
                calls = []

                def run(argv, **kwargs):
                    calls.append(argv)
                    return SETUP["done"](*answers.get(argv[-1].rsplit("/", 1)[-1], (113, "")))

                self.assertEqual(self.watchdog.runner_problems("demo", run=run, uid=1234), problems)
                self.assertEqual(calls, [["launchctl", "print", f"gui/1234/{label}"] for label in labels])

    def test_check_teams_respects_up_marker_for_placed_manifest(self):
        for name, marked in (("unmarked placed: not revived or told", False),
                             ("marked placed: revived", True)):
            with self.subTest(name), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp).resolve()
                teams, devlop = root / "teams", root / "devlop"
                teams.mkdir()
                team = devlop / "team-demo"
                manifest = team / "team/manifest/demo.toml"
                manifest.parent.mkdir(parents=True)
                manifest.write_text(f'worktree_root = "{team}"\n[land]\nenabled = true\n')
                if marked:
                    up = team / "team/v2/up"
                    up.parent.mkdir(parents=True)
                    up.touch()
                manifests = SETUP["module"]("manifests")
                with (patch.object(manifests, "TEAMS", teams), patch.object(manifests, "DEVLOP", devlop),
                      patch.object(self.teams, "runs_from", return_value=None),
                      patch.object(self.teams, "STATE", root / "state.json"),
                      patch.object(self.teams, "runner_problems", return_value=DOWN),
                      patch.object(self.teams, "notify") as notify,
                      patch.object(self.teams, "tell_orchestrator") as tell,
                      patch("time.time", return_value=1000),
                      patch("subprocess.run") as run, contextlib.redirect_stdout(io.StringIO())):
                    self.watchdog.check_teams()
                expected = [[str(SETUP["SCRIPT"].parent.parent / "v2/bin/codeteam2"), "ensure-loop", str(manifest)]] if marked else []
                self.assertEqual([call.args[0] for call in run.call_args_list], expected)
                if not marked:
                    notify.assert_not_called()
                    tell.assert_not_called()

    def test_check_teams_uses_resolved_manifest_stem_for_runner_labels(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            teams, devlop = root / "teams", root / "devlop"
            teams.mkdir()
            target = devlop / "team-jin" / "team" / "manifest" / "jin.toml"
            target.parent.mkdir(parents=True)
            heartbeat = team_tree(root, target)
            (teams / "jin-team.toml").symlink_to(target)
            jobs = []

            def print_job(run, job):
                jobs.append(job)
                return SETUP["done"](0, "state = running")

            manifests = SETUP["module"]("manifests")
            runners = SETUP["module"]("runner_problems")
            with (patch.object(manifests, "TEAMS", teams), patch.object(manifests, "DEVLOP", devlop),
                  patch.object(self.teams, "runs_from", new=Mock(return_value=None)) as runs_from,
                  patch.object(self.teams, "STATE", root / "state.json"),
                  patch.object(runners, "_print", side_effect=print_job),
                  patch.object(self.teams, "notify"), patch.object(self.teams, "tell_orchestrator"),
                  patch("time.time", return_value=heartbeat.stat().st_mtime),
                  contextlib.redirect_stdout(io.StringIO())):
                self.teams.check_teams()
            self.assertEqual(manifests.manifests(teams, devlop), [target])
            self.assertEqual(runs_from.call_args_list, [call("jin")])
            uid = os.getuid()
            self.assertEqual(jobs, [f"gui/{uid}/{LABEL_PREFIX}.codeteam-land.jin",
                                    f"gui/{uid}/{LABEL_PREFIX}.codeteam-recheck.jin",
                                    f"gui/{uid}/{LABEL_PREFIX}.codeteam-validate.jin"])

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
        # Each row: the part that raises (none: the state write fails), whether the state file is a full disk's, and
        # the tokens the pass logs. Free space reads 200 GB, so every part runs.
        rows = {"emergency-fails": (("disk_emergency", FULL), False, ("disk_emergency failed", "OSError")),
                "state-write-fails-on-full-disk": (None, True, ("check_teams failed", "OSError")),
                "floor-fails": (("sweep_disk", FULL), False, ("sweep_disk failed", "OSError"))}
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
                for token in logged:
                    self.assertIn(token, out.getvalue())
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
        new = (0, f"{LAND} = {{\n\tstate = spawn scheduled\n\tlast exit code = 1\n}}\n")
        old = (0, f"{OLD_LAND} = {{\n\tstate = waiting\n\tlast exit code = 2\n}}\n")
        rows = {
            "new-found": ({LAND: new, OLD_LAND: old}, [LAND], "spawn scheduled", "last exit code 1", "waiting"),
            "old-found": ({LAND: (113, ""), OLD_LAND: old}, [LAND, OLD_LAND], "waiting", "last exit code 2",
                          "spawn scheduled"),
        }
        for name, (answers, labels, state, exit_code, other_state) in rows.items():
            with self.subTest(name):
                started, calls = [], []

                def run(argv, **kwargs):
                    calls.append(argv)
                    return SETUP["done"](*answers.get(argv[-1].rsplit("/", 1)[-1], (113, "")))

                self.watchdog.tell_orchestrator(Path("/x/jj"), Path("/x/jj/teams/demo.toml"), Path("/x/team-demo"),
                                                "demo", DOWN[0], run=run, popen=lambda argv, **kw: started.append(argv))
                argv = started[0]
                self.assertEqual(argv[:7], ["/x/jj/v2/bin/codeteam2", "say", "/x/jj/teams/demo.toml", "general",
                                            "codeteam", "NOTE", "orc"])
                self.assertIn(state, argv[7])
                self.assertIn(exit_code, argv[7])
                self.assertNotIn(other_state, argv[7])
                self.assertEqual(calls, [["launchctl", "print", f"gui/{os.getuid()}/{label}"] for label in labels])

    def test_tell_orchestrator_expands_checkout_home(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"HOME": tmp}):
            started = []
            self.watchdog.tell_orchestrator("~/jj", Path(tmp) / "demo.toml", Path(tmp), "demo", DOWN[0],
                                            run=lambda *args, **kwargs: SETUP["done"](0, ""),
                                            popen=lambda argv, **kwargs: started.append(argv))
            self.assertEqual(started[0][0], str(Path(tmp) / "jj" / "v2" / "bin" / "codeteam2"))


if __name__ == "__main__":
    unittest.main()
