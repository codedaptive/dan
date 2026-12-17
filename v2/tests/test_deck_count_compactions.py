# codechi:test rit
"""Tests for collect/count_compactions.py: the compactions in a transcript's tail, followed across appends."""
from loop_support import deck_inputs
import json

from deck_support import BOUNDARY, USER_TURN, CollectReaderCase, append_text
from dan.deck.collect.count_compactions import count_compactions


class CollectTests(CollectReaderCase):
    """count_compactions on transcripts written, appended to and shrunk, with and without a cache."""

    def test_count_compactions(self):
        """Each row is a series of writes and appends, read after each; an int checks the count alone."""
        user = {"type": "user", "message": {"content": "hi"}}
        filler = {"type": "user", "message": {"content": "x" * 200}}
        rows = [
            ("the boundaries of a small transcript", False, [("write", [BOUNDARY, user, BOUNDARY], (2, False))]),
            # The boundary at the top is past the last 64 KB.
            ("only the tail of a large transcript", False,
             [("write", [BOUNDARY] + [filler] * 1500 + [BOUNDARY], (1, True))]),
            ("only the boundaries appended since the last read", True,
             [("write", [BOUNDARY, USER_TURN, BOUNDARY], (2, False)), ("append", [USER_TURN, BOUNDARY, BOUNDARY], 4),
              ("append", [USER_TURN], 4)]),
            ("an unfinished last line is held back until it is completed", True,
             [("write", [BOUNDARY], 1), ("append", json.dumps(BOUNDARY)[:-1], 1), ("append", "}\n", 2)]),
            ("a shrunk file is read from the start again", True,
             [("write", [BOUNDARY, USER_TURN, BOUNDARY, USER_TURN, BOUNDARY], 3), ("write", [BOUNDARY], (1, False))]),
        ]
        for i, (name, cached, steps) in enumerate(rows):
            path = self.root / f"t-{i}.jsonl"
            cache = self.c.Cache()
            with self.subTest(name):
                for op, given, want in steps:
                    text = given if isinstance(given, str) else "".join(json.dumps(r) + "\n" for r in given)
                    if op == "write":
                        path.write_text(text)
                    else:
                        append_text(path, text)
                    got = count_compactions(deck_inputs(), path, cache) if cached else count_compactions(deck_inputs(), path)
                    self.assertEqual(got if isinstance(want, tuple) else got[0], want)
