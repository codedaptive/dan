#!/usr/bin/env python3
"""Stage 2 set orchestration and cmd_land's real SIGTERM/finally/handler interface.
The harness (`cl`, `team`) is the unit file's, loaded here by path; Git and the unit runs are faked."""
import importlib.machinery
import importlib.util
import io
import json
import os
import unittest
from contextlib import ExitStack, redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import call, patch

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("land_v52_sets_unit", str(ROOT / "tests" / "unit" / "land-v52-sets.py"))
spec = importlib.util.spec_from_loader(loader.name, loader)
unit = importlib.util.module_from_spec(spec)
loader.exec_module(unit)
cl = unit.cl
team = unit.team


class StageTwoSet(unittest.TestCase):
    def setUp(self):
        self.obj = team()
        self.records = {
            "w1": {"wo": "w1", "zone": "A", "tree": "tree1", "branch": "wo/A/w1"},
            "w2": {"wo": "w2", "zone": "B", "tree": "tree2", "branch": "wo/B/w2"},
        }
        self.obj.wo.side_effect = lambda name: self.records[name]
        self.queue_file = self.obj.dir / "queue" / "20000101-000000-w1.json"
        self.args = SimpleNamespace(wo="w1", with_=["w2"], untested=False)
        self.conflict = False
        self.changed_for_second = False
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.object(cl, "entry_path", return_value=None))
        stack.enter_context(patch.object(cl, "check_work_order", side_effect=lambda t, r: ["a/x.py"] if r["wo"] == "w1" else ["b/x.py"]))
        self.current = stack.enter_context(patch.object(cl, "current_units", return_value=True))
        self.units = stack.enter_context(patch.object(cl, "test_units"))
        stack.enter_context(patch.object(cl, "changed_files", side_effect=lambda tree, base: ["a/x.py"] if tree == "tree1" else ["b/x.py"]))
        stack.enter_context(patch.object(cl, "check_integration", return_value=["A", "B"]))
        stack.enter_context(patch.object(cl, "reach", return_value=["A", "B"]))
        stack.enter_context(patch.object(cl, "queue_notices"))
        stack.enter_context(patch.object(cl, "now", return_value="now"))
        stack.enter_context(patch.object(cl.time, "strftime", return_value="20000101-000000"))
        stack.enter_context(patch.object(cl, "stage3_record", side_effect=lambda t, r, **kw: {"wo": r["wo"], "state": "land", "reviewers": {}, "seen": {}}))
        stack.enter_context(patch.object(cl, "out", side_effect=self.fake_out))
        self.git = stack.enter_context(patch.object(cl, "git", side_effect=self.fake_git))

    def fake_out(self, tree, *args):
        if args[0] == "rev-parse":
            return "BASE" if tree == self.obj.repo else {"tree1": "T1", "tree2": "T2"}[tree]
        if args == ("diff", "--name-only", "--diff-filter=U"):
            return "b/conflict.py"
        if args == ("diff", "--name-only", "T2", "HEAD") and self.changed_for_second:
            return "b/merged.py"
        return ""

    def fake_git(self, tree, *args, **kwargs):
        failed = self.conflict and args == ("merge", "--no-edit", "T2")
        return SimpleNamespace(returncode=1 if failed else 0, stdout="", stderr="")

    def test_set_queues_one_entry_with_each_members_tip_and_set(self):
        cl.cmd_land(self.obj, self.args)
        self.assertTrue(self.queue_file.is_file())
        entry = json.loads(self.queue_file.read_text())
        self.assertEqual(entry["wos"], ["w1", "w2"])
        self.assertEqual(entry["tips"], [["w1", "T1"], ["w2", "T2"]])
        self.assertEqual([r["set"] for r in self.records.values()], [["w1", "w2"], ["w1", "w2"]])
        self.assertEqual(entry["review"], "land")

    def test_second_merge_conflict_aborts_restores_branch_and_does_not_queue(self):
        self.conflict = True
        with self.assertRaises(SystemExit) as ex:
            cl.cmd_land(self.obj, self.args)
        self.assertEqual(ex.exception.code, 2)
        # check=False: when git refused to start the merge there is nothing to abort (tessera #3945, D345).
        self.assertIn(call("tree1", "merge", "--abort", check=False), self.git.call_args_list)
        tree_calls = [c for c in self.git.call_args_list if c.args[0] == "tree1"]
        self.assertEqual(tree_calls[-1], call("tree1", "checkout", "-q", "wo/A/w1"))
        self.assertFalse(self.queue_file.exists())

    def test_a_set_tests_each_members_zone_once_on_the_merged_tips_in_the_first_tree(self):
        # Bob, 2026-11-11 (Q-52, tessera #3835): never a member alone, so halves that build only together land.
        self.current.return_value = False
        cl.cmd_land(self.obj, self.args)
        self.assertEqual([(c.args[0], c.args[1]["tree"], c.args[2]) for c in self.units.call_args_list],
                         [(self.obj, "tree1", "A"), (self.obj, "tree1", "B")])

    def test_a_set_tests_other_zones_in_the_first_record_itself_never_a_copy_with_their_zone(self):
        # Orc-Moot #4053, D382: dict(first, zone=zone) was saved by stage2_steps over the first member's record.
        self.current.return_value = False
        cl.cmd_land(self.obj, self.args)
        self.assertTrue(all(c.args[1] is self.records["w1"] for c in self.units.call_args_list))
        self.assertEqual(self.records["w1"]["zone"], "A")

    def test_a_set_checks_its_merged_files_without_putting_them_in_the_first_record(self):
        with patch.object(cl, "check_integration", return_value=["A", "B"]) as check:
            cl.cmd_land(self.obj, self.args)
        self.assertIs(check.call_args.args[1], self.records["w1"])
        self.assertEqual(check.call_args.kwargs["files"], ["a/x.py"])

    def test_a_set_whose_merged_units_are_current_runs_none(self):
        cl.cmd_land(self.obj, self.args)
        self.units.assert_not_called()


class StoppedLand(unittest.TestCase):
    """SIGTERM ends a land as an exit, so its finally blocks restore the set's first tree and save every record
    (Orc-Moot #4053, D382). The checks are faked; the signal is real, sent to this process."""

    def test_sigterm_mid_check_exits_143_after_the_finally_blocks_and_restores_the_handler(self):
        import signal
        before, ran = signal.getsignal(signal.SIGTERM), []

        def stopped_mid_check(team_, a, names):
            try:
                os.kill(os.getpid(), signal.SIGTERM)
                cl.time.sleep(5)
            finally:
                ran.append("finally")

        args = SimpleNamespace(wo="one", with_=["two"], untested=False)
        with patch.object(cl, "check_and_queue", side_effect=stopped_mid_check), \
                redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit) as ex:
            cl.cmd_land(team(), args)
        self.assertEqual((ex.exception.code, ran), (143, ["finally"]))
        self.assertIn("stopped (SIGTERM)", err.getvalue())
        self.assertIs(signal.getsignal(signal.SIGTERM), before)


if __name__ == "__main__":
    unittest.main(verbosity=2)
