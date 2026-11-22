"""Tests for collect/git_dir.py: a worktree's git folder."""
from pathlib import Path

from deck_support import CollectReaderCase
from codeteam2.deck.collect.git_dir import git_dir


class CollectTests(CollectReaderCase):
    """The collect package: each reader on fixture files. A failing source gives None or "?", never an exception."""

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
                got = git_dir(wt)
                if kind == "dir":
                    self.assertEqual(Path(got), wt / ".git")
                elif kind == "file":
                    # git_dir resolves symlinks (macOS temp folders live under /private/var): compare resolved paths
                    self.assertEqual(Path(got).resolve(), real.resolve())
                else:
                    self.assertIsNone(got)
