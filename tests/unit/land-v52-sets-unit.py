#!/opt/homebrew/bin/python3 -u
"""Unit contracts for zone and compile checks, repository integration steps, landing-set entries and the set
landing of a queued entry."""
import importlib
import io
import json
import os
import tempfile
import unittest
from contextlib import ExitStack, nullcontext, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import ANY, MagicMock, Mock, call, mock_open, patch

setup = importlib.import_module("land-v55-setup")

# Restart markers and stage admissions live beside the queue; keep them out of the checkout.
os.environ["CODETEAM_QUEUE_DIR"] = str(Path(tempfile.mkdtemp(prefix="land-queue-")) / "queue")

ROOT = Path(__file__).resolve().parents[2]
cl = setup.load_entry("cl_sets_unit")

# These isolated stage fixtures represent teams that have already moved over.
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


class Checks(unittest.TestCase):
    def test_make_has_check(self):
        for row_id, code, output, expected in [
            ("success", 0, "", True),
            ("no_rule", 2, "make: No rule to make target 'check'.", False),
            ("broken_is_still_a_check", 2, "syntax error", True),
        ]:
            with self.subTest(row=row_id):
                self.assertIs(cl.make_has_check(code, output), expected)
                print(f"PASS {row_id}")

    def test_has_zone_check_manifest_or_make(self):
        self.assertEqual([cl.has_zone_check("", False), cl.has_zone_check("/pc", False),
                          cl.has_zone_check("", True)], [False, True, True])

    def test_zone_check_steps(self):
        for row_id, zones, names, check, expected in [
            ("worked_example_and_deduplication", {"A": ["a", "shared"], "B": ["b", "shared"]}, ["A", "B"], "/pc",
             [("compile A (a)", "ZONE_CHECK=1 ZONE_CHECK_CMD=/pc /zt check a"),
              ("compile A (shared)", "ZONE_CHECK=1 ZONE_CHECK_CMD=/pc /zt check shared"),
              ("compile B (b)", "ZONE_CHECK=1 ZONE_CHECK_CMD=/pc /zt check b")]),
            ("empty_command_and_missing_zone", {"A": ["a"]}, ["missing", "A"], "",
             [("compile A (a)", "ZONE_CHECK=1 ZONE_CHECK_CMD='' /zt check a")]),
            ("no_zones", {"A": ["a"]}, [], "", []),
        ]:
            with self.subTest(row=row_id):
                self.assertEqual(cl.zone_check_steps(zones, names, "/zt", check), expected)

    def test_compile_steps(self):
        zt = ROOT / "bin" / "zone-tool"
        for row_id, manifest_env, os_env, make_code, zones, expected in [
            ("manifest_selects_reached_zone", {"ZONE_CHECK_CMD": "{root}/checker"}, {}, 2, ["B"],
             [("compile B (b)", f"ZONE_CHECK=1 ZONE_CHECK_CMD=/team/checker {zt} check b"),
              ("compile B (shared)", f"ZONE_CHECK=1 ZONE_CHECK_CMD=/team/checker {zt} check shared")]),
            ("inherited_command_does_not_select_zone", None, {"ZONE_CHECK_CMD": "inherited"}, 2, ["A"],
             [("type check", "whole")]),
            ("make_check_uses_zone", None, {}, 0, ["A"],
             [("compile A (a)", f"ZONE_CHECK=1 ZONE_CHECK_CMD='' {zt} check a"),
              ("compile A (shared)", f"ZONE_CHECK=1 ZONE_CHECK_CMD='' {zt} check shared")]),
        ]:
            with self.subTest(row=row_id), patch.dict(os.environ, os_env), \
                    patch.object(cl, "run", return_value=SimpleNamespace(returncode=make_code, stderr="No rule to make target")), \
                    patch.object(cl, "default_check", return_value="whole"):
                self.assertEqual(cl.compile_steps(team({"gates": ""}, manifest_env), Path("tree"), zones), expected)

    def test_compile_steps_finish_before_the_next_process_starts(self):
        obj = team()
        steps = [("compile A (a)", "first"), ("compile B (b)", "second")]
        events = []
        first, second = Mock(returncode=1), Mock(returncode=0)
        first.communicate.side_effect = lambda: events.append("finish first") or ("bad\n",)
        second.communicate.side_effect = lambda: events.append("finish second") or ("ok\n",)

        def start(command, **kwargs):
            events.append(f"start {command}")
            return {"first": first, "second": second}[command]

        with patch.object(cl, "duplicate_rulings", return_value=[]), \
                patch.object(cl, "reach", return_value=["A", "B"]), \
                patch.object(cl, "compile_steps", return_value=steps), \
                patch.object(cl, "team_env", return_value={}), \
                patch.object(cl, "run_steps", wraps=cl.run_steps) as run, \
                patch.object(cl.subprocess, "Popen", side_effect=start), \
                patch.object(cl.time, "time", side_effect=[10, 13, 20, 24]), \
                redirect_stdout(io.StringIO()) as output:
            with self.assertRaises(SystemExit) as exit_:
                cl.check_integration(obj, {"tree": "tree", "files": ["a/x.py"]}, False)
        self.assertEqual(exit_.exception.code, 3)
        self.assertEqual(events, ["start first", "finish first", "start second", "finish second"])
        self.assertEqual(output.getvalue(), "FAIL compile A (a) (3 s)\n  | bad\nPASS compile B (b) (4 s)\n")
        run.assert_called_once_with("tree", steps, {}, concurrent=False, on_result=ANY)

    def test_check_integration_compiles_reached_zones_then_units_without_integration_steps(self):
        obj = team()
        rec = {"tree": "tree", "files": ["a/x.py"]}
        with patch.object(cl, "duplicate_rulings", return_value=[]), \
                patch.object(cl, "reach", return_value=["B", "A"]), \
                patch.object(cl, "compile_steps", return_value=[]) as compile_, \
                patch.object(cl, "zone_tests", return_value=[('tests A', 'run A')]) as zone, \
                patch.object(cl, "repo_integration_steps", return_value=[('integration tests (tests/integration)', 'run repo')], create=True) as repo, \
                patch.object(cl, "repo_test_steps", return_value=[('unit tests (tests/unit)', 'run units')], create=True), \
                patch.object(cl, "team_env", side_effect=lambda t, group: {"CODETEAM_TEST_GROUP": group}), \
                patch.object(cl, "run_steps", return_value=(True, [])) as run:
            self.assertEqual(cl.check_integration(obj, rec, False), ["B", "A"])
        compile_.assert_called_once_with(obj, "tree", ["B", "A"])
        zone.assert_not_called()
        repo.assert_not_called()
        self.assertEqual(run.call_args_list, [
            call("tree", [], {"CODETEAM_TEST_GROUP": "integration"}, concurrent=False, on_result=ANY),
            call("tree", [('unit tests (tests/unit)', 'run units')], {"CODETEAM_TEST_GROUP": "unit"}, concurrent=True, on_result=ANY),
        ])


class Sets(unittest.TestCase):
    def test_queue_entry(self):
        one = {"wos": ["one"], "wo": "one", "tip": "t1", "base": "base", "zones": ["A", "B"],
               "queued": "now", "state": "waiting", "review": "pending"}
        cases = [
            ("no_members", {}, one),
            ("one_member", {"members": [("one", "t1")]}, one),
            ("set", {"members": [("one", "t1"), ("two", "t2")]},
             {"wos": ["one", "two"], "wo": "one", "tip": "t1", "tips": [["one", "t1"], ["two", "t2"]],
              "base": "base", "zones": ["A", "B"], "queued": "now", "state": "waiting", "review": "pending"}),
            ("files_owe_integration", {"files": ["src/a.py"]},
             {**one, "integration": "owed", "files": ["src/a.py"]}),
        ]
        for row_id, kwargs, expected in cases:
            with self.subTest(row=row_id):
                self.assertEqual(cl.queue_entry("one", "t1", "base", ["B", "A"], "now", **kwargs), expected)
                print(f"PASS {row_id}")

    def test_entry_members_both_shapes(self):
        self.assertEqual(cl.entry_members({"wo": "one", "tip": "t1"}), [("one", "t1")])
        self.assertEqual(cl.entry_members({"tips": [["one", "t1"], ["two", "t2"]]}), [("one", "t1"), ("two", "t2")])

    def test_merge_chain(self):
        cases = [
            ("all", [("one", "t1"), ("two", "t2")], [("m1", []), ("m2", [])],
             ([("one", "m1"), ("two", "m2")], [], None)),
            ("conflict", [("one", "t1"), ("two", "t2"), ("three", "t3")],
             [("m1", []), (None, ["b/file"])], ([], ["b/file"], "two")),
        ]
        for row_id, members, replies, expected in cases:
            with self.subTest(row=row_id):
                merge = Mock(side_effect=replies)
                self.assertEqual(cl.merge_chain("old", members, merge), expected)
                self.assertEqual(merge.call_args_list, [call("old", "one", "t1"), call("m1", "two", "t2")])
                print(f"PASS {row_id}")

    def test_units_to_rerun_unique_in_member_order(self):
        self.assertEqual(cl.units_to_rerun({"A": ["a"], "B": ["b"]},
            [("B", ["b/x"]), ("A", ["a/x"]), ("B", ["b/y"]), ("A", ["else/x"])]), ["B", "A"])

    def test_recheck_one_after_landing_receives_all_members_once(self):
        obj = team()
        row = {"time": "then", "M": "m2", "wo": "one", "set": ["one", "two"], "overlapping": [], "zones": ["A"]}
        records = {"one": {"wo": "one", "zone": "A", "fixes": ["f1"]},
                   "two": {"wo": "two", "zone": "B", "fixes": ["f2"]}}
        with patch.object(cl, "itest_lock", return_value=nullcontext(), create=True), \
                patch.object(cl, "itest_checkout", return_value=Path("tree")), \
                patch.object(cl, "recheck_steps", return_value=([], [])), \
                patch.object(cl, "team_env", return_value={}), patch.object(cl, "step_results", return_value=[]), \
                patch.object(cl, "landed_rec", side_effect=lambda t, w: records[w]), \
                patch.object(cl, "apply_recheck_findings"), patch.object(cl, "Lock"), \
                patch.object(cl, "read_recheck", return_value=[row]), patch.object(cl, "_mark_recheck_done_unlocked"), \
                patch.object(cl, "after_landing") as after:
            cl.recheck_one(obj, [row])
        after.assert_called_once_with(obj, [{"wo": "one", "zone": "A"}, {"wo": "two", "zone": "B"}])


class StoppedLand(unittest.TestCase):
    """An interrupted concurrent run stops the process group of each step still running."""

    def test_an_interrupted_concurrent_run_stops_each_running_steps_process_group(self):
        running, ended = Mock(pid=101), Mock(pid=102)
        running.poll.return_value, ended.poll.return_value = None, 0
        with patch.object(cl.os, "killpg") as killpg:
            cl.stop_steps([("a", 0.0, running), ("b", 0.0, ended)])
        killpg.assert_called_once_with(101, cl.signal.SIGTERM)


class LandingSet(unittest.TestCase):
    def setUp(self):
        self.obj = team()
        self.records = {"one": {"wo": "one", "zone": "A", "tree": "tree1", "branch": "b1", "reach": [], "queued": "now"},
                        "two": {"wo": "two", "zone": "B", "tree": "tree2", "branch": "b2", "reach": [], "queued": "now"}}
        self.obj.wo.side_effect = lambda w: self.records[w]
        self.p = MagicMock()
        self.p.read_text.return_value = json.dumps({"wos": ["one", "two"], "wo": "one", "tip": "t1",
            "tips": [["one", "t1"], ["two", "t2"]], "base": "base", "zones": ["A", "B"], "review": "land"})

    def run_entry(self, conflict=False, overlap=False):
        def fake_git(repo, *args, **kwargs):
            if args[0] == "merge-tree":
                if conflict and args[-1] == "t2":
                    return SimpleNamespace(returncode=1, stdout="tree\nb/file\n\nconflict", stderr="")
                return SimpleNamespace(returncode=0, stdout="tree\n", stderr="")
            if args[0] == "commit-tree":
                return SimpleNamespace(returncode=0, stdout="m1\n" if "t1" in args else "m2\n", stderr="")
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        with ExitStack() as stack:
            stack.enter_context(patch.object(cl, "integration_holders", return_value=[]))
            stack.enter_context(patch.object(cl, "out", side_effect=lambda repo, *args: "old" if args[0] == "rev-parse" else "log"))
            git = stack.enter_context(patch.object(cl, "git", side_effect=fake_git))
            move = stack.enter_context(patch.object(cl, "move_landing", return_value=True))
            stack.enter_context(patch.object(cl, "cleanup_landing"))
            stack.enter_context(patch.object(cl, "intervening_landings", return_value=[("prior", ["a/x"])] if overlap else []))
            stack.enter_context(patch.object(cl, "docs_pass"))
            after = stack.enter_context(patch.object(cl, "after_landing"))
            files = stack.enter_context(patch("builtins.open", mock_open()))
            result = cl.land_entry(self.obj, self.p)
        return result, git, move, after, files

    def test_set_moves_once_updates_each_landed_ref_and_reviews_once(self):
        result, git, move, after, _ = self.run_entry()
        self.assertEqual(result, 0)
        move.assert_called_once_with(self.obj, "m2", "old")
        self.assertIn(call(self.obj.repo, "update-ref", "refs/landed/one", "t1"), git.call_args_list)
        self.assertIn(call(self.obj.repo, "update-ref", "refs/landed/two", "t2"), git.call_args_list)
        self.assertEqual(self.records["one"]["landed_commit"], "m1")
        self.assertEqual(self.records["two"]["landed_commit"], "m2")
        after.assert_called_once()
        self.assertEqual([r["wo"] for r in after.call_args.args[1]], ["one", "two"])

    def test_set_overlap_writes_one_recheck_row_for_all(self):
        result, _, _, after, files = self.run_entry(overlap=True)
        self.assertEqual(result, 0)
        rows = [json.loads(c.args[0]) for c in files().write.call_args_list]
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]["M"], rows[0]["wo"], rows[0].get("set")), ("m2", "one", ["one", "two"]))
        after.assert_not_called()

    def test_conflict_notice_identifies_responsible_member_only(self):
        result, _, move, after, _ = self.run_entry(conflict=True)
        after.assert_not_called()
        self.assertEqual(self.obj.notify.call_count, 2)
        self.assertEqual(self.obj.log.call_args.args[0]["wos"], ["one", "two"])
        self.assertEqual(self.obj.log.call_args.args[0]["result"], "conflict")
        self.assertEqual(result, 2)
        move.assert_not_called()
        self.assertNotIn("queued", self.records["one"])
        self.assertNotIn("queued", self.records["two"])
        self.p.unlink.assert_called_once()
        notices = {c.args[0]: c.args[2] for c in self.obj.notify.call_args_list if c.args[1] == "NOTE"}
        self.assertEqual(set(notices), {"Coord-A", "Coord-B"})
        self.assertIn("b/file", notices["Coord-B"])
        self.assertNotIn("b/file", notices["Coord-A"])
        self.assertIn("two", notices["Coord-A"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
