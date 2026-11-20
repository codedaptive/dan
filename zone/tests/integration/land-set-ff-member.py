#!/usr/bin/env python3
"""A fast-forwarded set member must not be charged for the other member's commits."""
import importlib.machinery
import importlib.util
import io
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
loader = importlib.machinery.SourceFileLoader("cl_ff_member", str(ROOT / "bin" / "codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", stderr="", returncode=0)):
    loader.exec_module(cl)


@unittest.skipUnless(os.environ.get("CODETEAM_TEST_GROUP") == "integration", "integration group only")
class FastForwardMember(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="land-ff-member-")
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "CODETEAM_"))}
        env.update(HOME=str(root), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                   GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.invalid",
                   GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.invalid")
        self.enterContext(patch.dict(os.environ, env, clear=True))
        repo = root / "repo"
        repo.mkdir()
        self.git(repo, "init", "-q")
        (repo / "base.txt").write_text("base\n")
        self.git(repo, "add", "base.txt")
        self.git(repo, "commit", "-qm", "base")
        self.git(repo, "branch", "integration")
        self.git(repo, "branch", "landing")
        hbranch = "wo/orc/r370-packager-regen"
        tbranch = "wo/tooling/agent-a3216d00ee590b48d"
        htree, ttree = root / "h", root / "t"
        self.git(repo, "worktree", "add", "-q", "-b", hbranch, str(htree), "integration")
        self.git(repo, "worktree", "add", "-q", "-b", tbranch, str(ttree), "integration")
        (htree / "orc").mkdir()
        for text in ("first\n", "second\n"):
            (htree / "orc" / "packager.py").write_text(text)
            self.git(htree, "add", "orc/packager.py")
            self.git(htree, "commit", "-qm", f"packager {text.strip()}\n\nWorktree: {hbranch}")
        self.git(ttree, "merge", "--ff-only", "-q", hbranch)
        manifest = root / "sample.toml"
        manifest.write_text(f'repo = "{repo}"\nworktree_root = "{root / "team"}"\n'
                            '[[lanes]]\nname = "orc"\npath = "orc"\n'
                            '[[lanes]]\nname = "tooling"\npath = "tooling"\n')
        self.team = cl.Team(manifest)
        self.h = {"wo": "H", "zone": "orc", "tree": str(htree), "branch": hbranch,
                  "cut": "2026-01-02T00:00:00+00:00"}
        self.t = {"wo": "T", "zone": "tooling", "tree": str(ttree), "branch": tbranch,
                  "cut": "2026-01-01T00:00:00+00:00"}
        self.team.save_wo(self.h)
        self.team.save_wo(self.t)

    @staticmethod
    def git(tree, *args):
        subprocess.run(["git", "-C", str(tree), *args], check=True, capture_output=True, text=True)

    def test_set_accepts_fast_forward_member_as_docs_only(self):
        err = io.StringIO()
        with patch.object(cl, "_refuse_unlandable_set"), patch.object(cl, "put_back_set_merge"), \
                patch.object(cl, "_prove_units"), patch.object(self.team, "notify"), redirect_stderr(err):
            try:
                members = cl.checked_members(self.team, ["H", "T"])
            except SystemExit:
                self.fail(f"set was refused: {err.getvalue()}")
        self.assertEqual([rec["wo"] for rec, kind in members], ["H", "T"])
        self.assertEqual(members[1][1], "docs-only")

    def test_owner_alone_does_not_carry_fast_forward_member(self):
        self.assertIsNone(cl.carried_check(self.team, [self.h], cl.open_records, cl.entry_path))

    def test_fast_forward_member_alone_is_refused_naming_owner(self):
        refusal = cl.carried_check(self.team, [self.t], cl.open_records, cl.entry_path)
        self.assertIsNotNone(refusal)
        self.assertIn("H", refusal)
        self.assertIn("--with", refusal)


if __name__ == "__main__":
    unittest.main(verbosity=2)
