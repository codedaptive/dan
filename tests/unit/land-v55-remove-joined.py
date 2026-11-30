"""Joined request retirement and zit reporting when workspace removal completes or fails."""
import importlib
import io
import json
import tempfile
import unittest
from contextlib import ExitStack, nullcontext, redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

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
        self.cfg = self.team.dir / "config"
        for name, workspace in (("wo-a", "workspace-a"), ("wo-b", "workspace-b")):
            self.team.save_wo({"wo": name, "zone": "app", "tree": str(self.team.root / name),
                               "workspace": workspace, "joined": "earlier"})
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.object(cl, "now", return_value="fixed-time"))
        self.output = self.stack.enter_context(redirect_stdout(io.StringIO()))
        self.stack.enter_context(redirect_stderr(io.StringIO()))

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

    def failing_remove(self, repo, workspace, *, config):
        if workspace == "workspace-b":
            raise self.removal_error

    def fake_zit_collaborators(self):
        self.stack.enter_context(patch.object(cl, "require_v55"))
        self.stack.enter_context(patch.object(cl, "existing_zone_folder", return_value=self.team.root / "zwt"))
        self.stack.enter_context(patch.object(cl, "jj_config", return_value=self.cfg))
        self.stack.enter_context(patch.object(cl, "zit_passes", return_value=True))
        self.stack.enter_context(patch.object(cl, "zone_folder_paths", return_value=["app"]))
        self.stack.enter_context(patch.object(cl.codeteam_jj, "widen_folder", return_value=(), create=True))
        self.stack.enter_context(patch.object(cl.codeteam_jj, "zit_lock", return_value=nullcontext()))
        self.stack.enter_context(patch.object(cl.codeteam_jj, "put_folder_on"))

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
                        cl.cmd_zit(self.team, SimpleNamespace(zone="app"))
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
            cl.cmd_zit(self.team, SimpleNamespace(zone="app"))
        self.assertIn("zit app: PASS", self.output.getvalue())
        self.assertEqual(remove.call_args_list, [call(self.team.repo, "workspace-a", config=self.cfg),
                                                 call(self.team.repo, "workspace-b", config=self.cfg)])
        self.assert_retired("wo-a", "zit")
        self.assert_retired("wo-b", "zit")


if __name__ == "__main__":
    unittest.main(verbosity=2)
