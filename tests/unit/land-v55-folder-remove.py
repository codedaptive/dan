"""Forced request-folder retirement after workspace removal succeeds or fails."""
import importlib.machinery
import importlib.util
import io
import json
import subprocess
import tempfile
import unittest
from contextlib import ExitStack, redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_v55_folder_remove", str(ROOT / "bin" / "codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


class FakeTeam:
    wo_file = cl.Team.wo_file
    wo = cl.Team.wo
    save_wo = cl.Team.save_wo
    v55 = True

    def __init__(self, root):
        self.dir = root
        self.root = root
        self.repo = root / "repo"
        (root / "wo").mkdir()


class FolderRemoveTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.team = FakeTeam(Path(self.temp.name))
        self.cfg = self.team.dir / "config"
        self.team.save_wo({"wo": "wo-b", "zone": "app", "tree": str(self.team.root / "gone"),
                           "workspace": "workspace-b"})
        self.live = self.team.wo_file("wo-b")
        self.retired = self.live.with_suffix(".retired.json")
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.object(cl, "entry_path", return_value=None))
        self.stack.enter_context(patch.object(cl, "jj_config", return_value=self.cfg))
        self.stack.enter_context(patch.object(cl, "now", return_value="fixed-time"))
        self.errors = self.stack.enter_context(redirect_stderr(io.StringIO()))

    def test_force_success_retires_record(self):
        with patch.object(cl.codeteam_jj, "remove_folder", return_value=None) as remove:
            cl.cmd_folder_remove(self.team, SimpleNamespace(wo="wo-b", force=True))
        remove.assert_called_once_with(self.team.repo, "workspace-b", config=self.cfg)
        self.assertFalse(self.live.exists())
        self.assertTrue(self.retired.exists())
        self.assertEqual(json.loads(self.retired.read_text())["removed_by"], "folder-remove")

    def test_force_failure_reports_work_order_and_keeps_record(self):
        error = cl.codeteam_jj.JjError("jj workspace remove exited 1: Error: Permission denied")
        with patch.object(cl.codeteam_jj, "remove_folder", side_effect=error):
            with self.assertRaises(SystemExit) as caught:
                cl.cmd_folder_remove(self.team, SimpleNamespace(wo="wo-b", force=True))
        self.assertEqual(caught.exception.code, 1)
        self.assertIn("wo-b", self.errors.getvalue())
        self.assertTrue(self.live.exists())
        self.assertFalse(self.retired.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
