"""Tests for collect/read_warm.py: a worktree's warm lock."""
import json
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from deck_support import NOW, CollectReaderCase  # noqa: E402
from codeteam2.deck.collect.read_warm import read_warm  # noqa: E402


class CollectTests(CollectReaderCase):
    """The collect package: each reader on fixture files. A failing source gives None or "?", never an exception."""

    def test_read_warm(self):
        rows = [
            ("no lock", None, None, {777}, None),
            ("a live holder is held with its elapsed time", "lock", None, {777}, {"state": "held", "elapsed_s": 100}),
            ("a dead holder", "lock", None, set(), None),
            ("empty and older than 840 seconds", "", NOW - 900, set(), None),
            ("empty and newer than 840 seconds", "", NOW - 60, set(), {"state": "?"}),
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
                got = read_warm(wt, alive, NOW)
                if want is None:
                    self.assertIsNone(got)
                else:
                    self.assertEqual({k: got[k] for k in want}, want)


if __name__ == "__main__":
    unittest.main()
