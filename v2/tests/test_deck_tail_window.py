"""Tests for collect/_tail_window.py: a first read drops the line the window cuts and an unreadable tail is empty,
and a transcript's tail window read through short reads gives the transcript's state, tools and trace. Both read real
files, so both are in the integration group."""
import builtins
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from conftest import integration_only  # noqa: E402
from deck_support import NOW, USER_TURN, CacheRefreshCase, append_text, write_jsonl  # noqa: E402
from codeteam2.deck.collect._tail_window import _tail_window  # noqa: E402

# Ten lines; line 7 (index 6) is text ending in a whole JSON object, so a window that cuts line 7 just before that
# object leaves a fragment that parses: only dropping the cut line keeps id 66 out of the records.
LINES = ([json.dumps({"i": i, "pad": "x" * 40}) for i in range(6)] + ['cut here {"i": 66}']
         + [json.dumps({"i": i, "pad": "x" * 40}) for i in range(7, 10)])


class TailWindowTests(unittest.TestCase):
    @integration_only
    def test_tail_window(self):
        """Each row: whether the file is gone after its stat, TAIL for the read, the records' ids, and the state
        (None: not checked)."""
        # TAIL bytes from the cut object to the end, so the byte before the window is the space inside line 7.
        cut = len('{"i": 66}\n') + sum(len(line) + 1 for line in LINES[7:])
        rows = [
            ("a first read drops the line the window cuts", False, cut, [7, 8, 9], None),
            ("an unreadable tail has no records and state ?", True, 65536, [], "?"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            for i, (name, gone, tail, ids, state) in enumerate(rows):
                path = Path(tmp) / f"t-{i}.jsonl"
                path.write_text("".join(line + "\n" for line in LINES))
                st = os.stat(path)
                if gone:
                    path.unlink()
                with self.subTest(name), patch("codeteam2.deck.collect._tail_window.TAIL", tail):
                    window = _tail_window(path, st)
                    self.assertEqual([r["i"] for r in window["records"]], ids)
                    if state is not None:
                        self.assertEqual(window["state"], state)


class CacheRefreshTests(CacheRefreshCase):
    """Several collect() calls over one Cache, `now` moved forward (NOW, NOW+2, NOW+5, NOW+6). Each source is changed
    on disk and the next refresh within its cadence must show it: state.json and ps every refresh, messages and the
    session sources every 5 s. Lane a is working in herdr; its subagent s1 has been silent for 13 minutes in wt."""

    @integration_only
    def test_tail_window_gives_the_transcript_through_short_underlying_reads(self):
        real_open, real_pread = builtins.open, os.pread
        reads = []
        transcript = self.transcript

        class ShortRaw(io.RawIOBase):
            def __init__(self, raw):
                self.raw = raw

            def readable(self):
                return True

            def seekable(self):
                return True

            def seek(self, offset, whence=0):
                return self.raw.seek(offset, whence)

            def tell(self):
                return self.raw.tell()

            def readinto(self, buf):
                reads.append("buffered")
                return self.raw.readinto(memoryview(buf)[:7])

            def close(self):
                self.raw.close()
                super().close()

        def short_open(file, mode="r", *args, **kwargs):
            if str(file) == str(transcript) and mode == "rb":
                return io.BufferedReader(ShortRaw(real_open(file, mode, buffering=0)))
            return real_open(file, mode, *args, **kwargs)

        def short_pread(fd, size, offset):
            reads.append("pread")
            return real_pread(fd, min(size, 7), offset)

        tool = {"type": "assistant", "message": {"content": [
            {"type": "tool_use", "name": "Read", "input": {"file_path": "/first"}}]}}
        write_jsonl(transcript, [USER_TURN, tool])
        self.touch(transcript, NOW - 1)
        # (state, tools, trace) after each step: a pending Read; the turn ended; rebuilt as one user turn.
        read = [{"name": "Read", "summary": "/first"}]
        want = [("in-turn", read, ["Read"]), ("ended", read, ["Read"]), ("in-turn", [], [])]
        for step in range(3):
            if step == 1:
                append_text(transcript, json.dumps({"type": "system", "subtype": "turn_duration"}) + "\n")
                self.touch(transcript, NOW + 1)
            elif step == 2:
                write_jsonl(transcript, [{**USER_TURN, "message": {"content": "rebuilt"}}])
                self.touch(transcript, NOW + 2)
            reads.clear()
            with patch("builtins.open", side_effect=short_open), patch.object(os, "pread", side_effect=short_pread):
                warm = self.row(self.refresh(NOW + 5 * step))
            self.assertTrue(reads, "the transcript window did not use a capped read")
            cache, self.cache = self.cache, self.c.Cache()
            try:
                fresh = self.row(self.refresh(NOW + 5 * step))
            finally:
                self.cache = cache
            for name, row in (("warm", warm), ("fresh", fresh)):
                with self.subTest(step=step, cache=name):
                    self.assertEqual((row["transcript_state"], row["recent"]["tools"], row["recent"]["trace"]),
                                     want[step])


if __name__ == "__main__":
    unittest.main()
