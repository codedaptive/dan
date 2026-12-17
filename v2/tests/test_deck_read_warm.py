# codechi:test rit
"""Tests for collect/read_warm.py: a worktree's warm lock."""
from loop_support import deck_inputs
import json
import os

from dan.testing.deck import NOW
from deck_support import CollectReaderCase
from dan.deck.collect.read_warm import read_warm


class CollectTests(CollectReaderCase):
    """The collect package: each reader on fixture files. A failing source gives None or "?", never an exception."""

    def test_read_warm(self):
        rows = [
            ("no lock", None, None, {777}, None),
            ("no lock, pids unknown", None, None, None, None),
            ("a live holder is held with its elapsed time", "lock", None, {777}, {"state": "held", "elapsed_s": 100}),
            ("a dead holder", "lock", None, set(), None),
            ("unreadable holder with known pids, 900 s old", "", NOW - 900, set(), None),
            ("unreadable holder with known pids, 60 s old", "", NOW - 60, set(), None),
            ("pids unknown (ps failed): a held-format lock shows ?", "lock", None, None, {"state": "?"}),
        ]
        for i, (name, text, mtime, alive, want) in enumerate(rows):
            wt = self.root / f"wt-{i}"
            (wt / ".git").mkdir(parents=True)
            if text is not None:
                path = wt / ".git" / "codeteam-warm.lock"
                path.write_text(text if text != "lock" else json.dumps(
                    {"pid": 777, "team": "tessa", "session": None, "worktree": str(wt), "tool": "warm",
                     "since": int(NOW - 100)}))
                if mtime is not None:
                    os.utime(path, (mtime, mtime))
            with self.subTest(name):
                got = read_warm(deck_inputs(), wt, alive, NOW)
                if want is None:
                    self.assertIsNone(got)
                else:
                    self.assertEqual({k: got[k] for k in want}, want)
