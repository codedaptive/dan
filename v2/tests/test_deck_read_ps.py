# codechi:test rit
"""Tests for collect/read_ps.py: a ps listing read into pids, elapsed seconds and arguments."""
import unittest

from dan.deck.collect.read_ps import read_ps


class CollectTests(unittest.TestCase):
    """read_ps on a ps listing: the header and bad lines are skipped and the three elapsed-time forms are read."""

    def test_read_ps_skips_the_header_and_bad_lines_and_reads_mm_ss_hh_mm_ss_and_days(self):
        ps = read_ps(
            "  PID     ELAPSED ARGS\n"
            " 1201       05:30 cargo build --manifest-path /a/wt/Cargo.toml\n"
            " 1202  1-02:00:00 /bin/zsh -l\n"
            " 1203    01:02:03 sleep 1\n"
            " 1204  2-03:04:05 sleep 2\n"
            " nonsense here\n")
        self.assertEqual({pid: (p["etime_s"], p["args"]) for pid, p in ps.items()},
                         {1201: (330, "cargo build --manifest-path /a/wt/Cargo.toml"), 1202: (93600, "/bin/zsh -l"),
                          1203: (3723, "sleep 1"), 1204: (183845, "sleep 2")})
