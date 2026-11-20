#!/usr/bin/env python3
"""A set member's walls apply to its own unlanded commits, not those it carries."""
import contextlib
import importlib.machinery
import importlib.util
import io
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_member_files", str(ROOT / "bin" / "codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", stderr="", returncode=0)):
    loader.exec_module(cl)


class MemberFiles(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        manifest = root / "team.toml"
        manifest.write_text(f'repo = "{root / "repo"}"\nworktree_root = "{root / "team"}"\n'
                            '[[lanes]]\nname = "tooling"\npath = "tooling"\n')
        self.team = cl.Team(manifest)
        self.rec = {"wo": "T", "zone": "tooling", "tree": str(root)}
        self.enterContext(patch.object(cl, "out", side_effect=lambda tree, *args: "head" if args == ("rev-parse", "HEAD") else ""))
        self.enterContext(patch.object(cl, "zone_docs", return_value=[]))
        self.enterContext(patch.object(cl, "guard_walls", return_value=None))
        self.enterContext(patch.object(cl, "review_range", return_value=["c2", "c1"]))
        self.enterContext(patch.object(cl, "review_files", side_effect=lambda team, commits: [
            f for commit in commits for f in {"c1": ["tooling/own.py"], "c2": ["orc/packager.py"]}[commit]]))

    def check(self, files, foreign):
        err = io.StringIO()
        with patch.object(cl, "work_order_files", return_value=files), \
                patch.object(cl, "foreign_commits", return_value=foreign, create=True), \
                contextlib.redirect_stderr(err):
            try:
                return cl.check_work_order(self.team, self.rec)
            except SystemExit:
                return err.getvalue()

    def test_all_foreign_fast_forward_has_no_member_files(self):
        self.assertEqual(self.check(["orc/packager.py"], ["c2", "c1"]), [])

    def test_only_own_commit_files_are_checked_against_walls(self):
        self.assertEqual(self.check(["orc/packager.py", "tooling/own.py"], ["c2"]), ["tooling/own.py"])

    def test_without_foreign_commits_outside_file_is_refused(self):
        result = self.check(["orc/packager.py"], [])
        self.assertIsInstance(result, str)
        self.assertIn("orc/packager.py", result)
        self.assertIn("walls", result)

    def test_no_files_and_no_doc_level_still_refuses_nothing_to_land(self):
        result = self.check([], [])
        self.assertIsInstance(result, str)
        self.assertIn("nothing to land", result)


if __name__ == "__main__":
    unittest.main(verbosity=2)
