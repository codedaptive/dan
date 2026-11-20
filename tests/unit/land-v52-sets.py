#!/usr/bin/env python3
"""Contracts for the validation suite run and for landing sets driven through cmd_land."""
import importlib.machinery
import importlib.util
import io
import json
import os
import tempfile
import unittest
from contextlib import ExitStack, redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

# Restart markers and stage admissions live beside the queue; keep them out of the checkout.
os.environ["CODETEAM_QUEUE_DIR"] = str(Path(tempfile.mkdtemp(prefix="land-queue-")) / "queue")

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_sets", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader("cl_sets", loader)
cl = importlib.util.module_from_spec(spec)
with patch("subprocess.run", return_value=SimpleNamespace(stdout="")):
    loader.exec_module(cl)

# These stage fixtures represent teams that have already moved over.
cl.v54_unmoved = Mock(return_value=False)


def team(cfg=None, env=None):
    obj = Mock()
    obj.cfg = cfg or {}
    obj.m = {"env": env or {}}
    obj.c.side_effect = lambda key, default: obj.cfg.get(key, default)
    obj.zones = {"A": ["a", "shared"], "B": ["b", "shared"]}
    obj.root = Path("/team")
    obj.repo = Path("/repo")
    obj.integration = "integration"
    obj.landing = "landing"
    obj.lab = False
    obj.manifest = Path("/team.toml")
    obj.dir = Path(tempfile.mkdtemp(prefix="land-set-unit-"))
    for name in ("queue", "reviews", "wo"):
        (obj.dir / name).mkdir()
    return obj


class RepoIntegration(unittest.TestCase):
    def test_validate_suite_repo_failure_sets_exit_and_validation_environment(self):
        obj = team()
        with patch.object(cl, "compile_steps") as compile_steps, patch.object(cl, "zone_tests", return_value=[]), \
                patch.object(cl, "repo_test_steps", return_value=[("repo", "run")]) as repo, \
                patch.object(cl, "team_env", side_effect=lambda t, group: {"CODETEAM_TEST_GROUP": group}), \
                patch.object(cl, "run_steps", return_value=(False, ["FAIL repo"])) as run:
            with self.assertRaises(SystemExit) as exit_:
                cl.cmd_validate_suite(obj, None)
        self.assertEqual(exit_.exception.code, 1)
        self.assertEqual(run.call_args.args[2], {"CODETEAM_TEST_GROUP": "validation"})
        self.assertEqual(repo.call_args.args[1:4], ("tests/validation", "validation", "full"))
        compile_steps.assert_not_called()


class Sets(unittest.TestCase):
    def test_land_duplicate_refused(self):
        obj = team()
        with redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit) as ex:
            cl.cmd_land(obj, SimpleNamespace(wo="one", with_=["one"], untested=False))
        self.assertEqual(ex.exception.code, 5)
        self.assertNotIn("--with is not in branch flow", err.getvalue())

    def test_land_queued_second_member_refused(self):
        obj = team()
        queued = obj.dir / "queue" / "two.json"
        queued.write_text(json.dumps({"wo": "two", "wos": ["two"], "tip": "t"}))
        with patch.object(cl, "entry_path", side_effect=lambda t, w: queued if w == "two" else None), \
                patch.object(cl, "lane_branch_head", return_value=None), redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit) as ex:
            cl.cmd_land(obj, SimpleNamespace(wo="one", with_=["two"], untested=False))
        self.assertEqual(ex.exception.code, 5)
        self.assertIn("two is already queued", err.getvalue())

    def test_land_restores_first_branch_on_check_failure(self):
        obj = team()
        records = {"one": {"wo": "one", "zone": "A", "tree": "tree1", "branch": "wo/A/one"},
                   "two": {"wo": "two", "zone": "B", "tree": "tree2", "branch": "wo/B/two"}}
        obj.wo.side_effect = lambda w: records[w]
        args = SimpleNamespace(wo="one", with_=["two"], untested=False, feature=None, fixes=None, doc_level=None, doc=None)
        with ExitStack() as stack:
            stack.enter_context(patch.object(cl, "entry_path", return_value=None))
            stack.enter_context(patch.object(cl, "check_work_order", side_effect=[["a/x"], ["b/x"]]))
            stack.enter_context(patch.object(cl, "current_units", return_value=True))
            stack.enter_context(patch.object(cl, "out", side_effect=lambda tree, *args: "" if args[0] == "diff" else "tip"))
            git = stack.enter_context(patch.object(cl, "git", return_value=SimpleNamespace(returncode=0, stdout="", stderr="")))
            stack.enter_context(patch.object(cl, "changed_files", return_value=["a/x", "b/x"]))
            stack.enter_context(patch.object(cl, "check_integration", side_effect=SystemExit(3)))
            refuse = stack.enter_context(patch.object(cl, "refuse_request_folder"))
            v54 = stack.enter_context(patch.object(cl, "v54_orc_refusal", return_value=None))
            stack.enter_context(redirect_stderr(io.StringIO()))
            with self.assertRaises(SystemExit) as ex:
                cl.cmd_land(obj, args)
        self.assertEqual(ex.exception.code, 3)
        self.assertTrue(any(c.args[0] == "tree1" and c.args[1] == "checkout" and "wo/A/one" in c.args for c in git.call_args_list))
        self.assertEqual([c.args[0] for c in refuse.call_args_list], [records["one"], records["two"]])
        v54.assert_called_once_with(obj, ["one", "two"])


class StoppedLand(unittest.TestCase):
    """A land a live land of the same team holds is refused before any check. The two cases that send this
    process a real SIGTERM or SIGHUP are integration tests (rule 11): tests/integration/land-stopped-by-signal.py."""

    def test_a_land_of_a_member_a_live_land_holds_is_refused_before_any_check(self):
        # Orc-Tessera #4090, D394: the second land read the live set's merge in the tree; now it never reaches it.
        stages = cl.buildq_dir().parent / "restart" / "stages"
        stages.mkdir(parents=True, exist_ok=True)
        row = stages / "holder.json"
        row.write_text(json.dumps({"stage": "Stage 2", "name": "check of two", "pid": os.getppid(), "started": "t",
                                   "team": str(Path("/team.toml")), "wos": ["two"]}))
        self.addCleanup(row.unlink, missing_ok=True)
        args = SimpleNamespace(wo="one", with_=["two"], untested=False)
        with patch.object(cl, "check_and_queue") as check, redirect_stderr(io.StringIO()) as err, \
                self.assertRaises(SystemExit) as ex:
            cl.cmd_land(team(), args)
        self.assertEqual(ex.exception.code, cl.REFUSED)
        check.assert_not_called()
        self.assertIn("two: a land of it is already running", err.getvalue())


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
        stack.enter_context(patch.object(cl.subprocess, "run", side_effect=AssertionError("real subprocess in a unit test")))
        stack.enter_context(patch.object(cl.subprocess, "Popen", side_effect=AssertionError("real subprocess in a unit test")))
        stack.enter_context(patch.object(cl, "entry_path", return_value=None))
        stack.enter_context(patch.object(cl, "carried_check", return_value=None))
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
        self.refuse = stack.enter_context(patch.object(cl, "refuse_request_folder"))
        self.v54 = stack.enter_context(patch.object(cl, "v54_orc_refusal", return_value=None))

    def assert_member_checks_faked(self):
        self.assertEqual([c.args[0] for c in self.refuse.call_args_list], [self.records["w1"], self.records["w2"]])
        self.v54.assert_called_once_with(self.obj, ["w1", "w2"])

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
        self.assert_member_checks_faked()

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
        self.assert_member_checks_faked()

    def test_a_set_tests_each_members_zone_once_on_the_merged_tips_in_the_first_tree(self):
        # Bob, 2026-11-11 (Q-52, tessera #3835): never a member alone, so halves that build only together land.
        self.current.return_value = False
        cl.cmd_land(self.obj, self.args)
        self.assertEqual([(c.args[0], c.args[1]["tree"], c.args[2]) for c in self.units.call_args_list],
                         [(self.obj, "tree1", "A"), (self.obj, "tree1", "B")])
        self.assert_member_checks_faked()

    def test_a_set_tests_other_zones_in_the_first_record_itself_never_a_copy_with_their_zone(self):
        # Orc-Moot #4053, D382: dict(first, zone=zone) was saved by stage2_steps over the first member's record.
        self.current.return_value = False
        cl.cmd_land(self.obj, self.args)
        self.assertTrue(all(c.args[1] is self.records["w1"] for c in self.units.call_args_list))
        self.assertEqual(self.records["w1"]["zone"], "A")
        self.assert_member_checks_faked()

    def test_a_set_checks_its_merged_files_without_putting_them_in_the_first_record(self):
        with patch.object(cl, "check_integration", return_value=["A", "B"]) as check:
            cl.cmd_land(self.obj, self.args)
        self.assertIs(check.call_args.args[1], self.records["w1"])
        self.assertEqual(check.call_args.kwargs["files"], ["a/x.py"])
        self.assert_member_checks_faked()

    def test_a_set_whose_merged_units_are_current_runs_none(self):
        cl.cmd_land(self.obj, self.args)
        self.units.assert_not_called()
        self.assert_member_checks_faked()


if __name__ == "__main__":
    unittest.main(verbosity=2)
