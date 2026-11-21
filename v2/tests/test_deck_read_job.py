"""Tests for collect/read_job.py: one build queue job file read into the fields the deck shows."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from deck_support import DIR, NOW, QueueReadCase, assert_same, job, put_file  # noqa: E402
from codeteam2.deck.collect.read_job import read_job  # noqa: E402


# The read_job fields a row may miss when the file does not give them; every other field is always there.
OPTIONAL_JOB_FIELDS = ("position", "hold", "kind")
# What read_job never keeps: the job's environment and command (with their marker values), and unlisted fields.
HIDDEN_JOB_WORDS = ("env", "command", "zone_extra", "env-marker-4417", "cmd-marker-9021")


def read_job_rows():
    """(name, file stem, file content, the fields read_job gives or None)."""
    rows = [(f"state {s}", "t1", job("t1", state=s), {"state": s}) for s in ("queued", "running", "done", "broken")]
    rows += [(f"class {c}", "t1", job("t1", cls=c), {"class": c}) for c in ("full", "post", "pre", "dev")]
    rows.append(("the listed fields, and never env or command", "t1", job(
        "t1", cls="post", state="running", kind="run", key="k1", worktree="/t/wt", team="tessa", session="Coord-a",
        submitted=NOW - 300, started=NOW - 60, pid=111, cost=2.5, estimated_start=None,
        env={"ZONE_TOKEN": "env-marker-4417"}, command="make zone-test-one DIR=cmd-marker-9021",
        zone_extra="not listed"),
        {"ticket": "t1", "class": "post", "key": "k1", "worktree": "/t/wt", "team": "tessa", "session": "Coord-a",
         "submitted": NOW - 300, "started": NOW - 60, "pid": 111, "state": "running", "cost": 2.5, "kind": "run"}))
    for name, stem, content in (("an unknown state", "state", job("t1", state="stuck")),
                                ("an unknown class", "class", job("t1", cls="gold")), ("a list", "list", b"[1, 2]"),
                                ("empty", "empty", b""), ("half written", "half", b'{"ticket": "t1", "sta'),
                                ("unreadable bytes", "latin", b"\xff\xfe\x00{"), ("a folder", "x", DIR),
                                ("nested too deep to parse", "deep", b"[" * 200000)):
        rows.append((name, stem, content, None))
    for field, value in (("started", "soon"), ("submitted", True), ("cost", "2.5"), ("estimated_start", False),
                         ("pid", True), ("pid", "4242")):
        rows.append((f"{field}={value!r} is not a number", "t1", job("t1", state="running", **{field: value}),
                     {field: None}))
    rows.append(("position, hold and kind are copied", "t1", job("t1", position=2, hold="warm", kind="slot"),
                 {"position": 2, "hold": "warm", "kind": "slot"}))
    for field, value in (("position", True), ("position", "2"), ("position", 1.5), ("hold", True),
                         ("hold", ["warm"]), ("kind", 5)):
        rows.append((f"{field}={value!r} is the wrong type", "t1", job("t1", **{field: value}), {field: None}))
    for row in ({"class": "full", "state": "queued"}, {"ticket": 5, "class": "full", "state": "queued"}):
        rows.append((f"the ticket from the file name: {row}", "t7", row, {"ticket": "t7"}))
    return rows


class QueueReadTests(QueueReadCase):
    """read_job over job files written as fixtures. The deck only reads: a job file is
    never changed (test_deck_collect's QueueCollectTests.test_the_deck_never_writes_under_run), and one it cannot
    read is counted as unknown, never raised."""

    def test_read_job(self):
        queue = self.root / "queue"
        queue.mkdir()
        for name, stem, content, want in read_job_rows():
            path = queue / f"{stem}.json"
            if isinstance(content, dict):
                content = json.dumps(content)
            if path.is_dir():
                path.rmdir()
            put_file(path, content)
            with self.subTest(name):
                got = read_job(path)
                if want is None:
                    self.assertIsNone(got)
                    continue
                assert_same(self, {k: got.get(k) if k in OPTIONAL_JOB_FIELDS else got[k] for k in want}, want)
                for word in HIDDEN_JOB_WORDS:
                    self.assertNotIn(word, json.dumps(got))


if __name__ == "__main__":
    unittest.main()
