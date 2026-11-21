"""Tests for collect/read_runner.py: the build queue runner's state from queue-runner.json."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from deck_support import (DIR, NOW, RUNNER_FIELDS, RUNNER_KEYS, assert_same, clear_queue_env,  # noqa: E402
                          put_file, write_runner)
from codeteam2.deck.collect.read_runner import read_runner  # noqa: E402


# read_runner of a live runner (RUNNER_FIELDS, read 5 s after its beat).
LIVE = {"state": "live", "pid": 111, "beat_age_s": 5, "budget": 6, "used": 1.5, "load": 2.0, "load_max": 36,
        "swap": 0.1, "swap_max": 0.9, "load_hold": False, "swap_hold": False}
TEAMS = {"moot": {"running": 8, "waiting": 3}, "-": {"running": 0, "waiting": 1}}


def unread(state, beat_age_s):
    """read_runner when the deck takes no numbers: every number and hold None (the deck invents nothing), pid not
    compared."""
    return {**{k: None for k in RUNNER_KEYS - {"state", "pid"}}, "state": state, "beat_age_s": beat_age_s}


class QueueRunnerTests(unittest.TestCase):
    """read_runner over queue-runner.json: live, stale or none, and the files that read as "?". The deck only reads
    the runner's state: no byte, mtime or folder entry changes, and no lock is taken or created."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.run = Path(tmp.name) / "run"
        self.run.mkdir()
        self.path = self.run / "queue-runner.json"
        clear_queue_env(self)

    def test_read_runner(self):
        """A dict is the runner's fields over RUNNER_FIELDS; text or DIR the file as it is; None no file. A want
        without pid is compared without it."""
        rows = [
            ("a fresh beat from a live pid gives its pid, numbers and holds", {}, {111}, {}, LIVE),
            ("a live runner keeps its valid teams", {"teams": TEAMS}, {111}, {}, {**LIVE, "teams": TEAMS}),
            ("a beat of exactly 60 seconds is live", {"beat": NOW - 60}, {111}, {}, {**LIVE, "beat_age_s": 60}),
            ("an older beat is stale with no numbers or holds but the beat age", {"beat": NOW - 61}, {111}, {},
             unread("stale", 61)),
            ("a stale runner discards its teams", {"beat": NOW - 61, "teams": TEAMS}, {111}, {}, unread("stale", 61)),
            ("15 seconds is live by default", {"beat": NOW - 15}, {111}, {}, {**LIVE, "beat_age_s": 15}),
            ("CODETEAM_BUILDQ_STALE sets the age a beat may reach", {"beat": NOW - 15}, {111},
             {"CODETEAM_BUILDQ_STALE": "10"}, unread("stale", 15)),
            ("a pid not in alive_pids is stale even with a fresh beat", {}, {222}, {}, unread("stale", 5)),
            ("alive_pids None skips the pid test", {"pid": 4242}, None, {}, {**LIVE, "pid": 4242}),
            ("no runner file is none with nothing else", None, {111}, {},
             {**{k: None for k in RUNNER_KEYS}, "state": "none"}),
            ("an empty file", "", {111}, {}, unread("?", None)),
            ("a half-written file", '{"pid": 111, "beat": ', {111}, {}, unread("?", None)),
            ("a list", "[1, 2]", {111}, {}, unread("?", None)),
            ("a string beat", json.dumps({**RUNNER_FIELDS, "beat": "soon"}), {111}, {}, unread("?", None)),
            ("a file that cannot be read", DIR, {111}, {}, unread("?", None)),
            ("a nan beat", {"beat": float("nan")}, {111}, {}, unread("?", None)),
            ("an infinite beat", {"beat": float("inf")}, {111}, {}, unread("?", None)),
            ("nan and infinite numbers read as None and the rest is kept",
             {"budget": float("nan"), "used": float("inf"), "swap": float("-inf")}, {111}, {},
             {**LIVE, "budget": None, "used": None, "swap": None}),
            ("a hold that is not a bool reads as None", {"load_hold": "yes", "swap_hold": 1}, {111}, {},
             {**LIVE, "load_hold": None, "swap_hold": None}),
            ("a bool hold is kept", {"load_hold": True, "swap_hold": False}, {111}, {},
             {**LIVE, "load_hold": True, "swap_hold": False}),
        ]
        for i, (name, content, alive, env, want) in enumerate(rows):
            path = self.run / f"runner-{i}.json"
            if isinstance(content, dict):
                write_runner(path, **content)
            elif content is not None:
                put_file(path, content)
            with self.subTest(name), patch.dict(os.environ, env):
                got = read_runner(path, alive, NOW)
                assert_same(self, got if "pid" in want else {k: v for k, v in got.items() if k != "pid"}, want)

    def test_reading_the_runner_changes_no_byte_mtime_or_entry_under_run_and_creates_no_lock(self):
        write_runner(self.path)
        queue = self.run / "queue"
        queue.mkdir()
        (queue / ".runner.lock").write_text("")
        os.utime(self.path, (NOW - 900, NOW - 900))
        before = self.run_listing()
        read_runner(self.path, frozenset({111}), NOW)
        read_runner(self.path, None, NOW)
        self.assertEqual(self.run_listing(), before)

    def run_listing(self):
        """Every path under run/ with its kind, bytes and mtime."""
        return {p: (p.is_dir(), p.read_bytes() if p.is_file() else None, p.stat().st_mtime_ns)
                for p in [self.run, *sorted(self.run.rglob("*"))]}


if __name__ == "__main__":
    unittest.main()
