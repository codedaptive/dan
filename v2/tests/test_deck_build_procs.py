"""Tests for collect/build_procs.py: the build processes that name a worktree."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.deck.collect.build_procs import build_procs  # noqa: E402
from codeteam2.deck.collect.read_ps import read_ps  # noqa: E402


class CollectTests(unittest.TestCase):
    """The collect package: each reader on fixture files. A failing source gives None or "?", never an exception."""

    def test_build_procs(self):
        rows = [
            ("the worktree path and not a longer name",
             "  PID ELAPSED ARGS\n"
             " 1201 05:30 cargo build --manifest-path /a/wt/Cargo.toml\n"
             " 1202 00:10 rustc --crate-name x /a/wt2/src/lib.rs\n"
             " 1203 02:00 make -C /a/wt\n"
             " 1204 01:00 cargo test /a/wt --release\n",
             {1201: 330, 1203: 120, 1204: 60}),
            ("tail and less only name the worktree",
             "  PID ELAPSED ARGS\n"
             " 3001 13:00 tail -f /a/wt/log\n"
             " 3002 13:00 less /a/wt/x\n"
             " 3003 02:00 cargo build --manifest-path /a/wt/Cargo.toml\n"
             " 3004 02:00 make -C /a/wt\n",
             {3003: 120, 3004: 120}),
        ]
        for name, text, want in rows:
            with self.subTest(name):
                procs = build_procs(read_ps(text), "/a/wt")
                self.assertEqual({p["pid"]: p["etime_s"] for p in procs}, want)


if __name__ == "__main__":
    unittest.main()
