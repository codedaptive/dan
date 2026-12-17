# codechi:test rit
"""Tests for collect/git_dir.py: a worktree's git folder."""
from loop_support import deck_inputs
from pathlib import Path

from deck_support import CollectReaderCase
from dan.paths.git import git_dir


class CollectTests(CollectReaderCase):
    """git_dir on a worktree with a .git folder, a .git file and no .git."""

    def test_git_dir(self):
        rows = [("a .git folder", "dir"), ("a .git file", "file"), ("no git", None)]
        for name, kind in rows:
            wt = self.root / name.replace(" ", "-")
            wt.mkdir()
            real = self.root / "main" / ".git" / "worktrees" / wt.name
            if kind == "dir":
                (wt / ".git").mkdir()
            elif kind == "file":
                (wt / ".git").write_text(f"gitdir: {real}\n")
            with self.subTest(name):
                got = git_dir(deck_inputs().files, wt)
                if kind == "dir":
                    self.assertEqual(Path(got), wt / ".git")
                elif kind == "file":
                    # git_dir resolves symlinks (macOS temp folders live under /private/var): compare resolved paths
                    self.assertEqual(Path(got).resolve(), real.resolve())
                else:
                    self.assertIsNone(got)
