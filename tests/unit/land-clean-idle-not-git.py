#!/usr/bin/env python3
"""clean_idle skips a work order tree that is not a git work tree and tells the orchestrator once, and queue-run's
hourly housekeeping never ends the runner (codeteam-jj #4406, D497: wo/orc/r37-test-kinds held only .codegraph/,
`git log` failed there, out() died, and launchd restarted queue-run into the same exit for hours). A unit test
(rule 11): git, the clock and the team are fakes; the only real thing is a temp folder standing in for the tree."""
import contextlib
import importlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl", run=None)

NOT_GIT = SimpleNamespace(returncode=128, stdout="", stderr="fatal: not a git repository (or any of the parent "
                                                            "directories): .git")


class FakeTeam:
    def __init__(self, root):
        self.dir = self.root = root     # root holds no zwt/, so clean_idle's zone-folder pass finds none
        (root / "wo").mkdir()
        self.saved, self.told = [], []

    def c(self, key, default=None):
        return default

    def save_wo(self, rec):
        self.saved.append(dict(rec))
        (self.dir / "wo" / f"{rec['wo']}.json").write_text(json.dumps(rec))

    def notify(self, to, kind, text):
        self.told.append((to, kind, text))


class CleanIdleNotGitTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.team = FakeTeam(root)
        self.tree = root / "trees" / "r37-test-kinds"
        (self.tree / ".codegraph").mkdir(parents=True)
        (root / "wo" / "r37-test-kinds.json").write_text(json.dumps({"wo": "r37-test-kinds", "tree": str(self.tree)}))

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_tree_that_is_not_a_git_work_tree_is_skipped_and_told_once(self):
        with patch.object(cl, "git", return_value=NOT_GIT) as git, patch.object(cl, "now", return_value="T1"):
            cl.clean_idle(self.team)
            cl.clean_idle(self.team)
        self.assertEqual(len(self.team.told), 1, "told once, not every hour")
        to, kind, text = self.team.told[0]
        self.assertEqual((to, kind), ("orc", "NOTE"))
        self.assertIn("r37-test-kinds", text)
        self.assertIn("not a git work tree", text)
        self.assertIn("not a git repository", text)
        self.assertEqual(self.team.saved, [{"wo": "r37-test-kinds", "tree": str(self.tree), "not_a_git_tree": "T1"}])
        self.assertTrue(all(call.args[1:3] == ("log", "-1") for call in git.call_args_list),
                        "nothing but the failed log runs in that tree: no status, no make zone-clean")


class QueueMaintenanceTests(unittest.TestCase):
    def test_a_clean_idle_that_exits_does_not_end_the_runner(self):
        team = SimpleNamespace()
        err = io.StringIO()
        with patch.object(cl, "prune_queue"), patch.object(cl, "features_due_locked"), \
                patch.object(cl, "finish_ended_folders", create=True), \
                patch.object(cl, "remove_finished_v54_trees", create=True), \
                patch.object(cl, "clean_idle", side_effect=SystemExit(1)), contextlib.redirect_stderr(err):
            house, clean = cl.queue_maintenance(team, False, 0.0, 0.0)
        self.assertGreater(clean, 0.0, "the hourly clean still counts as run, so it is not retried every pass")
        self.assertIn("clean_idle: SystemExit", err.getvalue())

    def test_a_clean_idle_that_raises_does_not_end_the_runner(self):
        err = io.StringIO()
        with patch.object(cl, "prune_queue"), patch.object(cl, "features_due_locked"), \
                patch.object(cl, "finish_ended_folders", create=True), \
                patch.object(cl, "remove_finished_v54_trees", create=True), \
                patch.object(cl, "clean_idle", side_effect=OSError("disk")), contextlib.redirect_stderr(err):
            cl.queue_maintenance(SimpleNamespace(), False, 0.0, 0.0)
        self.assertIn("clean_idle: OSError: disk", err.getvalue())


if __name__ == "__main__":
    result = unittest.main(exit=False).result
    sys.exit(0 if result.wasSuccessful() else 1)
