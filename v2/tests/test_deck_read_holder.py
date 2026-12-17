# codechi:test rit
"""Tests for collect/read_holder.py: a build lock's holder, read without changing the file."""
from loop_support import deck_inputs
import json
import os

from dan.testing.deck import NOW
from deck_support import DIR, CollectReaderCase, put_file
from dan.deck.collect.read_holder import read_holder


class CollectTests(CollectReaderCase):
    """The collect package: each reader on fixture files. A failing source gives None or "?", never an exception."""

    def test_read_holder(self):
        """A live pid is held, a dead one free, and a file it cannot read "?"; the file is never changed."""
        lock = json.dumps({"pid": 4242, "team": "tessa", "session": "Coord-a", "worktree": "/t/wt", "tool": "cargo",
                           "since": int(NOW - 90)})
        rows = [
            ("a live pid is held with its fields", lock, {4242},
             {"state": "held", "pid": 4242, "team": "tessa", "session": "Coord-a", "worktree": "/t/wt",
              "tool": "cargo", "since": int(NOW - 90)}),
            ("a dead pid is free", lock, set(), {"state": "free"}),
            ("empty", "", {4242}, {"state": "?"}),
            ("old format", "4242 cargo build\n", {4242}, {"state": "?"}),
            ("unreadable", DIR, {4242}, {"state": "?"}),
        ]
        for i, (name, content, alive, want) in enumerate(rows):
            path = put_file(self.root / f"holder-{i}", content)
            if content is not DIR:
                os.utime(path, (NOW - 90, NOW - 90))
                before = (path.read_bytes(), path.stat().st_mtime_ns)
            with self.subTest(name):
                got = read_holder(deck_inputs(), path, alive)
                self.assertEqual({k: got[k] for k in want}, want)
                if content is not DIR:
                    self.assertEqual((path.read_bytes(), path.stat().st_mtime_ns), before)
