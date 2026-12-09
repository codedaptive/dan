#!/usr/bin/env python3
"""Unit tests for the watchdog's disk floor and the teams it reads: the landing clones, the manifests, and the teams
whose runners run another checkout."""

import contextlib
import io
import json
import os
from pathlib import Path
import plistlib
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch


SETUP = runpy.run_path(str(Path(__file__).with_name("conftest.py")))
sys.path.insert(0, str(SETUP["SCRIPT"].parents[1] / "share"))
from codeteam_runner_jobs import LABEL_PREFIX, OLD_LABEL_PREFIX


class LandCloneFloorTests(unittest.TestCase):
    """Orc-Tessera #4139, D409: the landing tool's own clones (tessera's land/validate/target 50 GiB, land/itest/target
    23 GiB) are swept below the 50 GiB red line when no Stage 5 or 6 run holds them; manifests take, for
    every team, its placed copy team-<x>/team/manifest/<x>.toml, else production's teams/<x>.toml, else its clone's
    design copy; no up marker is read."""

    def setUp(self):
        self.watchdog, _ = SETUP["load_watchdog"]()
        self.busy, self.floor = SETUP["module"]("busy_land_clones"), SETUP["module"]("sweep_disk")

    def test_free_gb(self):
        for name, path, gib, expected in (("specified", Path("/scratch"), 100.0, 107.3741824),
                                          ("home", None, 100.0, 107.3741824)):
            with self.subTest(name), patch.object(SETUP["module"]("free_gb"), "disk_free_gib", return_value=gib) as helper, \
                    patch("os.statvfs", side_effect=AssertionError("statvfs fallback")):
                self.assertEqual(self.watchdog.free_gb(path), expected)
                helper.assert_called_once_with(path if path is not None else Path.home())

    def test_manifests_take_the_placed_copy_first(self):
        for index in range(8):
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp).resolve()
                teams, devlop = root / "teams", root / "devlop"
                placed = devlop / "team-jj/team/manifest/jj.toml"
                design = devlop / "team-jj/design/jj/teams/jj.toml"
                production = teams / "jj.toml"
                rows = (
                    ("placed only", [placed], [root / "devlop/team-jj/team/manifest/jj.toml"]),
                    ("design only", [design, teams / "a.toml"],
                     [root / "teams/a.toml", root / "devlop/team-jj/design/jj/teams/jj.toml"]),
                    ("teams only", [production], [root / "teams/jj.toml"]),
                    ("teams beats design", [production, design], [root / "teams/jj.toml"]),
                    ("placed beats design", [placed, design], [root / "devlop/team-jj/team/manifest/jj.toml"]),
                    ("placed beats teams", [placed, production], [root / "devlop/team-jj/team/manifest/jj.toml"]),
                    ("unmarked placed", [placed, devlop / "team-down/team/manifest/down.toml", teams / "down.toml"],
                     [root / "devlop/team-jj/team/manifest/jj.toml", root / "devlop/team-down/team/manifest/down.toml"]),
                    ("unmarked design", [devlop / "team-down/design/down/teams/down.toml"],
                     [root / "devlop/team-down/design/down/teams/down.toml"]),
                )
                name, files, expected = rows[index]
                with self.subTest(name):
                    teams.mkdir()
                    up = devlop / "team-jj/team/v2/up"
                    up.parent.mkdir(parents=True)
                    up.touch()
                    files += [devlop / "team-jj/design/jj/teams/aimodel.toml"]
                    for path in files:
                        path.parent.mkdir(parents=True, exist_ok=True)
                        path.write_text("")
                    actual = self.watchdog.manifests(teams, devlop)
                    if len(expected) > 1:
                        actual, expected = sorted(actual), sorted(expected)
                    self.assertEqual(actual, expected)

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
            with patch.object(self.busy, "pid_alive", side_effect=lambda pid: pid != 222):
                busy = self.watchdog.busy_land_clones(stages, command=commands.get)
            self.assertEqual(busy, {(os.path.realpath("/m/teams/t.toml"), "validate"), ("*", "itest")})

    def test_busy_land_clone_with_other_users_process(self):
        with tempfile.TemporaryDirectory() as tmp:
            stages = Path(tmp)
            (stages / "1.json").write_text(json.dumps({"stage": "Stage 6", "pid": 111}))
            commands = {111: "python3 /x/codeteam-land /m/teams/t.toml validate-run"}
            with patch("os.kill", side_effect=PermissionError):
                busy = self.watchdog.busy_land_clones(stages, command=commands.get)
            self.assertEqual(busy, {("/m/teams/t.toml", "validate")})

    def test_an_idle_land_clone_loses_its_build_output_only_below_the_red_line_and_never_while_held(self):
        # Each row: free GB, whether the idle itest clone's target goes, and the token logged (None: nothing printed).
        for name, free, removed, logged in (("above-land-floor", 100.0, False, None),
                                             ("below-one-third", 20.0, True, "removed")):
            with self.subTest(name), tempfile.TemporaryDirectory() as tmp:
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
                calls, out = [], io.StringIO()
                with (patch.object(self.floor, "last_active", return_value=0.0),
                      patch.object(self.busy, "pid_alive", side_effect=lambda pid: pid in ran),
                      patch.object(self.busy, "command_of", side_effect=ran.get),
                      patch("subprocess.run", side_effect=lambda argv, **kw: calls.append(argv)),
                      patch("subprocess.Popen", side_effect=lambda argv, **kw: calls.append(argv)),
                      contextlib.redirect_stdout(out)):
                    lines = self.watchdog.sweep_disk(teams, q, min_gb=150, idle_s=1800, free=lambda: free,
                                                     land_min_gb=53.7, devlop=base / "none")
                self.assertFalse([argv for argv in calls if any("herdr" in str(a) or "codeteam2" in str(a) for a in argv)])
                if logged is None:
                    self.assertEqual(out.getvalue().strip(), "")
                else:
                    self.assertIn(logged, out.getvalue())
                self.assertTrue(all(line in out.getvalue() for line in lines))
                self.assertEqual((root / "land" / "itest" / "target").exists(), not removed)
                self.assertTrue((root / "land" / "validate" / "target").is_dir())
                self.assertTrue((root / "land" / "itest").is_dir())


class RunsFromTests(unittest.TestCase):
    """creator #4155, D413: team-mortar runs codeteam-jj's loop and landing runners, so the watchdog starts its dead loop
    with that checkout's codeteam2 on that checkout's manifest, never production's, and leaves its landing clones,
    whose Stage 5 and 6 records that checkout keeps, alone."""

    def setUp(self):
        self.watchdog, _ = SETUP["load_watchdog"]()
        self.teams, self.floor = SETUP["module"]("check_teams"), SETUP["module"]("sweep_disk")

    def test_runs_from_reads_the_land_job(self):
        with tempfile.TemporaryDirectory() as tmp:
            agents, other, newer = Path(tmp) / "agents", Path(tmp) / "jj", Path(tmp) / "newer"
            agents.mkdir()
            rows = {
                "old-only": ({OLD_LABEL_PREFIX: other}, (other, other / "teams" / "t.toml")),
                "new-only": ({LABEL_PREFIX: newer}, (newer, newer / "teams" / "t.toml")),
                "home-paths": ({LABEL_PREFIX: Path("~/other")},
                               (Path(tmp) / "other", Path(tmp) / "other/teams/t.toml")),
                "both": ({OLD_LABEL_PREFIX: other, LABEL_PREFIX: newer}, (newer, newer / "teams" / "t.toml")),
                "no-land-job": ({}, None),
                "unreadable-plist": ({LABEL_PREFIX: None}, None),
                "new-unreadable-old-read": ({LABEL_PREFIX: None, OLD_LABEL_PREFIX: other}, (other, other / "teams" / "t.toml")),
                "this-checkouts-own-tool": ({LABEL_PREFIX: SETUP["SCRIPT"].parent.parent}, None),
            }
            for name, (jobs, found) in rows.items():
                with self.subTest(name), tempfile.TemporaryDirectory(dir=agents) as folder, patch.dict(os.environ, {"HOME": tmp}):
                    for prefix, checkout in jobs.items():
                        path = Path(folder) / f"{prefix}.codeteam-land.t.plist"
                        if checkout is None:
                            path.write_text("not a plist")
                        else:
                            args = ["/py", str(checkout / "bin" / "codeteam-land"),
                                    str(checkout / "teams" / "t.toml"), "queue-run"]
                            path.write_bytes(plistlib.dumps({"ProgramArguments": args}))
                    self.assertEqual(self.watchdog.runs_from("t", Path(folder)), found)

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
                  patch("subprocess.Popen"),
                  contextlib.redirect_stdout(io.StringIO())):
                done = self.watchdog.sweep_disk(teams, q, min_gb=150, idle_s=1800, free=lambda: 20.0,
                                                land_min_gb=53.7, devlop=base / "none")
            self.assertEqual(len(done), 1, done)
            self.assertIn(str(root / "wo" / "A" / "idle" / "target"), done[0])
            self.assertTrue((root / "wo" / "A" / "busy" / "target").is_dir(), "a build in the other checkout's queue")
            self.assertTrue((root / "land" / "itest" / "target").is_dir(), "the other checkout's landing clone")


if __name__ == "__main__":
    unittest.main()
