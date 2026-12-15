"""Join and zit reporting and retirement when workspace removal completes or fails; join's sync warning exit."""
import io
import json
import unittest
from contextlib import ExitStack, nullcontext, redirect_stderr, redirect_stdout
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.folders import join, zit
from dan.model.errors import JjError
from dan.testing.landing_folders import folder_case
from dan.landing.folders import remove as folders_remove
from dan.landing.folders import retirement as folders_retirement
from dan.landing.folders import reviews as folders_reviews
from dan.testing.landing_jobs import isolate

ERROR = "jj workspace remove exited 1: Error: Permission denied"


class RemoveJoinedTests(unittest.TestCase):
    def setUp(self):
        self.ports = folder_case(now=lambda: "fixed-time", zone_set=lambda *args: None,
                                 security_findings=lambda tree: [], hold_security_findings=lambda *args: nullcontext(),
                                 cache_shell=lambda tree: False, raise_security_findings=Mock())
        self.team = RequestTeam(self.ports)
        self.files = self.ports.files
        for name, workspace in (("wo-a", "workspace-a"), ("wo-b", "workspace-b")):
            self.team.save_wo({"wo": name, "zone": "app", "tree": str(self.team.root / name),
                               "workspace": workspace, "joined": "earlier"})
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.output = self.stack.enter_context(redirect_stdout(io.StringIO()))
        self.errors = self.stack.enter_context(redirect_stderr(io.StringIO()))

    def assert_retired(self, name, by):
        live = self.team.wo_file(name)
        self.assertFalse(self.files.exists(live))
        retired = live.with_suffix(".retired.json")
        self.assertTrue(self.files.exists(retired))
        self.assertEqual(json.loads(self.files.read_text(retired))["removed_by"], by)

    def assert_live(self, name):
        live = self.team.wo_file(name)
        self.assertTrue(self.files.exists(live))
        self.assertFalse(self.files.exists(live.with_suffix(".retired.json")))

    def failing_remove(self, repo, workspace):
        if workspace == "workspace-b":
            raise self.removal_error

    def fake_zit_collaborators(self):
        self.stack.enter_context(patch.object(zit, "existing_zone_folder", return_value=self.team.root / "zwt"))
        self.stack.enter_context(patch.object(zit, "plain_zit_run", return_value=True))
        self.stack.enter_context(patch.object(zit, "zone_folder_paths", return_value=["app"]))
        self.ports.history.widen_folder = Mock(return_value=())
        self.ports.history.zit_lock = Mock(return_value=nullcontext())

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
                stack.enter_context(patch.object(join, "require_tool_check",
                                                 return_value={"tree": "tree", "own_diff": "a" * 64, "exit": 0}))
                stack.enter_context(patch.object(join, "carry_tool_check", return_value=None))
                self.ports.request_partners = Mock(return_value=[])
                self.ports.git = Mock(return_value=SimpleNamespace(stdout="boundary\n"))
                self.ports.join_base = Mock(return_value={})
                self.ports.not_joined = Mock(return_value=False)
                self.ports.history.zit_lock = Mock(return_value=nullcontext())
                self.ports.history.join = Mock(return_value=SimpleNamespace(
                    status=status, conflicts={}, warning=sync_warning))
                self.ports.history.remove_folder = Mock()
                exit_code = None
                try:
                    join.cmd_join(self.ports, self.team, SimpleNamespace(wo=name))
                except SystemExit as exc:
                    exit_code = exc.code
                if status == "joined":
                    self.assert_retired(name, "join")
                    retired = json.loads(self.files.read_text(self.team.wo_file(name).with_suffix(".retired.json")))
                    self.assertEqual(retired["joined"], "fixed-time")
                    self.assertIn(f"joined {name}: zone/app", self.output.getvalue().splitlines())
                else:
                    self.assert_live(name)
                    self.assertNotIn("joined", self.team.wo(name))
                self.assertEqual(self.errors.getvalue(), expected_err)
                self.assertEqual(exit_code, expected_exit)

    def test_zit_failure_reports_work_order(self):
        self.fake_zit_collaborators()
        with patch.object(self.ports.history, "remove_folder", create=True, side_effect=self.failing_remove):
            for failure in (JjError(ERROR), PermissionError(13, "Permission denied", "<tree>")):
                with self.subTest(failure=type(failure).__name__):
                    self.removal_error = failure
                    for name, workspace in (("wo-a", "workspace-a"), ("wo-b", "workspace-b"),
                                            ("wo-c", "workspace-c")):
                        self.files.remove(self.team.wo_file(name).with_suffix(".retired.json"), missing_ok=True)
                        self.team.save_wo({"wo": name, "zone": "app", "tree": str(self.team.root / name),
                                           "workspace": workspace, "joined": "earlier"})
                    self.output.seek(0)
                    self.output.truncate()
                    error = None
                    try:
                        zit.cmd_zit(self.ports, self.team, SimpleNamespace(zone="app", fresh=False))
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
        with patch.object(self.ports.history, "remove_folder", remove, create=True):
            zit.cmd_zit(self.ports, self.team, SimpleNamespace(zone="app", fresh=False))
        self.assertIn("zit app: PASS", self.output.getvalue())
        self.assertEqual(remove.call_args_list, [call(self.team.repo, "workspace-a"),
                                                 call(self.team.repo, "workspace-b")])
        self.assert_retired("wo-a", "zit")
        self.assert_retired("wo-b", "zit")


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, join, 'git', 'now')
    isolate(monkeypatch, folders_remove, 'cache_shell', 'git')
    isolate(monkeypatch, folders_retirement, 'now')
    isolate(monkeypatch, folders_reviews, 'hold_security_findings', 'now', 'security_findings')
    isolate(monkeypatch, zit, 'now')
