# codechi:test rit
"""Tests for collect/transcript_path.py: where a session's transcript is."""
from loop_support import deck_inputs
from pathlib import Path

from deck_support import CollectReaderCase, put_file
from dan.deck.collect.transcript_path import transcript_path


class CollectTests(CollectReaderCase):
    """The collect package: each reader on fixture files. A failing source gives None or "?", never an exception."""

    def test_transcript_path(self):
        """The recorded file when it is the session's transcript, else the projects folders; never writes rec."""
        rows = [
            ("the recorded file is the session transcript", ["elsewhere/s1.jsonl"],
             {"sid": "s1", "transcript": "elsewhere/s1.jsonl"}, "elsewhere/s1.jsonl"),
            ("a recorded file named for another session", ["elsewhere/other.jsonl", "projects/proj/s1.jsonl"],
             {"sid": "s1", "transcript": "elsewhere/other.jsonl"}, "projects/proj/s1.jsonl"),
            ("the projects folders", ["projects/proj/s1.jsonl"], {"sid": "s1"}, "projects/proj/s1.jsonl"),
            ("no transcript", [], {"sid": "s9"}, None),
        ]
        for i, (name, files, rec, want) in enumerate(rows):
            root = self.root / f"row-{i}"
            for rel in files:
                put_file(root / rel, "{}\n")
            if "transcript" in rec:
                rec = {**rec, "transcript": str(root / rec["transcript"])}
            given = dict(rec)
            with self.subTest(name):
                got = transcript_path(deck_inputs(), rec, root / "projects")
                self.assertEqual(got and Path(got), want and root / want)
                self.assertEqual(rec, given)
