# codechi:test rit
"""Tests for collect/read_queue.py: the build queue's classes, jobs, waits and runner from its folder."""
from loop_support import deck_inputs
import json

from dan.testing.deck import HOUR, NOW, RUNNER_KEYS, job, queue_class
from deck_support import DIR, QUEUE_TOML, QueueReadCase, assert_same, put_file, put_job, tickets, write_runner
from dan.deck.collect.read_queue import read_queue


def read_queue_rows():
    """Each row: its files under the queue folder (a dict is a job file <name>.json; text, bytes or DIR a file of
    that exact name), what to read from read_queue's result (get) and its value (want). Optional: alive (default
    {111}), config (queue.toml's text), runner (queue-runner.json's fields), missing (no queue folder)."""
    def full(got):
        return queue_class(got, "full")

    old_job = job("old", cls="post", state="done", submitted=NOW - 26 * HOUR,
                  started=NOW - 25 * HOUR, finished=NOW - 25 * HOUR + 60)
    return [
        dict(name="queued jobs follow the position the file gives, which is passed through",
             files={"t-late": job("t-late", submitted=NOW - 10, position=1),
                    "t-early": job("t-early", submitted=NOW - 300, position=5)},
             get=lambda got: [(q["ticket"], q["position"], q["waiting_s"]) for q in full(got)["queued"]],
             want=[("t-late", 1, 10), ("t-early", 5, 300)]),
        dict(name="no position goes after the positioned, then submit time, then ticket",
             files={"p2": job("p2", submitted=None, position=2), "p1": job("p1", submitted=NOW - 10, position=1),
                    "n-b": job("n-b", submitted=NOW - 50), "n-a": job("n-a", submitted=NOW - 50),
                    "n-z": job("n-z", submitted=None)},
             get=lambda got: [(q["ticket"], q["position"], q["waiting_s"]) for q in full(got)["queued"]],
             want=[("p1", 1, 10), ("p2", 2, None), ("n-a", None, 50), ("n-b", None, 50), ("n-z", None, None)]),
        dict(name="running jobs give how long they have run, oldest start first",
             files={"r-new": job("r-new", state="running", started=NOW - 60, pid=111),
                    "r-old": job("r-old", state="running", started=NOW - 600, pid=111),
                    "r-none": job("r-none", state="running", pid=111)},
             get=lambda got: [(r["ticket"], r["running_s"]) for r in full(got)["running"]],
             want=[("r-old", 600), ("r-new", 60), ("r-none", None)]),
        dict(name="a running job whose pid is not alive is flagged",
             files={"r-dead": job("r-dead", state="running", started=NOW - 60, pid=4242)},
             get=lambda got: full(got)["running"][0]["pid_alive"], want=False),
        dict(name="a running job whose pid is alive",
             files={"r-live": job("r-live", state="running", started=NOW - 30, pid=111)},
             get=lambda got: full(got)["running"][0]["pid_alive"], want=True),
        dict(name="a running job with no pid is not alive",
             files={"r1": job("r1", state="running", started=NOW - 60)},
             get=lambda got: full(got)["running"][0]["pid_alive"], want=False),
        dict(name="pid_alive is None when the process list is unknown", alive=None,
             files={"r1": job("r1", state="running", started=NOW - 60, pid=111)},
             get=lambda got: full(got)["running"][0]["pid_alive"], want=None),
        dict(name="estimated_start is shown as the file says, null or set",
             files={"q-null": job("q-null", submitted=NOW - 60, estimated_start=None),
                    "q-set": job("q-set", submitted=NOW - 30, estimated_start=NOW + 300)},
             get=lambda got: {q["ticket"]: q["estimated_start"] for q in full(got)["queued"]},
             want={"q-null": None, "q-set": NOW + 300}),
        dict(name="the classes come in full, post, pre, dev order whatever the files say",
             files={"d1": job("d1", cls="dev", submitted=NOW - 10), "p1": job("p1", cls="pre", submitted=NOW - 10)},
             get=lambda got: ([c["class"] for c in got["classes"]], tickets(queue_class(got, "dev")["queued"])),
             want=(["full", "post", "pre", "dev"], ["d1"])),
        dict(name="guaranteed and ceiling come from queue.toml and a dev ceiling of zero is kept", files={"old": old_job},
             get=lambda got: [(c.get("guaranteed"), c.get("ceiling")) for c in got["classes"]],
             want=[(1, 1), (1, 2), (1, 2), (1, 0)]),
        dict(name="unreadable, empty and half-written files are unknown; temporary, lock and log names are skipped",
             files={"t1": job("t1", submitted=NOW - 60),
                    ".t9": job("t9", submitted=NOW - 60),          # a dotfile: skipped, not counted
                    ".t8.json.tmp": "{",                           # the runner's temporary file: ignored
                    "t5.json.tmp": "{",                            # a *.tmp name: ignored
                    ".lock": "", ".runner.lock": "",
                    "x.log": "a run job's output",                 # not *.json: ignored
                    "empty.json": "", "half.json": '{"ticket": "t2", "sta', "latin.json": b"\xff\xfe\x00",
                    "list.json": "[1, 2]", "stuck.json": json.dumps(job("t3", state="stuck")), "x.json": DIR},
             get=lambda got: (got["unknown"], tickets(full(got)["queued"])), want=(6, ["t1"])),
        dict(name="a job file nested too deep to parse is unknown and never raises",
             files={"x.json": "[" * 200000, "old": old_job}, get=lambda got: got["unknown"], want=1),
        dict(name="waits count only jobs started in the last 24 hours",
             files={"d1": job("d1", state="done", submitted=NOW - 1000, started=NOW - 700, finished=NOW - 650),
                    "d2": job("d2", state="done", submitted=NOW - 2000, started=NOW - 1100, finished=NOW - 1000),
                    "d-old": job("d-old", state="done", submitted=NOW - 25 * HOUR - 600, started=NOW - 25 * HOUR,
                                 finished=NOW - 25 * HOUR + 60)},
             get=lambda got: (full(got)["waits"], full(got)["running"], full(got)["queued"]),
             want=({"n": 2, "median_s": 600, "max_s": 900, "window_h": 24}, [], [])),
        dict(name="waits are kept per class",
             files={"p1": job("p1", cls="post", state="done", submitted=NOW - 160, started=NOW - 100)},
             get=lambda got: (queue_class(got, "post")["waits"], full(got)["waits"]["n"]),
             want=({"n": 1, "median_s": 60, "max_s": 60, "window_h": 24}, 0)),
        dict(name="a class with no waits has no median or max", files={"old": old_job},
             get=lambda got: queue_class(got, "dev")["waits"],
             want={"n": 0, "median_s": None, "max_s": None, "window_h": 24}),
        dict(name="a running job counts its wait once it has started",
             files={"r1": job("r1", state="running", submitted=NOW - 400, started=NOW - 100, pid=111)},
             get=lambda got: full(got)["waits"]["median_s"], want=300),
        dict(name="broken counts the broken jobs finished inside the window",
             files={"b1": job("b1", state="broken", finished=NOW - 600),
                    "b2": job("b2", state="broken", finished=NOW - 25 * HOUR)},
             get=lambda got: full(got)["broken"], want=1),
        dict(name="a shorter retention narrows the waits and broken window and says so",
             config="retention_hours = 6\n",
             files={"d-in": job("d-in", state="done", submitted=NOW - 2 * HOUR - 300, started=NOW - 2 * HOUR,
                                finished=NOW - 2 * HOUR + 60),
                    "d-out": job("d-out", state="done", submitted=NOW - 10 * HOUR - 100, started=NOW - 10 * HOUR,
                                 finished=NOW - 10 * HOUR + 60),
                    "b-in": job("b-in", state="broken", finished=NOW - 5 * HOUR),
                    "b-out": job("b-out", state="broken", finished=NOW - 7 * HOUR)},
             get=lambda got: (full(got)["waits"], full(got)["broken"]),
             want=({"n": 1, "median_s": 300, "max_s": 300, "window_h": 6}, 1)),
        dict(name="held counts the queued jobs of each class by their hold",
             files={"q1": job("q1", submitted=NOW - 50, position=1, hold="warm"),
                    "q2": job("q2", submitted=NOW - 40, position=2, hold="warm"),
                    "q3": job("q3", submitted=NOW - 30, position=3, hold="load"),
                    "q4": job("q4", submitted=NOW - 20, position=4, hold="swap"),
                    "q5": job("q5", submitted=NOW - 10, position=5, hold=None),
                    "p1": job("p1", cls="post", submitted=NOW - 10, position=1)},
             get=lambda got: (full(got)["held"], queue_class(got, "post")["held"]),
             want=({"warm": 2, "load": 1, "swap": 1}, {"warm": 0, "load": 0, "swap": 0})),
        dict(name="the runner state comes from the runner file, and no budget in use or guard of its own",
             files={}, runner={"budget": 8, "used": 4.0},
             get=lambda got: (set(got), (got["runner"]["state"], got["runner"]["budget"], got["runner"]["used"]))
             if got is not None else None,
             want=({"unknown", "runner", "classes"}, ("live", 8, 4.0))),
        dict(name="with no runner file the runner is none and queue.toml gives no budget for it", files={"old": old_job},
             get=lambda got: got["runner"], want={**{k: None for k in RUNNER_KEYS}, "state": "none"}),
        dict(name="an empty queue with a live runner is present", files={}, runner={},
             get=lambda got: (got["runner"]["state"], [(c["class"], c["running"], c["queued"])
                                                       for c in got["classes"]]) if got is not None else None,
             want=("live", [("full", [], []), ("post", [], []), ("pre", [], []), ("dev", [], [])])),
        dict(name="an empty queue with a stale runner is absent", files={}, runner={"beat": NOW - 120},
             get=lambda got: got, want=None),
        dict(name="an existing empty queue is absent", files={}, get=lambda got: got, want=None),
        dict(name="a missing queue is absent", files={}, missing=True, get=lambda got: got, want=None),
    ]


class QueueReadTests(QueueReadCase):
    """read_queue over job files and a queue.toml written as fixtures. The deck only reads: a job file is
    never changed (test_deck_collect's QueueCollectTests.test_the_deck_never_writes_under_run), and one it cannot
    read is counted as unknown, never raised."""

    def test_read_queue(self):
        for i, row in enumerate(read_queue_rows()):
            run = self.root / f"run-{i}"
            queue = run / "queue"
            queue.mkdir(parents=True)
            (run / "queue.toml").write_text(row.get("config", QUEUE_TOML))
            for name, content in row["files"].items():
                if isinstance(content, dict):
                    put_job(queue, name, content)
                else:
                    put_file(queue / name, content)
            if "runner" in row:
                write_runner(run / "queue-runner.json", **row["runner"])
            with self.subTest(row["name"]):
                got = read_queue(deck_inputs(), run / "nope" if row.get("missing") else queue, run / "queue.toml",
                                        row.get("alive", frozenset({111})), NOW)
                assert_same(self, row["get"](got), row["want"])
