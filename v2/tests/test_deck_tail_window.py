"""Tests for collect/_tail_window.py: a transcript's tail window read through short reads matches a fresh cache."""
import builtins
import io
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from deck_support import NOW, USER_TURN, CacheRefreshCase, append_text, write_jsonl  # noqa: E402


class CacheRefreshTests(CacheRefreshCase):
    """Several collect() calls over one Cache, `now` moved forward (NOW, NOW+2, NOW+5, NOW+6). Each source is changed
    on disk and the next refresh within its cadence must show it: state.json and ps every refresh, messages and the
    session sources every 5 s. Lane a is working in herdr; its subagent s1 has been silent for 13 minutes in wt."""

    def test_tail_window_matches_fresh_cache_with_short_underlying_reads(self):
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
            with self.subTest(step=step):
                self.assertEqual(warm, fresh)


if __name__ == "__main__":
    unittest.main()
