"""Tests for collect/tail_records.py: the whole records in the last bytes of a jsonl file."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from deck_support import CollectReaderCase  # noqa: E402
from codeteam2.deck.collect.tail_records import tail_records  # noqa: E402


class CollectTests(CollectReaderCase):
    """The collect package: each reader on fixture files. A failing source gives None or "?", never an exception."""

    def test_tail_records(self):
        path = self.root / "log.jsonl"
        lines = [json.dumps({"i": i, "pad": "x" * 40}) for i in range(10)]
        path.write_text("\n".join(lines) + "\n")
        with self.subTest("the partial first line is dropped"):
            # A window that starts 5 bytes before the start of record 7: the cut record 6 is dropped.
            window = sum(len(x) + 1 for x in lines[7:]) + 5
            self.assertEqual([r["i"] for r in tail_records(path, nbytes=window)], [7, 8, 9])
        with self.subTest("unreadable"):
            self.assertEqual(tail_records(self.root / "missing.jsonl"), [])


if __name__ == "__main__":
    unittest.main()
