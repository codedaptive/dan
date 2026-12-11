"""Join and zit reporting and retirement when workspace removal completes or fails; join's sync warning exit."""
import importlib
import io
import json
import sys
import tempfile
import unittest
from contextlib import ExitStack, nullcontext, redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_v55_remove_joined")

ERROR = "jj workspace remove exited 1: Error: Permission denied"


class FakeTeam:
    wo_file = cl.Team.wo_file
    wo = cl.Team.wo
    save_wo = cl.Team.save_wo
    c = cl.Team.c
    cfg = {}
    v55 = True
    zones = {}

    def __init__(self, root):
        self.dir = root
        self.root = root
        self.repo = root / "repo"
        (root / "wo").mkdir()


class RemoveJoinedTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.team = FakeTeam(Path(self.temp.name))
        for name, workspace in (("wo-a", "workspace-a"), ("wo-b", "workspace-b")):
            self.team.save_wo({"wo": name, "zone": "app", "tree": str(self.team.root / name),
                               "workspace": workspace, "joined": "earlier"})
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.object(cl, "now", return_value="fixed-time"))
        self.output = self.stack.enter_context(redirect_stdout(io.StringIO()))
        self.errors = self.stack.enter_context(redirect_stderr(io.StringIO()))

    def assert_retired(self, name, by):
        live = self.team.wo_file(name)
        self.assertFalse(live.exists())
        retired = live.with_suffix(".retired.json")
        self.assertTrue(retired.exists())
        self.assertEqual(json.loads(retired.read_text())["removed_by"], by)

    def assert_live(self, name):
        live = self.team.wo_file(name)
        self.assertTrue(live.exists())
        self.assertFalse(live.with_suffix(".retired.json").exists())

    def failing_remove(self, repo, workspace):
        if workspace == "workspace-b":
            raise self.removal_error

    def fake_zit_collaborators(self):
        self.stack.enter_context(patch.object(cl, "require_v55"))
        self.stack.enter_context(patch.object(cl, "existing_zone_folder", return_value=self.team.root / "zwt"))
        self.stack.enter_context(patch.object(cl, "zit_passes", return_value=True))
        self.stack.enter_context(patch.object(cl, "zone_folder_paths", return_value=["app"]))
        self.stack.enter_context(patch.object(cl.codeteam_jj, "widen_folder", return_value=(), create=True))
        self.stack.enter_context(patch.object(cl.codeteam_jj, "zit_lock", return_value=nullcontext()))
        self.stack.enter_context(patch.object(cl.codeteam_jj, "put_folder_on"))
        self.stack.enter_context(patch.object(cl, "standing_zit_pass", return_value=None))
        self.team.log = Mock()
        self.stack.enter_context(patch.object(cl.codeteam_jj, "_git", return_value=SimpleNamespace(stdout="tip\n")))

    def test_join_sync_warning(self):
        warning = "sync failed\npermission denied"
        line = "zone folder sync failed: sync failed; permission denied\n"
        for name, status, sync_warning, expected_exit, expected_err in (
            ("join-warning", "joined", warning, 4, f"join-warning: {line}"),
            ("join-clean", "joined", None, None, ""),
            ("move-warning", "moved", warning, 3, f"move-warning: {line}"),
        ):
            with self.subTest(name=name), ExitStack() as stack:
                self.team.save_wo({"wo": name, "zone": "app", "tree": str(self.team.root / name),
                                   "workspace": name, "bookmark": "zone/app"})
                for stream in (self.output, self.errors):
                    stream.seek(0)
                    stream.truncate()
                for collaborator, value in (
                    ("require_v55", None), ("runs_ccjin", False), ("carry_receipts", None), ("uncommitted", ""),
                    ("zone_set", None), ("zone_boundary", "boundary"), ("git", SimpleNamespace(stdout="boundary\n")),
                ):
                    stack.enter_context(patch.object(cl, collaborator, return_value=value))
                stack.enter_context(patch.object(cl, "require_tool_check", create=True,
                                                 return_value={"tree": "tree", "own_diff": "a" * 64, "exit": 0}))
                stack.enter_context(patch.object(cl, "carry_tool_check", return_value=None))
                stack.enter_context(patch.object(cl, "request_partners", return_value=[]))
                stack.enter_context(patch.object(cl.codeteam_jj, "zit_lock", return_value=nullcontext()))
                stack.enter_context(patch.object(cl.codeteam_jj, "join", return_value=SimpleNamespace(
                    status=status, conflicts={}, warning=sync_warning)))
                stack.enter_context(patch.object(cl.codeteam_jj, "remove_folder", return_value=None))
                exit_code = None
                try:
                    cl.cmd_join(self.team, SimpleNamespace(wo=name))
                except SystemExit as exc:
                    exit_code = exc.code
                if status == "joined":
                    self.assert_retired(name, "join")
                    retired = json.loads(self.team.wo_file(name).with_suffix(".retired.json").read_text())
                    self.assertEqual(retired["joined"], "fixed-time")
                    self.assertIn(f"joined {name}: zone/app", self.output.getvalue().splitlines())
                else:
                    self.assert_live(name)
                    self.assertNotIn("joined", self.team.wo(name))
                self.assertEqual(self.errors.getvalue(), expected_err)
                self.assertEqual(exit_code, expected_exit)

    def test_zit_failure_reports_work_order(self):
        self.fake_zit_collaborators()
        with patch.object(cl.codeteam_jj, "remove_folder", side_effect=self.failing_remove):
            for failure in (cl.codeteam_jj.JjError(ERROR), PermissionError(13, "Permission denied", "<tree>")):
                with self.subTest(failure=type(failure).__name__):
                    self.removal_error = failure
                    for name, workspace in (("wo-a", "workspace-a"), ("wo-b", "workspace-b"),
                                            ("wo-c", "workspace-c")):
                        self.team.wo_file(name).with_suffix(".retired.json").unlink(missing_ok=True)
                        self.team.save_wo({"wo": name, "zone": "app", "tree": str(self.team.root / name),
                                           "workspace": workspace, "joined": "earlier"})
                    self.output.seek(0)
                    self.output.truncate()
                    error = None
                    try:
                        cl.cmd_zit(self.team, SimpleNamespace(zone="app", fresh=False))
                    except (Exception, SystemExit) as exc:
                        error = exc
                    self.assertIsNone(error)
                    self.assertIn(f"kept wo-b: {failure}", self.output.getvalue().splitlines())
                    self.assertIn("zit app: PASS", self.output.getvalue().splitlines())
                    self.assert_retired("wo-a", "zit")
                    self.assert_live("wo-b")
                    self.assert_retired("wo-c", "zit")

    def test_zit_pass_retires_both_records(self):
        self.fake_zit_collaborators()
        remove = Mock(return_value=None)
        with patch.object(cl.codeteam_jj, "remove_folder", remove):
            cl.cmd_zit(self.team, SimpleNamespace(zone="app", fresh=False))
        self.assertIn("zit app: PASS", self.output.getvalue())
        self.assertEqual(remove.call_args_list, [call(self.team.repo, "workspace-a"),
                                                 call(self.team.repo, "workspace-b")])
        self.assert_retired("wo-a", "zit")
        self.assert_retired("wo-b", "zit")


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
