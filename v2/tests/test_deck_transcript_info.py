"""Tests for collect/_transcript_info.py: the warm transcript window's trace, turns and turns left match the tail
oracle through appends, compaction, truncation and replacement."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import deck_support  # noqa: E402
from deck_support import (BOUNDARY, assistant, outputs, tool_result, user, user_blocks,  # noqa: E402
                          write_jsonl)
from codeteam2.deck.collect._read_new import TAIL  # noqa: E402
from codeteam2.deck.collect._transcript_info import _transcript_info  # noqa: E402
from codeteam2.deck.collect.recent_trace import recent_trace  # noqa: E402
from codeteam2.deck.collect.tail_records import tail_records  # noqa: E402
from codeteam2.deck.collect.turn_stats import turn_stats  # noqa: E402
from codeteam2.deck.collect.turns_left import turns_left  # noqa: E402


class IncrementalTurnWindowTests(unittest.TestCase):
    def test_warm_transcript_window_matches_tail_oracle_through_file_changes(self):
        from codeteam2.deck import collect

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "session.jsonl"
            cache = collect.Cache()

            def check(step):
                records = tail_records(path)
                expected_turns = turn_stats(records)
                info = _transcript_info(str(path), cache)
                with self.subTest(step=step, field="trace"):
                    self.assertEqual(info["trace"], recent_trace(records))
                with self.subTest(step=step, field="turns"):
                    self.assertEqual(info["turns"], expected_turns)
                with self.subTest(step=step, field="turns_left"):
                    self.assertEqual(turns_left(info["turns"], 200000),
                                     turns_left(expected_turns, 200000))
                return info

            def append(records):
                deck_support.append_text(path, "".join(json.dumps(record) + "\n" for record in records))

            def filler(n):
                return {"type": "system", "subtype": "turn_duration", "pad": "x" * n}
            write_jsonl(path, [user(), assistant("old", out=9, inp=1000, tools=("Old",)), filler(40000),
                               user(), assistant("shared", out=12, inp=10000, tools=("Read",))])
            self.assertEqual(check("initial")["trace"], ["Old", "Read"])

            append([assistant("shared", out=12, inp=10000, tools=("Edit",)),
                    user_blocks(tool_result()), assistant("next", out=3, inp=11000, tools=("Bash",))])
            info = check("extension with repeated message id")
            self.assertEqual(outputs(info["turns"]), [9, 15])
            self.assertEqual(info["trace"], ["Old", "Read", "Edit", "Bash"])

            append([BOUNDARY, user(), assistant("after1", out=4, inp=20000, tools=("Grep",)),
                    user(), assistant("after2", out=5, inp=30000, tools=("Write",))])
            info = check("compaction and two new turns")
            self.assertEqual(outputs(info["turns"]), [9, 15, {"compacted": True}, 4, 5])
            self.assertEqual(turns_left(info["turns"], 200000), 17)

            append([filler(30000)])
            info = check("expiration")
            self.assertGreater(path.stat().st_size, TAIL)
            self.assertEqual(info["trace"], ["Read", "Edit", "Bash", "Grep", "Write"])
            self.assertEqual(outputs(info["turns"]), [15, {"compacted": True}, 4, 5])

            before = path.stat().st_size
            write_jsonl(path, [user(), assistant("truncated", out=6, inp=40000, tools=("Read",)),
                               user(), assistant("more", out=7, inp=50000, tools=("Bash",))])
            self.assertLess(path.stat().st_size, before)
            self.assertEqual(check("truncation")["trace"], ["Read", "Bash"])

            st = path.stat()
            replacement = path.with_suffix(".replacement")
            replacement.write_text(path.read_text().replace('"Read"', '"Edit"'))
            os.utime(replacement, ns=(st.st_atime_ns, st.st_mtime_ns))
            self.assertEqual(replacement.stat().st_size, st.st_size)
            self.assertNotEqual(replacement.stat().st_ino, st.st_ino)
            replacement.replace(path)
            self.assertEqual(check("replacement inode")["trace"], ["Edit", "Bash"])

            before = path.stat().st_size
            append([filler(TAIL + 1000), user(), assistant("big1", out=8, inp=60000, tools=("Grep",)),
                    user(), assistant("big2", out=9, inp=70000, tools=("Write",))])
            self.assertGreater(path.stat().st_size - before, TAIL)
            info = check("append larger than TAIL")
            self.assertEqual(info["trace"], ["Grep", "Write"])
            self.assertEqual(outputs(info["turns"]), [8, 9])
            self.assertEqual(turns_left(info["turns"], 200000), 13)


if __name__ == "__main__":
    unittest.main()
