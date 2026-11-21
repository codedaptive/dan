"""Tests for collect/read_metrics.py: a session's last status-line record."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from deck_support import NOW, CollectReaderCase, assert_same, iso, write_jsonl  # noqa: E402
from codeteam2.deck.collect.read_metrics import read_metrics  # noqa: E402


class CollectTests(CollectReaderCase):
    """The collect package: each reader on fixture files. A failing source gives None or "?", never an exception."""

    def _metrics_row(self, sid, used, cost=1.0, ts=NOW - 60, top_level=True):
        raw = {"session_id": sid, "model": {"id": "claude-x"}, "effort": {"level": "high"},
               "context_window": {"used_percentage": used, "context_window_size": 1000000},
               "cost": {"total_cost_usd": cost},
               "prompt_cache": {"warm": True, "expires_at": NOW + 1200, "hit_ratio": 0.93}}
        row = {"ts": iso(ts), "cwd": "/t/repo-tessa", "raw": raw}
        if top_level:
            row["session_id"] = sid
        return row

    def test_read_metrics(self):
        m = self._metrics_row
        two_sessions = [m("s1", 42.5), m("s2", 99.0)]
        rows = [
            ("the last record of the session", [m("s1", 30.0, ts=NOW - 600), m("s1", 42.5, cost=3.25, ts=NOW - 60)],
             "s1", {"used_pct": 42.5, "window": 1000000, "cost_usd": 3.25, "cache_warm": True,
                    "cache_expires_at": NOW + 1200, "hit_ratio": 0.93, "model": "claude-x", "effort": "high"}),
            ("a later record of another session is ignored", two_sessions, "s1", {"used_pct": 42.5}),
            ("the other session's own record", two_sessions, "s2", {"used_pct": 99.0}),
            ("the session id inside raw", [m("s3", 12.0, top_level=False)], "s3", {"used_pct": 12.0}),
            ("the session has no record", [m("s1", 42.5)], "zz", None),
            ("no metrics file", None, "s1", None),
        ]
        for i, (name, records, sid, want) in enumerate(rows):
            path = self.root / f"repo-{i}.jsonl"
            if records is not None:
                write_jsonl(path, records)
            with self.subTest(name):
                got = read_metrics(path, sid)
                if want is None:
                    self.assertIsNone(got)
                else:
                    assert_same(self, {k: got[k] for k in want}, want)
                    self.assertIn("ts", got)


if __name__ == "__main__":
    unittest.main()
